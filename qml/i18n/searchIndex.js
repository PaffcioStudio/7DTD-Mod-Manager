.pragma library

// Ustawienia dla wyszukiwarki w nagłówku: tytuł to napis z interfejsu,
// "words" to inne określenia (po polsku i angielsku), po których też ma trafić.
var entries = [
    { section: "general", key: "settings.language.label", words: "language język polski english" },
    { section: "general", key: "settings.dateFormat.label", words: "data date kalendarz" },
    { section: "general", key: "settings.timeFormat.label", words: "godzina czas zegar clock time 24h 12h" },
    { section: "general", key: "settings.theme.label", words: "motyw skórka ciemny jasny strefa theme dark light" },
    { section: "general", key: "settings.onGameStart.label", words: "tray zasobnik ikona minimalizuj schowaj minimize hide" },
    { section: "general", key: "settings.startMinimized.label", words: "tray zasobnik autostart zminimalizowane minimized" },
    { section: "game", key: "settings.game.detect.label", words: "steam wykryj detect" },
    { section: "game", key: "settings.game.file.label", words: "steam exe plik executable" },
    { section: "game", key: "settings.game.directory.label", words: "steam folder katalog ścieżka path" },
    { section: "game", key: "settings.game.mods.label", words: "steam mods folder mody" },
    { section: "game", key: "settings.game.showDefault.label", words: "steam główna ukryj pokaż main hide" },
    { section: "downloads", key: "settings.download.directory.label", words: "pobieranie folder download directory" },
    { section: "downloads", key: "settings.download.concurrent.label", words: "pobrań naraz równoległe parallel concurrent" },
    { section: "downloads", key: "settings.download.archives.label", words: "archiwa zip archives" },
    { section: "downloads", key: "settings.download.cleanup.label", words: "czyszczenie usuwanie cleanup" },
    { section: "downloads", key: "settings.updates.app.checkNow.label", words: "aktualizacja programu update app" },
    { section: "downloads", key: "settings.updates.checkStart.label", words: "aktualizacja modów start mod updates" },
    { section: "downloads", key: "settings.updates.auto.label", words: "automatyczne aktualizacje auto update" },
    { section: "appearance", key: "settings.appearance.accent.label", words: "kolor akcent color accent" },
    { section: "appearance", key: "settings.appearance.scale.label", words: "skala rozmiar czcionka zoom scale size" },
    { section: "appearance", key: "settings.appearance.animations.label", words: "animacje animations" },
    { section: "appearance", key: "settings.appearance.heroRotation.label", words: "tło tapeta wallpaper background pulpit" },
    { section: "appearance", key: "settings.appearance.windowFrame.label", words: "ramka okno window frame" },
    { section: "advanced", key: "settings.advanced.logging.label", words: "logi dziennik logs" },
    { section: "advanced", key: "settings.advanced.debug.label", words: "debug diagnostyka" },
    { section: "advanced", key: "settings.advanced.folders.label", words: "foldery dane folders data" },
    { section: "advanced", key: "settings.advanced.reset.label", words: "reset przywróć domyślne defaults" },
    { section: "help", key: "settings.section.help", words: "pomoc faq pytania help" },
    { section: "about", key: "settings.section.about", words: "o programie wersja autor about version" },
    // te leżą na stronie profili, nie w Ustawieniach
    { section: "", key: "gameDefaults.title", words: "domyślne ustawienia gry vsync fps klatki grafika fov kąt widzenia dźwięk głośność muzyka czułość mysz napisy discord czat głosowy eula licencja temperatura defaults graphics volume music mouse subtitles" }
]

function find(query, translate) {
    var needle = String(query || "").trim().toLocaleLowerCase()
    var found = []
    if (needle.length < 2)
        return found
    for (var i = 0; i < entries.length && found.length < 5; i++) {
        var entry = entries[i]
        var title = translate(entry.key)
        if ((title + " " + entry.words).toLocaleLowerCase().indexOf(needle) < 0)
            continue
        found.push({
            kind: entry.section === "" ? "gameDefaults" : "settings",
            sectionKey: "nav.settings",
            id: entry.section,
            title: title,
            subtitle: translate(entry.section === "" ? "nav.gameProfiles" : "settings.section." + entry.section),
            subtitleKey: "",
            icon: "sliders"
        })
    }
    return found
}
