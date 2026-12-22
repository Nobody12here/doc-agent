from pathlib import Path

import pytest

from api.database import open_database, split_passages
from api.search import Search


@pytest.fixture(scope="module")
def search():
    db = open_database(":memory:", fetched=Path("no-fetched-pages"))
    yield Search(db)
    db.close()


def documents(results):
    return [passage["document_id"] for passage in results]


@pytest.mark.parametrize(("question", "expected"), [
    ("How do I correct a spelling mistake in my name?", "correction-guide"),
    ("Where do I report no water supply?", "water-guide"),
    ("The street light outside my house is broken", "street-light-guide"),
    ("ڈومیسائل کے لیے کون سے کاغذات چاہییں؟", "domicile-guide-ur"),
    ("I lost the receipt for my application", "lost-receipt"),
])
def test_finds_the_right_document_in_the_top_five(search, question, expected):
    assert expected in documents(search.find(question, "citizen"))


def test_citizens_never_get_internal_passages(search):
    internal = [p for p in search.passages.values() if p["audience"] == "internal"]
    assert internal
    for passage in internal:
        # Asking with the internal passage's own words must still return only public passages.
        for result in search.find(f"{passage['title']} {passage['text']}", "citizen", limit=20):
            assert result["audience"] == "public"
        assert search.get(passage["passage_id"], "citizen") is None
        assert search.get(passage["passage_id"], "officer") == passage


def test_officers_get_internal_passages(search):
    assert any(r["audience"] == "internal" for r in search.find("how to write a rejection reason", "officer"))


@pytest.mark.parametrize("question", ['domicile" OR fee *', "NEAR(a b)", "", "   ", "' OR 1=1 --"])
def test_search_syntax_is_read_as_plain_words(search, question):
    assert isinstance(search.find(question, "citizen"), list)


def test_passages_stay_short_enough_for_the_model():
    long = "\n\n".join(["word " * 50] * 3) + "\n\n" + "A sentence here. " * 40
    assert all(len(p.split()) <= 80 for p in split_passages(long))
    assert split_passages("Short.") == ["Short."]
