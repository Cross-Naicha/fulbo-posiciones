"""Prepare a public Fulbo web update; only --apply + confirmation changes local data.

Never connects GitHub, stages commits, or copies individual profiles.
See docs/exportacion_mysql.md. MySQL reads are delegated to mysql_export.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

if __package__:
    from . import mysql_export as mysql
else:
    import mysql_export as mysql


def digest(content):
    return sha256(content).hexdigest()


def read_json_bytes(data):
    return json.loads(data.decode("utf-8-sig"))


def from_child(directory, name):
    path = directory / name
    if path.is_symlink() or path.resolve().parent != directory or not path.is_file():
        raise ValueError(f"Archivo ausente o ruta no permitida: {name}")
    return path.read_bytes()


def validate_preview_dir(directory):
    base = (Path(tempfile.gettempdir()) / "fulbo-mysql-previews").resolve()
    path = Path(directory).resolve()
    if path.parent != base or not path.name.startswith("mysql-") or not path.is_dir():
        raise ValueError("Elegí una carpeta mysql-* generada en fulbo-mysql-previews (TEMP)")
    if path == mysql.ROOT or mysql.ROOT in path.parents:
        raise ValueError("La vista previa debe estar fuera de la web")
    return path


def review(directory, data_dir=None):
    """Verify candidate hashes and public contracts; compare with local data without writing."""
    directory = validate_preview_dir(directory)
    target = Path(data_dir if data_dir is not None else mysql.ROOT / "data").resolve()
    if data_dir is None and target.parent != mysql.ROOT:
        raise ValueError("La carpeta data no está dentro del repositorio")
    manifest = read_json_bytes(from_child(directory, "manifest.json"))
    if manifest.get("preview_version") != mysql.PREVIEW_VERSION:
        raise ValueError("Vista previa antigua: generá una nueva con el exportador actualizado")
    if manifest.get("classification_declared") != "real":
        raise ValueError("Solo se admiten datos declarados reales; generá una vista previa nueva")
    if manifest.get("source") != "MySQL (vistas/procedimientos existentes)":
        raise ValueError("La fuente de los datos debe ser MySQL")
    if manifest.get("profiles_included") or set(manifest.get("files", {})) != set(mysql.PUBLIC_FILES):
        raise ValueError("La promoción requiere exactamente los nueve archivos públicos y ningún perfil")
    if (directory / "players").exists():
        raise ValueError("La carpeta contiene perfiles; generá una exportación exclusivamente pública")
    if not isinstance(manifest.get("competition_declared"), int) or manifest["competition_declared"] < 1:
        raise ValueError("Falta una competición válida")
    if manifest.get("declared_competition_dates_not_in_view"):
        raise ValueError("Hay jornadas de la competición fuera de v_actual: revisar antes de promover")
    candidate, current, originals, replacements, comparison = {}, {}, {}, {}, {}
    for name in mysql.PUBLIC_FILES:
        raw = from_child(directory, name)
        entry = manifest["files"][name]
        if digest(raw) != entry.get("sha256"):
            raise ValueError(f"El candidato fue modificado: {name}")
        new = read_json_bytes(raw)
        old_bytes = from_child(target, name)
        old = read_json_bytes(old_bytes)
        if not isinstance(new, (list, dict)) or type(new) is not type(old) or len(new) != entry.get("count"):
            raise ValueError(f"Formato o cantidad incompatible: {name}")
        if old and not new:
            raise ValueError(f"El candidato está vacío: {name}")
        candidate[name], current[name] = new, old
        originals[name] = old_bytes
        if old != new:
            replacements[name] = raw
        comparison[name] = {"antes": len(old), "después": len(new), "cambió": old != new}
    old_matches, new_matches = current["partidos.json"], candidate["partidos.json"]
    # Dates are validated before lexicographic comparison.
    for value in set(old_matches) | set(new_matches):
        if date.fromisoformat(value).isoformat() != value:
            raise ValueError(f"Fecha no válida en partidos.json: {value}")
    removed = sorted(old_matches.keys() - new_matches.keys())
    if removed:
        raise ValueError(f"Se perderían {len(removed)} fechas de partidos publicados; revisión manual necesaria")
    latest = max(new_matches, default=None)
    if not latest or latest != manifest.get("latest_candidate_match"):
        raise ValueError("Fecha del candidato incorrecta")
    old_latest = max(old_matches, default=None)
    if old_latest and latest < old_latest:
        raise ValueError("El candidato tiene partidos anteriores a lo que está en data/")
    view_dates = manifest.get("current_view_dates")
    if not isinstance(view_dates, list) or not view_dates or not set(view_dates) <= set(new_matches):
        raise ValueError("No todas las jornadas de v_actual están en partidos.json")
    for name in ("posiciones.json", "posiciones_historicas.json"):
        rows = candidate[name]
        if not rows or any(not isinstance(row, dict) or set(row) != set(mysql.STANDINGS_FIELDS) for row in rows):
            raise ValueError(f"Estructura de tabla inválida: {name}")
        if len({row["ID"] for row in rows}) != len(rows):
            raise ValueError(f"IDs duplicados: {name}")
    ids = {str(row["ID"]) for row in candidate["posiciones.json"]}
    if not ids <= set(candidate["ultimos_5_todos.json"]):
        raise ValueError("Faltan jugadores de posiciones en últimos cinco")
    corrections = sorted(d for d in old_matches.keys() & new_matches.keys() if old_matches[d] != new_matches[d])
    new_dates = sorted(new_matches.keys() - old_matches.keys())
    return {"directory": directory, "target": target, "manifest": manifest, "originals": originals,
            "replacements": replacements, "comparison": comparison, "new_dates": new_dates,
            "corrected_dates": corrections, "old_latest": old_latest, "latest": latest}


def print_report(plan):
    print(f"Competición: {plan['manifest']['competition_declared']} (real, declarada por el administrador)")
    print(f"Último partido en la web: {plan['old_latest']} | candidato: {plan['latest']}")
    print("Archivo                               Antes  Después  Estado")
    for name, item in plan['comparison'].items():
        status = 'CAMBIO' if item['cambió'] else 'igual'
        print(f"{name:37s} {item['antes']:5d} {item['después']:8d}  {status}")
    if plan['new_dates']:
        print("Fechas nuevas:", ", ".join(plan['new_dates']))
    if plan['corrected_dates']:
        print("ATENCIÓN, partidos ya publicados modificados:", ", ".join(plan['corrected_dates']))
    if "rachas.json" in plan['replacements']:
        print("ATENCIÓN: cambiaron las rachas; revisar días transcurridos y caducidad de ausencias.")
    print(f"Archivos públicos a cambiar: {len(plan['replacements'])}; perfiles individuales excluidos.")
    print(f"Vista previa: {plan['directory']}")


def atomic_replace(target, content):
    # Temporary sibling file keeps os.replace on the same filesystem.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".fulbo-update-", delete=False) as handle:
            temp = Path(handle.name)
            handle.write(content)
        os.replace(temp, target)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def apply_reviewed(plan, allow_match_corrections=False):
    """Only called after explicit confirmation. Save originals locally and replace changed files."""
    if plan['corrected_dates'] and not allow_match_corrections:
        raise ValueError("Hay correcciones de partidos históricos: revisalas y usá --allow-match-corrections si son intencionales")
    target, directory = plan['target'], plan['directory']
    # Re-read the candidate and current files just before applying; changes since review abort.
    fresh = review(directory, data_dir=target)
    if fresh['originals'] != plan['originals'] or fresh['replacements'] != plan['replacements']:
        raise ValueError("Los datos o candidatos cambiaron desde la revisión: repetí el proceso")
    replacements = fresh['replacements']
    if not replacements:
        return None
    backup = Path(tempfile.mkdtemp(prefix="backup-", dir=directory))
    for name in replacements:
        (backup / name).write_bytes(plan['originals'][name])
    (backup / 'backup_manifest.json').write_text(json.dumps({
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'competition': plan['manifest']['competition_declared'],
        'files': {name: {'previous_sha256': digest(plan['originals'][name]), 'replacement_sha256': digest(replacements[name])}
                  for name in replacements}}, indent=2), encoding='utf-8')
    changed = []
    try:
        for name in replacements:
            if from_child(target, name) != plan['originals'][name]:
                raise ValueError(f"Cambió {name} durante la actualización")
            atomic_replace(target / name, replacements[name])
            changed.append(name)
    except Exception as exc:
        incomplete = []
        for name in reversed(changed):
            try:
                if from_child(target, name) != replacements[name]:
                    incomplete.append(name)
                    continue
                atomic_replace(target / name, plan['originals'][name])
            except Exception:
                incomplete.append(name)
        status = 'Reversión incompleta: ' + ', '.join(incomplete) if incomplete else 'Se restauraron los cambios realizados'
        raise RuntimeError(f"Falló la actualización. {status}. Respaldo: {backup}") from exc
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--competition', type=int, help='ID de competición; consulta MySQL y genera candidato real')
    source.add_argument('--from-preview', type=Path, help='Reutiliza una vista previa real ya generada (versión actual)')
    parser.add_argument('--apply', action='store_true', help='Solicita confirmación adicional para copiar los JSON públicos modificados a data/')
    parser.add_argument('--allow-match-corrections', action='store_true', help='Permite corregir resultados de fechas previamente publicadas; no permite eliminar fechas')
    args = parser.parse_args()
    try:
        directory = args.from_preview if args.from_preview else mysql.preview(args.competition, 'real', False)
        plan = review(directory)
        print_report(plan)
        if not args.apply:
            print('Solo revisión. No se modificó data/. Para aplicar, usá --from-preview con esta carpeta y --apply.')
            return
        if plan['corrected_dates'] and not args.allow_match_corrections:
            raise ValueError('Hay partidos modificados: hace falta --allow-match-corrections después de revisarlos')
        if not plan['replacements']:
            print('Sin cambios: no se escribirá ningún archivo.')
            return
        if input('Escribí ACTUALIZAR para preparar los cambios LOCALES en data/: ').strip() != 'ACTUALIZAR':
            print('Cancelado: no se modificó data/.')
            return
        backup = apply_reviewed(plan, args.allow_match_corrections)
        print(f'Actualización LOCAL preparada. Respaldo: {backup}')
        print('Revisá el diff en VS Code; el commit y push a GitHub Pages siguen siendo manuales.')
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'Actualización detenida: {exc}\n')


if __name__ == '__main__':
    main()
