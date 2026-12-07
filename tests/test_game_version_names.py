"""Numer gry z plików i z gałęzi Steama."""
from backend.game_versions import parse_identity_version, steam_version_names


def _config(version):
    return f'<Game><Identity Name="x" Publisher="y" Version="{version}" />\n<Dependency MinVersion="9.29.952.0"/></Game>'


def test_version_is_read_from_game_files():
    expected = {"1.340.9.0": "3.4.0 (b9)", "1.350.10.0": "3.5.0 (b10)", "1.330.18.0": "3.3.0 (b18)",
                "1.206.14.0": "2.6 (b14)", "1.104.8.0": "1.4 (b8)", "0.2102.37.0": "Alpha 21.2 (b37)"}
    for raw, name in expected.items():
        assert parse_identity_version(_config(raw)) == name
    assert parse_identity_version("<Game/>") == ""


def test_public_inherits_the_name_from_the_branch_with_the_same_build():
    branches = {"public": {"buildid": "7"}, "v3.4.0": {"buildid": "7", "description": "Version 3.4.0 Stable"},
                "alpha21.2": {"buildid": "3", "description": "Alpha 21.2 Stable"},
                "latest_experimental": {"buildid": "9", "description": "Unstable build"}}
    assert steam_version_names(branches) == {"public": "3.4.0", "v3.4.0": "3.4.0", "alpha21.2": "Alpha 21.2"}
