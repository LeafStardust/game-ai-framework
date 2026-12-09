from types import SimpleNamespace

import pytest

from games.balatro.actions import PLAY_CARDS, BalatroAction
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.boss_play import apply_hook_press_play_discards
from games.balatro.env.deal import deal_supported_round_start
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.tactical_transition import apply_planned_tactical_step
from games.balatro.env.transition import HeadlessRunState
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.state import BalatroState


def _hook_play_run(
    *,
    seed="R4-HOOK",
    requirement=9999,
    hands_remaining=4,
):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.blind = Blind(BlindType.BOSS, requirement)
    state.boss_name = "The Hook"
    state.hands_remaining = hands_remaining
    run = HeadlessRunState(public=state, seed=seed)
    return deal_supported_round_start(run)


def _card_signature(card):
    return (card.rank, card.suit)


def _expected_hook_press_play(run, indices):
    action = BalatroAction(
        PLAY_CARDS,
        cards=[run.public.hand[index] for index in indices],
    )
    result = apply_hook_press_play_discards(run, action)
    return (
        [_card_signature(card) for card in result.public.discard_pile],
        result.rng_snapshot(),
    )


@pytest.mark.parametrize("joker_type, center", [
    (None, None), (ShortcutJoker, "j_shortcut"), (GoldenJoker, "j_golden"),
])
def test_env_r4_hook_play_composes_forced_discards_before_scoring_and_redraw(joker_type, center):
    run = _hook_play_run(seed="R4-HOOK-CONTINUE")
    if joker_type is not None:
        joker = joker_type()
        joker.center = center
        run.public.jokers = [joker]
    selected_indices = (0, 2)
    selected = [_card_signature(run.public.hand[index]) for index in selected_indices]
    forced, expected_rng = _expected_hook_press_play(run, selected_indices)
    rng_before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (2, 0))

    assert len(forced) == 2
    assert not set(forced).intersection(selected)
    assert [_card_signature(card) for card in result.public.discard_pile[:2]] == forced
    assert [_card_signature(card) for card in result.public.discard_pile[-2:]] == selected
    assert result.rng_snapshot() == expected_rng
    assert result.rng_snapshot() != rng_before
    assert result.public.score > 0
    assert result.public.hands_remaining == 3
    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == result.public.hand_size == 8
    assert result.played_pile == []

    assert run.public.score == 0
    assert run.public.hands_remaining == 4
    assert run.public.discard_pile == []
    assert run.rng_snapshot() == rng_before


def test_env_r4_hook_play_draws_available_deck_tail_and_continues_with_short_hand():
    run = _hook_play_run(
        seed="R4-HOOK-SHORT-DRAW",
        requirement=9999,
        hands_remaining=2,
    )
    moved = run.draw_pile[:-5]
    kept = run.draw_pile[-5:]
    kept_ids = {id(card) for card in kept}
    run.draw_pile = kept
    run.public.deck = [card for card in run.public.deck if id(card) in kept_ids]
    run.discard_pile.extend(moved)
    run.public.discard_pile.extend(moved)

    selected_indices = (1, 2, 3, 4, 5)
    selected = [_card_signature(run.public.hand[index]) for index in selected_indices]
    expected_discard, expected_rng = _expected_hook_press_play(run, selected_indices)
    remaining_hand = {
        _card_signature(card)
        for index, card in enumerate(run.public.hand)
        if index not in selected_indices
    }
    drawn = {_card_signature(card) for card in kept}
    before_rng = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, selected_indices)

    assert result.public.score < result.public.blind.requirement
    assert result.public.phase == "SELECTING_HAND"
    assert result.public.hands_remaining == 1
    assert len(result.public.hand) == 6
    assert {_card_signature(card) for card in result.public.hand} == (
        remaining_hand - set(expected_discard)
    ) | drawn
    assert result.draw_pile == []
    assert result.public.deck == []
    assert [_card_signature(card) for card in result.public.discard_pile] == [
        *expected_discard,
        *selected,
    ]
    assert result.rng_snapshot() == expected_rng
    assert result.rng_snapshot() != before_rng
    assert result.played_pile == []

    assert len(run.public.hand) == 8
    assert len(run.draw_pile) == 5
    assert len(run.discard_pile) == 39
    assert run.rng_snapshot() == before_rng


def test_env_r4_hook_play_applies_forced_discards_on_blind_clearing_hand_without_redraw():
    run = _hook_play_run(seed="R4-HOOK-CLEAR", requirement=1)
    selected = [_card_signature(run.public.hand[0])]
    forced, expected_rng = _expected_hook_press_play(run, (0,))

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score >= result.public.blind.requirement
    assert result.public.phase == "ROUND_EVAL"
    assert result.public.hands_remaining == 3
    assert len(result.public.hand) == 5
    assert [_card_signature(card) for card in result.public.discard_pile] == forced + selected
    assert result.rng_snapshot() == expected_rng
    assert result.played_pile == []


def test_env_r4_hook_play_applies_forced_discards_on_final_hand_loss_without_redraw():
    run = _hook_play_run(
        seed="R4-HOOK-LOSS",
        requirement=9999,
        hands_remaining=1,
    )
    selected = [_card_signature(run.public.hand[0])]
    forced, expected_rng = _expected_hook_press_play(run, (0,))

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score < result.public.blind.requirement
    assert result.public.phase == "GAME_OVER"
    assert result.public.hands_remaining == 0
    assert len(result.public.hand) == 5
    assert [_card_signature(card) for card in result.public.discard_pile] == forced + selected
    assert result.rng_snapshot() == expected_rng
    assert result.played_pile == []


class _HookPlayDecisionEngine:
    def __init__(self):
        self.observation = None

    def decide(self, state):
        self.observation = state
        return SimpleNamespace(
            action=BalatroAction(
                PLAY_CARDS,
                cards=[state.hand[0], state.hand[1]],
            )
        )


def test_env_r4_decision_engine_bridge_executes_exact_hook_play():
    run = _hook_play_run(seed="R4-HOOK-BRIDGE")
    selected_indices = (0, 1)
    forced, expected_rng = _expected_hook_press_play(run, selected_indices)
    decision_engine = _HookPlayDecisionEngine()

    result = apply_planned_tactical_step(run, decision_engine)

    assert result.public.score > 0
    assert result.public.hands_remaining == 3
    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == result.public.hand_size == 8
    assert [_card_signature(card) for card in result.public.discard_pile[:2]] == forced
    assert result.rng_snapshot() == expected_rng
    assert decision_engine.observation is not run.public
    assert decision_engine.observation.boss_name == "The Hook"


def test_env_r4_hook_play_scores_stone_and_handles_forced_stone_discard():
    baseline = _hook_play_run(seed="R4-HOOK-STONE")
    forced_from_play0, _ = _expected_hook_press_play(baseline, (0,))
    played_stone_id = _card_signature(baseline.public.hand[0])
    forced_stone_id = forced_from_play0[0]

    # Case 1: play a Stone card and force-discard two non-Stone cards.
    run_play = _hook_play_run(seed="R4-HOOK-STONE")
    for card in run_play.require_playing_card_order():
        if _card_signature(card) == played_stone_id:
            card.enhancement = "Stone"
    stone_idx = next(i for i, c in enumerate(run_play.public.hand) if c.is_stone)
    expected_forced, expected_rng = _expected_hook_press_play(run_play, (stone_idx,))
    played = apply_supported_ordinary_play(run_play, (stone_idx,))
    assert played.public.score == 55
    assert [_card_signature(c) for c in played.public.discard_pile[:2]] == expected_forced
    assert played.public.discard_pile[-1].is_stone
    assert played.rng_snapshot() == expected_rng
    assert len(played.public.hand) == 8

    # Case 2: play a non-Stone card while Hook force-discards a held Stone card.
    run_forced = _hook_play_run(seed="R4-HOOK-STONE")
    for card in run_forced.require_playing_card_order():
        if _card_signature(card) == forced_stone_id:
            card.enhancement = "Stone"
    non_stone_idx = next(i for i, c in enumerate(run_forced.public.hand) if _card_signature(c) == played_stone_id)
    expected_forced2, expected_rng2 = _expected_hook_press_play(run_forced, (non_stone_idx,))
    played2 = apply_supported_ordinary_play(run_forced, (non_stone_idx,))
    assert [_card_signature(c) for c in played2.public.discard_pile[:2]] == expected_forced2
    assert any(c.is_stone for c in played2.public.discard_pile[:2])
    assert played2.rng_snapshot() == expected_rng2
    assert len(played2.public.hand) == 8


def test_env_r4_hook_decreases_green_once_before_scoring_growth():
    run = _hook_play_run()
    joker = GreenJoker()
    joker.center = "j_green_joker"
    joker.mult = 4
    run.public.jokers = [joker]
    card = run.public.hand[0]
    baseline = run.copy()
    baseline.public.jokers = []

    result = apply_supported_ordinary_play(run, (0,))

    assert len(result.discard_pile) == 3
    assert result.public.discards_remaining == run.public.discards_remaining
    assert result.public.jokers[0].mult == 4
    assert result.public.score == 5 * apply_supported_ordinary_play(baseline, (0,)).public.score
    assert _card_signature(result.discard_pile[-1]) == _card_signature(card)
