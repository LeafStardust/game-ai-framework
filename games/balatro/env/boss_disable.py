"""Canonical exact Boss-disable ownership for Chicot and other disable effects.

Vanilla ``Blind:disable`` is one lifecycle boundary with Boss-specific inverse
mutations. Keep those inverses centralized so setting-blind effects cannot pick
and choose ad-hoc cleanup that diverges from live Balatro.

This dispatcher deliberately supports only Bosses whose disable semantics are
already exact at the caller's current state. Pre-deal Manacle is supported only
when the caller retains the complete authoritative physical pre-shuffle deck;
that exactness gate lives in the resource/round-zone owners.
"""

from __future__ import annotations

from games.balatro.env.amber_acorn import disable_amber_acorn
from games.balatro.env.boss_debuffs import (
    clear_pillar_history_debuff,
    clear_plant_face_debuff,
    clear_static_suit_boss_debuff,
)
from games.balatro.env.boss_draw import clear_cerulean_bell_forced_selection
from games.balatro.env.boss_resources import disable_resource_boss
from games.balatro.env.boss_selection import FACING_BOSS_NAMES
from games.balatro.blinds.blind import BlindType
from games.balatro.env.crimson_heart import disable_crimson_heart
from games.balatro.env.joker_sale import clear_verdant_leaf_debuff
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_STATIC_SUIT_BOSSES = frozenset({"The Goad", "The Window", "The Head", "The Club"})
_REQUIREMENT_DISABLE_DIVISORS = {
    "The Wall": 2,
    "Violet Vessel": 3,
}
_SUPPORTED_SIMPLE_DISABLE_BOSSES = frozenset({
    "The Eye",
    "The Mouth",
    "The Psychic",
    "The Flint",
    "The Tooth",
    "The Hook",
    "The Ox",
    "The Arm",
    "The Serpent",
})


def require_disabled_boss_tactics(run: HeadlessRunState) -> None:
    """Admit ordinary actions only after the Boss inverse has fully settled."""
    from games.balatro.env.voucher_capabilities import expected_red_deck_tactical_hand_size

    state = run.public
    blind = state.blind
    if (
        getattr(blind, "type", None) is not BlindType.BOSS or blind.disabled is not True
        or state.boss_name not in (
            _SUPPORTED_SIMPLE_DISABLE_BOSSES | _STATIC_SUIT_BOSSES | FACING_BOSS_NAMES
            | _REQUIREMENT_DISABLE_DIVISORS.keys()
            | {"The Water", "The Needle", "The Manacle", "The Pillar", "The Plant",
               "Verdant Leaf", "Cerulean Bell", "Amber Acorn", "Crimson Heart"}
        )
        or (state.boss_name == "Crimson Heart" and (
            getattr(blind, "prepped", False) or any(joker.debuffed for joker in state.jokers)
        ))
        or blind.modifiers or blind.tag_key is not None
        or type(blind.requirement) is not int or blind.requirement <= 0
        or state.blind_score != blind.requirement
        or run.boss_hands_sub is not None or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None or run.pillar_debuff_snapshot is not None
        or run.wheel_flipped
        or state.hand_size != expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
        or any(card.debuffed or card.forced_selection for card in run.require_playing_card_order())
        or any(card.face_down for card in state.hand)
    ):
        raise HeadlessTransitionError("expected active Boss or a fully resolved Boss disable")


def _mark_disabled(run: HeadlessRunState) -> HeadlessRunState:
    next_run = run.copy()
    if next_run.public.blind is None:
        raise HeadlessTransitionError("Boss disable requires authoritative blind state")
    next_run.public.blind.disabled = True
    return next_run


def _disable_requirement_boss(run: HeadlessRunState, divisor: int) -> HeadlessRunState:
    """Mirror Wall/Violet ``self.chips = self.chips / divisor`` exactly.

    The headless public model keeps the active target in both ``blind_score`` and
    ``Blind.requirement``. Keep those two representations synchronized. Current
    environment state intentionally requires exact integer blind targets, so a
    non-divisible target fails closed instead of widening the schema to floats.
    """
    state = run.public
    requirement = getattr(state.blind, "requirement", None)
    if (
        isinstance(requirement, bool)
        or not isinstance(requirement, int)
        or requirement < 0
        or isinstance(state.blind_score, bool)
        or not isinstance(state.blind_score, int)
        or state.blind_score < 0
    ):
        raise HeadlessTransitionError(
            "requirement Boss disable requires exact nonnegative integer targets"
        )
    if requirement != state.blind_score:
        raise HeadlessTransitionError(
            "requirement Boss disable requires synchronized active target state"
        )
    if requirement % divisor != 0:
        raise HeadlessTransitionError(
            "requirement Boss disable target is not exactly divisible"
        )

    next_run = run.copy()
    next_state = next_run.public
    restored = requirement // divisor
    next_state.blind.requirement = restored
    next_state.blind_score = restored
    next_state.blind.disabled = True
    return next_run


def disable_supported_boss(
    run: HeadlessRunState,
    *,
    pre_deal: bool = False,
) -> HeadlessRunState:
    """Apply one source-exact ``Blind:disable`` for the currently owned Boss set.

    ``pre_deal=True`` is the Chicot setting-blind timing: the disable event runs
    before the later ``DRAW_TO_HAND``/``nr{ante}`` shuffle event. The Manacle path
    is exact only when the retained physical pre-blind deck can be proved; its
    resource owner fails closed otherwise.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.blind is None:
        raise HeadlessTransitionError("Boss disable requires authoritative blind state")
    if not state.boss_name:
        raise HeadlessTransitionError("Boss disable requires authoritative boss name")
    if bool(getattr(state.blind, "disabled", False)):
        raise HeadlessTransitionError("Boss blind is already disabled")

    name = state.boss_name

    if name in _REQUIREMENT_DISABLE_DIVISORS:
        return _disable_requirement_boss(run, _REQUIREMENT_DISABLE_DIVISORS[name])

    if name in {"The Water", "The Needle"}:
        restored = disable_resource_boss(run)
        return _mark_disabled(restored)

    if name == "The Manacle":
        restored = disable_resource_boss(run, pre_deal=pre_deal)
        return _mark_disabled(restored)

    if name in _STATIC_SUIT_BOSSES:
        cleared = clear_static_suit_boss_debuff(run)
        return _mark_disabled(cleared)

    if name == "The Plant":
        cleared = clear_plant_face_debuff(run)
        return _mark_disabled(cleared)

    if name == "The Pillar":
        cleared = clear_pillar_history_debuff(run)
        return _mark_disabled(cleared)

    if name == "Verdant Leaf":
        return clear_verdant_leaf_debuff(run)

    if name in FACING_BOSS_NAMES:
        # Lazy import avoids the blind-start / round-lifecycle dependency cycle.
        from games.balatro.env.boss_facing import clear_facing_boss_hand

        cleared = clear_facing_boss_hand(run)
        return _mark_disabled(cleared)

    if name == "Cerulean Bell":
        cleared = clear_cerulean_bell_forced_selection(run)
        return _mark_disabled(cleared)

    if name == "Amber Acorn":
        return disable_amber_acorn(run)

    if name == "Crimson Heart":
        return disable_crimson_heart(run)

    if name in {"The Eye", "The Mouth"}:
        disabled = _mark_disabled(run)
        disabled.public.boss_blind_hands.clear()
        disabled.public.boss_blind_only_hand = None
        return disabled

    if name in _SUPPORTED_SIMPLE_DISABLE_BOSSES:
        return _mark_disabled(run)

    raise HeadlessTransitionError(
        f"Boss disable is not exactly owned for {name!r} at this boundary"
    )
