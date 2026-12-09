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
from games.balatro.state import BalatroState


def _water_run(*, requirement=1, stone_identity: tuple[str, str] | None = None):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 2
    state.round = 5
    state.blind = Blind(BlindType.BOSS, requirement=requirement, reward=5)
    state.boss_name = "The Water"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed="R4-WATER")
    if stone_identity is not None:
        order = run.require_playing_card_order()
        state.owned_deck = list(order)
        retain_original_suit_nominals(order, run.removed_base_six_suits)
        card = next(card for card in order if (card.rank, card.suit) == stone_identity)
        card.enhancement = "Stone"
    return start_supported_resource_boss(run)


def test_env_r4_water_scores_stone_and_redraws_with_zero_discards():
    baseline = _water_run()
    card = baseline.public.hand[0]
    run = _water_run(requirement=56, stone_identity=(card.rank, card.suit))
    index = next(index for index, card in enumerate(run.public.hand) if card.is_stone)
    drawn_identity = (run.draw_pile[-1].rank, run.draw_pile[-1].suit)

    result = apply_supported_ordinary_play(run, (index,))

    assert result.public.score == 55
    assert result.public.phase == "SELECTING_HAND"
    assert result.public.hands_remaining == 3
    assert result.public.discards_remaining == 0
    assert result.boss_discards_sub == 3
    assert len(result.public.hand) == run.public.hand_size
    assert any((card.rank, card.suit) == drawn_identity for card in result.public.hand)
    assert result.public.discard_pile[-1].is_stone
    assert result.rng_snapshot() == run.rng_snapshot()


def test_env_r4_water_plays_with_zero_discards_and_clears_stored_state_on_defeat():
    run = _water_run()
    snapshot = serialize_headless_run_state(run)
    restored = restore_headless_run_state(snapshot)
    before_rng = restored.rng_snapshot()

    result = apply_supported_ordinary_play(restored, (0,))
    defeated = defeat_supported_boss(result)

    assert restored.public.discards_remaining == 0
    assert restored.boss_discards_sub == 3
    assert result.public.phase == "ROUND_EVAL"
    assert result.public.discards_remaining == 0
    assert result.boss_discards_sub == 3
    assert result.rng_snapshot() == before_rng
    assert defeated.boss_discards_sub is None
    assert serialize_headless_run_state(run) == snapshot


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("boss_discards_sub", None),
        ("boss_discards_sub", True),
        ("boss_discards_sub", -1),
        ("boss_hands_sub", 1),
        ("boss_hand_size_sub", 1),
    ],
)
def test_env_r4_water_rejects_inexact_private_resource_state_atomically(field, value):
    run = _water_run(requirement=99_999)
    setattr(run, field, value)
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Water action"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("discards_remaining", 1),
        ("discards_remaining", False),
        ("round_reset_discards_observed", False),
        ("round_reset_discards", True),
        ("round_reset_discards", -1),
    ],
)
def test_env_r4_water_rejects_inexact_public_resource_state_atomically(field, value):
    run = _water_run(requirement=99_999)
    setattr(run.public, field, value)
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="Water action"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before
