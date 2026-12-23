import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    title: "Performances"
    detail: "Les réglages de performance ne désactivent jamais une protection."
    Component.onCompleted: {
        Battery.probeProfiles();
        loadEditions();
    }

    property var editions: []
    readonly property bool lite: editions.some(e => e.id === "lite" && e.active)
    readonly property bool liteAdvised: editions.some(e => e.id === "lite" && e.advised)

    function loadEditions(): void {
        Cli.noctis(["edition", "list"], result => editions = result.ok && result.data ? result.data.editions || [] : [], { silent: true });
    }

    function changeEdition(id: string): void {
        Cli.noctis(["edition", "apply", id], result => {
            loadEditions();
            Battery.probeProfiles();
            Profiles.refresh();
            if (!result.ok)
                return;
            const warnings = result.data.warnings || [];
            Toasts.info("Édition " + (id === "lite" ? "Lite" : "Standard"), warnings.length ? warnings.join("\n") : result.data.reboot_required ? "Active. Redémarre quand tu veux pour le réglage de la mémoire compressée." : "Active.");
        }, { key: "edition-apply", title: "Édition non changée" });
    }

    Monitor {
        topics: ["cpu", "mem", "gpu", "temp", "freq"]
    }

    Group {
        title: "Charge actuelle"
        inset: 20

        Item {
            width: parent.width
            height: 112

            Row {
                id: gauges

                spacing: 26

                Gauge {
                    size: 84
                    value: SysInfo.cpu
                    caption: "Processeur"
                }

                Gauge {
                    size: 84
                    value: SysInfo.mem
                    caption: "Mémoire"
                }

                Gauge {
                    visible: SysInfo.gpu !== null && SysInfo.gpu.usage !== null
                    size: 84
                    value: visible ? SysInfo.gpu.usage : 0
                    caption: "Carte graphique"
                }

                Gauge {
                    visible: SysInfo.cpuTemp !== null
                    size: 84
                    value: visible ? SysInfo.cpuTemp.value / 100 : 0
                    text: visible ? Math.round(SysInfo.cpuTemp.value) + "°" : ""
                    caption: "Température"
                }
            }

            Column {
                anchors.left: gauges.right
                anchors.leftMargin: 30
                anchors.right: parent.right
                y: 6
                spacing: 8

                Txt {
                    width: parent.width
                    font.weight: Font.Medium
                    text: SysInfo.cpuModel || "Processeur"
                }

                Txt {
                    width: parent.width
                    kind: "caption"
                    text: [SysInfo.cpuCores.length + " cœurs logiques", SysInfo.cpuMhzMax > 0 ? (SysInfo.cpuMhzMax / 1000).toFixed(1).replace(".", ",") + " GHz" : "", "charge " + SysInfo.loadAverage[0].toFixed(2).replace(".", ",")].filter(t => t).join(" · ")
                }

                Spark {
                    width: parent.width
                    height: 46
                    values: SysInfo.cpuHistory
                }
            }
        }
    }

    Group {
        title: "Mode d'alimentation"

        SettingRow {
            title: Battery.profilesAvailable ? "Équilibre entre vitesse et énergie" : "Non disponible"
            detail: Battery.profilesAvailable ? "Appliqué tout de suite, sans redémarrage." : "Le service des modes d'alimentation n'est pas actif sur cette machine."

            Segmented {
                anchors.verticalCenter: parent.verticalCenter
                visible: Battery.profilesAvailable
                options: Battery.profiles
                value: Battery.profile
                onChosen: id => Battery.setProfile(id)
            }
        }
    }

    Group {
        title: "Édition"
        visible: root.editions.length > 0

        SettingRow {
            title: root.lite ? "Lite" : "Standard"
            detail: root.lite ? "Services légers et mémoire mieux compressée. Mêmes outils, même sécurité." : root.liteAdvised ? "Cet ordinateur a peu de mémoire : l'édition Lite est conseillée. Tes logiciels restent installés." : "Tous les effets et réglages d'origine. L'édition Lite vise les ordinateurs d'environ 4 Go."

            Btn {
                text: root.lite ? "Revenir à Standard" : "Passer à Lite"
                busy: Cli.isBusy("edition-apply")
                onClicked: root.changeEdition(root.lite ? "standard" : "lite")
            }
        }
    }

    Group {
        title: "Interface"

        SettingRow {
            title: "Profil Performance"
            detail: Profiles.current === "performance" ? "Actif : aucun flou, aucune animation, moniteurs ralentis." : "Supprime le flou et les animations et ralentit les moniteurs. La sécurité ne change pas."

            Btn {
                text: Profiles.current === "performance" ? "Choisir un autre profil" : "Appliquer"
                busy: Cli.isBusy("profile-performance")
                onClicked: {
                    if (Profiles.current === "performance")
                        Ui.settingsPage = "profiles";
                    else
                        Profiles.apply("performance", null);
                }
            }
        }

        SlideRow {
            title: "Intervalle des moniteurs"
            detail: "Temps entre deux mesures de la barre, du tableau de bord et des widgets."
            path: "shell.monitor_refresh_ms"
            fallback: 1000
            from: 500
            to: 10000
            step: 500
            format: v => (v / 1000).toFixed(1).replace(".", ",") + " s"
        }
    }
}
