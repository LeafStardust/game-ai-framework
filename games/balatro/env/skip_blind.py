"""Exact fail-closed headless SKIP_BLIND transition slices.

Vanilla acquires the displayed Tag, increments the run skip count, marks the
current non-Boss blind Skipped, advances to the next blind choice, notifies
Jokers, and applies Tag contexts.  This owner exposes only outcomes whose entire
reachable mutation is currently exact. Unsupported Tags stay outside the mask.
"""

from __future__ import annotations

from copy import deepcopy

from games.balatro.jokers.throwback import ThrowbackJoker
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_progression import project_retained_boss_choice
from games.balatro.env.blind_requirement import red_white_base_blind_amount
from games.balatro.env.boss_selection import (
    BOSS_KEY_BY_NAME,
    reroll_retained_boss,
)
from games.balatro.env.observation_encoding import MAX_OWNED_CARDS, MAX_SHOP_VOUCHERS
from games.balatro.env.pack import PACK_TAG_KEYS, open_pending_tag_pack_exact
from games.balatro.env.shop_joker_generation import apply_top_up_exact
from games.balatro.env.tag_selection import (
    JUGGLE_HAND_SIZE, SHOP_EDITION_TAGS, TagProfileState, acquire_double_tag,
)
from games.balatro.hand import PokerHand, increase_hand_level
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


SUPPORTED_IMMEDIATE_SKIP_TAGS = frozenset(
    {"tag_economy", "tag_skip", "tag_handy", "tag_garbage"}
)


def offered_tag_payout(run: HeadlessRunState) -> int | None:
    """Return the visible variable cash amount for one copy of the offered Tag."""
    state = run.public
    if state.phase != "BLIND_SELECT":
        return None
    tag = getattr(state.blind, "tag_key", None)
    if tag == "tag_skip":
        return 5 * (run.skips + 1)
    if tag == "tag_handy":
        return run.hands_played
    if tag == "tag_garbage":
        return run.unused_discards
    return None


def offered_orbital_hand(run: HeadlessRunState) -> str | None:
    """Expose a retained Orbital target only at its matching blind choice."""
    state = run.public
    progression = run.blind_progression_state
    if (
        state.phase != "BLIND_SELECT"
        or progression is None
        or progression.blind_ante != state.ante
        or getattr(state.blind, "tag_key", None) != "tag_orbital"
    ):
        return None
    if state.blind.type is BlindType.SMALL and progression.small_tag == "tag_orbital":
        return progression.small_orbital_hand
    if state.blind.type is BlindType.BIG and progression.big_tag == "tag_orbital":
        return progression.big_orbital_hand
    return None


def skip_blind_exact(
    run: HeadlessRunState, *, charm_variant: int | None = None, meteor_variant: int | None = None,
) -> HeadlessRunState:
    """Skip a Small or Big Blind carrying an owned Tag.

    Every pending Double Tag queues one copy before the immediate
    pass. The next blind choice must already be retained.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    state = run.public
    if state.phase != "BLIND_SELECT":
        raise HeadlessTransitionError("SKIP_BLIND requires BLIND_SELECT phase")
    if state.blind is None or state.blind.type not in {BlindType.SMALL, BlindType.BIG}:
        raise HeadlessTransitionError(
            "exact SKIP_BLIND requires Small or Big Blind"
        )
    if state.boss_name is not None:
        raise HeadlessTransitionError("ordinary SKIP_BLIND cannot carry Boss state")
    if "tag_ethereal" in run.tags or not run.pending_tags_are_exact():
        raise HeadlessTransitionError(
            "exact SKIP_BLIND does not yet own pre-existing active Tags"
        )
    if isinstance(state.money, bool) or not isinstance(state.money, int):
        raise HeadlessTransitionError("SKIP_BLIND requires exact integer money")

    tag_key = getattr(state.blind, "tag_key", None)
    if charm_variant is not None and tag_key != "tag_charm":
        raise HeadlessTransitionError("Charm variant authority requires a Charm Tag skip")
    if meteor_variant is not None and tag_key != "tag_meteor":
        raise HeadlessTransitionError("Meteor variant authority requires a Meteor Tag skip")
    deferred = {
        "tag_investment", "tag_juggle", "tag_d_six", "tag_coupon", "tag_voucher",
        "tag_uncommon", "tag_rare", *PACK_TAG_KEYS, *SHOP_EDITION_TAGS,
    }
    if run.tag_pack_variants:
        from games.balatro.env.pack import validate_tag_pack_variants
        validate_tag_pack_variants(run)
        if charm_variant is not None or meteor_variant is not None:
            raise HeadlessTransitionError("conflicting Tag variant authority")
        deferred.add(tag_key)
    if charm_variant is not None:
        deferred.add("tag_charm")
    if meteor_variant is not None:
        deferred.add("tag_meteor")
    if tag_key not in deferred | {"tag_double", "tag_orbital", "tag_boss", "tag_top_up"} | SUPPORTED_IMMEDIATE_SKIP_TAGS:
        raise HeadlessTransitionError(
            f"SKIP_BLIND Tag outcome is not exact: {tag_key!r}"
        )
    payout = offered_tag_payout(run)
    if tag_key in {"tag_handy", "tag_garbage"} and payout is None:
        raise HeadlessTransitionError(f"SKIP_BLIND requires exact run counter for {tag_key}")
    orbital_hand = offered_orbital_hand(run) if tag_key == "tag_orbital" else None
    if tag_key == "tag_orbital":
        from games.balatro.env.orbital import validate_presented_orbital_choices
        validate_presented_orbital_choices(run)
        if not isinstance(orbital_hand, str) or orbital_hand not in PokerHand.__members__:
            raise HeadlessTransitionError("SKIP_BLIND requires an exact retained Orbital target")
        level = state.hand_levels.get(orbital_hand)
        if type(level) is not int or level < 1:
            raise HeadlessTransitionError("SKIP_BLIND requires an exact retained Orbital target")

    progression = run.require_blind_progression_state()
    if progression.blind_ante != state.ante:
        raise HeadlessTransitionError(
            "SKIP_BLIND public Ante conflicts with private progression"
        )
    current = state.blind.type.value.title()
    if progression.blind_on_deck != current or progression.status_for(current) != "Select":
        raise HeadlessTransitionError(
            "SKIP_BLIND requires selected ordinary private progression"
        )
    small = current == "Small"
    if (progression.small_tag if small else progression.big_tag) != tag_key:
        raise HeadlessTransitionError(
            "SKIP_BLIND public Tag conflicts with private progression"
        )
    if small and (not progression.big_tag or progression.big_status != "Upcoming"):
        raise HeadlessTransitionError(
            "SKIP_BLIND requires the generated next Big Blind Tag"
        )
    if not small and (
        progression.small_status not in {"Defeated", "Skipped", "Hide"}
        or progression.boss_status != "Upcoming"
    ):
        raise HeadlessTransitionError("Big SKIP_BLIND requires exact Boss progression")

    next_run = run.copy()
    next_progression = deepcopy(progression)
    successor = "Big" if small else "Boss"
    next_progression.set_status(current, "Skipped")
    next_progression.set_status(successor, "Select")
    next_progression.blind_on_deck = successor
    next_run.blind_progression_state = next_progression
    next_run.validate_usage_growth()
    next_run.skips += 1
    for joker in next_run.public.jokers:
        if type(joker) is ThrowbackJoker:
            next_run.initialize_usage_growth(joker)

    next_state = next_run.public
    if tag_key == "tag_double":
        # Vanilla Double ignores a newly added Double.
        acquire_double_tag(next_run)
    else:
        payout_count = 1 + next_run.tags.count("tag_double")
        next_run.tags = [tag for tag in next_run.tags if tag != "tag_double"]
        if tag_key in deferred:
            if tag_key == "tag_voucher" and (
                next_run.tags.count("tag_voucher") + payout_count >= MAX_SHOP_VOUCHERS
            ):
                raise HeadlessTransitionError("Voucher Tag exceeds the supported shop slots")
            if tag_key == "tag_juggle" and state.hand_size + JUGGLE_HAND_SIZE * (
                next_run.tags.count("tag_juggle") + payout_count
            ) > MAX_OWNED_CARDS:
                raise HeadlessTransitionError("Juggle exceeds the supported hand capacity")
            profile = next_run.require_tag_profile_state()
            next_run.tags.extend([tag_key] * payout_count)
            next_run.tag_profile_state = TagProfileState(
                profile.discovered_center_keys | {tag_key}
            )
        elif tag_key == "tag_orbital":
            increase_hand_level(next_state, orbital_hand, 3 * payout_count)
        elif tag_key == "tag_top_up":
            profile = next_run.require_tag_profile_state()
            next_run.tag_profile_state = TagProfileState(
                profile.discovered_center_keys | {tag_key}
            )
            next_run = apply_top_up_exact(next_run, payout_count)
            next_state = next_run.public
        elif tag_key == "tag_boss":
            selection = next_run.require_boss_selection_state()
            boss_key = BOSS_KEY_BY_NAME.get(next_progression.boss_name)
            if boss_key is None or selection.usage_counts[boss_key] < 1:
                raise HeadlessTransitionError("Boss Tag requires an exact retained Boss choice")
            profile = next_run.require_tag_profile_state()
            next_run.tag_profile_state = TagProfileState(
                profile.discovered_center_keys | {tag_key}
            )
            # Vanilla's reroll callback starts another blind-choice pass.
            # Each Double copy rerolls through the same stream and usage pool.
            for _ in range(payout_count):
                next_run = reroll_retained_boss(next_run)
                next_progression = next_run.require_blind_progression_state()
            next_state = next_run.public
        elif tag_key == "tag_economy":
            # Each copy reads the balance left by the prior payout.
            for _ in range(payout_count):
                next_state.money += min(40, max(0, next_state.money))
        else:
            next_state.money += payout_count * payout
    if not small:
        project_retained_boss_choice(next_run)
        next_state.blind_score = 0
    else:
        next_requirement = red_white_base_blind_amount(state.ante) * 3 // 2
        next_state.blind_score = next_requirement
        next_state.blind = Blind(
            BlindType.BIG,
            next_requirement,
            reward=4,
            tag_key=next_progression.big_tag,
        )
    if tag_key in PACK_TAG_KEYS or tag_key in {"tag_charm", "tag_meteor"}:
        return open_pending_tag_pack_exact(
            next_run, charm_variant=charm_variant, meteor_variant=meteor_variant,
        )
    return next_run


def can_skip_blind_exact(run: HeadlessRunState) -> bool:
    """Return exact legality without mutating public/private/RNG state."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    try:
        skip_blind_exact(run)
    except HeadlessTransitionError:
        return False
    return True
