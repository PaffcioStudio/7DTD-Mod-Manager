import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import "../theme"
import "../i18n"

PageShell {
    id: page
    pageName: "updates"
    maxWidth: 1000

    // mod jest na tej liście, więc ma nowszą wersję: "zakończone" pobranie
    // to ślad po wcześniejszej aktualizacji (np. po przywróceniu wersji)
    function pendingState(modId) {
        const state = Downloads.activeMap[modId]
        return state !== undefined && state.statusKey !== "completed" ? state : null
    }

    function updateAll() {
        const list = Mods.updatesList
        let started = 0
        for (let i = 0; i < list.length; i++) {
            if (page.pendingState(list[i].id) === null) {
                Downloads.startModUpdate(list[i].id)
                started++
            }
        }
        if (started === 0) {
            Bus.toast(I18n.t("updates.noneToStart"), "info")
        } else {
            Bus.toast(I18n.format("updates.queuedToast", {count: started}), "info")
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Dimensions.pagePad
        anchors.topMargin: Dimensions.spacingLg
        spacing: Dimensions.spacingXl


        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            PrimaryButton {
                text: Mods.updateCheckBusy ? I18n.t("updates.checkBusy") : I18n.t("updates.check")
                icon: "refresh-cw"
                busy: Mods.updateCheckBusy
                disabled: Mods.updateCheckBusy
                onClicked: Mods.checkUpdates()
            }

            PrimaryButton {
                text: I18n.t("updates.updateAll")
                icon: "download"
                visible: Mods.updateCount > 0
                onClicked: page.updateAll()
            }
        }

        // postęp sprawdzania: bez niego nie wiadomo, ile jeszcze czekać
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            visible: Mods.updateCheckBusy

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Text {
                    text: I18n.format("updates.progress", {done: Mods.updateCheckDone, total: Mods.updateCheckTotal})
                    color: Theme.textSecondary
                    font.pixelSize: Typography.small
                    font.family: Theme.fontFamily
                }
                Text {
                    Layout.fillWidth: true
                    text: Mods.updateCheckCurrent
                    textFormat: Text.PlainText
                    horizontalAlignment: Text.AlignRight
                    elide: Text.ElideRight
                    color: Theme.accent
                    font.pixelSize: Typography.small
                    font.family: Theme.fontFamily
                }
            }
            SlimProgress {
                Layout.fillWidth: true
                value: Mods.updateCheckTotal > 0 ? Mods.updateCheckDone / Mods.updateCheckTotal : 0
                barHeight: 5
            }
        }

        // ---- update list ------------------------------------------------- #
        AppScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: Mods.updateCount > 0
            contentHeight: updateColumn.implicitHeight
            clip: true

        ColumnLayout {
            id: updateColumn
            width: parent.width
            spacing: 10

            Repeater {
                model: Mods.updatesList

                Item {
                    id: updateDelegate
                    required property var modelData

                    Layout.fillWidth: true
                    implicitHeight: 86

                    UpdateCard {
                        anchors.fill: parent
                        name: updateDelegate.modelData.name
                        version: updateDelegate.modelData.version
                        newVersion: updateDelegate.modelData.newVersion
                        updatedAgo: updateDelegate.modelData.updatedAgo
                        sizeText: updateDelegate.modelData.sizeText
                        thumbUrl: updateDelegate.modelData.thumbUrl || ""
                        downloadState: page.pendingState(updateDelegate.modelData.id)

                        onUpdateRequested: Downloads.startModUpdate(updateDelegate.modelData.id)
                    }
                }
            }
        }
        }

        // ---- all done ------------------------------------------------------ #
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: Mods.updateCount === 0

            EmptyState {
                anchors.centerIn: parent
                width: parent.width
                icon: "check-circle"
                tint: Theme.success
                title: I18n.t("updates.allDone.title")
                subtitle: I18n.t("updates.allDone.subtitle")
            }
        }

    }
}
