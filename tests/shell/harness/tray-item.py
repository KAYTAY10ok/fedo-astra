"""Publishes one StatusNotifierItem with a small menu, and prints what the shell asks of it."""
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

ITEM, MENU = "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
ROWS = {1: {"label": "_Afficher la fenêtre"}, 2: {"label": "Synchroniser", "toggle-type": "checkmark", "toggle-state": dbus.Int32(1)},
        3: {"type": "separator"}, 4: {"label": "Compte", "children-display": "submenu"}, 5: {"label": "Indisponible", "enabled": False},
        6: {"label": "Quitter"}, 41: {"label": "Se reconnecter"}, 42: {"label": "Se déconnecter"}}
TREE = {0: [1, 2, 3, 4, 5, 6], 4: [41, 42]}


def node(identifier, depth):
    below = [dbus.Struct(node(child, depth - 1), signature="ia{sv}av", variant_level=1) for child in TREE.get(identifier, [])] if depth else []
    return dbus.Int32(identifier), dbus.Dictionary(ROWS.get(identifier, {}), signature="sv"), dbus.Array(below, signature="v")


class Properties(dbus.service.Object):
    @dbus.service.method(dbus.PROPERTIES_IFACE, "ss", "v")
    def Get(self, interface, name):
        return self.values[name]

    @dbus.service.method(dbus.PROPERTIES_IFACE, "s", "a{sv}")
    def GetAll(self, interface):
        return self.values


class Item(Properties):
    values = {"Category": "ApplicationStatus", "Id": "synchro", "Title": "Synchronisation", "Status": "Active", "IconName": sys.argv[1] if len(sys.argv) > 1 else "foot",
              "ItemIsMenu": False, "Menu": dbus.ObjectPath("/Menu")}

    @dbus.service.method(ITEM, "ii")
    def Activate(self, x, y):
        print("activate", flush=True)


class Menu(Properties):
    values = {"Version": dbus.UInt32(3), "Status": "normal", "TextDirection": "ltr", "IconThemePath": dbus.Array([], signature="s")}

    @dbus.service.method(MENU, "iias", "u(ia{sv}av)")
    def GetLayout(self, parent, depth, names):
        return dbus.UInt32(1), node(int(parent), int(depth) if depth >= 0 else 9)

    @dbus.service.method(MENU, "aias", "a(ia{sv})")
    def GetGroupProperties(self, identifiers, names):
        return [(i, dbus.Dictionary(ROWS.get(int(i), {}), signature="sv")) for i in identifiers]

    @dbus.service.method(MENU, "i", "b")
    def AboutToShow(self, identifier):
        return False

    @dbus.service.method(MENU, "isvu")
    def Event(self, identifier, kind, data, stamp):
        print(kind, int(identifier), flush=True)


Item(bus, "/StatusNotifierItem")
Menu(bus, "/Menu")
watcher = dbus.Interface(bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher"), "org.kde.StatusNotifierWatcher")
watcher.RegisterStatusNotifierItem("/StatusNotifierItem")
GLib.MainLoop().run()
