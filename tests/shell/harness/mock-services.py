"""Populates a private system bus with mocked NetworkManager, UPower, BlueZ and power profiles."""
import subprocess, sys, time

import dbus

bus = dbus.SystemBus()
children = []


def template(name, bus_name, *params):
    children.append(subprocess.Popen([sys.executable, "-m", "dbusmock", "--system", "--template", name, *params]))
    for _ in range(100):
        if bus.name_has_owner(bus_name):
            return
        time.sleep(0.05)
    raise SystemExit(f"{name} did not start")


def mock(bus_name, path, iface="org.freedesktop.DBus.Mock"):
    return dbus.Interface(bus.get_object(bus_name, path), iface)


NM = "org.freedesktop.NetworkManager"
template("networkmanager", NM)
nm = mock(NM, "/org/freedesktop/NetworkManager")
nm.AddMethod(NM, "GetAllDevices", "", "ao", "ret = [dbus.ObjectPath(p) for p in objects if p.startswith('/org/freedesktop/NetworkManager/Devices/')]")
# Object names follow the numeric scheme of the real daemon, which libnm relies on.
wifi = nm.AddWiFiDevice("2", "wlp3s0", dbus.Int32(100))
wired = nm.AddEthernetDevice("1", "enp5s0", dbus.Int32(30))
access_points = [("Maison-5G", 88, 0x100), ("Maison", 71, 0x100), ("Livebox-B2A0", 54, 0x100), ("Bibliotheque", 43, 0), ("Atelier", 22, 0x100)]
for device, address in ((wifi, "3C:58:C2:10:20:30"), (wired, "3C:58:C2:10:20:31")):
    for name, value in (("HwAddress", address), ("Autoconnect", True)):
        mock(NM, device).AddProperty(NM + ".Device", name, value)
mock(NM, wifi).AddProperty(NM + ".Device.Wireless", "LastScan", dbus.Int64(1000))
mock(NM, wifi).AddMethod(NM + ".Device.Wireless", "RequestScan", "a{sv}", "", "")
mock(NM, wifi).AddProperty(NM + ".Device.Wireless", "ActiveAccessPoint", dbus.ObjectPath("/"))
paths = {}
for index, (ssid, strength, security) in enumerate(access_points):
    paths[ssid] = nm.AddAccessPoint(wifi, str(index + 1), ssid, f"00:23:F8:7E:12:B{index}", dbus.UInt32(2), dbus.UInt32(5180 if "5G" in ssid else 2437),
                                    dbus.UInt32(866000), dbus.Byte(strength), dbus.UInt32(security))
connection = nm.AddWiFiConnection(wifi, "1", "Maison-5G", "wpa-psk")
nm.AddActiveConnection(dbus.Array([wifi], signature="o"), connection, paths["Maison-5G"], "1", dbus.UInt32(2))
nm.SetProperty(wifi, NM + ".Device.Wireless", "ActiveAccessPoint", dbus.ObjectPath(paths["Maison-5G"]))

UP = "org.freedesktop.UPower"
template("upower", UP, "-p", '{"OnBattery": true, "DaemonVersion": "1.90"}')
up = mock(UP, "/org/freedesktop/UPower")
up.AddDischargingBattery("battery_BAT0", "Batterie interne", 74.0, dbus.Int64(11400))
up.SetupDisplayDevice(2, 2, 74.0, 41.0, 56.0, 12.4, dbus.Int64(11400), dbus.Int64(0), True, "battery-good-symbolic", 1)

template("upower_power_profiles_daemon", "org.freedesktop.UPower.PowerProfiles")

BLUEZ = "org.bluez"
template("bluez5", BLUEZ)
bz = mock(BLUEZ, "/", "org.bluez.Mock")
bz.AddAdapter("hci0", "noctis")
for address, alias in (("22:33:44:55:66:77", "Casque WH-1000"), ("11:22:33:44:55:66", "Clavier K3"), ("AA:22:33:44:55:01", "Téléphone")):
    bz.AddDevice("hci0", address, alias)
bz.PairDevice("hci0", "22:33:44:55:66:77")
bz.ConnectDevice("hci0", "22:33:44:55:66:77")
bz.PairDevice("hci0", "11:22:33:44:55:66")

print("mocks ready", flush=True)
for child in children:
    child.wait()
