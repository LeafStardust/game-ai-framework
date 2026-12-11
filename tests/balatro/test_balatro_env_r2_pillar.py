import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import (
    prepare_supported_pillar_start,
    start_supported_pillar,
)
from games.balatro.env.boss_debuffs import clear_pillar_history_debuff
from dataclasses import replace
from games.balatro.env.card_order import has_bounded_base_copy_order
from games.balatro.env.card_removal import remove_played_six
from games.balatro.env.dna_copy import append_dna_copy
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run(seed: str = "PILLAR") -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 3
    state.round = 6
    state.blind = Blind(BlindType.BOSS, requirement=8000)
    state.boss_name = "The Pillar"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed=seed)
    for card in run.require_playing_card_order():
        card.played_this_ante_observed = True
        card.played_this_ante = False
    return run


def _identity(card):
    return card.rank, card.suit


def test_env_r2_pillar_predeal_debuffs_exact_played_this_ante_cards():
    run = _run()
    marked = run.require_playing_card_order()[::9]
    marked_ids = {_identity(card) for card in marked}
    for card in marked:
        card.played_this_ante = True

    result = prepare_supported_pillar_start(run)

    assert result.public.phase == "DRAW_TO_HAND"
    assert result.public.round == 7
    assert result.public.hands_remaining == 4
    assert result.public.discards_remaining == 3
    assert {
        _identity(card)
        for card in result.require_playing_card_order()
        if card.debuffed
    } == marked_ids
    assert all(card.played_this_ante_observed for card in result.require_playing_card_order())
    assert {
        _identity(card)
        for card in result.require_playing_card_order()
        if card.played_this_ante
    } == marked_ids


def test_env_r2_pillar_start_preserves_history_debuffs_through_shuffle_and_deal():
    run = _run()
    marked = run.require_playing_card_order()[0]
    marked_id = _identity(marked)
    marked.played_this_ante = True

    result = start_supported_pillar(run)

    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == result.public.hand_size
    visible_cards = list(result.public.hand) + list(result.public.deck)
    matches = [card for card in visible_cards if _identity(card) == marked_id]
    assert len(matches) == 1
    assert matches[0].debuffed is True
    assert matches[0].played_this_ante is True
    assert matches[0].played_this_ante_observed is True


def test_env_r2_pillar_start_isolates_source_state_and_rng():
    run = _run()
    run.require_playing_card_order()[0].played_this_ante = True
    before_rng = run.rng_snapshot()

    result = start_supported_pillar(run)

    assert result is not run
    assert run.public.phase == "BLIND_SELECT"
    assert run.public.round == 6
    assert not any(card.debuffed for card in run.require_playing_card_order())
    assert run.rng_snapshot() == before_rng
    assert result.rng_snapshot() != before_rng


def test_env_r2_pillar_missing_history_on_any_permanent_card_fails_closed():
    run = _run()
    run.require_playing_card_order()[-1].played_this_ante_observed = False

    with pytest.raises(
        HeadlessTransitionError,
        match="authoritative played-this-ante state",
    ):
        prepare_supported_pillar_start(run)


def test_env_r2_pillar_false_history_produces_no_debuffs():
    result = prepare_supported_pillar_start(_run())

    assert not any(card.debuffed for card in result.require_playing_card_order())


def test_env_r2_pillar_wrong_boss_fails_closed():
    run = _run()
    run.public.boss_name = "The Plant"

    with pytest.raises(HeadlessTransitionError, match="requires The Pillar"):
        prepare_supported_pillar_start(run)


def test_env_r2_pillar_cleanup_clears_transient_debuff_but_retains_history():
    run = _run()
    marked = run.require_playing_card_order()[::11]
    marked_ids = {_identity(card) for card in marked}
    for card in marked:
        card.played_this_ante = True

    prepared = prepare_supported_pillar_start(run)
    cleaned = clear_pillar_history_debuff(prepared)

    assert not any(card.debuffed for card in cleaned.require_playing_card_order())
    assert {
        _identity(card)
        for card in cleaned.require_playing_card_order()
        if card.played_this_ante
    } == marked_ids
    assert all(
        card.played_this_ante_observed
        for card in cleaned.require_playing_card_order()
    )


def test_env_r2_pillar_cleanup_rejects_unowned_debuff_pattern():
    run = _run()
    cards = run.require_playing_card_order()
    cards[0].played_this_ante = True
    prepared = prepare_supported_pillar_start(run)
    prepared.require_playing_card_order()[1].debuffed = True

    with pytest.raises(HeadlessTransitionError, match="outside owned Ante history"):
        clear_pillar_history_debuff(prepared)


def test_env_r2_pillar_cleanup_accepts_newly_played_clean_discard_history():
    prepared = start_supported_pillar(_run(seed="PILLAR-CLEAN-DISCARD"))
    played = prepared.public.hand.pop(0)
    played.played_this_ante = True
    prepared.discard_pile.append(played)
    prepared.public.discard_pile.append(played)

    cleaned = clear_pillar_history_debuff(prepared)

    assert all(not card.debuffed for card in cleaned.require_playing_card_order())
    matching = [
        card
        for card in cleaned.require_playing_card_order()
        if _identity(card) == _identity(played)
    ]
    assert len(matching) == 1
    assert matching[0].played_this_ante is True


@pytest.mark.parametrize("debuffed", [False, True])
def test_env_r2_pillar_dna_copy_preserves_inherited_debuff_and_new_identity(debuffed):
    run = _run(seed="PILLAR-COPY")
    if debuffed:
        for card in run.require_playing_card_order():
            card.played_this_ante = True
    dealt = start_supported_pillar(run)
    source = dealt.public.hand.pop(0)
    source.played_this_ante = True
    source.enhancement = "Gold"
    dealt.played_pile.append(source)
    rng = dealt.rng_snapshot()

    copied = append_dna_copy(dealt, source)

    assert copied is not source
    assert (copied.rank, copied.suit, copied.enhancement) == (source.rank, source.suit, "Gold")
    assert copied.played_this_ante and copied.played_this_ante_observed
    assert copied.debuffed is debuffed
    assert copied is dealt.public.hand[-1] is dealt.public.owned_deck[-1]
    assert copied is dealt.require_playing_card_order()[-1]
    assert dealt.rng_snapshot() == rng

    restored = HeadlessRunState.restore(dealt.serialize())
    assert restored.pillar_debuff_snapshot[1] == (debuffed,)
    assert restored.public.hand[-1] is restored.require_playing_card_order()[-1]
    cleared = clear_pillar_history_debuff(restored)
    assert cleared.pillar_debuff_snapshot is None
    assert cleared.public.hand[-1].played_this_ante is True
    assert cleared.public.hand[-1].debuffed is False

    restored.public.hand[-1].debuffed = not debuffed
    with pytest.raises(HeadlessTransitionError, match="retained authority"):
        clear_pillar_history_debuff(restored)


def test_env_r2_pillar_predeal_applies_history_to_copies_from_earlier_rounds():
    run = _run()
    order = run.require_playing_card_order()
    copy = replace(order[0], played_this_ante=True)
    run.playing_card_order.append(copy)
    run.public.deck.append(copy)
    if run.public.owned_deck is not None:
        run.public.owned_deck.append(copy)

    dealt = start_supported_pillar(run)

    retained_copy = dealt.require_playing_card_order()[-1]
    assert retained_copy.debuffed
    assert len(dealt.public.owned_deck) == 53
    assert any(card is retained_copy for card in dealt.public.hand + dealt.draw_pile)
    assert dealt.pillar_debuff_snapshot[1] == ()


def test_env_r2_pillar_cleanup_rejects_clean_active_prior_history():
    prepared = start_supported_pillar(_run(seed="PILLAR-BAD-ACTIVE"))
    prepared.public.hand[0].played_this_ante = True

    with pytest.raises(
        HeadlessTransitionError,
        match="incomplete active history debuffs",
    ):
        clear_pillar_history_debuff(prepared)


@pytest.mark.parametrize("destroy_copy", [False, True])
def test_env_r2_pillar_remove_played_six_preserves_copy_and_surviving_debuffs(destroy_copy):
    run = _run()
    for card in run.require_playing_card_order()[::3]:
        card.played_this_ante = True
    dealt = start_supported_pillar(run)
    source = dealt.public.hand.pop(3)
    assert (source.rank, source.suit) == ("6", "Clubs")
    source.played_this_ante = True
    dealt.played_pile.append(source)
    copied = append_dna_copy(dealt, source)
    predeal, created = dealt.pillar_debuff_snapshot
    if destroy_copy:
        dealt.played_pile[0] = dealt.public.hand.pop()
        dealt.discard_pile.append(source)
        dealt.public.discard_pile.append(source)
    removed, retained = (copied, source) if destroy_copy else (source, copied)
    order = dealt.require_playing_card_order()
    position = next(i for i, card in enumerate(order) if card is removed)
    before_rng = dealt.rng_snapshot()

    remove_played_six(dealt, removed)

    survivors = dealt.require_playing_card_order()
    assert [(id(card), card.debuffed) for card in survivors] == [
        (id(card), card.debuffed) for card in order if card is not removed
    ]
    assert any(card is retained for card in survivors)
    assert dealt.rng_snapshot() == before_rng
    if destroy_copy:
        assert dealt.pillar_debuff_snapshot == (predeal, ())
        assert dealt.removed_original_cards == ()
    else:
        assert dealt.pillar_debuff_snapshot == (predeal[:position] + predeal[position + 1:], created)
        assert dealt.removed_original_cards == (("6", "Clubs"),)
        assert not has_bounded_base_copy_order(survivors)

    restored = HeadlessRunState.restore(dealt.serialize())
    assert restored.pillar_debuff_snapshot == dealt.pillar_debuff_snapshot
    cleared = clear_pillar_history_debuff(restored)
    assert len(cleared.require_playing_card_order()) == 52
    assert all(not card.debuffed for card in cleared.require_playing_card_order())


def test_env_r2_played_six_removal_rejects_wrong_physical_card():
    dealt = start_supported_pillar(_run())
    six = dealt.public.hand.pop(3)
    six.played_this_ante = True
    dealt.played_pile.append(six)
    before = dealt.serialize()

    with pytest.raises(HeadlessTransitionError, match="exact sole played six"):
        remove_played_six(dealt, replace(six))

    assert dealt.serialize() == before
