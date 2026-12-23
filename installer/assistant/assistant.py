#!/usr/bin/python3
"""Noctis install assistant, started by %pre before Anaconda reads its configuration.

It only collects and validates choices, then writes a kickstart fragment. The destructive
work is done later by Anaconda, after the exact confirmation phrase has been typed here.

Exit codes: 0 the fragment was written, 10 the user chose to leave, 1 error.
"""
import ctypes
import curses
import json
import locale
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detect  # noqa: E402
import ksgen  # noqa: E402
from tui import Back, Screen  # noqa: E402

OUTPUT = os.environ.get("NOCTIS_KS_OUTPUT", "/tmp/noctis-include.ks")
PUBLIC = os.environ.get("NOCTIS_CHOICES_OUTPUT", "/tmp/noctis-choices.json")
MEDIA = os.environ.get("NOCTIS_MEDIA", "/run/install/repo/noctis")
ZONES = ["Europe/Zurich", "Europe/Paris", "Europe/Brussels", "Europe/Luxembourg", "Europe/Berlin", "Europe/London",
         "Europe/Madrid", "Europe/Rome", "Europe/Lisbon", "America/Montreal", "America/New_York", "America/Chicago",
         "America/Los_Angeles", "Asia/Tokyo", "Australia/Sydney", "UTC"]
ZONE_BY_LANG = {"fr_FR": 1, "fr_BE": 2, "de_DE": 4, "en_GB": 5, "es_ES": 6, "it_IT": 7, "fr_CA": 9, "en_US": 10}
WARNINGS = {
    "bitlocker": "Une partition Windows est protégée par BitLocker. Elle ne sera pas touchée, mais le changement de "
                 "démarrage peut faire demander la clé de récupération. Récupère-la AVANT de continuer sur "
                 "account.microsoft.com/devices/recoverykey et garde-la hors de cet ordinateur.",
    "hibernated": "Windows est en hibernation, ou le démarrage rapide est actif. Retourne dans Windows, désactive le "
                  "démarrage rapide (Options d'alimentation > Choisir l'action des boutons d'alimentation) puis "
                  "exécute « shutdown /s /t 0 ». Sans cela, n'ouvre jamais la partition Windows depuis Linux : tu "
                  "risquerais de perdre des données.",
    "hibernation-unknown": "L'état d'hibernation de Windows n'a pas pu être lu. Éteins Windows complètement "
                           "(« shutdown /s /t 0 ») avant d'installer.",
    "recovery": "Une partition de récupération existe sur ce disque. Elle sera conservée.",
    "fedora-loader": "Ce disque démarre déjà une Fedora. Noctis utilise le même dossier de démarrage (EFI/fedora) : "
                     "les fichiers de l'ancienne Fedora restent, mais son chargeur est remplacé. Elle se lancera "
                     "depuis le menu de Noctis, et non plus depuis celui du firmware. Une mise à jour de son "
                     "chargeur (shim, grub2) peut ensuite reprendre la place de celui de Noctis.",
}
NOTHING_CHANGED = "\n\nRien n'a été modifié."
WRONG_MODE = ("Mode de démarrage incompatible",
              "Cette clé a démarré dans un mode différent de celui du système déjà installé. Redémarre et choisis "
              "l'entrée correspondante de la clé dans le menu du firmware (UEFI pour un Windows récent).")
# In order of importance: only the first one is shown.
BLOCKERS = {
    "no-table": ("Pas de partitions sur ce disque",
                 "Contenu actuel : {contents}.\n\nCe mode s'installe dans l'espace libre d'un disque déjà partitionné. "
                 "Pour donner ce disque entier à Noctis, reviens en arrière et choisis « Noctis seul sur un disque » : "
                 "tout son contenu sera effacé."),
    "mbr-uefi": WRONG_MODE,
    "bios-gpt": WRONG_MODE,
    "fedora-encrypted": ("Fedora chiffrée sur ce disque",
                         "Ce disque démarre une Fedora et contient une partition chiffrée. Noctis utiliserait le même "
                         "dossier de démarrage (EFI/fedora) et la Fedora chiffrée ne pourrait plus démarrer.\n\n"
                         "Choisis un autre disque pour Noctis."),
    "esp-full": ("Partition EFI presque pleine",
                 "Il faut au moins 20 Mio libres dans la partition de démarrage EFI ({efi}). Sinon, ni Noctis ni "
                 "peut-être Windows ne démarreraient.\n\nFais de la place dans cette partition depuis le système "
                 "existant, ou choisis un autre disque."),
    "mbr-full": ("Aucune partition ne peut être ajoutée",
                 "Ce disque utilise l'ancienne table MBR, limitée à quatre partitions principales, et l'espace libre "
                 "n'est pas utilisable. Réduire un volume n'y changera rien.\n\nChoisis un autre disque, ou "
                 "sauvegarde puis supprime toi-même une partition dont tu n'as plus besoin."),
    "leftovers": ("Une installation de Noctis a été interrompue",
                  "Elle a déjà créé ces partitions : {leftovers}. Elles occupent l'espace que tu avais libéré. Ne "
                  "réduis pas Windows une seconde fois.\n\nSupprime seulement ces partitions, depuis la Gestion des "
                  "disques de Windows ou le mode expert de cette clé, puis recommence. Vérifie leur taille avant de "
                  "les supprimer."),
    "space": ("Espace libre insuffisant",
              "Le plus grand espace non partitionné fait {largest} ; il en faut au moins 40 Gio.\n\nDans Windows : "
              "clic droit sur Démarrer > Gestion des disques > clic droit sur C: > Réduire le volume. Laisse l'espace "
              "obtenu « non alloué », éteins complètement Windows, puis relance cette clé.\n\nNoctis ne réduit jamais "
              "une partition Windows à ta place."),
}


def hash_password(password):
    """yescrypt hash through the system libcrypt."""
    lib = ctypes.CDLL("libcrypt.so.2")
    lib.crypt_gensalt.restype = lib.crypt.restype = ctypes.c_char_p
    lib.crypt_gensalt.argtypes = [ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_int]
    lib.crypt.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    salt = lib.crypt_gensalt(b"$y$", 0, None, 0)
    result = lib.crypt(password.encode(), salt) if salt else None
    if not result or not result.startswith(b"$y$"):
        raise RuntimeError("password hashing failed")
    return result.decode()


def contents(disk):
    """One line describing what is on a disk. "vide" is only said of a disk without any known signature."""
    found = list(dict.fromkeys(disk["systems"]))
    whole, parts = disk["whole"], disk["partitions"]
    kinds = {"encrypted": "données chiffrées (LUKS)", "lvm": "volumes LVM", "raid": "membre d'un ensemble RAID"}
    if whole:
        kind = kinds.get(whole["role"]) or f"données au format {whole['fstype']}"
        found.append(kind + (f" « {whole['label']} »" if whole["label"] else "") + ", sans partition")
    if parts and not disk["systems"]:
        found.append(f"{len(parts)} partition(s), aucun système reconnu")
    for role, kind in kinds.items():
        names = [p["name"] for p in parts if p["role"] == role]
        if names:
            found.append(f"{kind} sur {', '.join(names)}")
    found += [f"démarrage de {name}" for name in detect.orphan_loaders(disk)]
    if disk["leftovers"]:
        found.append("installation de Noctis interrompue")
    return ", ".join(found) or "vide"


def partition_list(disk):
    return ", ".join(f"{p['name']} ({detect.human(p['size'])})" for p in disk["partitions"]
                     if p["name"] in disk["leftovers"])


def lost_loaders(choices):
    """Loaders of systems not found on the chosen disk that the installation removes: all of them when erasing,
    only Fedora's in free space mode, since Noctis replaces the EFI/fedora folder."""
    lost = detect.orphan_loaders(choices["disk"]) if choices["mode"] in ("erase", "free") else []
    return lost if choices["mode"] == "erase" else [name for name in lost if name == "Fedora"]


class Assistant:
    def __init__(self, screen):
        self.ui = screen
        self.c = {
            "mode": None, "lang": "fr_CH.UTF-8", "keyboard": "ch-fr", "source": "offline", "timezone": "Europe/Zurich",
            "hostname": "noctis", "bundles": ["dev", "virt", "security"], "graphics": "cinematic",
            "security": "daily", "boot_mode": "cinematic", "edition": "standard", "encrypt": True, "passphrase": "",
            "disk": None, "other_disks": [], "user": {"name": "", "gecos": "", "password_hash": ""},
        }
        self.light = detect.low_memory()
        if self.light:      # only other defaults: every choice stays available
            self.c.update(edition="lite", graphics="performance", boot_mode="performance", bundles=[])
        self.has_offline = os.path.isdir(os.path.join(MEDIA, "repo", "repodata"))

    def run(self):
        bold, dim = curses.A_BOLD, self.ui.dim
        firmware = "UEFI" if detect.is_uefi() else "BIOS hérité"
        secure = {True: "Secure Boot actif", False: "Secure Boot inactif", None: ""}[detect.secure_boot()]
        self.ui.welcome([("N O C T I S", bold), ("Fedora 45, après la tombée du jour", dim), ("", 0),
                         (" · ".join(x for x in (firmware, secure) if x), dim),
                         ("Aucun disque n'est modifié avant ta confirmation écrite.", 0), ("", 0),
                         ("Entrée pour commencer", bold)])
        steps = [self.language, self.keyboard, self.mode, self.source, self.disk, self.dual_boot, self.encryption,
                 self.identity, self.timezone, self.edition, self.profiles, self.bundles, self.summary]
        i, direction = 0, 1
        while i < len(steps):
            self.ui.step = (i + 1, len(steps))
            try:
                # A skipped step keeps the current direction, so "back" crosses it too.
                if steps[i]() != "skip":
                    direction = 1
            except Back:
                direction = -1
            i = max(0, i + direction)
        return self.c

    def language(self):
        ids = list(ksgen.LANGUAGES)
        n = self.ui.menu("Langue du système", [(v, "", True) for v in ksgen.LANGUAGES.values()],
                         selected=ids.index(self.c["lang"]), back=False)
        if ids[n] != self.c["lang"]:
            self.c["lang"] = ids[n]
            self.c["timezone"] = ZONES[ZONE_BY_LANG.get(ids[n][:5], 0)]

    def keyboard(self):
        ids = list(ksgen.KEYBOARDS)
        n = self.ui.menu("Disposition du clavier", [(v[0], "", True) for v in ksgen.KEYBOARDS.values()],
                         selected=ids.index(self.c["keyboard"]),
                         intro="Elle est appliquée tout de suite, et servira aussi à saisir la phrase de passe du "
                               "disque au démarrage.")
        self.c["keyboard"] = ids[n]
        detect.run("loadkeys", ksgen.KEYBOARDS[ids[n]][1])
        self.ui.form("Essaie ton clavier",
                     [{"id": "t", "label": "Tape z, y, des chiffres et des symboles pour vérifier"}],
                     lambda v: None, intro="Rien n'est enregistré. Échap pour choisir une autre disposition.")

    def mode(self):
        n = self.ui.menu("Que veux-tu installer ?", [
            ("Noctis seul sur un disque", "Efface le disque choisi. Confirmation écrite demandée.", True),
            ("À côté d'un système existant", "N'utilise que l'espace libre. Aucune partition n'est supprimée.", True),
            ("Mode expert", "Ouvre l'installateur Fedora complet (partitionnement manuel).", True),
            ("Quitter sans rien modifier", "Redémarre l'ordinateur.", True),
        ])
        if n == 3:
            raise SystemExit(10)
        self.c["mode"] = ("erase", "free", "expert")[n]

    def source(self):
        while True:
            self.ui.busy("Source des logiciels", "Vérification de la connexion aux dépôts Fedora…")
            net = detect.online()
            intro = "" if self.has_offline or net else (
                "Cette clé a besoin d'Internet pour installer Noctis. Branche un câble réseau ou connecte le Wi-Fi.")
            n = self.ui.menu("Source des logiciels", [
                ("Cette clé, sans Internet", "Version complète enregistrée sur la clé." if self.has_offline else
                 "Cette clé ne contient pas les paquets hors ligne.", self.has_offline),
                ("Internet, dernières versions", "Télécharge 2 à 5 Gio depuis les miroirs Fedora." if net else
                 "Aucune connexion aux dépôts Fedora.", net),
                ("Connecter un réseau Wi-Fi", "Pour l'installation par Internet.", True),
            ], intro=intro)
            if n < 2:
                self.c["source"] = ("offline", "online")[n]
                return
            try:
                self.wifi()
            except Back:
                pass

    def wifi(self):
        self.ui.busy("Wi-Fi", "Recherche des réseaux…")
        networks = detect.wifi_networks()
        if not networks:
            self.ui.message("Wi-Fi", "Aucun réseau trouvé. Branche un câble réseau, ou vérifie l'interrupteur Wi-Fi "
                                     "de l'ordinateur.")
            return
        n = self.ui.menu("Wi-Fi", [(x["ssid"], f"Signal {x['signal']} %, {x['security']}", True) for x in networks])
        password = ""
        if networks[n]["security"] != "ouvert":
            password = self.ui.form("Wi-Fi", [{"id": "p", "label": "Mot de passe du réseau", "secret": True}],
                                    lambda v: None)["p"]
        self.ui.busy("Wi-Fi", "Connexion en cours…")
        ok, detail = detect.wifi_connect(networks[n]["ssid"], password)
        self.ui.message("Wi-Fi", "Connecté." if ok else "La connexion a échoué.\n" + detail,
                        self.ui.good if ok else self.ui.alert)

    def disk(self):
        if self.c["mode"] == "expert":
            return "skip"
        self.ui.busy("Disques", "Analyse des disques en lecture seule…")
        found = detect.disks()
        items = [(f"{d['name']}   {d['model']}   {detect.human(d['size'])}",
                  contents(d) + (" · disque amovible" if d["removable"] else "")
                  + (" · trop petit" if d["too_small"] else "") + f" · série {d['serial'] or 'inconnue'}",
                  not d["too_small"]) for d in found]
        if not any(i[2] for i in items):
            self.ui.message("Disques", "Aucun disque d'au moins 40 Gio n'est disponible. La clé d'installation n'est "
                                       "jamais proposée. Si ton disque manque, vérifie que le contrôleur de stockage "
                                       "est en mode AHCI ou NVMe (pas RAID/RST) dans le firmware.", self.ui.alert)
            raise Back
        n = self.ui.menu("Sur quel disque ?", items, intro="La clé d'installation n'apparaît pas dans cette liste.")
        self.c["disk"] = found[n]
        self.c["other_disks"] = found[:n] + found[n + 1:]

    def loader_notes(self):
        """Effects on systems that are not on the chosen disk."""
        notes = []
        lost = lost_loaders(self.c)
        if lost:
            notes.append(f"Ce disque contient le chargeur de démarrage de : {', '.join(lost)}. Ce système n'a pas été "
                         "trouvé sur ce disque : s'il est installé sur un autre, il ne démarrera plus "
                         + ("après l'effacement." if self.c["mode"] == "erase" else
                            "après l'installation, car Noctis remplace ce chargeur (EFI/fedora)."))
        if detect.is_uefi() and any("Fedora" in d["loaders"] for d in self.c["other_disks"]):
            notes.append("Une Fedora démarre depuis un autre disque. Ses fichiers ne sont pas touchés, mais son entrée "
                         "« Fedora » du menu du firmware est remplacée par celle de Noctis. Pour la lancer, choisis "
                         "son disque dans ce menu.")
        return notes

    def dual_boot(self):
        if self.c["mode"] == "expert":
            return "skip"
        notes = self.loader_notes()
        if notes:
            self.ui.message("Autres systèmes", "\n\n".join(notes), self.ui.alert, back=True)
        if self.c["mode"] == "erase":
            return None if notes else "skip"
        disk = self.c["disk"]
        blockers, warnings, largest = detect.dual_boot_report(disk)
        for name, (title, text) in BLOCKERS.items():
            if name in blockers:
                self.ui.message(title, text.format(
                    contents=contents(disk), largest=detect.human(largest), leftovers=partition_list(disk),
                    efi=", ".join(p["name"] for p in disk["partitions"] if p["role"] == "esp")) + NOTHING_CHANGED,
                    self.ui.alert)
                raise Back
        if "fedora-loader" in warnings:
            warnings.remove("fedora-loader")
            self.ui.message("Fedora déjà installée", WARNINGS["fedora-loader"], self.ui.alert, back=True)
        notes = "\n\n".join(WARNINGS[w] for w in warnings)
        self.ui.message("Installation à côté de l'existant",
                        f"Contenu actuel : {contents(disk)}.\nEspace utilisé par Noctis : {detect.human(largest)} non "
                        "partitionnés.\nToutes les partitions actuelles sont conservées.\n\n"
                        + (notes or "Fais tout de même une sauvegarde de tes données importantes."), back=True)

    def encryption(self):
        if self.c["mode"] == "expert":
            return "skip"
        n = self.ui.menu("Chiffrement du disque", [
            ("Chiffrer (recommandé)", "LUKS2. Une phrase de passe est demandée à chaque démarrage.", True),
            ("Ne pas chiffrer", "Tes fichiers restent lisibles par toute personne ayant le disque en main.", True),
        ], selected=0 if self.c["encrypt"] else 1)
        self.c["encrypt"], self.c["passphrase"] = n == 0, ""
        if n:
            return

        def check(v):
            ksgen.check_passphrase(v["a"])
            if v["a"] != v["b"]:
                raise ValueError("Les deux saisies sont différentes.")
        self.c["passphrase"] = self.ui.form(
            "Phrase de passe du disque", [
                {"id": "a", "label": "Phrase de passe", "secret": True},
                {"id": "b", "label": "Encore une fois", "secret": True},
            ], check, intro="Quatre ou cinq mots sans rapport entre eux conviennent bien. Si tu l'oublies, les données "
                            "sont définitivement perdues : personne ne peut la retrouver.")["a"]

    def identity(self):
        if self.c["mode"] == "expert":
            return "skip"

        def check(v):
            ksgen.check_username(v["name"])
            ksgen.check_hostname(v["host"])
            if any(x in v["gecos"] for x in ":,\""):
                raise ValueError("Le nom affiché ne peut pas contenir : , ou \"")
            if len(v["p1"]) < ksgen.MIN_PASSWORD:
                raise ValueError(f"Le mot de passe doit contenir au moins {ksgen.MIN_PASSWORD} caractères.")
            if v["p1"] != v["p2"]:
                raise ValueError("Les deux mots de passe sont différents.")
        user = self.c["user"]
        v = self.ui.form("Ton compte", [
            {"id": "gecos", "label": "Nom affiché", "value": user["gecos"]},
            {"id": "name", "label": "Identifiant (minuscules)", "value": user["name"]},
            {"id": "host", "label": "Nom de l'ordinateur", "value": self.c["hostname"]},
            {"id": "p1", "label": "Mot de passe de session", "secret": True},
            {"id": "p2", "label": "Encore une fois", "secret": True},
        ], check, intro="Compte local avec droits d'administration. Aucun compte en ligne n'est nécessaire.")
        self.c["hostname"] = v["host"]
        self.c["user"] = {"name": v["name"], "gecos": v["gecos"] or v["name"], "password_hash": hash_password(v["p1"])}

    def timezone(self):
        if self.c["mode"] == "expert":
            return "skip"
        self.c["timezone"] = ZONES[self.ui.menu("Fuseau horaire", [(z, "", True) for z in ZONES],
                                                selected=ZONES.index(self.c["timezone"]))]

    def edition(self):
        ids = list(ksgen.EDITIONS)
        chosen = ids[self.ui.menu("Édition", [(v, "", True) for v in ksgen.EDITIONS.values()], selected=ids.index(self.c["edition"]), intro=(
            "Peu de mémoire sur cet ordinateur : « Lite » est conseillée. " if self.light else "")
            + "Même système et même sécurité. Pour changer plus tard : noctis edition apply.")]
        if chosen != self.c["edition"]:     # only other defaults for the next questions
            look = "performance" if chosen == "lite" else "cinematic"
            self.c.update(edition=chosen, graphics=look, boot_mode=look)

    def profiles(self):
        for key, title, options, intro in (
            ("graphics", "Apparence au premier démarrage", ksgen.GRAPHICS,
             ("Peu de mémoire sur cet ordinateur : « Ultra Performance », le profil le plus léger, est conseillé. "
              if self.light else "") + "Modifiable à tout moment, sans redémarrer ni fermer tes applications."),
            ("security", "Profil de sécurité", ksgen.SECURITY,
             "Indépendant de l'apparence. « Quotidien » convient à la plupart des usages."),
            ("boot_mode", "Expérience de démarrage", ksgen.BOOT_MODES,
             "Cinématique : le logo suit les vraies étapes du démarrage, sans délai ajouté."),
        ):
            ids = list(options)
            self.c[key] = ids[self.ui.menu(title, [(v, "", True) for v in options.values()], intro=intro,
                                           selected=ids.index(self.c[key]))]

    def bundles(self):
        self.c["bundles"] = self.ui.checklist(
            "Logiciels", list(ksgen.BUNDLES.items()), self.c["bundles"],
            intro="Le bureau, Firefox et KDE Plasma (session de secours) sont toujours installés. Aucun outil de "
                  "sécurité ne démarre tout seul.")

    def summary(self):
        c = self.c
        if c["mode"] == "expert":
            self.ui.message("Mode expert", "L'installateur Fedora va s'ouvrir. Choisis toi-même le disque et ton "
                                           "compte. Rien n'est écrit avant « Commencer l'installation ».", back=True)
            return
        d = c["disk"]
        lost = lost_loaders(c)
        phrase = ksgen.confirmation_phrase(c)

        def check(v):
            if v["ok"].strip() != phrase:
                raise ValueError(f"Pour continuer, écris exactement : {phrase}")
        self.ui.form("Dernière vérification", [
            {"id": "ok", "label": f"Écris {phrase} pour lancer l'installation"},
        ], check, rows=[
            ("Disque", f"{d['name']} · {d['model']} · {detect.human(d['size'])} · série {d['serial'] or 'inconnue'}"),
            ("Contenu actuel", contents(d)),
            ("Action", f"TOUT le contenu de {d['name']} sera effacé définitivement." if c["mode"] == "erase"
             else f"Seul l'espace libre de {d['name']} sera utilisé."),
            *([("Attention", f"le chargeur de démarrage de {', '.join(lost)} sera "
                + ("effacé aussi." if c["mode"] == "erase" else "remplacé."))] if lost else []),
            ("Chiffrement", "LUKS2" if c["encrypt"] else "aucun"),
            ("Compte", f"{c['user']['name']} sur {c['hostname']}"),
            ("Édition", ksgen.EDITIONS[c["edition"]].split(" : ")[0]),
            ("Logiciels", ("cette clé, hors ligne" if c["source"] == "offline" else "Internet")
             + f", {len(c['bundles'])} groupe(s) en plus du bureau"),
        ])


def layout(disk):
    whole = disk["whole"]
    return (disk["table"], whole and (whole["fstype"], whole["label"]),
            [(p["path"], p["size"]) for p in disk["partitions"]])


def recheck_disk(choices):
    """The disk must still be the one that was confirmed (same model, serial, size and content)."""
    if choices["mode"] == "expert":
        return
    wanted = choices["disk"]
    for d in detect.disks():
        if d["name"] == wanted["name"] and all(d[k] == wanted[k] for k in ("size", "serial", "model")):
            if layout(d) == layout(wanted):
                return
    raise ksgen.ChoiceError("Le disque confirmé a changé ou a disparu. Rien n'a été modifié.")


def load_answers(path):
    """Unattended test mode, enabled only by the kernel argument noctis.answers=LABEL:/file.

    The file must contain the same confirmation phrase that a person would type.
    """
    with open(path, encoding="utf-8") as f:
        choices = json.load(f)
    if choices["mode"] != "expert":
        found = detect.disks()
        matches = [d for d in found if d["name"] == choices["disk"]]
        if not matches:
            raise ksgen.ChoiceError(f"disk {choices['disk']} is not available")
        choices["disk"] = matches[0]
        choices["other_disks"] = [d for d in found if d is not matches[0]]
        if choices.pop("confirm", None) != ksgen.confirmation_phrase(choices):
            raise ksgen.ChoiceError("missing confirmation phrase")
        if choices["mode"] == "free" and detect.dual_boot_report(matches[0])[0]:
            raise ksgen.ChoiceError("the free space mode is not possible on this disk")
        choices["user"]["password_hash"] = hash_password(choices["user"].pop("password"))
    return choices


def package_lists(choices):
    texts = []
    names = ["base", "desktop"] + choices["bundles"]
    if choices.get("edition", "standard") != "standard":
        names.append("editions/" + choices["edition"])
    for name in names:
        with open(os.path.join(MEDIA, "packages", name + ".list"), encoding="utf-8") as f:
            texts.append(f.read())
    return texts


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv):
    locale.setlocale(locale.LC_ALL, "")
    if len(argv) == 3 and argv[1] == "--answers":
        choices = load_answers(argv[2])
    else:
        os.environ.setdefault("ESCDELAY", "25")
        choices = curses.wrapper(lambda s: Assistant(Screen(s, "NOCTIS  installation")).run())
    recheck_disk(choices)
    text = ksgen.render(choices, package_lists(choices))
    write_private(OUTPUT, text)
    write_private(PUBLIC, json.dumps(ksgen.public_choices(choices), indent=2) + "\n")


if __name__ == "__main__":
    try:
        main(sys.argv)
    except KeyboardInterrupt:
        sys.exit(10)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, KeyError) as e:
        print(f"Noctis: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
