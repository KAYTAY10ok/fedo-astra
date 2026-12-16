"""Small full-screen text interface (curses), usable on the Linux console and over serial."""
import curses
import textwrap


class Back(Exception):
    """The user wants to return to the previous step."""


MOON = [
    "      _..._    ",
    "    .::'   `.  ",
    "   :::       : ",
    "   :::       : ",
    "   `::.     .' ",
    "     `':..-'   ",
]


class Screen:
    def __init__(self, stdscr, title):
        self.s = stdscr
        self.title = title
        self.step = (0, 0)
        curses.raw()
        stdscr.keypad(True)
        self.cursor(False)
        self.dim = self.alert = self.good = curses.A_NORMAL
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_RED, -1)
            curses.init_pair(2, curses.COLOR_GREEN, -1)
            self.alert = curses.color_pair(1) | curses.A_BOLD
            self.good = curses.color_pair(2) | curses.A_BOLD
            self.dim = curses.A_DIM

    @staticmethod
    def cursor(visible):
        try:
            curses.curs_set(1 if visible else 0)
        except curses.error:
            pass

    @property
    def size(self):
        return self.s.getmaxyx()

    def put(self, y, x, text, attr=curses.A_NORMAL):
        h, w = self.size
        if 0 <= y < h and x < w - 1:
            try:
                self.s.addnstr(y, x, text, w - x - 1, attr)
            except curses.error:
                pass

    def frame(self, heading, hint):
        self.s.erase()
        h, w = self.size
        self.width = min(88, w - 4)
        self.left = max(2, (w - self.width) // 2)
        self.put(1, self.left, self.title, curses.A_BOLD)
        if self.step[1]:
            progress = f"{self.step[0]} / {self.step[1]}"
            self.put(1, self.left + self.width - len(progress), progress, self.dim)
        self.put(2, self.left, "─" * self.width, self.dim)
        self.put(4, self.left, heading, curses.A_BOLD)
        self.put(h - 2, self.left, hint, self.dim)
        return 6

    def paragraph(self, y, text, attr=curses.A_NORMAL):
        for raw in text.split("\n"):
            for line in textwrap.wrap(raw, self.width, drop_whitespace=True) or [""]:
                self.put(y, self.left, line, attr)
                y += 1
        return y

    def table(self, y, rows):
        """Two aligned columns, long values are wrapped under the second one."""
        pad = max(len(k) for k, _ in rows) + 3
        for key, value in rows:
            self.put(y, self.left, key, self.dim)
            for line in textwrap.wrap(value, self.width - pad) or [""]:
                self.put(y, self.left + pad, line)
                y += 1
        return y

    def key(self):
        names = {curses.KEY_UP: "up", curses.KEY_DOWN: "down", curses.KEY_NPAGE: "pgdn", curses.KEY_PPAGE: "pgup",
                 curses.KEY_HOME: "home", curses.KEY_END: "end", curses.KEY_RESIZE: "resize"}
        while True:
            try:
                k = self.s.get_wch()
            except curses.error:
                continue
            if k in ("\n", "\r", curses.KEY_ENTER):
                return "enter"
            if k == "\x1b":
                return "esc"
            if k in ("\x7f", "\b", curses.KEY_BACKSPACE):
                return "backspace"
            if k == "\t":
                return "down"
            if k in names:
                return names[k]
            if isinstance(k, str) and k.isprintable():
                return ("char", k)

    def welcome(self, lines):
        while True:
            self.s.erase()
            h, w = self.size
            y = max(1, h // 2 - 9)
            for row in MOON:
                self.put(y, (w - 15) // 2, row, curses.A_BOLD)
                y += 1
            y += 1
            for text, attr in lines:
                self.put(y, max(0, (w - len(text)) // 2), text, attr)
                y += 1
            if self.key() == "enter":
                return

    def menu(self, heading, items, intro="", selected=0, back=True):
        """items: list of (label, detail, enabled). Returns the chosen index."""
        enabled = [i for i, item in enumerate(items) if item[2]]
        if not enabled:
            raise ValueError("menu without an enabled item")
        if selected not in enabled:
            selected = enabled[0]
        details = any(item[1] for item in items)
        while True:
            y = self.frame(heading, "↑ ↓ choisir    Entrée valider" + ("    Échap retour" if back else ""))
            if intro:
                y = self.paragraph(y, intro) + 1
            rows = max(2, (self.size[0] - y - 3) // (2 if details else 1))
            top = max(0, min(selected - rows // 2, len(items) - rows))
            for i in range(top, min(top + rows, len(items))):
                label, detail, ok = items[i]
                attr = curses.A_REVERSE if i == selected else (curses.A_NORMAL if ok else self.dim)
                self.put(y, self.left, f" {label} ".ljust(self.width), attr)
                y += 1
                if details:
                    self.put(y, self.left + 3, detail, self.dim)
                    y += 1
            k = self.key()
            pos = enabled.index(selected)
            if k == "enter":
                return selected
            if k == "esc" and back:
                raise Back
            if k == "down":
                selected = enabled[(pos + 1) % len(enabled)]
            elif k == "up":
                selected = enabled[(pos - 1) % len(enabled)]
            elif k == "home":
                selected = enabled[0]
            elif k == "end":
                selected = enabled[-1]
            elif k == "pgdn":
                selected = enabled[min(pos + rows, len(enabled) - 1)]
            elif k == "pgup":
                selected = enabled[max(pos - rows, 0)]
            elif isinstance(k, tuple):
                match = [i for i in enabled if items[i][0].lower().startswith(k[1].lower())]
                if match:
                    selected = ([i for i in match if i > selected] or match)[0]

    def checklist(self, heading, items, checked, intro=""):
        """items: list of (id, label). Returns the checked ids in the original order."""
        checked, pos = set(checked), 0
        while True:
            y = self.frame(heading, "↑ ↓ choisir    Espace cocher    Entrée valider    Échap retour")
            if intro:
                y = self.paragraph(y, intro) + 1
            for i, (ident, label) in enumerate(items):
                mark = "[x]" if ident in checked else "[ ]"
                self.put(y, self.left, f" {mark} {label} ".ljust(self.width),
                         curses.A_REVERSE if i == pos else curses.A_NORMAL)
                y += 1
            k = self.key()
            if k == "enter":
                return [ident for ident, _ in items if ident in checked]
            if k == "esc":
                raise Back
            if k == "down":
                pos = (pos + 1) % len(items)
            elif k == "up":
                pos = (pos - 1) % len(items)
            elif k == ("char", " "):
                checked ^= {items[pos][0]}

    def form(self, heading, fields, check, intro="", rows=()):
        """fields: list of dicts {id, label, value, secret}. check(values) raises ValueError."""
        values = {f["id"]: f.get("value", "") for f in fields}
        pos, error = 0, ""
        while True:
            y = self.frame(heading, "Entrée champ suivant / valider    ↑ ↓ changer de champ    Échap retour")
            if rows:
                y = self.table(y, rows) + 1
            if intro:
                y = self.paragraph(y, intro) + 1
            place = (0, 0)
            for i, f in enumerate(fields):
                self.put(y, self.left, f["label"], curses.A_BOLD if i == pos else self.dim)
                value = values[f["id"]]
                shown = ("*" * len(value) if f.get("secret") else value)[-(self.width - 4):]
                self.put(y + 1, self.left, (" " + shown).ljust(self.width), curses.A_UNDERLINE)
                if i == pos:
                    place = (y + 1, self.left + 1 + len(shown))
                y += 3
            if error:
                self.paragraph(y, error, self.alert)
            self.cursor(True)
            try:
                self.s.move(*place)
            except curses.error:
                pass
            k = self.key()
            self.cursor(False)
            ident = fields[pos]["id"]
            if k == "esc":
                raise Back
            if k == "enter":
                if pos < len(fields) - 1:
                    pos += 1
                    continue
                try:
                    check(values)
                    return values
                except ValueError as e:
                    error = str(e)
            elif k == "down":
                pos = (pos + 1) % len(fields)
            elif k == "up":
                pos = (pos - 1) % len(fields)
            elif k == "backspace":
                values[ident] = values[ident][:-1]
            elif isinstance(k, tuple):
                values[ident] += k[1]
                error = ""

    def message(self, heading, text, attr=curses.A_NORMAL, back=False):
        while True:
            y = self.frame(heading, "Entrée continuer" + ("    Échap retour" if back else ""))
            self.paragraph(y, text, attr)
            k = self.key()
            if k == "enter":
                return
            if k == "esc" and back:
                raise Back

    def busy(self, heading, text):
        y = self.frame(heading, "Patiente…")
        self.paragraph(y, text)
        self.s.refresh()
