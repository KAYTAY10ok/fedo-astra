"""Validation of graphics profiles (docs/CONTRACTS.md section 4).

Unknown keys are refused: a profile can come from someone else, and a typo must not be ignored.
"""
import json
import re

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
HEX = re.compile(r"#[0-9a-fA-F]{6}")
LAYOUTS = ("dwindle", "master", "scrolling", "monocle")
ANIMATIONS = ("cinematic", "smooth", "snappy", "minimal", "off")
PALETTES = ("mono", "wallpaper")
# Accepted by Hyprland 0.57 for decoration.blur.variant.
BLURS = ("kawase", "haze", "acrylic", "prism", "water", "aurora", "drops", "heat_shimmer", "fluid_jar", "ripple", "frost")


def _control(text):
    return any(ord(char) < 32 or ord(char) == 127 for char in text)


class Text:
    def __init__(self, maximum=200, pattern=None, nullable=False, hint=None):
        self.maximum, self.pattern, self.nullable, self.hint = maximum, pattern, nullable, hint

    def check(self, value, where, errors):
        if value is None and self.nullable:
            return
        if not isinstance(value, str):
            errors.append(f"{where} : texte attendu")
        elif len(value) > self.maximum:
            errors.append(f"{where} : {self.maximum} caractères au plus")
        elif _control(value):
            errors.append(f"{where} : caractères de contrôle interdits")
        elif self.pattern and not re.fullmatch(self.pattern, value):
            errors.append(f"{where} : {self.hint or 'valeur non valide'}")


class Number:
    def __init__(self, low, high, integer=False):
        self.low, self.high, self.integer = low, high, integer

    def check(self, value, where, errors):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
            errors.append(f"{where} : nombre attendu")
        elif self.integer and not isinstance(value, int):
            errors.append(f"{where} : nombre entier attendu")
        elif not self.low <= value <= self.high:
            errors.append(f"{where} : doit être compris entre {self.low} et {self.high}")


class Flag:
    def check(self, value, where, errors):
        if not isinstance(value, bool):
            errors.append(f"{where} : true ou false attendu")


class Choice:
    def __init__(self, *values):
        self.values = values

    def check(self, value, where, errors):
        if value not in self.values or isinstance(value, (bool, list, dict)):
            errors.append(f"{where} : valeurs possibles : {', '.join(map(str, self.values))}")


class Table:
    def __init__(self, **fields):
        self.fields = fields

    def check(self, value, where, errors):
        if not isinstance(value, dict):
            errors.append(f"{where or 'profil'} : objet attendu")
            return
        for key, item in value.items():
            path = f"{where}.{key}" if where else str(key)
            if key in self.fields:
                self.fields[key].check(item, path, errors)
            else:
                errors.append(f"{path} : clé inconnue")


class Items:
    def __init__(self, item, maximum):
        self.item, self.maximum = item, maximum

    def check(self, value, where, errors):
        if not isinstance(value, list):
            errors.append(f"{where} : liste attendue")
        elif len(value) > self.maximum:
            errors.append(f"{where} : {self.maximum} éléments au plus")
        else:
            for index, item in enumerate(value):
                self.item.check(item, f"{where}[{index}]", errors)


class Options:
    """Free settings of a widget: a small tree of plain values, interpreted by the shell only."""

    def check(self, value, where, errors, depth=0):
        if isinstance(value, dict) and depth < 3:
            if len(value) > 40:
                errors.append(f"{where} : trop d'options")
            for key, item in value.items():
                if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}", key):
                    errors.append(f"{where} : nom d'option non valide")
                else:
                    self.check(item, f"{where}.{key}", errors, depth + 1)
        elif depth == 0:
            errors.append(f"{where} : objet attendu")
        elif isinstance(value, list) and depth < 3 and len(value) <= 40:
            for index, item in enumerate(value):
                self.check(item, f"{where}[{index}]", errors, depth + 1)
        elif isinstance(value, str):
            Text(400).check(value, where, errors)
        elif not (value is None or isinstance(value, (bool, int, float))):
            errors.append(f"{where} : valeur non prise en charge")


_identifier = Text(48, ID.pattern, hint="minuscules, chiffres et tirets uniquement")

PROFILE = Table(
    schema=Choice(1),
    id=_identifier,
    name=Text(60),
    description=Text(400),
    extends=Text(48, ID.pattern, nullable=True, hint="identifiant de profil attendu"),
    hyprland=Table(
        layout=Choice(*LAYOUTS),
        gaps_in=Number(0, 60, integer=True),
        gaps_out=Number(0, 120, integer=True),
        border_size=Number(0, 8, integer=True),
        rounding=Number(0, 40, integer=True),
        active_opacity=Number(0.3, 1.0),
        inactive_opacity=Number(0.3, 1.0),
        fullscreen_opacity=Number(0.3, 1.0),
        terminal_opacity=Number(0.2, 1.0),
        blur=Table(enabled=Flag(), variant=Choice(*BLURS), size=Number(1, 20, integer=True), passes=Number(1, 6, integer=True), noise=Number(0, 1),
                   contrast=Number(0, 2), brightness=Number(0, 2), vibrancy=Number(0, 1)),
        shadow=Table(enabled=Flag(), range=Number(0, 100, integer=True), render_power=Number(1, 4, integer=True)),
        animations=Choice(*ANIMATIONS),
        dim_inactive=Flag(),
        float_by_default=Flag(),
    ),
    shell=Table(
        bar=Table(enabled=Flag(), style=Text(32, ID.pattern), position=Choice("top", "bottom", "left", "right"), autohide=Flag()),
        dock=Table(enabled=Flag(), autohide=Flag(), size=Number(24, 128, integer=True), position=Choice("bottom", "left", "right", "top")),
        widgets=Items(Table(id=_identifier, enabled=Flag(), monitor=Text(64, r"\*|[A-Za-z0-9 ._-]+"), x=Number(0, 1), y=Number(0, 1),
                            w=Number(0, 1), h=Number(0, 1), config=Options()), 40),
        animations=Flag(),
        monitor_refresh_ms=Number(250, 60000, integer=True),
    ),
    wallpaper=Table(path=Text(1024, r"/.+", hint="chemin absolu attendu"), fps_limit=Number(5, 240, integer=True), pause_when_covered=Flag()),
    theme=Table(scheme=Choice("dark", "light"), palette=Choice(*PALETTES), accent=Text(7, HEX.pattern, hint="couleur #rrggbb attendue")),
    session=Table(layout_preset=Text(48, ID.pattern, nullable=True), autostart=Items(Text(400), 20)),
)


def validate(document):
    """Return the list of problems of one profile file (empty when valid)."""
    errors = []
    PROFILE.check(document, "", errors)
    if isinstance(document, dict):
        for key in ("schema", "id", "name"):
            if key not in document:
                errors.append(f"{key} : clé obligatoire absente")
        if document.get("name") == "":
            errors.append("name : ne peut pas être vide")
        widgets = (document.get("shell") or {}).get("widgets") if isinstance(document.get("shell"), dict) else None
        for index, widget in enumerate(widgets if isinstance(widgets, list) else []):
            if isinstance(widget, dict) and "id" not in widget:
                errors.append(f"shell.widgets[{index}].id : clé obligatoire absente")
    return errors


def parse(text, limit=256 * 1024):
    """Parse untrusted JSON: size limit, no duplicate keys, no NaN or Infinity."""
    if len(text) > limit:
        raise ValueError("fichier trop volumineux")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"clé en double : {key}")
            result[key] = value
        return result

    def constant(name):
        raise ValueError(f"valeur interdite : {name}")

    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
    except RecursionError:
        raise ValueError("structure trop profonde") from None
