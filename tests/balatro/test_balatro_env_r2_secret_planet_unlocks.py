"""First-play Planet eligibility at the Red/White hand boundary."""

import pytest

from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.celestial_pack_generation import generate_mega_celestial_pack
from games.balatro.env.consumable_centers import VANILLA_PLANET_CENTER_ORDER
from games.balatro.env.consumable_use import use_planet_exact
from games.balatro.env.dna_copy import append_playing_card_copy
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.observation_encoding import encode_public_observation
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.shop_consumable_generation_state import (
    eligible_consumable_records_from_state,
    generate_forced_held_consumables,
)
from games.balatro.env.state import EnvStateFrame
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_ORDINARY_HANDS = {
    "HIGH_CARD", "PAIR", "TWO_PAIR", "THREE_OF_A_KIND", "STRAIGHT",
    "FLUSH", "FULL_HOUSE", "FOUR_OF_A_KIND", "STRAIGHT_FLUSH",
}
_CASES = pytest.mark.parametrize(("hand", "center", "copies", "choice"), [
    ("FIVE_OF_A_KIND", "c_planet_x", (0, 0, 0), (0, 1, 8, 9, 10)),
    ("FLUSH_HOUSE", "c_ceres", (0, 0, 3), (0, 3, 8, 9, 10)),
    ("FLUSH_FIVE", "c_eris", (0, 0, 0, 0), (0, 8, 9, 10, 11)),
])


def _hand(copies):
    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run = start_supported_nonboss_blind(run)
    # Seed 48 starts with Heart and Club Aces, then Spade and Heart Kings.
    for index in copies:
        append_playing_card_copy(run, run.public.hand[index])
    return run


def _keys(run):
    return tuple(r["key"] for r in eligible_consumable_records_from_state(run, "Planet"))


def test_fresh_visibility_is_public_and_survives_restore():
    run = pristine_red_white_reset(48)
    restored = HeadlessRunState.restore(run.serialize())
    assert set(restored.public.visible_poker_hands) == _ORDINARY_HANDS
    assert not any(restored.public.hand_play_counts.values())
    before = encode_public_observation(EnvStateFrame(restored.public)).values
    restored.public.visible_poker_hands = ()
    hidden = encode_public_observation(EnvStateFrame(restored.public)).values
    assert [a - b for a, b in zip(before, hidden, strict=True) if a != b] == [1.0] * 9


@_CASES
def test_first_secret_hand_publishes_only_matching_planet(hand, center, copies, choice):
    run = _hand(copies)
    before = run.serialize()
    result = apply_supported_ordinary_play(run, choice)
    restored = HeadlessRunState.restore(result.serialize())
    state = restored.public
    assert run.serialize() == before
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert state.last_played_hand == hand
    assert state.hand_play_counts[hand] == state.round_hand_play_counts[hand] == 1
    assert sum(state.hand_play_counts.values()) == 1
    assert _keys(restored) == (*VANILLA_PLANET_CENTER_ORDER[:9], center)
    assert set(state.visible_poker_hands) == _ORDINARY_HANDS | {hand}
    assert state.consumable_generation_pools["Planet"][-1] == {
        "key": center, "type": "Planet", "cost": 3, "unlocked": None,
        "no_pool_flag": None, "yes_pool_flag": None, "softlock": True, "hand_type": hand,
    }
    assert state.consumable_generation_pools["Tarot"] == run.public.consumable_generation_pools["Tarot"]
    state.vouchers = ["v_telescope"]
    assert generate_mega_celestial_pack(restored).centers[0] == center


@_CASES
def test_held_secret_planet_waits_for_first_play_and_last_copy(hand, center, copies, choice):
    run = _hand(copies)
    run.public.blind.requirement = 5000
    held = generate_forced_held_consumables(run, center, 2)
    early = use_planet_exact(use_planet_exact(held, 0), 0)
    assert early.public.hand_levels[hand] == 3
    assert hand not in early.public.visible_poker_hands
    assert center not in _keys(early)
    played = apply_supported_ordinary_play(held, choice)
    assert center not in _keys(played)
    partial = use_planet_exact(played, 0)
    assert center not in _keys(partial)
    used = use_planet_exact(HeadlessRunState.restore(partial.serialize()), 0)
    assert _keys(used) == (*VANILLA_PLANET_CENTER_ORDER[:9], center)
    assert used.public.hand_levels[hand] == 3
    assert used.rng_snapshot() == run.rng_snapshot()


def test_first_secret_hand_requires_exact_observed_catalogues_for_publication():
    run = _hand((0, 0, 0))
    del run.public.consumable_generation_pools["Tarot"]
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError, match="catalogues"):
        apply_supported_ordinary_play(run, (0, 1, 8, 9, 10))
    assert run.serialize() == before


@pytest.mark.parametrize(("copies", "choice", "plain", "wild"), [
    ((0, 3), (0, 1, 3, 8, 9), "FULL_HOUSE", "FLUSH_HOUSE"),
    ((0, 0, 0), (0, 1, 8, 9, 10), "FIVE_OF_A_KIND", "FLUSH_FIVE"),
])
def test_offsuit_ace_only_completes_secret_flush_while_wild_is_active(copies, choice, plain, wild):
    run = _hand(copies)
    cards = [run.public.hand[i] for i in choice]
    evaluator = HandEvaluator()
    ordinary = apply_supported_ordinary_play(run, choice)
    assert ordinary.public.last_played_hand == plain
    assert "c_ceres" not in _keys(ordinary) and "c_eris" not in _keys(ordinary)
    cards[1].enhancement = "Wild"
    hand = evaluator.evaluate(cards)
    assert hand.value == wild
    assert evaluator.scoring_cards(hand, cards) == cards
    cards[1].debuffed = True
    assert evaluator.evaluate(cards).value == plain


def test_unlocking_eris_before_planet_x_preserves_catalogue_order():
    run = _hand((0, 0, 0, 0))
    run.public.blind.requirement = 50000
    first = apply_supported_ordinary_play(run, (0, 8, 9, 10, 11))
    assert _keys(first) == (*VANILLA_PLANET_CENTER_ORDER[:9], "c_eris")
    # The Club Ace remains after Flush Five. Give it four copies of a different suit.
    club = next(i for i, card in enumerate(first.public.hand) if card.rank == "A" and card.suit == "Clubs")
    heart = next(card for card in first.discard_pile if card.rank == "A")
    start = len(first.public.hand)
    for _ in range(4):
        append_playing_card_copy(first, heart)
    result = apply_supported_ordinary_play(first, (club, *range(start, start + 4)))
    assert _keys(result) == (*VANILLA_PLANET_CENTER_ORDER[:9], "c_planet_x", "c_eris")


def test_first_play_rejects_stale_eligibility_and_preserves_missing_authority():
    run = _hand((0, 0, 0))
    choice = (0, 1, 8, 9, 10)
    stale = run.copy()
    stale.public.consumable_generation_pools = apply_supported_ordinary_play(run, choice).public.consumable_generation_pools
    with pytest.raises(HeadlessTransitionError, match="already eligible"):
        apply_supported_ordinary_play(stale, choice)
    run.public.consumable_generation_pool_observed = False
    run.public.consumable_generation_pools = {}
    result = apply_supported_ordinary_play(run, choice)
    assert result.public.consumable_generation_pools == {}
    with pytest.raises(HeadlessTransitionError, match="not authoritatively observed"):
        _keys(result)


def test_removing_forced_planet_requires_exact_play_count():
    run = generate_forced_held_consumables(_hand(()), "c_eris")
    run.public.hand_play_counts["FLUSH_FIVE"] = True
    with pytest.raises(HeadlessTransitionError, match="hand play history"):
        use_planet_exact(run, 0)
    assert len(run.public.consumables) == 1
