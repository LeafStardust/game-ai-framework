"""Exact private card-zone movement around Balatro round/blind boundaries.

This module owns only mechanical card movement needed to retain the physical
``G.deck.cards`` order across cash-out/shop/blind-select and consume that order
when a source mechanic draws before the next normal shuffle. It deliberately
does not own end-of-round card/Joker effects, economy, Boss defeat, or shop
entry. Higher-level transitions must compose these primitives in source order.

Pinned vanilla movement semantics:

* ``draw_from_hand_to_discard`` repeatedly draws from a hand CardArea; with no
  explicit card, ``CardArea:remove_card`` removes index 1, and destination
  ``emplace`` appends. The visible hand order is therefore appended to the
  discard tail unchanged.
* ``draw_from_discard_to_deck`` repeatedly draws from a discard CardArea; with no
  explicit card, ``remove_card`` removes the *last* discard card and deck
  ``emplace`` prepends. The complete discard area therefore precedes the
  remaining deck in its original discard order.
* ``draw_from_deck_to_hand(1)`` removes the physical deck tail. This matters for
  Chicot disabling The Manacle because that draw occurs before the later
  ``G.deck:shuffle("nr" .. ante)`` event.

The retained physical order is otherwise normally irrelevant because the next
``CardArea:shuffle`` re-sorts by ``sort_id`` before consuming shuffle RNG.
"""

from __future__ import annotations

from collections.abc import Iterable

from games.balatro.card import BalatroCard
from games.balatro.env.deal import (
    _can_infer_base_original_suit_nominals,
    _hand_sort_key,
    _mark_drawn_card_face_up,
    _public_card_sort_key,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_MAX_SELECTED_CARDS = 5


def _same_objects(left: list[BalatroCard], right: list[BalatroCard]) -> bool:
    return len(left) == len(right) and {id(card) for card in left} == {
        id(card) for card in right
    }


def normalize_visible_card_indices(
    card_indices: Iterable[int],
    *,
    hand_size: int,
) -> tuple[int, ...]:
    """Return distinct zero-based visible positions in vanilla hand-area order."""
    try:
        values = tuple(card_indices)
    except TypeError as exc:
        raise HeadlessTransitionError("tactical action requires card indices") from exc

    if not 1 <= len(values) <= _MAX_SELECTED_CARDS:
        raise HeadlessTransitionError("tactical action requires 1 to 5 selected cards")
    if any(isinstance(index, bool) or not isinstance(index, int) for index in values):
        raise HeadlessTransitionError("tactical action indices must be exact integers")
    if len(set(values)) != len(values):
        raise HeadlessTransitionError("tactical action indices must be distinct")
    if any(index < 0 or index >= hand_size for index in values):
        raise HeadlessTransitionError("tactical action index is outside the visible hand")

    # Vanilla resolves highlighted cards in current hand-area order, independent
    # of the order in which the controller highlighted them.
    return tuple(sorted(values))


def require_exact_selecting_hand_zones(
    run: HeadlessRunState, *, hook: bool = False,
) -> None:
    """Prove one exact SELECTING_HAND partition before tactical movement."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase != "SELECTING_HAND":
        raise HeadlessTransitionError("tactical transition requires SELECTING_HAND phase")

    order = run.require_playing_card_order()
    if not _same_objects(run.draw_pile, state.deck):
        raise HeadlessTransitionError(
            "tactical transition requires authoritative private/public draw zones"
        )
    if len(run.discard_pile) != len(state.discard_pile) or any(
        private is not public
        for private, public in zip(run.discard_pile, state.discard_pile, strict=True)
    ):
        raise HeadlessTransitionError(
            "tactical transition requires authoritative private/public discard order"
        )
    # The Hook can discard after the played cards have left the hand.
    if run.played_pile and not (hook and state.boss_name == "The Hook"):
        raise HeadlessTransitionError("tactical transition requires an empty played pile")

    zones = [*run.draw_pile, *run.discard_pile, *state.hand, *run.played_pile]
    if len({id(card) for card in zones}) != len(zones):
        raise HeadlessTransitionError("tactical transition card zones contain duplicate objects")
    if not _same_objects(zones, order):
        raise HeadlessTransitionError(
            "tactical transition card zones do not exactly partition permanent playing cards"
        )


def has_exhausted_cards(run: HeadlessRunState) -> bool:
    """An empty hand ends a blind only with no physical draw or play cards."""
    if run.public.hand or run.public.deck or run.draw_pile or run.played_pile:
        return False
    _require_exact_round_end_partition(run)
    return True


def _require_exact_round_end_partition(run: HeadlessRunState) -> None:
    state = run.public
    # Once the current deck is only the still-drawable subset, permanent-card
    # truth must come from owned_deck. Never fall back to the partial public deck.
    if state.owned_deck is None:
        raise HeadlessTransitionError(
            "round-end repopulation requires authoritative owned_deck"
        )
    order = run.require_playing_card_order()

    if run.played_pile:
        raise HeadlessTransitionError(
            "round-end repopulation requires all played cards already returned to discard"
        )
    if not _same_objects(run.draw_pile, state.deck):
        raise HeadlessTransitionError(
            "round-end private draw pile and public deck disagree"
        )
    if len(run.discard_pile) != len(state.discard_pile) or any(
        left is not right
        for left, right in zip(run.discard_pile, state.discard_pile, strict=True)
    ):
        raise HeadlessTransitionError(
            "round-end private/public discard order is not authoritative"
        )

    zones = [*run.draw_pile, *run.discard_pile, *state.hand]
    if len({id(card) for card in zones}) != len(zones):
        raise HeadlessTransitionError("round-end card zones contain duplicate objects")
    if not _same_objects(zones, order):
        raise HeadlessTransitionError(
            "round-end card zones do not exactly partition permanent playing cards"
        )


def repopulate_round_end_deck(run: HeadlessRunState) -> HeadlessRunState:
    """Move remaining hand/discard cards back to the physical deck exactly.

    The input phase is intentionally not rewritten here: this is a low-level
    source-order primitive that higher-level round completion will compose with
    reward/economy/shop state. RNG is untouched.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    _require_exact_round_end_partition(run)

    next_run = run.copy()
    next_state = next_run.public

    # draw_from_hand_to_discard: pop hand index 1 repeatedly, append to discard.
    # Since that preserves the current visible hand sequence, it is equivalent
    # to appending the whole current list in order.
    next_run.discard_pile.extend(next_state.hand)
    next_state.discard_pile.extend(next_state.hand)
    next_state.hand = []

    # Pop the discard tail and prepend each card to the deck. Together
    # those operations preserve the discard sequence ahead of the remainder.
    next_run.draw_pile[:0] = next_run.discard_pile
    next_run.discard_pile.clear()
    next_state.discard_pile.clear()

    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    next_state.hand_size -= next_state.temporary_tag_hand_size
    next_state.temporary_tag_hand_size = 0
    return next_run


def require_full_retained_preblind_deck(run: HeadlessRunState) -> None:
    """Prove that BLIND_SELECT retains all permanent cards in physical deck order."""
    state = run.public
    if state.owned_deck is None:
        raise HeadlessTransitionError(
            "retained pre-blind deck requires authoritative owned_deck"
        )
    if state.hand or state.discard_pile or run.discard_pile or run.played_pile:
        raise HeadlessTransitionError(
            "retained pre-blind deck requires empty hand/discard/play zones"
        )
    if not run.draw_pile:
        raise HeadlessTransitionError("retained pre-blind physical deck is unavailable")
    if not _same_objects(run.draw_pile, state.deck):
        raise HeadlessTransitionError(
            "retained pre-blind physical/public deck composition disagrees"
        )
    order = run.require_playing_card_order()
    if not _same_objects(run.draw_pile, order):
        raise HeadlessTransitionError(
            "retained pre-blind deck is not the complete permanent deck"
        )


def emplace_standard_card(run: HeadlessRunState, card: BalatroCard) -> None:
    """CardArea:emplace prepends a new card to a retained physical deck."""
    if run.draw_pile:
        run.draw_pile.insert(0, card)
        run.public.deck = sorted(run.draw_pile, key=_public_card_sort_key)
    else:
        # Before the first shuffle only the permanent deck is available.
        run.public.deck.append(card)


def draw_one_retained_preblind_card(run: HeadlessRunState) -> HeadlessRunState:
    """Draw the retained physical deck tail before the normal round-start shuffle.

    This is the exact card-movement primitive needed by vanilla Manacle
    ``Blind:disable`` at Chicot timing.  It intentionally consumes no RNG and
    never reconstructs physical order from the canonical public ``deck``.

    The caller owns hand-size restoration and later ``nr{ante}`` shuffle/deal.
    This primitive owns only one tail removal, one hand emplacement, and public
    deck canonicalization.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if run.public.phase != "BLIND_SELECT":
        raise HeadlessTransitionError(
            "retained pre-blind draw requires BLIND_SELECT phase"
        )
    if run.public.hand_size <= 0:
        raise HeadlessTransitionError(
            "retained pre-blind draw requires positive hand capacity"
        )
    require_full_retained_preblind_deck(run)

    next_run = run.copy()
    next_state = next_run.public
    card = next_run.draw_pile.pop()
    next_state.hand.append(card)
    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    return next_run


def draw_retained_spectral_pack_hand(run: HeadlessRunState) -> HeadlessRunState:
    """Draw and sort a temporary hand before entering a card-targeting pack."""
    state = run.public
    if state.phase not in {"BLIND_SELECT", "SHOP"}:
        raise HeadlessTransitionError("Temporary pack hand draw requires BLIND_SELECT or SHOP phase")
    if state.deck_name != "RED" or state.stake_name != "WHITE":
        raise HeadlessTransitionError("Ethereal hand draw requires Red Deck / White Stake")
    if type(state.hand_size) is not int or state.hand_size < 0:
        raise HeadlessTransitionError("Ethereal hand draw requires exact hand capacity")
    require_full_retained_preblind_deck(run)

    next_run = run.copy()
    next_state = next_run.public
    order = next_run.require_playing_card_order()
    pristine = _can_infer_base_original_suit_nominals(
        order, removed_original_cards=next_run.removed_original_cards
    )
    creation_index = {id(card): index for index, card in enumerate(order)}
    count = min(len(next_run.draw_pile), next_state.hand_size)
    for _ in range(count):
        card = next_run.draw_pile.pop()
        _mark_drawn_card_face_up(next_run, card)
        next_state.hand.append(card)
    next_state.hand.sort(
        key=lambda card: _hand_sort_key(
            card, pristine=pristine, creation_index=creation_index,
        ),
        reverse=True,
    )
    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    return next_run


def require_retained_spectral_pack_zones(run: HeadlessRunState) -> None:
    """Verify that the temporary hand and draw pile own every permanent card."""
    state = run.public
    if state.phase not in {"SPECTRAL_PACK", "TAROT_PACK"} or run.pack_return_phase not in {"BLIND_SELECT", "SHOP"}:
        raise HeadlessTransitionError("Temporary hand zones require a Spectral or Tarot Pack")
    if state.discard_pile or run.discard_pile or run.played_pile:
        raise HeadlessTransitionError("Ethereal hand zones require empty discard/play zones")
    order = run.require_playing_card_order()
    if (
        state.owned_deck is None or not _same_objects(state.owned_deck, order)
        or not _same_objects(run.draw_pile, state.deck)
        or not _same_objects([*state.hand, *run.draw_pile], order)
    ):
        raise HeadlessTransitionError("Ethereal hand and deck must partition the owned cards")


def return_retained_spectral_pack_hand(run: HeadlessRunState) -> HeadlessRunState:
    """Return the visible hand left to right to the front of the physical deck."""
    require_retained_spectral_pack_zones(run)
    next_run = run.copy()
    next_state = next_run.public
    for card in next_state.hand:
        card.face_down = True
        card.facing_observed = True
    next_run.draw_pile[:0] = reversed(next_state.hand)
    next_state.hand.clear()
    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    return next_run
