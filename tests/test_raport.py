import json

from zakupy.modele import Result, ShoppingItem
from zakupy.raport import build_report


def item(name: str, **kw) -> ShoppingItem:
    return ShoppingItem(original=kw.pop("original", name), name=name, **kw)


def sample_results() -> list[Result]:
    return [
        Result(item=item("makaron", original="500 g makaronu"), chosen_title="Makaron 500 g", chosen_weight=500),
        Result(item=item("szynka", ambiguous=True), status="manual", chosen_title="Szynka",
               notes=["fraza niejednoznaczna"]),
        Result(item=item("trufle"), status="missing", search_phrase="trufle", notes=["brak wyników"]),
    ]


def test_report_groups_results_by_status():
    report = build_report(sample_results())
    assert "DODANE POPRAWNIE (1):" in report
    assert "DODANE, ALE DO SPRAWDZENIA (1):" in report
    assert "NIEDOSTĘPNE / BŁĘDY (1):" in report
    assert "'500 g makaronu' -> Makaron 500 g [500 g/ml]" in report
    assert "TRYB TESTOWY" not in report


def test_report_template_lists_unmapped_items_needing_decision():
    report = build_report(sample_results())
    template = json.loads(report.split("(uzupełnij wartości i wklej):\n", 1)[1])
    assert set(template) == {"szynka", "trufle"}


def test_report_in_dry_run_says_nothing_was_added():
    report = build_report(sample_results(), dry_run=True)
    assert "TRYB TESTOWY (--dry-run)" in report
    assert "WYBRANE POPRAWNIE (1):" in report
    assert "DODANE POPRAWNIE" not in report
