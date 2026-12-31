"""Exact R2 round-start shuffle/deal primitives.

This module deliberately does **not** expose ``SELECT_BLIND``. It owns the
source-order slice beginning once lifecycle setup has entered ``DRAW_TO_HAND``
with every permanent playing card back in the deck.

The generalized boundary remains deliberately strict. Modified decks are
supported only when the simulator can prove that the current complete deck and
its authoritative permanent owned deck are the same card objects, retained
creation order is exact, and every card carries Balatro's original-suit nominal
needed by ``Card:get_nominal()``. A structurally untouched base 52-card deck may
also carry transient blind debuff flags: those do not alter rank/suit history, so
its original suit remains provably equal to its current suit. Anything less
fails closed before RNG advances.
"""

from __future__ import annotations

from games.balatro.blinds.blind import BlindType
from games.balatro.jokers.certificate import CertificateJoker
from games.balatro.card import BalatroCard
from games.balatro.env.card_order import (
    permanent_bonus_is_exact,
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
    MAX_DNA_DECK_CARDS,
    VANILLA_BASE_CREATION_ORDER,
    seal_from_roll,
    has_bounded_base_copy_order,
    surviving_base_identities,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_RANK_NOMINAL = {
    "2": 2.0,
    "3": 3.0,
    "4": 4.0,
    "5": 5.0,
    "6": 6.0,
    "7": 7.0,
    "8": 8.0,
    "9": 9.0,
    "10": 10.0,
    "J": 10.0,
    "Q": 10.0,
    "K": 10.0,
    "A": 11.0,
}

_FACE_NOMINAL = {
    "J": 0.1,
    "Q": 0.2,
    "K": 0.3,
    "A": 0.4,
}

_SUIT_NOMINAL = {
    "Diamonds": 0.01,
    "Clubs": 0.02,
    "Hearts": 0.03,
    "Spades": 0.04,
}

_ORIGINAL_SUIT_NOMINAL = frozenset({0.001, 0.002, 0.003, 0.004})

def _can_infer_base_original_suit_nominals(
    cards: list[BalatroCard],
    *,
    allow_modifiers: bool = True,
    removed_original_cards: tuple[tuple[str, str], ...] = (),
) -> bool:
    """Prove original-suit nominals from the exact base identities.

    Admitted modifiers and blind debuffs preserve base identities and
    original suits. A pristine check excludes all modifiers.
    """
    if (
        not has_bounded_base_copy_order(cards, removed_original_cards)
        or (not allow_modifiers and (len(cards) != 52 or removed_original_cards))
    ):
        return False
    return all(
        (
            card.enhancement is None
            or (
                allow_modifiers
                # Stone hides rank and suit for scoring while retaining both
                # base values for vanilla nominal ordering.
                and (card.is_stone or card.enhancement in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS)
            )
        )
        and (card.edition is None or (allow_modifiers and card.edition in EXACT_PLAYING_CARD_EDITIONS))
        and (card.seal is None or (allow_modifiers and card.seal in EXACT_PLAYING_CARD_SEALS))
        and permanent_bonus_is_exact(card) and (allow_modifiers or not card.permanent_bonus)
        and not card.forced_selection
        and card.original_suit_nominal is None
        for card in cards
    )


def _is_provably_pristine_base_order(cards: list[BalatroCard]) -> bool:
    return _can_infer_base_original_suit_nominals(cards, allow_modifiers=False) and all(
        not card.debuffed for card in cards
    )


def _card_original_suit_nominal(card: BalatroCard, *, pristine: bool) -> float:
    if pristine:
        try:
            return _SUIT_NOMINAL[card.suit] / 10.0
        except KeyError as exc:
            raise HeadlessTransitionError("card has no exact vanilla original suit") from exc

    value = card.original_suit_nominal
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or float(value) not in _ORIGINAL_SUIT_NOMINAL
    ):
        raise HeadlessTransitionError(
            "modified round-start deal requires exact original-suit nominal"
        )
    return float(value)


def retain_original_suit_nominals(
    order: list[BalatroCard], removed_original_cards: tuple[tuple[str, str], ...],
) -> None:
    """Retain exact original suits before a permanent deck composition change."""
    infer = _can_infer_base_original_suit_nominals(
        order, removed_original_cards=removed_original_cards,
    )
    nominals = [_card_original_suit_nominal(card, pristine=infer) for card in order]
    for card, nominal in zip(order, nominals, strict=True):
        card.original_suit_nominal = nominal


def require_original_suit_nominals_for_bounded_base(
    order: list[BalatroCard], removed_original_cards: tuple[tuple[str, str], ...],
) -> None:
    """Check inferred or fully retained original suits for a proven base order."""
    if _can_infer_base_original_suit_nominals(order, removed_original_cards=removed_original_cards):
        return
    originals = surviving_base_identities(removed_original_cards)
    for index, card in enumerate(order):
        original = _card_original_suit_nominal(card, pristine=False)
        if index < len(originals) and original != _SUIT_NOMINAL[originals[index][1]] / 10.0:
            raise HeadlessTransitionError("retained original suit disagrees with the unchanged base card")


def _vanilla_hand_primary_nominal(card: BalatroCard, *, pristine: bool) -> float:
    """Mirror the non-unique portion of vanilla ``Card:get_nominal()``."""
    try:
        rank = _RANK_NOMINAL[card.rank]
        face = _FACE_NOMINAL.get(card.rank, 0.0)
        suit = _SUIT_NOMINAL[card.suit]
    except KeyError as exc:
        raise HeadlessTransitionError("card has no exact vanilla nominal") from exc

    original_suit = _card_original_suit_nominal(card, pristine=pristine)
    mult = -1000.0 if card.is_stone else 1.0
    return rank + suit * mult + original_suit * 0.0001 * mult + face


def _public_card_sort_key(card: BalatroCard) -> tuple[str, ...]:
    """Mirror the observer's non-future-order public deck canonicalizer."""
    return (
        str(card.suit or ""),
        str(card.rank or ""),
        str(card.enhancement or ""),
        str(card.edition or ""),
        str(card.seal or ""),
        str(card.permanent_bonus or ""),
        str(card.live_id or ""),
    )


def _hand_sort_key(
    card: BalatroCard,
    *,
    pristine: bool,
    creation_index: dict[int, int],
) -> tuple[float, int]:
    return (
        _vanilla_hand_primary_nominal(card, pristine=pristine),
        -creation_index[id(card)],
    )


def _require_round_start_zones(run: HeadlessRunState, *, allow_retained_deck: bool = False) -> None:
    state = run.public
    if state.phase != "DRAW_TO_HAND":
        raise HeadlessTransitionError("round-start deal requires DRAW_TO_HAND phase")
    if state.hand or state.discard_pile:
        raise HeadlessTransitionError(
            "round-start deal requires empty public hand/discard zones"
        )
    if run.discard_pile or run.played_pile or (run.draw_pile and not allow_retained_deck):
        raise HeadlessTransitionError(
            "round-start deal requires empty private card zones"
        )
    if run.draw_pile:
        from games.balatro.env.round_zones import require_full_retained_preblind_deck

        require_full_retained_preblind_deck(run)


def _mark_drawn_card_face_up(run: HeadlessRunState, card: BalatroCard) -> None:
    """Mirror ordinary deck-to-hand ``CardArea:emplace`` facing.

    Vanilla keeps cards back-facing while they are in the deck, then flips each
    card front as it enters the hand unless the active Blind explicitly asks it
    to stay flipped. Boss-specific facing owners apply that exception after the
    common physical draw.
    """
    run.set_draw_facing(card, stay_flipped=False)


def _require_complete_owned_deck(
    run: HeadlessRunState, order: list[BalatroCard],
) -> None:
    state = run.public
    if state.owned_deck is None:
        raise HeadlessTransitionError(
            "modified round-start deal requires authoritative owned deck"
        )
    if len(state.deck) != len(order):
        raise HeadlessTransitionError(
            "current deck is not a complete permanent-card collection"
        )

    # This is intentionally stronger than semantic equality. Headless transitions
    # must retain one canonical card object per owned playing card so mutations,
    # creation order, and future zone movement cannot silently diverge.
    if {id(card) for card in state.deck} != {id(card) for card in order}:
        raise HeadlessTransitionError(
            "current deck must reference the authoritative owned cards exactly"
        )


def add_marble_stones_before_shuffle(run: HeadlessRunState, count: int) -> None:
    """Insert into the isolated pre-deal run, preserving any retained deck."""
    from games.balatro.env.dna_copy import append_permanent_playing_card, require_card_addition_callbacks

    state = run.public
    order = run.require_playing_card_order()
    if (
        type(count) is not int or count <= 0
        or getattr(state.blind, "type", None) not in (BlindType.SMALL, BlindType.BIG, BlindType.BOSS)
        or not run.has_bounded_base_copy_order(order)
        or len(order) + count > MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
    ):
        raise HeadlessTransitionError("Marble Joker requires an exact bounded pre-deal deck")
    _require_complete_owned_deck(run, order)
    require_card_addition_callbacks(run)
    retain_original_suit_nominals(order, run.removed_original_cards)
    retained = list(run.draw_pile)
    for _ in range(count):
        index = run.rng.pseudorandom_element_index(len(VANILLA_BASE_CREATION_ORDER), "marb_fr")
        rank, suit = VANILLA_BASE_CREATION_ORDER[index]
        stone = BalatroCard(
            rank, suit, enhancement="Stone", original_suit_nominal=_SUIT_NOMINAL[suit] / 10.0,
            facing_observed=True, played_this_ante_observed=True,
        )
        append_permanent_playing_card(run, stone)
        if retained:
            retained.append(stone)
    run.draw_pile = retained
    state.deck = sorted(state.owned_deck, key=_public_card_sort_key)


def _certificate_count(state) -> int:
    from games.balatro.live.copy_projection import resolve_copy_target

    if not any(type(joker) is CertificateJoker for joker in state.jokers):
        return 0
    count = 0
    for joker in state.jokers:
        if type(joker.debuffed) is not bool:
            raise HeadlessTransitionError("Certificate debuff state is not exact")
        if joker.debuffed:
            continue
        target, resolved = resolve_copy_target(joker, state)
        if not resolved:
            raise HeadlessTransitionError("Certificate copy target is ambiguous")
        if type(target) is CertificateJoker and not target.debuffed:
            count += 1
    return count


def _deal_certificates(run: HeadlessRunState, count: int) -> None:
    """Create permanent cards after the normal opening draw and before sorting."""
    from games.balatro.env.dna_copy import append_new_playing_card_to_hand
    from games.balatro.env.observation_encoding import MAX_OWNED_CARDS

    from games.balatro.env.boss_debuffs import (
        STATIC_SUIT_DEBUFF_BOSS_NAMES, refresh_plant_face_debuffs,
        refresh_static_suit_boss_card_debuffs, require_pillar_history_debuff_state,
        require_plant_face_debuff_state, require_static_suit_boss_debuff_state,
    )
    from games.balatro.env.blind_start import CERTIFICATE_PLAIN_BOSS_STARTS

    state = run.public
    order = run.require_playing_card_order()
    kind = getattr(state.blind, "type", None)
    boss = state.boss_name
    ordinary = kind in (BlindType.SMALL, BlindType.BIG) and boss is None
    supported_boss = kind is BlindType.BOSS and (
        boss in STATIC_SUIT_DEBUFF_BOSS_NAMES or boss in CERTIFICATE_PLAIN_BOSS_STARTS
        or boss in ("The Plant", "The Pillar")
    )
    if (
        state.phase != "DRAW_TO_HAND" or not (ordinary or supported_boss)
        or getattr(state.blind, "disabled", False)
        or state.owned_deck is None or not run.has_bounded_base_copy_order(order)
        or len(order) + count > MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
        or len(state.hand) + count > MAX_OWNED_CARDS
    ):
        raise HeadlessTransitionError("Certificate requires an exact bounded opening draw")
    if boss in STATIC_SUIT_DEBUFF_BOSS_NAMES:
        require_static_suit_boss_debuff_state(run)
    elif boss == "The Plant":
        require_plant_face_debuff_state(run)
    elif boss == "The Pillar":
        if run.pillar_debuff_snapshot is None:
            raise HeadlessTransitionError("Certificate requires retained Pillar history")
        require_pillar_history_debuff_state(run)
    retain_original_suit_nominals(order, run.removed_original_cards)
    for _ in range(count):
        index = run.rng.pseudorandom_element_index(len(VANILLA_BASE_CREATION_ORDER), "cert_fr")
        rank, suit = VANILLA_BASE_CREATION_ORDER[index]
        card = BalatroCard(
            rank, suit, seal=seal_from_roll(run.rng.random("certsl")),
            original_suit_nominal=_SUIT_NOMINAL[suit] / 10.0,
            facing_observed=True, played_this_ante_observed=True,
        )
        append_new_playing_card_to_hand(run, card)
        # Certificate creates a fresh card after the opening draw, then the
        # active blind evaluates it before the hand is sorted (card.lua 2476).
        if boss in STATIC_SUIT_DEBUFF_BOSS_NAMES:
            refresh_static_suit_boss_card_debuffs(state, [card])
        elif boss == "The Plant":
            refresh_plant_face_debuffs(state, [card])
        elif boss == "The Pillar":
            predeal, created = run.pillar_debuff_snapshot
            run.pillar_debuff_snapshot = (predeal, (*created, False))


def deal_supported_round_start(run: HeadlessRunState) -> HeadlessRunState:
    """Shuffle and deal an exact supported round-start card collection.

    Vanilla draws ``min(#deck, hand capacity)`` cards, so short exact decks are
    allowed. The input state and RNG remain unchanged on every rejected path.
    """
    _require_round_start_zones(run, allow_retained_deck=True)

    order = run.require_playing_card_order()
    infer_base_original_suit = _can_infer_base_original_suit_nominals(
        order, removed_original_cards=run.removed_original_cards
    )
    if run.removed_original_cards or not infer_base_original_suit:
        _require_complete_owned_deck(run, order)
    if not infer_base_original_suit:
        for card in order:
            _vanilla_hand_primary_nominal(card, pristine=False)

    next_run = run.copy()
    next_state = next_run.public
    next_order = next_run.require_playing_card_order()

    from games.balatro.env.observation_encoding import MAX_OWNED_CARDS
    from games.balatro.env.tag_selection import JUGGLE_HAND_SIZE

    if next_state.temporary_tag_hand_size:
        raise HeadlessTransitionError("round-start deal requires expired Tag hand-size bonuses")
    juggle_bonus = JUGGLE_HAND_SIZE * next_run.tags.count("tag_juggle")
    if juggle_bonus:
        capacity = next_run.opening_draw_capacity or next_state.hand_size
        if capacity + juggle_bonus > MAX_OWNED_CARDS:
            raise HeadlessTransitionError("Juggle exceeds the supported hand capacity")
        next_state.temporary_tag_hand_size = juggle_bonus
        next_state.hand_size += juggle_bonus
        if next_run.opening_draw_capacity is not None:
            next_run.opening_draw_capacity += juggle_bonus
        next_run.tags = [tag for tag in next_run.tags if tag != "tag_juggle"]

    if infer_base_original_suit and next_state.owned_deck is None:
        next_state.owned_deck = list(next_order)

    draw_pile = list(next_order)
    next_run.rng.shuffle_in_place(draw_pile, f"nr{next_state.ante}")

    # Vanilla draw_from_deck_to_hand uses min(#G.deck.cards, hand space).
    draw_capacity = next_run.opening_draw_capacity
    if draw_capacity is None:
        draw_capacity = next_state.hand_size
    elif type(draw_capacity) is not int or draw_capacity <= next_state.hand_size:
        raise HeadlessTransitionError("invalid queued opening-draw capacity")
    deal_count = min(len(draw_pile), draw_capacity)
    next_run.opening_draw_capacity = None
    dealt = [draw_pile.pop() for _ in range(deal_count)]
    for card in dealt:
        _mark_drawn_card_face_up(next_run, card)

    active = _certificate_count(next_state)
    if active:
        next_state.hand = dealt
        _deal_certificates(next_run, active)
        next_order = next_run.require_playing_card_order()
        infer_base_original_suit = False

    creation_index = {id(card): index for index, card in enumerate(next_order)}
    next_run.draw_pile = draw_pile
    next_state.hand = sorted(
        dealt,
        key=lambda card: _hand_sort_key(
            card,
            pristine=infer_base_original_suit,
            creation_index=creation_index,
        ),
        reverse=True,
    )
    # Never expose hidden physical draw order through canonical public state.
    next_state.deck = sorted(draw_pile, key=_public_card_sort_key)
    next_state.phase = "SELECTING_HAND"
    return next_run


def draw_one_supported_card_to_hand(run: HeadlessRunState) -> HeadlessRunState:
    """Draw one exact card from the owned physical draw pile into the hand.

    This owns the deterministic draw used by effects such as disabling The
    Manacle after its initial deal.  It deliberately requires an already-owned
    physical draw pile; a pre-shuffle ``G.deck`` state is not reconstructed from
    the public canonical deck ordering.
    """
    state = run.public
    if state.phase != "SELECTING_HAND":
        raise HeadlessTransitionError(
            "single-card headless draw requires SELECTING_HAND phase"
        )
    if len(state.hand) >= state.hand_size:
        raise HeadlessTransitionError(
            "single-card headless draw requires free hand capacity"
        )
    if len(run.draw_pile) != len(state.deck):
        raise HeadlessTransitionError(
            "private draw pile and public remaining deck size disagree"
        )
    if {id(card) for card in run.draw_pile} != {id(card) for card in state.deck}:
        raise HeadlessTransitionError(
            "private draw pile and public remaining deck cards disagree"
        )
    if not run.draw_pile:
        return run.copy()

    order = run.require_playing_card_order()
    infer_base_original_suit = _can_infer_base_original_suit_nominals(
        order, removed_original_cards=run.removed_original_cards
    )
    if not infer_base_original_suit:
        for card in order:
            _vanilla_hand_primary_nominal(card, pristine=False)

    next_run = run.copy()
    next_state = next_run.public
    next_order = next_run.require_playing_card_order()
    creation_index = {id(card): index for index, card in enumerate(next_order)}

    card = next_run.draw_pile.pop()
    _mark_drawn_card_face_up(next_run, card)
    next_state.hand.append(card)
    next_state.hand.sort(
        key=lambda value: _hand_sort_key(
            value,
            pristine=infer_base_original_suit,
            creation_index=creation_index,
        ),
        reverse=True,
    )
    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    return next_run


def deal_pristine_round_start(run: HeadlessRunState) -> HeadlessRunState:
    """Backward-compatible exact pristine-base wrapper."""
    _require_round_start_zones(run)
    order = run.require_playing_card_order()
    if not _is_provably_pristine_base_order(order):
        raise HeadlessTransitionError(
            "exact pristine base-card hand sort is unavailable for this deck"
        )
    return deal_supported_round_start(run)
