"""Argument parser, dispatcher and output of the "noctis" command (docs/CONTRACTS.md section 3).

Every command returns (document, text). With --json the document is printed on stdout, alone; without
it the text is. Progress and errors go to stderr. Exit codes: 0 done, 1 failed, 2 wrong usage,
3 authorisation refused.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__, paths, util
from .errors import NoctisError, UsageError

SWITCH = ("on", "off")
_SELINUX = {"enforcing": "actif (enforcing)", "permissive": "permissif : il ne bloque rien", "disabled": "désactivé"}
_FIREWALL = {"running": "actif", "stopped": "arrêté"}

# argparse takes its sentences from gettext, and Python ships no French catalogue.
_FRENCH = {
    "usage: ": "Utilisation : ",
    "positional arguments": "arguments",
    "%(heading)s:": "%(heading)s :",
    "show this help message and exit": "afficher cette aide",
    "show program's version number and exit": "afficher la version",
    "the following arguments are required: %s": "il manque : %s",
    "unrecognized arguments: %s": "arguments inconnus : %s",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s : %(message)s",
    "invalid choice: %(value)r (choose from %(choices)s)": "« %(value)s » n'est pas possible (au choix : %(choices)s)",
    "invalid choice: %(value)r, maybe you meant %(closest)r? (choose from %(choices)s)":
        "« %(value)s » n'est pas possible, peut-être « %(closest)s » ? (au choix : %(choices)s)",
    "invalid %(type)s value: %(value)r": "valeur non valide : %(value)r",
    "expected one argument": "une valeur est attendue",
    "expected at least one argument": "au moins une valeur est attendue",
    "expected at most one argument": "une seule valeur est attendue",
    "not allowed with argument %s": "incompatible avec %s",
    "one of the arguments %s is required": "il faut l'un de ces arguments : %s",
}


def _translate(text):
    return _FRENCH.get(text, text)


class Parser(argparse.ArgumentParser):
    def __init__(self, *arguments, **options):
        options.setdefault("allow_abbrev", False)
        super().__init__(*arguments, **options)

    def error(self, message):
        raise UsageError(message, usage=self.format_usage().strip())


# Shared pieces --------------------------------------------------------------------------------

def _own_account():
    """Personal settings written by sudo would land in the home directory of root."""
    if os.geteuid() == 0 and (os.environ.get("SUDO_UID") or os.environ.get("PKEXEC_UID")):
        raise NoctisError("Cette commande règle votre compte : lancez-la sans sudo.")


def _table(rows, gap=2):
    rows = [[str(cell) for cell in row] for row in rows]
    if not rows:
        return ""
    widths = [max(len(row[index]) if index < len(row) else 0 for row in rows) for index in range(max(map(len, rows)))]
    return "\n".join((" " * gap).join(cell.ljust(widths[index]) for index, cell in enumerate(row)).rstrip() for row in rows)


def _yes(value, unknown="inconnu"):
    return unknown if value is None else "oui" if value else "non"


def _with_warnings(text, document):
    return "\n".join([text, *(f"Attention : {warning}" for warning in document.get("warnings") or [])])


def _change(reason, edit, merge=False, show=True):
    """Edit the user state, apply it, then update the wallpaper and the terminals of the session.

    edit(document) may return warnings. Returns (result of the engine, state document).
    """
    from . import engine, profiles, session, state
    _own_account()
    with util.lock():
        document = state.load()
        document.setdefault("graphics_profile", state.system_default())
        try:
            previous = profiles.resolve(state.current_profile(document))
        except NoctisError:
            previous = None
        edit(document)
        result = engine.activate(document, reason, merge=merge)
    if show:
        result["warnings"] += _draw(result["profile"], document)
    session.follow_profile(previous, result["profile"])
    return result, document


def _draw(profile, document):
    """The look is already applied when this runs: a wallpaper problem is only a warning."""
    from . import wallpaper
    try:
        wallpaper.show(profile, document, fade=not wallpaper.still_only(profile))
    except NoctisError as error:
        return [error.message]
    return []


# Summary --------------------------------------------------------------------------------------

def status(_):
    from . import edition, security, state, theme, update
    updates = update.cached()
    document = {"edition": edition.current(), "profile": state.current_profile(), "scheme": theme.current()["scheme"], "security": security.state(),
                "updates": {"available": updates["available"], "security": updates["security"], "last_check": updates["last_check"]},
                "version": __version__}
    live = document["security"]
    vpn = live.get("vpn") or {}
    pending = "jamais recherchées (noctis update check)" if updates["available"] is None else \
        f"{updates['available']} disponibles, dont {updates['security']} de sécurité"
    return document, _table([
        ("Édition", document["edition"]),
        ("Profil graphique", document["profile"]),
        ("Sécurité", security.name_of(live["profile"])),
        ("SELinux", _SELINUX.get(live.get("selinux"), "inconnu")),
        ("Pare-feu", _FIREWALL.get(live.get("firewall"), "inconnu")),
        ("Réseau", "coupé par l'arrêt d'urgence" if live.get("network_cut") else "autorisé"),
        ("VPN", vpn.get("name") or ("actif" if vpn.get("active") else "aucun")),
        ("Mises à jour", pending)])


# Graphics profiles ----------------------------------------------------------------------------

def profile_list(_):
    from . import profiles, state
    rows = profiles.listing()
    return {"profiles": rows, "current": state.current_profile()}, _table(
        [("*" if row["active"] else " ", row["id"], row["name"], "intégré" if row["builtin"] else "personnel",
          "" if row["valid"] else f"non valide : {row['error']}") for row in rows])


def profile_current(_):
    from . import profiles, state
    profile = profiles.resolve(state.current_profile())
    return {"id": profile["id"], "profile": profile}, f"{profile['id']} ({profile['name']})"


def profile_show(arguments):
    from . import profiles
    profile = profiles.resolve(arguments.id)
    return {"id": profile["id"], "profile": profile}, json.dumps(profile, ensure_ascii=False, indent=2)


def profile_apply(arguments):
    from . import profiles, state
    profiles.resolve(arguments.id)

    def edit(document):
        document["graphics_profile"] = arguments.id
        document.pop("profile_before_boot", None)
    # The settings window applies the active profile again after each edit.
    again = state.current_profile() == arguments.id
    result, _ = _change(f"profile apply {arguments.id}", edit, merge=again)
    document = {"id": arguments.id, "name": result["profile"]["name"], "changed": result["changed"], "verified": result["verified"],
                "rollback": result["rollback"], "warnings": result["warnings"]}
    return document, _with_warnings(f"Profil « {document['name']} » appliqué.", document)


def profile_rollback(arguments):
    from . import engine, profiles, session, state
    _own_account()
    with util.lock():
        point = arguments.point or next((item["id"] for item in engine.points()), None)
        if point is None:
            raise NoctisError("Aucun état précédent à restaurer.")
        reason = next((item["reason"] for item in engine.points() if item["id"] == point), "")
        try:
            previous = profiles.resolve(state.current_profile())
        except NoctisError:
            previous = None
        identifier = engine.restore(point)
        document = state.load()
    profile = profiles.resolve(identifier)
    warnings = _draw(profile, document)
    session.follow_profile(previous, profile)
    answer = {"id": identifier, "point": point, "undone": reason, "warnings": warnings}
    return answer, _with_warnings(f"Retour à l'état précédent : profil « {profile['name']} »" + (f" (annulé : {reason})." if reason else "."), answer)


def profile_new(arguments):
    from . import profiles
    _own_account()
    with util.lock():
        document = profiles.create(arguments.id, arguments.source, arguments.name, arguments.extend)
    return {"id": document["id"], "name": document["name"], "path": str(profiles.location(document["id"]))}, \
        f"Profil « {document['name']} » créé : {paths.display(profiles.location(document['id']))}"


def profile_delete(arguments):
    from . import profiles
    _own_account()
    with util.lock():
        profiles.delete(arguments.id)
    return {"id": arguments.id}, f"Profil {arguments.id} supprimé."


def _edit_profile(identifier, pairs, reason):
    from . import engine, profiles, state
    _own_account()
    warnings, active = [], False
    with util.lock():
        document, previous = profiles.set_values(identifier, pairs)
        settings = state.load()
        active = state.current_profile(settings) == identifier
        if active:
            try:
                settings.setdefault("graphics_profile", identifier)
                result = engine.activate(settings, reason, merge=True)
            except NoctisError:
                util.write_json(paths.profiles_user() / f"{identifier}.json", previous)
                raise
            warnings = result["warnings"]
    if active:
        warnings = warnings + _draw(result["profile"], settings)
    return {"id": identifier, "name": document["name"], "applied": active, "warnings": warnings}


def profile_set(arguments):
    values = [arguments.path, arguments.value, *arguments.more]
    if len(values) % 2:
        raise UsageError("Chaque réglage a besoin d'une valeur : noctis profile set <id> <chemin> <valeur> [<chemin> <valeur>…]")
    answer = _edit_profile(arguments.id, list(zip(values[::2], values[1::2])), f"profile set {arguments.id}")
    return answer, _with_warnings(f"Profil « {answer['name']} » modifié" + (" et appliqué." if answer["applied"] else "."), answer)


def profile_rename(arguments):
    name = " ".join(arguments.name.split())
    answer = _edit_profile(arguments.id, [("name", json.dumps(name))], f"profile rename {arguments.id}")
    return answer, _with_warnings(f"Profil renommé « {answer['name']} ».", answer)


def profile_export(arguments):
    from . import profiles
    file = profiles.export(arguments.id, arguments.file)
    return {"id": arguments.id, "path": str(file)}, f"Profil exporté : {paths.display(file)}"


def profile_import(arguments):
    from . import profiles
    _own_account()
    with util.lock():
        document, dropped, warnings = profiles.import_file(arguments.file, arguments.allow_autostart, arguments.force, arguments.identifier)
    answer = {"id": document["id"], "name": document["name"], "removed": dropped, "warnings": warnings}
    return answer, _with_warnings(f"Profil « {document['name']} » importé. Pour l'utiliser : noctis profile apply {document['id']}", answer)


# Security, network, VPN -----------------------------------------------------------------------

def _security_text(live):
    from . import security
    vpn = live.get("vpn") or {}
    lines = [("Niveau", security.name_of(live["profile"])), ("SELinux", _SELINUX.get(live.get("selinux"), "inconnu")),
             ("Pare-feu", _FIREWALL.get(live.get("firewall"), "inconnu")),
             ("Réseau coupé", _yes(live.get("network_cut"))), ("VPN", vpn.get("name") or ("actif" if vpn.get("active") else "aucun")),
             ("Coupe-circuit VPN", _yes(vpn.get("killswitch"))),
             ("Contrôle USB", {None: "inconnu", "off": "inactif", "on": "actif"}.get(live.get("usbguard"), live.get("usbguard")))]
    return _with_warnings(_table(lines), live)


def security_list(_):
    from . import security
    rows = security.definitions()
    return {"current": security.configured(), "profiles": rows}, "\n".join(
        f"{'*' if row['active'] else ' '} {row['id']} : {row['name']}\n    {row['description']}" for row in rows)


def security_current(_):
    from . import security
    live = security.state(refresh=True)
    return live, _security_text(live)


def security_apply(arguments):
    from . import security
    live = security.apply(arguments.id)
    return live, f"Niveau de sécurité appliqué : {security.name_of(live['profile'])}\n{_security_text(live)}"


def _checks_text(document):
    return "\n".join(f"  {'ok   ' if row['ok'] else 'échec'} {row['label']}" + (f" ({row['detail']})" if row["detail"] else "")
                     for row in document.get("checks", []))


def net_kill(_):
    from . import security
    document = security.cut()
    return document, f"Réseau coupé et vérifié.\n{_checks_text(document)}\nPour revenir : noctis net restore"


def net_restore(_):
    from . import security
    document = security.restore()
    return document, _with_warnings(f"Réseau rétabli.\n{_checks_text(document)}", document)


def net_status(_):
    from . import security
    document = security.network_status()
    rows = [(item["name"], {"wifi": "Wi-Fi", "ethernet": "câble", "tunnel": "tunnel", "virtual": "virtuelle"}[item["type"]],
             "active" if item["up"] else "inactive") for item in document["interfaces"]]
    radio = [(item["type"], "radio", "coupée" + (" par un interrupteur" if item["hardware"] else "") if item["blocked"] else "allumée")
             for item in document["radios"]]
    head = "Réseau coupé par l'arrêt d'urgence." if document.get("network_cut") else "Réseau autorisé."
    return document, "\n".join(filter(None, (head, _table(rows + radio), "Route par défaut : " + (", ".join(document["default_routes"]) or "aucune"))))


def vpn_list(_):
    from . import security
    document = security.vpn_listing()
    text = _table([("*" if item["active"] else " ", item["name"], item["type"]) for item in document["vpns"]])
    return document, text or "Aucun VPN configuré. Import : nmcli connection import type wireguard file <fichier.conf>"


def vpn_up(arguments):
    from . import security
    document = security.vpn_up(arguments.name, arguments.ask)
    return document, f"VPN connecté : {(document.get('vpn') or {}).get('name') or arguments.name}"


def vpn_down(arguments):
    from . import security
    return security.vpn_down(arguments.name), "VPN déconnecté."


def vpn_killswitch(arguments):
    from . import security
    document = security.killswitch(arguments.state == "on")
    return document, "Coupe-circuit activé : sans VPN, rien ne sort." if (document.get("vpn") or {}).get("killswitch") else "Coupe-circuit désactivé."


def vpn_status(_):
    from . import security
    vpn = dict(security.state().get("vpn") or {"active": False, "name": None, "killswitch": None})
    return vpn, _table([("VPN", vpn.get("name") or ("actif" if vpn.get("active") else "aucun")), ("Coupe-circuit", _yes(vpn.get("killswitch")))])


# Wallpaper ------------------------------------------------------------------------------------

def wallpaper_set(arguments):
    from . import profiles, state, wallpaper
    _own_account()
    target = arguments.profile or state.current_profile()
    profiles.resolve(target)
    chosen = []
    if target != state.current_profile():
        with util.lock():
            document = state.load()
            chosen.append(wallpaper.choose(document, target, arguments.path, arguments.monitor))
            state.save(document)
        return {"current": chosen[0], "profile": target, "monitor": arguments.monitor, "warnings": []}, \
            f"Fond d'écran enregistré pour le profil {target}."
    result, _ = _change("wallpaper set", lambda document: chosen.append(wallpaper.choose(document, target, arguments.path, arguments.monitor)), merge=True)
    answer = {"current": chosen[0], "profile": target, "monitor": arguments.monitor, "warnings": result["warnings"]}
    return answer, _with_warnings(f"Fond d'écran : {paths.display(chosen[0])}", answer)


def wallpaper_next(_):
    from . import profiles, state, wallpaper
    chosen = []

    def edit(document):
        profile = profiles.resolve(state.current_profile(document))
        chosen.append(wallpaper.choose(document, profile["id"], wallpaper.following(profile, document)))
    result, _ = _change("wallpaper next", edit, merge=True)
    answer = {"current": chosen[0], "warnings": result["warnings"]}
    return answer, _with_warnings(f"Fond d'écran : {paths.display(chosen[0])}", answer)


def _wallpaper_context():
    from . import profiles, state
    document = state.load()
    return profiles.resolve(state.current_profile(document)), document


def wallpaper_list(arguments):
    from . import wallpaper
    profile, document = _wallpaper_context()
    rows, current = wallpaper.library(), wallpaper.choices(profile, document).get("*")
    if arguments.thumbnails:
        rows = wallpaper.thumbnails(rows)
    return {"wallpapers": rows, "current": current}, _table(
        [("*" if row["path"] == current else " ", row["name"], {"image": "image", "gif": "animé", "video": "vidéo"}[row["type"]],
          paths.display(row["path"])) for row in rows])


def wallpaper_pause(arguments):
    from . import wallpaper
    _own_account()
    wallpaper.pause(arguments.paused)
    return {"paused": arguments.paused}, "Fond animé en pause." if arguments.paused else "Fond animé relancé."


def wallpaper_status(_):
    from . import wallpaper
    document = wallpaper.status(*_wallpaper_context())
    rows = [("Fond d'écran", paths.display(document["current"]) if document["current"] else "aucun"), ("En pause", _yes(document["paused"])),
            ("Pause sur batterie", _yes(document["pause_on_battery"])),
            ("Diaporama", f"toutes les {document['slideshow_minutes']} min" if document["slideshow_minutes"] else "non")]
    rows += [(item["monitor"], paths.display(item["path"])) for item in document["outputs"]]
    return document, _table(rows)


def wallpaper_settings(arguments):
    from . import state, wallpaper
    if arguments.slideshow is not None or arguments.pause_on_battery:
        _own_account()
        if arguments.slideshow is not None and not 0 <= arguments.slideshow <= 1440:
            raise UsageError("Le diaporama change l'image toutes les 1 à 1440 minutes ; 0 l'arrête.")
        with util.lock():
            document = state.load()
            document.setdefault("graphics_profile", state.system_default())
            if arguments.slideshow is not None:
                document["wallpaper"]["slideshow_minutes"] = arguments.slideshow
            if arguments.pause_on_battery:
                document["wallpaper"]["pause_on_battery"] = arguments.pause_on_battery == "on"
            state.save(document)
        wallpaper.poke("refresh")
    document = wallpaper.status(*_wallpaper_context())
    answer = {key: document[key] for key in ("slideshow_minutes", "pause_on_battery")}
    return answer, _table([("Diaporama", f"toutes les {answer['slideshow_minutes']} min" if answer["slideshow_minutes"] else "non"),
                           ("Pause sur batterie", _yes(answer["pause_on_battery"]))])


# Theme ----------------------------------------------------------------------------------------

def _theme_answer(warnings, message):
    from . import theme
    answer = {**theme.status(), "warnings": warnings}
    return answer, _with_warnings(message, answer)


def _theme(reason, message, **changes):
    from . import state, theme
    result, _ = _change(reason, lambda document: theme.choose(document, state.current_profile(document), **changes), merge=True, show=False)
    return _theme_answer(result["warnings"], message)


def theme_show(_):
    from . import theme
    document = theme.status()
    return document, _table([(key, value) for key, value in document.items() if key not in ("chosen", "tokens")])


def theme_from_wallpaper(arguments):
    from . import media
    image = None
    if arguments.path:
        file = Path(arguments.path).expanduser().absolute()
        if media.kind(file) is None:
            raise NoctisError(f"Image illisible ou absente : {file}")
        image = str(file)
    return _theme("theme from-wallpaper", "Couleurs tirées du fond d'écran.", palette="wallpaper", accent=None, image=image)


def theme_set_scheme(arguments):
    return _theme("theme set-scheme", f"Apparence {'sombre' if arguments.scheme == 'dark' else 'claire'}.", scheme=arguments.scheme)


def theme_set_accent(arguments):
    from . import theme
    accent = theme.check_accent(arguments.color)
    document, _ = _theme("theme set-accent", "", accent=accent)
    adjusted = "" if document["accent"] == accent else f" (ajustée en {document['accent']} pour rester lisible)"
    return document, _with_warnings(f"Couleur d'accent : {accent}{adjusted}", document)


def theme_set_palette(arguments):
    message = "Palette neutre." if arguments.palette == "mono" else "Palette tirée du fond d'écran."
    return _theme("theme set-palette", message, palette=arguments.palette, accent=None, image=None)


def _look(reason, message, **changes):
    from . import theme
    result, _ = _change(reason, lambda document: theme.choose_look(document, **changes), merge=True, show=False)
    if not any(name.startswith("theme/") for name in result["changed"]):
        theme.reload_programs(theme.current()["scheme"])
    return _theme_answer(result["warnings"], message)


def theme_set_icons(arguments):
    from . import theme
    name = theme.check_icons(arguments.name)
    return _look("theme set-icons", "Icônes par défaut." if name == "auto" else f"Icônes : {name}", icons=name)


def theme_set_fonts(arguments):
    from . import theme
    wanted = {key: value for key, value in (("font_ui", arguments.ui), ("font_mono", arguments.mono)) if value is not None}
    if not wanted:
        raise UsageError("Précisez --ui et/ou --mono.")
    for family in wanted.values():
        theme.check_font(family)
    return _look("theme set-fonts", "Polices appliquées.", **wanted)


def theme_reset(_):
    from . import state, theme

    def edit(document):
        document["theme"].pop(state.current_profile(document), None)
        document.pop("look", None)
        theme.forget_applied()
    result, _ = _change("theme reset", edit, show=False)
    return _theme_answer(result["warnings"], "Couleurs, icônes et polices du profil rétablies.")


# Editions -------------------------------------------------------------------------------------

def edition_list(_):
    from . import edition
    rows = edition.listing()
    return {"editions": rows, "current": edition.current(), "advised": edition.advised()}, _table(
        [("*" if row["active"] else " ", row["id"], row["description"], "conseillée ici" if row["advised"] else "") for row in rows])


def edition_current(_):
    from . import edition
    document = edition.definition(edition.current())
    return {"id": document["id"], "name": document["name"], "advised": edition.advised()}, f"{document['id']} ({document['name']})"


def edition_apply(arguments):
    from . import edition, state
    answer = edition.apply_system(arguments.id)
    warnings = list(answer.get("warnings") or [])
    # The profile belongs to the account: root has none, the owner applies it from the session.
    if os.geteuid() != 0:
        try:
            result, _ = _change(f"edition apply {arguments.id}", lambda document: edition.follow(document, arguments.id))
            warnings += result["warnings"]
        except NoctisError as error:
            warnings.append(error.message)
    document = {"id": arguments.id, "previous": answer.get("previous"), "profile": state.current_profile() if os.geteuid() != 0 else None,
                "reboot_required": bool(answer.get("reboot_required")), "warnings": warnings}
    text = f"Édition « {edition.definition(arguments.id)['name']} » appliquée."
    if document["reboot_required"]:
        text += "\nRedémarrez quand vous voulez : la mémoire compressée change de réglage au démarrage."
    return document, _with_warnings(text, document)


# Boot and branding ----------------------------------------------------------------------------

def _boot_text(document):
    names = {"fedora": "Fedora", "windows": "Windows", "saved": "dernier système démarré"}
    return _table([("Mode", "animé" if document["mode"] == "cinematic" else "performance"),
                   ("Délai du menu", "inconnu" if document["timeout"] is None else f"{document['timeout']} s"), ("Par défaut", names[document["default"]])])


def boot_status(_):
    from . import boot
    document = boot.status()
    return document, _boot_text(document)


def boot_mode(arguments):
    from . import boot
    document = boot.set_mode(arguments.mode)
    return document, f"{_boot_text(document)}\nVisible au prochain démarrage."


def boot_menu(arguments):
    from . import boot
    document = boot.set_menu(arguments.timeout, arguments.default)
    return document, _boot_text(document)


def _refresh_brand(document):
    """The lock screen and fastfetch show the name: they are generated per user."""
    from . import engine, state
    if os.geteuid() == 0 or not state.path().is_file():
        return document
    try:
        with util.lock():
            engine.activate(state.load(), "brand", keep_point=False)
    except NoctisError as error:
        document["warnings"] = [*(document.get("warnings") or []), error.message]
    return document


def brand_show(_):
    from . import branding
    document = branding.show()
    return document, _table([("Nom", document["name"]), ("Devise", document["tagline"]), ("Logo", document["logo"]), ("Accent", document["accent"])])


def brand_set_name(arguments):
    from . import branding
    document = _refresh_brand(branding.set_name(arguments.name))
    return document, _with_warnings(f"Le système s'appelle maintenant « {document['name']} ».", document)


def brand_set_logo(arguments):
    from . import branding
    document = _refresh_brand(branding.set_logo(arguments.file))
    return document, _with_warnings("Logo remplacé.", document)


def brand_set_avatar(arguments):
    from . import branding
    _own_account()
    document = branding.set_avatar(arguments.file)
    return document, _with_warnings(f"Image du compte : {paths.display(document['path'])}", document)


# Modules --------------------------------------------------------------------------------------

def module_list(_):
    from . import catalog
    rows = sorted(catalog.listing(), key=lambda row: (row["category"], row["name"].lower()))
    lines, category = [], None
    for row in rows:
        if row["category"] != category:
            category = row["category"]
            lines.append(f"{category}")
        lines.append(f"  {'*' if row['installed'] else ' '} {row['id']} : {row['name']}" + (f" ({row['size_hint']})" if row["size_hint"] else ""))
    return {"modules": rows}, "\n".join(lines) or "Aucun module disponible."


def module_info(arguments):
    from . import catalog
    row = catalog.info(arguments.id)
    return row, f"{catalog.summary(row)}\n  Installé  : {_yes(row['installed'])}"


def _steps_text(document):
    return "\n".join(f"  {index}. {step}" for index, step in enumerate(document.get("steps") or [], 1))


def module_install(arguments):
    from . import catalog
    row = catalog.info(arguments.id)
    if row["kind"] in catalog.USER:
        _own_account()
    if row["kind"] != "docs" and not (arguments.yes or arguments.json):
        util.progress(catalog.summary(row))
        if not util.confirm("Installer ce module ?"):
            if not sys.stdin.isatty():
                raise UsageError("Confirmation impossible sans terminal : ajoutez --yes après avoir lu « noctis module info ».")
            raise NoctisError("Installation annulée.")
    document = catalog.install(arguments.id)
    text = f"{row['name']} est installé." if document["installed"] else f"{row['name']} s'installe à la main :"
    if document.get("reboot_required"):
        text += " Redémarrez pour terminer."
    return document, "\n".join(filter(None, (text, _steps_text(document))))


def module_remove(arguments):
    from . import catalog
    row = catalog.info(arguments.id)
    if row["kind"] in catalog.USER:
        _own_account()
    if row["kind"] != "docs" and not (arguments.yes or arguments.json) and not util.confirm(f"Retirer {row['name']} ?"):
        if not sys.stdin.isatty():
            raise UsageError("Confirmation impossible sans terminal : ajoutez --yes.")
        raise NoctisError("Retrait annulé.")
    document = catalog.remove(arguments.id)
    text = f"{row['name']} est retiré." if row["kind"] != "docs" else f"{row['name']} a été installé à la main, il se retire de même."
    return document, text


# Backups --------------------------------------------------------------------------------------

def backup_snapshot(arguments):
    from . import backup
    document = backup.create_snapshot(" ".join(arguments.description))
    return document, f"Instantané créé : n° {document['id']}" if document["id"] is not None else "Instantané créé."


def backup_list(arguments):
    from . import backup
    document = {"snapshots": None, "configs": backup.configurations()}
    if arguments.admin:
        document["snapshots"] = backup.snapshots()
    elif os.geteuid() == 0:
        try:
            document["snapshots"] = backup.snapshots()
        except NoctisError as error:
            document["snapshots_error"] = error.message
    else:
        # Asked when a page opens: a password dialog there would be a surprise.
        document["snapshots_error"] = "La liste des instantanés demande une autorisation : noctis backup list --admin"
    lines = ["Configuration personnelle"]
    lines.append(_table([(f"  {row['id']}", row["date"].replace("T", " "), row["reason"]) for row in document["configs"]]) or "  aucune")
    lines.append("Instantanés du système")
    if document["snapshots"] is None:
        lines.append(f"  {document['snapshots_error']}")
    else:
        lines.append(_table([(f"  {row['id']}", row["date"].replace("T", " "), row["description"]) for row in document["snapshots"]]) or "  aucun")
    return document, "\n".join(lines)


def backup_config(arguments):
    from . import backup
    _own_account()
    answer = {"warnings": []}
    answer["id"] = backup.archive(" ".join(arguments.description) or "Sauvegarde manuelle", warnings=answer["warnings"])
    return answer, _with_warnings(f"Configuration sauvegardée : {answer['id']}", answer)


def backup_restore_config(arguments):
    from . import backup
    _own_account()
    document = backup.restore_configuration(arguments.id)
    profile, choices = _wallpaper_context()
    document["warnings"] = [*(document.get("warnings") or []), *_draw(profile, choices)]
    text = f"Configuration restaurée, profil « {profile['name']} »."
    if document.get("previous"):
        text += f" L'état d'avant est conservé : {document['previous']}"
    return document, _with_warnings(text, document)


def backup_restore_snapshot(arguments):
    from . import backup
    if not (arguments.yes or arguments.json) and not util.confirm(f"Revenir à l'instantané n° {arguments.id} au prochain démarrage ?"):
        if not sys.stdin.isatty():
            raise UsageError("Confirmation impossible sans terminal : ajoutez --yes.")
        raise NoctisError("Restauration annulée.")
    document = backup.restore_snapshot(arguments.id)
    return document, _with_warnings("Système restauré. Redémarrez pour l'utiliser.", document)


def backup_external(arguments):
    from . import backup
    document = backup.external(arguments.target, arguments.password_file, arguments.include, quiet=arguments.json)
    added = document.get("bytes_added")
    text = f"Sauvegarde terminée dans {document['path']}" + (f" ({util.human_size(added)} ajoutés)" if isinstance(added, (int, float)) else "")
    return document, _with_warnings(text, document)


# Updates --------------------------------------------------------------------------------------

def _update_text(document):
    if document["available"] is None:
        return "Aucune recherche faite : noctis update check"
    lines = [f"{document['available']} mises à jour, dont {document['security']} de sécurité (recherche du {document['last_check'][:16].replace('T', ' ')})"
             if document["available"] else "Le système est à jour."]
    lines.append(_table([("  !" if row["security"] else "  ", row["name"], row["version"]) for row in document["packages"]]))
    if document.get("reboot_required"):
        lines.append("Un redémarrage est nécessaire.")
    return "\n".join(filter(None, lines))


def update_check(_):
    from . import update
    document = update.check()
    return document, _update_text(document)


def update_status(_):
    from . import update
    document = update.status()
    return document, _update_text(document)


def update_apply(arguments):
    from . import update
    document = update.apply(arguments.offline)
    if document.get("offline_scheduled"):
        text = "Mises à jour téléchargées : elles s'installent au prochain redémarrage (sudo dnf5 offline reboot)."
    else:
        text = "Mises à jour installées." + (" Redémarrez pour terminer." if document.get("reboot_required") else "")
    return document, _with_warnings(text, document)


def update_auto(arguments):
    from . import update
    document = update.auto_status() if arguments.state == "status" else update.set_automatic(arguments.state == "on")
    return document, "Mises à jour de sécurité automatiques : " + ("actives" if document["auto"] else "inactives" if document["available"] else "non installées")


# Diagnostic and configuration -----------------------------------------------------------------

def doctor(arguments):
    from . import doctor as checks
    known = [item[0] for item in checks.CHECKS]
    unknown = [name for name in arguments.only or [] if name not in known]
    if unknown:
        raise UsageError(f"Contrôle inconnu : {', '.join(unknown)}. Possibles : {', '.join(known)}")
    document = checks.run(arguments.only, (lambda name: util.progress(f"{name}…")) if sys.stderr.isatty() and not arguments.json else None)
    colour = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    marks = {"ok": ("ok   ", "32"), "warn": ("avis ", "33"), "fail": ("échec", "31"), "unknown": ("?    ", "2")}
    width, lines = max((len(row["name"]) for row in document["checks"]), default=0), []
    for row in document["checks"]:
        mark, code = marks[row["status"]]
        lines.append(f"{f'\033[{code}m{mark}\033[0m' if colour else mark} {row['name'].ljust(width)}  {row['message']}")
        if row["hint"]:
            lines.append(f"{'':{width + 8}}Conseil : {row['hint']}")
        if row.get("root_detail"):
            lines.append(f"{'':{width + 8}}{row['root_detail']}")
    total = document["summary"]
    lines.append(f"\n{total['ok']} en ordre, {total['warn']} avis, {total['fail']} échecs, {total['unknown']} indéterminés")
    if arguments.strict and total["fail"]:
        raise NoctisError(f"{total['fail']} contrôles en échec.", text="\n".join(lines), **document)
    return document, "\n".join(lines)


def config_validate(_):
    from . import configuration
    document = configuration.validate()
    if not document["valid"]:
        raise NoctisError(document["errors"][0], **document)
    return document, "Configuration valide." + ("" if document["hyprland_checked"] else " (Hyprland absent ou session root : sa partie n'a pas été vérifiée)")


def config_reset(arguments):
    from . import configuration, state
    _own_account()
    document = configuration.reset(arguments.component)
    profile = document.pop("_profile")
    document["warnings"] = [*document["warnings"], *_draw(profile, state.load())]
    text = f"Réglages par défaut rétablis ({arguments.component})."
    if document["previous"]:
        text += f" Pour annuler : noctis backup restore-config {document['previous']}"
    if document["copies"]:
        text += f"\nAnciens fichiers conservés : {', '.join(document['copies'])}"
    return document, _with_warnings(text, document)


# Session --------------------------------------------------------------------------------------

def session_prepare(_):
    from . import session
    _own_account()
    document = session.prepare()
    return document, _with_warnings(f"Fichiers de session prêts (profil {document['profile']}).", document)


def session_start(_):
    from . import session
    document = session.start()
    return document, _with_warnings("Session ouverte." if document["started"] else "Session déjà ouverte : rien à faire.", document)


def session_tiles(arguments):
    from . import session
    if arguments.action == "sync":
        document = session.sync_tiles()
    elif arguments.action == "status":
        document = session.tiles_status()
    else:
        enabled = not session.tiles_enabled() if arguments.action == "toggle" else arguments.action == "open"
        document = session.set_tiles(enabled)
    text = "Terminaux de session activés" if document["enabled"] else "Terminaux de session désactivés"
    if document.get("open"):
        text += (" : " if document["enabled"] else ", restent ouverts ceux où vous avez un shell : ") + ", ".join(document["open"])
    return document, text


def _tool(name, *options, json_output=False):
    """Scripts of the desktop, kept in one place. They replace this process, unless JSON is expected."""
    program = paths.share() / "hypr/bin" / name
    if not os.access(program, os.X_OK):
        raise NoctisError(f"Programme absent : {program}")
    command = [str(program), *options]
    if not json_output:
        sys.stdout.flush()
        sys.stderr.flush()
        os.execv(command[0], command)
    result = util.run(command, timeout=None)
    if result.returncode != 0:
        raise NoctisError(util.last_line(result.stderr, f"{name} a renvoyé le code {result.returncode}"))
    return {}, ""


def session_menu(arguments):
    return _tool("noctis-power-menu", json_output=arguments.json)


def capture(arguments):
    return _tool("noctis-capture", arguments.area, *(["--edit"] if arguments.edit else []), json_output=arguments.json)


def wallpaperd(_):
    from . import wallpaperd as daemon
    _own_account()
    daemon.main()
    return {}, ""


def welcome(arguments):
    from . import session
    _own_account()
    document = session.welcome({"status": None, "done": True, "reset": False}[arguments.action])
    return document, "Assistant de bienvenue : " + ("terminé" if document["done"] else "à faire")


# Parser ---------------------------------------------------------------------------------------

def build():
    parser = Parser(prog="noctis", description="Profils graphiques, thèmes, sécurité et entretien de Noctis.",
                    epilog="Toutes les commandes acceptent --json. Codes de sortie : 0 réussi, 1 échec, 2 mauvaise utilisation, 3 autorisation refusée.")
    parser.add_argument("--version", action="version", version=f"noctis {__version__}", help="afficher la version")
    parser.add_argument("--json", action="store_true", help="réponse en JSON sur la sortie standard")
    commands = parser.add_subparsers(title="commandes", metavar="<commande>", dest="command", required=True, parser_class=Parser)

    def command(name, text, handler, parent=commands):
        entry = parent.add_parser(name, help=text, description=text)
        entry.set_defaults(handler=handler)
        return entry

    def group(name, text):
        entry = commands.add_parser(name, help=text, description=text)
        children = entry.add_subparsers(title="actions", metavar="<action>", dest="verb", required=True, parser_class=Parser)
        return lambda action, about, handler: command(action, about, handler, children)

    command("status", "résumé de l'état du système", status)

    add = group("profile", "profils graphiques")
    add("list", "lister les profils", profile_list)
    add("current", "profil actif", profile_current)
    add("show", "contenu complet d'un profil", profile_show).add_argument("id")
    add("apply", "appliquer un profil", profile_apply).add_argument("id")
    add("rollback", "revenir à l'état précédent", profile_rollback).add_argument("point", nargs="?", help="point de restauration (noctis backup list)")
    entry = add("new", "créer un profil à partir d'un autre", profile_new)
    entry.add_argument("id")
    entry.add_argument("--from", dest="source", required=True, metavar="ID", help="profil de départ")
    entry.add_argument("--name", metavar="NOM", help="nom affiché")
    entry.add_argument("--extend", action="store_true", help="ne garder que les différences : le nouveau profil suit son parent")
    add("delete", "supprimer un profil personnel", profile_delete).add_argument("id")
    entry = add("set", "modifier un profil personnel", profile_set)
    entry.add_argument("id")
    entry.add_argument("path", metavar="chemin", help="par exemple hyprland.rounding")
    entry.add_argument("value", metavar="valeur", help="JSON ; null revient à la valeur du parent")
    entry.add_argument("more", metavar="chemin valeur", nargs="*", help="autres réglages")
    entry = add("rename", "renommer un profil personnel", profile_rename)
    entry.add_argument("id")
    entry.add_argument("name", metavar="nom")
    entry = add("export", "écrire un profil dans un fichier", profile_export)
    entry.add_argument("id")
    entry.add_argument("file", metavar="fichier")
    entry = add("import", "ajouter un profil reçu", profile_import)
    entry.add_argument("file", metavar="fichier")
    entry.add_argument("--allow-autostart", action="store_true", help="garder les programmes que le profil veut démarrer")
    entry.add_argument("--force", action="store_true", help="remplacer un profil personnel du même nom")
    entry.add_argument("--id", dest="identifier", metavar="ID", help="importer sous un autre identifiant")

    add = group("security", "niveaux de sécurité")
    add("list", "lister les niveaux", security_list)
    add("current", "état actuel", security_current)
    add("apply", "changer de niveau", security_apply).add_argument("id", choices=("daily", "secure-network", "lockdown"))

    add = group("net", "coupure d'urgence du réseau")
    add("kill", "couper toutes les liaisons et les radios", net_kill)
    add("restore", "rétablir le réseau", net_restore)
    add("status", "interfaces, radios et routes", net_status)

    add = group("vpn", "réseaux privés virtuels")
    add("list", "lister les VPN", vpn_list)
    entry = add("up", "connecter un VPN", vpn_up)
    entry.add_argument("name", metavar="nom")
    entry.add_argument("--ask", action="store_true", help="demander les mots de passe dans ce terminal")
    add("down", "déconnecter", vpn_down).add_argument("name", metavar="nom", nargs="?")
    add("killswitch", "bloquer tout trafic hors VPN", vpn_killswitch).add_argument("state", choices=SWITCH)
    add("status", "état du VPN", vpn_status)

    add = group("wallpaper", "fonds d'écran")
    entry = add("set", "choisir un fond d'écran", wallpaper_set)
    entry.add_argument("path", metavar="fichier")
    entry.add_argument("--monitor", metavar="ÉCRAN", help="pour un seul écran")
    entry.add_argument("--profile", metavar="ID", help="pour un autre profil que l'actif")
    add("next", "fond d'écran suivant", wallpaper_next)
    add("list", "lister les fonds d'écran", wallpaper_list).add_argument("--thumbnails", action="store_true", help="préparer les aperçus")
    add("pause", "mettre en pause le fond animé", wallpaper_pause).set_defaults(paused=True)
    add("resume", "relancer le fond animé", wallpaper_pause).set_defaults(paused=False)
    add("status", "ce qui est affiché", wallpaper_status)
    entry = add("settings", "diaporama et pause sur batterie", wallpaper_settings)
    entry.add_argument("--slideshow", type=int, metavar="MINUTES", help="changer d'image régulièrement, 0 pour arrêter")
    entry.add_argument("--pause-on-battery", choices=SWITCH)

    add = group("theme", "couleurs, icônes et polices")
    add("show", "palette actuelle", theme_show)
    add("status", "palette actuelle", theme_show)
    add("from-wallpaper", "tirer les couleurs d'une image", theme_from_wallpaper).add_argument("path", metavar="image", nargs="?")
    add("set-scheme", "mode sombre ou clair", theme_set_scheme).add_argument("scheme", choices=("dark", "light"))
    add("set-accent", "couleur d'accent", theme_set_accent).add_argument("color", metavar="couleur", help="#rrggbb")
    add("set-palette", "palette neutre ou du fond d'écran", theme_set_palette).add_argument("palette", choices=("mono", "wallpaper"))
    add("set-icons", "thème d'icônes", theme_set_icons).add_argument("name", metavar="nom", help="nom du thème, ou auto")
    entry = add("set-fonts", "polices de l'interface et des terminaux", theme_set_fonts)
    entry.add_argument("--ui", metavar="POLICE", help="famille installée, ou auto")
    entry.add_argument("--mono", metavar="POLICE", help="famille installée, ou auto")
    add("reset", "revenir aux couleurs du profil", theme_reset)

    add = group("edition", "édition complète ou légère")
    add("list", "lister les éditions", edition_list)
    add("current", "édition active", edition_current)
    add("apply", "changer d'édition", edition_apply).add_argument("id", choices=("standard", "lite"))

    add = group("boot", "démarrage de la machine")
    add("mode", "animation ou démarrage rapide", boot_mode).add_argument("mode", choices=("cinematic", "performance"))
    entry = add("menu", "menu de démarrage", boot_menu)
    entry.add_argument("--timeout", type=int, metavar="SECONDES")
    entry.add_argument("--default", choices=("fedora", "windows", "saved"))
    add("status", "réglages du démarrage", boot_status)

    add = group("brand", "nom et logo affichés")
    add("show", "identité actuelle", brand_show)
    add("set-name", "changer le nom affiché", brand_set_name).add_argument("name", metavar="nom")
    add("set-logo", "changer le logo", brand_set_logo).add_argument("file", metavar="svg", help="fichier SVG, ou default")
    add("set-avatar", "image du compte", brand_set_avatar).add_argument("file", metavar="image")

    add = group("module", "logiciels facultatifs")
    add("list", "lister les modules", module_list)
    add("info", "source, clé et contenu d'un module", module_info).add_argument("id")
    for name, text, handler in (("install", "installer un module", module_install), ("remove", "retirer un module", module_remove)):
        entry = add(name, text, handler)
        entry.add_argument("id")
        entry.add_argument("--yes", "-y", action="store_true", help="ne pas demander de confirmation")

    add = group("backup", "sauvegardes")
    add("snapshot", "créer un instantané du système", backup_snapshot).add_argument("description", nargs="+")
    add("list", "lister les sauvegardes", backup_list).add_argument("--admin", action="store_true", help="avec les instantanés du système")
    add("config", "sauvegarder la configuration personnelle", backup_config).add_argument("description", nargs="*")
    add("restore-config", "restaurer la configuration personnelle", backup_restore_config).add_argument("id")
    entry = add("restore-snapshot", "ramener le système à un instantané", backup_restore_snapshot)
    entry.add_argument("id")
    entry.add_argument("--yes", "-y", action="store_true", help="ne pas demander de confirmation")
    entry = add("external", "sauvegarde chiffrée (restic) sur un autre support", backup_external)
    entry.add_argument("target", metavar="destination", help="dossier ou dépôt restic (sftp:…)")
    entry.add_argument("--password-file", metavar="FICHIER", help="sinon restic demande le mot de passe")
    entry.add_argument("--include", metavar="DOSSIER", action="append", help="au lieu du dossier personnel (répétable)")

    add = group("update", "mises à jour")
    add("check", "interroger les dépôts", update_check)
    add("status", "résultat de la dernière recherche", update_status)
    add("apply", "installer les mises à jour", update_apply).add_argument("--offline", action="store_true", help="installer au prochain redémarrage")
    add("auto", "mises à jour de sécurité automatiques", update_auto).add_argument("state", choices=(*SWITCH, "status"))

    entry = command("doctor", "contrôles de sécurité, de confidentialité et de santé", doctor)
    entry.add_argument("--only", metavar="CONTRÔLE", action="append", help="un seul contrôle (répétable)")
    entry.add_argument("--strict", action="store_true", help="code de sortie 1 si un contrôle échoue")

    add = group("config", "configuration personnelle")
    add("validate", "vérifier les profils et Hyprland", config_validate)
    add("reset", "revenir aux réglages par défaut", config_reset).add_argument("component", metavar="élément", help="theme, wallpaper, shell, hypr, kitty, btop, cava, fastfetch, rofi, gtk, qt ou all")

    add = group("session", "session Hyprland")
    add("prepare", "écrire les fichiers générés avant l'ouverture", session_prepare)
    add("start", "ouvrir les terminaux et les programmes du profil", session_start)
    add("menu", "menu d'alimentation", session_menu)
    add("tiles", "terminaux de session", session_tiles).add_argument("action", choices=("open", "close", "toggle", "status", "sync"))

    entry = command("capture", "capture d'écran", capture)
    entry.add_argument("area", metavar="zone", choices=("screen", "region", "window"), help="screen, region ou window")
    entry.add_argument("--edit", action="store_true", help="annoter avant d'enregistrer")
    command("welcome", "assistant de bienvenue", welcome).add_argument("action", choices=("status", "done", "reset"))
    command("wallpaperd", "service du fond animé (lancé par la session)", wallpaperd)
    return parser


def _split_json(argv):
    """--json is accepted at any position, before a "--"."""
    end = argv.index("--") if "--" in argv else len(argv)
    head = [item for item in argv[:end] if item != "--json"]
    return head + argv[end:], len(head) != end


def _print(document, stream=None):
    print(json.dumps(document, ensure_ascii=False), file=stream or sys.stdout, flush=True)


def _fail(error, as_json):
    data = dict(error.data)
    text, usage = data.pop("text", None), data.pop("usage", None)
    if as_json:
        _print({**data, "ok": False, "error": error.message})
        return error.code
    if text:
        print(text, flush=True)
    print(f"noctis : {error.message}", file=sys.stderr)
    for other in (data.get("errors") or [])[1:]:
        print(f"  {other}", file=sys.stderr)
    if usage:
        print(usage, file=sys.stderr)
    return error.code


def main(argv=None):
    argv, as_json = _split_json(list(sys.argv[1:] if argv is None else argv))
    argparse._ = _translate
    try:
        if not argv:
            parser = build()
            if as_json:
                raise UsageError("Commande manquante.")
            parser.print_help(sys.stderr)
            return UsageError.code
        arguments = build().parse_args(argv)
        arguments.json = as_json
        document, text = arguments.handler(arguments)
        if as_json:
            _print({**document, "ok": True})
        elif text:
            print(text, flush=True)
        return 0
    except NoctisError as error:
        return _fail(error, as_json)
    except KeyboardInterrupt:
        print("", file=sys.stderr)
        return 130
    except BrokenPipeError:
        # The reader left (noctis … | head): not an error, and nothing more can be written.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    except Exception as error:
        if os.environ.get("NOCTIS_DEBUG"):
            import traceback
            traceback.print_exc()
        return _fail(NoctisError(f"Erreur inattendue ({type(error).__name__} : {error}). Détails : NOCTIS_DEBUG=1 noctis …"), as_json)
