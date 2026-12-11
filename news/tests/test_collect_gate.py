import collect_gate as g


def stories(confirmed, other=0, errors=0):
    return ([{"status": "CONFIRMED"}] * confirmed + [{"status": "ONE SOURCE"}] * other
            + [{"status": "UNCONFIRMED", "error": "HTTP Error 429"}] * errors)


def test_a_healthy_month_passes():
    assert g.problems(stories(15, 20), stories(22, 30))[0] == []


def test_a_thin_pool_stops_even_when_the_total_is_enough():
    probs, _ = g.problems(stories(4, 30), stories(30, 10))
    assert probs == ["world: 4 confirmed, need 10"]


def test_many_failed_cross_checks_stop_with_the_first_error():
    probs, _ = g.problems(stories(12, 5, errors=10), stories(22, 30))
    assert probs == ["world: 10/27 cross-checks failed (first: HTTP Error 429); wait and collect again"]


def test_an_empty_pool_stops():
    probs, _ = g.problems([], stories(25))
    assert probs[0].startswith("world: no candidates")
