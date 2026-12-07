import QtQuick
import QtQuick.Layouts
import "../theme"
import "../i18n"

// Dashboard hero: game artwork, title, live stats strip and CTAs.
Item {
    id: root

    signal playClicked()
    signal createClicked()
    // bez żadnej instancji nie ma czego uruchomić ani opisywać
    property bool noInstance: false
    signal stopClicked()
    signal manageClicked()
    signal statClicked(string page)
    // {branch, version, downloaded} aktywnej instancji
    property var activeGame: ({ branch: "", version: "", downloaded: false })
    readonly property bool ownVersion: !!activeGame && !!activeGame.branch

    readonly property real contentMargin: tall ? 34 : 24
    // przy niskim oknie znikają dodatki, żeby przyciski i liczby się mieściły
    readonly property bool roomForKicker: height >= 340 * Dimensions.scale
    readonly property bool roomForChips: height >= 290 * Dimensions.scale
    readonly property bool tall: height >= 470 * Dimensions.scale

    // gra działa -> przycisk zamienia się w ZATRZYMAJ GRĘ (czerwony)
    property bool gameRunning: false
    property bool launchInProgress: false

    implicitHeight: 320
    clip: true

    property bool entered: false

    // Losowanie przy starcie jest zawsze aktywne. Okresowe losowanie w czasie
    // pracy można wyłączyć w Ustawieniach. Zestaw zawiera 5 grafik day i 5 night.
    readonly property int heroImageCount: 5
    property int heroImageIndex: 1 + Math.floor(Math.random() * heroImageCount)
    property int pendingHeroImageIndex: heroImageIndex
    property bool periodicRotationActive: false
    readonly property int heroRotationIntervalMs: 15 * 60 * 1000

    function nextHeroImageIndex() {
        if (heroImageCount <= 1) return 1
        var next = heroImageIndex
        while (next === heroImageIndex)
            next = 1 + Math.floor(Math.random() * heroImageCount)
        return next
    }

    function rotateHeroArtwork() {
        var next = nextHeroImageIndex()
        if (!Theme.animationsEnabled) {
            heroImageIndex = next
            return
        }
        pendingHeroImageIndex = next
        artworkFade.restart()
    }

    function commitHeroArtwork() {
        heroImageIndex = pendingHeroImageIndex
    }

    Component.onCompleted: enterTimer.start()
    Timer {
        id: enterTimer
        interval: 60
        onTriggered: root.entered = true
    }

    Timer {
        id: heroRotationTimer
        interval: root.heroRotationIntervalMs
        repeat: true
        running: root.periodicRotationActive && Settings.heroRotationEnabled
        onTriggered: root.rotateHeroArtwork()
    }

    SequentialAnimation {
        id: artworkFade
        running: false
        NumberAnimation {
            target: artwork
            property: "opacity"
            to: 0
            duration: Theme.normal
            easing.type: Easing.InQuad
        }
        ScriptAction { script: root.commitHeroArtwork() }
        NumberAnimation {
            target: artwork
            property: "opacity"
            to: 1
            duration: Theme.normal
            easing.type: Easing.OutQuad
        }
    }

    // ---- background artwork ---------------------------------------------- #
    Image {
        id: artwork
        anchors.fill: parent
        source: (Colors.mode === "light" || Colors.mode === "stalker-light")
            ? Qt.resolvedUrl(`../../assets/images/hero-day-${root.heroImageIndex}.png`)
            : Qt.resolvedUrl(`../../assets/images/hero-night-${root.heroImageIndex}.png`)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true

        // slow ken-burns drift
        SequentialAnimation on scale {
            running: Theme.animationsEnabled
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 1.055; duration: 26000; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1.055; to: 1.0; duration: 26000; easing.type: Easing.InOutSine }
        }
    }

    // gradient overlays (kolor trybowany - ciemna zasłona / jasna mgiełka)
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Theme.rgba(Theme.heroOverlay, 0.92) }
            GradientStop { position: 0.42; color: Theme.rgba(Theme.heroOverlay, 0.55) }
            GradientStop { position: 0.75; color: Theme.rgba(Theme.heroOverlay, 0.18) }
            GradientStop { position: 1.0; color: Theme.rgba(Theme.heroOverlay, 0.45) }
        }
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.6; color: "transparent" }
            GradientStop { position: 1.0; color: Theme.rgba(Theme.heroOverlay, 0.75) }
        }
    }

    // ---- content ---------------------------------------------------------- #
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentMargin
        spacing: 0

        opacity: root.entered ? 1 : 0
        y: root.entered ? 0 : 22

        Behavior on opacity { NumberAnimation { duration: 520; easing.type: Easing.OutCubic } }
        Behavior on y { NumberAnimation { duration: 560; easing.type: Easing.OutCubic } }

        Item { Layout.fillHeight: true; Layout.maximumHeight: 18 }

        // kicker
        Item {
            visible: root.roomForKicker
            implicitHeight: kickerBg.height
            Layout.bottomMargin: 14

            Rectangle {
                id: kickerBg
                width: kickerRow.implicitWidth + 22
                height: 26
                radius: 13
                color: Theme.accentSoft
                border.width: 1
                border.color: Theme.rgba(Theme.accent, 0.4)
            }

            Row {
                id: kickerRow
                anchors.centerIn: kickerBg
                spacing: 7

                Rectangle {
                    width: 6; height: 6; radius: 3
                    color: Theme.accent
                    anchors.verticalCenter: parent.verticalCenter
                }

                Text {
                    text: I18n.t("hero.kicker")
                    color: Theme.accent
                    font.pixelSize: Typography.caption
                    font.weight: Font.Bold
                    font.letterSpacing: Typography.trackingCaps
                    font.family: Theme.fontFamily
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }

        // game title
        Text {
            text: "7 DAYS TO DIE"
            color: Theme.heroText
            font.pixelSize: root.tall ? Typography.display * 1.45 : Typography.display
            font.weight: Font.Black
            font.letterSpacing: Typography.trackingWide
            font.family: Theme.fontFamily
            Layout.bottomMargin: 10
        }

        // meta chips
        Row {
            visible: root.roomForChips && !root.noInstance
            spacing: 10
            Layout.bottomMargin: root.tall ? 26 : 18

            // o aktywnej instancji, nie o starej instalacji ze Steama
            HeroChip {
                visible: label !== ""
                label: root.ownVersion ? I18n.format("hero.version", {version: root.activeGame.version}) : Mods.gameVersion
                icon: "tag"
            }
            HeroChip {
                readonly property bool ok: root.ownVersion ? root.activeGame.downloaded : Game.isDetected
                label: root.ownVersion
                       ? I18n.t(ok ? "hero.versionReady" : "hero.versionMissing")
                       : ok ? I18n.t("hero.gameDetected") : I18n.t("hero.gameNotDetected")
                icon: ok ? "check-circle" : "alert-triangle"
                tint: ok ? Theme.success : root.ownVersion ? Theme.warning : Theme.textMuted
            }
        }

        // CTA row
        Row {
            spacing: 12

            PrimaryButton {
                text: root.gameRunning ? I18n.t("hero.stopGame")
                      : root.noInstance ? I18n.t("hero.createInstance") : I18n.t("hero.launchGame")
                icon: root.gameRunning ? "x-circle" : root.noInstance ? "plus" : "play"
                large: true
                danger: root.gameRunning
                disabled: root.launchInProgress
                busy: root.launchInProgress
                onClicked: root.gameRunning ? root.stopClicked()
                           : root.noInstance ? root.createClicked() : root.playClicked()
            }

            SecondaryButton {
                text: I18n.t("hero.manageMods")
                icon: "package"
                large: true
                onClicked: root.manageClicked()

                // podkład: sam obrys zlewał się z jasną tapetą
                Rectangle {
                    z: -1
                    anchors.fill: parent
                    radius: 10
                    color: Theme.rgba(Theme.bg2, Colors.lightMode ? 0.92 : 0.45)
                }
            }
        }

        Item { Layout.fillHeight: true; Layout.minimumHeight: 12 }

        // liczby: po jednej linii, na dole tapety
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            HeroStat {
                icon: "package"; value: Mods.totalMods; label: I18n.t("hero.mods"); page: "mods"
            }
            HeroStat {
                icon: "check-circle"; value: Mods.enabledCount; label: I18n.t("hero.enabled")
                accent: Theme.success; page: "mods"
            }
            HeroStat {
                icon: "shield-alert"; value: Mods.conflictCount; label: I18n.t("hero.conflicts")
                accent: Theme.warning; highlighted: Mods.conflictCount > 0; page: "conflicts"
            }
            HeroStat {
                icon: "refresh-cw"; value: Mods.updateCount; label: I18n.t("hero.updates")
                accent: Theme.info; highlighted: Mods.updateCount > 0; page: "updates"
            }
        }

    }

    // ------------------------------------------------------------------ #
    component HeroChip: Item {
        id: chip
        property string label: ""
        property string icon: ""
        property color tint: Theme.textSecondary
        implicitHeight: 26
        implicitWidth: row.implicitWidth + 24

        Rectangle {
            anchors.fill: parent
            radius: 13
            color: Theme.heroChipBg
            border.width: 1
            border.color: Theme.heroChipBorder
        }

        Row {
            id: row
            anchors.centerIn: parent
            spacing: 7
            Icon {
                name: chip.icon
                size: 13
                tint: chip.tint
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: chip.label
                color: chip.tint
                font.pixelSize: Typography.caption
                font.weight: Font.Medium
                font.family: Theme.fontFamily
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    component HeroStat: Item {
        id: stat
        property string value: ""
        property string label: ""
        property string icon: ""
        property string page: ""
        property color accent: Theme.accent
        property bool highlighted: false
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        implicitHeight: 52 * Dimensions.scale

        Rectangle {
            anchors.fill: parent
            radius: 12
            color: Theme.rgba(Theme.heroOverlay, statHover.hovered ? 0.82 : 0.62)
            border.width: 1
            border.color: stat.highlighted || statHover.hovered
                          ? Theme.rgba(stat.accent, 0.55) : Theme.heroChipBorder
            Behavior on color { ColorAnimation { duration: Theme.fast } }
            Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 10
            Icon { name: stat.icon; size: 18; tint: stat.accent }
            Text {
                text: stat.value
                color: stat.highlighted ? stat.accent : Theme.heroText
                font.pixelSize: 22
                font.weight: Font.Black
                font.family: Theme.fontFamily
            }
            Text {
                Layout.fillWidth: true
                text: stat.label
                elide: Text.ElideRight
                color: Theme.heroTextMuted
                font.pixelSize: Typography.micro
                font.letterSpacing: Typography.trackingCaps
                font.weight: Font.DemiBold
                font.family: Theme.fontFamily
            }
        }

        HoverHandler { id: statHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: root.statClicked(stat.page) }
    }
}
