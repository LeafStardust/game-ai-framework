"""Permanent removal of authoritative playing cards."""

from games.balatro.card import BalatroCard
from games.balatro.card_destruction import apply_destroyed_card_effects
from games.balatro.env.boss_debuffs import require_pillar_history_debuff_state
from games.balatro.env.card_order import (
    permanent_bonus_is_exact,
    BASE_DECK_CARD_COUNT,
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
    surviving_base_identities,
)
from games.balatro.env.deal import _can_infer_base_original_suit_nominals, retain_original_suit_nominals
from games.balatro.env.round_zones import require_exact_selecting_hand_zones, require_retained_spectral_pack_zones
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


def remove_played_six(run: HeadlessRunState, source: BalatroCard) -> None:
    """Remove the authoritative played object from the caller's isolated branch."""
    state = run.public
    order = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(order):
        raise HeadlessTransitionError("played-six removal requires exact retained deck order")
    position = next((index for index, card in enumerate(order) if card is source), None)
    if (
        state.phase != "SELECTING_HAND"
        or state.owned_deck is None
        or position is None
        or len(run.played_pile) != 1
        or run.played_pile[0] is not source
        or source.rank != "6"
        or source.enhancement not in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
        or source.edition not in EXACT_PLAYING_CARD_EDITIONS
        or source.seal not in EXACT_PLAYING_CARD_SEALS
        or not permanent_bonus_is_exact(source)
        or source.forced_selection
        or source.face_down
        or source.played_this_ante is not True
        or source.played_this_ante_observed is not True
        or any(
            card is source
            for zone in (state.hand, state.deck, state.discard_pile, run.draw_pile, run.discard_pile)
            for card in zone
        )
    ):
        raise HeadlessTransitionError("removal requires its exact sole played six")

    _remove_played_card(run, source, position)


def remove_played_glass(run: HeadlessRunState, source: BalatroCard) -> None:
    """Remove the exact Glass object and retain any removed original identity."""
    order = run.require_playing_card_order()
    position = next((index for index, card in enumerate(order) if card is source), -1)
    if (
        position < 0
        or not run.has_bounded_base_copy_order(order)
        or source.enhancement != "Glass"
        or not any(card is source for card in run.played_pile)
    ):
        raise HeadlessTransitionError("Glass removal requires an exact played Glass card")
    _remove_played_card(run, source, position)


def _original_identity(run: HeadlessRunState, card: BalatroCard, position: int) -> tuple[str, str]:
    if run.original_card_changes:
        return surviving_base_identities(run.removed_original_cards)[position]
    return card.rank, card.suit


def _record_original_removals(run: HeadlessRunState, identities: tuple[tuple[str, str], ...]) -> None:
    run.removed_original_cards = tuple(sorted((*run.removed_original_cards, *identities)))
    run.original_card_changes = tuple(
        change for change in run.original_card_changes if change[0] not in identities
    )


def _remove_played_card(run: HeadlessRunState, source: BalatroCard, position: int) -> None:
    state = run.public
    snapshot = run.pillar_debuff_snapshot
    active_pillar = state.boss_name == "The Pillar" and not getattr(state.blind, "disabled", False)
    if active_pillar:
        if snapshot is None:
            raise HeadlessTransitionError("played-card removal requires retained active Pillar debuffs")
        require_pillar_history_debuff_state(run)
    elif snapshot is not None:
        raise HeadlessTransitionError("played-card removal found stale Pillar debuff authority")

    base_count = BASE_DECK_CARD_COUNT - len(run.removed_original_cards)
    if position < base_count:
        _record_original_removals(run, (_original_identity(run, source, position),))
    if snapshot is not None:
        predeal, created = snapshot
        if position < len(predeal):
            predeal = predeal[:position] + predeal[position + 1:]
        else:
            offset = position - len(predeal)
            created = created[:offset] + created[offset + 1:]
        run.pillar_debuff_snapshot = (predeal, created)

    if run.playing_card_order is not state.owned_deck:
        del run.playing_card_order[position]
    state.owned_deck[:] = [card for card in state.owned_deck if card is not source]
    run.played_pile[:] = [card for card in run.played_pile if card is not source]
    apply_destroyed_card_effects(state, [source])


def remove_retained_hand_cards(
    run: HeadlessRunState, cards: list[BalatroCard], *, spectral: bool,
    track_original_removals: bool = False, hook: bool = False,
) -> None:
    """Remove selected hand identities from an isolated pack or tactical run."""
    state = run.public
    if state.phase == "SELECTING_HAND":
        require_exact_selecting_hand_zones(run, hook=hook)
    else:
        require_retained_spectral_pack_zones(run)
    removed = {id(card) for card in cards}
    if (
        state.owned_deck is None or not removed or len(removed) != len(cards)
        or not removed <= {id(card) for card in state.hand}
    ):
        raise HeadlessTransitionError("destruction requires distinct authoritative hand cards and an owned deck")
    order = run.require_playing_card_order()
    # Omen Globe offers Spectrals in Arcana. A held Tarot can also be
    # used in a Spectral pack. The effect determines the timing.
    if spectral:
        track_original_removals = run.has_bounded_base_copy_order(order)
    if run.original_card_changes and not track_original_removals:
        raise HeadlessTransitionError("hand destruction requires tracked original-card changes")
    if track_original_removals and not run.has_bounded_base_copy_order(order):
        raise HeadlessTransitionError("tracked hand destruction requires exact retained deck order")
    snapshot = run.pillar_debuff_snapshot
    if snapshot is not None:
        require_pillar_history_debuff_state(run)
        predeal, created = snapshot
        keep = [id(card) not in removed for card in order]
        run.pillar_debuff_snapshot = (
            tuple(debuffed for debuffed, stays in zip(predeal, keep[:len(predeal)], strict=True) if stays),
            tuple(debuffed for debuffed, stays in zip(created, keep[len(predeal):], strict=True) if stays),
        )
    removed_originals = tuple(
        _original_identity(run, card, index)
        for index, card in enumerate(order[:BASE_DECK_CARD_COUNT - len(run.removed_original_cards)])
        if id(card) in removed
    )
    # Spectrals can append newly created cards with explicit suit nominals.
    # Preserve every survivor's tiebreak before changing the original prefix.
    if spectral or not track_original_removals or not _can_infer_base_original_suit_nominals(
        order, removed_original_cards=run.removed_original_cards,
    ):
        retain_original_suit_nominals(order, run.removed_original_cards)
    survivors = [card for card in order if id(card) not in removed]
    if state.shop_playing_cards:
        from dataclasses import replace

        state.shop_playing_cards = [
            replace(item, created_after=sum(id(card) not in removed for card in order[:item.created_after]))
            if item.created_after is not None else item
            for item in state.shop_playing_cards
        ]
    run.playing_card_order[:] = survivors
    if run.wheel_flipped:
        run.wheel_flipped[:] = [card for card in run.wheel_flipped if id(card) not in removed]
    state.owned_deck[:] = [card for card in state.owned_deck if id(card) not in removed]
    state.hand[:] = [card for card in state.hand if id(card) not in removed]
    apply_destroyed_card_effects(state, cards, spectral=spectral)
    if track_original_removals:
        _record_original_removals(run, removed_originals)
    elif removed_originals:
        run.removed_original_cards = ()
