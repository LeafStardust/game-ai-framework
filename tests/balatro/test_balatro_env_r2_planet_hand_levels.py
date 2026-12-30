"""Pinned hand examples and level increments from game.lua 2002-2013."""

from dataclasses import replace

import pytest

from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS, BalatroAction
from games.balatro.card import BalatroCard
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import can_use_planet_exact, use_planet_exact
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.tactical_evidence import PublicTacticalTransitionEvidence
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.scoring import BalatroScorer


_SUITS = {"H": "Hearts", "C": "Clubs", "S": "Spades", "D": "Diamonds"}


def _cards(pattern):
    return [BalatroCard(card[:-1], _SUITS[card[-1]]) for card in pattern.split()]


@pytest.mark.parametrize(("key", "name", "pattern", "change", "members", "base", "gain"), [
    ("pluto", "HIGH_CARD", "AH KC 8H 6D 2S", "AC", 1, (5, 1), (10, 1)),
    ("mercury", "PAIR", "AH AC 8H 6D 2S", "AD", 2, (10, 2), (15, 1)),
    ("uranus", "TWO_PAIR", "AH AC 8H 8D 2S", "AD", 4, (20, 2), (20, 1)),
    ("venus", "THREE_OF_A_KIND", "AH AC AS 8D 2S", "AD", 3, (30, 3), (20, 2)),
    ("saturn", "STRAIGHT", "AH 2C 3S 4H 5D", "6D", 5, (30, 4), (30, 3)),
    ("jupiter", "FLUSH", "AH KH 8H 6H 2H", "2D", 5, (35, 4), (15, 2)),
    ("earth", "FULL_HOUSE", "AH AC AS 8D 8S", "2D", 5, (40, 4), (25, 2)),
    ("mars", "FOUR_OF_A_KIND", "AH AC AS AD 2S", "AH", 4, (60, 7), (30, 3)),
    ("neptune", "STRAIGHT_FLUSH", "AH KH QH JH 10H", "10S", 5, (100, 8), (40, 4)),
    ("planet_x", "FIVE_OF_A_KIND", "AH AC AS AD AH", "2S", 5, (120, 12), (35, 3)),
    ("ceres", "FLUSH_HOUSE", "AH AH AH 8H 8H", "8D", 5, (140, 14), (40, 4)),
    ("eris", "FLUSH_FIVE", "AH AH AH AH AH", "AC", 5, (160, 16), (50, 3)),
])
def test_hand_classification_membership_and_repeated_planet_level(key, name, pattern, change, members, base, gain):
    cards = _cards(pattern)
    evaluator = HandEvaluator()
    hand = evaluator.evaluate(cards)
    assert hand.value == name
    assert evaluator.evaluate(cards[:-1] + _cards(change)) != hand
    assert [id(card) for card in evaluator.scoring_cards(hand, cards)] == [id(card) for card in cards[:members]]

    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run = start_supported_nonboss_blind(run)
    center = "c_" + key
    run = generate_forced_held_consumables(run, center, 2)
    rng = run.rng_snapshot()
    levels = dict(run.public.hand_levels)
    for uses in range(3):
        state = run.public
        assert state.hand_levels == {**levels, name: 1 + uses}
        assert not any(state.hand_play_counts.values())
        score = BalatroScorer().score(hand, state, resolve_random_effects=False)
        assert (score.chips, score.mult) == (base[0] + uses * gain[0], base[1] + uses * gain[1])
        assert run.rng_snapshot() == rng
        if uses:
            assert state.last_tarot_planet == center
            assert run.consumable_usage_counts == {center: uses}
        if uses < 2:
            run = HeadlessRunState.restore(use_planet_exact(run, 0).serialize())
    assert not run.public.consumables


def test_constellation_grows_once_per_planet_but_unidentified_copy_cannot_save():
    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_mercury", 2)
    run.public.jokers = [ConstellationJoker()]
    partial = use_planet_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="nonempty jokers"):
        partial.serialize()
    assert partial.public.jokers[0].x_mult == pytest.approx(1.1)
    assert use_planet_exact(partial, 0).public.jokers[0].x_mult == pytest.approx(1.2)


@pytest.mark.parametrize(("field", "value"), [
    ("hand_type", "FLUSH"), ("chips", 16), ("mult", True), ("center_key", "c_eris"),
])
def test_invalid_planet_cannot_spend_or_level_the_wrong_hand(field, value):
    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_mercury")
    setattr(run.public.consumables[0], field, value)
    assert not can_use_planet_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="identity"):
        use_planet_exact(run, 0)
    assert len(run.public.consumables) == 1 and not run.consumable_usage_counts


@pytest.mark.parametrize(("pattern", "rules", "label"), [
    ("AH KH QH JH 10H", {}, "Royal Flush"),
    ("9H 8H 7H 6H 5H", {}, "Straight Flush"),
    ("AH 2H 3H 4H 5H", {}, "Straight Flush"),
    ("AH KH QH JH 2C", {"straight_size": 4, "flush_size": 4, "all_cards_score": True}, "Royal Flush"),
    ("AH KH QH JC 2H", {"straight_size": 4, "flush_size": 4}, "Straight Flush"),
    ("AH KH QH JH 2H", {"straight_size": 4, "flush_size": 4}, "Straight Flush"),
])
def test_royal_label_uses_only_the_structural_straight_flush(pattern, rules, label):
    cards = _cards(pattern)
    evaluator = HandEvaluator()
    assert evaluator.display_name(cards, rules) == label
    assert evaluator.evaluate(cards, rules).value == "STRAIGHT_FLUSH"
    cards[0].face_down = True
    assert evaluator.display_name(cards, rules) is None


def test_stone_adds_chips_without_changing_the_four_fingers_royal_label():
    cards = _cards("AH KH QH JH 2H")
    cards[-1].enhancement = "Stone"
    evaluator = HandEvaluator()
    rules = {"straight_size": 4, "flush_size": 4}
    assert evaluator.display_name(cards, rules) == "Royal Flush"
    assert evaluator.scoring_cards(evaluator.evaluate(cards, rules), cards, rules) == cards
    assert evaluator.display_name([cards[-1]]) == "High Card"


def test_tactical_evidence_uses_only_public_faces_and_does_not_relabel_neptune():
    run = pristine_red_white_reset(48)
    state = run.public
    cards = _cards("AH KH QH JH 10H")
    for card in cards:
        card.facing_observed = True
    state.hand = cards
    after = state.copy()
    after.last_played_hand = "STRAIGHT_FLUSH"
    action = BalatroAction(PLAY_CARDS, cards=cards)
    evidence = PublicTacticalTransitionEvidence(state, action, tuple(range(5)), after)
    assert evidence.played_hand_label == "Royal Flush"
    assert evidence.after.last_played_hand == "STRAIGHT_FLUSH"
    assert replace(evidence, action=BalatroAction(DISCARD_CARDS, cards=cards)).played_hand_label is None
    cards[0].facing_observed = False
    assert evidence.played_hand_label is None
