import pytest

from games.balatro.env.round_zones import (
    draw_one_retained_preblind_card,
    draw_retained_spectral_pack_hand,
    repopulate_round_end_deck,
    require_full_retained_preblind_deck,
    return_retained_spectral_pack_hand,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _partitioned_run() -> tuple[HeadlessRunState, list]:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    run = HeadlessRunState(public=state, seed="ROUND-END-ZONES")
    order = run.require_playing_card_order()
    # Real post-deal headless state has authoritative permanent ownership even
    # while public deck is only the still-drawable subset.
    run.public.owned_deck = list(order)

    draw = list(order[:40])
    hand = list(order[40:45])
    discard = list(order[45:])
    run.draw_pile = draw
    run.public.deck = list(draw)
    run.public.hand = hand
    run.discard_pile = list(discard)
    run.public.discard_pile = list(discard)
    return run, order


def _retained_preblind_run() -> HeadlessRunState:
    run, _ = _partitioned_run()
    run = repopulate_round_end_deck(run)
    run.public.phase = "BLIND_SELECT"
    require_full_retained_preblind_deck(run)
    return run


def _identity(card) -> tuple[str, str]:
    return card.rank, card.suit


def test_env_r2_round_end_repopulation_prepends_discard_then_hand_in_source_order():
    run, _ = _partitioned_run()
    original_draw = list(run.draw_pile)
    original_discard = list(run.discard_pile)
    original_hand = list(run.public.hand)

    result = repopulate_round_end_deck(run)

    assert result.draw_pile == [
        *original_discard,
        *original_hand,
        *original_draw,
    ]
    # HeadlessRunState.copy() deep-copies the transition snapshot, so output
    # card identities must be compared with the output's retained creation order,
    # not with objects from the input snapshot.
    result_order = result.require_playing_card_order()
    assert {id(card) for card in result.draw_pile} == {
        id(card) for card in result_order
    }
    assert result.public.hand == []
    assert result.public.discard_pile == []
    assert result.discard_pile == []
    assert result.played_pile == []
    assert {id(card) for card in result.public.deck} == {
        id(card) for card in result.draw_pile
    }
    require_full_retained_preblind_deck(result)


def test_env_r2_round_end_repopulation_isolates_input_and_does_not_consume_rng():
    run, _ = _partitioned_run()
    before_rng = run.rng_snapshot()
    before_draw = list(run.draw_pile)
    before_hand = list(run.public.hand)
    before_discard = list(run.discard_pile)

    result = repopulate_round_end_deck(run)

    assert result is not run
    assert run.draw_pile == before_draw
    assert run.public.hand == before_hand
    assert run.discard_pile == before_discard
    assert run.public.discard_pile == before_discard
    assert run.rng_snapshot() == before_rng
    assert result.rng_snapshot() == before_rng


def test_env_r2_round_end_repopulation_requires_authoritative_owned_deck():
    run, _ = _partitioned_run()
    run.public.owned_deck = None

    with pytest.raises(HeadlessTransitionError, match="authoritative owned_deck"):
        repopulate_round_end_deck(run)


def test_env_r2_round_end_repopulation_rejects_unreturned_play_cards():
    run, _ = _partitioned_run()
    card = run.public.hand.pop()
    run.played_pile.append(card)

    with pytest.raises(
        HeadlessTransitionError,
        match="played cards already returned to discard",
    ):
        repopulate_round_end_deck(run)


def test_env_r2_round_end_repopulation_rejects_public_private_discard_order_drift():
    run, _ = _partitioned_run()
    run.public.discard_pile = list(reversed(run.public.discard_pile))

    with pytest.raises(
        HeadlessTransitionError,
        match="discard order is not authoritative",
    ):
        repopulate_round_end_deck(run)


def test_env_r2_retained_preblind_deck_requires_complete_permanent_partition():
    run, _ = _partitioned_run()
    result = repopulate_round_end_deck(run)
    require_full_retained_preblind_deck(result)

    missing = result.copy()
    missing.draw_pile.pop()
    missing.public.deck = list(missing.draw_pile)
    with pytest.raises(HeadlessTransitionError, match="complete permanent deck"):
        require_full_retained_preblind_deck(missing)

    residual_hand = result.copy()
    residual_hand.public.hand.append(residual_hand.draw_pile[-1])
    with pytest.raises(HeadlessTransitionError, match="empty hand/discard/play zones"):
        require_full_retained_preblind_deck(residual_hand)


def test_env_r2_retained_preblind_draw_consumes_physical_tail_without_rng():
    run = _retained_preblind_run()
    expected = _identity(run.draw_pile[-1])
    before_rng = run.rng_snapshot()
    before_size = len(run.draw_pile)

    result = draw_one_retained_preblind_card(run)

    assert [_identity(card) for card in result.public.hand] == [expected]
    assert len(result.draw_pile) == before_size - 1
    assert expected not in [_identity(card) for card in result.draw_pile]
    assert {_identity(card) for card in result.public.deck} == {
        _identity(card) for card in result.draw_pile
    }
    assert [_identity(card) for card in result.public.deck] != [
        _identity(card) for card in result.draw_pile
    ]
    assert result.rng_snapshot() == before_rng


def test_env_r2_retained_preblind_draw_isolates_input_snapshot():
    run = _retained_preblind_run()
    before_draw = [_identity(card) for card in run.draw_pile]
    before_public = [_identity(card) for card in run.public.deck]

    result = draw_one_retained_preblind_card(run)

    assert result is not run
    assert run.public.hand == []
    assert [_identity(card) for card in run.draw_pile] == before_draw
    assert [_identity(card) for card in run.public.deck] == before_public


def test_env_r2_retained_preblind_draw_fails_closed_without_exact_retained_order():
    run = _retained_preblind_run()
    run.draw_pile.pop()
    run.public.deck = list(run.draw_pile)

    with pytest.raises(HeadlessTransitionError, match="complete permanent deck"):
        draw_one_retained_preblind_card(run)

    wrong_phase = _retained_preblind_run()
    wrong_phase.public.phase = "DRAW_TO_HAND"
    with pytest.raises(HeadlessTransitionError, match="BLIND_SELECT"):
        draw_one_retained_preblind_card(wrong_phase)


def test_ethereal_hand_draw_and_return_use_retained_physical_order():
    run = _retained_preblind_run()
    run.public.hand_size = 3
    rng = run.rng_snapshot()
    remainder = [_identity(card) for card in run.draw_pile[:-3]]

    opened = draw_retained_spectral_pack_hand(run)

    hand = [_identity(card) for card in opened.public.hand]
    assert set(hand) == {_identity(card) for card in run.draw_pile[-3:]}
    assert hand == [("Q", "Hearts"), ("10", "Hearts"), ("2", "Spades")]
    assert [_identity(card) for card in opened.draw_pile] == remainder
    assert all(not card.face_down and card.facing_observed for card in opened.public.hand)
    assert not run.public.hand
    opened.public.phase = "SPECTRAL_PACK"
    opened.pack_return_phase = "BLIND_SELECT"

    closed = return_retained_spectral_pack_hand(opened)

    assert [_identity(card) for card in closed.draw_pile] == [*reversed(hand), *remainder]
    assert all(card.face_down for card in closed.draw_pile[:3])
    assert not closed.public.hand
    assert len(opened.public.hand) == 3
    assert closed.rng_snapshot() == rng


def test_ethereal_hand_draw_requires_retained_deck():
    run = _retained_preblind_run()
    run.draw_pile.clear()
    with pytest.raises(HeadlessTransitionError, match="physical deck is unavailable"):
        draw_retained_spectral_pack_hand(run)


def test_ethereal_draw_caps_at_remaining_deck_and_return_rejects_lost_card():
    run = _retained_preblind_run()
    run.public.hand_size = len(run.draw_pile) + 1
    opened = draw_retained_spectral_pack_hand(run)
    assert len(opened.public.hand) == len(run.draw_pile)
    assert not opened.draw_pile
    opened.public.phase = "SPECTRAL_PACK"
    opened.pack_return_phase = "BLIND_SELECT"
    opened.public.hand.pop()

    with pytest.raises(HeadlessTransitionError, match="must partition the owned cards"):
        return_retained_spectral_pack_hand(opened)
