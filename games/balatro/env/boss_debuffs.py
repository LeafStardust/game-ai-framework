"""Exact transient playing-card debuffs for audited Boss families.

Vanilla ``Blind:set_blind`` walks every permanent playing card after Boss-specific
resource mutations and before Joker ``setting_blind`` effects.

Current exact base-deck families:

* Goad / Window / Head / Club: suit debuffs;
* The Plant: ``card:is_face(true)`` debuff, including Pareidolia making every
  playing card a face card;
* The Pillar: cards whose permanent ``ability.played_this_ante`` history is true.

These helpers accept the retained base survivors and bounded DNA copies.
Suit and rank changes remain outside the audited predicates.
"""

from __future__ import annotations

from games.balatro.hand_rules import card_is_face
from games.balatro.env.card_order import (
    permanent_bonus_is_exact,
    BASE_DECK_CARD_COUNT,
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
)
from games.balatro.hand_rules import card_matches_suit, hand_rules_for_state

from games.balatro.card import BalatroCard
from games.balatro.env.deal import require_original_suit_nominals_for_bounded_base
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.pareidolia import PareidoliaJoker
from games.balatro.state import BalatroState


_STATIC_SUIT_BOSS_TO_SUIT = {
    "The Goad": "Spades",
    "The Window": "Diamonds",
    "The Head": "Hearts",
    "The Club": "Clubs",
}
STATIC_SUIT_DEBUFF_BOSS_NAMES = frozenset(_STATIC_SUIT_BOSS_TO_SUIT)



def _require_exact_base_permanent_cards(
    run: HeadlessRunState,
    *,
    label: str,
    allow_stone: bool = False,
) -> list[BalatroCard]:
    state = run.public
    cards = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(cards):
        raise HeadlessTransitionError(
            f"{label} requires exact base permanent-card composition"
        )
    if any(
        card.live_id is not None
        or (
            card.enhancement not in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
            and not (allow_stone and card.is_stone)
        )
        or card.edition not in EXACT_PLAYING_CARD_EDITIONS
        or card.seal not in EXACT_PLAYING_CARD_SEALS
        or not permanent_bonus_is_exact(card)
        or card.forced_selection
        for card in cards
    ):
        raise HeadlessTransitionError(
            f"{label} does not yet own modified playing cards"
        )
    require_original_suit_nominals_for_bounded_base(cards, run.removed_original_cards)
    if any(card.debuffed for card in cards):
        raise HeadlessTransitionError(
            f"{label} requires clean pre-blind card debuff state"
        )

    # Before the initial deal the public deck must still be the complete physical
    # playing-card collection. Require object identity so we never mutate a
    # detached semantic copy while the shuffle consumes another card set.
    if len(state.deck) != len(cards) or {id(card) for card in state.deck} != {id(card) for card in cards}:
        raise HeadlessTransitionError(
            f"{label} requires complete authoritative pre-deal deck"
        )
    return cards


def _pareidolia_active(state: BalatroState) -> bool:
    """Mirror ``next(find_joker('Pareidolia'))`` for the owned Joker inventory.

    Vanilla's call does not request the ``non_debuff`` filter, so identity alone
    is enough here; a debuffed Pareidolia would still make ``Card:is_face(true)``
    return true.
    """
    return any(type(joker) is PareidoliaJoker for joker in state.jokers)


def refresh_changed_card_debuffs(state: BalatroState, cards: list[BalatroCard], *, run=None) -> None:
    """Recheck changed cards immediately, before the next scoring callback."""
    from games.balatro.blinds.blind import BlindType

    if getattr(state.blind, "type", None) is not BlindType.BOSS or state.blind.disabled:
        return
    if state.boss_name in STATIC_SUIT_DEBUFF_BOSS_NAMES:
        refresh_static_suit_boss_card_debuffs(state, cards)
    elif state.boss_name == "The Pillar":
        refresh_pillar_card_debuffs(cards, run=run)
    elif state.boss_name == "The Plant":
        refresh_plant_face_debuffs(state, cards)


def refresh_static_suit_boss_card_debuffs(
    state: BalatroState, cards: list[BalatroCard],
) -> None:
    """Refresh the suit Boss debuff on the given owned cards in place."""
    suit = _STATIC_SUIT_BOSS_TO_SUIT[state.boss_name]
    rules = hand_rules_for_state(state)
    for card in cards:
        card.debuffed = card_matches_suit(card, suit, rules, bypass_debuff=True)


def apply_static_suit_boss_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Apply exact pre-deal suit debuffs for Goad/Window/Head/Club."""
    if run.public.boss_name not in STATIC_SUIT_DEBUFF_BOSS_NAMES:
        raise HeadlessTransitionError("boss has no audited static suit debuff")
    _require_exact_base_permanent_cards(run, label="static suit Boss debuff", allow_stone=True)
    next_run = run.copy()
    refresh_static_suit_boss_card_debuffs(next_run.public, next_run.require_playing_card_order())
    return next_run


def require_static_suit_boss_debuff_state(run: HeadlessRunState) -> None:
    """Require the exact active Goad/Window/Head/Club suit-debuff pattern."""
    suit = _STATIC_SUIT_BOSS_TO_SUIT.get(run.public.boss_name)
    if suit is None:
        raise HeadlessTransitionError("boss has no audited static suit debuff")

    cards = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(cards):
        raise HeadlessTransitionError(
            "static suit Boss state requires exact base permanent-card set"
        )
    rules = hand_rules_for_state(run.public)
    if any(card.debuffed is not card_matches_suit(card, suit, rules, bypass_debuff=True) for card in cards):
        raise HeadlessTransitionError(
            "static suit Boss state has incomplete or unowned card debuffs"
        )


def clear_static_suit_boss_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Mirror disable/defeat clearing of this Boss-owned transient debuff."""
    require_static_suit_boss_debuff_state(run)

    next_run = run.copy()
    for card in next_run.require_playing_card_order():
        card.debuffed = False
    return next_run


def refresh_plant_face_debuffs(state: BalatroState, cards: list[BalatroCard]) -> None:
    """Refresh The Plant's face-card debuff on the given owned cards."""
    # Card:set_ability checks the new enhancement. Every Stone ID from
    # Card:get_id is negative, so none can be a face rank (11, 12, 13).
    # Pareidolia is independent of this test. No particular ID is needed.
    rules = {"all_cards_are_face": _pareidolia_active(state)}
    for card in cards:
        card.debuffed = card_is_face(card, rules)


def apply_plant_face_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Apply The Plant's exact ``card:is_face(true)`` debuff on the base deck."""
    if run.public.boss_name != "The Plant":
        raise HeadlessTransitionError("Plant debuff requires The Plant boss")
    _require_exact_base_permanent_cards(run, label="Plant face-card debuff", allow_stone=True)

    next_run = run.copy()
    refresh_plant_face_debuffs(next_run.public, next_run.require_playing_card_order())
    return next_run


def require_plant_face_debuff_state(run: HeadlessRunState) -> None:
    """Require the exact active Plant debuff pattern."""
    if run.public.boss_name != "The Plant":
        raise HeadlessTransitionError("Plant cleanup requires The Plant boss")

    cards = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(cards):
        raise HeadlessTransitionError(
            "Plant cleanup requires exact base permanent-card set"
        )
    rules = {"all_cards_are_face": _pareidolia_active(run.public)}
    expected = [card for card in cards if card_is_face(card, rules)]
    if any(not card.debuffed for card in expected):
        raise HeadlessTransitionError(
            "Plant cleanup requires active owned face-card debuffs"
        )
    if any(card.debuffed for card in cards if not card_is_face(card, rules)):
        raise HeadlessTransitionError(
            "Plant cleanup encountered unowned card debuff"
        )

def clear_plant_face_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Mirror Plant disable/defeat clearing on the exact owned base-card set."""
    require_plant_face_debuff_state(run)

    next_run = run.copy()
    for card in next_run.require_playing_card_order():
        card.debuffed = False
    return next_run


def refresh_pillar_card_debuffs(
    cards: list[BalatroCard], *, run: HeadlessRunState | None = None,
) -> None:
    """Apply The Pillar's current history predicate to the affected cards."""
    for card in cards:
        card.debuffed = card.played_this_ante
    if run is not None:
        predeal, created = run.pillar_debuff_snapshot
        affected = {id(card) for card in cards}
        updated = tuple(
            card.debuffed if id(card) in affected else prior
            for card, prior in zip(run.require_playing_card_order(), predeal + created, strict=True)
        )
        run.pillar_debuff_snapshot = (updated[:len(predeal)], updated[len(predeal):])


def apply_pillar_history_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Apply The Pillar's exact ``played_this_ante`` pre-deal card debuff.

    Vanilla's predicate is simply ``card.ability.played_this_ante``.  A missing
    value is authoritative false only when the permanent card's ability table was
    actually observed (or the simulator itself has owned that card's history).
    Therefore every permanent card must carry ``played_this_ante_observed`` before
    this Boss can be simulated exactly.
    """
    if run.public.boss_name != "The Pillar":
        raise HeadlessTransitionError("Pillar debuff requires The Pillar boss")
    cards = _require_exact_base_permanent_cards(
        run, label="Pillar history debuff", allow_stone=True
    )
    if any(not card.played_this_ante_observed for card in cards):
        raise HeadlessTransitionError(
            "Pillar history debuff requires authoritative played-this-ante state"
        )

    next_run = run.copy()
    ordered = next_run.require_playing_card_order()
    refresh_pillar_card_debuffs(ordered)
    next_run.pillar_debuff_snapshot = (tuple(card.debuffed for card in ordered), ())
    return next_run


def require_pillar_history_debuff_state(run: HeadlessRunState) -> None:
    """Validate The Pillar's exact active and already-played debuff pattern."""
    if run.public.boss_name != "The Pillar":
        raise HeadlessTransitionError("Pillar debuff state requires The Pillar boss")
    cards = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(cards) or any(
        not card.played_this_ante_observed for card in cards
    ):
        raise HeadlessTransitionError(
            "Pillar debuff state requires authoritative played-this-ante history"
        )
    if any(card.debuffed and not card.played_this_ante for card in cards):
        raise HeadlessTransitionError(
            "Pillar debuff state encountered a debuff outside owned Ante history"
        )

    snapshot = run.pillar_debuff_snapshot
    predeal_count = len(cards)
    if snapshot is None:
        if len(cards) != BASE_DECK_CARD_COUNT or run.removed_original_cards:
            raise HeadlessTransitionError("modified Pillar deck requires retained debuff authority")
    else:
        predeal, created = snapshot
        predeal_count = len(predeal)
        base_survivors = BASE_DECK_CARD_COUNT - len(run.removed_original_cards)
        if predeal_count < base_survivors or len(predeal) + len(created) != len(cards):
            raise HeadlessTransitionError("retained Pillar debuffs do not cover the owned cards")
        if any(card.debuffed is not expected for card, expected in zip(cards, predeal + created)):
            raise HeadlessTransitionError("Pillar debuff state drifted from retained authority")

    # Cards played during The Pillar gain permanent history after the pre-deal
    # debuff pass, but are not retroactively debuffed and have moved to discard.
    active_ids = {id(card) for card in (*run.public.hand, *run.draw_pile)}
    if any(
        id(card) in active_ids and card.played_this_ante and not card.debuffed
        for card in cards[:predeal_count]
    ):
        raise HeadlessTransitionError(
            "Pillar debuff state encountered incomplete active history debuffs"
        )


def clear_pillar_history_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Clear only the transient debuffs proven to belong to The Pillar.

    Permanent ``played_this_ante`` history is intentionally retained here. Vanilla
    clears that history only at the Ante transition after defeating the Boss, not
    when the Blind's transient debuff state is disabled.
    """
    if run.public.boss_name != "The Pillar":
        raise HeadlessTransitionError("Pillar cleanup requires The Pillar boss")
    require_pillar_history_debuff_state(run)

    next_run = run.copy()
    for card in next_run.require_playing_card_order():
        card.debuffed = False
    next_run.pillar_debuff_snapshot = None
    return next_run
