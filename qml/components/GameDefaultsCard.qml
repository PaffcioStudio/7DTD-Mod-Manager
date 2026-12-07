import QtQuick
import QtQuick.Layouts
import "../theme"
import "../i18n"

// Domyślne ustawienia gry dla nowych instancji (zapis: backend/game_prefs.py).
Rectangle {
    id: card

    readonly property var onOff: [
        { value: "leave", label: I18n.t("gameDefaults.leave") },
        { value: "off", label: I18n.t("gameDefaults.off") },
        { value: "on", label: I18n.t("gameDefaults.on") }
    ]

    readonly property var leaveOption: [{ value: "leave", label: I18n.t("gameDefaults.leave") }]
    readonly property var percent: leaveOption.concat(
        ["0", "25", "50", "75", "100"].map(v => ({ value: v, label: v + "%" })))

    function plain(values) {
        return leaveOption.concat(values.map(v => ({ value: v, label: v })))
    }

    // pogrupowane tak jak w grze, żeby było wiadomo czego dotyczą
    readonly property var sections: [
        { title: I18n.t("gameDefaults.section.video"), icon: "palette", rows: [
            { key: "gameGraphics", label: I18n.t("gameDefaults.graphics"),
              options: [
                  { value: "high", label: I18n.t("gameDefaults.graphicsHigh") },
                  { value: "medium", label: I18n.t("gameDefaults.graphicsMedium") }
              ] },
            { key: "gameVsync", label: I18n.t("gameDefaults.vsync"), options: onOff },
            { key: "gameFpsLimit", label: I18n.t("gameDefaults.fps"),
              options: leaveOption.concat(["30", "60", "90", "120", "144"].map(v => ({ value: v, label: v + " FPS" }))) },
            { key: "gameFov", label: I18n.t("gameDefaults.fov"), options: plain(["65", "70", "75", "80", "85"]) },
            { key: "gameShowFps", label: I18n.t("gameDefaults.showFps"), options: onOff.slice(1) }
        ] },
        { title: I18n.t("gameDefaults.section.audio"), icon: "activity", rows: [
            { key: "gameVolume", label: I18n.t("gameDefaults.volume"), options: percent },
            { key: "gameMusic", label: I18n.t("gameDefaults.music"), options: percent },
            { key: "gameMenuMusic", label: I18n.t("gameDefaults.menuMusic"), options: percent },
            { key: "gameVoiceChat", label: I18n.t("gameDefaults.voice"), options: onOff }
        ] },
        { title: I18n.t("gameDefaults.section.controls"), icon: "gamepad", rows: [
            { key: "gameMouseSensitivity", label: I18n.t("gameDefaults.mouseSensitivity"),
              options: plain(["0.25", "0.50", "0.75", "1.00"]) },
            { key: "gameInvertMouse", label: I18n.t("gameDefaults.invertMouse"), options: onOff }
        ] },
        { title: I18n.t("gameDefaults.section.gameplay"), icon: "sliders", rows: [
            { key: "gameSubtitles", label: I18n.t("gameDefaults.subtitles"), options: onOff },
            { key: "gameTemperature", label: I18n.t("gameDefaults.temperature"),
              options: leaveOption.concat([
                  { value: "celsius", label: I18n.t("gameDefaults.celsius") },
                  { value: "fahrenheit", label: I18n.t("gameDefaults.fahrenheit") }
              ]) }
        ] },
        { title: I18n.t("gameDefaults.section.services"), icon: "globe", rows: [
            { key: "gameDiscord", label: I18n.t("gameDefaults.discord"), options: onOff.slice(0, 2) },
            { key: "gameAcceptEula", label: I18n.t("gameDefaults.eula"),
              options: [
                  { value: "off", label: I18n.t("gameDefaults.eulaAsk") },
                  { value: "on", label: I18n.t("gameDefaults.eulaAccept") }
              ] }
        ] }
    ]

    implicitHeight: body.implicitHeight + 28
    radius: Dimensions.radiusMd
    color: Theme.bg2
    border.width: 1
    border.color: Theme.border

    ColumnLayout {
        id: body
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 14
        spacing: 10

        RowLayout {
            spacing: 10
            Icon { name: "sliders"; size: 20; tint: Theme.accent }
            Text {
                text: I18n.t("gameDefaults.title")
                color: Theme.text
                font.pixelSize: Typography.body + 1
                font.weight: Font.DemiBold
                font.family: Theme.fontFamily
                Layout.fillWidth: true
            }
        }

        Text {
            Layout.fillWidth: true
            text: I18n.t("gameDefaults.hint")
            color: Theme.textSecondary
            font.pixelSize: Typography.small
            font.family: Theme.fontFamily
            wrapMode: Text.WordWrap
        }

        Repeater {
            model: card.sections

            ColumnLayout {
                id: group
                required property var modelData
                Layout.fillWidth: true
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    spacing: 8
                    Icon { name: group.modelData.icon; size: 15; tint: Theme.accent }
                    Text {
                        text: group.modelData.title
                        color: Theme.text
                        font.pixelSize: Typography.small + 1
                        font.weight: Font.DemiBold
                        font.family: Theme.fontFamily
                    }
                    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
                }

                GridLayout {
                    id: grid
                    Layout.fillWidth: true
                    columns: width > 700 ? 3 : 2
                    columnSpacing: 12
                    rowSpacing: 10

                    Repeater {
                        model: group.modelData.rows

                        ColumnLayout {
                            id: cell
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 4

                            Text {
                                text: cell.modelData.label
                                color: Theme.textMuted
                                font.pixelSize: Typography.caption
                                font.family: Theme.fontFamily
                            }
                            DropdownButton {
                                Layout.fillWidth: true
                                options: cell.modelData.options
                                value: Settings[cell.modelData.key]
                                onPicked: (value) => Settings[cell.modelData.key] = value
                            }
                        }
                    }

                    // dopełnienie: pola w sekcji z jedną-dwiema opcjami
                    // mają tę samą szerokość co w pełnym rzędzie
                    Repeater {
                        model: (grid.columns - group.modelData.rows.length % grid.columns) % grid.columns
                        Item { Layout.fillWidth: true; Layout.preferredWidth: 1 }
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: I18n.t("gameDefaults.eulaNotice")
            color: Theme.warning
            font.pixelSize: Typography.caption
            font.family: Theme.fontFamily
            wrapMode: Text.WordWrap
            visible: Settings.gameAcceptEula === "on"
        }

        Text {
            Layout.fillWidth: true
            text: I18n.t("gameDefaults.versions")
            color: Theme.textMuted
            font.pixelSize: Typography.caption
            font.family: Theme.fontFamily
            wrapMode: Text.WordWrap
        }
    }
}
