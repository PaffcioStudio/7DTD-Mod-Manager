""""Tylko ten rodzaj": mod z dodatkowym tagiem ma wypaść z wyników."""
from backend import discover


def item(slug, *slugs):
    return {"slug": slug, "categorySlugs": list(slugs)}


def test_only_single_tag_mods_across_several_server_pages(monkeypatch):
    seen = []

    def fake(query, category, version, page, refresh, *_):
        seen.append(page)
        return {"items": [item(f"pure-{page}", "overhaul"), item(f"mix-{page}", "overhaul", "armor")],
                "total": 100, "page": page, "pages": 7, "offline": False,
                "categories": [], "versions": []}

    monkeypatch.setattr(discover, "fetch_catalog", fake)
    first = discover.fetch_exclusive("", "overhaul", "", 1)
    assert [i["slug"] for i in first["items"]] == [f"pure-{n}" for n in range(1, 6)]
    assert (first["pages"], first["total"]) == (2, 5)
    seen.clear()
    second = discover.fetch_exclusive("", "overhaul", "", 2)
    assert seen == [6, 7] and len(second["items"]) == 2
