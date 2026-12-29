"""Policy-facing sanitization for canonical Balatro observations.

Headless mechanics may need true identities and physical orders that Balatro is
currently hiding from the player. Those facts must not cross the environment
observation boundary.
"""

from __future__ import annotations

from copy import copy
from dataclasses import replace
from enum import Enum
from typing import TYPE_CHECKING, Any

from games.balatro.card import BalatroCard
from games.balatro.state import BalatroState

if TYPE_CHECKING:
    from games.balatro.env.transition import HeadlessRunState


_UNKNOWN_CARD_VALUE = "?"
_AMBER_HIDDEN_PHASES = frozenset({"DRAW_TO_HAND", "SELECTING_HAND"})
_AMBER_PRIVATE_JOKER_FIELDS = frozenset({"live_id", "area_index"})


def _canonical_public_value(value: Any):
    """Return a stable comparison value for already-public Joker model state."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return (type(value).__name__, value.value)
    if isinstance(value, dict):
        return tuple(
            sorted(
                (str(key), _canonical_public_value(item))
                for key, item in value.items()
            )
        )
    if isinstance(value, (list, tuple)):
        return tuple(_canonical_public_value(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return tuple(sorted(repr(_canonical_public_value(item)) for item in value))
    # Modeled Joker fields are expected to be primitive/container state. If a
    # future model stores another gameplay object, collapse it to its type rather
    # than leaking an address-dependent repr into the public ordering key.
    return ("object", type(value).__name__)


def _joker_public_fingerprint(joker: Any) -> tuple:
    values = vars(joker) if hasattr(joker, "__dict__") else {}
    return (
        type(joker).__name__,
        tuple(
            sorted(
                (
                    str(name),
                    _canonical_public_value(value),
                )
                for name, value in values.items()
                if name not in _AMBER_PRIVATE_JOKER_FIELDS
            )
        ),
    )


def _amber_order_is_hidden(state: BalatroState) -> bool:
    blind = getattr(state, "blind", None)
    return (
        state.boss_name == "Amber Acorn"
        and state.phase in _AMBER_HIDDEN_PHASES
        and blind is not None
        and not bool(getattr(blind, "disabled", False))
    )


def _public_jokers(state: BalatroState) -> list:
    """Return policy-safe Joker objects for the current visible ordering state.

    During active Amber Acorn the player knows the owned Joker multiset but not
    the shuffled identity-to-position mapping. Canonicalizing by visible model
    state prevents the simulator's hidden physical permutation from leaking.
    Engine ``sort_id``/area identity is stripped as well. Once Amber is disabled,
    normal visible physical order is returned again.
    """
    jokers = list(state.jokers)
    if not _amber_order_is_hidden(state):
        return [copy(joker) for joker in jokers]

    masked = []
    for joker in jokers:
        clone = copy(joker)
        if hasattr(clone, "live_id"):
            clone.live_id = None
        if hasattr(clone, "area_index"):
            clone.area_index = None
        masked.append(clone)
    return sorted(masked, key=_joker_public_fingerprint)


def mask_stone_base_identity(card: BalatroCard) -> BalatroCard:
    """Keep visible Stone modifiers without exposing the concealed card face."""
    if not card.is_stone:
        return card
    return replace(
        card, rank=_UNKNOWN_CARD_VALUE, suit=_UNKNOWN_CARD_VALUE,
        live_id=None, original_suit_nominal=None,
    )


def _public_collection_key(card: BalatroCard) -> tuple:
    if not isinstance(card, BalatroCard):
        return ()
    return (
        card.suit, card.rank, card.enhancement or "", card.edition or "", card.seal or "",
        card.debuffed, card.permanent_bonus, card.forced_selection,
        card.played_this_ante, card.played_this_ante_observed,
    )


def _public_deck_cards(cards: list, *, hide_deal_history: bool = False) -> list:
    """Mask concealed card data before publishing deck composition."""
    public = []
    for card in cards:
        if isinstance(card, BalatroCard) and (card.face_down or hide_deal_history):
            clone = copy(card)
            clone.face_down = False
            # Being observed on deal also distinguishes hidden cards from
            # undrawn ones, even after the physical orientation is removed.
            if hide_deal_history:
                clone.facing_observed = False
                clone.original_suit_nominal = None
                clone.live_id = None
            public.append(mask_stone_base_identity(clone))
        else:
            public.append(mask_stone_base_identity(card) if isinstance(card, BalatroCard) else card)
    if hide_deal_history:
        # Even without an ID, retaining creation order identifies which of
        # two identical faces changed. Sort only after hiding private fields.
        return sorted(public, key=_public_collection_key)
    # Stone slots in the internal deck can be ordered by concealed base values.
    # Preserve other cards' order and sort Stones only by the visible fields.
    return sorted(
        public,
        key=lambda card: (
            card.edition or "", card.seal or "", card.debuffed, card.permanent_bonus,
            card.forced_selection, card.facing_observed,
            card.played_this_ante, card.played_this_ante_observed,
        ) if isinstance(card, BalatroCard) and card.is_stone else (),
    )


def _public_position_card(card: BalatroCard) -> BalatroCard:
    if not card.face_down:
        return mask_stone_base_identity(card) if card.is_stone else copy(card)
    return BalatroCard(
        rank=_UNKNOWN_CARD_VALUE,
        suit=_UNKNOWN_CARD_VALUE,
        forced_selection=card.forced_selection,
        face_down=True,
    )


def public_tactical_observation(run: HeadlessRunState) -> BalatroState:
    """Add the Remaining menu only when the run owns its exact membership."""
    observation = public_observation_state(run.public)
    observation.unplayed_cards = None
    if run.public.phase == "SELECTING_HAND" and run.wheel_flipped is not None:
        # The menu shows faces and modifiers, never physical IDs, creation
        # order, hand positions, or the difference between backs and draws.
        cards = [
            mask_stone_base_identity(BalatroCard(
                rank=card.rank, suit=card.suit, enhancement=card.enhancement,
                edition=card.edition, seal=card.seal, debuffed=card.debuffed,
                permanent_bonus=card.permanent_bonus,
            ))
            for card in run.require_unplayed_cards()
        ]
        observation.unplayed_cards = tuple(sorted(cards, key=_public_collection_key))
    return observation


def public_observation_state(state: BalatroState) -> BalatroState:
    """Return an isolated policy observation with hidden identities/orders masked.

    A face-down hand or discard card remains represented as one position with
    ``face_down=True``. Rank, suit, modifiers, stable physical id, debuff state,
    and permanent-card metadata are deliberately withheld because any of them can
    reveal the hidden card's identity. Forced-selection remains visible because
    it is an explicit controller constraint the player can see.

    The full collection remains visible. When a hand or discard position
    is hidden, the unplayed viewer can include cards outside the draw pile.
    Keep the physical draw count separate from the run's Remaining view.
    Neither deck view may identify which cards were dealt face down.

    During active Amber Acorn, the Joker multiset remains visible but its hidden
    physical permutation does not. The source state is never mutated.
    """
    if not isinstance(state, BalatroState):
        raise TypeError("state must be BalatroState")

    observation = state.copy()
    observation.hand = [_public_position_card(card) for card in observation.hand]
    observation.discard_pile = [_public_position_card(card) for card in observation.discard_pile]
    hidden = any(card.face_down for card in observation.hand) or any(
        card.face_down for card in observation.discard_pile
    )
    if hidden:
        # Subtracting the physical pile from owned_deck would reveal the
        # hidden cards. Keep one unknown slot per draw for count-based rules.
        observation.deck = [
            BalatroCard(_UNKNOWN_CARD_VALUE, _UNKNOWN_CARD_VALUE, face_down=True)
            for _ in observation.deck
        ]
    else:
        observation.deck = _public_deck_cards(observation.deck)
    if observation.owned_deck is not None:
        observation.owned_deck = _public_deck_cards(observation.owned_deck, hide_deal_history=hidden)
    observation.jokers = _public_jokers(state)
    # Legendary eligibility belongs to the hidden Soul draw, not the observed
    # shop pool. Owned Legendary Jokers remain visible in the Joker area.
    if "4" in observation.joker_generation_pools:
        observation.joker_generation_pools["4"] = []
    return observation
