import QtQuick
import qs.services
import qs.components
import qs.popups

PopupSurface {
    id: root

    name: "dashboard"
    centered: true
    cardWidth: Math.min(940, width - 40)
    padding: 18

    SecondHand {}

    Monitor {
        topics: ["cpu", "mem", "temp", "storage", "uptime", "gpu"]
    }

    Row {
        id: page

        width: parent.width
        spacing: 16

        Card {
            id: month

            width: calendar.width + 32
            height: middle.height

            MonthView {
                id: calendar

                cell: 33
            }
        }

        Column {
            id: middle

            width: page.width - month.width - side.width - 32
            spacing: 16

            Card {
                width: parent.width
                height: 212

                Column {
                    anchors.centerIn: parent
                    spacing: 6

                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 6

                        Txt {
                            id: big

                            kind: "display"
                            size: 78
                            font.weight: Font.Light
                            text: Clock.time
                        }

                        Txt {
                            anchors.baseline: big.baseline
                            size: 24
                            color: Theme.muted
                            text: Clock.seconds
                        }
                    }

                    Txt {
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: 14
                        color: Theme.fgDim
                        text: Clock.longDate
                    }
                }

                Txt {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    kind: "caption"
                    color: Theme.muted
                    text: "Allumé depuis " + Units.duration(SysInfo.uptime)
                }
            }

            Card {
                width: parent.width
                height: 148

                Player {
                    anchors.fill: parent
                }
            }
        }

        Column {
            id: side

            width: 236
            spacing: 16

            Card {
                width: parent.width
                height: 212

                Grid {
                    anchors.centerIn: parent
                    columns: 2
                    columnSpacing: 28
                    rowSpacing: 4

                    Gauge {
                        size: 64
                        value: SysInfo.cpu
                        caption: "Processeur"
                    }

                    Gauge {
                        size: 64
                        value: SysInfo.mem
                        caption: "Mémoire"
                    }

                    Gauge {
                        visible: SysInfo.cpuTemp !== null
                        size: 64
                        value: SysInfo.cpuTemp ? SysInfo.cpuTemp.value / 100 : 0
                        text: SysInfo.cpuTemp ? Math.round(SysInfo.cpuTemp.value) + "°" : ""
                        caption: "Température"
                    }

                    Gauge {
                        visible: SysInfo.cpuTemp === null && SysInfo.gpu !== null && SysInfo.gpu.usage !== null
                        size: 64
                        value: SysInfo.gpu && SysInfo.gpu.usage !== null ? SysInfo.gpu.usage : 0
                        caption: "Graphique"
                    }

                    Gauge {
                        visible: SysInfo.cpuTemp === null && SysInfo.gpu === null
                        size: 64
                        value: Math.min(1, SysInfo.loadAverage[0] / Math.max(1, SysInfo.cpuCores.length))
                        text: SysInfo.loadAverage[0].toFixed(1).replace(".", ",")
                        caption: "Charge"
                    }

                    Gauge {
                        readonly property var disk: SysInfo.mounts.find(m => m.target === "/") || SysInfo.mounts[0] || null

                        visible: disk !== null
                        size: 64
                        value: disk ? disk.used / disk.size : 0
                        caption: "Disque"
                    }
                }
            }

            Card {
                width: parent.width
                height: 148

                WeatherCard {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    forecast: false
                }
            }
        }
    }
}
