"""Deterministic generated Joker acquisition and lifecycle regressions."""

from dataclasses import replace

import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_progression import BlindProgressionState, finalize_won_round_progression
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import use_celestial_offer_exact, use_planet_exact
from games.balatro.env.crimson_heart import apply_crimson_heart_drawn_to_hand, clear_crimson_heart_joker_debuffs
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.joker_sale import sell_joker_exact
from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA, encode_public_observation
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.rng import BalatroRNG
from games.balatro.env.round_end import apply_round_end_joker_extinction
from games.balatro.env.round_lifecycle import apply_round_resource_baseline
from games.balatro.env.shop_booster_generation import VANILLA_BOOSTER_CENTERS, materialize_normal_shop_booster
from games.balatro.env.shop_consumable_generation_state import (
    generate_forced_held_consumables,
    suppress_visible_shop_consumables_from_generation_pool,
)
from games.balatro.env.shop_consumable_items import (
    OrdinaryShopConsumableDescriptor,
    materialize_base_shop_consumable_descriptor,
)
from games.balatro.env.shop_reroll import reroll_base_main_shop
from games.balatro.env.shop_repricing import reprice_exact_generated_shop
from games.balatro.env.shop_generation_state import eligible_joker_keys_from_state, record_gros_michel_extinction
from games.balatro.env.shop_joker_generation import (
    generate_ordinary_shop_joker_descriptor,
    generate_top_up_joker_descriptor,
)
from games.balatro.env.shop_main_generation import generate_base_main_shop
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.tactical_transition import apply_supported_tactical_discard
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


def _unlocked_shop(seed, center, price, rarity=2):
    run = pristine_red_white_reset(seed)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.money = 12
    assert center not in eligible_joker_keys_from_state(run, rarity)
    run.public.joker_generation_pools[str(rarity)].append({
        "key": center, "rarity": rarity, "cost": price, "unlocked": True,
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
    assert BalatroScorer().score(PokerHand.PAIR, run.public).total == 60
    assert BalatroScorer().score(PokerHand.PAIR, run.public, joker_data={"final_hand": False}).total == 20
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 192
    run.public.jokers[0].debuffed = True
    assert BalatroScorer().score(PokerHand.PAIR, run.public).total == 20



@pytest.mark.parametrize(("blind", "ante"), [("Small", 1), ("Big", 1), ("Boss", 2)])
def test_ancient_target_excludes_the_previous_suit_on_each_win(blind, ante):
    run = _buy(_shop(216), 1)
    rng = BalatroRNG(216)
    suits = ["Spades", "Hearts", "Clubs", "Diamonds"]
    target = suits.pop(rng.pseudorandom_element_index(4, "anc1"))
    assert target == run.ancient_suit == run.public.jokers[0].suit == "Diamonds"
    assert rng.nodes["anc1"] == run.rng.nodes["anc1"]
    observation = encode_public_observation(EnvStateFrame(run.public))
    assert observation.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.suit")] == 2
    run.public.phase = "ROUND_EVAL"
    run.public.score = run.public.blind_score
    progression = BlindProgressionState(
        blind_on_deck=blind, **{f"{blind.lower()}_status": "Current"},
    )
    run.blind_progression_state = progression
    key = f"anc{ante}"
    expected = suits[rng.pseudorandom_element_index(3, key)]
    result, _ = finalize_won_round_progression(run, progression, blind_type=blind)
    assert result.ancient_suit == result.public.jokers[0].suit == expected
    assert result.rng.nodes[key] == rng.nodes[key]
    assert run.ancient_suit == run.public.jokers[0].suit == target


def test_ancient_legacy_snapshot_has_no_invented_target():
    run = _shop(216)
    payload = run.serialize()
    del payload["private"]["ancient_suit"]
    legacy = HeadlessRunState.restore(payload)
    assert legacy.serialize() == payload
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) not in ShopTransitionEngine().legal_actions(legacy)
    payload["private"]["ancient_suit"] = "unknown"
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(payload)
    owned = _buy(run, 1)
    owned.public.jokers[0].suit = "Clubs"
    with pytest.raises(HeadlessTransitionError):
        owned.serialize()
    with pytest.raises(HeadlessTransitionError):
        apply_supported_ordinary_play(_active(owned.public.jokers, 216), (0,))


@pytest.mark.parametrize(("seed", "center", "slot", "cost", "rarity"), [
    (216, "j_ancient", 1, 8, 3),
    (32, "j_arrowhead", 0, 7, 2),
])
def test_generated_suit_joker_purchase_restore_and_sale(seed, center, slot, cost, rarity):
    shop = _shop(seed) if slot else _unlocked_shop(seed, center, cost)
    assert shop.public.shop_jokers[slot].center_key == center
    owned = _buy(shop, slot)
    assert owned.public.money == 12 - cost and owned.generated_center_discovered(center)
    assert center not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2 and not sold.public.jokers
    assert center in eligible_joker_keys_from_state(sold, rarity)
    assert sold.ancient_suit == shop.ancient_suit
    assert sold.rng_snapshot() == shop.rng_snapshot()


@pytest.mark.parametrize(("seed", "match", "other", "single", "repeat", "pair"), [
    (216, 0, 1, 22, 56, 60),   # Diamond King, Heart Jack, pair of Jacks
    (32, 1, 0, 65, 125, 160),  # Spade Ten, Club Jack, pair of Tens
])
def test_suit_jokers_follow_scoring_cards_and_retriggers(seed, match, other, single, repeat, pair):
    owned = _buy(_shop(216), 1) if seed == 216 else _buy(_unlocked_shop(32, "j_arrowhead", 7))
    run = _active(owned.public.jokers, seed)
    assert apply_supported_ordinary_play(run, (match,)).public.score == single
    assert apply_supported_ordinary_play(run, (other,)).public.score == 15
    assert apply_supported_ordinary_play(run, (0, 1, 2)).public.score == pair
    if seed == 32:
        assert apply_supported_ordinary_play(run, (0, 4)).public.score == 15
    run.public.hand[other].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, (other,)).public.score == single
    card = run.public.hand[match]
    card.seal = "Red"
    assert apply_supported_ordinary_play(run, (match,)).public.score == repeat
    card.debuffed = True
    score = BalatroScorer().score(PokerHand.HIGH_CARD, run.public, [card], include_card_chips=True)
    assert score.total == 5


def _pack(run, family, position=1):
    center = next(c for c in VANILLA_BOOSTER_CENTERS if c.family == family)
    return materialize_normal_shop_booster(run, center, booster_position=position)


def _astronomer_shop():
    run = _unlocked_shop(17, "j_astronomer", 8)
    assert run.public.shop_jokers[0].center_key == "j_astronomer"
    run = generate_forced_held_consumables(run, "c_venus")
    run.public.shop_consumables = _shop(0).public.shop_consumables
    run.public.shop_boosters = [_pack(run, "Celestial"), _pack(run, "Arcana", 2)]
    return suppress_visible_shop_consumables_from_generation_pool(run, run.public.shop_consumables)


def test_astronomer_reprices_existing_offers_free_purchase_and_sale():
    def prices(state):
        return [item.price for item in state.shop_consumables + state.shop_boosters + state.consumables]

    shop = _astronomer_shop()
    owned = _buy(shop)
    assert prices(shop.public) == [3, 3, 4, 4, 3]
    assert prices(owned.public) == [0, 3, 0, 4, 0]
    assert owned.public.money == 4 and owned.generated_center_discovered("j_astronomer")
    assert "j_astronomer" not in eligible_joker_keys_from_state(owned, 2)
    purchased = ShopTransitionEngine().step(owned, EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0}))
    assert purchased.public.money == 4
    assert prices(purchased.public) == [3, 0, 4, 0, 0]
    sold = HeadlessRunState.restore(sell_joker_exact(purchased, 0).serialize())
    assert prices(sold.public) == [3, 4, 4, 3, 3]
    assert "j_astronomer" in eligible_joker_keys_from_state(sold, 2)
    assert sold.public.money == 8 and sold.rng_snapshot() == shop.rng_snapshot()


def test_astronomer_preserves_coupons_and_rejects_stale_metadata():
    shop = _astronomer_shop()
    for offers in (shop.public.shop_consumables, shop.public.shop_boosters):
        offers[0] = replace(offers[0], price=0, coupon_original_price=offers[0].price)
    owned = _buy(shop)
    assert owned.public.shop_consumables[0].coupon_original_price == 0
    assert owned.public.shop_boosters[0].coupon_original_price == 0
    sold = sell_joker_exact(owned, 0)
    assert sold.public.shop_consumables == shop.public.shop_consumables
    assert sold.public.shop_boosters == shop.public.shop_boosters
    shop.public.shop_boosters[0] = replace(shop.public.shop_boosters[0], coupon_original_price=1)
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in ShopTransitionEngine().legal_actions(shop)
    owned.public.consumables[0].price = 3
    with pytest.raises(HeadlessTransitionError):
        owned.serialize()


def test_astronomer_generation_discounts_and_crimson_heart():
    owned = _buy(_unlocked_shop(17, "j_astronomer", 8))
    assert _pack(owned, "Celestial").price == 0
    assert _pack(owned, "Arcana").price == 4
    _, planet = materialize_base_shop_consumable_descriptor(
        OrdinaryShopConsumableDescriptor(owned, "Planet", "c_venus", 3, 0)
    )
    assert planet.price == 0
    held = generate_forced_held_consumables(owned, "c_venus")
    held.public.vouchers.append("v_clearance_sale")
    discounted = reprice_exact_generated_shop(held, discount_percent=25)
    assert discounted.public.consumables[0].price == 0
    assert sell_joker_exact(discounted, 0).public.consumables[0].price == 2
    run = generate_forced_held_consumables(_active(owned.public.jokers), "c_venus")
    run.public.boss_name = "Crimson Heart"
    run.public.blind.prepped = True
    disabled = apply_crimson_heart_drawn_to_hand(run)
    assert disabled.public.consumables[0].price == 3
    assert clear_crimson_heart_joker_debuffs(disabled).public.consumables[0].price == 0
    assert run.public.consumables[0].price == 0


@pytest.mark.parametrize(("seed", "slot", "center", "rarity", "cost"), [
    (62, 0, "j_baron", 3, 8),
    (39, 0, "j_baseball", 3, 8),
    (214, 1, "j_blackboard", 2, 6),
    (112, 0, "j_bloodstone", 2, 7),
])
def test_generated_scoring_joker_lifecycle(seed, slot, center, rarity, cost):
    shop = _unlocked_shop(seed, center, cost) if center == "j_bloodstone" else _shop(seed)
    assert shop.public.shop_jokers[slot].center_key == center
    owned = _buy(shop, slot)
    assert owned.generated_center_discovered(center) and owned.public.money == 12 - cost
    assert center not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2 and not sold.public.jokers
    assert center in eligible_joker_keys_from_state(sold, rarity)
    assert shop.rng_snapshot() == sold.rng_snapshot()


def test_banner_and_blue_joker_read_resources_before_redraw():
    banner, = _buy(_shop(31), 1).public.jokers
    run = _active([banner])
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == (32 + 4 * 30) * 2
    run.public.discards_remaining = 0
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64
    drunkard = _buy(_shop(2))
    extra = _active([banner, *drunkard.public.jokers])
    extra.public.discards_remaining = extra.public.round_reset_discards = drunkard.public.round_reset_discards
    assert apply_supported_ordinary_play(extra, (0, 1)).public.score == (32 + 5 * 30) * 2
    blue = _active(_buy(_shop(28), 1).public.jokers)
    assert apply_supported_ordinary_play(blue, (0, 1)).public.score == (32 + 44 * 2) * 2
    shorter = apply_supported_tactical_discard(blue, (6, 7))
    assert apply_supported_ordinary_play(shorter, (0, 1)).public.score == (32 + 42 * 2) * 2


def test_baron_held_kings_retrigger_only_while_active():
    baron, = _buy(_shop(62)).public.jokers
    run = _active([baron])
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 144
    assert apply_supported_ordinary_play(run, (2, 3)).public.score == 60
    king = run.public.hand[2]
    king.seal = "Red"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 216
    king.seal, king.enhancement = None, "Steel"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 216
    king.debuffed = True
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand[:2], include_card_chips=True,
    ).total == 96
    mime, = _buy(_shop(107), 1).public.jokers
    assert apply_supported_ordinary_play(_active([mime, baron]), (0, 1)).public.score == 324


def test_baseball_uses_generated_rarity_at_each_joker_position():
    baseball, = _buy(_shop(39)).public.jokers
    uncommon, = _buy(_shop(24), 1).public.jokers
    common, = _buy(_shop(225)).public.jokers
    assert apply_supported_ordinary_play(_active([baseball, uncommon, common]), (0, 1)).public.score == 224
    assert apply_supported_ordinary_play(_active([common, uncommon, baseball]), (0, 1)).public.score == 288
    run = _active([baseball, uncommon])
    run.public.jokers[1].rarity = 1
    with pytest.raises(HeadlessTransitionError):
        apply_supported_ordinary_play(run, (0, 1))
    run.public.jokers[1].rarity = 2
    run.public.jokers[1].debuffed = True
    assert BalatroScorer().score(PokerHand.PAIR, run.public).total == 30
    run.public.jokers[0].debuffed = True
    assert BalatroScorer().score(PokerHand.PAIR, run.public).total == 20


def test_blackboard_checks_only_cards_left_in_hand():
    run = _active(_buy(_shop(214), 1).public.jokers)
    assert apply_supported_ordinary_play(run, (0, 3, 4)).public.score == 16
    assert apply_supported_ordinary_play(run, (0, 3, 4, 6)).public.score == 48
    run.public.hand[6].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, (0, 3, 4)).public.score == 48
    run.public.hand = run.public.hand[:2]
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand, include_card_chips=True,
    ).total == 192


def test_bloodstone_uses_one_seeded_roll_per_scored_heart_trigger():
    run = _active(_buy(_unlocked_shop(112, "j_bloodstone", 7)).public.jokers)
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.random("bloodstone") >= 0.5
    miss = apply_supported_ordinary_play(run, (0, 1))
    assert miss.public.score == 64 and miss.rng_snapshot() == expected.snapshot()
    assert "bloodstone" not in apply_supported_ordinary_play(run, (1, 4)).rng.nodes
    assert expected.random("bloodstone") < 0.5
    run.public.hand[0].seal = "Red"
    hit = apply_supported_ordinary_play(run, (0, 1))
    assert hit.public.score == 129
    assert HeadlessRunState.restore(hit.serialize()).rng_snapshot() == expected.snapshot()
    run.public.hand[0].seal = None
    run.public.hand[1].enhancement = "Wild"
    wild = apply_supported_ordinary_play(run, (0, 1))
    assert wild.public.score == 96 and wild.rng_snapshot() == expected.snapshot()
    run.public.hand[0].debuffed = True
    rolls = []
    BalatroScorer().score(
        PokerHand.HIGH_CARD, run.public, run.public.hand[:1], include_card_chips=True,
        joker_data={"bloodstone_roll": lambda key: rolls.append(key) or 0.0},
    )
    assert not rolls


@pytest.mark.parametrize(("seed", "slot", "center", "cost", "rarity"), [
    (230, 0, "j_blueprint", 10, 3),
    (66, 1, "j_brainstorm", 10, 3),
    (110, 1, "j_bootstraps", 7, 2),
])
def test_unlocked_copy_and_bootstraps_inventory(seed, slot, center, cost, rarity):
    shop = _unlocked_shop(seed, center, cost, rarity)
    assert shop.public.shop_jokers[slot].center_key == center
    owned = _buy(shop, slot)
    assert owned.generated_center_discovered(center) and owned.public.money == 12 - cost
    assert center not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2 and not sold.public.jokers
    assert center in eligible_joker_keys_from_state(sold, rarity)


def test_copy_chain_follows_physical_order_without_replacing_inventory():
    blueprint, = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    brainstorm, = _buy(_unlocked_shop(66, "j_brainstorm", 10, 3), 1).public.jokers
    flat, = _buy(_shop(225)).public.jokers
    run = _active([blueprint, flat, brainstorm])
    result = apply_supported_ordinary_play(run, (0, 1))
    assert result.public.score == 32 * (2 + 3 * 4)
    assert [j.center for j in result.public.jokers] == ["j_blueprint", "j_joker", "j_brainstorm"]
    order = run.public.jokers[1:] + run.public.jokers[:1]
    run.require_joker_order_state().set_physical_order(order, run.public.jokers)
    run.public.jokers = order
    restored = HeadlessRunState.restore(run.serialize())
    assert apply_supported_ordinary_play(restored, (0, 1)).public.score == 320
    assert apply_supported_ordinary_play(_active([brainstorm, flat, blueprint]), (0, 1)).public.score == 192
    drunkard, = _buy(_shop(2)).public.jokers
    assert apply_supported_ordinary_play(_active([blueprint, drunkard]), (0, 1)).public.score == 64
    certificate, = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    copied = _active([blueprint, certificate])
    assert len(copied.public.owned_deck) == 54
    played = apply_supported_ordinary_play(copied, (0, 1))
    assert len(played.public.owned_deck) == 54
    assert played.rng_snapshot() == copied.rng_snapshot()

    invalid = _active([blueprint, brainstorm])
    before = invalid.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="callbacks"):
        apply_supported_ordinary_play(invalid, (0, 1))
    assert invalid.rng_snapshot() == before


def test_blueprint_preserves_trigger_phase_and_copier_rarity():
    blueprint, = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    baseball, = _buy(_shop(39)).public.jokers
    uncommon, = _buy(_shop(24), 1).public.jokers
    baron, = _buy(_shop(62)).public.jokers
    bloodstone, = _buy(_unlocked_shop(112, "j_bloodstone", 7)).public.jokers
    assert apply_supported_ordinary_play(_active([blueprint, baseball, uncommon]), (0, 1)).public.score == 144
    assert apply_supported_ordinary_play(_active([baseball, blueprint, uncommon]), (0, 1)).public.score == 96
    assert apply_supported_ordinary_play(_active([blueprint, baron]), (0, 1)).public.score == 324
    run = _active([blueprint, bloodstone])
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.random("bloodstone") >= 0.5 and expected.random("bloodstone") < 0.5
    result = apply_supported_ordinary_play(run, (0, 1))
    assert result.public.score == 96 and result.rng_snapshot() == expected.snapshot()
    run.public.jokers[1].debuffed = True
    with pytest.raises(HeadlessTransitionError, match="callbacks"):
        apply_supported_ordinary_play(run, (0, 1))


@pytest.mark.parametrize(("money", "gold", "bootstraps", "bull"), [
    (-1, False, 64, 64), (0, False, 64, 64), (4, False, 64, 80),
    (5, False, 128, 84), (4, True, 128, 92),
])
def test_money_jokers_include_pending_scored_dollars_once(money, gold, bootstraps, bull):
    boots = _buy(_unlocked_shop(110, "j_bootstraps", 7), 1)
    for owned, score in ((boots, bootstraps), (_buy(_shop(1)), bull)):
        run = _active(owned.public.jokers)
        run.public.money = money
        if gold:
            run.public.hand[0].seal = "Gold"
        result = apply_supported_ordinary_play(run, (0, 1))
        assert result.public.score == score
        assert result.public.money == money + (3 if gold else 0)


@pytest.mark.parametrize(("seed", "slot", "key", "rarity", "cost"), [
    (60, 1, "j_burglar", 2, 6), (66, 1, "j_burnt", 3, 8), (70, 0, "j_business", 1, 4),
])
def test_generated_burglar_burnt_and_business_shops(seed, slot, key, rarity, cost):
    shop = _unlocked_shop(seed, key, cost, rarity) if key == "j_burnt" else _shop(seed)
    assert shop.public.shop_jokers[slot].center_key == key
    owned = _buy(shop, slot)
    assert owned.generated_center_discovered(key) and owned.public.money == 12 - cost
    assert key not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2 and not sold.public.jokers
    assert key in eligible_joker_keys_from_state(sold, rarity)
    if key == "j_burglar":
        selected = _active(owned.public.jokers)
        assert (selected.public.hands_remaining, selected.public.discards_remaining) == (7, 0)
        assert (selected.public.round_reset_hands, selected.public.round_reset_discards) == (4, 4)
        with pytest.raises(HeadlessTransitionError, match="remaining discard"):
            apply_supported_tactical_discard(selected, (0,))


def test_burnt_levels_only_the_first_voluntary_discard_before_next_play():
    burnt = _buy(_unlocked_shop(66, "j_burnt", 8, 3), 1)
    constellation = _buy(_shop(24), 1)
    run = _active(burnt.public.jokers + constellation.public.jokers)
    first = apply_supported_tactical_discard(run, (2, 3))
    assert first.public.hand_levels["PAIR"] == 2
    assert first.public.jokers[1].x_mult == 1.0
    saved = HeadlessRunState.restore(first.serialize())
    assert apply_supported_ordinary_play(saved, (0, 1)).public.score == (32 + 15) * 3
    second = apply_supported_tactical_discard(saved, (0, 1))
    assert second.public.hand_levels == first.public.hand_levels
    assert run.public.hand_levels["PAIR"] == 1
    run.public.hand_levels["PAIR"] = True
    with pytest.raises(HeadlessTransitionError, match="discarded hand level"):
        apply_supported_tactical_discard(run, (2, 3))


def test_hook_forced_discards_preserve_burnt_first_discard():
    run = _active(_buy(_unlocked_shop(66, "j_burnt", 8, 3), 1).public.jokers)
    run.public.blind = Blind(BlindType.BOSS, 9999)
    run.public.boss_name = "The Hook"
    run.public.blind_score = 9999
    forced = apply_supported_ordinary_play(run, (0, 1))
    assert len(forced.discard_pile) == 4 and forced.public.discards_used == 0
    assert forced.public.hand_levels == run.public.hand_levels
    assert apply_supported_tactical_discard(forced, (0,)).public.hand_levels["HIGH_CARD"] == 2


def test_business_card_reserves_money_per_scored_face_and_retrigger():
    run = _active(_buy(_shop(70)).public.jokers + _buy(_shop(1)).public.jokers)
    assert "business" not in apply_supported_ordinary_play(run, (0, 1, 2)).rng.nodes
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.random("business") >= 0.5
    miss = apply_supported_ordinary_play(run, (2,))
    assert miss.public.money == 4 and miss.rng_snapshot() == expected.snapshot()
    assert expected.random("business") < 0.5
    pair = apply_supported_ordinary_play(run, (2, 3))
    assert pair.public.money == 6 and pair.public.score == (30 + 12) * 2
    assert pair.rng_snapshot() == expected.snapshot()
    run.public.hand[2].seal = "Red"
    red = apply_supported_ordinary_play(run, (2,))
    assert red.public.money == 6 and red.public.score == 25 + 12
    assert red.rng_snapshot() == expected.snapshot()
    run.public.hand[2].debuffed = True
    rolls = []
    BalatroScorer().score(
        PokerHand.HIGH_CARD, run.public, run.public.hand[2:3], include_card_chips=True,
        joker_data={"business_roll": lambda key: rolls.append(key) or 0.0},
    )
    assert not rolls


def test_card_sharp_uses_inclusive_round_count_and_resets():
    owned = _buy(_shop(277), 1)
    assert owned.generated_center_discovered("j_card_sharp") and owned.public.money == 6
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    run.public.blind_score = 5000
    first = apply_supported_ordinary_play(run, (0, 1))
    assert first.public.score == 64
    second = apply_supported_ordinary_play(HeadlessRunState.restore(first.serialize()), (0, 1))
    assert second.public.score == 64 + 60 * 3
    third = apply_supported_ordinary_play(second, (0, 1))
    assert third.public.score == 64 + 2 * 60 * 3
    assert apply_supported_ordinary_play(second, (0,)).public.score == second.public.score + 15
    reset = apply_round_resource_baseline(second)
    assert reset.public.round_hand_play_counts["PAIR"] == 0
    assert reset.public.score == 0
    assert apply_supported_ordinary_play(reset, (0, 1)).public.score == 60


def test_cartomancer_generates_once_on_selection_and_respects_full_inventory():
    owned = _buy(_unlocked_shop(337, "j_cartomancer", 6))
    assert owned.generated_center_discovered("j_cartomancer") and owned.public.money == 6
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    assert [item.center_key for item in run.public.consumables] == ["c_heirophant"]
    assert "c_heirophant" not in {item["key"] for item in run.public.consumable_generation_pools["Tarot"]}
    played = apply_supported_ordinary_play(HeadlessRunState.restore(run.serialize()), (0, 1))
    assert played.rng.nodes["Tarotcar1"] == run.rng.nodes["Tarotcar1"]
    assert len(played.public.consumables) == 1
    full = pristine_red_white_reset(48)
    full.public.shop_inflation_observed = True
    full = generate_forced_held_consumables(full, "c_mercury", 2)
    full.public.jokers = owned.public.jokers
    full.joker_order_state = JokerOrderState.from_public(full.public.jokers)
    result = start_supported_nonboss_blind(full)
    assert "Tarotcar1" not in result.rng.nodes and len(result.public.consumables) == 2


def test_castle_retains_matching_discard_chips_and_ignores_stone():
    run = _active(_buy(_shop(51)).public.jokers, 51)
    assert run.castle_suit == "Hearts"
    run.public.hand[4].enhancement = "Wild"
    run.public.hand[5].enhancement = "Stone"
    run.public.hand[6].enhancement = "Wild"
    first = apply_supported_tactical_discard(run, (3, 5, 6, 7))
    assert first.public.jokers[0].chips == 6
    index = next(i for i, card in enumerate(first.public.hand) if card.enhancement == "Wild")
    second = apply_supported_tactical_discard(first, (index,))
    assert second.public.jokers[0].chips == 9
    saved = HeadlessRunState.restore(second.serialize())
    assert apply_supported_ordinary_play(saved, (0, 1)).public.score == (32 + 9) * 2


def _cavendish_shop():
    fresh = pristine_red_white_reset(40)
    assert "j_cavendish" not in eligible_joker_keys_from_state(fresh, 1)
    shop = record_gros_michel_extinction(fresh)
    shop.public.phase = "SHOP"
    shop.public.shop_active = shop.public.shop_inflation_observed = True
    shop.public.money = 12
    return generate_base_main_shop(shop).run


def test_cavendish_requires_extinction_before_purchase_and_after_restore():
    run = _cavendish_shop()
    assert run.public.shop_jokers[0].center_key == "j_cavendish"
    invalid = run.copy()
    invalid.gros_michel_extinct = False
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in ShopTransitionEngine().legal_actions(invalid)
    owned = _buy(run)
    assert owned.public.money == 8 and owned.generated_center_discovered("j_cavendish")
    payload = owned.serialize()
    del payload["private"]["gros_michel_extinct"]
    with pytest.raises(HeadlessTransitionError, match="extinction"):
        HeadlessRunState.restore(payload)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 10 and "j_cavendish" in eligible_joker_keys_from_state(sold, 1)
    active = record_gros_michel_extinction(_active(owned.public.jokers))
    assert apply_supported_ordinary_play(active, (0, 1)).public.score == 192


@pytest.mark.parametrize(("seed", "debuffed", "remaining"), [(400, False, 0), (48, False, 1), (400, True, 1)])
@pytest.mark.parametrize(("edition", "extra"), [
    (None, 0), ("Foil", 2), ("Holographic", 3), ("Polychrome", 5), ("Negative", 5),
])
def test_cavendish_extinction_is_independent_of_gros_michel(seed, debuffed, remaining, edition, extra):
    from dataclasses import replace

    shop = _cavendish_shop()
    offer = shop.public.shop_jokers[0]
    shop.public.shop_jokers[0] = replace(offer, edition=edition, price=offer.price + extra)
    owned = _buy(shop)
    run = record_gros_michel_extinction(_active(owned.public.jokers, seed))
    run.public.joker_slots = owned.public.joker_slots
    run.public.jokers[0].debuffed = debuffed
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    if not debuffed:
        assert (expected.random("cavendish") < 0.001) == (remaining == 0)
    result = apply_round_end_joker_extinction(run)
    assert result.public.joker_slots == 5 + (edition == "Negative" and remaining)
    assert len(result.public.jokers) == remaining and result.gros_michel_extinct
    assert "j_gros_michel" not in eligible_joker_keys_from_state(result, 1)
    assert result.rng_snapshot() == expected.snapshot()


def test_ceremonial_dagger_uses_total_egg_sale_price_without_selling_it():
    owned = _buy(_shop(441))
    assert owned.public.money == 6 and owned.generated_center_discovered("j_ceremonial")
    assert sell_joker_exact(owned, 0).public.money == 9
    dagger, = owned.public.jokers
    egg, = _buy(_shop(60)).public.jokers
    campfire, = _buy(_shop(85)).public.jokers
    assert (egg.sell_cost, egg.sell_value) == (2, 0)
    start = _active([dagger, egg, campfire])
    assert [joker.center for joker in start.public.jokers] == ["j_ceremonial", "j_campfire"]
    assert start.public.jokers[0].mult == 4 and start.public.jokers[1].x_mult == 1.0
    assert start.public.money == 4 and dagger.mult == 0
    saved = HeadlessRunState.restore(start.serialize())
    values = encode_public_observation(EnvStateFrame(saved.public)).values
    assert values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.mult")] == 4
    assert apply_supported_ordinary_play(saved, (0, 1)).public.score == 192
    saved.public.jokers[0].mult = 3
    with pytest.raises(HeadlessTransitionError, match="growth"):
        saved.serialize()


@pytest.mark.parametrize("victim", ["burglar", "dagger"])
def test_dagger_victim_cannot_trigger_later_at_blind_selection(victim):
    dagger, = _buy(_shop(441)).public.jokers
    target, = (_buy(_shop(60), 1) if victim == "burglar" else _buy(_shop(441))).public.jokers
    flat, = _buy(_shop(225)).public.jokers
    run = _active([dagger, target, flat])
    assert [joker.center for joker in run.public.jokers] == ["j_ceremonial", "j_joker"]
    assert run.public.jokers[0].mult == 6
    assert (run.public.hands_remaining, run.public.discards_remaining) == (4, 4)


def test_dagger_never_searches_past_a_protected_neighbor():
    dagger, = _buy(_shop(441)).public.jokers
    flat, = _buy(_shop(225)).public.jokers
    assert _active([flat, dagger]).public.jokers[1].mult == 0
    target, = _buy(_shop(60)).public.jokers
    target.eternal = True
    protected = _active([dagger, target, flat])
    assert len(protected.public.jokers) == 3 and protected.public.jokers[0].mult == 0
    target.eternal = False
    target.sell_cost = True
    with pytest.raises(HeadlessTransitionError, match="sell price"):
        _active([dagger, target])


@pytest.mark.parametrize(("seed", "rank", "suit", "seal", "position"), [
    (0, "A", "Diamonds", "Gold", 1), (2, "10", "Clubs", "Red", 2),
    (3, "10", "Diamonds", "Purple", 3), (4, "9", "Clubs", "Blue", 3),
])
def test_certificate_creates_a_permanent_ninth_card_once(seed, rank, suit, seal, position):
    owned = _buy(_unlocked_shop(45, "j_certificate", 6))
    assert owned.generated_center_discovered("j_certificate") and owned.public.money == 6
    assert sell_joker_exact(owned, 0).public.money == 9
    ordinary = _active([], seed)
    run = _active(owned.public.jokers, seed)
    expected = BalatroRNG.from_snapshot(ordinary.rng_snapshot())
    expected.pseudorandom_element_index(52, "cert_fr")
    expected.random("certsl")
    assert run.rng_snapshot() == expected.snapshot()
    assert len(run.public.hand) == 9 and run.public.hand_size == 8
    assert [(c.rank, c.suit) for c in run.draw_pile] == [(c.rank, c.suit) for c in ordinary.draw_pile]
    restored = HeadlessRunState.restore(run.serialize())
    card = restored.public.hand[position]
    assert (card.rank, card.suit, card.seal) == (rank, suit, seal)
    assert card.original_suit_nominal == (0.001 if suit == "Diamonds" else 0.002)
    assert card is restored.require_playing_card_order()[-1] is restored.public.owned_deck[-1]
    assert card.facing_observed and card.played_this_ante_observed and not card.played_this_ante
    played = apply_supported_ordinary_play(restored, (0, 1))
    assert len(played.public.hand) == 8 and len(played.public.owned_deck) == 53
    assert played.rng_snapshot() == expected.snapshot()


def test_certificate_debuff_and_unsupported_openings_do_not_roll():
    from games.balatro.env.deal import _deal_certificates

    owned = _buy(_unlocked_shop(45, "j_certificate", 6))
    owned.public.jokers[0].debuffed = True
    run = _active(owned.public.jokers)
    assert len(run.public.hand) == 8 and "cert_fr" not in run.rng.nodes
    run.public.phase = "DRAW_TO_HAND"
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="bounded opening"):
        _deal_certificates(run, 31)
    run.public.blind = Blind(BlindType.BOSS, 9999)
    run.public.boss_name = "The Wheel"
    with pytest.raises(HeadlessTransitionError, match="bounded opening"):
        _deal_certificates(run, 1)
    assert run.rng_snapshot() == before and len(run.public.owned_deck) == 52


def test_chaos_free_reroll_retains_paid_increases_and_sale_restores_price():
    shop = _shop(105)
    shop.reroll_cost = 7
    owned = _buy(shop)
    assert owned.public.money == 8 and owned.generated_center_discovered("j_chaos")
    assert owned.current_reroll_cost == 0 and owned.chaos_rerolls == 1
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 10 and sold.current_reroll_cost == 7
    assert sold.chaos_rerolls is None and "j_chaos" in eligible_joker_keys_from_state(sold, 1)
    first = reroll_base_main_shop(owned)
    assert (first.previous_cost, first.next_cost, first.run.public.money) == (0, 7, 8)
    restored = HeadlessRunState.restore(first.run.serialize())
    assert restored.chaos_rerolls == 0
    second = reroll_base_main_shop(restored)
    assert (second.previous_cost, second.next_cost, second.run.public.money) == (7, 8, 1)
    second.run.reset_shop_rerolls()
    assert second.run.current_reroll_cost == 0 and second.run.reroll_cost == 5
    assert owned.chaos_rerolls == 1 and owned.reroll_cost == 7


def test_chaos_public_reroll_cost_survives_restore_and_reveals_paid_price():
    from games.balatro.env.episode_backend import PPOHeadlessBackend, PPO_HEADLESS_BACKEND_SCHEMA
    from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA, encode_public_observation

    shop = _shop(105)
    shop.reroll_cost = 7
    owned = _buy(shop)
    free = reroll_base_main_shop(owned).run
    paid = reroll_base_main_shop(free).run
    from unittest.mock import Mock

    backend = PPOHeadlessBackend(Mock(spec=["decide"]))
    for run, expected in ((shop, 7), (owned, 0), (free, 7), (paid, 8)):
        frame = backend.restore({
            "schema": PPO_HEADLESS_BACKEND_SCHEMA, "tactical_actions": 0, "run": run.serialize(),
        })
        assert frame.info["reroll_cost"] == expected
        fields = PUBLIC_OBSERVATION_SCHEMA.feature_names
        values = encode_public_observation(frame).values
        assert values[fields.index("shop.reroll_cost.present")] == 1
        assert values[fields.index("shop.reroll_cost")] == expected


def test_chaos_stacks_before_d6_and_triggers_flash_card_without_cash():
    from games.balatro.jokers.flash_card import FlashCardJoker

    owned = _buy(_shop(105))
    owned.public.jokers.extend(_buy(_shop(105)).public.jokers)
    owned.joker_order_state = JokerOrderState(list(owned.public.jokers), list(owned.public.jokers))
    owned.reset_shop_rerolls()
    assert owned.chaos_rerolls == 2
    first = reroll_base_main_shop(owned)
    assert first.next_cost == 0 and first.run.chaos_rerolls == 1
    assert sell_joker_exact(first.run, 0).current_reroll_cost == 5
    run = _buy(_shop(105))
    run.public.jokers.append(FlashCardJoker())
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.d6_reroll_count = run.reroll_cost = run.public.money = 0
    free = reroll_base_main_shop(run)
    assert free.run.public.jokers[1].mult == 2
    assert free.next_cost == 0 and free.run.d6_reroll_count == 0
    d6 = reroll_base_main_shop(free.run)
    assert d6.next_cost == 1 and d6.run.d6_reroll_count == 1
    assert d6.run.public.jokers[1].mult == 4 and d6.run.public.money == 0
    assert EnvAction.from_alias("REROLL_SHOP") not in ShopTransitionEngine().legal_actions(d6.run)


def test_chaos_rejects_missing_or_stale_free_reroll_authority():
    payload = _buy(_shop(105)).serialize()
    for bad in (True, 2, -1):
        payload["private"]["chaos_rerolls"] = bad
        with pytest.raises(HeadlessTransitionError, match="free-reroll"):
            HeadlessRunState.restore(payload)
    del payload["private"]["chaos_rerolls"]
    with pytest.raises(HeadlessTransitionError, match="free-reroll"):
        HeadlessRunState.restore(payload)


def test_clever_rewards_two_pair_including_a_full_house_but_not_one_pair():
    owned = _buy(_shop(19), 1)
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64
    assert apply_supported_ordinary_play(run, (0, 1, 2, 3)).public.score == (20 + 42 + 80) * 2
    full = _active(owned.public.jokers, 4)
    assert apply_supported_ordinary_play(full, (0, 1, 2, 3, 4)).public.score == (40 + 44 + 80) * 4


@pytest.mark.parametrize("tarot", ["c_hanged_man", "c_strength", "c_tower"])
def test_cloud_nine_tracks_permanent_card_changes(tarot):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.round_end import _round_end_joker_dollars

    cloud = _buy(_shop(3)).public.jokers
    assert _round_end_joker_dollars(_active(cloud, 4)) == 4
    certificate = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    run = generate_forced_held_consumables(_active(cloud + certificate, 4), tarot)
    assert run.public.hand[3] is run.public.owned_deck[-1] and run.public.hand[3].rank == "9"
    assert _round_end_joker_dollars(run) == 5
    changed = use_held_targeted_tarot_exact(run, 0, (3,))
    assert _round_end_joker_dollars(HeadlessRunState.restore(changed.serialize())) == 4


def test_crafty_checks_the_actual_flush_including_wild():
    run = _active(_buy(_shop(5)).public.jokers, 18)
    assert apply_supported_ordinary_play(run, (0, 1, 3, 4, 6)).public.score == (35 + 40 + 80) * 4
    mixed = (0, 1, 2, 3, 4)
    assert apply_supported_ordinary_play(run, mixed).public.score == 15
    run.public.hand[2].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, mixed).public.score == (35 + 46 + 80) * 4


def test_crazy_checks_straight_shortcut_and_ace_wrap():
    crazy = _buy(_shop(164)).public.jokers
    straight = _active(crazy, 36)
    assert apply_supported_ordinary_play(straight, (3, 4, 5, 6, 7)).public.score == (30 + 20) * 16
    gaps = (0, 1, 2, 3, 4)
    assert apply_supported_ordinary_play(_active(crazy, 18), gaps).public.score == 15
    shortcut = _active(crazy + _buy(_shop(248), 1).public.jokers, 18)
    assert apply_supported_ordinary_play(shortcut, gaps).public.score == (30 + 46) * 16
    wrap = _active(crazy, 193)
    assert apply_supported_ordinary_play(wrap, (0, 1, 2, 6, 7)).public.score == 16


@pytest.mark.parametrize(("alias", "cost"), [
    ("BUY_JOKER", 4), ("BUY_CONSUMABLE", 3), ("BUY_VOUCHER", 10),
    ("OPEN_PACK", 4), ("REROLL_SHOP", 5),
])
def test_credit_card_matches_masks_and_exact_payment_at_debt_limit(alias, cost):
    shop = _buy(_shop(41))
    assert shop.public.money == 11 and shop.generated_center_discovered("j_credit_card")
    if alias == "BUY_CONSUMABLE":
        shop.public.shop_consumables = [_shop(0).public.shop_consumables[0]]
        shop = suppress_visible_shop_consumables_from_generation_pool(shop, shop.public.shop_consumables)
    elif alias == "BUY_VOUCHER":
        shop.public.shop_vouchers = [GeneratedShopVoucherItem("v_clearance_sale", 10, 10)]
    elif alias == "OPEN_PACK":
        shop.public.shop_boosters = [_pack(shop, "Buffoon")]
    engine = ShopTransitionEngine()
    action = EnvAction.from_alias(alias, {} if alias == "REROLL_SHOP" else {"slot": 0})
    shop.public.money = cost - 21
    assert action not in engine.legal_actions(shop)
    with pytest.raises(HeadlessTransitionError):
        engine.step(shop, action)
    shop.public.money += 1
    assert action in engine.legal_actions(shop)
    assert engine.step(shop, action).public.money == -20
    assert shop.public.money == cost - 20


def test_credit_card_stack_removal_and_free_offers_below_limit():
    first = _shop(41)
    first.public.money = 0
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    engine = ShopTransitionEngine()
    assert buy not in engine.legal_actions(first)
    shop = _buy(_shop(41))
    shop.public.money = -36
    assert buy not in engine.legal_actions(shop)
    shop.public.jokers.extend(_buy(_shop(41)).public.jokers)
    shop.joker_order_state = JokerOrderState(list(shop.public.jokers), list(shop.public.jokers))
    assert buy in engine.legal_actions(shop)
    shop.public.jokers[1].debuffed = True
    assert buy not in engine.legal_actions(shop)
    shop.public.jokers[1].debuffed = False
    sold = sell_joker_exact(shop, 1)
    assert sold.public.money == -35 and buy not in engine.legal_actions(sold)
    item = sold.public.shop_jokers[0]
    sold.public.shop_jokers[0] = replace(item, price=0, coupon_original_price=item.price)
    assert engine.step(sold, buy).public.money == -35


@pytest.mark.parametrize(("seed", "center", "cost", "rarity"), [
    (116, "j_delayed_grat", 4, 1), (147, "j_drivers_license", 7, 3),
    (66, "j_duo", 8, 3), (104, "j_dusk", 5, 2),
])
def test_delayed_gratification_through_dusk_purchases(seed, center, cost, rarity):
    shop = _unlocked_shop(seed, center, cost, rarity) if rarity == 3 else _shop(seed)
    assert shop.public.shop_jokers[1].center_key == center
    owned = _buy(shop, 1)
    assert owned.generated_center_discovered(center) and owned.public.money == 12 - cost
    assert center not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2 and not sold.public.jokers
    assert center in eligible_joker_keys_from_state(sold, rarity)


def test_delayed_gratification_and_drunkard_use_distinct_discard_counters():
    from games.balatro.env.round_end import _round_end_joker_dollars

    drunkard = _buy(_shop(2))
    assert drunkard.public.round_reset_discards == 5
    assert sell_joker_exact(drunkard, 0).public.round_reset_discards == 4
    run = _active(_buy(_shop(116), 1).public.jokers)
    assert _round_end_joker_dollars(run) == 8
    run.public.round_reset_discards = drunkard.public.round_reset_discards
    extra = apply_round_resource_baseline(run)
    assert _round_end_joker_dollars(extra) == 10
    extra.public.discards_used = 1
    extra.public.discards_remaining = 4
    assert _round_end_joker_dollars(extra) == 0
    extra.public.discards_used = extra.public.discards_remaining = 0
    assert _round_end_joker_dollars(extra) == 0
    run.public.jokers[0].debuffed = True
    assert _round_end_joker_dollars(run) == 0


def test_devious_straights_and_droll_flushes():
    from games.balatro.card import BalatroCard

    devious = _buy(_shop(44), 1).public.jokers
    assert apply_supported_ordinary_play(_active(devious, 36), (3, 4, 5, 6, 7)).public.score == 600
    assert apply_supported_ordinary_play(_active(devious, 193), (0, 1, 2, 6, 7)).public.score == 16
    gap = (0, 1, 2, 3, 4)
    assert apply_supported_ordinary_play(_active(devious, 18), gap).public.score == 15
    shortcut = _active(devious + _buy(_shop(248), 1).public.jokers, 18)
    assert apply_supported_ordinary_play(shortcut, gap).public.score == (30 + 46 + 100) * 4
    droll = _active(_buy(_shop(27)).public.jokers, 18)
    assert apply_supported_ordinary_play(droll, (0, 1, 3, 4, 6)).public.score == 1050
    assert apply_supported_ordinary_play(droll, gap).public.score == 15
    droll.public.hand[2].enhancement = "Wild"
    assert apply_supported_ordinary_play(droll, gap).public.score == (35 + 46) * 14
    flush = [BalatroCard(rank, "Clubs") for rank in "23456"]
    assert BalatroScorer().score(
        PokerHand.STRAIGHT_FLUSH, droll.public, flush, include_card_chips=True,
    ).total == (100 + 20) * 18


def test_diet_cola_double_tag_is_a_sale_only():
    from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact

    owned = _buy(_shop(54))
    assert destroy_inventory_only_joker_exact(owned, 0).tags == []
    sold = sell_joker_exact(owned, 0)
    assert sold.tags == ["tag_double"] and owned.tags == []
    owned.tags = ["tag_investment", "tag_double"]
    queued = HeadlessRunState.restore(sell_joker_exact(owned, 0).serialize())
    assert queued.tags == ["tag_investment", "tag_double", "tag_double"]
    assert owned.tags == ["tag_investment", "tag_double"]
    with pytest.raises(HeadlessTransitionError):
        sell_joker_exact(sold, 0)


def test_dna_first_single_play_copies_physical_modifiers_only_once():
    run = _active(_buy(_shop(66), 1).public.jokers)
    run.public.hand[0].seal = "Red"
    run.public.hand[0].enhancement = "Bonus"
    copied = apply_supported_ordinary_play(run, (0,))
    restored = HeadlessRunState.restore(copied.serialize())
    clone = restored.require_playing_card_order()[-1]
    assert clone is restored.public.owned_deck[-1] and any(card is clone for card in restored.public.hand)
    assert (clone.rank, clone.suit, clone.enhancement, clone.seal) == ("A", "Hearts", "Bonus", "Red")
    assert all(card is not clone for card in restored.discard_pile)
    assert len(apply_supported_ordinary_play(restored, (0,)).public.owned_deck) == 53
    assert len(apply_supported_ordinary_play(run, (0, 1)).public.owned_deck) == 52


def test_drivers_license_counts_only_current_enhancements():
    run = _active(_buy(_unlocked_shop(147, "j_drivers_license", 7, 3), 1).public.jokers)
    for card in run.draw_pile[:15]:
        card.enhancement = "Bonus"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64
    run.draw_pile[15].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 192
    run.draw_pile[15].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 192
    run.draw_pile[0].enhancement = None
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64


def test_duo_pair_predicate_and_dusk_final_play_retriggers():
    duo = _active(_buy(_unlocked_shop(66, "j_duo", 8, 3), 1).public.jokers)
    assert apply_supported_ordinary_play(duo, (0,)).public.score == 16
    assert apply_supported_ordinary_play(duo, (0, 1)).public.score == 128
    assert apply_supported_ordinary_play(duo, (0, 1, 2, 3)).public.score == 248
    dusk = _active(_buy(_shop(104), 1).public.jokers)
    dusk.public.hands_remaining = 2
    assert apply_supported_ordinary_play(dusk, (0, 1, 2)).public.score == 64
    dusk.public.hands_remaining = 1
    assert apply_supported_ordinary_play(dusk, (0, 1, 2)).public.score == 108
    dusk.public.hand[0].seal = "Red"
    dusk.public.hand[1].seal = "Gold"
    result = apply_supported_ordinary_play(dusk, (0, 1, 2))
    assert result.public.score == 130 and result.public.money == 10



def test_drunkard_reset_is_stored_before_the_water_removes_discards():
    from games.balatro.blinds.blind import Blind, BlindType
    from games.balatro.env.blind_start import prepare_supported_resource_boss_start

    run = _buy(_shop(2))
    run.public.phase = "BLIND_SELECT"
    run.public.blind = Blind(BlindType.BOSS, 20000)
    run.public.boss_name = "The Water"
    water = prepare_supported_resource_boss_start(run)
    assert water.boss_discards_sub == water.public.round_reset_discards == 5
    assert water.public.discards_remaining == 0


def test_copied_dusk_adds_one_trigger_per_active_effect_on_final_hand():
    blueprint, = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    dusk, = _buy(_shop(104), 1).public.jokers
    run = _active([blueprint, dusk])
    run.public.hands_remaining = 1
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == (10 + 22 * 3) * 2
    run.public.jokers[1].debuffed = True
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(run, (0, 1))


def test_egg_restored_sale_and_temperance_follow_round_growth():
    from games.balatro.env.round_end import apply_round_end_egg_growth

    run = _buy(_shop(60))
    assert sell_joker_exact(run, 0).public.money == 10
    for value in (5, 8):
        apply_round_end_egg_growth(run)
        run = HeadlessRunState.restore(run.serialize())
        assert run.public.jokers[0].sell_cost == value
        assert sell_joker_exact(run, 0).public.money == 8 + value
        held = generate_forced_held_consumables(run, "c_temperance")
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
        assert ShopTransitionEngine().step(held, action).public.money == 8 + value
    run.public.jokers[0].debuffed = True
    apply_round_end_egg_growth(run)
    assert run.public.jokers[0].sell_cost == 8


def test_erosion_generated_purchase_and_deck_authority():
    shop = _shop(17)
    assert shop.public.shop_jokers[0].center_key == "j_erosion"
    owned = _buy(shop)
    assert owned.generated_center_discovered("j_erosion") and owned.public.money == 6
    assert "j_erosion" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert "j_erosion" in eligible_joker_keys_from_state(sold, 2) and sold.public.money == 9
    shop.public.owned_deck = None
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in ShopTransitionEngine().legal_actions(shop)
    run = _active(owned.public.jokers)
    run.public.deck_name = None
    with pytest.raises(HeadlessTransitionError, match="Erosion"):
        apply_supported_ordinary_play(run, (0, 1))


def test_erosion_tracks_permanent_deck_instead_of_draw_pile():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact

    erosion = _buy(_shop(17)).public.jokers
    run = _active(erosion)
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64
    held = generate_forced_held_consumables(run, "c_hanged_man")
    thinner = use_held_targeted_tarot_exact(held, 0, (6, 7))
    restored = HeadlessRunState.restore(thinner.serialize())
    assert len(restored.public.owned_deck) == 50
    assert apply_supported_ordinary_play(restored, (0, 1)).public.score == 32 * (2 + 8)
    certificate = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    larger = _active(erosion + certificate, 4)
    assert len(larger.public.owned_deck) == 53
    assert apply_supported_ordinary_play(larger, (0, 1)).public.score == 60


def test_even_steven_only_counts_scored_even_ranks_per_trigger():
    owned = _buy(_shop(40), 1)
    run = _active(owned.public.jokers, 1)
    assert apply_supported_ordinary_play(run, (6, 7)).public.score == 14 * 10
    run.public.hand[6].seal = "Red"
    assert apply_supported_ordinary_play(run, (6, 7)).public.score == 16 * 14
    assert apply_supported_ordinary_play(run, (0, 6)).public.score == 16
    assert apply_supported_ordinary_play(run, (1,)).public.score == 14
    run.public.hand[7].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (0, 7)).public.score == 66
    tens = _active(owned.public.jokers, 5)
    assert apply_supported_ordinary_play(tens, (2,)).public.score == 75


def test_faceless_discard_needs_three_eligible_faces_in_one_action():
    run = _active(_buy(_shop(13)).public.jokers, 4)
    first = apply_supported_tactical_discard(run, (0, 1))
    assert first.public.money == run.public.money
    last = next(i for i, c in enumerate(first.public.hand) if c.rank == "J")
    assert apply_supported_tactical_discard(first, (last,)).public.money == run.public.money
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.money == run.public.money + 5
    run.public.hand[0].enhancement = "Stone"
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.money == run.public.money
    run.public.hand[0].enhancement = None
    run.public.hand[0].debuffed = True
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.money == run.public.money


def test_family_purchase_through_scoring_and_sale():
    shop = _unlocked_shop(39, "j_family", 8, 3)
    assert shop.public.shop_jokers[0].center_key == "j_family"
    owned = _buy(shop)
    assert owned.generated_center_discovered("j_family") and owned.public.money == 4
    assert "j_family" not in eligible_joker_keys_from_state(owned, 3)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_family" in eligible_joker_keys_from_state(sold, 3)

    run = _active(owned.public.jokers, 45)
    assert apply_supported_ordinary_play(run, (0, 1, 2)).public.score == (30 + 33) * 3
    for indices in ((0, 1, 2, 3), (0, 1, 2, 3, 4)):
        assert apply_supported_ordinary_play(run, indices).public.score == (60 + 44) * 7 * 4
    five = [*run.public.hand[:4], replace(run.public.hand[0])]
    assert BalatroScorer().score(
        PokerHand.FIVE_OF_A_KIND, run.public, five, include_card_chips=True,
    ).total == (120 + 55) * 12 * 4
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + owned.public.jokers, 45)
    assert apply_supported_ordinary_play(copied, (0, 1, 2, 3)).public.score == (60 + 44) * 7 * 16


def test_fibonacci_scoring_ranks_stone_and_retriggers():
    owned = _buy(_shop(122)).public.jokers
    run = _active(owned, 1)
    for index, chips in ((0, 11), (2, 8), (4, 5), (5, 3), (6, 2)):
        assert apply_supported_ordinary_play(run, (index,)).public.score == (5 + chips) * 9
    assert apply_supported_ordinary_play(run, (1, 2)).public.score == 14
    run.public.hand[6].seal = "Red"
    assert apply_supported_ordinary_play(run, (6, 7)).public.score == (10 + 6) * 26
    run.public.hand[7].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (1, 7)).public.score == 64


def test_flash_paid_reroll_persists_into_scoring():
    run = _buy(_shop(82))
    rerolled = reroll_base_main_shop(run)
    assert rerolled.previous_cost == 5 and rerolled.run.public.money == 2
    restored = HeadlessRunState.restore(rerolled.run.serialize())
    assert restored.public.jokers[0].mult == 2 and run.public.jokers[0].mult == 0
    assert apply_supported_ordinary_play(_active(restored.public.jokers), (0, 1)).public.score == 128


@pytest.mark.parametrize(("seed", "slot", "key", "cost", "rarity"), [
    (171, 0, "j_flower_pot", 6, 2), (59, 1, "j_fortune_teller", 6, 1),
    (92, 1, "j_four_fingers", 7, 2),
])
def test_flower_pot_through_four_fingers_purchases(seed, slot, key, cost, rarity):
    shop = _unlocked_shop(seed, key, cost) if key == "j_flower_pot" else _shop(seed)
    assert shop.public.shop_jokers[slot].center_key == key
    owned = _buy(shop, slot)
    assert owned.public.money == 12 - cost and owned.generated_center_discovered(key)
    assert key not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2
    assert key in eligible_joker_keys_from_state(sold, rarity)


def test_flower_pot_keeps_printed_suits_only_for_debuffed_scoring_cards():
    pot = _buy(_unlocked_shop(171, "j_flower_pot", 6)).public.jokers
    run = _active(pot, 45)
    assert apply_supported_ordinary_play(run, (0, 1, 2, 3)).public.score == (60 + 44) * 7 * 3
    assert apply_supported_ordinary_play(run, (0, 1, 2, 4)).public.score == (30 + 33) * 3
    cards = run.public.hand[:4]

    def score():
        return BalatroScorer().score(
            PokerHand.FOUR_OF_A_KIND, run.public, cards, include_card_chips=True,
        ).total

    cards[0].debuffed = True
    assert score() == (60 + 33) * 7 * 3
    cards[0].suit = "Hearts"
    cards[0].enhancement = "Wild"
    assert score() == (60 + 33) * 7
    cards[0].debuffed = False
    assert score() == (60 + 44) * 7 * 3
    cards[0].enhancement = "Stone"
    assert not pot[0]._covers_required_suits(cards, {})


def test_fortune_teller_inherits_and_updates_only_tarot_history():
    def use_tarot(run):
        held = generate_forced_held_consumables(run, "c_temperance")
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
        return ShopTransitionEngine().step(held, action)

    owned = _buy(use_tarot(_shop(59)), 1)
    assert owned.public.jokers[0].mult == 1
    used = use_tarot(owned)
    planet = use_planet_exact(generate_forced_held_consumables(used, "c_mercury"), 0)
    restored = HeadlessRunState.restore(use_celestial_offer_exact(planet, "c_black_hole").serialize())
    assert restored.public.jokers[0].mult == restored.require_tarot_count() == 2
    observation = encode_public_observation(EnvStateFrame(restored.public))
    assert observation.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.mult")] == 2
    assert BalatroScorer().score(PokerHand.HIGH_CARD, restored.public).total == 15 * 4
    snapshot = restored.serialize()
    snapshot["private"]["consumable_usage_totals"]["tarot"] = 1
    with pytest.raises(HeadlessTransitionError, match="Tarot usage"):
        HeadlessRunState.restore(snapshot)


def test_fortune_teller_requires_authoritative_tarot_count():
    shop = _shop(59)
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    shop.consumable_usage_observed = False
    assert action not in ShopTransitionEngine().legal_actions(shop)
    shop.consumable_usage_observed = True
    shop.consumable_usage_totals["tarot"] = 1
    assert action not in ShopTransitionEngine().legal_actions(shop)


def test_four_fingers_overlapping_straight_flush_and_removal():
    owned = _buy(_shop(92), 1)
    run = _active(owned.public.jokers, 9)
    # A K J 7 of Spades plus an off-suit Queen. Each subset needs four cards.
    assert apply_supported_ordinary_play(run, (0, 1, 3, 4)).public.score == (30 + 41) * 4
    assert apply_supported_ordinary_play(run, (0, 1, 4, 7)).public.score == (35 + 38) * 4
    assert apply_supported_ordinary_play(run, (0, 1, 3, 4, 7)).public.score == (100 + 48) * 8
    assert apply_supported_ordinary_play(run, (0, 1, 3, 7)).public.score == 16
    sold = _active(sell_joker_exact(owned, 0).public.jokers, 9)
    assert apply_supported_ordinary_play(sold, (0, 1, 3, 4, 7)).public.score == 16


def test_gift_card_generated_purchase_and_stacked_growth_leave_shop_offers_unchanged():
    from games.balatro.env.round_end import apply_round_end_sell_growth

    shop = _shop(66)
    assert [(item.center_key, item.price) for item in shop.public.shop_jokers] == [
        ("j_gift", 6), ("j_dna", 8),
    ]
    bought = _buy(shop)
    assert bought.public.money == 6 and bought.generated_center_discovered("j_gift")
    assert "j_gift" not in eligible_joker_keys_from_state(bought, 2)
    assert sell_joker_exact(bought, 0).public.money == 9
    assert "j_gift" in eligible_joker_keys_from_state(sell_joker_exact(bought, 0), 2)
    acquired = _buy(_shop(66)).public.jokers[0]
    bought.public.jokers.append(acquired)
    bought.joker_order_state = JokerOrderState(list(bought.public.jokers), list(bought.public.jokers))
    before = bought.rng_snapshot()
    offers = tuple(bought.public.shop_jokers)
    apply_round_end_sell_growth(bought)
    assert [joker.sell_cost for joker in bought.public.jokers] == [5, 5]
    acquired.debuffed = True
    apply_round_end_sell_growth(bought)
    assert [joker.sell_cost for joker in bought.public.jokers] == [6, 6]
    assert bought.rng_snapshot() == before and tuple(bought.public.shop_jokers) == offers


def test_gift_card_ordinary_clear_precedes_blue_seal_and_requires_a_win():
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind

    run = _active(_buy(_shop(66)).public.jokers)
    run.public.phase = "ROUND_EVAL"
    run.public.last_played_hand = "PAIR"
    run.public.hand[0].seal = "Blue"
    run.public.score = 0
    with pytest.raises(HeadlessTransitionError, match="uncleared"):
        cash_out_baseline_ordinary_blind(run)
    run.public.score = run.public.blind.requirement
    result = cash_out_baseline_ordinary_blind(run)
    assert result.public.jokers[0].sell_cost == 4
    assert result.public.consumables[0].center_key == "c_mercury"
    assert not hasattr(result.public.consumables[0], "gift_bonus")
    assert run.public.jokers[0].sell_cost == 3 and not run.public.consumables


def test_gift_card_egg_sale_temperance_dagger_discount_and_restore():
    from games.balatro.env.round_end import apply_round_end_sell_growth

    run = _buy(_shop(66))
    egg, = _buy(_shop(60)).public.jokers
    run.public.jokers.append(egg)
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    for round_index in (1, 2):
        apply_round_end_sell_growth(run)
        run = HeadlessRunState.restore(run.serialize())
        gift, egg = run.public.jokers
        assert (egg.sell_value, egg.gift_bonus, egg.sell_cost) == (
            3 * round_index, round_index, 2 + 4 * round_index,
        )
        assert gift.sell_cost == 3 + round_index
    temperance = generate_forced_held_consumables(run, "c_temperance")
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    assert ShopTransitionEngine().step(temperance, use).public.money == 6 + 5 + 10
    sold = sell_joker_exact(run, 0)
    assert sold.public.money == 11
    retained = HeadlessRunState.restore(sold.serialize())
    assert sell_joker_exact(retained, 0).public.money == 21
    dagger = _buy(_shop(441)).public.jokers
    assert _active(dagger + retained.public.jokers).public.jokers[0].mult == 20
    discounted = reprice_exact_generated_shop(retained, discount_percent=50)
    assert discounted.public.jokers[0].sell_cost == 9
    apply_round_end_sell_growth(discounted)
    assert discounted.public.jokers[0].sell_cost == 12
    retained.public.jokers[0].sell_cost += 1
    stale = generate_forced_held_consumables(retained, "c_temperance")
    assert use not in ShopTransitionEngine().legal_actions(stale)
    with pytest.raises(HeadlessTransitionError, match="stale Gift Card"):
        _active(dagger + retained.public.jokers)
    with pytest.raises(HeadlessTransitionError):
        sell_joker_exact(retained, 0)


def _held_sell_costs(run):
    values = encode_public_observation(EnvStateFrame(run.public)).values
    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    return tuple(values[names.index(f"consumables.{slot}.sell_cost")] for slot in range(3))


@pytest.mark.parametrize("kind", ["Tarot", "Planet", "Spectral"])
def test_gift_card_preserves_held_bonus_and_public_sale_value(kind):
    from games.balatro.env.round_end import apply_round_end_sell_growth
    from games.balatro.env.spectral_inventory import generate_held_spectral

    run = _buy(_shop(66))
    if kind == "Spectral":
        generate_held_spectral(run)
    else:
        run = generate_forced_held_consumables(run, "c_hermit" if kind == "Tarot" else "c_mercury")
    original = run.serialize()
    assert "gift_bonus" not in original["public"]["consumables"][0]
    assert HeadlessRunState.restore(original).serialize() == original
    apply_round_end_sell_growth(run)
    restored = HeadlessRunState.restore(run.serialize())
    assert restored.public.consumables[0].gift_bonus == 1
    assert _held_sell_costs(restored) == (
        3 if kind == "Spectral" else 2, 0, 0,
    )
    from games.balatro.env.discount_voucher_redemption import redeem_exact_discount_voucher

    restored.public.money = 25
    restored.public.shop_vouchers = [GeneratedShopVoucherItem("v_clearance_sale", 10, 10)]
    clearance = redeem_exact_discount_voucher(restored, 0)
    clearance.public.shop_vouchers = [GeneratedShopVoucherItem("v_liquidation", 10, 7)]
    discounted = redeem_exact_discount_voucher(clearance, 0)
    sold = HeadlessRunState.restore(sell_joker_exact(discounted, 0).serialize())
    assert _held_sell_costs(sold) == (2, 0, 0)
    if kind == "Planet":
        used = use_planet_exact(sold, 0)
    elif kind == "Tarot":
        used = ShopTransitionEngine().step(sold, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}))
    else:
        return
    assert not used.public.consumables
    fresh = generate_forced_held_consumables(used, "c_venus")
    assert _held_sell_costs(fresh) == (1, 0, 0)


@pytest.mark.parametrize("bad", [False, -1, 0, 1.0])
def test_gift_card_rejects_invalid_snapshot_bonuses(bad):
    run = generate_forced_held_consumables(_buy(_shop(66)), "c_hermit")
    for area in ("jokers", "consumables"):
        payload = run.serialize()
        payload["public"][area][0]["gift_bonus"] = bad
        with pytest.raises(HeadlessTransitionError, match="Gift Card bonus"):
            HeadlessRunState.restore(payload)


@pytest.mark.parametrize("seed, index", [(9, 1), (147, 2)])
def test_gluttonous_and_greedy_trigger_only_on_scoring_suits(seed, index):
    run = _active(_buy(_shop(seed)).public.jokers, 4)
    hand = (0, 1, 2)
    assert apply_supported_ordinary_play(run, hand).public.score == (30 + 30) * 6
    if index == 1:
        assert apply_supported_ordinary_play(run, (1, 3, 4)).public.score == 24 * 2
    else:
        assert apply_supported_ordinary_play(run, (0, 1, 4)).public.score == 30 * 2
    run.public.hand[index].seal = "Red"
    assert apply_supported_ordinary_play(run, hand).public.score == (30 + 40) * 9
    run.public.hand[0].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, hand).public.score == (30 + 40) * 12
    run.public.hand[index].debuffed = True
    assert BalatroScorer().score(
        PokerHand.THREE_OF_A_KIND, run.public, run.public.hand[:3], include_card_chips=True,
    ).total == (30 + 20) * 6


def test_golden_cashout_adds_four_after_interest():
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind

    run = _active(_buy(_shop(141)).public.jokers)
    run.public.phase = "ROUND_EVAL"
    run.public.score = run.public.blind.requirement
    run.public.money = 4
    reward = run.public.blind.reward + run.public.hands_remaining
    assert cash_out_baseline_ordinary_blind(run).public.money == 4 + reward + 4
    run.public.jokers[0].debuffed = True
    assert cash_out_baseline_ordinary_blind(run).public.money == 4 + reward
    run.public.jokers.clear()
    run.joker_order_state = JokerOrderState([], [])
    assert cash_out_baseline_ordinary_blind(run).public.money == 4 + reward


def test_green_joker_updates_before_scoring_and_once_per_manual_discard():
    run = _active(_buy(_shop(98), 1).public.jokers)
    first = apply_supported_ordinary_play(run, (0, 1))
    assert first.public.score == 32 * 3 and first.public.jokers[0].mult == 1
    second = apply_supported_ordinary_play(HeadlessRunState.restore(first.serialize()), (0,))
    assert second.public.jokers[0].mult == 2
    for indices, expected in (((0, 1), 1), ((0,), 0), ((0,), 0)):
        second = apply_supported_tactical_discard(second, indices)
        assert second.public.jokers[0].mult == expected


@pytest.mark.parametrize("seed, debuffed, extinct", [(0, False, True), (48, False, False), (0, True, False)])
@pytest.mark.parametrize("edition", [None, "Foil", "Holographic", "Polychrome", "Negative"])
def test_gros_michel_extinction_roll_and_cavendish_pool(seed, debuffed, extinct, edition):
    owned = _buy(_shop(37)).public.jokers
    assert apply_supported_ordinary_play(_active(owned), (0, 1)).public.score == 32 * 17
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    start = pristine_red_white_reset(seed)
    start.public.shop_inflation_observed = True
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=start, center_key="j_gros_michel", rarity=1, base_cost=5, edition=edition, resamples=0,
    ))
    run.public.jokers[0].debuffed = debuffed
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    if not debuffed:
        assert (expected.random("gros_michel") < 1 / 6) == extinct
    result = apply_round_end_joker_extinction(run)
    assert result.rng_snapshot() == expected.snapshot()
    assert result.public.joker_slots == 5 + (edition == "Negative" and not extinct)
    assert result.gros_michel_extinct is extinct
    assert len(result.public.jokers) == int(not extinct)
    assert ("j_cavendish" in eligible_joker_keys_from_state(result, 1)) == extinct
    assert "j_gros_michel" not in eligible_joker_keys_from_state(result, 1)


@pytest.mark.parametrize(("seed", "key", "cost", "rarity"), [
    (337, "j_hack", 6, 2),
    (13, "j_hanging_chad", 4, 1),
])
def test_scoring_retrigger_purchases(seed, key, cost, rarity):
    shop = _unlocked_shop(seed, key, cost, rarity) if key == "j_hanging_chad" else _shop(seed)
    assert shop.public.shop_jokers[0].center_key == key
    owned = _buy(shop)
    assert owned.public.money == 12 - cost and owned.generated_center_discovered(key)
    assert key not in eligible_joker_keys_from_state(owned, rarity)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 12 - cost + cost // 2
    assert key in eligible_joker_keys_from_state(sold, rarity)


def test_hack_repeats_only_scoring_low_ranks():
    hack = _buy(_shop(337)).public.jokers
    run = _active(hack, 1)
    play = apply_supported_ordinary_play
    assert play(run, (5, 6, 7)).public.score == (10 + 8) * 2
    assert play(run, (5,)).public.score == 5 + 3 * 2
    assert play(run, (4,)).public.score == 5 + 5 * 2
    assert play(run, (3,)).public.score == 5 + 7
    assert play(_active(hack, 4), (7,)).public.score == 5 + 4 * 2
    run.public.hand[5].enhancement = "Stone"
    assert play(run, (0, 5)).public.score == 5 + 11 + 50


def test_hanging_chad_targets_first_scoring_card_even_when_debuffed():
    chad = _buy(_unlocked_shop(13, "j_hanging_chad", 4, 1)).public.jokers
    run = _active(chad, 1)
    assert apply_supported_ordinary_play(run, (0, 6, 7)).public.score == (10 + 2 * 4) * 2
    from games.balatro.blinds.blind import Blind, BlindType

    run.public.boss_name = "The Head"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == "Hearts"
    assert run.public.hand[6].debuffed and not run.public.hand[7].debuffed
    assert apply_supported_ordinary_play(run, (0, 6, 7)).public.score == (10 + 2) * 2


@pytest.mark.parametrize("copy_chad", [False, True])
def test_hack_and_hanging_chad_stack_with_dusk_blueprint_and_seals(copy_chad):
    blueprint, = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    hack, = _buy(_shop(337)).public.jokers
    chad, = _buy(_unlocked_shop(13, "j_hanging_chad", 4, 1)).public.jokers
    dusk, = _buy(_shop(104), 1).public.jokers
    pair = [chad, hack] if copy_chad else [hack, chad]
    run = _active([blueprint, *pair, dusk], 1)
    run.public.hands_remaining = 1
    run.public.hand[6].seal = "Gold"
    run.public.hand[7].seal = "Red"
    result = apply_supported_ordinary_play(run, (6, 7))
    first, second = (7, 4) if copy_chad else (6, 5)
    assert result.public.score == (10 + 2 * (first + second)) * 2
    assert result.public.money == run.public.money + 3 * first
    assert all(not hasattr(card, "_projection_extra_retriggers") for card in result.public.hand)


def test_half_joker_counts_kickers_and_stones():
    run = _active(_buy(_shop(12)).public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1, 2)).public.score == 32 * 22
    assert apply_supported_ordinary_play(run, (0, 1, 2, 4)).public.score == 32 * 2
    run.public.hand[4].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (0, 1, 2, 4)).public.score == 82 * 2


def _hallucination_run(seed, tag):
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    owned = _buy(_shop(42))
    run.public.jokers = owned.public.jokers
    run.joker_order_state = owned.joker_order_state
    run.draw_pile = run.require_playing_card_order()
    if tag == "paid":
        run.public.phase = "SHOP"
        run.public.shop_active = True
        run.public.money = 12
        pack = "p_arcana_normal_1"
        run.public.shop_boosters = [GeneratedShopBoosterItem(
            pack, "Arcana", "Arcana Pack", 4, 4, 3, 1, 1, run.generated_center_discovered(pack),
        )]
    else:
        if tag == "ethereal":
            run.public.ante = 2
        run.tags = ["tag_" + tag]
    return run


@pytest.mark.parametrize(("tag", "seed", "reward"), [
    ("buffoon", 4, "c_high_priestess"), ("standard", 4, "c_high_priestess"),
    ("meteor", 4, "c_high_priestess"), ("charm", 4, "c_high_priestess"),
    ("paid", 4, "c_high_priestess"), ("ethereal", 4, None),
    ("ethereal", 0, "c_wheel_of_fortune"), ("buffoon", 0, None),
    ("charm", 11, "c_devil"),
])
def test_hallucination_reserves_after_visible_choices(tag, seed, reward):
    from games.balatro.env.pack import open_pending_tag_pack_exact

    run = _hallucination_run(seed, tag)

    def open_pack(source):
        if tag == "paid":
            action = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
            engine = ShopTransitionEngine()
            assert action in engine.legal_actions(source)
            return engine.step(source, action)
        options = {tag + "_variant": 1} if tag in ("charm", "meteor") else {}
        return open_pending_tag_pack_exact(source, **options)

    disabled = run.copy()
    disabled.public.jokers[0].debuffed = True
    control = open_pack(disabled)
    opened = HeadlessRunState.restore(open_pack(run).serialize())
    assert opened.pack_choices == control.pack_choices
    assert opened.pack_choices_remaining == control.pack_choices_remaining
    node = f"halu{run.public.ante}"
    assert node in opened.rng.nodes and node not in run.rng.nodes and node not in control.rng.nodes
    assert not control.public.consumables
    assert [item.center_key for item in opened.public.consumables] == ([reward] if reward else [])
    if seed == 11:
        assert opened.pack_choices[0] == "c_high_priestess"
        assert reward not in opened.pack_choices


@pytest.mark.parametrize("slots", [0, 1, 2])
def test_hallucination_tag_pack_reservations_stop_before_rolling_without_room(slots):
    from copy import deepcopy
    from games.balatro.env.pack import open_pending_tag_pack_exact

    run = _hallucination_run(4, "buffoon")
    run.public.consumable_slots = slots
    single = open_pending_tag_pack_exact(run)
    run.public.jokers.append(deepcopy(run.public.jokers[0]))
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    opened = open_pending_tag_pack_exact(run)
    assert [item.center_key for item in opened.public.consumables] == ["c_high_priestess", "c_hermit"][:slots]
    if slots < 2:
        assert opened.rng_snapshot() == single.rng_snapshot()
    assert ("halu1" in opened.rng.nodes) == bool(slots)


def test_hallucination_unknown_odds_or_metadata_block_pack_without_mutation():
    from games.balatro.env.pack import open_pending_tag_pack_exact
    from games.balatro.jokers.oops_all_6s import OopsAll6sJoker

    run = _hallucination_run(4, "paid")
    run.public.jokers[0].debuffed = 0
    action = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    assert action not in ShopTransitionEngine().legal_actions(run)
    run = _hallucination_run(4, "standard")
    run.public.jokers.append(OopsAll6sJoker())
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="Hallucination"):
        open_pending_tag_pack_exact(run)
    assert run.rng_snapshot() == before and run.tags == ["tag_standard"] and not run.pack_choices


def test_hiker_generated_purchase_and_redraw_after_sale():
    from games.balatro.env.blind_progression import exit_shop_to_selected_blind
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round

    owned = _buy(_shop(35), 1)
    assert owned.public.money == 7 and owned.generated_center_discovered("j_hiker")
    assert "j_hiker" not in eligible_joker_keys_from_state(owned, 2)
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers, 2)
    run.blind_progression_state.set_status("Small", "Current")
    card = run.public.hand[0]
    assert (card.rank, card.suit) == ("Q", "Diamonds")
    card.seal = "Red"
    card.permanent_bonus = 5
    run.public.score = run.public.blind.requirement - 1
    cleared = apply_supported_ordinary_play(run, (0,))
    assert cleared.public.score == run.public.score + 5 + 15 + 20
    assert card.permanent_bonus == 5
    saved = HeadlessRunState.restore(cleared.serialize())
    assert saved.discard_pile[0].permanent_bonus == 15
    shop = resolve_supported_ordinary_round(saved, saved.require_blind_progression_state()).run
    sold = sell_joker_exact(shop, 0)
    next_round = start_supported_nonboss_blind(exit_shop_to_selected_blind(sold))
    queen = next_round.public.hand[2]
    assert (queen.rank, queen.suit, queen.permanent_bonus) == ("Q", "Diamonds", 15)
    obs = encode_public_observation(EnvStateFrame(next_round.public))
    assert obs.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("hand.2.permanent_bonus")] == 15
    assert apply_supported_ordinary_play(next_round, (2,)).public.score == 5 + 25 * 2


def test_hiker_retriggers_and_copies_only_grow_active_scoring_cards():
    from games.balatro.blinds.blind import Blind, BlindType

    blueprint, = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    hiker, = _buy(_shop(35), 1).public.jokers
    hack, = _buy(_shop(337)).public.jokers
    run = _active([blueprint, hiker, hack], 1)
    run.public.hand[7].seal = "Red"
    result = apply_supported_ordinary_play(run, (0, 6, 7))
    assert result.public.score == (10 + 2 + 12 + 2 + 12 + 22) * 2
    assert [card.permanent_bonus for card in result.discard_pile] == [0, 20, 30]
    run.public.boss_name = "The Head"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == "Hearts"
    muted = apply_supported_ordinary_play(run, (0, 6, 7))
    assert [card.permanent_bonus for card in muted.discard_pile] == [0, 0, 30]
    assert muted.public.score == (10 + 2 + 12 + 22) * 2


def test_hiker_dna_copy_precedes_scoring_and_tarot_preserves_chips():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact

    dna = _buy(_shop(66), 1).public.jokers
    hiker = _buy(_shop(35), 1).public.jokers
    run = _active(dna + hiker)
    run.public.hand[0].permanent_bonus = 5
    one = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert one.discard_pile[0].permanent_bonus == 10
    clone = one.require_playing_card_order()[-1]
    assert clone.permanent_bonus == 5
    slot = next(i for i, card in enumerate(one.public.hand) if card is clone)
    held = generate_forced_held_consumables(one, "c_tower")
    converted = use_held_targeted_tarot_exact(held, 0, (slot,))
    stone = converted.require_playing_card_order()[-1]
    assert stone.is_stone and stone.permanent_bonus == 5
    slot = next(i for i, card in enumerate(converted.public.hand) if card is stone)
    result = apply_supported_ordinary_play(converted, (slot,))
    assert result.public.score == one.public.score + 5 + 50 + 5
    assert result.require_playing_card_order()[-1].permanent_bonus == 10


@pytest.mark.parametrize("bad", [-5, 1, 5.0, False])
def test_hiker_malformed_bonus_rejected_before_score(bad):
    run = _active(_buy(_shop(35), 1).public.jokers)
    run.public.hand[0].permanent_bonus = bad
    with pytest.raises(HeadlessTransitionError):
        apply_supported_ordinary_play(run, (0,))
    assert run.public.score == 0


def _hit_the_road():
    return _buy(_unlocked_shop(62, "j_hit_the_road", 8, 3))


def test_hit_the_road_restored_discard_growth_scoring_and_reset():
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind

    owned = _hit_the_road()
    assert owned.public.money == 4 and owned.generated_center_discovered("j_hit_the_road")
    assert "j_hit_the_road" not in eligible_joker_keys_from_state(owned, 3)
    assert sell_joker_exact(owned, 0).public.money == 8
    run = _active(owned.public.jokers, 4)
    first = apply_supported_tactical_discard(run, (0, 1))
    assert first.public.jokers[0].x_mult == 2.0
    second = apply_supported_tactical_discard(HeadlessRunState.restore(first.serialize()), (0,))
    result = HeadlessRunState.restore(second.serialize())
    assert result.public.jokers[0].x_mult == 2.5
    assert apply_supported_ordinary_play(result, (0,)).public.score == 37
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + result.public.jokers)
    assert apply_supported_ordinary_play(copied, (0, 1)).public.score == 64 * 2.5 * 2.5
    result.public.phase = "ROUND_EVAL"
    result.public.score = result.public.blind.requirement
    assert cash_out_baseline_ordinary_blind(result).public.jokers[0].x_mult == 1.0
    assert result.public.jokers[0].x_mult == 2.5


def test_hit_the_road_uses_current_active_ranks_and_hook_before_scoring():
    from games.balatro.blinds.blind import Blind, BlindType
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact

    run = _active(_hit_the_road().public.jokers, 4)
    held = generate_forced_held_consumables(run, "c_strength")
    changed = use_held_targeted_tarot_exact(held, 0, (1,))
    assert apply_supported_tactical_discard(changed, (0, 1, 2)).public.jokers[0].x_mult == 2.0
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    run.public.boss_name = "The Hook"
    hooked = apply_supported_ordinary_play(run, (4,))
    assert [card.rank for card in hooked.discard_pile] == ["J", "6", "7"]
    assert hooked.public.jokers[0].x_mult == 1.5 and hooked.public.score == 18
    run.public.boss_name = "The Goad"
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == "Spades"
    run.public.hand[1].enhancement = "Stone"
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.jokers[0].x_mult == 1.5


@pytest.mark.parametrize("value", [True, 0.5, 1.25, float("inf")])
def test_hit_the_road_rejects_unreachable_growth(value):
    saved = _hit_the_road().serialize()
    saved["public"]["jokers"][0]["x_mult"] = value
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


def test_hologram_counts_dna_before_scoring_and_certificate_before_play():
    owned = _buy(_shop(35))
    assert owned.public.money == 5 and owned.generated_center_discovered("j_hologram")
    assert "j_hologram" not in eligible_joker_keys_from_state(owned, 2)
    assert sell_joker_exact(owned, 0).public.money == 8
    dna = _buy(_shop(66), 1).public.jokers
    run = _active(owned.public.jokers + dna)
    assert run.public.jokers[0].x_mult == 1.0
    copied = apply_supported_ordinary_play(run, (0,))
    assert copied.public.jokers[0].x_mult == 1.25 and copied.public.score == 20
    assert apply_supported_ordinary_play(copied, (0,)).public.jokers[0].x_mult == 1.25
    assert apply_supported_ordinary_play(run, (0, 1)).public.jokers[0].x_mult == 1.0
    cert = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    opening = HeadlessRunState.restore(_active(owned.public.jokers + cert).serialize())
    assert len(opening.public.hand) == 9
    obs = encode_public_observation(EnvStateFrame(opening.public))
    assert obs.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.x_mult")] == 1.25


@pytest.mark.parametrize("debuffed", [False, True])
def test_hologram_counts_standard_picks_only(debuffed):
    from games.balatro.env.pack import choose_pack_option_exact, open_pending_tag_pack_exact

    run = pristine_red_white_reset(4)
    run.public.shop_inflation_observed = True
    owned = _buy(_shop(35))
    run.public.jokers = owned.public.jokers
    run.public.jokers[0].debuffed = debuffed
    run.joker_order_state = owned.joker_order_state
    run.tags = ["tag_standard"]
    opened = open_pending_tag_pack_exact(run)
    assert opened.public.jokers[0].x_mult == 1.0
    first = HeadlessRunState.restore(choose_pack_option_exact(opened, 0).serialize())
    assert first.public.jokers[0].x_mult == (1.0 if debuffed else 1.25)
    second = HeadlessRunState.restore(choose_pack_option_exact(first, 0).serialize())
    assert second.public.jokers[0].x_mult == (1.0 if debuffed else 1.5)
    assert len(second.require_playing_card_order()) == 54
    assert run.public.jokers[0].x_mult == 1.0


def test_hologram_unchanged_by_conversion_and_removal():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact

    run = _active(_buy(_shop(35)).public.jokers)
    for tarot in ("c_tower", "c_hanged_man"):
        held = generate_forced_held_consumables(run, tarot)
        run = use_held_targeted_tarot_exact(held, 0, (0,))
        assert run.public.jokers[0].x_mult == 1.0
    assert len(run.require_playing_card_order()) == 51
    saved = run.serialize()
    saved["public"]["jokers"][0]["x_mult"] = 1.1
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


def test_ice_cream_generated_restore_copy_and_decay():
    owned = _buy(_shop(25), 1)
    assert owned.public.money == 7 and owned.generated_center_discovered("j_ice_cream")
    assert "j_ice_cream" not in eligible_joker_keys_from_state(owned, 1)
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    assert apply_supported_tactical_discard(run, (0,)).public.jokers[0].chips == 100
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1)).serialize())
    assert result.public.score == (32 + 100) * 2
    assert result.public.jokers[0].chips == 95 and run.public.jokers[0].chips == 100
    assert apply_supported_ordinary_play(result, (0,)).public.jokers[0].chips == 90
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = apply_supported_ordinary_play(_active(blueprint + owned.public.jokers), (0, 1))
    assert copied.public.score == (32 + 200) * 2 and copied.public.jokers[1].chips == 95
    assert copied.public.phase == "ROUND_EVAL"


@pytest.mark.parametrize("blocked", [False, True])
def test_ice_cream_last_five_returns_to_pool_without_sale_even_if_hand_blocked(blocked):
    from games.balatro.blinds.blind import Blind, BlindType
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    start = pristine_red_white_reset(0 if blocked else 48)
    start.public.shop_inflation_observed = True
    start = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=start, center_key="j_ice_cream", rarity=1, base_cost=5, edition=None, resamples=0,
    ))
    run = start_supported_nonboss_blind(start)
    run.public.jokers[0].chips = 5
    if blocked:
        assert run.blind_progression_state.boss_name == "The Psychic"
        run.public.boss_name = run.blind_progression_state.boss_name
        run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1)).serialize())
    assert result.public.score == (0 if blocked else (32 + 5) * 2)
    assert not result.public.jokers and result.public.money == run.public.money
    assert "j_ice_cream" in eligible_joker_keys_from_state(result, 1)
    assert len(run.public.jokers) == 1


@pytest.mark.parametrize("bad", [0, 6, 105, 5.0, True])
def test_ice_cream_rejects_invalid_chips(bad):
    snapshot = _buy(_shop(25), 1).serialize()
    snapshot["public"]["jokers"][0]["chips"] = bad
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(snapshot)


def test_idol_unlocked_offer_uses_retained_target_and_legacy_snapshots_stay_guarded():
    from games.balatro.env.observation_encoding import RANKS, SUITS

    shop = _unlocked_shop(119, "j_idol", 6, 2)
    assert shop.idol_target == ("J", "Diamonds")
    purchase = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    owned = _buy(shop, 1)
    assert owned.public.money == 6 and owned.generated_center_discovered("j_idol")
    assert "j_idol" not in eligible_joker_keys_from_state(owned, 2)
    joker, = owned.public.jokers
    assert (joker.rank, joker.suit) == shop.idol_target
    obs = encode_public_observation(EnvStateFrame(owned.public))
    for field, choices in (("rank", RANKS), ("suit", SUITS)):
        pos = PUBLIC_OBSERVATION_SCHEMA.feature_names.index(f"jokers.0.{field}")
        assert obs.values[pos] == choices.index(getattr(joker, field)) + 1
    assert sell_joker_exact(owned, 0).public.money == 9
    saved = shop.serialize()
    assert "idol_target" not in saved["public"]
    del saved["private"]["idol_target"]
    legacy = HeadlessRunState.restore(saved)
    assert legacy.serialize() == saved
    assert purchase not in ShopTransitionEngine().legal_actions(legacy)
    invalid = owned.serialize()
    invalid["private"]["idol_target"] = {"$tuple": ["J", "Unknown"]}
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(invalid)


def test_idol_repeats_only_active_scoring_matches():
    from games.balatro.blinds.blind import Blind, BlindType

    run = _active(_buy(_unlocked_shop(119, "j_idol", 6), 1).public.jokers, 4)
    run.idol_target = ("J", "Diamonds")
    run = HeadlessRunState.restore(run.serialize())
    play = apply_supported_ordinary_play
    assert play(run, (0, 1, 2)).public.score == (30 + 30) * 3 * 2
    assert play(run, (2, 3, 4)).public.score == (10 + 14) * 2
    run.public.hand[0].enhancement = "Wild"
    run.public.hand[2].seal = "Red"
    assert play(run, (0, 1, 2)).public.score == (30 + 40) * 3 * 8
    run.public.boss_name = "The Window"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == "Diamonds" or card.enhancement == "Wild"
    assert play(run, (0, 1, 2)).public.score == (30 + 10) * 3


@pytest.mark.parametrize(("blind", "ante"), [("Small", 1), ("Boss", 2)])
def test_idol_uses_non_stone_permanent_order_and_next_ante_on_boss(blind, ante):
    from games.balatro.env.blind_progression import BlindProgressionState, finalize_won_round_progression

    run = pristine_red_white_reset(55)
    assert run.idol_target == ("4", "Diamonds")
    run.public.jokers = _buy(_unlocked_shop(119, "j_idol", 6), 1).public.jokers
    joker, = run.public.jokers
    joker.rank, joker.suit = run.idol_target
    for card in run.require_playing_card_order()[1:-1]:
        card.enhancement = "Stone"
    choices = [card for card in run.require_playing_card_order() if not card.is_stone]
    run.public.owned_deck = list(reversed(run.require_playing_card_order()))
    run.public.phase = "ROUND_EVAL"
    progression = BlindProgressionState(
        blind_on_deck=blind, **{f"{blind.lower()}_status": "Current"},
    )
    run.blind_progression_state = progression
    run.public.score = run.public.blind_score
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    key = f"idol{ante}"
    chosen = choices[expected.pseudorandom_element_index(2, key)]
    result, _ = finalize_won_round_progression(run, progression, blind_type=blind)
    updated, = result.public.jokers
    assert result.idol_target == (chosen.rank, chosen.suit) == (updated.rank, updated.suit)
    assert result.rng.nodes[key] == expected.nodes[key]
    assert run.idol_target == (joker.rank, joker.suit) == ("4", "Diamonds")


def test_idol_blueprint_scores_each_match_without_exposing_private_draw_order():
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    idol = _buy(_unlocked_shop(119, "j_idol", 6), 1).public.jokers
    run = _active(blueprint + idol, 55)
    joker = run.public.jokers[1]
    joker.rank, joker.suit = run.idol_target
    assert run.idol_target == ("4", "Diamonds")
    assert apply_supported_ordinary_play(run, (5,)).public.score == (5 + 4) * 4
    run.draw_pile.reverse()
    assert apply_supported_ordinary_play(run, (5,)).public.score == (5 + 4) * 4
    run.idol_target = ("4", "Spades")
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(run, (5,))


def test_idol_all_stone_fallback_does_not_advance_rng():
    from games.balatro.env.idol_round import reset_idol_target

    run = pristine_red_white_reset(55)
    before = run.rng_snapshot()
    for card in run.require_playing_card_order():
        card.enhancement = "Stone"
    reset_idol_target(run)
    assert run.idol_target == ("A", "Spades")
    assert run.rng_snapshot() == before


def _invisible_shop(*companions):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = _buy(_unlocked_shop(281, "j_invisible", 8, 3))
    for key, rarity, cost in companions:
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
            run=run, center_key=key, rarity=rarity, base_cost=cost, edition=None, resamples=0,
        ))
    return run


def test_invisible_waits_for_sale_after_two_active_rounds():
    from games.balatro.env.round_end import apply_round_end_effects

    run = _invisible_shop(("j_joker", 1, 2))
    assert run.public.money == 4 and run.generated_center_discovered("j_invisible")
    assert "j_invisible" not in eligible_joker_keys_from_state(run, 3)
    run.public.jokers[0].debuffed = True
    assert apply_round_end_effects(run).public.jokers[0].rounds == 0
    run.public.jokers[0].debuffed = False
    first = HeadlessRunState.restore(apply_round_end_effects(run).serialize())
    assert first.public.jokers[0].rounds == 1
    early = sell_joker_exact(first, 0)
    assert early.public.money == 8 and len(early.public.jokers) == 1
    assert early.rng_snapshot() == run.rng_snapshot()
    ready = HeadlessRunState.restore(apply_round_end_effects(first).serialize())
    kept = apply_round_end_effects(ready)
    assert ready.public.jokers[0].rounds == kept.public.jokers[0].rounds == 2
    assert len(kept.public.jokers) == 2 and "invisible" not in kept.rng.nodes
    obs = encode_public_observation(EnvStateFrame(kept.public))
    assert obs.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.rounds")] == 2
    assert len(sell_joker_exact(kept, 0).public.jokers) == 2
    empty = _invisible_shop()
    empty.public.jokers[0].rounds = 2
    sold = sell_joker_exact(empty, 0)
    assert not sold.public.jokers and "invisible" not in sold.rng.nodes


def test_invisible_full_row_uses_seeded_order_and_keeps_growth_and_duplicate_suppression():
    run = _invisible_shop(("j_joker", 1, 2), ("j_ice_cream", 1, 5), ("j_half", 1, 5), ("j_hack", 2, 6))
    run.public.jokers[0].rounds = 2
    run.public.jokers[2].chips = 55
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.pseudorandom_element_index(4, "invisible") == 1
    action = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    engine = ShopTransitionEngine()
    assert action in engine.legal_actions(run) and "invisible" not in run.rng.nodes
    sold = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert sold.rng_snapshot() == expected.snapshot()
    assert [j.center for j in sold.public.jokers] == ["j_joker", "j_ice_cream", "j_half", "j_hack", "j_ice_cream"]
    first, second = sold.public.jokers[1], sold.public.jokers[4]
    assert first is not second and first.chips == second.chips == 55
    assert sold.require_joker_order_state().creation_order[-1] is second
    assert sold.public.money == 8 and len(run.public.jokers) == 5
    reduced = sell_joker_exact(sold, 4)
    assert "j_ice_cream" not in eligible_joker_keys_from_state(reduced, 1)
    assert "j_ice_cream" in eligible_joker_keys_from_state(sell_joker_exact(reduced, 1), 1)


def test_invisible_sale_selects_original_creation_order_after_reordering():
    run = _invisible_shop(("j_joker", 1, 2), ("j_ice_cream", 1, 5), ("j_half", 1, 5), ("j_hack", 2, 6))
    row = run.public.jokers
    row[0].rounds = 2
    row[2].chips = 55
    row[2], row[4] = row[4], row[2]
    run.require_joker_order_state().set_physical_order(row, row)
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.pseudorandom_element_index(4, "invisible") == 1
    sold = HeadlessRunState.restore(sell_joker_exact(run, 0).serialize())
    assert [joker.center for joker in sold.public.jokers] == [
        "j_joker", "j_hack", "j_half", "j_ice_cream", "j_ice_cream",
    ]
    original, copied = sold.public.jokers[-2:]
    assert original is not copied and original.chips == copied.chips == 55
    assert sold.rng_snapshot() == expected.snapshot()


@pytest.mark.parametrize(("edition", "kept"), [("Negative", None), ("Foil", "Foil")])
def test_invisible_copy_strips_negative_and_reprices(edition, kept):
    from games.balatro.env.shop_pricing import set_owned_joker_edition

    run = _invisible_shop(("j_joker", 1, 2))
    run.public.jokers[0].rounds = 2
    set_owned_joker_edition(run.public, run.public.jokers[1], edition, "test")
    if edition == "Negative":
        run.public.joker_slots += 1
    sold = HeadlessRunState.restore(sell_joker_exact(run, 0).serialize())
    source, copy = sold.public.jokers
    assert source.edition == edition and copy.edition == kept
    assert (copy.cost, copy.sell_cost) == ((2, 1) if kept is None else (4, 2))
    assert sold.public.joker_slots == run.public.joker_slots


@pytest.mark.parametrize("center", ["j_caino", "j_triboulet", "j_yorick", "j_perkeo", "j_chicot"])
def test_invisible_sale_copies_legendary_with_no_active_boss_callback(center):
    run = _invisible_shop((center, 4, 20))
    run.public.jokers[0].rounds = 2
    sold = HeadlessRunState.restore(sell_joker_exact(run, 0).serialize())
    original, duplicate = sold.public.jokers
    assert original.center == duplicate.center == center and original is not duplicate
    assert center not in eligible_joker_keys_from_state(sold, 4)
    if center == "j_chicot":
        from games.balatro.env.joker_copy import copy_inventory_joker

        run.public.phase = "SELECTING_HAND"
        run.public.blind = Blind(BlindType.BOSS, 300)
        with pytest.raises(HeadlessTransitionError, match="Chicot Boss"):
            copy_inventory_joker(run, run.public.jokers[1], "Ankh")
        assert not run.public.blind.disabled


def test_invisible_rejects_unverified_candidate_before_roll_and_bad_saved_counter():
    from games.balatro.env.joker_sale import can_sell_joker_exact

    run = _invisible_shop(("j_joker", 1, 2), ("j_ice_cream", 1, 5))
    run.public.jokers[0].rounds = 2
    saved = run.serialize()
    saved["public"]["jokers"][0]["rounds"] = 3
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)
    run.public.jokers[1].sell_cost += 1
    assert not can_sell_joker_exact(run, 0)
    with pytest.raises(HeadlessTransitionError):
        sell_joker_exact(run, 0)
    assert "invisible" not in run.rng.nodes and run.public.money == 4


def test_invisible_duplicating_another_ready_invisible_resets_only_the_copy():
    from copy import deepcopy

    run = _invisible_shop()
    run.public.jokers[0].rounds = 2
    run.public.jokers.append(deepcopy(run.public.jokers[0]))
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    sold = HeadlessRunState.restore(sell_joker_exact(run, 0).serialize())
    assert [joker.rounds for joker in sold.public.jokers] == [2, 0]
    assert "j_invisible" not in eligible_joker_keys_from_state(sold, 3)


def test_joker_adds_four_in_order_and_only_when_active():
    flat = _buy(_shop(225)).public.jokers
    duo = _buy(_unlocked_shop(66, "j_duo", 8, 3), 1).public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(flat + duo), (0, 1)).public.score == 32 * (2 + 4) * 2
    assert play(_active(duo + flat), (0, 1)).public.score == 32 * (2 * 2 + 4)
    state = _active(flat).public
    for debuffed, expected in ((True, 64), (False, 192)):
        state.jokers[0].debuffed = debuffed
        assert BalatroScorer().score(
            PokerHand.PAIR, state, state.hand[:2], include_card_chips=True,
        ).total == expected


def test_jolly_uses_contained_pair_and_excludes_stone_rank():
    jolly = _buy(_shop(23)).public.jokers
    run = _active(jolly)
    play = apply_supported_ordinary_play
    assert play(run, (0,)).public.score == 16
    assert play(run, (0, 1)).public.score == 32 * 10
    assert play(run, (0, 1, 2, 3)).public.score == 62 * 10
    assert play(_active(jolly, 4), (0, 1, 2, 3, 4)).public.score == 84 * 12
    run.public.hand[1].enhancement = "Stone"
    assert play(run, (0, 1)).public.score == 66


@pytest.mark.parametrize("brush", [False, True])
@pytest.mark.parametrize("manacle", [False, True])
def test_juggler_opening_and_redraw_size_with_paint_brush_and_manacle(brush, manacle):
    from games.balatro.env.blind_start import start_supported_resource_boss

    owned = _buy(_shop(4))
    assert owned.public.hand_size == 9 and sell_joker_exact(owned, 0).public.hand_size == 8
    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run.public.jokers = owned.public.jokers
    run.joker_order_state = owned.joker_order_state
    run.public.hand_size = owned.public.hand_size + int(brush)
    if brush:
        run.public.vouchers = ["v_paint_brush"]
    if manacle:
        run.public.blind = Blind(BlindType.BOSS, requirement=1000, reward=5)
        run.public.boss_name = "The Manacle"
        opened = start_supported_resource_boss(run)
    else:
        opened = start_supported_nonboss_blind(run)
    expected = 9 + int(brush) - int(manacle)
    assert opened.public.hand_size == len(opened.public.hand) == expected
    redrawn = apply_supported_tactical_discard(opened, (0, 1))
    assert len(redrawn.public.hand) == expected
    assert len(apply_supported_ordinary_play(redrawn, (0,)).public.hand) == expected


def test_loyalty_card_pays_on_sixth_play_across_rounds():
    from games.balatro.env.blind_progression import exit_shop_to_selected_blind
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round

    owned = _buy(_shop(84), 1)
    assert owned.public.money == 7 and owned.generated_center_discovered("j_loyalty_card")
    assert "j_loyalty_card" not in eligible_joker_keys_from_state(owned, 2)
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    run.blind_progression_state.set_status("Small", "Current")
    for number in range(1, 5):
        if number == 4:
            run.public.score = run.public.blind.requirement - 1
        run = apply_supported_ordinary_play(run, (0,))
        assert run.public.jokers[0].hands == number
    shop = resolve_supported_ordinary_round(run, run.require_blind_progression_state()).run
    run = start_supported_nonboss_blind(exit_shop_to_selected_blind(shop))
    for number, score in ((5, 15), (6, 75), (7, 90)):
        run = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
        assert run.public.jokers[0].hands == number and run.public.score == score
        obs = encode_public_observation(EnvStateFrame(run.public))
        assert obs.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.hands")] == number


def test_loyalty_card_copies_share_payout_but_separate_cards_keep_their_own_counts():
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    loyalty = _buy(_shop(84), 1).public.jokers
    loyalty[0].hands = 11
    run = _active(blueprint + loyalty)
    assert apply_supported_tactical_discard(run, (0,)).public.jokers[1].hands == 11
    copied = apply_supported_ordinary_play(run, (0,))
    assert copied.public.score == 16 * 4 * 4
    assert copied.public.jokers[1].hands == 12
    other = _buy(_shop(84), 1).public.jokers
    separate = apply_supported_ordinary_play(_active(loyalty + other), (0,))
    assert separate.public.score == 16 * 4
    assert [joker.hands for joker in separate.public.jokers] == [12, 1]


def test_loyalty_card_blocked_hand_consumes_the_sixth_play():
    run = _active(_buy(_shop(84), 1).public.jokers, 0)
    run.public.jokers[0].hands = 5
    run.public.boss_name = "The Psychic"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    blocked = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert blocked.public.score == 0 and blocked.public.jokers[0].hands == 6
    saved = blocked.serialize()
    saved["public"]["jokers"][0]["hands"] = -1
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


def test_loyalty_card_debuff_blocks_scoring_and_unsupported_headless_play():
    run = _active(_buy(_shop(84), 1).public.jokers)
    joker, = run.public.jokers
    joker.hands = 6
    joker.debuffed = True
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand[:2], include_card_chips=True,
    ).total == 64
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(run, (0,))
    assert joker.hands == 6


def _luchador_boss(name, start, requirement=600):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(0)
    run.public.shop_inflation_observed = True
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_luchador", rarity=2, base_cost=5, edition=None, resamples=0,
    ))
    run.public.boss_name = name
    run.public.blind = Blind(BlindType.BOSS, requirement=requirement, reward=5)
    return start(run)


@pytest.mark.parametrize("by_index", [True, False])
def test_luchador_ordinary_sale_and_tactical_psychic_sale_through_cashout(by_index):
    from types import SimpleNamespace
    from games.balatro.actions import BalatroAction, SELL_JOKER
    from games.balatro.env.blind_start import start_supported_start_inert_boss
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.tactical_transition import apply_planned_tactical_step_with_evidence

    shop = _buy(_shop(100))
    assert shop.public.money == 7 and shop.generated_center_discovered("j_luchador")
    assert sell_joker_exact(shop, 0).public.money == 9
    boss = _luchador_boss("The Psychic", start_supported_start_inert_boss)
    assert not boss.public.blind.disabled and apply_supported_ordinary_play(boss, (0,)).public.score == 0
    def decide(state):
        return SimpleNamespace(action=BalatroAction(SELL_JOKER, target=0 if by_index else state.jokers[0]))

    engine = SimpleNamespace(decide=decide)
    sold, evidence = apply_planned_tactical_step_with_evidence(boss, engine)
    assert evidence.action.name == SELL_JOKER and evidence.action.target == 0
    assert evidence.selected_hand_indices == () and not evidence.before.blind.disabled
    assert evidence.after.blind.disabled and not evidence.after.jokers
    restored = HeadlessRunState.restore(sold.serialize())
    assert restored.public.money == boss.public.money + 2
    assert restored.rng_snapshot() == boss.rng_snapshot()
    assert "j_luchador" in eligible_joker_keys_from_state(restored, 2)
    assert not restored.require_joker_order_state().physical_order
    played = apply_supported_ordinary_play(restored, (0,))
    assert played.public.score == 16
    redrawn = apply_supported_tactical_discard(played, (0,))
    assert len(redrawn.public.hand) == 8 and redrawn.public.discards_remaining == 3
    redrawn.public.score = redrawn.public.blind.requirement - 1
    cleared = apply_supported_ordinary_play(redrawn, (0,))
    assert cash_out_supported_boss(cleared).public.phase == "SHOP"
    assert not boss.public.blind.disabled and len(boss.public.jokers) == 1


@pytest.mark.parametrize(("name", "method"), [
    ("The Water", "resource_boss"), ("The Needle", "resource_boss"),
    ("The Manacle", "resource_boss"), ("The Head", "static_suit_debuff_boss"),
    ("The Plant", "plant"), ("The Pillar", "pillar"), ("Verdant Leaf", "verdant_leaf"),
    ("Cerulean Bell", "cerulean_bell"), ("The House", "deterministic_facing_boss"),
    ("The Wheel", "wheel"), ("The Fish", "fish"), ("The Mark", "deterministic_facing_boss"),
])
def test_luchador_resolves_card_resource_and_facing_inverses_before_next_play(name, method):
    from games.balatro.env import blind_start, boss_facing
    from games.balatro.env.joker_sale import sell_luchador_during_boss

    owner = boss_facing if method in ("deterministic_facing_boss", "wheel", "fish") else blind_start
    run = _luchador_boss(name, getattr(owner, "start_supported_" + method))
    sold = sell_luchador_during_boss(run, 0)
    state = sold.public
    assert state.blind.disabled and (state.hands_remaining, state.discards_remaining) == (4, 4)
    assert state.hand_size == len(state.hand) == 8
    assert not any(c.debuffed or c.forced_selection for c in sold.require_playing_card_order())
    assert not any(c.face_down for c in state.hand)
    assert apply_supported_ordinary_play(sold, (0,)).public.score > 0
    assert len(apply_supported_tactical_discard(sold, (0,)).public.hand) == 8


@pytest.mark.parametrize(("name", "requirement"), [("The Wall", 1200), ("Violet Vessel", 1800)])
def test_luchador_can_clear_reduced_requirement_without_spending_a_hand(name, requirement):
    from games.balatro.env.blind_start import start_supported_requirement_only_boss
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.joker_sale import sell_luchador_during_boss

    run = _luchador_boss(name, start_supported_requirement_only_boss, requirement)
    run.public.score = 600
    run.unused_discards = 3
    sold = sell_luchador_during_boss(run, 0)
    assert sold.public.phase == "ROUND_EVAL"
    assert sold.public.blind_score == sold.public.blind.requirement == 600
    assert sold.unused_discards == 7 and sold.public.hands_remaining == 4
    assert cash_out_supported_boss(sold).public.phase == "SHOP"
    assert run.unused_discards == 3 and run.public.blind_score == requirement


@pytest.mark.parametrize("problem", ["Amber Acorn", "Crimson Heart", "debuff", "index", "extra"])
def test_luchador_rejects_inexact_sale_without_state_or_rng_change(problem):
    from games.balatro.env.blind_start import start_supported_start_inert_boss
    from games.balatro.env.joker_sale import sell_luchador_during_boss

    run = _luchador_boss("The Psychic", start_supported_start_inert_boss)
    if problem == "debuff":
        run.public.jokers[0].debuffed = True
    elif problem == "extra":
        run.public.blind.modifiers = ["unknown"]
    elif problem != "index":
        run.public.boss_name = problem
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError):
        sell_luchador_during_boss(run, False if problem == "index" else 0)
    assert run.rng_snapshot() == before and run.public.money == 4
    assert len(run.public.jokers) == 1 and not run.public.blind.disabled


def test_luchador_target_must_belong_to_current_visible_observation():
    from types import SimpleNamespace
    from games.balatro.actions import BalatroAction, SELL_JOKER
    from games.balatro.env.blind_start import start_supported_start_inert_boss
    from games.balatro.env.tactical_transition import apply_planned_tactical_step

    boss = _luchador_boss("The Psychic", start_supported_start_inert_boss)
    target = boss.public.jokers[0]
    engine = SimpleNamespace(decide=lambda state: SimpleNamespace(action=BalatroAction(SELL_JOKER, target=target)))
    with pytest.raises(HeadlessTransitionError, match="public observation"):
        apply_planned_tactical_step(boss, engine)
    assert boss.public.jokers == [target] and not boss.public.blind.disabled


def _lucky_cat_shop():
    run = pristine_red_white_reset(122)
    assert "j_lucky_cat" not in eligible_joker_keys_from_state(run, 2)
    run.require_playing_card_order()[0].enhancement = "Lucky"
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.money = 12
    return generate_base_main_shop(run).run


def test_lucky_cat_shop_depends_on_permanent_lucky_cards():
    owned = _buy(_lucky_cat_shop())
    assert owned.public.money == 6 and owned.generated_center_discovered("j_lucky_cat")
    assert "j_lucky_cat" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 9 and "j_lucky_cat" in eligible_joker_keys_from_state(sold, 2)
    sold.require_playing_card_order()[0].enhancement = None
    assert "j_lucky_cat" not in eligible_joker_keys_from_state(sold, 2)
    invalid = owned.serialize()
    invalid["public"]["jokers"][0]["x_mult"] = 1.1
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(invalid)


@pytest.mark.parametrize(("seed", "score", "dollars", "mult"), [
    (1, 16, 0, 1.0), (8, 393, 0, 1.25), (33, 20, 20, 1.25),
    (0, 420, 20, 1.25), (10, 850, 40, 1.5),
])
def test_lucky_cat_grows_once_per_activation_before_scoring(seed, score, dollars, mult):
    run = _active(_buy(_lucky_cat_shop()).public.jokers, seed)
    run.public.hand[0].enhancement = "Lucky"
    if seed == 10:
        run.public.hand[0].seal = "Red"
    after = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert after.public.score == score and after.public.money == run.public.money + dollars
    assert after.public.jokers[0].x_mult == mult and run.public.jokers[0].x_mult == 1.0
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    for _ in range(2 if seed == 10 else 1):
        expected.random("lucky_mult")
        expected.random("lucky_money")
    assert after.rng_snapshot() == expected.snapshot()


def test_lucky_cat_blueprint_copies_score_not_growth_and_excludes_inactive_cards():
    cat = _buy(_lucky_cat_shop()).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + cat, 0)
    run.public.hand[0].enhancement = "Lucky"
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.jokers[1].x_mult == 1.25
    assert result.public.score == 525 and result.public.money == 24
    kicker = apply_supported_ordinary_play(run, (0, 4, 5))
    assert kicker.rng_snapshot() == run.rng_snapshot()
    assert kicker.public.jokers[1].x_mult == 1.0
    run.public.boss_name = "The Head"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == "Hearts"
    muted = apply_supported_ordinary_play(run, (0,))
    assert muted.rng_snapshot() == run.rng_snapshot()
    assert muted.public.jokers[1].x_mult == 1.0


def test_lusty_counts_only_scored_hearts_per_trigger():
    run = _active(_buy(_shop(54), 1).public.jokers)
    play = apply_supported_ordinary_play
    assert play(run, (0, 1)).public.score == 32 * 5
    assert play(run, (0, 1, 4)).public.score == 32 * 5
    run.public.hand[0].seal = "Red"
    run.public.hand[1].enhancement = "Wild"
    assert play(run, (0, 1)).public.score == 43 * 11
    run.public.hand[0].debuffed = True
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand[:2], include_card_chips=True,
    ).total == 21 * 5


def test_mad_joker_uses_contained_two_pair():
    mad = _buy(_shop(79)).public.jokers
    pairs, full = _active(mad), _active(mad, 4)
    play = apply_supported_ordinary_play
    assert play(pairs, (0, 1)).public.score == 64
    assert play(pairs, (0, 1, 2, 3)).public.score == 62 * 12
    assert play(full, (0, 1, 2)).public.score == 60 * 3
    assert play(full, (0, 1, 2, 3, 4)).public.score == 84 * 14


@pytest.mark.parametrize("blind", [BlindType.SMALL, BlindType.BIG, BlindType.BOSS])
def test_madness_grows_and_destroys_only_on_nonboss_selection(blind):
    from games.balatro.env.blind_start import start_supported_start_inert_boss

    run = pristine_red_white_reset(0)
    run.public.shop_inflation_observed = True
    run.public.jokers = _buy(_shop(29)).public.jokers + _buy(_shop(225)).public.jokers
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.public.blind = Blind(blind, requirement=600, reward=5)
    if blind is BlindType.BOSS:
        run.public.boss_name = "The Psychic"
        active = start_supported_start_inert_boss(run)
        assert len(active.public.jokers) == 2 and active.public.jokers[0].x_mult == 1.0
    else:
        active = start_supported_nonboss_blind(run)
        assert len(active.public.jokers) == 1 and active.public.jokers[0].x_mult == 1.5
    saved = HeadlessRunState.restore(active.serialize())
    assert saved.public.jokers[0].x_mult == active.public.jokers[0].x_mult


def test_mail_rebate_uses_each_matching_non_stone_discard():
    run = pristine_red_white_reset(23)
    run.public.shop_inflation_observed = True
    run.public.jokers = _buy(_shop(36)).public.jokers
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.public.jokers[0].rank = run.mail_rebate_rank
    run = start_supported_nonboss_blind(run)
    assert run.mail_rebate_rank == "8"
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.money == run.public.money + 10
    run.public.hand[1].enhancement = "Stone"
    assert apply_supported_tactical_discard(run, (0, 1, 2)).public.money == run.public.money + 5


def _marble_start(seed=0):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    return acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_marble", rarity=2, base_cost=6, edition=None, resamples=0,
    ))


@pytest.mark.parametrize(("seed", "blind", "identity", "position"), [
    (0, BlindType.SMALL, ("7", "Diamonds", 0.001), 52),
    (1, BlindType.BIG, ("A", "Spades", 0.004), 38),
    (48, BlindType.BOSS, ("6", "Clubs", 0.002), 14),
])
def test_marble_before_shuffle_preserves_hidden_identity_and_draw_count(seed, blind, identity, position):
    from games.balatro.env.blind_start import start_supported_static_suit_debuff_boss

    run = _marble_start(seed)
    run.public.blind = Blind(blind, requirement=600, reward=5)
    if blind is BlindType.BOSS:
        run.public.boss_name = "The Head"
    if blind is BlindType.BIG:
        run.draw_pile = list(reversed(run.public.deck))
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    expected.pseudorandom_element_index(52, "marb_fr")
    order = list(range(53))
    expected.shuffle_in_place(order, "nr1")
    start = start_supported_static_suit_debuff_boss if blind is BlindType.BOSS else start_supported_nonboss_blind
    dealt = HeadlessRunState.restore(start(run).serialize())
    assert dealt.rng_snapshot() == expected.snapshot()
    assert len(run.public.owned_deck) == 52 and "marb_fr" not in run.rng.nodes
    assert len(dealt.public.hand) == dealt.public.hand_size == 8
    cards = dealt.require_playing_card_order()
    assert len(cards) == len(dealt.public.owned_deck) == 53
    stone = cards[-1]
    assert stone is dealt.public.owned_deck[-1] is (dealt.draw_pile + dealt.public.hand)[position]
    assert (stone.rank, stone.suit, stone.original_suit_nominal) == identity
    assert stone.is_stone and stone.seal is None and stone.edition is None
    assert stone.played_this_ante_observed and not stone.played_this_ante
    assert all(c is cards[i] for c, i in zip(dealt.draw_pile, order[:-8], strict=True))
    assert {id(c) for c in dealt.public.hand} == {id(cards[i]) for i in order[-8:]}
    if seed == 0:
        played = apply_supported_ordinary_play(dealt, (7,))
        assert played.public.score == 55 and len(played.public.owned_deck) == 53


def test_marble_purchase_and_sale_preserve_preexisting_stones():
    shop = _shop(10)
    owned = _buy(shop)
    assert owned.public.money == 6 and owned.generated_center_discovered("j_marble")
    assert "j_marble" not in eligible_joker_keys_from_state(owned, 2)
    from games.balatro.env.deal import add_marble_stones_before_shuffle

    history = _marble_start()
    add_marble_stones_before_shuffle(history, 1)
    owned.public.deck = history.public.deck
    owned.public.owned_deck = history.public.owned_deck
    owned.playing_card_order = history.playing_card_order
    owned.draw_pile = history.draw_pile
    assert len(owned.draw_pile) == len(owned.public.deck) == 53
    sold = HeadlessRunState.restore(sell_joker_exact(owned, 0).serialize())
    assert sold.public.money == 9 and "j_marble" in eligible_joker_keys_from_state(sold, 2)
    assert len(sold.public.owned_deck) == 53 and sold.public.owned_deck[-1].is_stone
    assert "marb_fr" not in _active(sold.public.jokers).rng.nodes


def test_marble_copies_only_active_triggers_and_grows_hologram_per_stone():
    marble = _buy(_shop(10)).public.jokers
    hologram = _buy(_shop(35)).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    twice = HeadlessRunState.restore(_active(blueprint + marble + hologram, 0).serialize())
    assert twice.public.jokers[-1].x_mult == 1.5
    assert [(c.rank, c.suit) for c in twice.public.owned_deck[52:]] == [("7", "Diamonds"), ("10", "Diamonds")]
    once = _active(marble + blueprint + hologram, 0)
    assert once.public.jokers[-1].x_mult == 1.25 and len(once.public.owned_deck) == 53
    marble[0].debuffed = True
    muted = _active(blueprint + marble + hologram, 0)
    assert "marb_fr" not in muted.rng.nodes and muted.public.jokers[-1].x_mult == 1


def test_marble_rejects_unverified_destruction_order_before_mutating_input():
    owned = _buy(_shop(10)).public.jokers + _buy(_shop(29)).public.jokers
    with pytest.raises(HeadlessTransitionError, match="Marble Joker queue order"):
        _active(owned)
    assert owned[1].x_mult == 1.0


def test_marble_capacity_rejection_is_atomic():
    from games.balatro.env.deal import add_marble_stones_before_shuffle

    run = _marble_start()
    add_marble_stones_before_shuffle(run, 30)
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError, match="bounded pre-deal"):
        start_supported_nonboss_blind(run)
    assert run.serialize() == before


def _matador_owned():
    return _buy(_unlocked_shop(29, "j_matador", 7))


def _owned_joker_boss(owned, name, seed=0):
    from games.balatro.env.blind_start import (
        start_supported_start_inert_boss,
        start_supported_static_suit_debuff_boss,
    )

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.jokers = owned
    run.joker_order_state = JokerOrderState(list(owned), list(owned))
    run.public.boss_name = name
    run.public.blind = Blind(BlindType.BOSS, requirement=600, reward=5)
    if name == "The Head":
        return start_supported_static_suit_debuff_boss(run)
    return start_supported_start_inert_boss(run)


def test_matador_locked_shop_discovery_sale_and_ordinary_play():
    owned = _matador_owned()
    assert owned.generated_center_discovered("j_matador") and owned.public.money == 5
    assert "j_matador" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_matador" in eligible_joker_keys_from_state(sold, 2)
    active = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(active, (0,)).public.money == active.public.money


def test_matador_rejected_hand_and_disabled_psychic():
    from games.balatro.env.joker_sale import sell_luchador_during_boss

    matador = _matador_owned().public.jokers
    run = _owned_joker_boss(matador, "The Psychic")
    rejected = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert rejected.public.money == 12 and rejected.public.score == 0
    assert apply_supported_ordinary_play(run, (0, 1, 2, 3, 4)).public.money == 4
    luchador = _buy(_shop(100)).public.jokers
    disabled = sell_luchador_during_boss(_owned_joker_boss(luchador + matador, "The Psychic"), 0)
    paid = apply_supported_ordinary_play(disabled, (0,))
    assert paid.public.score == 16 and paid.public.money == disabled.public.money == 6


def test_matador_only_scored_debuffs_trigger_once():
    run = _owned_joker_boss(_matador_owned().public.jokers, "The Head", seed=48)
    assert [c.debuffed for c in run.public.hand[:5]] == [True, False, False, True, True]
    # Two Pair includes two debuffed Hearts. High Card ignores the Heart kicker.
    assert apply_supported_ordinary_play(run, (0, 1, 2, 3)).public.money == 12
    assert apply_supported_ordinary_play(run, (2, 4)).public.money == 4
    assert run.public.money == 4


@pytest.mark.parametrize("boss", ["The Psychic", "The Flint"])
def test_matador_blueprint_copies_accepted_and_rejected_rewards(boss):
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    matador = _matador_owned().public.jokers
    active = _owned_joker_boss(blueprint + matador, boss)
    assert apply_supported_ordinary_play(active, (0,)).public.money == 20
    matador[0].debuffed = True
    muted = _owned_joker_boss(blueprint + matador, boss)
    # Neither of these Bosses can disable a Joker. Reject an impossible snapshot.
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(muted, (0,))
    assert muted.public.money == 4


def test_matador_arm_only_when_level_decreases_and_tooth_does_not_trigger():
    matador = _matador_owned().public.jokers
    arm = _owned_joker_boss(matador, "The Arm")
    assert apply_supported_ordinary_play(arm, (0,)).public.money == 4
    arm.public.hand_levels["HIGH_CARD"] = 2
    lowered = apply_supported_ordinary_play(arm, (0,))
    assert lowered.public.money == 12 and lowered.public.hand_levels["HIGH_CARD"] == 1
    tooth = _owned_joker_boss(matador, "The Tooth")
    assert apply_supported_ordinary_play(tooth, (0,)).public.money == 3


def test_matador_flint_reserves_dollars_in_joker_order_for_bull():
    matador = _matador_owned().public.jokers
    bull = _buy(_shop(1)).public.jokers
    before = apply_supported_ordinary_play(_owned_joker_boss(matador + bull, "The Flint"), (0,))
    after = apply_supported_ordinary_play(_owned_joker_boss(bull + matador, "The Flint"), (0,))
    assert before.public.score == 38 and after.public.score == 22
    assert before.public.money == after.public.money == 12


def _andy_shop():
    return _unlocked_shop(115, "j_merry_andy", 7)


def test_merry_andy_generated_shop_resources_and_sale():
    shop = _andy_shop()
    owned = _buy(shop, 1)
    assert owned.public.money == 5 and owned.generated_center_discovered("j_merry_andy")
    assert "j_merry_andy" not in eligible_joker_keys_from_state(owned, 2)
    assert (owned.public.hand_size, owned.public.round_reset_discards) == (7, 7)
    sold = HeadlessRunState.restore(sell_joker_exact(owned, 0).serialize())
    assert (sold.public.hand_size, sold.public.round_reset_discards) == (8, 4)
    assert sold.public.discards_remaining == owned.public.discards_remaining == shop.public.discards_remaining
    assert sold.public.money == 8 and "j_merry_andy" in eligible_joker_keys_from_state(sold, 2)


@pytest.mark.parametrize(("field", "value"), [
    ("round_reset_discards_observed", False), ("round_reset_discards", True),
    ("hand_size", False), ("hand_size", 0),
])
def test_merry_andy_generated_purchase_requires_exact_resources(field, value):
    shop = _andy_shop()
    setattr(shop.public, field, value)
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    assert buy not in ShopTransitionEngine().legal_actions(shop)


@pytest.mark.parametrize(("name", "size", "discards"), [
    (None, 7, 7), ("The Water", 7, 0), ("The Manacle", 6, 7),
])
def test_merry_andy_opening_redraw_and_round_reset(name, size, discards):
    from games.balatro.env.blind_start import start_supported_resource_boss

    run = _buy(_andy_shop(), 1)
    run.public.phase = "BLIND_SELECT"
    run.public.shop_active = False
    if name:
        run.public.blind = Blind(BlindType.BOSS, requirement=20000, reward=5)
        run.public.boss_name = name
        opened = start_supported_resource_boss(run)
    else:
        opened = start_supported_nonboss_blind(run)
    assert opened.public.hand_size == len(opened.public.hand) == size
    assert opened.public.discards_remaining == discards
    assert opened.public.round_reset_discards == 7
    if discards:
        opened = apply_supported_tactical_discard(opened, (0, 1))
        assert opened.public.discards_remaining == 6 and len(opened.public.hand) == size
        assert apply_round_resource_baseline(opened).public.discards_remaining == 7
    else:
        assert opened.boss_discards_sub == 7
        with pytest.raises(HeadlessTransitionError, match="remaining discard"):
            apply_supported_tactical_discard(opened, (0,))
    assert len(apply_supported_ordinary_play(opened, (0,)).public.hand) == size


@pytest.mark.parametrize(("field", "value"), [
    ("round_reset_discards_observed", False), ("round_reset_discards", 2),
    ("round_reset_discards", True), ("hand_size", False),
])
def test_merry_andy_sale_fails_closed_on_invalid_resource_inverse(field, value):
    from games.balatro.env.joker_sale import can_sell_joker_exact

    owned = _buy(_andy_shop(), 1)
    setattr(owned.public, field, value)
    assert not can_sell_joker_exact(owned, 0)
    with pytest.raises(HeadlessTransitionError, match="Merry Andy"):
        sell_joker_exact(owned, 0)
    assert owned.public.money == 5 and len(owned.public.jokers) == 1


def test_midas_mask_converts_scored_faces_only_and_preserves_physical_cards():
    owned = _buy(_shop(131), 1)
    assert sell_joker_exact(owned, 0).public.money == 8
    run = _active(owned.public.jokers)
    kicker = apply_supported_ordinary_play(run, (0, 1, 2))
    assert all(c.enhancement is None for c in kicker.discard_pile)
    run.public.hand[2].enhancement = "Steel"
    run.public.hand[2].seal = "Red"
    after = HeadlessRunState.restore(apply_supported_ordinary_play(run, (2, 3, 4)).serialize())
    assert [(c.rank, c.enhancement) for c in after.discard_pile] == [("K", "Gold"), ("K", "Gold"), ("9", None)]
    assert after.discard_pile[0].seal == "Red"
    assert all(any(card is owned for owned in after.public.owned_deck) for card in after.discard_pile)
    assert run.public.hand[2].enhancement == "Steel"
    head = _owned_joker_boss(owned.public.jokers, "The Head", seed=48)
    played = apply_supported_ordinary_play(head, (2, 3))
    assert [c.enhancement for c in played.discard_pile] == ["Gold", None]


@pytest.mark.parametrize(("copy_first", "steel", "gold", "blue"), [
    (True, 81, 12, 3), (False, 54, 9, 2),
])
def test_mime_blueprint_held_cards_and_round_end(copy_first, steel, gold, blue):
    from games.balatro.env.round_end import _held_gold_dollars, apply_round_end_blue_seals

    owned = _buy(_shop(107), 1)
    mime = owned.public.jokers
    assert sell_joker_exact(owned, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + mime if copy_first else mime + blueprint)
    card = run.public.hand[1]
    card.enhancement, card.seal = "Steel", "Red"
    assert apply_supported_ordinary_play(run, (0,)).public.score == steel
    card.enhancement = "Gold"
    assert _held_gold_dollars(run) == gold
    card.seal = "Blue"
    run.public.last_played_hand = "HIGH_CARD"
    run.public.consumable_slots = 3
    assert len(apply_round_end_blue_seals(run).public.consumables) == blue
    run.public.consumable_slots = 1
    assert len(apply_round_end_blue_seals(run).public.consumables) == 1
    card.debuffed = True
    assert _held_gold_dollars(run) == 0 and not apply_round_end_blue_seals(run).public.consumables


@pytest.mark.parametrize(("seed", "bonus", "copied"), [(0, 11, 4), (6, 0, 9), (14, 23, 22)])
def test_misprint_seeded_range_and_independent_copy_rolls(seed, bonus, copied):
    owned = _buy(_shop(18))
    assert owned.generated_center_discovered("j_misprint") and owned.public.money == 8
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 10 and "j_misprint" in eligible_joker_keys_from_state(sold, 1)
    ordinary = _active(sold.public.jokers, seed)
    assert "misprint" not in apply_supported_ordinary_play(ordinary, (0,)).rng.nodes
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    for copies, amount in (([], bonus), (blueprint, bonus + copied)):
        run = _active(copies + owned.public.jokers, seed)
        before = HeadlessRunState.restore(run.serialize())
        expected = BalatroRNG.from_snapshot(run.rng_snapshot())
        for _ in range(1 + len(copies)):
            expected.randint("misprint", 0, 23)
        after = apply_supported_ordinary_play(run, (0,))
        assert after.public.score == 16 * (1 + amount)
        assert after.rng_snapshot() == expected.snapshot()
        assert apply_supported_ordinary_play(before, (0,)).serialize() == after.serialize()
        assert "misprint" not in run.rng.nodes


@pytest.mark.parametrize(("edition", "price", "score", "slots"), [
    ("Foil", 6, 66 * 12, 5), ("Holographic", 7, 16 * 22, 5),
    ("Polychrome", 9, 16 * 18, 5), ("Negative", 9, 16 * 12, 6),
])
def test_misprint_editions_preserve_one_roll_and_reverse_on_sale(edition, price, score, slots):
    from dataclasses import replace

    shop = _shop(18)
    offers = shop.public.shop_jokers
    offers[0] = replace(offers[0], edition=edition, price=price)
    owned = _buy(shop)
    assert (owned.public.money, owned.public.joker_slots) == (12 - price, slots)
    run = _active(owned.public.jokers, 0)
    run.public.joker_slots = slots
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert expected.randint("misprint", 0, 23) == 11
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == score
    assert result.rng_snapshot() == expected.snapshot()
    sold = sell_joker_exact(owned, 0)
    assert (sold.public.money, sold.public.joker_slots) == (12 - price + price // 2, 5)


@pytest.mark.parametrize("coupon", [False, True])
def test_discount_reprices_inflated_edition_before_purchase_and_again_after(coupon):
    from dataclasses import replace
    from games.balatro.env.shop_repricing import reprice_exact_generated_shop

    shop = _shop(18)
    shop.public.shop_inflation = 2
    offers = shop.public.shop_jokers
    offers[0] = replace(
        offers[0], edition="Negative", price=0 if coupon else 11,
        coupon_original_price=11 if coupon else None,
    )
    # $4 base + $5 edition + $2 inflation. Discount the total once.
    discounted = reprice_exact_generated_shop(shop, discount_percent=25)
    discounted.public.vouchers = ["v_clearance_sale"]
    offer = discounted.public.shop_jokers[0]
    assert (offer.price, offer.coupon_original_price) == ((0, 8) if coupon else (8, None))
    discounted.public.money = -2 if coupon else 7
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    if not coupon:
        before = discounted.serialize()
        assert action not in ShopTransitionEngine().legal_actions(discounted)
        assert discounted.serialize() == before
        discounted.public.money += 1
    owned = _buy(discounted)
    assert owned.public.money == (-2 if coupon else 0)
    assert (owned.public.jokers[0].cost, owned.public.jokers[0].sell_cost) == (8, 4)
    assert owned.public.joker_slots == 6
    reduced = reprice_exact_generated_shop(owned, discount_percent=50)
    reduced.public.vouchers.append("v_liquidation")
    restored = HeadlessRunState.restore(reduced.serialize())
    assert (restored.public.jokers[0].cost, restored.public.jokers[0].sell_cost) == (5, 2)
    sold = sell_joker_exact(restored, 0)
    assert sold.public.money == owned.public.money + 2
    assert sold.public.joker_slots == 5


def test_misprint_rejected_play_skips_random_draw():
    run = _owned_joker_boss(_buy(_shop(18)).public.jokers, "The Psychic")
    blocked = apply_supported_ordinary_play(run, (0,))
    assert blocked.public.score == 0 and blocked.rng_snapshot() == run.rng_snapshot()


def _bones_shop():
    return _unlocked_shop(253, "j_mr_bones", 5)


@pytest.mark.parametrize(("score", "phase", "saved", "money"), [
    (74, "GAME_OVER", False, 4), (75, "ROUND_EVAL", True, 4),
    (76, "ROUND_EVAL", True, 4), (300, "ROUND_EVAL", False, 7),
])
def test_mr_bones_precise_threshold_snapshot_and_ordinary_progression(score, phase, saved, money):
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round

    owned = _buy(_bones_shop())
    assert owned.public.money == 7 and owned.generated_center_discovered("j_mr_bones")
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers, 0)
    run.blind_progression_state.set_status("Small", "Current")
    run.public.hands_remaining = 1
    run.public.score = score - 16
    result = apply_supported_ordinary_play(run, (0,))
    payload = result.serialize()
    assert ("saved_by_mr_bones" in payload["private"]) is saved
    after = HeadlessRunState.restore(payload)
    assert after.public.phase == phase and after.saved_by_mr_bones is saved
    assert after.public.score == score and after.public.blind.requirement == 300
    assert len(after.public.jokers) == int(not saved)
    assert after.public.money == 4 and len(run.public.jokers) == 1
    if phase == "ROUND_EVAL":
        shop = resolve_supported_ordinary_round(after, after.require_blind_progression_state()).run
        assert shop.public.money == money and shop.public.phase == "SHOP"
        assert not shop.saved_by_mr_bones and "saved_by_mr_bones" not in shop.serialize()["private"]
        assert shop.blind_progression_state.small_status == "Defeated"
        from games.balatro.env.round_end import cash_out_baseline_ordinary_blind

        with pytest.raises(HeadlessTransitionError):
            cash_out_baseline_ordinary_blind(shop)


def test_mr_bones_saves_once_preserving_interest_gold_and_other_copy():
    from games.balatro.env.boss_cash_out import cash_out_supported_boss

    owned = _buy(_bones_shop()).public.jokers + _buy(_bones_shop()).public.jokers
    run = _owned_joker_boss(owned, "The Psychic")
    run.public.hands_remaining = 1
    run.public.money = 7
    run.public.score = 150
    run.public.hand[1].enhancement = "Gold"
    after = apply_supported_ordinary_play(run, (0,))
    assert after.saved_by_mr_bones and len(after.public.jokers) == 1
    assert after.public.score == 150 and after.public.money == 7
    shop = cash_out_supported_boss(after)
    assert shop.public.money == 12 and not shop.saved_by_mr_bones
    assert len(shop.public.jokers) == 1


def test_mr_bones_save_evidence_cannot_escape_failed_last_hand():
    run = _active(_buy(_bones_shop()).public.jokers, 0)
    run.public.score = 59
    assert apply_supported_ordinary_play(run, (0,)).public.phase == "SELECTING_HAND"
    run.public.hands_remaining = 1
    saved = apply_supported_ordinary_play(run, (0,))
    for attr, value in (("hands_remaining", 1), ("score", 74), ("score", 300), ("phase", "SHOP")):
        bad = saved.serialize()
        bad["public"][attr] = value
        with pytest.raises(HeadlessTransitionError):
            HeadlessRunState.restore(bad)
    bad = saved.serialize()
    bad["private"]["saved_by_mr_bones"] = 1
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(bad)


def test_mr_bones_consumption_restores_generated_pool_and_rejects_invalid_debuff():
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(0)
    run.public.shop_inflation_observed = True
    run.public.joker_generation_pools["2"].append({
        "key": "j_mr_bones", "rarity": 2, "cost": 5, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_mr_bones", rarity=2, base_cost=5, edition=None, resamples=0,
    ))
    active = start_supported_nonboss_blind(run)
    active.public.score = 59
    active.public.hands_remaining = 1
    saved = HeadlessRunState.restore(apply_supported_ordinary_play(active, (0,)).serialize())
    assert "j_mr_bones" not in eligible_joker_keys_from_state(active, 2)
    assert "j_mr_bones" in eligible_joker_keys_from_state(saved, 2)
    active.public.jokers[0].debuffed = True
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(active, (0,))


def test_mystic_summit_exact_zero_with_water_copies_reset_and_sale():
    from games.balatro.env.blind_start import start_supported_resource_boss

    summit = _buy(_shop(11))
    assert summit.public.money == 7 and sell_joker_exact(summit, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + summit.public.jokers)
    run.public.discards_remaining = 1
    assert apply_supported_ordinary_play(run, (0,)).public.score == 16
    run.public.discards_remaining = 0
    assert apply_supported_ordinary_play(run, (0,)).public.score == 16 * 31
    assert apply_supported_ordinary_play(apply_round_resource_baseline(run), (0,)).public.score == 16
    summit.public.phase = "BLIND_SELECT"
    summit.public.shop_active = False
    summit.public.blind = Blind(BlindType.BOSS, requirement=20000)
    summit.public.boss_name = "The Water"
    water = start_supported_resource_boss(summit)
    assert water.public.discards_remaining == 0
    control = water.copy()
    control.public.jokers = []
    control.joker_order_state = JokerOrderState([], [])
    chips = apply_supported_ordinary_play(control, (0,)).public.score
    assert apply_supported_ordinary_play(water, (0,)).public.score == chips * 16


def test_obelisk_purchase_sale_history_before_increment_and_physical_copy():
    owned = _buy(_shop(220))
    assert owned.public.money == 4 and owned.generated_center_discovered("j_obelisk")
    assert "j_obelisk" not in eligible_joker_keys_from_state(owned, 3)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_obelisk" in eligible_joker_keys_from_state(sold, 3)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers)
    first = apply_supported_ordinary_play(run, (0,))
    assert first.public.jokers[1].x_mult == 1.0 and first.public.score == 16
    run.public.hand_play_counts["PAIR"] = 1
    tied = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert tied.public.jokers[1].x_mult == 1.2 and tied.public.score == 23
    reset = apply_supported_ordinary_play(tied, (0,))
    assert reset.public.jokers[1].x_mult == 1.0 and reset.public.hand_play_counts["HIGH_CARD"] == 2
    assert run.public.jokers[1].x_mult == 1.0


def test_obelisk_repeated_growth_replays_and_rejection_keeps_multiplier():
    owned = _buy(_shop(220)).public.jokers
    run = _active(owned)
    run.public.hand_play_counts["PAIR"] = 5
    expected = 1.0
    for _ in range(3):
        expected += 0.2
        run = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
        assert run.public.jokers[0].x_mult == expected
    active = _owned_joker_boss(run.public.jokers, "The Psychic")
    active.public.hand_play_counts.update(run.public.hand_play_counts)
    rejected = apply_supported_ordinary_play(active, (0,))
    assert rejected.public.jokers[0].x_mult == expected and rejected.public.score == 0
    assert rejected.public.hand_play_counts["HIGH_CARD"] == 4


def test_obelisk_unprovable_history_and_invalid_growth_fail_closed():
    run = _active(_buy(_shop(220)).public.jokers)
    invalid = run.serialize()
    invalid["public"]["jokers"][0]["x_mult"] = 1.1
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(invalid)
    for value in (-1, False, 0.5):
        run.public.hand_play_counts["PAIR"] = value
        with pytest.raises(HeadlessTransitionError, match="Obelisk"):
            apply_supported_ordinary_play(run, (0,))
        assert run.public.jokers[0].x_mult == 1.0


@pytest.mark.parametrize(("rank", "chips"), [
    ("A", 11), ("9", 9), ("7", 7), ("5", 5), ("3", 3), ("K", 10), ("2", 2),
])
def test_odd_todd_rank_gate_and_red_seal(rank, chips):
    run = _active(_buy(_shop(91), 1).public.jokers)
    card = run.public.hand[0]
    card.rank = rank
    card.seal = "Red"
    bonus = 0 if rank in ("2", "K") else 31
    assert BalatroScorer().score(
        PokerHand.HIGH_CARD, run.public, [card], include_card_chips=True,
    ).total == 5 + 2 * (chips + bonus)


def test_odd_todd_excludes_stone_debuff_and_kicker_and_copies_each_trigger():
    todd = _buy(_shop(91), 1).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + todd)
    assert apply_supported_ordinary_play(run, (0, 1, 4)).public.score == (32 + 4 * 31) * 2
    run.public.hand[0].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (0,)).public.score == 55
    head = _owned_joker_boss(todd, "The Head", seed=48)
    assert apply_supported_ordinary_play(head, (0, 1)).public.score == (21 + 31) * 2


def test_onyx_agate_purchase_club_wild_copy_and_removal():
    owned = _buy(_unlocked_shop(45, "j_onyx_agate", 7))
    assert owned.generated_center_discovered("j_onyx_agate") and owned.public.money == 5
    assert "j_onyx_agate" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_onyx_agate" in eligible_joker_keys_from_state(sold, 2)
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1, 5)).public.score == 32 * 9
    run.public.hand[0].enhancement = "Wild"
    run.public.hand[1].seal = "Red"
    restored = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1)).serialize())
    assert restored.public.score == 43 * 23
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + owned.public.jokers)
    assert apply_supported_ordinary_play(copied, (0, 1)).public.score == 32 * 16
    run.public.hand[1].debuffed = True
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand[:2], include_card_chips=True,
    ).total == 21 * 9


def _oops_owned():
    return _buy(_unlocked_shop(51, "j_oops", 4))


def test_oops_purchase_sale_debuff_and_wheel_eligibility():
    from games.balatro.env.consumable_use import _wheel_joker_pool
    from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier

    owned = _oops_owned()
    assert owned.generated_center_discovered("j_oops") and owned.public.money == 8
    assert "j_oops" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 10 and "j_oops" in eligible_joker_keys_from_state(sold, 2)
    assert normal_probability_multiplier(sold.public, event="sale") == 1
    assert normal_probability_multiplier(owned.public, event="purchase") == 2
    assert _wheel_joker_pool(owned) == owned.public.jokers
    owned.public.jokers[0].debuffed = True
    with pytest.raises(HeadlessTransitionError):
        _wheel_joker_pool(owned)
    assert normal_probability_multiplier(owned.public, event="debuff") == 1


@pytest.mark.parametrize(("copies", "seed", "score", "money"), [
    (0, 1, 16, 4), (1, 1, 16, 24), (2, 1, 336, 24), (1, 5, 336, 4),
])
def test_oops_multiplies_lucky_odds_without_extra_draws(copies, seed, score, money):
    owned = [_oops_owned().public.jokers[0] for _ in range(copies)]
    run = _active(owned, seed)
    run.public.hand[0].enhancement = "Lucky"
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    expected.random("lucky_mult")
    expected.random("lucky_money")
    after = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert (after.public.score, after.public.money) == (score, money)
    assert after.rng_snapshot() == expected.snapshot()


def test_oops_glass_shatter_and_scoring_joker_odds():
    oops = _oops_owned().public.jokers
    for extra, remaining in (([], 52), (oops, 51)):
        run = _active(extra, 2)
        run.public.hand[0].enhancement = "Glass"
        result = apply_supported_ordinary_play(run, (0,))
        assert len(result.public.owned_deck) == remaining and result.public.score == 30

    for owned, seed, key, score, money in (
        (_buy(_shop(70)), 2, "business", 15, 6),
        (_buy(_unlocked_shop(112, "j_bloodstone", 7)), 48, "bloodstone", 24, 4),
    ):
        run = _active(oops + owned.public.jokers, seed)
        expected = BalatroRNG.from_snapshot(run.rng_snapshot())
        assert expected.random(key) >= 0.5
        result = apply_supported_ordinary_play(run, (0,))
        assert (result.public.score, result.public.money) == (score, money)
        assert result.rng_snapshot() == expected.snapshot()


def test_oops_eight_ball_and_hallucination_rolls_with_free_slots():
    from games.balatro.env.pack import open_pending_tag_pack_exact

    oops = _oops_owned().public.jokers
    run = _active(_buy(_shop(31)).public.jokers + oops, 0)
    after = apply_supported_ordinary_play(run, (4,))
    assert [item.center_key for item in after.public.consumables] == ["c_empress"]
    pack = _hallucination_run(0, "buffoon")
    pack.public.jokers.extend(oops)
    pack.joker_order_state = JokerOrderState(list(pack.public.jokers), list(pack.public.jokers))
    opened = open_pending_tag_pack_exact(pack)
    assert [item.center_key for item in opened.public.consumables] == ["c_chariot"]
    expected = BalatroRNG.from_snapshot(pack.rng_snapshot())
    assert expected.random("halu1") >= 0.5
    assert opened.rng.nodes["halu1"] == expected.nodes["halu1"]


@pytest.mark.parametrize(("key", "seed", "denominator"), [
    ("gros_michel", 3, 6), ("cavendish", 1760, 1000),
])
def test_oops_extinction_odds_restore_pool_without_sale(key, seed, denominator):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    if key == "cavendish":
        run = record_gros_michel_extinction(run)
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_" + key, rarity=1, base_cost=5 if key == "gros_michel" else 4,
        edition=None, resamples=0,
    ))
    run.public.jokers.extend(_oops_owned().public.jokers)
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert 1 / denominator <= expected.random(key) < 2 / denominator
    result = apply_round_end_joker_extinction(run)
    assert [joker.center for joker in result.public.jokers] == ["j_oops"]
    assert result.public.money == run.public.money and result.rng_snapshot() == expected.snapshot()
    assert result.gros_michel_extinct and "j_cavendish" in eligible_joker_keys_from_state(result, 1)


def test_oops_wheel_boss_uses_doubled_threshold_on_opening_and_redraw():
    from games.balatro.env.boss_facing import start_supported_wheel

    run = pristine_red_white_reset(0)
    run.public.shop_inflation_observed = True
    run.public.jokers = _oops_owned().public.jokers
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.public.blind = Blind(BlindType.BOSS, 20000)
    run.public.boss_name = "The Wheel"
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    rolls = [expected.random("wheel") for _ in range(8)]
    opened = start_supported_wheel(run)
    assert sum(c.face_down for c in opened.public.hand) == sum(v < 2 / 7 for v in rolls)
    assert opened.rng.nodes["wheel"] == expected.nodes["wheel"]
    kept = [c for c in opened.public.hand[2:] if c.face_down]
    replacement = [expected.random("wheel") for _ in range(2)]
    redrawn = apply_supported_tactical_discard(opened, (0, 1))
    assert sum(c.face_down for c in redrawn.public.hand) == len(kept) + sum(v < 2 / 7 for v in replacement)
    assert redrawn.rng.nodes["wheel"] == expected.nodes["wheel"]


def test_order_acquisition_sale_shortcut_four_fingers_wrap_and_copy():
    owned = _buy(_unlocked_shop(66, "j_order", 8, 3), 1)
    assert owned.public.money == 4 and owned.generated_center_discovered("j_order")
    assert "j_order" not in eligible_joker_keys_from_state(owned, 3)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_order" in eligible_joker_keys_from_state(sold, 3)
    order = owned.public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(order, 36), (3, 4, 5, 6, 7)).public.score == 50 * 4 * 3
    assert play(_active(order, 193), (0, 1, 2, 6, 7)).public.score == 16
    assert play(_active(order, 18), (0, 1, 2, 3, 4)).public.score == 15
    shortcut = _buy(_shop(248), 1).public.jokers
    assert play(_active(order + shortcut, 18), (0, 1, 2, 3, 4)).public.score == 76 * 4 * 3
    fingers = _buy(_shop(92), 1).public.jokers
    assert play(_active(order + fingers, 9), (0, 1, 3, 4, 7)).public.score == 148 * 8 * 3
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    assert play(_active(blueprint + order, 36), (3, 4, 5, 6, 7)).public.score == 50 * 4 * 9


@pytest.mark.parametrize("ranks", [("A", "2", "3", "4", "5"), ("10", "J", "Q", "K", "A")])
def test_order_ace_at_either_end(ranks):
    from games.balatro.card import BalatroCard

    state = _buy(_unlocked_shop(66, "j_order", 8, 3), 1).public
    cards = [BalatroCard(rank, "Clubs") for rank in ranks]
    assert BalatroScorer().score(PokerHand.STRAIGHT_FLUSH, state, cards).total == 100 * 8 * 3


def test_pareidolia_face_rules_on_stone_numbered_cards_and_after_sale():
    owned = _buy(_shop(374))
    assert owned.public.money == 7 and owned.generated_center_discovered("j_pareidolia")
    assert "j_pareidolia" not in eligible_joker_keys_from_state(owned, 2)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 9 and "j_pareidolia" in eligible_joker_keys_from_state(sold, 2)
    faceless = _buy(_shop(13)).public.jokers
    for jokers, money in ((owned.public.jokers, 9), (sold.public.jokers, 4)):
        run = _active(faceless + jokers)
        run.public.hand[0].enhancement = "Stone"
        assert apply_supported_tactical_discard(run, (0, 1, 4)).public.money == money
        run.public.hand[0].debuffed = True
        assert apply_supported_tactical_discard(run, (0, 1, 4)).public.money == 4
    midas = _active(_buy(_shop(131), 1).public.jokers + owned.public.jokers)
    midas.public.hand[0].enhancement = "Stone"
    gold = HeadlessRunState.restore(apply_supported_ordinary_play(midas, (0, 1)).serialize())
    assert [c.enhancement for c in gold.discard_pile] == ["Gold", "Gold"]
    business = _active(_buy(_shop(70)).public.jokers + owned.public.jokers)
    business.public.hand[0].enhancement = "Stone"
    expected = BalatroRNG.from_snapshot(business.rng_snapshot())
    expected.random("business")
    expected.random("business")
    result = apply_supported_ordinary_play(business, (0, 1))
    assert result.public.money == 6 and result.rng_snapshot() == expected.snapshot()


@pytest.mark.parametrize("name", ["The Plant", "The Mark"])
def test_pareidolia_all_cards_are_faces_for_boss_debuff_and_facing(name):
    from games.balatro.env.blind_start import start_supported_plant
    from games.balatro.env.boss_facing import start_supported_deterministic_facing_boss

    run = pristine_red_white_reset(48)
    run.public.jokers = _buy(_shop(374)).public.jokers
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.public.blind = Blind(BlindType.BOSS, 600, reward=5)
    run.public.boss_name = name
    if name == "The Plant":
        active = start_supported_plant(run)
        assert all(c.debuffed for c in active.require_playing_card_order())
        assert apply_supported_ordinary_play(active, (0,)).public.score == 5
    else:
        active = start_supported_deterministic_facing_boss(run)
        assert all(c.face_down for c in active.public.hand)
        assert all(c.face_down for c in apply_supported_ordinary_play(active, (0,)).public.hand)


def _set_suit_debuff(run, boss, suit):
    from games.balatro.blinds.blind import Blind, BlindType

    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    run.public.boss_name = boss
    for card in run.public.hand + run.public.deck:
        card.debuffed = card.suit == suit


def test_photograph_first_scored_face_repeats_and_sale():
    owned = _buy(_shop(61))
    photo = owned.public.jokers
    assert owned.generated_center_discovered("j_photograph")
    assert apply_supported_ordinary_play(_active(photo), (0, 1, 2)).public.score == 64
    kings = _active(photo)
    assert apply_supported_ordinary_play(kings, (2, 3)).public.score == 120
    kings.public.hand[2].seal = "Red"
    assert apply_supported_ordinary_play(kings, (2, 3)).public.score == 320
    _set_suit_debuff(kings, "The Goad", "Spades")
    assert apply_supported_ordinary_play(kings, (2, 3)).public.score == 80
    copied = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers + photo
    assert apply_supported_ordinary_play(_active(copied), (2, 3)).public.score == 240
    stone = _active(photo + _buy(_shop(374)).public.jokers)
    stone.public.hand[0].enhancement = "Stone"
    assert apply_supported_ordinary_play(stone, (0,)).public.score == 110
    sold = sell_joker_exact(owned, 0)
    assert apply_supported_ordinary_play(_active(sold.public.jokers), (2, 3)).public.score == 60


def test_raised_fist_rightmost_tie_rank_and_retriggers():
    from games.balatro.jokers.raised_fist import RaisedFistJoker

    fist = _buy(_shop(15)).public.jokers
    tied = _active(fist, 1)
    assert [c.rank for c in tied.public.hand[-2:]] == ["2", "2"]
    tied.public.hand[-1].seal = "Red"
    assert apply_supported_ordinary_play(tied, (0,)).public.score == 16 * 9
    _set_suit_debuff(tied, "The Club", "Clubs")
    assert apply_supported_ordinary_play(tied, (0,)).public.score == 16
    tied = _active(fist, 1)
    tied.public.hand[-1].enhancement = "Stone"
    assert apply_supported_ordinary_play(tied, (0,)).public.score == 16 * 5
    assert RaisedFistJoker.lowest_held_target([]) is None

    mime = _buy(_shop(107), 1).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + fist + mime)
    run.public.hand[-1].seal = "Red"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 32 * (2 + 3 * 2 * 6)


def test_popcorn_round_end_once_after_scoring_even_with_blueprint():
    from games.balatro.env.round_end import apply_round_end_effects

    owned = _buy(_shop(50))
    assert owned.generated_center_discovered("j_popcorn") and owned.public.money == 7
    assert sell_joker_exact(owned, 0).public.money == 9
    copied = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers + owned.public.jokers
    result = apply_supported_ordinary_play(_active(copied), (0, 1))
    assert result.public.score == 32 * 42
    assert result.public.jokers[-1].mult == 20
    result = apply_round_end_effects(result)
    assert result.public.jokers[-1].mult == 16
    result.public.jokers[-1].debuffed = True
    assert apply_round_end_effects(result).public.jokers[-1].mult == 16

    assert "j_popcorn" not in eligible_joker_keys_from_state(owned, 1)
    for expected in (16, 12, 8, 4):
        owned = HeadlessRunState.restore(apply_round_end_effects(owned).serialize())
        assert owned.public.jokers[0].mult == expected
    assert apply_supported_ordinary_play(_active(owned.public.jokers), (0, 1)).public.score == 32 * 6
    expired = HeadlessRunState.restore(apply_round_end_effects(owned).serialize())
    assert expired.public.money == 7 and not expired.public.jokers
    assert "j_popcorn" in eligible_joker_keys_from_state(expired, 1)


def test_ramen_each_discard_and_forced_hook_decay_before_play():
    from games.balatro.blinds.blind import Blind, BlindType

    owned = _buy(_shop(230), 1)
    assert owned.generated_center_discovered("j_ramen") and owned.public.money == 6
    assert sell_joker_exact(owned, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 256
    reduced = apply_supported_tactical_discard(run, (0, 1, 2))
    assert HeadlessRunState.restore(reduced.serialize()).public.jokers[1].x_mult == 1.97
    run = _active(owned.public.jokers, 4)
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    run.public.boss_name = "The Hook"
    hooked = apply_supported_ordinary_play(run, (4,))
    assert hooked.public.jokers[0].x_mult == 1.98
    assert hooked.public.score == 23 and hooked.public.discards_remaining == run.public.discards_remaining


def test_ramen_last_discard_returns_to_pool_without_sale():
    from games.balatro.jokers.ramen import RamenJoker

    owned = _buy(_shop(230), 1)
    assert "j_ramen" not in eligible_joker_keys_from_state(owned, 2)
    owned.public.jokers[0].x_mult = min(RamenJoker.ACTIVE_VALUES)
    owned.public.phase = "BLIND_SELECT"
    owned.public.shop_active = False
    expired = apply_supported_tactical_discard(start_supported_nonboss_blind(owned), (0, 1))
    assert expired.public.money == 6 and not expired.public.jokers
    assert "j_ramen" in eligible_joker_keys_from_state(expired, 2)


@pytest.mark.parametrize("seed,slot,key,bad", [
    (50, 0, "mult", 18), (50, 0, "mult", 0), (50, 0, "mult", 20.0),
    (230, 1, "x_mult", 2), (230, 1, "x_mult", 1.0), (230, 1, "x_mult", 1.999),
])
def test_food_joker_unreachable_saved_values_are_rejected(seed, slot, key, bad):
    payload = _buy(_shop(seed), slot).serialize()
    payload["public"]["jokers"][0][key] = bad
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(payload)


def test_red_card_once_per_skip_or_partial_skip_never_completed_pack():
    from games.balatro.env.pack import PackTransitionEngine

    run = _buy(_shop(26))
    assert run.generated_center_discovered("j_red_card") and run.public.money == 7
    assert sell_joker_exact(run, 0).public.money == 9
    run.public.shop_active = False
    run.public.phase = "PLANET_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_pluto", "c_mercury", "c_venus", "c_earth", "c_mars"]
    run.pack_choices_remaining = 2
    engine = PackTransitionEngine()
    skip = EnvAction.from_alias("SKIP_PACK")
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    assert engine.step(run, skip).public.jokers[0].mult == 3
    partial = engine.step(run, pick)
    assert partial.public.jokers[0].mult == 0
    assert engine.step(partial, pick).public.jokers[0].mult == 0
    skipped = HeadlessRunState.restore(engine.step(partial, skip).serialize())
    assert skipped.public.jokers[0].mult == 3
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    assert apply_supported_ordinary_play(_active(blueprint + skipped.public.jokers), (0, 1)).public.score == 256
    run.public.jokers[0].debuffed = True
    assert engine.step(run, skip).public.jokers[0].mult == 0


def test_reserved_parking_seeded_rolls_per_held_face_and_no_roll_after_sale():
    owned = _buy(_shop(153))
    assert owned.generated_center_discovered("j_reserved_parking") and owned.public.money == 6
    run = _active(owned.public.jokers)
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert sum(expected.random("parking") < 0.5 for _ in range(2)) == 2
    parked = apply_supported_ordinary_play(run, (0, 1))
    assert parked.public.money == 6 and parked.rng.nodes["parking"] == expected.nodes["parking"]
    played = apply_supported_ordinary_play(run, (2, 3))
    assert "parking" not in played.rng.nodes
    sold = sell_joker_exact(owned, 0)
    assert "parking" not in apply_supported_ordinary_play(_active(sold.public.jokers), (0,)).rng.nodes
    _set_suit_debuff(run, "The Goad", "Spades")
    one = BalatroRNG.from_snapshot(run.rng_snapshot())
    one.random("parking")
    assert apply_supported_ordinary_play(run, (0, 1)).rng.nodes["parking"] == one.nodes["parking"]


def test_parking_copies_mime_pareidolia_and_guaranteed_rolls():
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + _buy(_shop(153)).public.jokers + _buy(_shop(107), 1).public.jokers
                  + _buy(_shop(374)).public.jokers + _oops_owned().public.jokers)
    run.public.hand[4].seal = "Red"
    run.public.hand[5].enhancement = "Stone"
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    for _ in range((6 * 2 + 1) * 2):
        expected.random("parking")
    parked = apply_supported_ordinary_play(run, (0, 1))
    assert parked.public.money == 30 and parked.rng.nodes["parking"] == expected.nodes["parking"]


def test_ride_the_bus_growth_precedes_copy_scoring_and_only_active_scored_faces_reset():
    owned = _buy(_shop(7))
    assert owned.generated_center_discovered("j_ride_the_bus") and owned.public.money == 6
    assert sell_joker_exact(owned, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers)
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1, 2)).serialize())
    assert result.public.score == 128 and result.public.jokers[1].mult == 1
    run.public.jokers[1].mult = 5
    reset = apply_supported_ordinary_play(run, (2, 3))
    assert reset.public.score == 60 and reset.public.jokers[1].mult == 0
    _set_suit_debuff(run, "The Goad", "Spades")
    assert apply_supported_ordinary_play(run, (2,)).public.jokers[1].mult == 6
    all_faces = _active(owned.public.jokers + _buy(_shop(374)).public.jokers)
    assert apply_supported_ordinary_play(all_faces, (0, 1)).public.jokers[0].mult == 0


def test_parking_dollars_count_for_bull_before_they_settle():
    run = _active(_buy(_shop(153)).public.jokers + _buy(_shop(1)).public.jokers)
    scored = apply_supported_ordinary_play(run, (0, 1))
    assert scored.public.score == (32 + 2 * (4 + 2)) * 2
    assert scored.public.money == 6


@pytest.mark.parametrize("seed,invalid", [(26, 4), (7, -1), (7, 1.0)])
def test_red_card_and_bus_fail_closed_on_unreachable_held_mult(seed, invalid):
    saved = _buy(_shop(seed)).serialize()
    saved["public"]["jokers"][0]["mult"] = invalid
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


def _riff_start(seed, slots=5):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.joker_slots = slots
    return acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_riff_raff", rarity=1, base_cost=6, edition=None, resamples=0,
    ))


@pytest.mark.parametrize("slots,expected", [
    (1, []), (2, ["j_joker"]), (3, ["j_joker", "j_gros_michel"]),
])
def test_riff_raff_reserves_vacancies_before_deal_and_pays_no_cash(slots, expected):
    start = _riff_start(0, slots)
    before = start.serialize()
    dealt = HeadlessRunState.restore(start_supported_nonboss_blind(start).serialize())
    assert [j.center for j in dealt.public.jokers] == ["j_riff_raff", *expected]
    assert bool(expected) == ("edirif1" in dealt.rng.nodes)
    assert "etperpoll1" not in dealt.rng.nodes
    assert "rarity1rif" not in dealt.rng.nodes
    assert dealt.public.money == start.public.money and start.serialize() == before
    for center in expected:
        assert dealt.generated_center_discovered(center)
        assert center not in eligible_joker_keys_from_state(dealt, 1)
    assert len(dealt.public.hand) == 8


def test_riff_raff_purchase_sale_resample_and_blueprint_share_capacity():
    owned = _buy(_shop(10), 1)
    assert owned.public.money == 6 and owned.generated_center_discovered("j_riff_raff")
    assert sell_joker_exact(owned, 0).public.money == 9
    assert "j_riff_raff" in eligible_joker_keys_from_state(sell_joker_exact(owned, 0), 1)
    result = start_supported_nonboss_blind(_riff_start(3))
    assert [j.center for j in result.public.jokers] == ["j_riff_raff", "j_banner", "j_golden"]
    assert result.rng.nodes["Joker1rif1_resample2"] == 0.5236054460528
    assert result.rng.nodes["edirif1"] == 0.3388111359247
    start = _riff_start(1)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers[0]
    start.public.jokers.insert(0, blueprint)
    start.joker_order_state = JokerOrderState(list(start.public.jokers), list(start.public.jokers))
    result = start_supported_nonboss_blind(start)
    assert [j.center for j in result.public.jokers] == [
        "j_blueprint", "j_riff_raff", "j_gluttenous_joker", "j_sly", "j_lusty_joker",
    ]
    start.public.jokers[1].debuffed = True
    from games.balatro.env.round_lifecycle import apply_supported_setting_blind_effects

    inactive = apply_supported_setting_blind_effects(start)
    assert len(inactive.public.jokers) == 2 and inactive.rng_snapshot() == start.rng_snapshot()


@pytest.mark.parametrize("bonus", [0, 2])
def test_riff_raff_foil_drunkard_grants_one_discard_and_keeps_odd_todd(bonus):
    start = _riff_start(10)
    start.round_bonus_discards = bonus
    before = start.serialize()
    result = start_supported_nonboss_blind(start)
    state = HeadlessRunState.restore(result.serialize()).public
    assert [(joker.center, joker.edition, joker.sell_cost) for joker in state.jokers[1:]] == [
        ("j_drunkard", "Foil", 3), ("j_odd_todd", None, 2),
    ]
    assert state.discards_remaining == 5 + bonus
    assert state.round_reset_discards == 5
    assert start.serialize() == before


def test_riff_raff_ambiguous_queue_leaves_start_unchanged():
    combined = _riff_start(0)
    combined.public.jokers.extend(_marble_start().public.jokers)
    combined.joker_order_state = JokerOrderState(list(combined.public.jokers), list(combined.public.jokers))
    before = combined.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="queue order"):
        start_supported_nonboss_blind(combined)
    assert combined.rng_snapshot() == before


def _showman_start(seed):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.joker_generation_pools["2"].append({
        "key": "j_ring_master", "rarity": 2, "cost": 5, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    return acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key="j_ring_master", rarity=2, base_cost=5, edition=None, resamples=0,
    ))


def test_showman_reopens_visible_centers_until_last_copy_is_sold():
    from games.balatro.env.shop_consumable_generation_state import eligible_consumable_records_from_state
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    def tarots(run):
        return {record["key"] for record in eligible_consumable_records_from_state(run, "Tarot")}

    shop = generate_forced_held_consumables(_unlocked_shop(224, "j_ring_master", 5), "c_hermit")
    assert "j_square" not in eligible_joker_keys_from_state(shop, 1)
    assert "c_hermit" not in tarots(shop)
    first = _buy(shop, 1)
    assert first.public.money == 7 and first.generated_center_discovered("j_ring_master")
    assert "j_ring_master" in eligible_joker_keys_from_state(first, 2)
    assert "j_square" in eligible_joker_keys_from_state(first, 1)
    assert "c_hermit" in tarots(first)
    second = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=first, center_key="j_ring_master", rarity=2, base_cost=5, edition=None, resamples=0,
    ))
    one = HeadlessRunState.restore(sell_joker_exact(second, 0).serialize())
    assert "j_square" in eligible_joker_keys_from_state(one, 1) and "c_hermit" in tarots(one)
    sold = HeadlessRunState.restore(sell_joker_exact(one, 0).serialize())
    assert sold.public.money == 11
    assert "j_ring_master" in eligible_joker_keys_from_state(sold, 2)
    assert "j_square" not in eligible_joker_keys_from_state(sold, 1)
    assert "c_hermit" not in tarots(sold)


def test_showman_allows_repeated_pack_offers_without_unlocking_secret_planets():
    from games.balatro.env.arcana_pack_generation import generate_arcana_pack
    from games.balatro.env.celestial_pack_generation import generate_mega_celestial_pack
    from games.balatro.env.shop_consumable_generation_state import eligible_consumable_records_from_state

    run = _showman_start(0)
    assert generate_mega_celestial_pack(run).centers == (
        "c_pluto", "c_jupiter", "c_pluto", "c_uranus", "c_jupiter",
    )
    assert generate_arcana_pack(run, pack_size=5).centers == (
        "c_sun", "c_justice", "c_star", "c_world", "c_star",
    )
    assert not any(r["softlock"] for r in eligible_consumable_records_from_state(run, "Planet"))


def test_showman_duplicate_ethereal_pack_is_restorable_and_skippable():
    from games.balatro.env.pack import open_pending_tag_pack_exact, skip_pack_exact

    run = _showman_start(28)
    run.draw_pile = list(run.require_playing_card_order())
    run.tags.append("tag_ethereal")
    opened = open_pending_tag_pack_exact(run)
    assert opened.pack_choices == ["c_ankh", "c_ankh"]
    restored = HeadlessRunState.restore(opened.serialize())
    assert skip_pack_exact(restored).public.phase == "BLIND_SELECT"



def test_showman_last_sale_keeps_matching_shop_offers_suppressed_after_use_and_sale():
    from games.balatro.env.shop_consumable_generation_state import eligible_consumable_records_from_state
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    shop = _buy(_unlocked_shop(224, "j_ring_master", 5), 1)
    shop.public.shop_jokers = [_shop(7).public.shop_jokers[0]]
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=shop, center_key="j_ride_the_bus", rarity=1, base_cost=6, edition=None, resamples=0,
    ))
    run = generate_forced_held_consumables(run, "c_hermit")
    run.public.shop_consumables = [replace(run.public.consumables[0])]
    sold = sell_joker_exact(sell_joker_exact(run, 0), 0)
    assert "j_ride_the_bus" not in eligible_joker_keys_from_state(sold, 1)
    used = ShopTransitionEngine().step(sold, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}))
    assert not used.public.consumables
    assert "c_hermit" not in {r["key"] for r in eligible_consumable_records_from_state(used, "Tarot")}



def test_rough_gem_reserves_each_scored_diamond_for_bull_and_settles_copies_once():
    owned = _buy(_unlocked_shop(180, "j_rough_gem", 7))
    assert owned.generated_center_discovered("j_rough_gem") and owned.public.money == 5
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and "j_rough_gem" in eligible_joker_keys_from_state(sold, 2)
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1, 6)).public.money == 4
    assert apply_supported_ordinary_play(run, (6,)).public.money == 5
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + owned.public.jokers + _buy(_shop(1)).public.jokers)
    copied.public.hand[0].enhancement = "Wild"
    copied.public.hand[0].seal = "Red"
    result = HeadlessRunState.restore(apply_supported_ordinary_play(copied, (0, 1)).serialize())
    assert result.public.money == 8 and copied.public.money == 4
    assert result.public.score == (43 + 2 * 8) * 2


def test_runner_straight_growth_precedes_scoring_without_copying_growth():
    owned = _buy(_shop(58), 1)
    assert owned.generated_center_discovered("j_runner") and owned.public.money == 7
    assert sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1)).public.jokers[0].chips == 0
    straight = apply_supported_ordinary_play(_active(owned.public.jokers, 36), (3, 4, 5, 6, 7))
    saved = HeadlessRunState.restore(straight.serialize())
    assert saved.public.score == (30 + 20 + 15) * 4 and saved.public.jokers[0].chips == 15
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    fingers = _buy(_shop(92), 1).public.jokers
    flush = _active(blueprint + saved.public.jokers + fingers, 9)
    scored = apply_supported_ordinary_play(flush, (0, 1, 3, 4, 7))
    assert scored.public.jokers[1].chips == 30 and scored.public.score == (100 + 48 + 60) * 8



def test_satellite_uses_distinct_planet_history_before_and_after_purchase():
    from games.balatro.env.round_end import _round_end_joker_dollars

    shop = _unlocked_shop(122, "j_satellite", 6)
    assert _round_end_joker_dollars(_buy(shop)) == 0
    owned = _buy(use_celestial_offer_exact(shop, "c_mercury"))
    assert owned.public.money == 6 and owned.generated_center_discovered("j_satellite")
    assert _round_end_joker_dollars(owned) == 1
    again = use_planet_exact(generate_forced_held_consumables(owned, "c_mercury"), 0)
    hole = use_celestial_offer_exact(again, "c_black_hole")
    assert _round_end_joker_dollars(hole) == 1
    run = HeadlessRunState.restore(use_celestial_offer_exact(hole, "c_venus").serialize())
    assert run.require_used_planets() == {"c_mercury", "c_venus"}
    assert _round_end_joker_dollars(run) == 2
    observation = encode_public_observation(EnvStateFrame(run.public))
    assert observation.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.dollars")] == 2
    sold = sell_joker_exact(run, 0)
    assert sold.public.money == 9 and _round_end_joker_dollars(sold) == 0
    run.public.jokers[0].debuffed = True
    assert _round_end_joker_dollars(run) == 0


def test_satellite_rejects_unknown_inconsistent_or_forged_planet_usage():
    shop = _unlocked_shop(122, "j_satellite", 6)
    saved = _buy(shop).serialize()
    saved["public"]["jokers"][0]["dollars"] = 1
    with pytest.raises(HeadlessTransitionError, match="Planet usage"):
        HeadlessRunState.restore(saved)
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    shop.consumable_usage_observed = False
    assert action not in ShopTransitionEngine().legal_actions(shop)
    shop.consumable_usage_observed = True
    shop.consumable_usage_totals["planet"] = 1
    assert action not in ShopTransitionEngine().legal_actions(shop)



def test_satellite_buffoon_pick_inherits_prior_usage_and_pays_once_at_cashout():
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind

    run = pristine_red_white_reset(16)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.tags = ["tag_buffoon"]
    run.public.joker_generation_pools["2"].append({
        "key": "j_satellite", "rarity": 2, "cost": 6, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    opened = open_pending_tag_pack_exact(use_celestial_offer_exact(run, "c_mercury"))
    assert opened.pack_choices[2].center_key == "j_satellite"
    picked = PackTransitionEngine().step(opened, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2}))
    assert picked.public.jokers[0].dollars == 1
    closed = PackTransitionEngine().step(picked, EnvAction.from_alias("SKIP_PACK"))
    started = start_supported_nonboss_blind(HeadlessRunState.restore(closed.serialize()))
    started.public.phase = "ROUND_EVAL"
    started.public.score = started.public.blind.requirement
    result = cash_out_baseline_ordinary_blind(started)
    assert result.public.money == 4 + started.public.blind.reward + started.public.hands_remaining + 1



def test_scary_face_and_scholar_repeat_only_on_matching_scored_cards():
    scary = _buy(_shop(13), 1)
    scholar = _buy(_shop(27), 1)
    for owned in (scary, scholar):
        assert owned.public.money == 8 and sell_joker_exact(owned, 0).public.money == 10
    run = _active(scary.public.jokers + scholar.public.jokers)
    run.public.hand[0].seal = "Red"
    run.public.hand[2].seal = "Red"
    assert apply_supported_ordinary_play(run, (0, 1, 2)).public.score == (43 + 60) * 14
    assert apply_supported_ordinary_play(run, (2,)).public.score == 25 + 60
    run.public.hand[0].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (0,)).public.score == 105
    face = _active(scary.public.jokers + _buy(_shop(374)).public.jokers)
    face.public.hand[0].enhancement = "Stone"
    assert apply_supported_ordinary_play(face, (0,)).public.score == 5 + 50 + 30


def test_seance_copy_uses_same_spectral_stream_up_to_capacity():
    from games.balatro.env.spectral_inventory import generate_held_spectral

    owned = _buy(_shop(145))
    assert owned.public.money == 6 and owned.generated_center_discovered("j_seance")
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers, 9)
    expected = run.copy()
    for _ in range(2):
        generate_held_spectral(expected)
    scored = apply_supported_ordinary_play(run, (0, 1, 2, 4, 5))
    assert scored.public.consumables == expected.public.consumables
    assert scored.rng_snapshot() == expected.rng_snapshot()
    assert HeadlessRunState.restore(scored.serialize()).public.consumables == expected.public.consumables
    generate_held_spectral(run)
    limited = apply_supported_ordinary_play(run, (0, 1, 2, 4, 5))
    assert limited.public.consumables == expected.public.consumables
    assert limited.rng_snapshot() == expected.rng_snapshot()


def test_seeing_double_wild_assignment_club_kicker_and_copies():
    owned = _buy(_unlocked_shop(104, "j_seeing_double", 6), 1)
    assert owned.public.money == 6 and sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 128
    assert apply_supported_ordinary_play(run, (2, 3, 5)).public.score == 60
    run.public.hand[2].enhancement = "Wild"
    assert apply_supported_ordinary_play(run, (2,)).public.score == 15
    assert apply_supported_ordinary_play(run, (2, 3)).public.score == 120
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + owned.public.jokers)
    assert apply_supported_ordinary_play(copied, (0, 1)).public.score == 256



def test_seltzer_copied_retriggers_stack_with_seals_and_consume_one_hand():
    owned = _buy(_shop(6))
    assert owned.public.money == 6 and sell_joker_exact(owned, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers)
    run.public.hand[0].seal = "Red"
    scored = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1, 5)).serialize())
    assert scored.public.score == (10 + 7 * 11) * 2
    assert scored.public.jokers[1].rounds_remaining == 9
    assert run.public.jokers[1].rounds_remaining == 10
    assert encode_public_observation(EnvStateFrame(scored.public)).values[
        PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.1.rounds_remaining")
    ] == 9


@pytest.mark.parametrize("blocked", [False, True])
def test_seltzer_last_hand_includes_retriggers_then_expires_even_if_blocked(blocked):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    start = pristine_red_white_reset(0 if blocked else 48)
    start.public.shop_inflation_observed = True
    start = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=start, center_key="j_selzer", rarity=2, base_cost=6, edition=None, resamples=0,
    ))
    run = start_supported_nonboss_blind(start)
    run.public.jokers[0].rounds_remaining = 1
    if blocked:
        assert run.blind_progression_state.boss_name == "The Psychic"
        run.public.boss_name = "The Psychic"
        run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    scored = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1)).serialize())
    assert scored.public.score == (0 if blocked else (10 + 44) * 2)
    assert not scored.public.jokers and scored.public.money == run.public.money
    assert "j_selzer" in eligible_joker_keys_from_state(scored, 2)


@pytest.mark.parametrize("bad", [0, 11, True, 2.5])
def test_seltzer_rejects_impossible_remaining_hands(bad):
    saved = _buy(_shop(6)).serialize()
    saved["public"]["jokers"][0]["rounds_remaining"] = bad
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


def test_shoot_the_moon_repeats_held_queens_in_order_only_while_active():
    owned = _buy(_unlocked_shop(12, "j_shoot_the_moon", 5, 1))
    assert owned.public.money == 7 and sell_joker_exact(owned, 0).public.money == 9
    run = _active(owned.public.jokers, 9)
    assert apply_supported_ordinary_play(run, (2, 3)).public.score == 60
    assert apply_supported_ordinary_play(run, (0,)).public.score == 16 * 27
    run.public.hand[2].enhancement = "Steel"
    assert apply_supported_ordinary_play(run, (0,)).public.score == 16 * (1.5 + 26)
    run.public.hand[2].enhancement = None
    _set_suit_debuff(run, "The Goad", "Spades")
    assert apply_supported_ordinary_play(run, (1,)).public.score == 5 * 14
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    mime = _buy(_shop(107), 1).public.jokers
    copied = _active(blueprint + owned.public.jokers + mime, 9)
    copied.public.hand[2].seal = "Red"
    assert apply_supported_ordinary_play(copied, (0,)).public.score == 16 * (1 + 5 * 26)



def test_seltzer_debuff_and_round_end_do_not_consume_hands():
    from games.balatro.joker import JokerContext

    run = _buy(_shop(6))
    joker, = run.public.jokers
    joker.apply(JokerContext(state=run.public, trigger="ROUND_ENDED"))
    joker.debuffed = True
    before = JokerContext(state=run.public, trigger="HAND_PLAYED")
    joker.apply(before)
    joker.apply(JokerContext(state=run.public, trigger="AFTER_HAND"))
    assert "retrigger_played_cards" not in before.data
    assert joker.rounds_remaining == 10



def test_shortcut_gaps_at_both_ends_with_four_fingers_without_wrap():
    from games.balatro.card import BalatroCard
    from games.balatro.hand_evaluator import HandEvaluator
    from games.balatro.hand_rules import hand_rules_for_state

    state = _buy(_shop(248), 1).public

    def straight(*ranks):
        return HandEvaluator().contains(
            [BalatroCard(rank, "Hearts") for rank in ranks], PokerHand.STRAIGHT,
            hand_rules_for_state(state),
        )

    assert straight("A", "3", "5", "7", "9")
    assert straight("6", "8", "10", "Q", "A")
    assert not straight("Q", "K", "A", "2", "3")
    assert not straight("2", "4", "6", "8")
    state.jokers += _buy(_shop(92), 1).public.jokers
    assert straight("2", "4", "6", "8")
    assert not straight("2", "4", "6", "9")


def test_sixth_sense_selected_copy_preserves_original_six_and_spectral_on_restore():
    from games.balatro.env.dna_copy import append_new_playing_card_to_hand

    owned = _buy(_shop(115), 1)
    assert owned.public.money == 6
    run = _active(owned.public.jokers)
    source = run.public.hand[5]
    assert (source.rank, source.suit) == ("6", "Clubs")
    append_new_playing_card_to_hand(run, replace(source))
    result = apply_supported_ordinary_play(run, (8,))
    assert result.removed_original_cards == ()
    restored = HeadlessRunState.restore(result.serialize())
    assert len(restored.public.owned_deck) == 52
    assert any(c.rank == "6" and c.suit == "Clubs" for c in restored.public.hand)
    assert len(restored.public.consumables) == 1 and not restored.discard_pile


def test_sly_adds_chips_once_for_a_pair_or_stronger_component():
    owned = _buy(_shop(29), 1)
    assert owned.public.money == 9 and sell_joker_exact(owned, 0).public.money == 10
    run = _active(owned.public.jokers)
    assert apply_supported_ordinary_play(run, (0,)).public.score == 16
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == (32 + 50) * 2
    assert apply_supported_ordinary_play(run, (0, 1, 2, 3)).public.score == (20 + 42 + 50) * 2


def test_smeared_flushes_scoring_and_static_boss_use_the_same_active_suit_rules():
    from games.balatro.env.boss_debuffs import refresh_static_suit_boss_card_debuffs, require_static_suit_boss_debuff_state
    from games.balatro.hand_rules import hand_rules_for_state

    owned = _buy(_unlocked_shop(51, "j_smeared", 7))
    assert owned.public.money == 5 and owned.generated_center_discovered("j_smeared")
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and not hand_rules_for_state(sold.public)
    run = _active(owned.public.jokers)
    run.public.hand[1].enhancement = "Wild"
    scored = apply_supported_ordinary_play(run, (0, 1, 3, 4, 6))
    assert scored.public.last_played_hand == "FLUSH"
    assert scored.public.score == (35 + 11 + 11 + 10 + 9 + 5) * 4
    run.public.boss_name = "The Club"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    refresh_static_suit_boss_card_debuffs(run.public, run.require_playing_card_order())
    require_static_suit_boss_debuff_state(run)
    assert [c.debuffed for c in run.public.hand] == [False, True, True, False, False, True, False, True]
    seeing = _buy(_unlocked_shop(104, "j_seeing_double", 6), 1)
    both = _active(owned.public.jokers + seeing.public.jokers)
    assert apply_supported_ordinary_play(both, (2,)).public.score == 30
    both.public.jokers[0].debuffed = True
    assert not hand_rules_for_state(both.public)



def test_sock_and_buskin_smiley_face_and_splash_use_scoring_faces_only():
    sock = _buy(_unlocked_shop(122, "j_sock_and_buskin", 6))
    smile = _buy(_shop(57))
    splash = _buy(_shop(25))
    assert sock.generated_center_discovered("j_sock_and_buskin")
    assert [shop.public.money for shop in (sock, smile, splash)] == [6, 8, 9]
    assert [sell_joker_exact(shop, 0).public.money for shop in (sock, smile, splash)] == [9, 10, 10]
    pair = sock.public.jokers + smile.public.jokers
    run = _active(pair)
    assert apply_supported_ordinary_play(run, (0, 1, 2)).public.score == 64
    run.public.hand[2].seal = "Red"
    assert apply_supported_ordinary_play(run, (2,)).public.score == (5 + 30) * 16
    run.public.hand[2].enhancement = "Stone"
    assert apply_supported_ordinary_play(run, (2,)).public.score == 105
    splash_run = _active(pair + splash.public.jokers)
    assert apply_supported_ordinary_play(splash_run, (0, 1, 2)).public.score == (32 + 20) * 12
    _set_suit_debuff(splash_run, "The Goad", "Spades")
    assert apply_supported_ordinary_play(splash_run, (0, 1, 2)).public.score == 64
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + pair + _buy(_shop(374)).public.jokers)
    assert apply_supported_ordinary_play(copied, (0,)).public.score == (5 + 33) * 16


@pytest.mark.parametrize("seed,copies,hits", [(48, False, 0), (10, False, 1), (10, True, 2), (9, True, 1)])
def test_space_joker_checks_seeded_hits_before_scoring_and_saves_without_planet_use(seed, copies, hits):
    owned = _buy(_shop(112), 1)
    assert owned.public.money == 7 and sell_joker_exact(owned, 0).public.money == 9
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers if copies else []
    run = _active(blueprint + owned.public.jokers, seed)
    expected = BalatroRNG.from_snapshot(run.rng_snapshot())
    assert sum(expected.random("space") < 0.25 for _ in range(1 + int(copies))) == hits
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert result.rng_snapshot() == expected.snapshot()
    assert result.public.hand_levels["HIGH_CARD"] == 1 + hits
    assert run.public.hand[0].rank == "A"
    assert result.public.score == (16 + 10 * hits) * (1 + hits)
    assert result.consumable_usage_counts == run.consumable_usage_counts == {}
    assert run.public.hand_levels["HIGH_CARD"] == 1


def test_space_joker_oops_and_splash_rejected_hand():
    space = _buy(_shop(112), 1).public.jokers
    boosted = _active(space + _oops_owned().public.jokers, 12)
    assert apply_supported_ordinary_play(boosted, (0,)).public.hand_levels["HIGH_CARD"] == 2
    run = _active(space + _buy(_shop(25)).public.jokers, 0)
    run.public.boss_name = "The Psychic"
    run.public.blind = Blind(BlindType.BOSS, requirement=999, reward=5)
    blocked = apply_supported_ordinary_play(run, (0, 1))
    assert blocked.public.score == 0 and "space" not in blocked.rng.nodes



def test_square_grows_before_copies_only_for_four_played_cards():
    owned = _buy(_shop(99))
    assert owned.public.money == 8 and sell_joker_exact(owned, 0).public.money == 10
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers)
    for indices in ((0, 1, 2), (0, 1, 2, 3, 4)):
        assert apply_supported_ordinary_play(run, indices).public.jokers[1].chips == 0
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1, 4, 5)).serialize())
    assert result.public.score == (32 + 8) * 2 and result.public.jokers[1].chips == 4
    saved = result.serialize()
    saved["public"]["jokers"][1]["chips"] = 3
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(saved)


@pytest.mark.parametrize("seed,slot,enhancement,key,price", [
    (82, 0, "Steel", "j_steel_joker", 7), (39, 1, "Stone", "j_stone", 6),
])
def test_permanent_enhancement_counts_follow_copy_replacement_and_removal(seed, slot, enhancement, key, price):
    from games.balatro.env.card_removal import remove_retained_hand_cards
    from games.balatro.env.dna_copy import append_new_playing_card_to_hand

    shop = pristine_red_white_reset(seed)
    assert key not in eligible_joker_keys_from_state(shop, 2)
    shop.require_playing_card_order()[0].enhancement = enhancement
    shop.public.phase = "SHOP"
    shop.public.shop_active = shop.public.shop_inflation_observed = True
    shop.public.money = 12
    owned = _buy(generate_base_main_shop(shop).run, slot)
    assert owned.public.money == 12 - price and owned.generated_center_discovered(key)
    sold = sell_joker_exact(owned, 0)
    assert key in eligible_joker_keys_from_state(sold, 2)
    sold.require_playing_card_order()[0].enhancement = None
    assert key not in eligible_joker_keys_from_state(sold, 2)
    run = _active(owned.public.jokers)
    source = run.public.deck[0]
    source.enhancement = enhancement

    one = 76 if enhancement == "Steel" else 114
    # The copied Steel card also supplies its own held X1.5 before Steel Joker.
    two = 134 if enhancement == "Steel" else 164
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == one
    append_new_playing_card_to_hand(run, replace(source))
    copied = run.public.hand[-1]
    assert BalatroScorer().score(
        PokerHand.PAIR, run.public, run.public.hand[:2], include_card_chips=True,
    ).total == two
    remove_retained_hand_cards(run, [copied], spectral=False, track_original_removals=True)
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == one
    source.enhancement = "Bonus"
    assert apply_supported_ordinary_play(run, (0, 1)).public.score == 64


def test_stencil_uses_physical_slots_before_copy_projection():
    owned = _buy(_shop(32))
    assert owned.public.money == 4 and sell_joker_exact(owned, 0).public.money == 8
    stencils = owned.public.jokers
    assert apply_supported_ordinary_play(_active(stencils), (0,)).public.score == 16 * 5
    doubled = _active(stencils + _buy(_shop(32)).public.jokers)
    assert apply_supported_ordinary_play(doubled, (0,)).public.score == 16 * 5 * 5
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + stencils)
    assert apply_supported_ordinary_play(copied, (0,)).public.score == 16 * 4 * 4
    copied.public.joker_slots += 1
    assert apply_supported_ordinary_play(copied, (0,)).public.score == 16 * 5 * 5



@pytest.mark.parametrize("manacle", [False, True])
def test_stuntman_purchase_sale_and_opening_capacity(manacle):
    from games.balatro.env.blind_start import start_supported_resource_boss

    owned = _buy(_unlocked_shop(62, "j_stuntman", 7, 3))
    assert owned.public.money == 5 and owned.public.hand_size == 6
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and sold.public.hand_size == 8
    owned.public.phase = "BLIND_SELECT"
    owned.public.shop_active = False
    if manacle:
        owned.public.blind = Blind(BlindType.BOSS, requirement=20000, reward=5)
        owned.public.boss_name = "The Manacle"
        opened = start_supported_resource_boss(owned)
    else:
        opened = start_supported_nonboss_blind(owned)
    assert opened.public.hand_size == len(opened.public.hand) == (5 if manacle else 6)


def test_stuntman_copies_chips_without_a_second_size_penalty():
    owned = _buy(_unlocked_shop(62, "j_stuntman", 7, 3))
    owned.public.phase = "BLIND_SELECT"
    owned.public.shop_active = False
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    owned.public.jokers = blueprint + owned.public.jokers
    owned.joker_order_state = JokerOrderState(list(owned.public.jokers), list(owned.public.jokers))
    copied = start_supported_nonboss_blind(owned)
    assert len(copied.public.hand) == 6
    assert apply_supported_ordinary_play(copied, (0,)).public.score == 5 + 10 + 2 * 250


def test_supernova_counts_current_hand_and_retains_history():
    shop = _buy(_shop(70), 1)
    assert shop.public.money == 7 and sell_joker_exact(shop, 0).public.money == 9
    run = _active(shop.public.jokers)
    played = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert played.public.score == 32
    again = apply_supported_ordinary_play(played, (0,))
    assert again.public.score == 32 + 16 * 3
    assert again.public.hand_play_counts["HIGH_CARD"] == 2


def test_superposition_low_high_ace_and_capacity_share_seeded_reward_order():
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
    from games.balatro.env.spectral_inventory import generate_held_spectral

    owned = _buy(_shop(50), 1)
    assert owned.public.money == 8 and sell_joker_exact(owned, 0).public.money == 10
    run = _active(owned.public.jokers, 55)
    expected = generate_held_tarot(run, key_append="sup")
    scored = apply_supported_ordinary_play(run, (0, 4, 5, 6, 7))
    assert scored.public.consumables == expected.public.consumables
    assert scored.rng_snapshot() == expected.rng_snapshot()
    no_ace = _active(owned.public.jokers, 36)
    assert not apply_supported_ordinary_play(no_ace, (3, 4, 5, 6, 7)).public.consumables
    high = (0, 1, 2, 4, 5)
    seance = _buy(_shop(145)).public.jokers
    mixed = _active(seance + owned.public.jokers, 9)
    control = mixed.copy()
    generate_held_spectral(control)
    control = generate_held_tarot(control, key_append="sup")
    both = HeadlessRunState.restore(apply_supported_ordinary_play(mixed, high).serialize())
    assert both.public.consumables == control.public.consumables
    assert both.rng_snapshot() == control.rng_snapshot()
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + owned.public.jokers, 9)
    filled = generate_held_tarot(generate_held_tarot(copied, key_append="sup"), key_append="sup")
    result = apply_supported_ordinary_play(copied, high)
    assert result.public.consumables == filled.public.consumables
    assert apply_supported_ordinary_play(filled, high).rng_snapshot() == filled.rng_snapshot()



def test_swashbuckler_uses_physical_other_sell_values_after_gifts_and_reorder():
    from games.balatro.env.round_end import apply_round_end_sell_growth

    owned = _buy(_unlocked_shop(23, "j_swashbuckler", 4, 1))
    assert owned.public.money == 8 and sell_joker_exact(owned, 0).public.money == 10
    egg = _buy(_shop(60)).public.jokers
    gift = _buy(_shop(66)).public.jokers
    run = _active(owned.public.jokers + egg + gift)
    apply_round_end_sell_growth(run)
    swash, egg, gift = run.public.jokers
    assert egg.sell_cost == 6
    for jokers in ([swash, egg, gift], [gift, egg, swash]):
        result = apply_supported_ordinary_play(_active(jokers), (0,))
        assert result.public.score == 16 * (1 + 6 + gift.sell_cost)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    copied = _active(blueprint + [swash, egg])
    assert apply_supported_ordinary_play(copied, (0,)).public.score == 16 * (1 + 2 * (5 + 6))


def test_throwback_requires_saved_skip_count_and_inherits_prior_skips():
    shop = _unlocked_shop(92, "j_throwback", 6)
    shop.skips = 1
    owned = _buy(shop, 1)
    assert owned.public.money == 6 and sell_joker_exact(owned, 0).public.money == 9
    assert owned.public.jokers[0].x_mult == 1.25
    run = _active(owned.public.jokers)
    run.skips = 1
    assert apply_supported_ordinary_play(run, (0,)).public.score == 20
    snapshot = owned.serialize()
    snapshot["private"]["skips"] = 2
    with pytest.raises(HeadlessTransitionError, match="skipped Blinds"):
        HeadlessRunState.restore(snapshot)


def test_golden_ticket_requires_unlock_and_gold_then_reserves_scored_dollars():
    run = pristine_red_white_reset(72)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.money = 12
    source = run.require_playing_card_order()[0]
    source.enhancement = "Gold"
    assert "j_ticket" not in eligible_joker_keys_from_state(run, 1)
    run.public.joker_generation_pools["1"].append({
        "key": "j_ticket", "rarity": 1, "cost": 5, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    owned = _buy(generate_base_main_shop(run).run)
    assert owned.public.money == 7 and owned.generated_center_discovered("j_ticket")
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 9
    sold.require_playing_card_order()[0].enhancement = None
    assert "j_ticket" not in eligible_joker_keys_from_state(sold, 1)
    sold.require_playing_card_order()[0].enhancement = "Gold"
    assert "j_ticket" in eligible_joker_keys_from_state(sold, 1)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    active = _active(blueprint + owned.public.jokers + _buy(_shop(1)).public.jokers)
    active.public.hand[0].enhancement = "Gold"
    active.public.hand[0].seal = "Red"
    scored = apply_supported_ordinary_play(active, (0, 1))
    assert scored.public.money == 20 and scored.public.score == (43 + 2 * 20) * 2
    _set_suit_debuff(active, "The Head", "Hearts")
    assert apply_supported_ordinary_play(active, (0, 1)).public.money == 4


@pytest.mark.parametrize("money,expected", [(-4, 0), (4, 0), (5, 3), (24, 12), (25, 15), (60, 15)])
def test_to_the_moon_copies_multiply_only_capped_interest_units(money, expected):
    from games.balatro.env.round_end import _round_end_interest_dollars
    from games.balatro.jokers.to_the_moon import ToTheMoonJoker

    run = pristine_red_white_reset(12)
    run.public.jokers = [ToTheMoonJoker(), ToTheMoonJoker()]
    assert _round_end_interest_dollars(run, money, 25) == expected



def test_superposition_ignores_stone_ace_in_a_four_fingers_straight():
    from games.balatro.card import BalatroCard

    hands = _buy(_shop(50), 1).public
    hands.jokers += _buy(_shop(92), 1).public.jokers
    cards = [BalatroCard(rank, suit) for rank, suit in zip(
        ("4", "5", "6", "7"), ("Clubs", "Spades", "Hearts", "Diamonds"),
    )]
    cards.append(BalatroCard("A", "Clubs", enhancement="Stone"))
    rewards = []
    BalatroScorer().score(
        PokerHand.STRAIGHT, hands, cards, include_card_chips=True,
        joker_data={"created_consumables": rewards},
    )
    assert rewards == []



def test_trading_card_sale_copy_burnt_and_later_discards():
    shop = _buy(_shop(45))
    assert shop.public.money == 6 and shop.generated_center_discovered("j_trading")
    sold = sell_joker_exact(shop, 0)
    assert sold.public.money == 9 and "j_trading" in eligible_joker_keys_from_state(sold, 2)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    burnt = _buy(_unlocked_shop(66, "j_burnt", 8, 3), 1).public.jokers
    copied = _active(blueprint + shop.public.jokers)
    assert apply_supported_tactical_discard(copied, (0,)).public.money == 7
    run = _active(shop.public.jokers + burnt)
    first = apply_supported_tactical_discard(run, (0,))
    assert first.public.hand_levels["HIGH_CARD"] == 2
    assert first.public.money == 7 and not first.discard_pile
    second = apply_supported_tactical_discard(first, (0,))
    assert second.public.money == 7 and len(second.discard_pile) == 1
    many = apply_supported_tactical_discard(run, (1, 0))
    assert len(many.discard_pile) == 2 and many.public.money == 4
    later = apply_supported_tactical_discard(many, (0,))
    assert len(later.discard_pile) == 3 and len(later.public.owned_deck) == 52


def test_trading_card_debuff_and_unobserved_counter_are_guarded():
    from games.balatro.joker import JokerContext

    run = _active(_buy(_shop(45)).public.jokers)
    joker, = run.public.jokers
    joker.debuffed = True
    ctx = joker.apply(JokerContext(state=run.public, trigger="DISCARD", cards=run.public.hand[:1]))
    assert not ctx.data.get("destroyed_cards") and run.public.money == 4
    joker.debuffed = False
    run.public.discards_used = False
    with pytest.raises(HeadlessTransitionError, match="discards_used"):
        apply_supported_tactical_discard(run, (0,))
    assert len(run.public.owned_deck) == 52 and run.public.money == 4


def test_hook_single_card_trades_before_scoring_and_leaves_first_voluntary_discard():
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    for key, rarity, cost in (("j_trading", 2, 6), ("j_stuntman", 3, 7), ("j_burnt", 3, 8)):
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, rarity, cost, None, 0))
    run = start_supported_nonboss_blind(run)
    run.public.blind = Blind(BlindType.BOSS, 9999)
    run.public.boss_name = "The Hook"
    run.public.blind_score = 9999
    assert len(run.public.hand) == 6
    forced = apply_supported_ordinary_play(run, (0, 1, 2, 3, 4))
    assert forced.public.money == 7 and len(forced.public.owned_deck) == 51
    assert forced.public.discards_used == 0 and forced.public.discards_remaining == 4
    assert len(forced.discard_pile) == 5 and forced.public.hand_levels == run.public.hand_levels
    later = apply_supported_tactical_discard(forced, (0,))
    assert later.public.money == 10 and len(later.public.owned_deck) == 50
    assert later.public.hand_levels["HIGH_CARD"] == 2
    assert later.public.discards_used == 1 and later.public.discards_remaining == 3



@pytest.mark.parametrize(("key", "seed"), [("j_tribe", 230), ("j_trio", 386)])
def test_tribe_and_trio_unlocked_purchase_restore_and_sale(key, seed):
    owned = _buy(_unlocked_shop(seed, key, 8, 3))
    assert owned.public.money == 4 and owned.generated_center_discovered(key)
    assert key not in eligible_joker_keys_from_state(owned, 3)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 8 and key in eligible_joker_keys_from_state(sold, 3)


def test_tribe_flush_wild_straight_flush_and_copy():
    tribe = _buy(_unlocked_shop(230, "j_tribe", 8, 3)).public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(tribe, 9), (0, 1, 2, 4, 7)).public.score == 83 * 4 * 2
    mixed = _active(tribe, 9)
    assert play(mixed, (0, 1, 3, 4, 5)).public.score == 81 * 4
    mixed.public.hand[3].enhancement = "Wild"
    assert play(mixed, (0, 1, 3, 4, 5)).public.score == 151 * 8 * 2
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    assert play(_active(blueprint + tribe, 9), (0, 1, 2, 4, 5)).public.score == 151 * 8 * 4


def test_trio_counts_stronger_hands_once_and_allows_copy():
    trio = _buy(_unlocked_shop(386, "j_trio", 8, 3)).public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(trio, 4), (0, 1)).public.score == 30 * 2
    assert play(_active(trio, 4), (0, 1, 2)).public.score == 60 * 3 * 3
    assert play(_active(trio, 4), (0, 1, 2, 3, 4)).public.score == 84 * 4 * 3
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    assert play(_active(blueprint + trio, 45), (0, 1, 2, 3)).public.score == 104 * 7 * 9


def _soul_joker(seed, option, key):
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.shop_items import GeneratedShopJokerItem

    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.draw_pile = list(run.require_playing_card_order())
    run.tags.append("tag_ethereal")
    offer = open_pending_tag_pack_exact(run)
    result = PackTransitionEngine().step(offer, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": option}))
    result.public.phase = "SHOP"
    result.public.shop_active = True
    result.blind_progression_state = replace(result.blind_progression_state, blind_ante=2, small_status="Defeated")
    owned = HeadlessRunState.restore(result.serialize())
    assert owned.generated_center_discovered(key)
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == owned.public.money + 10
    assert key in eligible_joker_keys_from_state(sold, 4)
    sold.public.money = 20
    sold.public.shop_jokers = [GeneratedShopJokerItem(key, 4, 20, None, 20, True)]
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in ShopTransitionEngine().legal_actions(sold)

    return owned.public.jokers


def test_triboulet_soul_restore_sale_shop_mask_and_scored_royals():
    royals = _soul_joker("ETH-1144", 0, "j_triboulet")
    play = apply_supported_ordinary_play
    assert play(_active(royals), (0, 1, 2)).public.score == 32 * 2
    assert play(_active(royals, 9), (2, 3)).public.score == 30 * 2 * 4
    kings = _active(royals)
    kings.public.hand[2].seal = "Red"
    assert play(kings, (2, 3)).public.score == 40 * 2 * 8
    _set_suit_debuff(kings, "The Goad", "Spades")
    assert play(kings, (2, 3)).public.score == 20 * 2 * 2
    stone = _active(royals)
    stone.public.hand[2].enhancement = "Stone"
    assert play(stone, (2,)).public.score == 55
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    assert play(_active(blueprint + royals), (2, 3)).public.score == 30 * 2 * 16



def test_troubadour_offer_opening_hands_and_sale():
    from games.balatro.env.voucher_capabilities import expected_red_deck_round_resources_for_vouchers

    owned = _buy(_unlocked_shop(3, "j_troubadour", 6))
    assert owned.generated_center_discovered("j_troubadour") and owned.public.money == 6
    assert (owned.public.hand_size, owned.public.round_reset_hands) == (10, 3)
    assert expected_red_deck_round_resources_for_vouchers(owned.public) == (3, 4)
    sold = sell_joker_exact(owned, 0)
    assert (sold.public.hand_size, sold.public.round_reset_hands, sold.public.money) == (8, 4, 9)
    assert "j_troubadour" in eligible_joker_keys_from_state(sold, 2)
    owned.public.phase = "BLIND_SELECT"
    owned.public.shop_active = False
    opened = start_supported_nonboss_blind(owned)
    assert (len(opened.public.hand), opened.public.hands_remaining) == (10, 3)


@pytest.mark.parametrize(("field", "value"), [
    ("round_reset_hands_observed", False), ("round_reset_hands", 0), ("round_reset_hands", True),
])
def test_troubadour_rejects_missing_or_exhausted_hands(field, value):
    run = _unlocked_shop(3, "j_troubadour", 6)
    setattr(run.public, field, value)
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in ShopTransitionEngine().legal_actions(run)


def test_turtle_bean_decays_only_at_round_end_until_removal_and_sale_reverses_remaining_bonus():
    from games.balatro.env.voucher_capabilities import expected_red_deck_tactical_hand_size

    owned = _buy(_shop(439))
    assert owned.generated_center_discovered("j_turtle_bean") and owned.public.money == 6
    assert "j_turtle_bean" not in eligible_joker_keys_from_state(owned, 2)
    for bonus in range(5, 0, -1):
        owned = HeadlessRunState.restore(owned.serialize())
        assert expected_red_deck_tactical_hand_size(owned.public) == owned.public.hand_size == 8 + bonus
        assert encode_public_observation(EnvStateFrame(owned.public)).values[
            PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.hand_size")
        ] == bonus
        sold = sell_joker_exact(owned, 0)
        assert (sold.public.hand_size, sold.public.money) == (8, 9)
        opening = owned.copy()
        opening.public.phase = "BLIND_SELECT"
        opening.public.shop_active = False
        opened = start_supported_nonboss_blind(opening)
        assert len(opened.public.hand) == 8 + bonus
        assert opened.public.jokers[0].hand_size == bonus
        owned = apply_round_end_joker_extinction(owned)
    assert not owned.public.jokers and owned.public.hand_size == 8
    assert "j_turtle_bean" in eligible_joker_keys_from_state(owned, 2)
    assert owned.public.money == 6


def test_spare_trousers_current_score_full_house_and_blueprint_only_copy_mult():
    owned = _buy(_shop(63), 1)
    assert owned.generated_center_discovered("j_trousers") and owned.public.money == 6
    sold = sell_joker_exact(owned, 0)
    assert sold.public.money == 9 and "j_trousers" in eligible_joker_keys_from_state(sold, 2)
    play = apply_supported_ordinary_play
    pair = play(_active(owned.public.jokers), (0, 1, 2, 3))
    assert pair.public.score == 62 * (2 + 2)
    saved = HeadlessRunState.restore(pair.serialize())
    assert saved.public.jokers[0].mult == 2
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    full = play(_active(blueprint + saved.public.jokers, 4), (0, 1, 2, 3, 4))
    assert full.public.score == 84 * (4 + 4 + 4)
    assert full.public.jokers[1].mult == 4
    four = play(_active(saved.public.jokers, 45), (0, 1, 2, 3))
    assert four.public.score == 104 * (7 + 2)


@pytest.mark.parametrize(("seed", "slot", "field", "value"), [
    (439, 0, "hand_size", 0), (439, 0, "hand_size", 6), (439, 0, "hand_size", True),
    (63, 1, "mult", -2), (63, 1, "mult", 1),
])
def test_turtle_bean_and_trousers_reject_invalid_saved_growth(seed, slot, field, value):
    snapshot = _buy(_shop(seed), slot).serialize()
    snapshot["public"]["jokers"][0][field] = value
    with pytest.raises(HeadlessTransitionError, match="growth"):
        HeadlessRunState.restore(snapshot)



@pytest.mark.parametrize(("money", "reward"), [(-1, True), (4, True), (5, False)])
def test_vagabond_checks_money_before_gold_seal_payout(money, reward):
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot

    owned = _buy(_shop(230))
    assert owned.generated_center_discovered("j_vagabond") and owned.public.money == 4
    assert sell_joker_exact(owned, 0).public.money == 8
    run = _active(owned.public.jokers)
    run.public.money = money
    run.public.hand[0].seal = "Gold"
    expected = generate_held_tarot(run, key_append="vag") if reward else run
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.money == money + 3
    assert result.public.consumables == expected.public.consumables
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert ("Tarotvag1" in result.rng.nodes) == reward


def test_vagabond_shares_slots_with_superposition_in_joker_order_and_copies():
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot

    vagabond = _buy(_shop(230)).public.jokers
    other = _buy(_shop(50), 1).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    for jokers, streams in (
        (other + vagabond, ("sup", "vag")), (vagabond + other, ("vag", "sup")),
        (blueprint + vagabond + other, ("vag", "vag")),
    ):
        run = _active(jokers, 9)
        control = run
        for key in streams:
            control = generate_held_tarot(control, key_append=key)
        scored = apply_supported_ordinary_play(run, (0, 1, 2, 4, 5))
        assert scored.public.consumables == control.public.consumables
        assert scored.rng_snapshot() == control.rng_snapshot()
        assert apply_supported_ordinary_play(control, (0, 1, 2, 4, 5)).rng_snapshot() == control.rng_snapshot()


def test_vampire_preserves_original_hand_predicates_and_reveals_stone_rank():
    owned = _buy(_shop(69))
    assert owned.generated_center_discovered("j_vampire") and sell_joker_exact(owned, 0).public.money == 8
    trio = _buy(_unlocked_shop(386, "j_trio", 8, 3)).public.jokers
    run = _active(owned.public.jokers + trio, 4)
    run.public.hand[2].enhancement = "Stone"
    result = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0, 1, 2)).serialize())
    assert result.public.score == int(40 * 2 * 1.1)
    assert result.public.jokers[0].x_mult == 1.1
    assert run.public.hand[2].enhancement == "Stone"
    tribe = _buy(_unlocked_shop(230, "j_tribe", 8, 3)).public.jokers
    wild = _active(owned.public.jokers + tribe, 9)
    wild.public.hand[3].enhancement = "Wild"
    scored = apply_supported_ordinary_play(wild, (0, 1, 3, 4, 5))
    assert scored.public.score == int(151 * 8 * 1.1 * 2)


def test_vampire_midas_order_debuff_and_blueprint_growth():
    vampire = _buy(_shop(69)).public.jokers
    midas = _buy(_shop(131), 1).public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(midas + vampire), (2, 3)).public.jokers[1].x_mult == 1.2
    assert play(_active(vampire + midas), (2, 3)).public.jokers[0].x_mult == 1.0
    twice = _active(vampire + midas + _buy(_shop(69)).public.jokers)
    twice.public.hand[2].enhancement = "Glass"
    result = play(twice, (2,))
    assert [result.public.jokers[i].x_mult for i in (0, 2)] == [1.1, 1.0]
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    kings = _active(blueprint + vampire)
    for card in kings.public.hand[2:4]:
        card.enhancement = "Bonus"
    _set_suit_debuff(kings, "The Goad", "Spades")
    result = play(kings, (2, 3))
    assert result.public.jokers[1].x_mult == 1.1
    assert result.public.score == int(20 * 2 * 1.1 * 1.1)


def test_walkie_talkie_scored_four_ten_repeats_stone_and_debuff():
    radio = _buy(_shop(77)).public.jokers
    play = apply_supported_ordinary_play
    assert play(_active(radio, 9), (5,)).public.score == 25 * 5
    run = _active(radio, 4)
    run.public.hand[7].seal = "Red"
    assert play(run, (7,)).public.score == 33 * 9
    run.public.hand[7].enhancement = "Stone"
    assert play(run, (7,)).public.score == 105
    run.public.hand[7].enhancement = None
    _set_suit_debuff(run, "The Head", "Hearts")
    assert play(run, (7,)).public.score == 5


def test_wee_joker_grows_per_scored_two_and_blueprint_only_copies_chips():
    owned = _buy(_unlocked_shop(66, "j_wee", 8, 3), 1)
    assert owned.generated_center_discovered("j_wee") and sell_joker_exact(owned, 0).public.money == 8
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned.public.jokers, 1)
    run.public.hand[6].seal = "Red"
    play = apply_supported_ordinary_play
    result = HeadlessRunState.restore(play(run, (6, 7)).serialize())
    assert result.public.jokers[1].chips == 24
    assert result.public.score == (10 + 6 + 2 * 24) * 2
    assert play(run, (0, 6)).public.jokers[1].chips == 0
    _set_suit_debuff(run, "The Head", "Hearts")
    assert play(run, (6, 7)).public.jokers[1].chips == 8


@pytest.mark.parametrize(("seed", "indices", "chips", "mult", "qualifies"), [
    (4, (0, 1), 30, 2, False), (4, (0, 1, 2), 60, 3, True),
    (4, (0, 1, 2, 3, 4), 84, 4, True), (45, (0, 1, 2, 3), 104, 7, True),
])
def test_wily_and_zany_count_three_of_a_kind_once(seed, indices, chips, mult, qualifies):
    jokers = _buy(_shop(17), 1).public.jokers + _buy(_shop(78)).public.jokers
    result = apply_supported_ordinary_play(_active(jokers, seed), indices)
    assert result.public.score == (chips + 100 * qualifies) * (mult + 12 * qualifies)


def test_wrathful_spade_wild_repeats_and_debuff():
    run = _active(_buy(_shop(43), 1).public.jokers)
    run.public.hand[3].enhancement = "Wild"
    run.public.hand[2].seal = "Red"
    assert apply_supported_ordinary_play(run, (2, 3)).public.score == 40 * (2 + 3 * 3)
    _set_suit_debuff(run, "The Goad", "Spades")
    run.public.hand[3].debuffed = True
    assert apply_supported_ordinary_play(run, (2, 3)).public.score == 20



def test_yorick_discard_quota_carries_across_hands_and_blueprint_copies_only_xmult():
    owned = _soul_joker("ETH-574", 1, "j_yorick")
    assert (owned[0].x_mult, owned[0].discarded_cards) == (1.0, 0)
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned)
    for count in (5, 10, 15, 20):
        run = apply_supported_tactical_discard(run, (0, 1, 2, 3, 4))
        assert run.public.jokers[1].discarded_cards == count
        assert run.public.jokers[1].x_mult == 1.0
    next_round = _active(HeadlessRunState.restore(run.serialize()).public.jokers)
    exact = apply_supported_tactical_discard(next_round, (0, 1, 2))
    assert (exact.public.jokers[1].x_mult, exact.public.jokers[1].discarded_cards) == (2.0, 0)
    over = apply_supported_tactical_discard(next_round, (0, 1, 2, 3, 4))
    saved = HeadlessRunState.restore(over.serialize())
    features = encode_public_observation(EnvStateFrame(saved.public)).values
    for field in ("x_mult", "discarded_cards"):
        assert features[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.1." + field)] == 2
    assert apply_supported_ordinary_play(_active(saved.public.jokers), (0,)).public.score == 16 * 4


def test_yorick_counts_forced_hook_discards_without_spending_a_discard():
    run = _active(_soul_joker("ETH-574", 1, "j_yorick"))
    run.public.jokers[0].discarded_cards = 22
    run.public.blind = Blind(BlindType.BOSS, 9999)
    run.public.boss_name = "The Hook"
    run.public.blind_score = 9999
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == 32
    assert result.public.jokers[0].discarded_cards == 1
    assert result.public.discards_used == 0 and result.public.discards_remaining == 4


@pytest.mark.parametrize(("field", "value"), [
    ("discarded_cards", -1), ("discarded_cards", 23), ("discarded_cards", True),
    ("x_mult", 1.5), ("x_mult", 0.0), ("x_mult", True), ("x_mult", None),
])
def test_yorick_rejects_corrupt_or_incomplete_growth(field, value):
    snapshot = _active(_soul_joker("ETH-574", 1, "j_yorick")).serialize()
    payload = snapshot["public"]["jokers"][0]
    if value is None:
        del payload[field]
    else:
        payload[field] = value
    with pytest.raises(HeadlessTransitionError, match="growth|snapshot fields"):
        HeadlessRunState.restore(snapshot)



def test_castle_matching_debuffed_heart_and_nonmatching_discard_do_not_grow():
    run = _owned_joker_boss(_buy(_shop(51)).public.jokers, "The Head", 51)
    assert run.castle_suit == "Hearts" and run.public.hand[7].debuffed
    assert run.public.hand[3].suit == "Diamonds" and not run.public.hand[3].debuffed
    result = apply_supported_tactical_discard(run, (3, 7))
    assert result.public.jokers[0].chips == 0


@pytest.mark.parametrize(("name", "seed", "debuffed", "slots"), [
    ("The Plant", 1, True, 8), ("The Plant", 0, False, 8),
    ("The Window", 0, True, 8), ("The Goad", 1, True, 8),
    ("The Club", 2, True, 8), ("The Head", 0, False, 8),
    ("The Pillar", 1, False, 8), ("The Manacle", 0, False, 7),
    ("The Needle", 0, False, 8), ("The Water", 0, False, 8),
    ("The Wall", 1, False, 8), ("The Hook", 0, False, 8),
    ("The Eye", 0, False, 8),
])
def test_certificate_boss_opening_refreshes_only_the_new_card(name, seed, debuffed, slots):
    from games.balatro.env import blind_start
    from games.balatro.env.boss_debuffs import require_pillar_history_debuff_state

    start = {
        "The Plant": blind_start.start_supported_plant,
        "The Pillar": blind_start.start_supported_pillar,
        "The Wall": blind_start.start_supported_requirement_only_boss,
        "The Hook": blind_start.start_supported_start_inert_boss,
        "The Eye": blind_start.start_supported_mutable_hand_rule_boss,
        **dict.fromkeys(("The Water", "The Manacle", "The Needle"), blind_start.start_supported_resource_boss),
    }.get(name, blind_start.start_supported_static_suit_debuff_boss)
    owned = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.blind = Blind(BlindType.BOSS, requirement=600, reward=5)
    from games.balatro.env.boss_selection import BOSS_KEY_BY_NAME, BossSelectionState

    run.blind_progression_state = replace(run.blind_progression_state, boss_name=name)
    run.boss_selection_state = BossSelectionState()
    run.boss_selection_state.usage_counts[BOSS_KEY_BY_NAME[name]] = 1
    run.public.boss_name = name
    control = start(run)
    run.public.jokers = owned
    run.joker_order_state = JokerOrderState(list(owned), list(owned))
    opened = HeadlessRunState.restore(start(run).serialize())
    created = opened.require_playing_card_order()[-1]
    assert any(card is created for card in opened.public.hand)
    assert created.debuffed is debuffed and created.seal is not None
    assert len(opened.public.hand) == slots + 1 and opened.public.hand_size == slots
    assert [(c.rank, c.suit, c.debuffed) for c in opened.draw_pile] == [
        (c.rank, c.suit, c.debuffed) for c in control.draw_pile
    ]
    if name == "The Pillar":
        require_pillar_history_debuff_state(opened)
        assert opened.pillar_debuff_snapshot[1] == (False,)


def test_certificate_blueprint_creates_distinct_cards_and_uses_two_seal_rolls():
    owned = _buy(_unlocked_shop(45, "j_certificate", 6)).public.jokers
    blueprint = _buy(_unlocked_shop(230, "j_blueprint", 10, 3)).public.jokers
    run = _active(blueprint + owned, 0)
    expected = BalatroRNG.from_snapshot(_active([], 0).rng_snapshot())
    for _ in range(2):
        expected.pseudorandom_element_index(52, "cert_fr")
        expected.random("certsl")
    assert run.rng_snapshot() == expected.snapshot()
    restored = HeadlessRunState.restore(run.serialize())
    assert len(restored.public.hand) == 10 and len(restored.public.owned_deck) == 54
    first, second = restored.require_playing_card_order()[-2:]
    assert first is not second and first.seal and second.seal
    assert all(any(c is target for c in restored.public.hand) for target in (first, second))



def _showman_sigils():
    from games.balatro.env.spectral_inventory import generate_held_spectral

    run = _showman_start(12)
    generate_held_spectral(run)
    generate_held_spectral(run)
    assert [item.center_key for item in run.public.consumables] == ["c_sigil", "c_sigil"]
    return run


def test_showman_last_sale_preserves_existing_spectral_duplicates_without_authorizing_more():
    from games.balatro.env.spectral_inventory import _held_spectral_centers

    run = _showman_sigils()
    run.public.phase = "SHOP"
    run.public.shop_active = True
    assert _held_spectral_centers(run) == set()
    before = run.serialize()
    sold = HeadlessRunState.restore(sell_joker_exact(run, 0).serialize())
    assert not sold.public.jokers and _held_spectral_centers(sold) == {"c_sigil"}
    first, second = sold.public.consumables
    assert first is not second and first.center_key == second.center_key == "c_sigil"
    assert sold.rng_snapshot() == run.rng_snapshot() and run.serialize() == before
    assert [item.retained_duplicate for item in (first, second)] == [False, True]
    corrupted = sold.copy()
    corrupted.generation_discovery["j_ring_master"] = False
    with pytest.raises(HeadlessTransitionError, match="Showman discovery"):
        corrupted.serialize()
    sold.public.consumables[1] = replace(second, retained_duplicate=False)
    with pytest.raises(HeadlessTransitionError, match="Spectral inventory"):
        sold.serialize()


def test_showman_crimson_heart_suppresses_then_reopens_visible_pools_without_losing_sigils():
    from games.balatro.env.spectral_inventory import _held_spectral_centers

    run = start_supported_nonboss_blind(_showman_sigils())
    run.public.boss_name = "Crimson Heart"
    run.public.blind.prepped = True
    disabled = apply_crimson_heart_drawn_to_hand(run)
    assert disabled.public.jokers[0].debuffed
    assert "j_ring_master" not in eligible_joker_keys_from_state(disabled, 2)
    assert _held_spectral_centers(disabled) == {"c_sigil"}
    restored = clear_crimson_heart_joker_debuffs(disabled)
    assert "j_ring_master" in eligible_joker_keys_from_state(restored, 2)
    assert _held_spectral_centers(restored) == set()
    assert len(restored.public.consumables) == 2 and len(disabled.public.consumables) == 2
    assert restored.rng_snapshot() == disabled.rng_snapshot()



@pytest.mark.parametrize("center", ["c_hermit", "c_pluto", "spectral"])
def test_campfire_grows_once_per_held_sale_without_consumable_usage(center):
    from games.balatro.env.spectral_inventory import generate_held_spectral

    shop = _buy(_shop(85))
    if center == "spectral":
        generate_held_spectral(shop)
    else:
        shop = generate_forced_held_consumables(shop, center)
    sale = EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": 0})
    engine = ShopTransitionEngine()
    assert sale in engine.legal_actions(shop)
    sold = HeadlessRunState.restore(engine.step(shop, sale).serialize())
    assert sold.public.money == shop.public.money + (2 if center == "spectral" else 1)
    assert not sold.public.consumables and sold.public.jokers[0].x_mult == 1.25
    assert sold.consumable_usage_counts == shop.consumable_usage_counts
    assert sold.public.hand_levels == shop.public.hand_levels
    assert sold.rng_snapshot() == shop.rng_snapshot()
    shop.public.jokers[0].debuffed = True
    assert engine.step(shop, sale).public.jokers[0].x_mult == 1.0


def test_held_sale_rejects_stale_price_bad_slot_and_invalid_callbacks():
    from games.balatro.env.consumable_use import sell_consumable_exact

    shop = generate_forced_held_consumables(_buy(_shop(85)), "c_hermit")
    sale = EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": 0})
    for invalid in (True, -1, 1):
        with pytest.raises(HeadlessTransitionError):
            sell_consumable_exact(shop, invalid)
    bad = shop.copy()
    bad.public.jokers[0].x_mult = 1.1
    assert sale not in ShopTransitionEngine().legal_actions(bad)
    shop.public.consumables[0] = replace(shop.public.consumables[0], price=9)
    assert sale not in ShopTransitionEngine().legal_actions(shop)
    with pytest.raises(HeadlessTransitionError, match="price"):
        sell_consumable_exact(shop, 0)



def _wheel_shop_with_oops(seed):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    shop = pristine_red_white_reset(seed)
    shop.public.shop_inflation_observed = shop.public.shop_active = True
    shop.public.phase = "SHOP"
    shop.public.joker_generation_pools["2"].append({
        "key": "j_oops", "rarity": 2, "cost": 4, "unlocked": True,
        "no_pool_flag": None, "yes_pool_flag": None,
    })
    return acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=shop, center_key="j_oops", rarity=2, base_cost=4, edition=None, resamples=0,
    ))


@pytest.mark.parametrize(("seed", "edition", "cost", "score"), [
    (0, None, 4, 16), (10, "Foil", 6, 66), (15, "Holographic", 7, 176),
    (21, "Polychrome", 9, 24),
])
def test_oops_wheel_doubles_threshold_and_keeps_edition_through_play_and_sale(seed, edition, cost, score):
    from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier

    shop = _wheel_shop_with_oops(seed)
    shop = generate_forced_held_consumables(shop, "c_wheel_of_fortune")
    expected = BalatroRNG.from_snapshot(shop.rng_snapshot())
    key = "wheel_of_fortune"
    roll = expected.random(key)
    assert 0.25 <= roll and (roll < 0.5) == (edition is not None)
    if edition is not None:
        expected.pseudorandom_element_index(1, key)
        expected.random(key)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    result = ShopTransitionEngine().step(shop, action)
    assert result.rng_snapshot() == expected.snapshot()
    saved = HeadlessRunState.restore(result.serialize())
    joker, = saved.public.jokers
    assert (joker.edition, joker.cost, joker.sell_cost) == (edition, cost, cost // 2)
    assert normal_probability_multiplier(saved.public, event="Wheel") == 2
    assert apply_supported_ordinary_play(_active(saved.public.jokers), (0,)).public.score == score
    assert sell_joker_exact(saved, 0).public.money == saved.public.money + cost // 2


def test_oops_guaranteed_wheel_selects_creation_order_after_reorder():
    from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier

    shop = _wheel_shop_with_oops(0)
    first = shop.public.jokers[0]
    second = _oops_owned().public.jokers[0]
    shop.public.jokers = [second, first]
    shop.joker_order_state = JokerOrderState([first, second], [second, first])
    shop = generate_forced_held_consumables(shop, "c_wheel_of_fortune")
    expected = BalatroRNG.from_snapshot(shop.rng_snapshot())
    key = "wheel_of_fortune"
    assert expected.random(key) > 0.5
    assert expected.pseudorandom_element_index(2, key) == 0
    expected.random(key)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    result = ShopTransitionEngine().step(shop, action)
    assert result.rng_snapshot() == expected.snapshot()
    assert [joker.edition for joker in result.public.jokers] == [None, "Holographic"]
    assert normal_probability_multiplier(result.public, event="Wheel") == 4
    assert normal_probability_multiplier(sell_joker_exact(result, 1).public, event="Wheel") == 2


def test_to_do_list_shop_offer_draws_once_and_rejects_purchase_without_target():
    shop = _shop(5)
    offer = shop.public.shop_jokers[1]
    assert (offer.center_key, offer.price) == ("j_todo_list", 4)
    expected = pristine_red_white_reset(5).rng
    expected.pseudorandom_element_index(9, "to_do")
    assert shop.rng.nodes["to_do"] == expected.nodes["to_do"]
    saved = shop.serialize()
    restored = HeadlessRunState.restore(saved)
    engine = ShopTransitionEngine()
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    assert action not in engine.legal_actions(restored)
    with pytest.raises(HeadlessTransitionError, match="illegal shop transition"):
        engine.step(restored, action)
    assert restored.serialize() == saved
    assert "to_do" not in _shop(24).rng.nodes


@pytest.mark.parametrize("seed, source", [(79, "buf"), (56, "top")])
def test_to_do_list_creation_advances_existing_stream_on_private_copy(seed, source):
    run = pristine_red_white_reset(seed)
    if source == "buf":
        run.public.phase = "BUFFOON_PACK"
    run.rng.pseudoseed("to_do")
    before = run.rng_snapshot()
    expected = BalatroRNG.from_snapshot(before)
    expected.pseudorandom_element_index(9, "to_do")
    descriptor = (
        generate_top_up_joker_descriptor(run)
        if source == "top"
        else generate_ordinary_shop_joker_descriptor(run, key_append=source)
    )
    assert descriptor.center_key == "j_todo_list"
    assert descriptor.run.rng.nodes["to_do"] == expected.nodes["to_do"]
    assert run.rng_snapshot() == before
