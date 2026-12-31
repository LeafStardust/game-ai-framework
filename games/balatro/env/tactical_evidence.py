"""Public-information-safe tactical transition evidence for Phase R4.

The record intentionally contains only policy-visible state plus the canonical
Balatro action chosen from that state. Simulator-private draw order, retained
zone authority, RNG state, and hidden card identity never cross this boundary.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS, SELL_JOKER, USE_CONSUMABLE, BalatroAction
from games.balatro.env.public_observation import public_observation_state
from games.balatro.env.round_zones import normalize_visible_card_indices
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.state import BalatroState


@dataclass(frozen=True)
class PublicTacticalTransitionEvidence:
    """One public pre-action/action/post-action tactical transition.

    ``selected_hand_indices`` are stable zero-based positions in ``before.hand``.
    ``action`` remains the canonical ``BalatroAction``; its card objects are the
    corresponding policy-safe cards owned by ``before`` rather than simulator
    card objects.
    """

    before: BalatroState
    action: BalatroAction
    selected_hand_indices: tuple[int, ...]
    after: BalatroState

    @property
    def played_hand_label(self) -> str | None:
        """Only label a play from faces that were public at decision time."""
        if self.action.name != PLAY_CARDS or any(not card.facing_observed for card in self.action.cards):
            return None
        return HandEvaluator().display_name(self.action.cards, hand_rules_for_state(self.before))


def visible_consumable_index(observation: BalatroState, action: BalatroAction) -> int:
    matches = [index for index, item in enumerate(observation.consumables) if item is action.target]
    if len(matches) != 1:
        raise HeadlessTransitionError("tactical consumable requires one item from its public observation")
    return matches[0]


def visible_sale_index(observation: BalatroState, action: BalatroAction) -> int:
    from games.balatro.jokers.luchador import LuchadorJoker

    index = action.target
    if type(index) is not int:
        matches = [i for i, joker in enumerate(observation.jokers) if joker is action.target]
        if len(matches) != 1:
            raise HeadlessTransitionError("tactical sale requires one Joker from its public observation")
        index = matches[0]
    if (
        action.cards or not 0 <= index < len(observation.jokers)
        or observation.boss_name == "Amber Acorn"
        or (observation.boss_name != "Verdant Leaf" and type(observation.jokers[index]) is not LuchadorJoker)
    ):
        raise HeadlessTransitionError("tactical sale requires a visible Luchador or Verdant Leaf sale target")
    return index


def _selected_public_indices(
    observation: BalatroState,
    action: BalatroAction,
) -> tuple[int, ...]:
    if action.name == SELL_JOKER:
        return ()
    if action.name not in {PLAY_CARDS, DISCARD_CARDS, USE_CONSUMABLE}:
        raise HeadlessTransitionError(
            f"tactical evidence does not support action {action.name!r}"
        )
    if action.name != USE_CONSUMABLE and action.target is not None:
        raise HeadlessTransitionError(
            "tactical evidence does not own non-card action targets"
        )

    selected = list(action.cards or ())
    if not selected:
        if action.name == USE_CONSUMABLE:
            return ()
        raise HeadlessTransitionError("tactical evidence requires selected cards")

    positions = {id(card): index for index, card in enumerate(observation.hand)}
    try:
        raw_indices = tuple(positions[id(card)] for card in selected)
    except KeyError as exc:
        raise HeadlessTransitionError(
            "tactical evidence action selected a card outside the public observation"
        ) from exc
    return normalize_visible_card_indices(raw_indices, hand_size=len(observation.hand))


def _isolated_public_snapshot(state: BalatroState) -> BalatroState:
    """Freeze one sanitized public observation for durable trajectory history.

    ``BalatroState.copy`` deliberately shares some card objects because ordinary
    policy observations are transient/read-only. Evidence persists across later
    transitions, so deep-copy the *already sanitized* observation to ensure future
    simulator mutations cannot rewrite an earlier record while preserving the
    same public-information boundary.
    """
    return deepcopy(public_observation_state(state))


def build_public_tactical_transition_evidence(
    before_observation: BalatroState,
    action: BalatroAction,
    after_state: BalatroState,
) -> PublicTacticalTransitionEvidence:
    """Build an isolated public-safe evidence record for one admitted hand action.

    ``before_observation`` must be the same policy observation from which
    ``action`` was chosen. The selected positions are resolved before cloning so
    object identity is used only at this local decision boundary; the resulting
    record is stable across simulator/live object copies through visible indices.
    Both stored states pass through the canonical public-observation sanitizer
    before being isolated as durable snapshots.
    """
    if not isinstance(before_observation, BalatroState):
        raise TypeError("before_observation must be BalatroState")
    if not isinstance(action, BalatroAction):
        raise TypeError("action must be BalatroAction")
    if not isinstance(after_state, BalatroState):
        raise TypeError("after_state must be BalatroState")

    indices = _selected_public_indices(before_observation, action)
    consumable_index = visible_consumable_index(before_observation, action) if action.name == USE_CONSUMABLE else None
    before = _isolated_public_snapshot(before_observation)
    after = _isolated_public_snapshot(after_state)
    safe_action = BalatroAction(
        action.name,
        cards=[before.hand[index] for index in indices],
        target=(
            before.consumables[consumable_index] if consumable_index is not None
            else visible_sale_index(before_observation, action) if action.name == SELL_JOKER else None
        ),
    )
    return PublicTacticalTransitionEvidence(
        before=before,
        action=safe_action,
        selected_hand_indices=indices,
        after=after,
    )
