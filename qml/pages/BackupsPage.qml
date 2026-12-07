import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import "../components"
import "../theme"
import "../i18n"

PageShell {
    id: page
    pageName: "modpacks"
    maxWidth: 1080

    // wyszukiwanie kopii po nazwie instancji (zawęża tylko widok)
    property string nameFilter: ""
    function nameMatches(name) {
        const needle = page.nameFilter.trim().toLocaleLowerCase()
        return needle === "" || String(name).toLocaleLowerCase().indexOf(needle) >= 0
    }
    readonly property int shownCount: (Modpacks.backupNames || []).filter(n => page.nameMatches(n)).length

    // ------------------------------------------------------------------ #
    // modpack operations (migration stage 7)
    // ------------------------------------------------------------------ #
    readonly property bool anyModalOpen: createModal.opened || restoreModal.opened || deleteModal.opened
                                         || contentsModal.opened || updateAllConfirm.opened
    readonly property bool contentLocked: anyModalOpen || unlockTimer.running
    onAnyModalOpenChanged: if (!anyModalOpen) unlockTimer.restart()
    Timer {
        id: unlockTimer
        interval: 600
    }

    function instanceOptions() {
        // instancje z katalogiem danych (domyslna jest pomijana)
        // właściwość, nie metoda: lista odświeża się po wczytaniu instancji
        // instancja z kopią ma już Aktualizuj / Przywróć / Usuń na jej karcie
        const done = Modpacks.backedUpIds || []
        return (Profiles.dataInstanceOptions || []).filter(o => done.indexOf(o.value) < 0)
    }

    // porównanie przy każdym wejściu: gra mogła zmienić pliki instancji
    onActiveChanged: if (active) Modpacks.checkMatches()

    // usunięta instancja: nie ma z czego aktualizować (można przywrócić)
    function instanceExists(instanceId) {
        return (Profiles.dataInstanceOptions || []).some(o => o.value === instanceId)
    }

    function matches(instanceId) {
        return (Modpacks.matchingIds || []).indexOf(instanceId) >= 0
    }

    // kopie, które da się i warto odświeżyć: instancja istnieje i się różni
    readonly property var outdatedIds: {
        const existing = (Profiles.dataInstanceOptions || []).map(o => o.value)
        const same = Modpacks.matchingIds || []
        return (Modpacks.backedUpIds || []).filter(id => existing.indexOf(id) >= 0 && same.indexOf(id) < 0)
    }

    function openCreate() {
        createModal.instanceId = page.instanceOptions().length > 0
                                 ? page.instanceOptions()[0].value : ""
        createModal.open()
    }

    function openRestore(packName, instanceId, createdText, count) {
        restoreModal.packName = packName
        restoreModal.instanceId = instanceId
        restoreModal.createdText = createdText
        restoreModal.modCount = count
        restoreModal.open()
    }

    function openContents(packName, instanceId, subtitle) {
        contentsModal.packName = packName
        contentsModal.instanceId = instanceId
        contentsModal.subtitle = subtitle
        contentsModal.contents = null
        contentsModal.open()
        Modpacks.loadContents(instanceId)
    }

    Connections {
        target: Modpacks
        ignoreUnknownSignals: true
        function onContentsReady(instanceId, contents) {
            if (instanceId === contentsModal.instanceId)
                contentsModal.contents = contents
        }
    }

    // ------------------------------------------------------------------ #
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Dimensions.pagePad
        anchors.topMargin: Dimensions.spacingLg
        spacing: Dimensions.spacingXl
        // modale są poza tym layoutem - blokada nie dotyka ich samych


        // modale są poza tym layoutem - blokada nie dotyka ich samych
        enabled: !contentLocked

        RowLayout {
            Layout.fillWidth: true

            SearchBar {
                visible: Modpacks.count > 0
                preferredWidth: 260
                placeholder: I18n.t("backups.searchPlaceholder")
                searchText: page.nameFilter
                onSearchEdited: (text) => page.nameFilter = text
            }

            Item { Layout.fillWidth: true }

            SecondaryButton {
                visible: Modpacks.count > 0
                text: I18n.t("backups.updateAll")
                icon: "refresh-cw"
                disabled: Modpacks.busy === true || Game.isRunning || page.outdatedIds.length === 0
                onClicked: updateAllConfirm.ask(
                    I18n.t("backups.updateAll"),
                    I18n.format("backups.updateAll.message", {count: page.outdatedIds.length}),
                    I18n.t("backups.updateAll.confirm"), false)
            }

            PrimaryButton {
                text: I18n.t("backups.create")
                icon: "plus"
                disabled: Modpacks.busy === true
                onClicked: page.openCreate()
            }
        }

        // ---- postęp bieżącej operacji ------------------------------------ #
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            visible: Modpacks.busy === true

            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: I18n.format("backups.busy." + (Modpacks.busyOperation || "create"), {name: Modpacks.busyName || ""})
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: Theme.text
                    font.pixelSize: Typography.body
                    font.weight: Font.DemiBold
                    font.family: Theme.fontFamily
                }
                Text {
                    visible: (Modpacks.progressTotal || 0) > 0
                    text: I18n.format("backups.busy.files", {done: Modpacks.progressDone || 0, total: Modpacks.progressTotal || 0})
                    color: Theme.textSecondary
                    font.pixelSize: Typography.small
                    font.family: Theme.fontFamily
                }
            }
            SlimProgress {
                Layout.fillWidth: true
                barHeight: 6
                indeterminate: (Modpacks.progressTotal || 0) === 0
                value: (Modpacks.progressTotal || 0) > 0 ? Modpacks.progressDone / Modpacks.progressTotal : 0
            }
            Text {
                Layout.fillWidth: true
                text: Modpacks.progressFile || ""
                textFormat: Text.PlainText
                elide: Text.ElideMiddle
                color: Theme.textMuted
                font.pixelSize: Typography.caption
                font.family: Theme.fontFamily
            }
        }

        // ---- pack list --------------------------------------------------- #
        AppScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
                contentHeight: modpacksColumn.implicitHeight

            ColumnLayout {
                id: modpacksColumn
                width: Math.min(parent.width, page.contentWidth)
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: Dimensions.spacingLg

                Repeater {
                    model: Modpacks.model

                    Item {
                        id: packDelegate
                        required property string packName
                    required property string instanceId
                        required property string packPath
                        required property string packSizeText
                        required property int packItemCount
                        required property string packCreatedText
                        required property string packUpdatedText

                        visible: page.nameMatches(packName)
                        Layout.fillWidth: true
                        implicitHeight: 132

                        Rectangle {
                            anchors.fill: parent
                            radius: Dimensions.radiusLg
                            color: packHover.hovered ? Theme.bg3 : Theme.bg2
                            border.width: 1
                            border.color: packHover.hovered ? Theme.borderHover : Theme.border
                            Behavior on color { ColorAnimation { duration: Theme.fast } }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom
                            anchors.margins: 14
                            width: 3
                            radius: 2
                            color: Theme.accent
                            opacity: 0.85
                        }

                        // klik w górną część karty (bez przycisków) otwiera spis
                        MouseArea {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            height: parent.height - 52
                            cursorShape: Qt.PointingHandCursor
                            onClicked: page.openContents(packDelegate.packName, packDelegate.instanceId,
                                packDelegate.packSizeText + "  ·  " + I18n.format("backups.created", {date: packDelegate.packCreatedText}))
                        }

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 32
                            anchors.rightMargin: 18
                            anchors.topMargin: 16
                            anchors.bottomMargin: 14
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                Text {
                                    text: packDelegate.packName
                                    color: Theme.text
                                    font.pixelSize: Typography.h2
                                    font.weight: Font.DemiBold
                                    font.family: Theme.fontFamily
                                    elide: Text.ElideRight
                                    Layout.maximumWidth: Math.ceil(implicitWidth) + 2
                                    Layout.fillWidth: true
                                }

                                Text {
                                    Layout.fillWidth: true
                                    readonly property bool removed: !page.instanceExists(packDelegate.instanceId)
                                    text: removed ? I18n.t("backups.instanceRemoved")
                                          : page.matches(packDelegate.instanceId) ? "✔ " + I18n.t("backups.matches") : ""
                                    elide: Text.ElideRight
                                    color: removed ? Theme.warning : Theme.success
                                    font.pixelSize: Typography.caption
                                    font.family: Theme.fontFamily
                                }

                                Text {
                                    text: I18n.format("backups.items", {count: packDelegate.packItemCount})
                                    color: Theme.textSecondary
                                    font.pixelSize: Typography.small
                                    font.family: Theme.fontFamily
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Icon {
                                    name: "folder"
                                    size: 12
                                    tint: Theme.textSecondary
                                    Layout.alignment: Qt.AlignVCenter
                                }

                                Text {
                                    text: packDelegate.packPath
                                    color: Theme.textMuted
                                    font.pixelSize: Typography.caption
                                    font.family: Theme.fontFamily
                                    elide: Text.ElideMiddle
                                    Layout.fillWidth: true
                                }
                            }

                            Item { Layout.fillHeight: true }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    text: packDelegate.packSizeText
                                    color: Theme.textSecondary
                                    font.pixelSize: Typography.small
                                    font.weight: Font.Medium
                                    font.family: Theme.fontFamily
                                }

                                Text {
                                    text: "·  " + I18n.format("backups.created", {date: packDelegate.packCreatedText})
                                    color: Theme.textMuted
                                    font.pixelSize: Typography.caption
                                    font.family: Theme.fontFamily
                                }

                                Text {
                                    visible: packDelegate.packUpdatedText !== packDelegate.packCreatedText
                                    text: "·  " + I18n.format("backups.updated", {date: packDelegate.packUpdatedText})
                                    color: Theme.textMuted
                                    font.pixelSize: Typography.caption
                                    font.family: Theme.fontFamily
                                }

                                Item { Layout.fillWidth: true }

                                SecondaryButton {
                                    text: I18n.t("backups.contents")
                                    icon: "list"
                                    compact: true
                                    enabled: Modpacks.busy !== true
                                    onClicked: page.openContents(packDelegate.packName, packDelegate.instanceId,
                                        packDelegate.packSizeText + "  ·  " + I18n.format("backups.created", {date: packDelegate.packCreatedText}))
                                }

                                SecondaryButton {
                                    text: I18n.t("backups.update")
                                    icon: "refresh-cw"
                                    compact: true
                                    disabled: Game.isRunning || Modpacks.busy === true
                                              || !page.instanceExists(packDelegate.instanceId)
                                    onClicked: Modpacks.updateBackup(packDelegate.instanceId)
                                }

                                SecondaryButton {
                                    text: I18n.t("backups.restore")
                                    icon: "play"
                                    compact: true
                                    // identyczna z instancją: nie ma czego przywracać
                                    disabled: Modpacks.busy === true || page.matches(packDelegate.instanceId)
                                    onClicked: page.openRestore(packDelegate.packName, packDelegate.instanceId, packDelegate.packCreatedText, packDelegate.packItemCount)
                                }

                                IconButton {
                                    icon: "trash"
                                    tooltip: I18n.t("backups.delete.tooltip")
                                    buttonSize: 30
                                    iconSize: 14
                                    danger: true
                                    enabled: Modpacks.busy !== true
                                    onClicked: {
                                        deleteModal.packToDelete = packDelegate.instanceId
                                        deleteModal.ask(
                                            I18n.t("backups.delete.title"),
                                            I18n.format("backups.delete.message", {name: packDelegate.packName}),
                                            I18n.t("backups.delete.confirm"), true)
                                    }
                                }
                            }
                        }

                        HoverHandler { id: packHover }
                    }
                }

                EmptyState {
                    visible: Modpacks.count > 0 && page.shownCount === 0
                    Layout.fillWidth: true
                    icon: "search"
                    title: I18n.format("backups.searchEmpty", {query: page.nameFilter})
                    actionText: I18n.t("backups.searchClear")
                    onActionTriggered: page.nameFilter = ""
                }

                // empty state
                EmptyState {
                    visible: Modpacks.count === 0 && Modpacks.busy !== true
                    Layout.fillWidth: true
                    icon: "package"
                    title: I18n.t("backups.empty.title")
                    subtitle: I18n.t("backups.empty.subtitle")
                    actionText: I18n.t("backups.empty.create")
                    onActionTriggered: page.openCreate()
                }
            }
        }
    }

    // ---- contents modal (tylko podgląd) ------------------------------------ #
    Modal {
        id: contentsModal
        title: packName
        iconName: "package"
        cardWidth: 720

        property string packName: ""
        property string instanceId: ""
        property string subtitle: ""
        property var contents: null
        readonly property var mods: contents && contents.mods ? contents.mods : []
        readonly property var saves: contents && contents.saves ? contents.saves : []
        readonly property var worlds: contents && contents.worlds ? contents.worlds : []
        function worldSource(world) {
            const text = I18n.format("backups.contents.world." + world.source, {mod: world.mod})
            return world.used ? I18n.t("backups.contents.world.used") + "  ·  " + text : text
        }
        readonly property var folders: contents && contents.folders ? contents.folders : []

        component Heading: Text {
            Layout.fillWidth: true
            Layout.topMargin: 8
            color: Theme.accent
            font.pixelSize: Typography.small
            font.weight: Font.DemiBold
            font.family: Theme.fontFamily
        }
        component Row3: RowLayout {
            property string main: ""
            property string detail: ""
            property string end: ""
            Layout.fillWidth: true
            spacing: 10
            Text {
                Layout.fillWidth: true
                text: parent.main
                textFormat: Text.PlainText
                elide: Text.ElideRight
                color: Theme.text
                font.pixelSize: Typography.small
                font.family: Theme.fontFamily
            }
            Text {
                text: parent.detail
                textFormat: Text.PlainText
                color: Theme.textMuted
                font.pixelSize: Typography.caption
                font.family: Theme.fontFamily
            }
            Text {
                Layout.preferredWidth: 90
                horizontalAlignment: Text.AlignRight
                text: parent.end
                color: Theme.textSecondary
                font.pixelSize: Typography.caption
                font.family: Theme.fontFamily
            }
        }

        Text {
            Layout.fillWidth: true
            text: contentsModal.subtitle
                  + (contentsModal.contents && contentsModal.contents.branch ? "  ·  " + contentsModal.contents.branch : "")
                  + (contentsModal.contents && contentsModal.contents.proton ? "  ·  " + contentsModal.contents.proton : "")
            wrapMode: Text.Wrap
            color: Theme.textSecondary
            font.pixelSize: Typography.small
            font.family: Theme.fontFamily
        }

        Text {
            visible: contentsModal.contents === null || !!(contentsModal.contents && contentsModal.contents.error)
            text: contentsModal.contents === null ? I18n.t("backups.contents.loading")
                  : I18n.resolveMessage(contentsModal.contents.error || "")
            color: Theme.textMuted
            font.pixelSize: Typography.small
            font.family: Theme.fontFamily
        }

        AppScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentsColumn.implicitHeight, Math.max(160, page.height - 260))
            contentHeight: contentsColumn.implicitHeight

            ColumnLayout {
                id: contentsColumn
                width: parent.width
                spacing: 6

                Heading { text: I18n.format("backups.contents.saves", {count: contentsModal.saves.length}) }
                Repeater {
                    model: contentsModal.saves
                    Row3 {
                        required property var modelData
                        main: modelData.name
                        detail: modelData.world + "  ·  " + modelData.when
                        end: modelData.size
                    }
                }

                Heading { text: I18n.format("backups.contents.worlds", {count: contentsModal.worlds.length}) }
                Repeater {
                    model: contentsModal.worlds
                    Row3 {
                        required property var modelData
                        main: modelData.name
                        detail: contentsModal.worldSource(modelData)
                        end: modelData.size
                    }
                }

                Heading { text: I18n.format("backups.contents.mods", {count: contentsModal.mods.length}) }
                Repeater {
                    model: contentsModal.mods
                    Row3 {
                        required property var modelData
                        main: modelData.name
                        detail: modelData.version ? "v" + modelData.version : ""
                        end: modelData.broken ? I18n.t("backups.contents.broken")
                             : modelData.linked ? I18n.t("backups.contents.linked") : modelData.size
                    }
                }

                Heading { text: I18n.t("backups.contents.folders") }
                Repeater {
                    model: contentsModal.folders
                    Row3 {
                        required property var modelData
                        main: modelData.name
                        end: modelData.size
                    }
                }
            }
        }
    }

    // ---- create modal ------------------------------------------------------ #
    Modal {
        id: createModal
        title: I18n.t("backups.create.title")
        iconName: "package"

        property string instanceId: ""

        ColumnLayout {
            spacing: 12
            Layout.fillWidth: true

            Text {
                color: Theme.textSecondary
                font.pixelSize: Typography.small
                font.family: Theme.fontFamily
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                text: I18n.t("backups.create.description")
            }

            ColumnLayout {
                spacing: 6
                Layout.fillWidth: true
                Text { text: I18n.t("backups.instance"); color: Theme.textMuted; font.pixelSize: Typography.caption; font.family: Theme.fontFamily }
                DropdownButton {
                    id: createInstanceDropdown
                    Layout.fillWidth: true
                    options: page.instanceOptions().length > 0
                             ? page.instanceOptions()
                             : [{ value: "", label: I18n.t("backups.noInstance") }]
                    value: createModal.instanceId
                    onPicked: (value) => {
                        if (value !== "") {
                            createModal.instanceId = value
                            createInstanceDropdown.value = value
                        }
                    }
                }
                Text {
                    visible: page.instanceOptions().length === 0
                    color: Theme.danger
                    font.pixelSize: Typography.caption
                    font.family: Theme.fontFamily
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                    text: (Profiles.dataInstanceOptions || []).length > 0
                          ? I18n.t("backups.allBackedUp") : I18n.t("backups.noInstance.message")
                }
                SecondaryButton {
                    visible: page.instanceOptions().length === 0
                    text: I18n.t("backups.goInstances")
                    icon: "layers"
                    onClicked: {
                        createModal.close()
                        Bus.goTo("profiles")
                    }
                }
            }
        }

        footer: [
            PrimaryButton {
                text: I18n.t("backups.create")
                icon: "check"
                disabled: createModal.instanceId === "" || Game.isRunning
                onClicked: {
                    if (Modpacks.createBackup(createModal.instanceId))
                        createModal.close()
                }
            }
        ]
    }

    // ---- restore modal ------------------------------------------------------ #
    Modal {
        id: restoreModal
        title: I18n.t("backups.restore.title")
        iconName: "alert-triangle"

        property string packName: ""
        property string instanceId: ""
        property string createdText: ""
        property int modCount: 0

        ColumnLayout {
            spacing: 12
            Layout.fillWidth: true

            Text {
                color: Theme.text
                font.pixelSize: Typography.body
                font.family: Theme.fontFamily
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                text: I18n.format("backups.restore.instance", {name: restoreModal.packName})
                      + (restoreModal.createdText !== "" ? I18n.format("backups.restore.created", {date: restoreModal.createdText}) : "")
            }

            Text {
                color: Theme.danger
                font.pixelSize: Typography.small
                font.family: Theme.fontFamily
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                text: I18n.t("backups.restore.warning")
            }
        }

        footer: [
            SecondaryButton { text: I18n.t("backups.cancel"); onClicked: restoreModal.close() },
            PrimaryButton {
                text: I18n.t("backups.restore.action")
                icon: "check"
                disabled: restoreModal.instanceId === "" || Game.isRunning
                onClicked: {
                    Modpacks.restoreBackup(restoreModal.instanceId)
                    restoreModal.close()
                }
            }
        ]
    }

    // ---- delete confirm ------------------------------------------------------ #
    ConfirmModal {
        id: updateAllConfirm
        onConfirmed: Modpacks.updateAllBackups()
    }

    ConfirmModal {
        id: deleteModal
        property string packToDelete: ""
        onConfirmed: Modpacks.deleteBackup(packToDelete)
    }
}
