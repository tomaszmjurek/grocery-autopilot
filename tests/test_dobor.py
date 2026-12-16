import pytest

from zakupy.dobor import MAX_CLICKS, choose, find_mapping, parse_weight, within_click_limit
from zakupy.modele import Candidate, Result, ShoppingItem


def cand(title: str, weight=None, by_weight: bool = False) -> Candidate:
    return Candidate(card=None, title=title, weight=weight, by_weight=by_weight)


# --------------------------------------------------------------------------- #
# parse_weight
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Mąka pszenna 1 kg", 1000),
        ("Masło 200 g", 200),
        ("Masło 200g", 200),
        ("Śmietana 0,5 kg", 500),
        ("Olej 150 ml", 150),
        ("Woda 1,5l", 1500),
        ("Mleko 1 l", 1000),
        ("Woda 6 x 1,5 l", 9000),
        ("Jogurt 4×150 g", 600),
        ("Jaja 10 sztuk", None),
        ("Ogórek długi sztuka", None),
        ("", None),
    ],
)
def test_parse_weight(text, expected):
    assert parse_weight(text) == expected


@pytest.mark.xfail(strict=True, reason="znana luka: mnożnik po gramaturze (0,33 l x 6)")
def test_parse_weight_multiplier_after_size():
    assert parse_weight("Napój 0,33 l x 6") == 1980


@pytest.mark.xfail(strict=True, reason="znana luka: dekagramy (dag)")
def test_parse_weight_decagrams():
    assert parse_weight("Ser żółty 50 dag") == 500


# --------------------------------------------------------------------------- #
# find_mapping
# --------------------------------------------------------------------------- #
MAPPINGS = {"ketchup": "Ketchup łagodny Pudliszki", "olej": "Olej rzepakowy", "olej sezamowy": "Olej sezamowy Sakura"}


def test_find_mapping_is_case_insensitive():
    assert find_mapping("Ketchup", MAPPINGS) == "Ketchup łagodny Pudliszki"


def test_find_mapping_prefers_longest_key():
    assert find_mapping("olej sezamowy", MAPPINGS) == "Olej sezamowy Sakura"


def test_find_mapping_returns_none_without_match():
    assert find_mapping("mąka pszenna", MAPPINGS) is None


@pytest.mark.xfail(strict=True, reason="znana luka: dopasowanie podciągu zamiast całych słów")
def test_find_mapping_does_not_match_inside_words():
    assert find_mapping("deser czekoladowy", {"ser": "Ser gouda"}) is None


# --------------------------------------------------------------------------- #
# choose
# --------------------------------------------------------------------------- #
def test_choose_without_target_takes_first_result_times_quantity():
    chosen, clicks, notes = choose([cand("Cytryna"), cand("Cytryny siatka")], target=None, quantity=3)
    assert (chosen.title, clicks, notes) == ("Cytryna", 3, [])


def test_choose_picks_smallest_sufficient_pack():
    cands = [cand("Mąka 2 kg", 2000), cand("Mąka 1 kg", 1000), cand("Mąka 500 g", 500)]
    chosen, clicks, _ = choose(cands, target=700)
    assert (chosen.title, clicks) == ("Mąka 1 kg", 1)


def test_choose_does_not_flag_big_pack():
    chosen, clicks, notes = choose([cand("Mąka 1 kg", 1000)], target=110)
    assert (chosen.title, clicks, notes) == ("Mąka 1 kg", 1, [])


def test_choose_multiplies_largest_pack_when_none_is_enough():
    cands = [cand("Szpinak 100 g", 100), cand("Szpinak 150 g", 150)]
    chosen, clicks, notes = choose(cands, target=400)
    assert (chosen.title, clicks) == ("Szpinak 150 g", 3)
    assert notes == ["3 x 150 = 450 (potrzeba 400)"]


def test_choose_flags_missing_weight():
    chosen, clicks, notes = choose([cand("Imbir"), cand("Imbir BIO")], target=30)
    assert (chosen.title, clicks) == ("Imbir", 1)
    assert "[DO SPRAWDZENIA - BRAK GRAMATURY]" in notes


def test_choose_notes_product_sold_by_weight():
    _, _, notes = choose([cand("Imbir korzeń", by_weight=True)], target=30)
    assert any("na wagę" in n for n in notes)


# --------------------------------------------------------------------------- #
# within_click_limit
# --------------------------------------------------------------------------- #
def result(clicks: int) -> Result:
    return Result(item=ShoppingItem(original="x", name="x"), clicks=clicks)


def test_click_limit_allows_up_to_max():
    res = result(MAX_CLICKS)
    assert within_click_limit(res)
    assert res.status == "ok"


def test_click_limit_blocks_above_max_and_flags_for_review():
    res = result(MAX_CLICKS + 1)
    assert not within_click_limit(res)
    assert res.status == "manual"
    assert any("nie dodano" in n for n in res.notes)
