"""Replay an observed table, without assigning that order to arbitrary seeds."""

from dataclasses import replace

import pytest

from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_main_generation import generate_base_main_shop
from games.balatro.env.to_do_list_round import draw_target, visible_targets
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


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
