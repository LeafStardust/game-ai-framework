import pytest

from games.balatro.env.shop_generation import (
    _joker_rarity_from_roll,
    _shop_type_from_polled_rate,
    poll_base_main_shop_types,
    poll_base_shop_card_type,
    poll_base_shop_joker_rarity,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run(seed: str = "TESTSEED", *, ante: int = 1) -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "SHOP"
    state.shop_active = True
    state.ante = ante
    return HeadlessRunState(public=state, seed=seed)


@pytest.mark.parametrize(("rolls", "kind", "edition"), [
    ([0.6, 0.8], "Base", None),
    ([0.61, 0.81, 0.5], "Enhanced", "Foil"),
    ([0.61, 0.81, 0.85], "Enhanced", "Holographic"),
    ([0.4, 0.81, 0.86], "Base", "Polychrome"),
])
def test_illusion_shop_slot_thresholds(monkeypatch, rolls, kind, edition):
    run = _run()
    run.public.vouchers = ["v_magic_trick", "v_illusion"]
    run.public.vouchers_observed = True
    draws = iter([0.99, *rolls])
    keys = []

    def draw(self, key):
        keys.append(key)
        return next(draws)

    monkeypatch.setattr(type(run.rng), "random", draw)
    result = poll_base_shop_card_type(run)
    assert (result.card_type, result.playing_card_edition) == (kind, edition)
    assert keys == ["cdt1"] + ["illusion"] * len(rolls)


def test_illusion_advances_on_other_categories_and_between_slots(monkeypatch):
    run = _run()
    run.public.vouchers = ["v_magic_trick", "v_illusion"]
    run.public.vouchers_observed = True
    rolls = iter([0.2, 0.9, 0.99, 0.3, 0.9, 0.2])
    keys = []

    def draw(self, key):
        keys.append(key)
        return next(rolls)

    monkeypatch.setattr(type(run.rng), "random", draw)
    assert poll_base_main_shop_types(run).card_types == ("Joker", "Base")
    assert keys == ["cdt1", "illusion", "cdt1", "illusion", "illusion", "illusion"]


def test_magic_trick_alone_adds_four_weight_without_illusion_draws(monkeypatch):
    run = _run()
    run.public.vouchers = ["v_magic_trick"]
    run.public.vouchers_observed = True
    draws = iter([28 / 32, 28.01 / 32])

    def draw(self, key):
        assert key == "cdt1"
        return next(draws)

    monkeypatch.setattr(type(run.rng), "random", draw)
    assert poll_base_main_shop_types(run).card_types == ("Planet", "Base")


def test_illusion_requires_magic_trick_before_polling():
    run = _run()
    run.public.vouchers = ["v_illusion"]
    run.public.vouchers_observed = True
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="voucher"):
        poll_base_shop_card_type(run)
    assert before == run.rng_snapshot()


def test_env_r2_base_shop_type_weight_boundaries_match_vanilla_order():
    assert _shop_type_from_polled_rate(0.5) == "Joker"
    assert _shop_type_from_polled_rate(20.0) == "Joker"
    assert _shop_type_from_polled_rate(20.000001) == "Tarot"
    assert _shop_type_from_polled_rate(24.0) == "Tarot"
    assert _shop_type_from_polled_rate(24.000001) == "Planet"
    assert _shop_type_from_polled_rate(27.999999) == "Planet"


def test_env_r2_base_shop_type_poll_uses_ante_key_and_isolates_input_rng():
    run = _run(ante=2)
    before = run.rng_snapshot()

    result = poll_base_shop_card_type(run)

    assert result.card_type in {"Joker", "Tarot", "Planet"}
    assert run.rng_snapshot() == before
    assert "cdt2" not in run.rng.nodes
    assert "cdt2" in result.run.rng.nodes
    assert "cdt1" not in result.run.rng.nodes


@pytest.mark.parametrize("ante", [0, -1])
def test_env_r2_base_shop_polls_preserve_nonpositive_ante_keys(ante):
    run = _run(seed=f"SHOP-NONPOSITIVE-{ante}", ante=ante)

    card_type = poll_base_shop_card_type(run)
    rarity = poll_base_shop_joker_rarity(card_type.run)

    nodes = rarity.run.rng_snapshot()["nodes"]
    assert f"cdt{ante}" in nodes
    assert f"rarity{ante}sho" in nodes
    assert "cdt1" not in nodes


@pytest.mark.parametrize("ante", [True, 0.0, "0"])
def test_env_r2_base_shop_polls_reject_noninteger_ante_before_rng(ante):
    run = _run(seed="SHOP-BAD-ANTE")
    run.public.ante = ante
    before = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="exact integer Ante"):
        poll_base_shop_card_type(run)

    assert run.rng_snapshot() == before


def test_env_r2_base_shop_type_poll_replays_exactly_from_same_seed_and_state():
    first = poll_base_shop_card_type(_run(seed="SHOPTYPE", ante=3))
    second = poll_base_shop_card_type(_run(seed="SHOPTYPE", ante=3))

    assert first.card_type == second.card_type
    assert first.run.rng_snapshot() == second.run.rng_snapshot()


def test_env_r2_base_shop_type_poll_advances_same_key_across_multiple_slots():
    first = poll_base_shop_card_type(_run(seed="SHOPTYPE", ante=1))
    second = poll_base_shop_card_type(first.run)

    assert first.run.rng.nodes["cdt1"] != second.run.rng.nodes["cdt1"]


def test_env_r2_base_main_shop_sequence_matches_two_source_order_type_polls():
    run = _run(seed="SHOPTYPE", ante=2)
    before = run.rng_snapshot()

    sequence = poll_base_main_shop_types(run)
    first = poll_base_shop_card_type(run)
    second = poll_base_shop_card_type(first.run)

    assert sequence.card_types == (first.card_type, second.card_type)
    assert sequence.run.rng_snapshot() == second.run.rng_snapshot()
    assert run.rng_snapshot() == before
    assert len(sequence.card_types) == 2


def test_env_r2_base_shop_joker_rarity_thresholds_match_vanilla():
    assert _joker_rarity_from_roll(0.0) == 1
    assert _joker_rarity_from_roll(0.7) == 1
    assert _joker_rarity_from_roll(0.700001) == 2
    assert _joker_rarity_from_roll(0.95) == 2
    assert _joker_rarity_from_roll(0.950001) == 3
    assert _joker_rarity_from_roll(1.0) == 3


def test_env_r2_base_shop_joker_rarity_uses_shop_append_key_and_isolates_input():
    run = _run(seed="SHOPRARITY", ante=4)
    before = run.rng_snapshot()

    result = poll_base_shop_joker_rarity(run)

    assert result.rarity in {1, 2, 3}
    assert run.rng_snapshot() == before
    assert "rarity4sho" not in run.rng.nodes
    assert "rarity4sho" in result.run.rng.nodes
    assert "rarity4" not in result.run.rng.nodes


def test_env_r2_base_shop_type_poll_requires_exact_unmodified_shop_boundary():
    run = _run()
    run.public.phase = "BLIND_SELECT"
    with pytest.raises(HeadlessTransitionError, match="active SHOP"):
        poll_base_shop_card_type(run)

    run = _run()
    run.public.vouchers.append("v_tarot_merchant")
    with pytest.raises(HeadlessTransitionError, match="voucher"):
        poll_base_shop_card_type(run)

    run = _run()
    run.tags.append("tag_ethereal")
    with pytest.raises(HeadlessTransitionError, match="Tag"):
        poll_base_shop_card_type(run)

    run = _run()
    run.public.shop_jokers.append(object())
    with pytest.raises(HeadlessTransitionError, match="ungenerated inventory"):
        poll_base_shop_card_type(run)


def test_env_r2_base_shop_mapping_rejects_malformed_direct_rolls():
    with pytest.raises(TypeError, match="numeric"):
        _shop_type_from_polled_rate(True)
    with pytest.raises(ValueError, match="outside"):
        _shop_type_from_polled_rate(0.0)
    with pytest.raises(ValueError, match="outside"):
        _shop_type_from_polled_rate(28.1)

    with pytest.raises(TypeError, match="numeric"):
        _joker_rarity_from_roll(False)
    with pytest.raises(ValueError, match="within"):
        _joker_rarity_from_roll(-0.1)
    with pytest.raises(ValueError, match="within"):
        _joker_rarity_from_roll(1.1)
