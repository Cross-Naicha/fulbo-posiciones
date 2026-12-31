"""Prepare local publication of per-player profiles; no Git, no payment processing.

Explicit open launch or public profiles for members. Both modes require review;
only --apply plus confirmation updates data/players. See docs/perfiles.md.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile

if __package__:
    from . import mysql_export as mysql, update_web as web
else:
    import mysql_export as mysql
    import update_web as web

PROFILE_NAME = re.compile(r"[1-9][0-9]*\.json\Z")
PROFILE_FIELDS = {"basic_statistics", "winning_streak_statistics", "losses_streak_statistics",
                  "present_streak_statistics", "last_5", "balance_vs", "best_partner",
                  "worse_partner", "paternity", "filiation"}


def verified_file(directory, name, entry):
    raw = web.from_child(directory, name)
    value = web.read_json_bytes(raw)
    if not isinstance(value, (list, dict)) or len(value) != entry.get('count') or web.digest(raw) != entry.get('sha256'):
        raise ValueError(f"Candidato modificado o inválido: {name}")
    return raw, value


def membership_ids(file, allow_empty=False):
    """Only an active-ID allowlist, never payment information and never in the site."""
    if file is None:
        raise ValueError('El modo members exige --members-file con la lista local de IDs activos')
    provided = Path(file).absolute()
    path = provided.resolve()
    if path == mysql.ROOT or mysql.ROOT in path.parents or mysql.ROOT in provided.parents:
        raise ValueError('El registro de membresías debe estar fuera del repositorio y del sitio servido')
    raw = path.read_bytes()
    data = web.read_json_bytes(raw)
    ids = data.get('active_player_ids') if isinstance(data, dict) and set(data) == {'active_player_ids'} else None
    if (not isinstance(ids, list) or any(type(pid) is not int or pid < 1 for pid in ids) or len(set(ids)) != len(ids)):
        raise ValueError('Formato esperado: {"active_player_ids": [1, 2]} con IDs positivos, únicos')
    if not ids and not allow_empty:
        raise ValueError('Lista vacía: se requiere --allow-empty-members para retirar todos los perfiles')
    return {f'{pid}.json' for pid in ids}, web.digest(raw)


def review(directory, mode, members_file=None, allow_empty=False, data_dir=None):
    directory = web.validate_preview_dir(directory)
    is_default = data_dir is None
    data_dir = Path(data_dir if data_dir is not None else mysql.ROOT / 'data').resolve()
    if is_default and data_dir.parent != mysql.ROOT:
        raise ValueError('La carpeta data no está dentro del repositorio')
    target = data_dir / 'players'
    source = directory / 'players'
    for folder in (target, source):
        if folder.is_symlink() or folder.resolve() != folder or not folder.is_dir():
            raise ValueError(f'Carpeta de perfiles ausente o no permitida: {folder.name}')
    manifest = web.read_json_bytes(web.from_child(directory, 'manifest.json'))
    if (manifest.get('preview_version') != mysql.PREVIEW_VERSION or manifest.get('classification_declared') != 'real'
        or manifest.get('source') != 'MySQL (vistas/procedimientos existentes)' or not manifest.get('profiles_included')):
        raise ValueError('Necesitás una vista previa MySQL real vigente con --include-profiles')
    if manifest.get('declared_competition_dates_not_in_view'):
        raise ValueError('Hay jornadas fuera de v_actual; revisar la competición')
    entries = manifest.get('files', {})
    if not set(mysql.PUBLIC_FILES) <= set(entries):
        raise ValueError('Faltan archivos generales en el candidato')
    profile_entries = set(entries) - set(mysql.PUBLIC_FILES)
    if not profile_entries or any(not name.startswith('players/') or not PROFILE_NAME.fullmatch(name[8:]) for name in profile_entries):
        raise ValueError('El manifiesto contiene perfiles ausentes o rutas inválidas')
    actual_files = {p.name for p in source.iterdir() if p.is_file()}
    if actual_files != {name[8:] for name in profile_entries}:
        raise ValueError('La carpeta de candidatos no coincide con el manifiesto')
    general = {}
    for name in mysql.PUBLIC_FILES:
        _, general[name] = verified_file(directory, name, entries[name])
    # Publish profiles after their public competition data, never alongside mismatched standings.
    for name in ('posiciones.json', 'partidos.json', 'ultimos_5_todos.json'):
        if general[name] != web.read_json_bytes(web.from_child(data_dir, name)):
            raise ValueError(f'{name} difiere de data/: actualizá primero los datos generales con update_web.py')
    latest = max(general['partidos.json'], default=None)
    if not latest or latest != manifest.get('latest_candidate_match'):
        raise ValueError('Fecha incorrecta de candidato de perfiles')
    expected = {f"{int(row['ID'])}.json" for row in general['posiciones.json']}
    if len(expected) != len(general['posiciones.json']) or expected != actual_files:
        raise ValueError('Los perfiles deben corresponder exactamente a los jugadores de la tabla actual')
    stats_by_name = {f"{int(row['ID'])}.json": row for row in general['posiciones.json']}
    candidates = {}
    for name in sorted(actual_files):
        raw, value = verified_file(source, name, entries[f'players/{name}'])
        if not isinstance(value, dict) or set(value) != PROFILE_FIELDS or any(not isinstance(v, dict) for v in value.values()):
            raise ValueError(f'Esquema de perfil incorrecto: {name}')
        basic, row = value['basic_statistics'], stats_by_name[name]
        if int(basic.get('puntos', -1)) != int(row['PTS']) or basic.get('apodo') != row['JUG']:
            raise ValueError(f'El perfil no concuerda con posiciones: {name}')
        candidates[name] = raw
    existing = {}
    for path in target.iterdir():
        if PROFILE_NAME.fullmatch(path.name):
            existing[path.name] = web.from_child(target, path.name)
    known = set(candidates) | set(existing)
    member_hash = None
    if mode == 'open':
        if members_file is not None:
            raise ValueError('El modo open no utiliza archivo de membresías')
        approved = known
    elif mode == 'members':
        approved, member_hash = membership_ids(members_file, allow_empty)
        if approved - known:
            raise ValueError('IDs activos sin perfil conocido: ' + ', '.join(sorted(approved - known)))
    else:
        raise ValueError('Elegí open o members explícitamente')
    updates = {name: raw for name, raw in candidates.items() if name in approved and
               (name not in existing or web.read_json_bytes(existing[name]) != web.read_json_bytes(raw))}
    removals = set(existing) - approved
    preserved = (set(existing) - set(candidates)) & approved
    return {'directory': directory, 'data_dir': data_dir, 'target': target, 'manifest': manifest,
            'mode': mode, 'members_file': members_file, 'allow_empty': allow_empty, 'member_hash': member_hash,
            'approved': approved, 'existing': existing, 'updates': updates, 'removals': removals,
            'preserved': preserved, 'active_count': len(candidates), 'latest': latest}


def print_report(plan):
    print(f"Modo de publicación de perfiles: {plan['mode']}; competición: {plan['manifest']['competition_declared']}")
    print(f"Último partido: {plan['latest']}; perfiles actuales generados: {plan['active_count']}")
    print(f"Perfiles publicados localmente: {len(plan['existing'])}; habilitados después: {len(plan['approved'])}")
    print(f"Crear/actualizar: {len(plan['updates'])}; retirar: {len(plan['removals'])}; históricos conservados sin recalcular: {len(plan['preserved'])}")
    for label, names in [('Crear/actualizar', plan['updates']), ('Retirar de data/players', plan['removals'])]:
        if names: print(f"{label}: " + ', '.join(sorted(names, key=lambda n: int(n[:-5]))))
    print('Los perfiles publicados son visibles para cualquier visitante; no hay autenticación.')
    print(f"Vista previa: {plan['directory']}")


def apply_reviewed(plan):
    # Recheck candidate, membership file and local files before any mutation.
    fresh = review(plan['directory'], plan['mode'], plan['members_file'], plan['allow_empty'], plan['data_dir'])
    for key in ('member_hash', 'approved', 'existing', 'updates', 'removals'):
        if fresh[key] != plan[key]:
            raise ValueError('Perfiles o membresías cambiaron desde la revisión; repetir el proceso')
    operations = {**fresh['updates'], **{name: None for name in fresh['removals']}}
    if not operations:
        return None
    target = fresh['target']
    backup = Path(tempfile.mkdtemp(prefix='profiles-backup-', dir=fresh['directory']))
    before = fresh['existing']
    for name in operations:
        if name in before: (backup / name).write_bytes(before[name])
    (backup / 'backup_manifest.json').write_text(json.dumps({
        'created_utc': datetime.now(timezone.utc).isoformat(), 'mode': fresh['mode'],
        'files': {name: {'previous_sha256': web.digest(before[name]) if name in before else None,
                         'replacement_sha256': web.digest(raw) if raw is not None else None}
                  for name, raw in operations.items()}}, indent=2), encoding='utf-8')
    changed = []
    try:
        for name, raw in operations.items():
            path = target / name
            original = web.from_child(target, name) if path.exists() or path.is_symlink() else None
            if original != before.get(name): raise ValueError(f'Cambió {name} durante la actualización')
            if raw is None: path.unlink()
            else: web.atomic_replace(path, raw)
            changed.append(name)
    except Exception as exc:
        failed = []
        for name in reversed(changed):
            try:
                path = target / name
                current = web.from_child(target, name) if path.exists() or path.is_symlink() else None
                if current != operations[name]: raise ValueError('Cambio concurrente')
                if name in before: web.atomic_replace(path, before[name])
                elif path.exists(): path.unlink()
            except Exception:
                failed.append(name)
        result = 'Reversión incompleta: ' + ', '.join(failed) if failed else 'Cambios restaurados'
        raise RuntimeError(f'No se completó la actualización. {result}. Respaldo: {backup}') from exc
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--competition', type=int, help='Genera una vista previa MySQL real con perfiles')
    source.add_argument('--from-preview', type=Path, help='Reutiliza una vista previa real con perfiles')
    parser.add_argument('--mode', choices=('open', 'members'), required=True, help='Elegí explícitamente acceso abierto o publicación por membresía')
    parser.add_argument('--members-file', type=Path, help='Registro local de IDs activos, fuera del sitio')
    parser.add_argument('--allow-empty-members', action='store_true', help='Permite una lista vacía en modo members')
    parser.add_argument('--apply', action='store_true', help='Solicita confirmación para preparar los perfiles locales')
    args = parser.parse_args()
    try:
        if args.mode == 'members': membership_ids(args.members_file, args.allow_empty_members)
        elif args.members_file is not None: raise ValueError('El modo open no utiliza un registro de membresías')
        directory = args.from_preview if args.from_preview else mysql.preview(args.competition, 'real', True)
        plan = review(directory, args.mode, args.members_file, args.allow_empty_members)
        print_report(plan)
        if not args.apply:
            print('Solo revisión; no se modificó data/players. Reutilizá esta vista previa con --from-preview y el mismo modo.')
            return
        if not plan['updates'] and not plan['removals']:
            print('Sin cambios; no se escribirá ningún archivo.')
            return
        phrase = 'ACTUALIZAR PERFILES' if args.mode == 'open' else 'APLICAR MEMBRESIAS'
        if input(f'Escribí {phrase} para confirmar los cambios LOCALES: ').strip() != phrase:
            print('Cancelado; no se modificó data/players.')
            return
        backup = apply_reviewed(plan)
        print(f'Perfiles LOCALES preparados. Respaldo: {backup}. Commit y push siguen siendo manuales.')
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'Actualización detenida: {exc}\n')


if __name__ == '__main__':
    main()
