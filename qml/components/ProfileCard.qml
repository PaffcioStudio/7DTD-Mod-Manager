import QtQuick
import QtQuick.Layouts
import "../theme"
import "../i18n"

// Three genuinely different presentations of the same instance and actions.
// Configuration (paths, startup flags and Proton) stays in the editor/tooltip.
Item {
    id: root

    signal launchRequested()
    signal activateRequested()
    signal logsRequested()
    signal editRequested()
    signal duplicateRequested()
    signal removeRequested()
    signal buildModsRequested()
    signal openFolderRequested()
    signal favoriteToggled()
    signal sandboxRequested()

    property string profileId: ""
    property string name: ""
    property string description: ""
    property string dataDirDisplay: ""
    property bool isDefault: false
    signal hideRequested()
    property string flagsText: ""
    property bool isRunning: false
    property int modCount: 0
    property int enabledCount: 0
    property int packCount: 0

    // kafelek modów: podpis mówi skąd są, wartość ile ich jest
    readonly property string modsLabel: I18n.t(packCount > 0 && enabledCount > 0 ? "instances.card.modsBoth"
        : packCount > 0 ? "instances.card.modsPack"
        : enabledCount > 0 ? "instances.card.modsLibrary" : "instances.card.mods")
    readonly property string modsValue: packCount > 0 && enabledCount > 0 ? packCount + " + " + enabledCount
        : packCount > 0 ? String(packCount)
        : enabledCount > 0 ? String(enabledCount) : I18n.t("instances.card.modsNone")
    property string createdText: ""
    property bool isActive: false
    property color colorTag: Theme.accent
    property string gameBranch: ""
    property string protonPath: ""
    property bool favorite: false
    property int totalPlaySeconds: 0
    property real lastPlayedEpoch: 0
    property string viewMode: "grid"   // grid, list or spotlight
    // trwa budowanie folderu Mods tej instancji
    readonly property bool building: (Profiles.buildingIds || []).indexOf(root.profileId) >= 0

    readonly property bool isList: viewMode === "list"
    readonly property bool isSpotlight: viewMode === "spotlight"
    implicitHeight: isList ? 160 : (isSpotlight ? 260 : 226)

    function durationText(seconds) {
        const minutes = Math.floor(Math.max(0, seconds) / 60)
        const hours = Math.floor(minutes / 60)
        if (hours === 0) return I18n.format("instances.playtime.minutes", {count: minutes})
        if (minutes % 60 === 0) return I18n.format("instances.playtime.hours", {count: hours})
        return I18n.format("instances.playtime.hoursMinutes", {hours: hours, minutes: minutes % 60})
    }

    function lastPlayedText() {
        if (lastPlayedEpoch <= 0)
            return I18n.t("instances.card.never")
        const stamp = new Date(lastPlayedEpoch * 1000)
        if (isNaN(stamp.getTime())) return I18n.t("instances.card.never")
        const locale = Qt.locale(I18n.language === "pl" ? "pl_PL" : "en_US")
        return I18n.format("instances.card.dateTime", {
            date: typeof Settings !== "undefined" && Settings.datePattern
                  ? Qt.formatDate(stamp, Settings.datePattern)
                  : stamp.toLocaleDateString(locale, Locale.ShortFormat),
            time: typeof Settings !== "undefined" && Settings.timePattern
                  ? Qt.formatTime(stamp, Settings.timePattern)
                  : stamp.toLocaleTimeString(locale, Locale.ShortFormat)
        })
    }

    Rectangle {
        anchors.fill: parent
        radius: Dimensions.radiusLg
        color: root.isSpotlight ? Theme.bg3 : Theme.bg2
        border.width: root.isActive ? 2 : 1
        border.color: root.isRunning ? Theme.success
                      : root.isActive ? Theme.rgba(root.colorTag, 0.65)
                      : hover.hovered ? Theme.borderHover : Theme.border
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
    }

    Rectangle {
        width: root.isSpotlight ? 5 : 3
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: 13
        radius: 3
        color: root.isRunning ? Theme.success : root.colorTag
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: root.isSpotlight ? 28 : 25
        anchors.rightMargin: 12
        anchors.topMargin: root.isList ? 10 : 14
        anchors.bottomMargin: root.isList ? 8 : 12
        spacing: root.isSpotlight ? 9 : 5

        RowLayout {
            Layout.fillWidth: true
            spacing: 7
            Text {
                Layout.fillWidth: true
                text: I18n.resolveMessage(root.name)
                color: Theme.text
                font.pixelSize: root.isSpotlight ? Typography.h1 : Typography.h2
                font.weight: Font.DemiBold
                font.family: Theme.fontFamily
                elide: Text.ElideRight
            }
            Text {
                visible: root.isRunning || root.isActive
                text: root.isRunning ? I18n.t("instances.profile.running") : I18n.t("instances.profile.active")
                color: root.isRunning ? Theme.success : root.colorTag
                font.pixelSize: Typography.micro
                font.weight: Font.DemiBold
                font.family: Theme.fontFamily
            }
            IconButton {
                visible: Profiles.sandboxSupportsBranch(root.gameBranch)
                icon: "sliders"
                tint: Theme.textSecondary
                hoverTint: Theme.text
                tooltip: I18n.t("instances.sandbox.title")
                buttonSize: 28
                iconSize: 16
                onClicked: root.sandboxRequested()
            }
            IconButton {
                icon: root.favorite ? "star-filled" : "star"
                tint: root.favorite ? Theme.warning : Theme.textSecondary
                hoverTint: root.favorite ? Theme.warning : Theme.text
                tooltip: root.favorite ? I18n.t("instances.profile.favorite.remove") : I18n.t("instances.profile.favorite.add")
                buttonSize: 28
                iconSize: 16
                onClicked: root.favoriteToggled()
            }
        }

        Text {
            // pusty opis też zajmuje linię, żeby kafelki w rzędzie były równe
            visible: !root.isList
            Layout.fillWidth: true
            text: I18n.resolveMessage(root.description) || " "
            color: Theme.textSecondary
            font.pixelSize: Typography.small
            font.family: Theme.fontFamily
            elide: Text.ElideRight
            maximumLineCount: root.isSpotlight ? 2 : 1
            wrapMode: root.isSpotlight ? Text.WordWrap : Text.NoWrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Text {
                visible: root.gameBranch !== ""
                Layout.fillWidth: true
                text: I18n.format("instances.profile.gameVersion", {branch: root.gameBranch})
                color: Theme.info
                font.pixelSize: Typography.caption
                font.family: Theme.fontFamily
                elide: Text.ElideRight
            }
            Item { Layout.fillWidth: true }
            IconButton {
                icon: "info"
                buttonSize: 26
                iconSize: 13
                tooltip: I18n.format("instances.profile.detailsHint", {
                    path: I18n.resolveMessage(root.dataDirDisplay),
                    flags: root.flagsText || "-",
                    proton: root.protonPath || I18n.t("protons.automatic")
                })
            }
        }

        // Playtime is the primary information on a card; the raw folder and
        // launch flags no longer consume two entire lines.
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: root.isSpotlight ? 67 : (root.isList ? 30 : 48)
            radius: 9
            color: Theme.rgba(root.colorTag, root.isSpotlight ? 0.10 : 0.045)
            border.width: root.isSpotlight ? 1 : 0
            border.color: Theme.rgba(root.colorTag, 0.2)

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12
                Icon {
                    name: "clock"
                    size: root.isSpotlight ? 19 : 15
                    tint: root.colorTag
                }
                Stat {
                    label: I18n.t("instances.playtime.total")
                    value: root.durationText(root.totalPlaySeconds)
                    Layout.preferredWidth: root.isList ? -1 : root.isSpotlight ? 150 : 104
                }
                Rectangle { width: 1; Layout.fillHeight: true; Layout.topMargin: 7; Layout.bottomMargin: 7; color: Theme.border }
                Icon {
                    name: "package"
                    size: root.isSpotlight ? 19 : 15
                    tint: root.colorTag
                }
                Stat {
                    label: root.modsLabel
                    value: root.modsValue
                    Layout.preferredWidth: root.isList ? -1 : root.isSpotlight ? 150 : 108
                }
                Item { Layout.fillWidth: true }
                Stat {
                    label: I18n.t("instances.card.lastPlayed")
                    value: root.lastPlayedText()
                    alignRight: true
                    strong: false
                }
            }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            id: actionRow
            Layout.fillWidth: true
            spacing: root.isList ? 5 : 7
            SecondaryButton {
                text: I18n.t("instances.profile.launch")
                icon: "play"
                compact: true
                enabled: !Game.isRunning && !Profiles.launchInProgress && !root.building
                disabled: root.building
                onClicked: root.launchRequested()
            }
            SecondaryButton {
                text: root.isActive ? I18n.t("instances.profile.activeButton") : I18n.t("instances.profile.activate")
                icon: root.isActive ? "check-circle" : "check"
                compact: true
                disabled: root.isActive || Game.isRunning || Profiles.launchInProgress
                onClicked: root.activateRequested()
            }
            Item { Layout.fillWidth: true }
            IconButton { icon: "file-text"; buttonSize: 29; iconSize: 14; tooltip: I18n.t("logs.title"); onClicked: root.logsRequested() }
            IconButton {
                id: buildButton
                icon: root.building ? "refresh-cw" : "hammer"; buttonSize: 29; iconSize: 14
                tooltip: root.building ? I18n.t("instances.profile.building")
                    : Game.isRunning ? I18n.t("instances.profile.buildLocked") : I18n.t("instances.profile.build")
                enabled: !Game.isRunning
                disabled: root.building
                tint: Theme.textSecondary
                onClicked: root.buildModsRequested()

                RotationAnimation on iconRotation {
                    running: root.building
                    loops: Animation.Infinite
                    from: 0; to: 360
                    duration: 900
                    onStopped: buildButton.iconRotation = 0
                }
                // wyszarzenie z "disabled" ukryłoby, że coś się dzieje
                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    visible: root.building
                    color: "transparent"
                    border.width: 1
                    border.color: Theme.accent
                }
            }
            IconButton { icon: "folder"; buttonSize: 29; iconSize: 14; tooltip: I18n.t("instances.profile.openFolder"); onClicked: root.openFolderRequested() }
            IconButton {
                icon: "edit"; buttonSize: 29; iconSize: 14
                tooltip: Game.isRunning ? I18n.t("instances.profile.editLocked") : I18n.t("instances.profile.edit")
                enabled: !Game.isRunning
                disabled: root.building
                onClicked: root.editRequested()
            }
            IconButton {
                icon: "copy"; buttonSize: 29; iconSize: 14
                tooltip: Game.isRunning ? I18n.t("instances.profile.duplicateLocked") : I18n.t("instances.profile.duplicate")
                enabled: !Game.isRunning
                disabled: root.building
                onClicked: root.duplicateRequested()
            }
            // instancji ze Steama nie da się usunąć - można ją schować
            IconButton {
                icon: "x"; buttonSize: 29; iconSize: 14
                visible: root.isDefault
                tooltip: I18n.t("instances.profile.hideDefault")
                onClicked: root.hideRequested()
            }
            IconButton {
                icon: "trash"; buttonSize: 29; iconSize: 14; danger: true
                tooltip: Game.isRunning ? I18n.t("instances.profile.removeLocked")
                         : root.isDefault ? I18n.t("instances.profile.removeDefault")
                         : root.favorite ? I18n.t("instances.profile.removeFavoriteFirst") : I18n.t("instances.profile.remove")
                enabled: !Game.isRunning && !root.isDefault && !root.favorite
                visible: !root.isDefault
                disabled: root.building
                onClicked: root.removeRequested()
            }
        }
    }

    // podpis nad wartością; w widoku listy w jednej linii, bo jest niska
    component Stat: GridLayout {
        id: stat
        property string label: ""
        property string value: ""
        property bool alignRight: false
        property bool strong: true
        columns: root.isList ? 2 : 1
        rowSpacing: 1
        columnSpacing: 6
        Text {
            Layout.alignment: stat.alignRight ? Qt.AlignRight : Qt.AlignLeft
            text: stat.label
            color: Theme.textMuted
            font.pixelSize: Typography.micro
            font.family: Theme.fontFamily
        }
        Text {
            Layout.alignment: stat.alignRight ? Qt.AlignRight : Qt.AlignLeft
            text: stat.value
            color: stat.strong ? Theme.text : Theme.textSecondary
            font.pixelSize: root.isSpotlight ? (stat.strong ? Typography.h2 : Typography.small) : Typography.small
            font.weight: stat.strong ? Font.DemiBold : Font.Normal
            font.family: Theme.fontFamily
        }
    }

    HoverHandler { id: hover }
}
