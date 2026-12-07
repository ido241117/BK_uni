"""History -> offered_terms (instances.importers.hcmut.offerings), hand-computed answers."""

from instances.importers.hcmut.offerings import apply, window_types


def test_window_types_keeps_only_the_window_years():
    terms = ["212", "222", "243", "251", "253", "261"]
    assert window_types(terms, ("24", "25")) == [1, 3]   # 243 summer, 251 first, 253 summer
    assert window_types(terms, ("26",)) == [1]
    assert window_types(["212", "222"], ("24", "25")) is None  # ran, but not since: assumed offered
    assert window_types([], ("24", "25")) is None


def test_apply_writes_offered_terms_and_drops_offered_in_summer():
    cur = {"courses": [
        {"id": "A", "offered_in_summer": True, "offered_terms": [1, 2, 3]},
        {"id": "B", "offered_terms": [1, 2], "allowed_terms": [1, 2]},
        {"id": "C"},
    ]}
    history = {"A": ["242", "252"], "B": ["201"]}
    counts = apply(cur, history, ("24", "25"))
    assert (counts["window"], counts["assumed"], counts["reviewed"]) == (1, 2, 0)
    assert cur["courses"] == [
        {"id": "A", "offered_terms": [2]},
        {"id": "B", "allowed_terms": [1, 2]},   # no offering in the window: every type; the rule stays
        {"id": "C"},
    ]


def test_a_review_replaces_the_window_and_a_changed_window_is_reported():
    cur = {"courses": [{"id": "I"}, {"id": "J"}]}
    history = {"I": ["243", "251"], "J": ["241"]}
    reviews = {"I": {"offered_terms": [1, 2], "window": [1, 3]},   # matches the current window
               "J": {"offered_terms": [2], "window": [2]}}          # recorded window differs
    counts = apply(cur, history, ("24", "25"), reviews)
    assert cur["courses"] == [{"id": "I", "offered_terms": [1, 2]}, {"id": "J", "offered_terms": [2]}]
    assert (counts["window"], counts["assumed"], counts["reviewed"], counts["stale"]) == (0, 0, 2, ["J"])
