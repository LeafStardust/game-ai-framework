import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import start_supported_resource_boss
from games.balatro.env.boss_defeat import defeat_supported_boss
from games.balatro.env.deal import retain_original_suit_nominals
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.serialization import (
    restore_headless_run_state,
    serialize_headless_run_state,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.tactical_transition import apply_supported_tactical_discard
from games.balatro.state import BalatroState


def _needle_run(*, requirement=1, stone_identity: tuple[str, str] | None = None):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 7
    state.round = 17
    state.blind = Blind(BlindType.BOSS, requirement=requirement, reward=5)
    state.boss_name = "The Needle"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed="R4-NEEDLE")
    if stone_identity is not None:
        order = run.require_playing_card_order()
        state.owned_deck = list(order)
        retain_original_suit_nominals(order, run.removed_base_six_suits)
        card = next(card for card in order if (card.rank, card.suit) == stone_identity)
        card.enhancement = "Stone"
    return start_supported_resource_boss(run)


def test_env_r4_needle_restores_stored_one_hand_round_and_clears_on_defeat():
    run = _needle_run()
    snapshot = serialize_headless_run_state(run)
    restored = restore_headless_run_state(snapshot)

    result = apply_supported_ordinary_play(restored, (0,))
    defeated = defeat_supported_boss(result)

    assert restored.public.hands_remaining == 1
    assert restored.boss_hands_sub == 3
    assert result.public.phase == "ROUND_EVAL"
    assert result.public.hands_remaining == 0
    assert result.boss_hands_sub == 3
    assert defeated.boss_hands_sub is None
    assert serialize_headless_run_state(run) == snapshot


@pytest.mark.parametrize(("requirement", "phase"), [(55, "ROUND_EVAL"), (56, "GAME_OVER")])
def test_env_r4_needle_scores_stone_on_the_only_hand(requirement, phase):
    baseline = _needle_run()
    card = baseline.public.hand[0]
    run = _needle_run(requirement=requirement, stone_identity=(card.rank, card.suit))
    index = next(index for index, card in enumerate(run.public.hand) if card.is_stone)
    assert run.public.hands_remaining == 1

    result = apply_supported_ordinary_play(run, (index,))

    assert result.public.score == 55
    assert result.public.phase == phase
    assert result.public.hands_remaining == 0
    assert result.boss_hands_sub == 3
    assert len(result.draw_pile) == len(run.draw_pile)
    assert result.public.discard_pile[-1].is_stone


def test_env_r4_needle_discard_preserves_exact_stored_hands_adjustment():
    run = _needle_run(requirement=99_999)
    snapshot = serialize_headless_run_state(run)
    before_rng = run.rng_snapshot()

    result = apply_supported_tactical_discard(run, (0, 2))

    assert result.public.hands_remaining == 1
    assert result.boss_hands_sub == 3
    assert result.public.discards_remaining == 2
    assert result.public.discards_used == 1
    assert len(result.public.hand) == result.public.hand_size == 8
    assert len(result.public.discard_pile) == 2
    assert result.rng_snapshot() == before_rng
    assert serialize_headless_run_state(run) == snapshot


@pytest.mark.parametrize(
    "field, value",
    [
        ("boss_hands_sub", None),
        ("boss_hands_sub", 2),
        ("boss_discards_sub", 1),
        ("boss_hand_size_sub", 1),
    ],
)
def test_env_r4_needle_discard_rejects_inexact_resource_state_atomically(
    field,
    value,
):
    run = _needle_run(requirement=99_999)
    setattr(run, field, value)
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Needle discard"):
        apply_supported_tactical_discard(run, (0,))

    assert serialize_headless_run_state(run) == before


def test_env_r4_needle_discard_rejects_inexact_public_resources_atomically():
    run = _needle_run(requirement=99_999)
    run.public.round_reset_hands_observed = False
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Needle discard"):
        apply_supported_tactical_discard(run, (0,))

    assert serialize_headless_run_state(run) == before


@pytest.mark.parametrize(
    "field, value",
    [
        ("boss_hands_sub", None),
        ("boss_hands_sub", 2),
        ("boss_discards_sub", 1),
        ("boss_hand_size_sub", 1),
    ],
)
def test_env_r4_needle_rejects_inexact_resource_state_atomically(field, value):
    run = _needle_run(requirement=99_999)
    setattr(run, field, value)
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Needle Play"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


def test_env_r4_needle_rejects_unobserved_reset_hands_atomically():
    run = _needle_run(requirement=99_999)
    run.public.round_reset_hands_observed = False
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Needle Play"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before
