"""The code around the two AI steps: reading model answers, scoring them, and comparing photo views. No network."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from extract_rules import clause_key, gold, parse_answer, score  # noqa: E402
from photo_slots import PROMPTS, pick, summary  # noqa: E402
from verify_quotes import norm  # noqa: E402

TEXT = norm("2.6.1. The length and width of the vehicle, in so far as they have a negative effect. 2.6.2. The materials of the vehicle.")
REF = {"2.6.1": {"kind": "judgement", "fields": {"length_mm"}}, "2.6.2": {"kind": "hard", "fields": {"body_material"}}}


def crit(clause, quote, kind="hard", fields=()):
    return {"clause": clause, "quote": quote, "kind": kind, "spec_fields": list(fields)}


def test_clause_numbers_written_in_different_ways_are_equal():
    assert clause_key("2.51(a)") == clause_key("2.51.(a)") == clause_key("2.51.a") == "2.51.a"
    assert clause_key("2.6.1.") == "2.6.1"
    assert clause_key("2.6.1-length") == "2.6.1"


def test_answer_with_or_without_a_code_fence():
    body = '{"criteria": [{"clause": "1", "kind": "hard", "quote": "x", "spec_fields": []}]}'
    assert parse_answer(body) == parse_answer("Here it is:\n```json\n" + body + "\n```")
    with pytest.raises(ValueError):
        parse_answer("no JSON here")


def test_an_invented_quote_and_a_missed_clause_are_reported():
    got = [crit("2.6.1", "The length and width of the vehicle", "judgement", ["length_mm"]), crit("2.6.9", "The colour of the vehicle")]
    s = score("X", got, REF, TEXT)
    assert (s["gold_found"], s["missed"]) == (1, ["2.6.2"])
    assert (s["quotes_verbatim"], s["quotes_not_found"]) == (1, ["2.6.9"])
    assert (s["kind_agree"], s["kind_checked"], s["fields_agree"]) == (1, 1, 1)


def test_an_empty_quote_never_counts_as_verbatim():
    assert score("X", [crit("2.6.1", "")], REF, TEXT)["quotes_verbatim"] == 0


def test_a_finer_sub_item_counts_for_its_parent_but_a_similar_number_does_not():
    assert score("X", [crit("2.6.1.1", "the materials")], REF, TEXT)["gold_found"] == 1
    assert score("X", [crit("2.6.10", "the materials")], REF, TEXT)["gold_found"] == 0


def test_every_target_has_reference_clauses():
    from extract_rules import TARGETS
    reference = gold(os.path.join(ROOT, "rules"))
    assert all(reference.get(t["id"]) for t in TARGETS)


def label(**scores):
    return {"confidences": [{"label": PROMPTS[v], "confidence": s} for v, s in scores.items()]}


def test_pick_takes_the_highest_view_and_its_margin():
    view, margin, _ = pick(label(front=0.2, rear=0.7, side=0.1))
    assert view == "rear" and margin == pytest.approx(0.5)


def test_photo_summary_counts_and_names_the_errors():
    rows = [{"view": "front", "siglip": "front", "clip": "side"}, {"view": "side", "siglip": "front", "clip": "side"}]
    s = summary(rows)
    assert s["siglip"]["correct"] == 1 and s["siglip"]["confusion"] == {"side read as front": 1}
    assert s["clip"]["per_view"] == {"front": "0/1", "rear": "0/0", "side": "1/1"}
