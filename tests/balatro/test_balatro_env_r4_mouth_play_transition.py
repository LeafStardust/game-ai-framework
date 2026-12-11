from itertools import combinations

import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import start_supported_mutable_hand_rule_boss
from games.balatro.env.deal import retain_original_suit_nominals
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.serialization import (
    restore_headless_run_state,
    serialize_headless_run_state,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.hand import PokerHand
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.scoring import BalatroScorer
from games.balatro.state import BalatroState


def _mutable_boss_run(
    *, seed="R4-MOUTH", requirement=99_999, boss_name="The Mouth",
    stone_identity: tuple[str, str] | None = None,
):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 6
    state.round = 15
    state.blind = Blind(BlindType.BOSS, requirement=requirement, reward=5)
    state.boss_name = boss_name
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed=seed)
    if stone_identity is not None:
        order = run.require_playing_card_order()
        state.owned_deck = list(order)
        retain_original_suit_nominals(order, run.removed_original_cards)
        card = next(card for card in order if (card.rank, card.suit) == stone_identity)
        card.enhancement = "Stone"
    return start_supported_mutable_hand_rule_boss(run)


@pytest.mark.parametrize("boss_name", ["The Eye", "The Mouth"])
def test_env_r4_hand_type_boss_applies_its_restriction_to_stone(boss_name):
    baseline = _mutable_boss_run(boss_name=boss_name)
    card = baseline.public.hand[0]
    run = _mutable_boss_run(boss_name=boss_name, stone_identity=(card.rank, card.suit))
    index = next(i for i, card in enumerate(run.public.hand) if card.is_stone)
    high_card = PokerHand.HIGH_CARD.value

    accepted = apply_supported_ordinary_play(run, (index,))

    assert accepted.public.score == 55
    assert accepted.public.last_played_hand == high_card
    if boss_name == "The Eye":
        assert accepted.public.boss_blind_hands == {high_card}
        run.public.boss_blind_hands = {high_card}
    else:
        assert accepted.public.boss_blind_only_hand == high_card
        run.public.boss_blind_only_hand = PokerHand.PAIR.value

    blocked = apply_supported_ordinary_play(run, (index,))

    assert blocked.public.score == 0
    assert blocked.public.hands_remaining == run.public.hands_remaining - 1
    assert blocked.public.discard_pile[-1].is_stone


def test_env_r4_eye_scores_first_hand_and_blocks_repeat_after_restore():
    run = _mutable_boss_run(boss_name="The Eye")
    first = apply_supported_ordinary_play(run, (0,))
    assert first.public.score > 0
    assert first.public.boss_blind_hands == {"HIGH_CARD"}

    restored = restore_headless_run_state(serialize_headless_run_state(first))
    repeated = apply_supported_ordinary_play(restored, (0,))
    assert repeated.public.score == first.public.score
    assert repeated.public.hands_remaining == first.public.hands_remaining - 1
    assert repeated.public.boss_blind_hands == {"HIGH_CARD"}
    assert run.public.boss_blind_hands == set()


def test_env_r4_eye_rejects_unknown_used_hand():
    run = _mutable_boss_run(boss_name="The Eye")
    run.public.boss_blind_hands = {"INVALID"}
    with pytest.raises(HeadlessTransitionError, match="Eye Play"):
        apply_supported_ordinary_play(run, (0,))


def test_env_r4_mouth_first_hand_locks_and_same_type_scores_after_restore():
    run = _mutable_boss_run()
    first = run.public.hand[0]
    first_score = 5 + BalatroScorer.RANK_CHIPS[first.rank]

    locked = apply_supported_ordinary_play(run, (0,))
    restored = restore_headless_run_state(serialize_headless_run_state(locked))
    second = restored.public.hand[0]
    result = apply_supported_ordinary_play(restored, (0,))

    assert locked.public.boss_blind_only_hand == "HIGH_CARD"
    assert locked.public.boss_blind_state_observed is True
    assert locked.public.score == first_score
    assert result.public.boss_blind_only_hand == "HIGH_CARD"
    assert result.public.score == first_score + 5 + BalatroScorer.RANK_CHIPS[second.rank]
    assert run.public.boss_blind_only_hand is None


def test_env_r4_mouth_different_type_scores_zero_without_replacing_lock():
    run = _mutable_boss_run(seed="R4-MOUTH-REJECT")
    run.public.boss_blind_only_hand = "PAIR"
    before = serialize_headless_run_state(run)

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.boss_blind_only_hand == "PAIR"
    assert result.public.score == 0
    assert result.public.hands_remaining == 3
    assert serialize_headless_run_state(run) == before


@pytest.mark.parametrize("locked_hand, grows", [(None, True), ("HIGH_CARD", False)])
def test_env_r4_mouth_uses_shortcut_for_hand_lock_and_runner(locked_hand, grows):
    evaluator = HandEvaluator()
    for attempt in range(100):
        run = _mutable_boss_run(seed=f"R4-MOUTH-SHORTCUT-{attempt}")
        for indices in combinations(range(len(run.public.hand)), 5):
            cards = [run.public.hand[index] for index in indices]
            if (
                evaluator.evaluate(cards) is PokerHand.HIGH_CARD
                and evaluator.evaluate(cards, {"shortcut": True}) is PokerHand.STRAIGHT
            ):
                break
        else:
            continue
        break
    else:
        pytest.fail("No gapped Straight in deterministic deal corpus")

    shortcut = ShortcutJoker()
    shortcut.center = "j_shortcut"
    runner = RunnerJoker()
    runner.center = "j_runner"
    runner.chips = 15
    run.public.jokers = [shortcut, runner]
    run.public.boss_blind_only_hand = locked_hand

    result = apply_supported_ordinary_play(run, indices)

    assert result.public.last_played_hand == "STRAIGHT"
    assert result.public.boss_blind_only_hand == (locked_hand or "STRAIGHT")
    assert result.public.jokers[1].chips == (30 if grows else 15)
    assert (result.public.score > 0) is grows


@pytest.mark.parametrize("field, value", [
    ("boss_blind_state_observed", False),
    ("boss_blind_only_hand", "Pair"),
])
def test_env_r4_mouth_rejects_inexact_mutable_state_atomically(field, value):
    run = _mutable_boss_run(seed=f"R4-MOUTH-BAD-{field}")
    setattr(run.public, field, value)
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Mouth Play"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


def test_env_r4_runner_does_not_grow_on_blocked_straight():
    run = _mutable_boss_run(seed="RUNNER-8")
    run.public.boss_blind_only_hand = "PAIR"
    joker = RunnerJoker()
    joker.center = "j_runner"
    joker.chips = 15
    run.public.jokers = [joker]

    result = apply_supported_ordinary_play(run, (0, 1, 2, 4, 5))

    assert result.public.last_played_hand == "STRAIGHT"
    assert result.public.score == 0
    assert result.public.jokers[0].chips == 15


@pytest.mark.parametrize("chips", [True, -15, 14, 15.0])
def test_env_r4_runner_rejects_inexact_chip_state(chips):
    run = _mutable_boss_run()
    joker = RunnerJoker()
    joker.center = "j_runner"
    joker.chips = chips
    run.public.jokers = [joker]

    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(run, (0,))

    assert run.public.hands_remaining == 4
    assert run.public.score == 0
