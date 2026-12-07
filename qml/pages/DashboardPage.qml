import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import "../theme"
import "../i18n"

PageShell {
    id: page
    pageName: "dashboard"
    maxWidth: 1600

    // Bez przewijania: tapeta zabiera całą wolną wysokość, panele stoją pod nią.
    ColumnLayout {
        id: dashColumn
        anchors.fill: parent
        anchors.bottomMargin: Dimensions.spacingLg
        spacing: Dimensions.spacingLg

        // ---- hero ---------------------------------------------------- #
        HeroCard {
            noInstance: Profiles.noInstances === true
            onCreateClicked: Bus.goTo("profiles")
            id: hero
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            onStatClicked: (target) => Bus.goTo(target)
            activeGame: Profiles.activeGameInfo || ({ branch: "", version: "", downloaded: false })
            periodicRotationActive: page.active
            gameRunning: Game.isRunning
            launchInProgress: Profiles.launchInProgress
            onPlayClicked: Game.isRunning
                ? stopGameHero.ask(I18n.t("dashboard.stopGame.title"),
                    I18n.t("dashboard.stopGame.message"),
                    I18n.t("dashboard.stopGame.confirm"), true)
                : Profiles.launchActive()
            onStopClicked: stopGameHero.ask(I18n.t("dashboard.stopGame.title"),
                I18n.t("dashboard.stopGame.message"),
                I18n.t("dashboard.stopGame.confirm"), true)
            onManageClicked: Bus.goTo("mods")
        }

        ConfirmModal {
            id: stopGameHero
            onConfirmed: Game.stopRunningGame()
        }

        // ---- dashboard utilities -------------------------------------- #
        RowLayout {
            // równo z kafelkami liczb nad nimi
            Layout.fillWidth: true
            Layout.leftMargin: hero.contentMargin
            Layout.rightMargin: hero.contentMargin
            spacing: Dimensions.spacingLg

            // active instance
            Panel {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: 252 * Dimensions.scale
                Layout.minimumHeight: 252 * Dimensions.scale
                pad: 22

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 16

                    SectionHeader {
                        title: I18n.t("dashboard.activeInstance.title")
                        caption: I18n.t("dashboard.activeInstance.caption")
                        Layout.fillWidth: true
                    }

                    // bind do property, nie do wywołania metody -
                    // opcje odświeżają się po dodaniu/usunięciu instancji
                    DropdownButton {
                        visible: Profiles.noInstances !== true
                        Layout.fillWidth: true
                        Layout.preferredHeight: Dimensions.controlHLg
                        disabled: Game.isRunning || Profiles.launchInProgress
                        options: Profiles.activeInstanceOptions
                        value: Profiles.activeProfileId
                        onPicked: (value) => {
                            if (value !== "" && value !== Profiles.activeProfileId)
                                Profiles.activate(value)
                        }
                    }

                    RowLayout {
                        visible: Profiles.noInstances !== true
                        spacing: 10
                        Layout.fillWidth: true

                        Rectangle {
                            implicitWidth: 34
                            implicitHeight: 34
                            radius: 10
                            color: Theme.rgba(Theme.accent, 0.12)
                            border.width: 1
                            border.color: Theme.rgba(Theme.accent, 0.25)

                            Icon {
                                anchors.centerIn: parent
                                name: "layers"
                                tint: Theme.accent
                                size: 17
                            }
                        }

                        ColumnLayout {
                            spacing: 2
                            Layout.fillWidth: true

                            Text {
                                // mody TEJ instancji, jak na jej kafelku (nie włączenia globalne)
                                text: {
                                    const counts = Profiles.activeModCounts || {}
                                    const parts = []
                                    if (counts.pack > 0) parts.push(I18n.format("instances.profile.packMods", {count: counts.pack}))
                                    if (counts.library > 0) parts.push(I18n.format(parts.length > 0 ? "instances.profile.libraryMods" : "instances.profile.libraryOnly", {count: counts.library}))
                                    return parts.length > 0 ? parts.join("  ·  ") : I18n.t("instances.profile.noMods")
                                }
                                color: Theme.text
                                font.pixelSize: Typography.small
                                font.weight: Font.DemiBold
                                font.family: Theme.fontFamily
                                Layout.fillWidth: true
                            }

                            Text {
                                text: Profiles.activeProfileId !== "" ? I18n.t("dashboard.activeInstance.ready") : I18n.t("dashboard.activeInstance.none")
                                color: Theme.textMuted
                                font.pixelSize: Typography.caption
                                font.family: Theme.fontFamily
                                Layout.fillWidth: true
                            }
                        }
                    }

                    // nie ma żadnej instancji: mówimy to wprost
                    ColumnLayout {
                        visible: Profiles.noInstances === true
                        Layout.fillWidth: true
                        spacing: 6

                        Text {
                            Layout.fillWidth: true
                            text: I18n.t("dashboard.noInstances.title")
                            color: Theme.text
                            font.pixelSize: Typography.body
                            font.weight: Font.DemiBold
                            font.family: Theme.fontFamily
                        }
                        Text {
                            Layout.fillWidth: true
                            text: Modpacks.count > 0 ? I18n.format("dashboard.noInstances.backups", {count: Modpacks.count})
                                                     : I18n.t("dashboard.noInstances.create")
                            wrapMode: Text.WordWrap
                            color: Theme.textMuted
                            font.pixelSize: Typography.small
                            font.family: Theme.fontFamily
                        }
                        SecondaryButton {
                            visible: Modpacks.count > 0
                            text: I18n.t("dashboard.noInstances.restore")
                            icon: "backpack"
                            compact: true
                            onClicked: Bus.goTo("modpacks")
                        }
                    }

                    Item { Layout.fillHeight: true; Layout.minimumHeight: 6 * Dimensions.scale }

                    SecondaryButton {
                        text: I18n.t("dashboard.activeInstance.manage")
                        icon: "chevron-right"
                        compact: true
                        onClicked: Bus.goTo("profiles")
                    }
                }
            }

            // conflicts summary
            Panel {
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: 252 * Dimensions.scale
                Layout.minimumHeight: 252 * Dimensions.scale
                pad: 22
                borderColor: Mods.conflictCount > 0
                    ? Theme.rgba(Theme.warning, 0.3)
                    : Theme.border

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 16

                    SectionHeader {
                        title: I18n.t("dashboard.conflicts.title")
                        caption: Mods.conflictCount > 0
                            ? I18n.format("dashboard.conflicts.attention", { count: Mods.conflictCount })
                            : I18n.t("dashboard.conflicts.loadingOrder")
                        Layout.fillWidth: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 76 * Dimensions.scale
                        radius: Dimensions.radiusMd
                        color: Mods.conflictCount > 0
                            ? Theme.warningSoft
                            : Theme.rgba(Theme.success, 0.08)
                        border.width: 1
                        border.color: Mods.conflictCount > 0
                            ? Theme.rgba(Theme.warning, 0.25)
                            : Theme.rgba(Theme.success, 0.18)

                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 12

                            Rectangle {
                                implicitWidth: 36
                                implicitHeight: 36
                                radius: 10
                                color: Mods.conflictCount > 0
                                    ? Theme.rgba(Theme.warning, 0.15)
                                    : Theme.rgba(Theme.success, 0.14)
                                border.width: 1
                                border.color: Mods.conflictCount > 0
                                    ? Theme.rgba(Theme.warning, 0.28)
                                    : Theme.rgba(Theme.success, 0.22)

                                Icon {
                                    anchors.centerIn: parent
                                    name: Mods.conflictCount > 0 ? "shield-alert" : "check-circle"
                                    tint: Mods.conflictCount > 0 ? Theme.warning : Theme.success
                                    size: 18
                                }
                            }

                            ColumnLayout {
                                spacing: 2
                                Layout.fillWidth: true

                                Text {
                                    text: Mods.conflictCount > 0
                                        ? I18n.format("dashboard.conflicts.detected", { count: Mods.conflictCount })
                                        : I18n.t("dashboard.conflicts.none")
                                    color: Theme.text
                                    font.pixelSize: Typography.small
                                    font.weight: Font.DemiBold
                                    font.family: Theme.fontFamily
                                    Layout.fillWidth: true
                                }

                                Text {
                                    text: Mods.conflictCount > 0
                                        ? I18n.t("dashboard.conflicts.checkOrder")
                                        : I18n.t("dashboard.conflicts.safe")
                                    color: Theme.textMuted
                                    font.pixelSize: Typography.caption
                                    font.family: Theme.fontFamily
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }

                    SecondaryButton {
                        text: Mods.conflictCount > 0 ? I18n.t("dashboard.conflicts.view") : I18n.t("dashboard.conflicts.openList")
                        icon: Mods.conflictCount > 0 ? "shield-alert" : "chevron-right"
                        compact: true
                        onClicked: Bus.goTo("conflicts")
                    }
                }
            }
        }
    }
}
