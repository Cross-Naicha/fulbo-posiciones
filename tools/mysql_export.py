"""Read-only MySQL -> legacy Fulbo JSON previews. Never publishes or commits.

The SQL views/procedures own the metrics; this module adapts their result sets.
See docs/exportacion_mysql.md for the original notebook map and limitations.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
from getpass import getpass
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_FILES = ("posiciones.json", "posiciones_historicas.json", "rachas.json", "partidos.json",
                "combinaciones.json", "lista_jugadores.json", "lista_equipos.json", "todos_partidos.json",
                "ultimos_5_todos.json")
PREVIEW_VERSION = 2
STANDINGS_FIELDS = ("ID", "F", "N", "Δ", "PTS", "JUG", "J", "G", "GOL", "E", "P", "EFE")
STANDINGS_SQL = "SELECT id, f, n, Δ, pts, jug, j, g, gol, e, p, efe FROM fulbo.{}"
QUERIES = {
    "standings": STANDINGS_SQL.format("v_promedio_actual_extendido_pagina"),
    "historical": STANDINGS_SQL.format("v_promedio_historico_extendido_pagina"),
    "highlights": "SELECT * FROM fulbo.v_rachas_pagina",
    "matches": "SELECT fecha, equipos, resultado FROM fulbo.v_partidos_pagina",
    "combinations": "SELECT * FROM fulbo.v_combinaciones",
    "ratings": "SELECT * FROM fulbo.v_rating_actual",
    "teams": "SELECT equipo FROM fulbo.equipos WHERE situacion <> 1",
    "all_matches": "SELECT * FROM fulbo.v_partidos_todos_pagina",
    "last_five": "SELECT * FROM fulbo.v_actividad_historica_ultimos_5",
}
PROFILE_QUERIES = {
    "wins": "SELECT id, inicio_racha, fin_racha, partidos_en_racha, puntos_en_racha, triunfos, empates, es_racha_actual FROM fulbo.v_racha_puntos_extension ORDER BY id, partidos_en_racha, es_racha_actual, fin_racha",
    "losses": "SELECT id, inicio_racha, fin_racha, partidos_en_racha, es_racha_actual FROM fulbo.v_racha_puntosno_extension ORDER BY id, partidos_en_racha, es_racha_actual, fin_racha",
    "presence": "SELECT id, inicio_racha, fin_racha, partidos_en_racha, es_racha_actual FROM fulbo.v_racha_presentes_extension ORDER BY id, partidos_en_racha, es_racha_actual, fin_racha",
    "players": "SELECT id_jugador, jugador, apodo FROM fulbo.jugadores",
}
RELATION_PROCEDURES = (
    ("balance_vs", "sp_veces_total", "nickname", 3),
    ("best_partner", "sp_mejor_compañero", "id", 3),
    ("worse_partner", "sp_peor_compañero", "id", 3),
    ("paternity", "sp_veces_ganadas", "name", 2),
    ("filiation", "sp_veces_perdidas", "name", 2),
)


def fetch(cursor, query, args=()):
    cursor.execute(query, args)
    return cursor.fetchall()


def procedure(cursor, name, arg):
    """Only fixed, explicitly listed legacy statistics procedures are called."""
    cursor.callproc(name, [arg])
    return [row for result in cursor.stored_results() for row in result.fetchall()]


def rows_of(rows, width, label):
    for row in rows:
        if len(row) != width:
            raise ValueError(f"{label}: se esperaban {width} columnas; MySQL devolvió {len(row)}")
        yield row


def day(value):
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return date.fromisoformat(value).isoformat()


def legacy_value(value, decimals_as_text=False):
    if isinstance(value, Decimal):
        return str(value) if decimals_as_text else float(value)
    if isinstance(value, (date, datetime)):
        return str(value)
    return value


def standings(rows):
    result = []
    seen = set()
    for row in rows_of(rows, len(STANDINGS_FIELDS), "posiciones"):
        item = dict(zip(STANDINGS_FIELDS, (legacy_value(v, True) for v in row)))
        if item["ID"] is None or item["ID"] in seen:
            raise ValueError("ID ausente o repetido en posiciones")
        seen.add(item["ID"])
        result.append(item)
    if not result:
        raise ValueError("La vista de posiciones está vacía; revisar competición")
    return result


def build_public(raw):
    """Pure conversions; retain the formats and scopes of cells 5–6, 20–26."""
    reports = {}
    for match_date, players, balance in rows_of(raw["matches"], 3, "partidos"):
        key = day(match_date)
        parts = players.split(" VS. ") if isinstance(players, str) else []
        if key in reports or len(parts) != 2 or not all(parts):
            raise ValueError(f"Partido duplicado o equipos inválidos: {key}")
        reports[key] = {"team_a": [parts[0]], "team_b": [parts[1]], "balance": legacy_value(balance)}
    form = {}
    for player_id, _, match_date, rank, situation in rows_of(raw["last_five"], 5, "últimos cinco"):
        rank = int(rank)
        records = form.setdefault(str(player_id), {})
        if rank not in range(1, 6) or str(rank) in records or situation not in {"G", "E", "P", "A"}:
            raise ValueError(f"Últimos cinco: rango, estado o fila repetida para jugador {player_id}")
        records[str(rank)] = {"date": day(match_date), "situation": situation}
    highlights = [
        {"racha": trend, "jugador": player, "extension": int(length),
         "dias": legacy_value(days), "inicio": day(start)}
        for trend, _, player, length, days, start in rows_of(raw["highlights"], 6, "rachas")
    ]
    files = {"posiciones.json": standings(raw["standings"]),
             "posiciones_historicas.json": standings(raw["historical"]),
             "rachas.json": highlights, "partidos.json": reports, "ultimos_5_todos.json": form}
    for key, filename, width, text_decimal in (
        ("combinations", "combinaciones.json", 7, False),
        ("ratings", "lista_jugadores.json", 4, False),
        ("teams", "lista_equipos.json", 1, False),
        ("all_matches", "todos_partidos.json", 5, True),
    ):
        files[filename] = [[legacy_value(v, text_decimal) for v in row]
                           for row in rows_of(raw[key], width, filename)]
    if not reports or not form:
        raise ValueError("Partidos o últimos cinco vacíos; no se genera una vista previa incompleta")
    return files


def no_streak():
    return {"empieza": None, "termina": None, "extension": 0, "actual": False}


def build_profiles(raw, cursor):
    """Optional private candidates; retain legacy profile keys and SQL rankings."""
    profiles = {}
    for player_id, _, _, delta, points, nickname, played, wins, goal_diff, draws, losses, efficiency in rows_of(raw["standings"], 12, "perfiles"):
        profiles[int(player_id)] = {
            "basic_statistics": {"partidos": legacy_value(played), "apodo": nickname, "puntos": int(points),
                                 "efectividad": float(efficiency), "ganados": int(wins), "empatados": int(draws),
                                 "perdidos": int(losses), "diferencia de gol": goal_diff, "delta": delta},
            "winning_streak_statistics": {**no_streak(), "puntos acumulados": 0, "victorias": 0, "empates": 0},
            "losses_streak_statistics": no_streak(), "present_streak_statistics": no_streak(),
            "last_5": {}, **{field: {} for field, *_ in RELATION_PROCEDURES},
        }
    for pid, start, end, length, points, wins, draws, current in rows_of(raw["wins"], 8, "racha de victorias"):
        if pid in profiles:
            profiles[pid]["winning_streak_statistics"] = {"empieza": day(start), "termina": day(end), "extension": int(length),
                "puntos acumulados": int(points), "victorias": int(wins), "empates": int(draws), "actual": bool(current)}
    for key, field in (("losses", "losses_streak_statistics"), ("presence", "present_streak_statistics")):
        for pid, start, end, length, current in rows_of(raw[key], 5, key):
            if pid in profiles:
                profiles[pid][field] = {"empieza": day(start), "termina": day(end), "extension": int(length), "actual": bool(current)}
    people = {pid: (name, nickname) for pid, name, nickname in rows_of(raw["players"], 3, "jugadores")}
    for pid in profiles:
        if pid not in people:
            raise ValueError(f"Perfil sin jugador en MySQL: {pid}")
        name, nickname = people[pid]
        for returned_id, _, match_date, situation in rows_of(procedure(cursor, "sp_ultimo_5", name), 4, "sp_ultimo_5"):
            if returned_id == pid:
                profiles[pid]["last_5"][day(match_date)] = situation
        args = {"id": pid, "name": name, "nickname": nickname}
        for field, proc, arg, width in RELATION_PROCEDURES:
            for row in rows_of(procedure(cursor, proc, args[arg]), width, proc):
                rival, count = row[-2:]
                profiles[pid][field][rival] = int(count)
    return {f"players/{pid}.json": profile for pid, profile in profiles.items()}


def collect(connection, competition, classification, include_profiles=False):
    """One read-only snapshot. The competition verifies v_actual; it does not reconfigure views."""
    if classification not in {"real", "simulation", "unverified"}:
        raise ValueError("Clasificación inválida")
    connection.start_transaction(consistent_snapshot=True, isolation_level="REPEATABLE READ", readonly=True)
    try:
        cursor = connection.cursor()
        try:
            expected = {(day(d), int(n)) for d, n in fetch(cursor,
                "SELECT fecha, fecha_comp FROM fulbo.reuniones WHERE competicion = %s", (competition,))}
            actual = {(day(d), int(n)) for d, n in fetch(cursor, "SELECT DISTINCT fecha, fecha_comp FROM fulbo.v_actual")}
            if not actual or not actual <= expected:
                raise ValueError("v_actual no coincide con las fechas/jornadas de la competición indicada; revisar las vistas MySQL")
            raw = {key: fetch(cursor, query) for key, query in QUERIES.items()}
            files = build_public(raw)
            if {int(row["F"]) for row in files["posiciones.json"]} != {max(n for _, n in actual)}:
                raise ValueError("La tabla actual no coincide con la última jornada de v_actual")
            if include_profiles:
                raw.update({key: fetch(cursor, query) for key, query in PROFILE_QUERIES.items()})
                files.update(build_profiles(raw, cursor))
        finally:
            cursor.close()
    finally:
        connection.rollback()
    published = json.loads((ROOT / "data" / "partidos.json").read_text(encoding="utf-8-sig"))
    latest_published = max(published, default=None)
    latest_candidate = max(files["partidos.json"], default=None)
    return files, {
        "source": "MySQL (vistas/procedimientos existentes)", "competition_declared": competition,
        "classification_declared": classification, "current_view_dates": sorted(d for d, _ in actual),
        "declared_competition_dates_not_in_view": sorted(d for d, _ in expected - actual),
        "latest_published_match": latest_published, "latest_candidate_match": latest_candidate,
        "candidate_older_than_published": bool(latest_published and latest_candidate and latest_candidate < latest_published),
        "profiles_included": include_profiles, "publication_allowed": False,
        "review_required": ["alcance real de todas las vistas", "fecha y procedencia", "comparar contenido con lo publicado"],
    }


def write_preview(files, metadata):
    base = (Path(tempfile.gettempdir()) / "fulbo-mysql-previews").resolve()
    if base == ROOT or ROOT in base.parents:
        raise ValueError("La carpeta temporal está dentro del sitio; usar un TEMP fuera del repositorio")
    if any(name not in PUBLIC_FILES and not re.fullmatch(r"players/[0-9]+\.json", name) for name in files):
        raise ValueError("Nombre de archivo candidato no permitido")
    # JSON serialization occurs before writing, so malformed values cannot leave a partial export.
    serialized = {name: (json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
                  for name, content in files.items()}
    manifest = {**metadata, "preview_version": PREVIEW_VERSION, "created_utc": datetime.now(timezone.utc).isoformat(),
                "files": {name: {"count": len(content), "sha256": sha256(serialized[name]).hexdigest()}
                          for name, content in files.items()}}
    serialized["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    base.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="mysql-", dir=base))
    for name, content in serialized.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return output


def preview(competition, classification="unverified", include_profiles=False, connection=None):
    """Notebook/CLI entry point. Credentials never go into files or logs."""
    owns_connection = connection is None
    if owns_connection:
        import mysql.connector
        user = os.environ.get("FULBO_DB_USER") or input("Usuario MySQL (preferentemente de solo lectura): ")
        password = os.environ.get("FULBO_DB_PASSWORD")
        if password is None:
            password = getpass("Contraseña MySQL: ")
        connection = mysql.connector.connect(host=os.environ.get("FULBO_DB_HOST", "localhost"),
            port=int(os.environ.get("FULBO_DB_PORT", "3306")), database="fulbo", user=user, password=password,
            connection_timeout=10)
    try:
        files, metadata = collect(connection, competition, classification, include_profiles)
    finally:
        if owns_connection:
            connection.close()
    return write_preview(files, metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competition", type=int, required=True, help="ID declarado de la competición actual; se contrasta con v_actual")
    parser.add_argument("--classification", choices=("real", "simulation", "unverified"), default="unverified")
    parser.add_argument("--include-profiles", action="store_true", help="Genera perfiles individuales solo en TEMP; requiere procedimientos existentes")
    args = parser.parse_args()
    directory = preview(args.competition, args.classification, args.include_profiles)
    print(f"Vista previa (NO publicada): {directory}")
    print("Revisar manifest.json antes de copiar cualquier dato a la web.")


if __name__ == "__main__":
    main()
