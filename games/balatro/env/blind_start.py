"""Exact blind-start lifecycle slices for R2 ownership.

The training action remains fail-closed. These helpers own increasingly broad
pieces of the vanilla select-blind/new-round boundary while preserving source
ordering and rejecting unclassified modifier surfaces.
"""

from __future__ import annotations

from games.balatro.blinds.blind import BlindType
from games.balatro.env.amber_acorn import apply_amber_acorn_order_effect
from games.balatro.env.boss_debuffs import (
    STATIC_SUIT_DEBUFF_BOSS_NAMES,
    apply_pillar_history_debuff,
    apply_plant_face_debuff,
    apply_static_suit_boss_debuff,
)
from games.balatro.env.boss_draw import apply_cerulean_bell_drawn_to_hand
from games.balatro.env.boss_resources import apply_resource_boss_start
from games.balatro.env.boss_selection import REQUIREMENT_ONLY_BOSS_NAMES
from games.balatro.env.card_history import initialize_pristine_played_this_ante_history
from games.balatro.env.deal import (
    deal_pristine_round_start,
    deal_supported_round_start,
)
from games.balatro.env.joker_sale import apply_verdant_leaf_debuff
from games.balatro.env.round_lifecycle import (
    PRISTINE_RED_WHITE_DISCARDS,
    apply_round_resource_baseline,
    apply_supported_setting_blind_effects,
    consume_round_bonuses,
)
from games.balatro.env.round_zones import require_full_retained_preblind_deck
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import blind_start_vouchers_are_exact


_START_INERT_BOSS_NAMES = frozenset({
    "The Psychic",
    "The Flint",
    "The Tooth",
    "The Hook",
    "The Ox",
    "The Arm",
    "The Serpent",
})
_MUTABLE_HAND_RULE_BOSS_NAMES = frozenset({"The Eye", "The Mouth"})
_RESOURCE_MUTATING_BOSS_NAMES = frozenset({"The Water", "The Needle", "The Manacle"})


# These starts need no additional facing, selection or Joker-order events
# when Certificate creates a card after the opening deal.
CERTIFICATE_PLAIN_BOSS_STARTS = (
    REQUIREMENT_ONLY_BOSS_NAMES | _START_INERT_BOSS_NAMES
    | _MUTABLE_HAND_RULE_BOSS_NAMES | _RESOURCE_MUTATING_BOSS_NAMES
)


def _require_common_blind_start_boundary(run: HeadlessRunState, *, label: str) -> None:
    state = run.public
    if state.phase != "BLIND_SELECT":
        raise HeadlessTransitionError(f"{label} requires BLIND_SELECT phase")
    if isinstance(state.round, bool) or not isinstance(state.round, int) or state.round < 0:
        raise HeadlessTransitionError("round must be an exact nonnegative integer")
    requirement = getattr(state.blind, "requirement", None)
    if isinstance(requirement, bool) or not isinstance(requirement, int) or requirement < 0:
        raise HeadlessTransitionError("blind requirement must be an exact nonnegative integer")
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError(f"{label} with active tags is not yet owned")
    if not blind_start_vouchers_are_exact(state):
        raise HeadlessTransitionError(
            f"{label} requires exact supported vouchers ownership"
        )
    if state.hand or state.discard_pile or run.discard_pile or run.played_pile:
        raise HeadlessTransitionError(f"{label} requires empty transition card zones")
    if run.draw_pile:
        require_full_retained_preblind_deck(run)


def _require_boss_blind(run: HeadlessRunState, *, label: str) -> None:
    state = run.public
    if state.blind is None or getattr(state.blind, "type", None) is not BlindType.BOSS:
        raise HeadlessTransitionError(f"{label} requires Boss Blind")
    _require_common_blind_start_boundary(run, label=label)


def _require_nonboss_blind_start_boundary(run: HeadlessRunState) -> None:
    state = run.public
    if state.blind is None or getattr(state.blind, "type", None) not in {
        BlindType.SMALL,
        BlindType.BIG,
    }:
        raise HeadlessTransitionError("nonboss blind start requires Small or Big Blind")
    _require_common_blind_start_boundary(run, label="nonboss blind start")
    if state.boss_name is not None:
        raise HeadlessTransitionError("nonboss blind start cannot have boss state")


def _begin_predeal_lifecycle(run: HeadlessRunState) -> HeadlessRunState:
    """Apply source-ordered round increment, target install, and resource reset."""
    next_run = run.copy()
    next_state = next_run.public

    # G.FUNCS.select_blind queues ease_round(1) before new_round().
    next_state.round += 1
    next_state.blind_score = next_state.blind.requirement
    # ``round_resets.blind_tags`` describes the public skip offer. Selecting the
    # Blind does not activate that Tag or carry it into hand-level callbacks.
    next_state.blind.tag_key = None
    next_state.boss_blind_state_observed = False
    next_state.boss_blind_hands = set()
    next_state.boss_blind_only_hand = None
    return apply_round_resource_baseline(next_run)


def _finish_predeal_lifecycle(run: HeadlessRunState) -> HeadlessRunState:
    """Apply setting_blind Jokers after Blind:set_blind state."""
    next_run = apply_supported_setting_blind_effects(run)
    # Round bonuses are already consumed by apply_round_resource_baseline in
    # vanilla source order. Retain the explicit idempotent clear for callers
    # built before that ordering was corrected.
    next_run = consume_round_bonuses(next_run)
    next_run.public.phase = "DRAW_TO_HAND"
    return next_run


def _apply_common_predeal_lifecycle(run: HeadlessRunState) -> HeadlessRunState:
    return _finish_predeal_lifecycle(_begin_predeal_lifecycle(run))


def prepare_supported_nonboss_blind_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own select→pre-deal lifecycle for audited Small/Big Blind state."""
    _require_nonboss_blind_start_boundary(run)
    return _apply_common_predeal_lifecycle(run)


def start_supported_nonboss_blind(run: HeadlessRunState) -> HeadlessRunState:
    """Compose audited non-boss lifecycle with the generalized exact deal."""
    prepared = prepare_supported_nonboss_blind_start(run)
    return deal_supported_round_start(prepared)


def start_supported_nonboss_blind_pristine_deck(run: HeadlessRunState) -> HeadlessRunState:
    """Backward-compatible pristine-deck composition helper."""
    prepared = prepare_supported_nonboss_blind_start(run)
    return deal_pristine_round_start(prepared)


def prepare_supported_requirement_only_boss_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own Boss starts whose only start-time mechanic is their requirement."""
    _require_boss_blind(run, label="requirement-only boss start")
    if run.public.boss_name not in REQUIREMENT_ONLY_BOSS_NAMES:
        raise HeadlessTransitionError(
            "boss is not in the audited requirement-only start set"
        )
    return _apply_common_predeal_lifecycle(run)


def start_supported_requirement_only_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Compose an audited requirement-only Boss start with exact shuffle/deal."""
    prepared = prepare_supported_requirement_only_boss_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_start_inert_boss_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own only the start boundary for Bosses whose mechanic fires later.

    The Psychic, The Flint, The Tooth, The Hook, The Ox, The Arm, and The
    Serpent do not mutate state in vanilla ``Blind:set_blind`` or initial
    ``Blind:drawn_to_hand``. Their actual effects occur later during hand
    scoring, ``Blind:press_play`` processing, or post-action draw. Admitting
    them here therefore means only that their blind-start lifecycle is exact;
    downstream effects remain separately owned/tested.
    """
    _require_boss_blind(run, label="start-inert boss start")
    if run.public.boss_name not in _START_INERT_BOSS_NAMES:
        raise HeadlessTransitionError(
            "boss is not in the audited start-inert start set"
        )
    return _apply_common_predeal_lifecycle(run)


def start_supported_start_inert_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Compose an audited start-inert Boss boundary with exact shuffle/deal."""
    prepared = prepare_supported_start_inert_boss_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_mutable_hand_rule_boss_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own exact start state for The Eye and The Mouth.

    Vanilla ``Blind:set_blind`` initializes The Eye's per-hand usage table and
    The Mouth's selected-hand restriction *after* round resources are reset but
    *before* the Joker ``setting_blind`` pass. Canonical public state represents
    those mutable structures directly:

    * Eye: observed mutable state with no hands used yet;
    * Mouth: observed mutable state with no hand locked yet.
    """
    _require_boss_blind(run, label="mutable hand-rule boss start")
    state = run.public
    if state.boss_name not in _MUTABLE_HAND_RULE_BOSS_NAMES:
        raise HeadlessTransitionError(
            "boss is not in the audited mutable hand-rule start set"
        )

    next_run = _begin_predeal_lifecycle(run)
    next_state = next_run.public
    next_state.boss_blind_state_observed = True
    next_state.boss_blind_hands = set()
    next_state.boss_blind_only_hand = None
    return _finish_predeal_lifecycle(next_run)


def start_supported_mutable_hand_rule_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Compose Eye/Mouth start state with exact shuffle/deal."""
    prepared = prepare_supported_mutable_hand_rule_boss_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_resource_boss_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own exact Water/Needle/Manacle start ordering and reversible private state."""
    _require_boss_blind(run, label="resource-mutating boss start")
    if run.public.boss_name not in _RESOURCE_MUTATING_BOSS_NAMES:
        raise HeadlessTransitionError(
            "boss is not in the audited resource-mutating start set"
        )

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_resource_boss_start(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_resource_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Compose audited resource-Boss lifecycle with exact generalized shuffle/deal."""
    prepared = prepare_supported_resource_boss_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_static_suit_debuff_boss_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own exact Goad/Window/Head/Club pre-deal card debuff ordering."""
    _require_boss_blind(run, label="static suit-debuff boss start")
    if run.public.boss_name not in STATIC_SUIT_DEBUFF_BOSS_NAMES:
        raise HeadlessTransitionError(
            "boss is not in the audited static suit-debuff start set"
        )

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_static_suit_boss_debuff(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_static_suit_debuff_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Compose static suit-debuff Boss state with exact shuffle/deal."""
    prepared = prepare_supported_static_suit_debuff_boss_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_plant_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own The Plant's source-ordered face-card debuff start."""
    _require_boss_blind(run, label="Plant boss start")
    if run.public.boss_name != "The Plant":
        raise HeadlessTransitionError("Plant boss start requires The Plant")

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_plant_face_debuff(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_plant(run: HeadlessRunState) -> HeadlessRunState:
    """Compose The Plant face-card debuff lifecycle with exact shuffle/deal."""
    prepared = prepare_supported_plant_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_pillar_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own The Pillar's source-ordered permanent Ante-history debuff start."""
    _require_boss_blind(run, label="Pillar boss start")
    if run.public.boss_name != "The Pillar":
        raise HeadlessTransitionError("Pillar boss start requires The Pillar")

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_pillar_history_debuff(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_pillar(run: HeadlessRunState) -> HeadlessRunState:
    """Compose The Pillar history debuff lifecycle with exact shuffle/deal."""
    prepared = prepare_supported_pillar_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_verdant_leaf_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own Verdant Leaf's source-ordered all-playing-card debuff start.

    Vanilla Verdant debuffs playing cards during ``Blind:set_blind`` before the
    Joker ``setting_blind`` pass. The minimum exact sale owner separately
    disables the blind and clears these debuffs when a supported Joker is sold.
    """
    _require_boss_blind(run, label="Verdant Leaf boss start")
    if run.public.boss_name != "Verdant Leaf":
        raise HeadlessTransitionError("Verdant Leaf boss start requires Verdant Leaf")
    if getattr(run.public.blind, "disabled", False):
        raise HeadlessTransitionError("Verdant Leaf start requires active blind state")

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_verdant_leaf_debuff(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_verdant_leaf(run: HeadlessRunState) -> HeadlessRunState:
    """Compose exact Verdant pre-deal debuff with shuffle/deal."""
    prepared = prepare_supported_verdant_leaf_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_amber_acorn_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own Amber Acorn's source-ordered hidden Joker permutation at blind start.

    Vanilla applies Amber's Joker flip/shuffle inside ``Blind:set_blind`` after
    round resources are installed and before the Joker ``setting_blind`` pass.
    The hidden physical permutation is retained internally while policy-facing
    observation masking prevents identity-to-position leakage.
    """
    _require_boss_blind(run, label="Amber Acorn boss start")
    if run.public.boss_name != "Amber Acorn":
        raise HeadlessTransitionError("Amber Acorn boss start requires Amber Acorn")
    if getattr(run.public.blind, "disabled", False):
        raise HeadlessTransitionError("Amber Acorn start requires active blind state")

    next_run = _begin_predeal_lifecycle(run)
    next_run = apply_amber_acorn_order_effect(next_run)
    return _finish_predeal_lifecycle(next_run)


def start_supported_amber_acorn(run: HeadlessRunState) -> HeadlessRunState:
    """Compose exact Amber pre-deal Joker permutation with shuffle/deal."""
    prepared = prepare_supported_amber_acorn_start(run)
    return deal_supported_round_start(prepared)


def prepare_supported_cerulean_bell_start(run: HeadlessRunState) -> HeadlessRunState:
    """Own Cerulean Bell's ordinary pre-deal Boss lifecycle.

    Cerulean Bell has no additional ``Blind:set_blind`` mutation. Its forced
    card mechanic fires later in ``Blind:drawn_to_hand`` and is intentionally
    applied only by :func:`start_supported_cerulean_bell` after exact deal.
    """
    _require_boss_blind(run, label="Cerulean Bell boss start")
    if run.public.boss_name != "Cerulean Bell":
        raise HeadlessTransitionError(
            "Cerulean Bell boss start requires Cerulean Bell"
        )
    return _apply_common_predeal_lifecycle(run)


def start_supported_cerulean_bell(run: HeadlessRunState) -> HeadlessRunState:
    """Compose Cerulean Bell pre-deal, exact deal, and drawn-to-hand effect."""
    prepared = prepare_supported_cerulean_bell_start(run)
    dealt = deal_supported_round_start(prepared)
    return apply_cerulean_bell_drawn_to_hand(dealt)


def prepare_supported_wall_blind_start(run: HeadlessRunState) -> HeadlessRunState:
    """Backward-compatible exact The Wall pre-deal wrapper."""
    if run.public.boss_name != "The Wall":
        raise HeadlessTransitionError("The Wall blind start requires authoritative boss name")
    return prepare_supported_requirement_only_boss_start(run)


def start_supported_wall_blind(run: HeadlessRunState) -> HeadlessRunState:
    """Backward-compatible exact The Wall shuffle/deal wrapper."""
    prepared = prepare_supported_wall_blind_start(run)
    return deal_supported_round_start(prepared)


def prepare_pristine_first_small_blind(run: HeadlessRunState) -> HeadlessRunState:
    """Apply the exact fresh Red/White first-blind pre-draw lifecycle."""
    state = run.public

    # G.GAME.round initializes at 0. G.FUNCS.select_blind queues ease_round(1)
    # before new_round(), so the first BLIND_SELECT boundary is exactly 0 -> 1.
    if state.ante != 1 or state.round != 0:
        raise HeadlessTransitionError("pristine first blind start requires ante 1 round 0")
    if state.blind is None or getattr(state.blind, "type", None) is not BlindType.SMALL:
        raise HeadlessTransitionError("pristine first blind start requires Small Blind")
    if state.jokers or state.vouchers or state.consumables or run.tags or run.skips:
        raise HeadlessTransitionError(
            "pristine first blind start requires no acquired run modifiers"
        )
    if not state.round_reset_hands_observed or not state.round_reset_discards_observed:
        raise HeadlessTransitionError(
            "first blind start requires authoritative round-reset allowances"
        )
    if state.round_reset_hands != 4 or state.round_reset_discards != PRISTINE_RED_WHITE_DISCARDS:
        raise HeadlessTransitionError(
            "pristine Red/White first blind requires vanilla 4-hand/4-discard reset"
        )
    if run.round_bonus_hands != 0 or run.round_bonus_discards != 0:
        raise HeadlessTransitionError(
            "pristine first blind requires zero pending round bonuses"
        )

    initialized = initialize_pristine_played_this_ante_history(run)
    return prepare_supported_nonboss_blind_start(initialized)


def start_pristine_first_small_blind(run: HeadlessRunState) -> HeadlessRunState:
    """Compose exact first-blind lifecycle setup with exact shuffle/deal."""
    prepared = prepare_pristine_first_small_blind(run)
    return deal_pristine_round_start(prepared)
