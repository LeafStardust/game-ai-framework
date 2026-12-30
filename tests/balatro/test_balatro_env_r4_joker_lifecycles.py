"""Deterministic generated Joker acquisition and lifecycle regressions."""

from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import use_celestial_offer_exact, use_planet_exact
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.joker_sale import sell_joker_exact
from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA, encode_public_observation
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.shop_generation_state import eligible_joker_keys_from_state
from games.balatro.env.shop_main_generation import generate_base_main_shop
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine
from games.balatro.hand import PokerHand
from games.balatro.scoring import BalatroScorer


def _shop(seed):
    run = pristine_red_white_reset(seed)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.money = 12
    return generate_base_main_shop(run).run


def _buy(run, slot=0):
    engine = ShopTransitionEngine()
    action = EnvAction.from_alias("BUY_JOKER", {"slot": slot})
    assert action in engine.legal_actions(run)
    acquired = engine.step(run, action)
    return HeadlessRunState.restore(acquired.serialize())


def _active(owned, seed=48):
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.jokers = owned
    run.joker_order_state = JokerOrderState(list(owned), list(owned))
    return start_supported_nonboss_blind(run)


def test_constellation_generated_purchase_growth_order_restore_and_sale():
    shop = _shop(24)
    offer = shop.public.shop_jokers[1]
    assert (offer.center_key, offer.rarity, offer.price, offer.edition) == ("j_constellation", 2, 6, None)
    owned = _buy(shop, 1)
    assert owned.public.money == 6 and owned.generated_center_discovered("j_constellation")
    assert "j_constellation" not in eligible_joker_keys_from_state(owned, 2)
    assert owned.public.jokers[0].x_mult == 1.0
    assert apply_supported_ordinary_play(_active(owned.public.jokers), (0, 1)).public.score == 64

    held = generate_forced_held_consumables(owned, "c_mercury", 2)
    once = HeadlessRunState.restore(use_planet_exact(held, 0).serialize())
    joker, = once.public.jokers
    assert joker.x_mult == 1.1
    observation = encode_public_observation(EnvStateFrame(once.public))
    assert observation.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.x_mult")] == 1.1
    flat, = _buy(_shop(225)).public.jokers
    assert apply_supported_ordinary_play(_active([joker, flat]), (0, 1)).public.score == 198
    assert apply_supported_ordinary_play(_active([flat, joker]), (0, 1)).public.score == 211

    twice = HeadlessRunState.restore(use_planet_exact(once, 0).serialize())
    assert twice.public.jokers[0].x_mult == 1.1 + 0.1
    assert twice.rng_snapshot() == shop.rng_snapshot()
    sold = sell_joker_exact(twice, 0)
    assert sold.public.money == 9 and not sold.public.jokers
    assert "j_constellation" in eligible_joker_keys_from_state(sold, 2)


def test_constellation_black_hole_and_debuff_do_not_grow_or_retrigger():
    owned = _buy(_shop(24), 1)
    grown = use_celestial_offer_exact(owned, "c_venus")
    kept = use_celestial_offer_exact(grown, "c_black_hole")
    assert kept.public.jokers[0].x_mult == 1.1
    kept.public.jokers[0].debuffed = True
    disabled = use_celestial_offer_exact(HeadlessRunState.restore(kept.serialize()), "c_venus")
    assert disabled.public.jokers[0].x_mult == 1.1
    assert BalatroScorer().score(PokerHand.PAIR, disabled.public).total == 25 * 3


@pytest.mark.parametrize("fault", ["money", "capacity", "edition"])
def test_constellation_purchase_guard(fault):
    run = _shop(24)
    if fault == "money":
        run.public.money = 5
    elif fault == "capacity":
        run.public.joker_slots = 0
    else:
        run.public.shop_jokers[1] = replace(run.public.shop_jokers[1], edition="Foil")
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    engine = ShopTransitionEngine()
    assert buy not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        engine.step(run, buy)
    assert not run.public.jokers


def test_constellation_snapshot_preserves_repeated_binary_addition_and_rejects_drift():
    run = _buy(_shop(24), 1)
    for _ in range(73):
        run = use_celestial_offer_exact(run, "c_mercury")
    payload = run.serialize()
    assert HeadlessRunState.restore(payload).public.jokers[0].x_mult == run.public.jokers[0].x_mult
    for value in (True, 0.9, 1.05, 1.2, float("inf"), float("nan")):
        payload["public"]["jokers"][0]["x_mult"] = value
        with pytest.raises(HeadlessTransitionError, match="growth"):
            HeadlessRunState.restore(payload)


def _unlocked_shop(seed, center, price):
    run = pristine_red_white_reset(seed)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.money = 12
    assert center not in eligible_joker_keys_from_state(run, 2)
    run.public.joker_generation_pools["2"].append({
        "key": center, "rarity": 2, "cost": price, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    return generate_base_main_shop(run).run


@pytest.mark.parametrize(("seed", "indices", "held", "roll", "reward"), [
    (5, (3,), 1, True, ["c_star"]),
    (5, (3,), 2, False, []),
    (5, (0, 3), 1, False, []),
    (0, (4,), 0, True, []),
])
def test_generated_eight_ball_honors_tarot_slots_and_duplicates(seed, indices, held, roll, reward):
    run = _active(_buy(_shop(31)).public.jokers, seed)
    if held:
        run = generate_forced_held_consumables(run, "c_wheel_of_fortune")
    if held == 2:
        run = generate_forced_held_consumables(run, "c_hermit")
    expected = [item.center_key for item in run.public.consumables] + reward
    result = apply_supported_ordinary_play(run, indices)
    assert ("8ball" in result.rng.nodes) is roll
    restored = HeadlessRunState.restore(result.serialize())
    assert [item.center_key for item in restored.public.consumables] == expected


def test_generated_abstract_counts_itself_and_tracks_sales():
    solo = _buy(_shop(311))
    assert solo.public.jokers[0].center == "j_abstract"
    assert apply_supported_ordinary_play(_active(solo.public.jokers), (0, 1)).public.score == 32 * 5
    second = _shop(225)
    second.public.jokers = solo.public.jokers
    second.joker_order_state = JokerOrderState.from_public(second.public.jokers)
    pair = _buy(second)
    assert apply_supported_ordinary_play(_active(pair.public.jokers), (0, 1)).public.score == 32 * (2 + 6 + 4)
    sold = HeadlessRunState.restore(sell_joker_exact(pair, 1).serialize())
    assert apply_supported_ordinary_play(_active(sold.public.jokers), (0, 1)).public.score == 32 * 5


def test_unlocked_acrobat_shop_lifecycle():
    shop = _unlocked_shop(29, "j_acrobat", 6)
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    assert shop.public.shop_jokers[0].center_key == "j_acrobat"
    for fault in ("slots", "edition", "money"):
        bad = shop.copy()
        if fault == "slots":
            bad.public.joker_slots = 0
        elif fault == "edition":
            bad.public.shop_jokers[0] = replace(bad.public.shop_jokers[0], edition="Foil")
        else:
            bad.public.money = 5
        assert buy not in ShopTransitionEngine().legal_actions(bad)
    owned = _buy(shop)
    assert owned.public.money == 6 and owned.generated_center_discovered("j_acrobat")
    assert "j_acrobat" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 9 and "j_acrobat" in eligible_joker_keys_from_state(sold, 2)


def test_generated_acrobat_triples_only_the_hand_that_spends_the_last_play():
    owned = _buy(_unlocked_shop(29, "j_acrobat", 6))
    run = _active(owned.public.jokers)
    run.public.hands_remaining = 2
    penultimate = apply_supported_ordinary_play(run, (0, 1))
    assert penultimate.public.score == 64 and penultimate.public.hands_remaining == 1
    restored = HeadlessRunState.restore(penultimate.serialize())
    baseline = restored.copy()
    baseline.public.jokers = []
    baseline.joker_order_state = JokerOrderState([], [])
    ordinary = apply_supported_ordinary_play(baseline, (0,))
    final = apply_supported_ordinary_play(restored, (0,))
    assert final.public.score - 64 == 3 * (ordinary.public.score - 64)
    run.public.hands_remaining = 1
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 192
    run.public.jokers[0].debuffed = True
    assert BalatroScorer().score(PokerHand.PAIR, run.public).total == 20
