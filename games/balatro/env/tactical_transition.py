"""Exact headless tactical transitions for Phase R4.

The strategic environment deliberately does not expose card-level Play/Discard
choices to the learner. This module owns the exact simulator side of those
choices as they are admitted. Source-order Play lifecycle ownership lives in
``play_transition``; this module keeps the production decision-engine bridge and
the narrow exact Discard owner.
"""

from __future__ import annotations

from collections.abc import Iterable

from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS, SELL_JOKER, USE_CONSUMABLE, BalatroAction
from games.balatro.blinds.blind import BlindType
from games.balatro.env.boss_facing import (
    draw_fish_post_discard_cards,
    draw_mark_post_discard_cards,
    draw_wheel_post_discard_cards,
)
from games.balatro.env.boss_resources import require_active_manacle_state
from games.balatro.env.boss_selection import BOSS_KEY_BY_NAME
from games.balatro.env.boss_draw import apply_cerulean_bell_drawn_to_hand, consume_forced_selection
from games.balatro.env.deal import draw_one_supported_card_to_hand
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.public_observation import public_tactical_observation
from games.balatro.env.round_zones import (
    normalize_visible_card_indices,
    require_exact_selecting_hand_zones,
)
from games.balatro.env.tactical_evidence import (
    PublicTacticalTransitionEvidence,
    build_public_tactical_transition_evidence,
    visible_sale_index,
    visible_consumable_index,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import (
    expected_red_deck_tactical_hand_size,
)


MAX_TACTICAL_ACTIONS = 4096


# Pinned vanilla has no direct Blind callback in
# ``discard_cards_from_highlighted``. These Bosses also use the ordinary
# capacity-limited draw after a discard. Fish is included because its existing
# post-discard owner proves that ``prepped`` is clear and makes the replacement
# cards face up. House is ordinary after ``discards_used`` advances. Serpent
# shares the resource checks but draws from its own post-action rule. Water
# removes every current discard at blind start, so no legal discard exists.
_ORDINARY_DISCARD_BOSS_NAMES = frozenset(BOSS_KEY_BY_NAME) - {
    "The Manacle",
    "The Needle",
    "The Psychic",
    "The Water",
    "The Wheel",
    "The Mark",
}


def _require_active_ordinary_discard_boss_state(run: HeadlessRunState) -> None:
    """Require an audited Boss whose post-discard draw is ordinary."""
    state = run.public
    blind = state.blind
    if (
        state.boss_name not in _ORDINARY_DISCARD_BOSS_NAMES
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
        or bool(getattr(blind, "disabled", False))
    ):
        raise HeadlessTransitionError(
            "ordinary Boss discard requires an active audited Boss blind"
        )
    if (
        getattr(blind, "modifiers", None)
        or getattr(blind, "tag_key", None) is not None
    ):
        raise HeadlessTransitionError(
            "ordinary Boss discard does not own additional blind modifiers"
        )
    expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
    if (
        expected_hand_size is None
        or state.hand_size != expected_hand_size
        or run.boss_hands_sub is not None
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "ordinary Boss discard requires ordinary Red Deck resource state"
        )
    if state.boss_name in {"The Eye", "The Mouth"}:
        if state.boss_blind_state_observed is not True:
            raise HeadlessTransitionError(
                "mutable-rule Boss discard requires authoritative Boss state"
            )
        if state.boss_name == "The Eye" and not isinstance(
            state.boss_blind_hands, set
        ):
            raise HeadlessTransitionError(
                "Eye discard requires authoritative used-hand state"
            )
        if (
            state.boss_name == "The Mouth"
            and state.boss_blind_only_hand is not None
            and state.boss_blind_only_hand not in state.hand_levels
        ):
            raise HeadlessTransitionError(
                "Mouth discard requires a canonical locked hand"
            )


def _require_active_psychic_discard_state(run: HeadlessRunState) -> None:
    """Require Psychic's exact ordinary-discard Red/White state."""
    state = run.public
    blind = state.blind
    if (
        state.boss_name != "The Psychic"
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
        or bool(getattr(blind, "disabled", False))
    ):
        raise HeadlessTransitionError(
            "Psychic discard requires its active Boss blind"
        )
    if (
        getattr(blind, "modifiers", None)
        or getattr(blind, "tag_key", None) is not None
    ):
        raise HeadlessTransitionError(
            "Psychic discard does not own additional blind modifiers"
        )
    expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
    if (
        expected_hand_size is None
        or state.hand_size != expected_hand_size
        or run.boss_hands_sub is not None
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "Psychic discard requires ordinary Red Deck resource state"
        )


def _require_active_needle_discard_state(run: HeadlessRunState) -> None:
    """Require Needle's exact stored hands reduction for an ordinary redraw."""
    state = run.public
    blind = state.blind
    if (
        state.boss_name != "The Needle"
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
        or bool(getattr(blind, "disabled", False))
    ):
        raise HeadlessTransitionError("Needle discard requires its active Boss blind")
    if (
        getattr(blind, "modifiers", None)
        or getattr(blind, "tag_key", None) is not None
    ):
        raise HeadlessTransitionError(
            "Needle discard does not own additional blind modifiers"
        )
    expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
    reset_hands = state.round_reset_hands
    if (
        state.round_reset_hands_observed is not True
        or isinstance(reset_hands, bool)
        or not isinstance(reset_hands, int)
        or reset_hands < 0
        or expected_hand_size is None
        or state.hand_size != expected_hand_size
        or run.boss_hands_sub != reset_hands - 1
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "Needle discard requires its exact stored hands adjustment"
        )


def _require_active_wheel_discard_state(run: HeadlessRunState) -> None:
    """Require Wheel's exact keyed-facing discard boundary."""
    state = run.public
    blind = state.blind
    if (
        state.boss_name != "The Wheel"
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
        or bool(getattr(blind, "disabled", False))
    ):
        raise HeadlessTransitionError("Wheel discard requires its active Boss blind")
    if (
        getattr(blind, "modifiers", None)
        or getattr(blind, "tag_key", None) is not None
    ):
        raise HeadlessTransitionError(
            "Wheel discard does not own additional blind modifiers"
        )
    expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
    if (
        expected_hand_size is None
        or state.hand_size != expected_hand_size
        or run.boss_hands_sub is not None
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "Wheel discard requires ordinary Red Deck resource state"
        )


def _require_active_mark_discard_state(run: HeadlessRunState) -> None:
    """Require Mark's exact deterministic-facing discard boundary."""
    state = run.public
    blind = state.blind
    if (
        state.boss_name != "The Mark"
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
        or bool(getattr(blind, "disabled", False))
    ):
        raise HeadlessTransitionError("Mark discard requires its active Boss blind")
    if (
        getattr(blind, "modifiers", None)
        or getattr(blind, "tag_key", None) is not None
    ):
        raise HeadlessTransitionError(
            "Mark discard does not own additional blind modifiers"
        )
    expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
    if (
        expected_hand_size is None
        or state.hand_size != expected_hand_size
        or run.boss_hands_sub is not None
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "Mark discard requires ordinary Red Deck resource state"
        )


def _require_baseline_discard_callbacks_exact(run: HeadlessRunState) -> None:
    state = run.public
    if getattr(state.blind, "disabled", False):
        from games.balatro.env.boss_disable import require_disabled_boss_tactics

        require_disabled_boss_tactics(run)
    elif state.boss_name == "The Manacle":
        require_active_manacle_state(run)
    elif state.boss_name == "The Needle":
        _require_active_needle_discard_state(run)
    elif state.boss_name == "The Psychic":
        _require_active_psychic_discard_state(run)
    elif state.boss_name == "The Wheel":
        _require_active_wheel_discard_state(run)
    elif state.boss_name == "The Mark":
        _require_active_mark_discard_state(run)
    elif state.boss_name in _ORDINARY_DISCARD_BOSS_NAMES:
        _require_active_ordinary_discard_boss_state(run)
    elif state.boss_name is not None:
        raise HeadlessTransitionError(
            "R4 baseline discard does not yet own boss discard callbacks/redraw semantics for "
            f"{state.boss_name!r}"
        )
    if state.jokers:
        from games.balatro.env.joker_tactical_capabilities import (
            generated_joker_tactical_callbacks_are_exact,
        )

        if generated_joker_tactical_callbacks_are_exact(
            state.jokers, ancient_suit=run.ancient_suit, castle_suit=run.castle_suit,
            idol_target=run.idol_target, mail_rebate_rank=run.mail_rebate_rank,
            crimson_active=state.boss_name == "Crimson Heart" and not state.blind.disabled,
        ):
            return
        raise HeadlessTransitionError(
            "R4 baseline discard does not yet own Joker discard callbacks"
        )


def apply_supported_tactical_discard(
    run: HeadlessRunState,
    card_indices: Iterable[int],
) -> HeadlessRunState:
    """Apply one exact baseline Discard and redraw from retained physical order.

    ``card_indices`` are zero-based positions in the currently visible hand. The
    input state is never mutated. This R4 slice admits source-audited ordinary
    Boss redraw behavior, Fish's explicit face-up post-discard draw, Wheel's
    keyed per-card facing draw, Mark's deterministic face-card draw, The
    Psychic, and The Manacle's exact active hand-size reduction. It rejects
    unowned Boss redraws and unsupported discard callbacks.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    state = run.public
    if state.phase != "SELECTING_HAND":
        raise HeadlessTransitionError("tactical discard requires SELECTING_HAND phase")
    if state.discards_remaining <= 0:
        raise HeadlessTransitionError("tactical discard requires a remaining discard")
    if (
        isinstance(state.discards_used, bool)
        or not isinstance(state.discards_used, int)
        or state.discards_used < 0
    ):
        raise HeadlessTransitionError(
            "tactical discard requires authoritative discards_used"
        )

    indices = normalize_visible_card_indices(card_indices, hand_size=len(state.hand))
    _require_baseline_discard_callbacks_exact(run)
    require_exact_selecting_hand_zones(run)

    selected = [state.hand[index] for index in indices]
    from games.balatro.env.card_order import EXACT_PLAYING_CARD_SEALS
    from games.balatro.env.discard_callbacks import resolve_discard_cards

    if any(card.seal not in EXACT_PLAYING_CARD_SEALS for card in selected):
        raise HeadlessTransitionError(
            "R4 baseline discard does not own all selected seals"
        )

    next_run = run.copy()
    consume_forced_selection(next_run, indices)
    next_run = resolve_discard_cards(next_run, [next_run.public.hand[index] for index in indices])
    next_state = next_run.public
    next_state.discards_remaining -= 1
    next_state.discards_used += 1

    if next_run.has_exhausted_round():
        from games.balatro.env.round_lifecycle import resolve_exhausted_hand

        return resolve_exhausted_hand(next_run)

    # Normal non-Serpent redraw fills the hand to capacity from the retained
    # physical deck tail. Each primitive draw also restores vanilla hand sort and
    # canonicalizes the public deck without exposing hidden draw order.
    active_boss = None if getattr(next_state.blind, "disabled", False) else next_state.boss_name
    if active_boss == "The Serpent":
        from games.balatro.env.serpent_draw import draw_serpent_post_action_cards

        return draw_serpent_post_action_cards(next_run)
    if active_boss == "The Fish":
        next_run = draw_fish_post_discard_cards(next_run)
    elif active_boss == "The Wheel":
        next_run = draw_wheel_post_discard_cards(next_run)
    elif active_boss == "The Mark":
        next_run = draw_mark_post_discard_cards(next_run)
    else:
        while len(next_run.public.hand) < next_run.public.hand_size and next_run.draw_pile:
            next_run = draw_one_supported_card_to_hand(next_run)

    if next_run.public.boss_name == "Cerulean Bell" and next_run.public.hand:
        return apply_cerulean_bell_drawn_to_hand(next_run)
    return next_run


def _selected_observation_indices(observation, action: BalatroAction) -> tuple[int, ...]:
    selected = list(getattr(action, "cards", ()) or ())
    if not selected:
        raise HeadlessTransitionError("tactical decision returned no selected cards")

    hand = list(observation.hand)
    positions = {id(card): index for index, card in enumerate(hand)}
    try:
        indices = tuple(positions[id(card)] for card in selected)
    except KeyError as exc:
        raise HeadlessTransitionError(
            "tactical decision selected a card outside its public observation"
        ) from exc
    return normalize_visible_card_indices(indices, hand_size=len(hand))


def _planned_tactical_decision(run: HeadlessRunState, decision_engine):
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if run.public.phase != "SELECTING_HAND":
        raise HeadlessTransitionError(
            "planned tactical step requires SELECTING_HAND phase"
        )

    decide_method = getattr(decision_engine, "decide", None)
    if not callable(decide_method):
        raise TypeError("decision_engine must provide decide(state)")

    from games.balatro.env.consumable_use import (
        expose_held_spectrals_to_tactical_policy, expose_held_tarot_to_tactical_policy,
    )

    observation = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, observation)
    expose_held_spectrals_to_tactical_policy(run, observation)
    decision = decide_method(observation)
    action = getattr(decision, "action", None)
    if not isinstance(action, BalatroAction):
        raise HeadlessTransitionError(
            "tactical decision engine did not return BalatroAction"
        )
    return observation, action


def _apply_decided_tactical_action(
    run: HeadlessRunState,
    observation,
    action: BalatroAction,
) -> HeadlessRunState:
    if action.name == SELL_JOKER:
        from games.balatro.env.joker_sale import sell_during_boss

        return sell_during_boss(run, visible_sale_index(observation, action))
    if action.name == USE_CONSUMABLE and not action.cards:
        from games.balatro.env.consumable_use import use_tactical_no_target_consumable_exact

        return use_tactical_no_target_consumable_exact(run, visible_consumable_index(observation, action))
    indices = _selected_observation_indices(observation, action)
    if action.name == DISCARD_CARDS:
        return apply_supported_tactical_discard(run, indices)
    if action.name == PLAY_CARDS:
        return apply_supported_ordinary_play(run, indices)
    if action.name == USE_CONSUMABLE:
        from games.balatro.env.consumable_use import use_tactical_targeted_consumable_exact

        return use_tactical_targeted_consumable_exact(run, visible_consumable_index(observation, action), indices)
    raise HeadlessTransitionError(
        f"tactical decision engine returned unsupported action {action.name!r}"
    )


def apply_planned_tactical_step(run: HeadlessRunState, decision_engine) -> HeadlessRunState:
    """Decide from one policy-safe observation and execute one admitted tactical step.

    R4 intentionally calls the same production-shaped ``decide(state)`` boundary
    used by the live hand-action engine. The returned decision must carry the
    canonical ``BalatroAction`` in ``decision.action``. The same sanitized
    observation object is used both for decision input and for mapping selected
    card objects back to visible positions. No hidden card identity or physical
    draw order is supplied to the decision engine.
    """
    observation, action = _planned_tactical_decision(run, decision_engine)
    return _apply_decided_tactical_action(run, observation, action)


def apply_planned_tactical_step_with_evidence(
    run: HeadlessRunState,
    decision_engine,
) -> tuple[HeadlessRunState, PublicTacticalTransitionEvidence]:
    """Execute one admitted tactical step and return public-safe R4 evidence.

    The decision engine is invoked exactly once. Evidence reuses that exact
    sanitized decision observation and canonical action, then sanitizes the
    public post-state. Simulator-private zones and RNG remain only on the returned
    ``HeadlessRunState`` and are never copied into the evidence object.
    """
    observation, action = _planned_tactical_decision(run, decision_engine)
    result = _apply_decided_tactical_action(run, observation, action)
    evidence = build_public_tactical_transition_evidence(
        observation,
        action,
        public_tactical_observation(result),
    )
    return result, evidence
