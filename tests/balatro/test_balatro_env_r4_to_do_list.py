"""Replay an observed table, without assigning that order to arbitrary seeds."""

from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.joker_sale import sell_joker_exact
from games.balatro.env.observation_encoding import HAND_KEYS, PUBLIC_OBSERVATION_SCHEMA, encode_public_observation
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.round_end import apply_round_end_effects
from games.balatro.env.shop_generation_state import eligible_joker_keys_from_state
from games.balatro.env.state import EnvStateFrame
from games.balatro.hand import PokerHand
from games.balatro.jokers.blueprint import BlueprintJoker
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_main_generation import generate_base_main_shop
from games.balatro.env.to_do_list_round import draw_target, visible_targets
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine


# Captured after relaunch at BLIND_SELECT. The visible subsequence also
# matched the two preceding runs at blind selection and their first shops.
ORDER = (
    "FLUSH_HOUSE", "FULL_HOUSE", "FLUSH", "PAIR", "HIGH_CARD", "STRAIGHT_FLUSH",
    "STRAIGHT", "TWO_PAIR", "FLUSH_FIVE", "FIVE_OF_A_KIND", "THREE_OF_A_KIND", "FOUR_OF_A_KIND",
)


def _shop():
    run = pristine_red_white_reset(5, joker_hand_order=ORDER)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    return generate_base_main_shop(run).run


def test_to_do_offer_uses_table_order_and_restores_without_second_draw():
    shop = _shop()
    offer = shop.public.shop_jokers[1]
    assert (offer.center_key, offer.target_hand) == ("j_todo_list", "PAIR")
    saved = shop.serialize()
    restored = HeadlessRunState.restore(saved)
    assert restored.serialize() == saved
    assert restored.joker_hand_order == ORDER
    assert restored.public.shop_jokers[1].target_hand == "PAIR"
    assert draw_target(restored, "PAIR") == "FLUSH"
    assert shop.rng_snapshot() != restored.rng_snapshot()


def test_newly_visible_hands_keep_their_original_positions():
    run = _shop()
    assert visible_targets(run) == ORDER[1:8] + ORDER[10:]
    run.public.visible_poker_hands += ("FIVE_OF_A_KIND", "FLUSH_HOUSE", "FLUSH_FIVE")
    assert visible_targets(run) == ORDER
    previous = "PAIR"
    for expected in ("FLUSH", "HIGH_CARD", "STRAIGHT", "STRAIGHT_FLUSH", "FOUR_OF_A_KIND", "FLUSH_FIVE"):
        previous = draw_target(run, previous)
        assert previous == expected


@pytest.mark.parametrize("order", [None, ORDER[:-1], ORDER[:-1] + ORDER[:1], ORDER[:-1] + ("OTHER",)])
def test_unknown_order_does_not_draw_or_allow_an_orphan_target(order):
    run = _shop()
    run.joker_hand_order = order
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError):
        draw_target(run)
    with pytest.raises(HeadlessTransitionError):
        run.serialize()
    assert run.rng_snapshot() == before


def test_hidden_target_rejected_before_rotation_and_save():
    run = _shop()
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError):
        draw_target(run, "FLUSH_FIVE")
    assert run.rng_snapshot() == before
    run.public.shop_jokers[1] = replace(run.public.shop_jokers[1], target_hand="FLUSH_FIVE")
    with pytest.raises(HeadlessTransitionError):
        run.serialize()


def _buy():
    shop = _shop()
    engine = ShopTransitionEngine()
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    assert action in engine.legal_actions(shop)
    result = engine.step(shop, action)
    assert result.rng_snapshot() == shop.rng_snapshot()
    return HeadlessRunState.restore(result.serialize())


def test_to_do_purchase_public_target_sale_and_round_end_restore():
    run = _buy()
    assert run.public.money == 0 and run.generated_center_discovered("j_todo_list")
    assert "j_todo_list" not in eligible_joker_keys_from_state(run, 1)
    assert run.public.jokers[0].target_hand == PokerHand.PAIR
    observation = encode_public_observation(EnvStateFrame(run.public))
    index = PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.target_hand")
    assert observation.values[index] == HAND_KEYS.index("PAIR") + 1
    rotated = HeadlessRunState.restore(apply_round_end_effects(run).serialize())
    assert rotated.public.jokers[0].target_hand == PokerHand.FLUSH
    assert run.public.jokers[0].target_hand == PokerHand.PAIR
    sold = sell_joker_exact(rotated, 0)
    assert sold.public.money == 2 and not sold.public.jokers
    assert "j_todo_list" in eligible_joker_keys_from_state(sold, 1)
    run.public.jokers[0].debuffed = True
    inert = apply_round_end_effects(run)
    assert inert.rng_snapshot() == run.rng_snapshot()
    assert inert.public.jokers[0].target_hand == PokerHand.PAIR


@pytest.mark.parametrize("indices,copy,debuffed,reward", [
    ((0, 1), False, False, 4), ((0,), False, False, 0),
    ((0, 1), True, False, 8), ((0, 1), False, True, 0),
])
def test_to_do_list_pays_matching_scoring_hand_only(indices, copy, debuffed, reward):
    joker, = _buy().public.jokers
    joker.debuffed = debuffed
    run = pristine_red_white_reset(48, joker_hand_order=ORDER)
    run.public.shop_inflation_observed = True
    jokers = [joker]
    if copy:
        blueprint = BlueprintJoker()
        blueprint.center = "j_blueprint"
        blueprint.rarity = 3
        jokers.insert(0, blueprint)
    run.public.jokers = jokers
    run.joker_order_state = JokerOrderState(list(jokers), list(jokers))
    active = start_supported_nonboss_blind(run)
    if debuffed:
        from games.balatro.scoring import BalatroScorer

        money = active.public.money
        score = BalatroScorer().score(PokerHand.PAIR, active.public, active.public.hand[:2])
        assert score.scored_card_dollars == 0 and active.public.money == money
        # An ordinary blind has no authority to introduce a Joker debuff.
        with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
            apply_supported_ordinary_play(active, indices)
        return
    played = apply_supported_ordinary_play(active, indices)
    assert played.public.money == active.public.money + reward
    assert played.public.jokers[-1].target_hand == PokerHand.PAIR
    assert "to_do" not in played.rng.nodes


@pytest.mark.parametrize("target", [None, "FLUSH_FIVE", "OTHER"])
def test_to_do_offer_needs_an_authoritative_visible_target_before_buy(target):
    run = _shop()
    run.public.shop_jokers[1] = replace(run.public.shop_jokers[1], target_hand=target)
    before = run.rng_snapshot()
    action = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    assert action not in ShopTransitionEngine().legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        ShopTransitionEngine().step(run, action)
    assert run.rng_snapshot() == before
