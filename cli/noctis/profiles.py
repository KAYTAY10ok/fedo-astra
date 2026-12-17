"""Graphics profiles: lookup, inheritance, import and export. Nothing is applied here (see engine)."""
import copy
import json
import re
from pathlib import Path

from . import paths, schema, state, util
from .errors import NoctisError, UsageError

ORDER = ("cinematic", "mono", "freeform", "dev", "minimal-dark", "minimal-light", "performance")
EXTENSION = ".noctisprofile"
# A widget option with one of these names could end up in a command line.
_EXECUTABLE_OPTION = re.compile(r"(?i)^(command|cmd|exec|exec_.*|script|shell|run|on_?click.*|action)$")


def check_id(identifier):
    if not isinstance(identifier, str) or not schema.ID.fullmatch(identifier):
        raise UsageError(f"Identifiant de profil non valide : {identifier!r} (minuscules, chiffres et tirets)")
    return identifier


def builtin_ids():
    found = {file.stem for file in paths.profiles_builtin().glob("*.json") if schema.ID.fullmatch(file.stem)}
    return [name for name in ORDER if name in found] + sorted(found - set(ORDER))


def user_ids():
    builtin = set(builtin_ids())
    return sorted(file.stem for file in paths.profiles_user().glob("*.json")
                  if schema.ID.fullmatch(file.stem) and file.stem not in builtin)


def is_builtin(identifier):
    return (paths.profiles_builtin() / f"{identifier}.json").is_file()


def location(identifier):
    """Built-in profiles win: a user file can extend one but never replace it silently."""
    check_id(identifier)
    for directory in (paths.profiles_builtin(), paths.profiles_user()):
        candidate = directory / f"{identifier}.json"
        if candidate.is_file():
            return candidate
    raise NoctisError(f"Profil inconnu : {identifier}")


def read(identifier):
    """One profile file, validated, before inheritance."""
    file = location(identifier)
    try:
        document = schema.parse(file.read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise NoctisError(f"Profil {identifier} illisible : {error}") from None
    errors = schema.validate(document)
    if not errors and document["id"] != identifier:
        errors = [f"id : « {document['id']} » ne correspond pas au nom du fichier"]
    if errors:
        raise NoctisError(f"Profil {identifier} non valide : {errors[0]}", errors=errors)
    return document


def merge(base, over):
    """Objects merge key by key; lists and plain values are replaced."""
    result = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def resolve(identifier):
    """Profile with everything it inherits. "extends" keeps the direct parent, for information."""
    chain, seen = [], []
    current = identifier
    while current:
        if current in seen:
            raise NoctisError(f"Héritage circulaire entre profils : {' → '.join([*seen, current])}")
        seen.append(current)
        document = read(current)
        chain.append(document)
        current = document.get("extends")
    result = {}
    for document in reversed(chain):
        result = merge(result, document)
    result["extends"] = chain[0].get("extends")
    if "description" not in chain[0]:
        result.pop("description", None)
    return result


def listing():
    active, rows = state.current_profile(), []
    for identifier in [*builtin_ids(), *user_ids()]:
        row = {"id": identifier, "name": identifier, "description": "", "builtin": is_builtin(identifier),
               "active": identifier == active, "extends": None, "valid": True}
        try:
            document = read(identifier)
            row.update(name=document["name"], description=document.get("description", ""), extends=document.get("extends"))
        except NoctisError as error:
            row.update(valid=False, error=error.message)
        rows.append(row)
    return rows


def _write_user(document):
    util.write_json(paths.profiles_user() / f"{document['id']}.json", document)


def _refuse_taken(identifier, force=False):
    if is_builtin(identifier):
        raise NoctisError(f"« {identifier} » est un profil intégré : choisissez un autre identifiant.")
    if (paths.profiles_user() / f"{identifier}.json").exists() and not force:
        raise NoctisError(f"Le profil {identifier} existe déjà.")


def create(identifier, source, name=None, extend=False):
    """Duplicate a profile, or derive a thin one that follows its parent."""
    check_id(identifier)
    _refuse_taken(identifier)
    parent = resolve(source)
    if extend:
        document = {"schema": 1, "id": identifier, "name": name or f"{parent['name']} (dérivé)", "extends": source}
    else:
        document = dict(parent, id=identifier, name=name or f"{parent['name']} (copie)", extends=None)
    errors = schema.validate(document)
    if errors:
        raise UsageError(errors[0], errors=errors)
    _write_user(document)
    _copy_choices(source, identifier)
    return document


def _copy_choices(source, identifier):
    """The copy starts with the colours and the wallpaper that the user had chosen for the original."""
    document = state.load()
    changed = False
    for table in (document["theme"], document["wallpaper"]["choices"]):
        if source in table and identifier not in table:
            table[identifier] = copy.deepcopy(table[source])
            changed = True
    if changed:
        state.save(document)


def delete(identifier):
    check_id(identifier)
    if is_builtin(identifier):
        raise NoctisError("Les profils intégrés ne peuvent pas être supprimés.")
    file = location(identifier)
    if identifier == state.current_profile():
        raise NoctisError("Ce profil est actif : appliquez-en un autre avant de le supprimer.")
    for other in user_ids():
        document = util.read_json(paths.profiles_user() / f"{other}.json", {})
        if isinstance(document, dict) and document.get("extends") == identifier:
            raise NoctisError(f"Le profil {other} dépend de {identifier} : supprimez-le d'abord.")
    file.unlink()
    document = state.load()
    changed = document["theme"].pop(identifier, None) is not None
    changed = document["wallpaper"]["choices"].pop(identifier, None) is not None or changed
    if changed:
        state.save(document)


def _user_document(identifier):
    if is_builtin(check_id(identifier)):
        raise NoctisError(f"« {identifier} » est un profil intégré : dupliquez-le d'abord (noctis profile new <id> --from {identifier}).")
    return read(identifier)


def _parse_value(text):
    """JSON, or a bare word taken as text so that "dark" needs no double quoting in a shell."""
    try:
        return schema.parse(text)
    except ValueError:
        return text


def _assign(document, where, value):
    """Set one dotted path. null removes the key: the value of the parent profile comes back."""
    names = where.split(".")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name) for name in names):
        raise UsageError(f"Chemin non valide : {where!r}")
    if names[0] in ("id", "schema"):
        raise UsageError(f"« {names[0]} » ne peut pas être modifié.")
    target = document
    for position, name in enumerate(names[:-1]):
        if isinstance(target, list):
            if not name.isdigit() or int(name) >= len(target):
                raise UsageError(f"{'.'.join(names[:position + 1])} : élément inexistant")
            target = target[int(name)]
        elif isinstance(target, dict):
            target = target.setdefault(name, {})
        if not isinstance(target, (dict, list)):
            raise UsageError(f"{'.'.join(names[:position + 1])} n'est pas un groupe de réglages")
    name = names[-1]
    if isinstance(target, list):
        if not name.isdigit() or int(name) >= len(target):
            raise UsageError(f"{where} : élément inexistant")
        target[int(name)] = value
    elif value is None and where not in ("session.layout_preset", "extends"):
        target.pop(name, None)
    else:
        target[name] = value


def set_values(identifier, pairs):
    """Change settings of a user profile. Returns (new document, previous document)."""
    previous = _user_document(identifier)
    document = copy.deepcopy(previous)
    for where, text in pairs:
        _assign(document, where, _parse_value(text) if isinstance(text, str) else text)
    errors = schema.validate(document)
    if errors:
        raise UsageError(f"Réglage refusé : {errors[0]}", errors=errors)
    _write_user(document)
    try:
        resolve(identifier)
    except NoctisError:
        _write_user(previous)
        raise
    return document, previous


def rename(identifier, name):
    return set_values(identifier, [("name", json.dumps(" ".join(name.split())))])[0]


def export(identifier, target):
    """Write a self-contained copy (inheritance flattened)."""
    document = dict(resolve(identifier), extends=None)
    target = Path(target).expanduser()
    if target.is_dir():
        target = target / f"{identifier}{EXTENSION}"
    elif target.suffix != EXTENSION:
        target = target.with_name(target.name + EXTENSION)
    try:
        util.write_atomic(target.absolute(), json.dumps(document, ensure_ascii=False, indent=2) + "\n", 0o644)
    except OSError as error:
        raise NoctisError(f"Écriture impossible : {error}") from None
    return target.absolute()


def _drop_executable(options, where, dropped):
    for key in list(options):
        if _EXECUTABLE_OPTION.match(key):
            del options[key]
            dropped.append(f"{where}.{key}")
        elif isinstance(options[key], dict):
            _drop_executable(options[key], f"{where}.{key}", dropped)


def sanitize(document, allow_autostart=False):
    """Remove from an imported profile everything that could start a program. Returns what was removed."""
    dropped = []
    if allow_autostart:
        return dropped
    session = document.get("session")
    if isinstance(session, dict) and session.get("autostart"):
        dropped.append("session.autostart")
        session["autostart"] = []
    for index, widget in enumerate((document.get("shell") or {}).get("widgets") or []):
        if isinstance(widget.get("config"), dict):
            _drop_executable(widget["config"], f"shell.widgets[{index}].config", dropped)
    return dropped


def import_file(source, allow_autostart=False, force=False, identifier=None):
    source = Path(source).expanduser()
    if not source.is_file():
        raise NoctisError(f"Fichier introuvable : {source}")
    if source.stat().st_size > 256 * 1024:
        raise NoctisError("Fichier de profil trop volumineux (256 Kio au plus).")
    try:
        document = schema.parse(source.read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise NoctisError(f"Fichier de profil illisible : {error}") from None
    if identifier and isinstance(document, dict):
        document["id"] = check_id(identifier)
    errors = schema.validate(document)
    if errors:
        raise NoctisError(f"Profil refusé : {errors[0]}", errors=errors)
    _refuse_taken(document["id"], force)
    if document.get("extends"):
        if document["extends"] == document["id"]:
            raise NoctisError("Profil refusé : il hérite de lui-même.")
        location(document["extends"])
    dropped, warnings = sanitize(document, allow_autostart), []
    if dropped:
        warnings.append("Commandes retirées par sécurité : " + ", ".join(dropped))
    picture = (document.get("wallpaper") or {}).get("path")
    if picture and not paths.asset(picture).is_file():
        del document["wallpaper"]["path"]
        warnings.append("Fond d'écran absent de cette machine : celui par défaut sera utilisé.")
    file = paths.profiles_user() / f"{document['id']}.json"
    replaced = file.read_bytes() if file.is_file() else None
    _write_user(document)
    try:
        resolve(document["id"])
    except NoctisError:
        if replaced is None:
            file.unlink(missing_ok=True)
        else:
            util.write_atomic(file, replaced)
        raise
    return document, dropped, warnings

