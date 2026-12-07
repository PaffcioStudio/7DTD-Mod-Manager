"""Konflikt modów to nadpisanie albo usunięcie tego samego, nie sama zbieżność nazwy pliku."""
import pytest

from backend.conflict_detector import ConflictDetector
from models.mod import Mod
from services.xml_patches import patches_clash, read_patches


def patches(tmp_path, body, name="a.xml"):
    file = tmp_path / name
    file.write_text(f"<configs>{body}</configs>", encoding="utf-8")
    return read_patches(file)


def clash(tmp_path, first, second):
    return patches_clash(patches(tmp_path, first, "a.xml"), patches(tmp_path, second, "b.xml"))


STACK_ALL = """<set xpath="/blocks/block/property[@name='Stacknumber']/@value">15000</set>"""


@pytest.mark.parametrize("first, second", [
    ('<append xpath="/blocks"><block name="a"/></append>', '<append xpath="/blocks"><block name="b"/></append>'),
    ('<append xpath="/blocks"><block name="a"/></append>', STACK_ALL),
    ("""<set xpath="/blocks/block[@name='a']/@x">1</set>""", """<set xpath="/blocks/block[@name='b']/@x">2</set>"""),
    ("""<set xpath="/blocks/block[@name='a']/@x">1</set>""", """<set xpath='/blocks/block[@name="a"]/@x'>1</set>"""),
    ("""<remove xpath="/recipes/recipe[@name='a']"/>""", """<remove xpath="/recipes/recipe[@name='a']"/>"""),
    ("""<remove xpath="/recipes/recipe[@name='a']"/>""", '<append xpath="/recipes"><recipe name="z"/></append>'),
    ("""<insertBefore xpath="/windows/window[@name='hud']/rect"><rect/></insertBefore>""",
     """<append xpath="/windows/window[@name='backpack']/rect"><button/></append>"""),
    ("""<conditional><if cond="mod_loaded('x')"><remove xpath="/blocks/block"/></if></conditional>""", STACK_ALL),
])
def test_mods_that_work_together_are_not_a_conflict(tmp_path, first, second):
    assert not clash(tmp_path, first, second)
    assert not clash(tmp_path, second, first)


@pytest.mark.parametrize("first, second", [
    ("""<set xpath="/blocks/block[@name='a']/@x">1</set>""", """<set xpath="/blocks/block[@name='a']/@x">2</set>"""),
    (STACK_ALL, """<set xpath="/blocks/block[@name='a']/property[@name='Stacknumber']/@value">5</set>"""),
    ("""<setattribute xpath="/recipes/recipe[@name='w']" name="tags">a</setattribute>""",
     """<csv xpath="/recipes/recipe[@name='w']/@tags" op="add">b</csv>"""),
    ("""<remove xpath="/recipes/recipe[@name='a']"/>""", """<set xpath="/recipes/recipe[@name='a']/@count">2</set>"""),
    ("""<set xpath="/windows/window[@name='quest']/rect"><a/></set>""",
     """<append xpath="/windows/window[@name='quest']/rect"><b/></append>"""),
    ("""<remove xpath="/blocks/block[@name='a' or @name='b']"/>""",
     """<append xpath="/blocks/block[@name='b']"><property/></append>"""),
])
def test_overwriting_or_removing_the_same_thing_is_a_conflict(tmp_path, first, second):
    assert clash(tmp_path, first, second)
    assert clash(tmp_path, second, first)


def test_broken_or_plain_file_gives_no_patches(tmp_path):
    (tmp_path / "bad.xml").write_text("<configs><set", encoding="utf-8")
    assert read_patches(tmp_path / "bad.xml") == []
    assert patches(tmp_path, '<block name="a"/>') == []


def test_detector_ignores_shared_file_without_a_clash(tmp_path):
    one = patches(tmp_path, '<append xpath="/loot"><a/></append>', "a.xml")
    two = patches(tmp_path, '<append xpath="/loot"><b/></append>', "b.xml")
    mods = [Mod(name, name, "t", modified_files=["Config/loot.xml"], patches={"Config/loot.xml": p})
            for name, p in (("a", one), ("b", two))]
    detector = ConflictDetector()
    assert detector.recompute(mods) == []
    assert detector.affected_ids == set() and detector.partners_of("a") == []
