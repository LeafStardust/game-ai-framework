"""Exact vanilla Boss-pool selection for Red/White normal-mode R2 progression.

This module owns the source ``get_new_boss()`` path after prescribed/forced-Boss
shortcuts are excluded.  Vanilla builds an eligible keyed table, removes banned
keys, keeps only Bosses with the minimum historical use count, then calls
``pseudorandom_element(..., pseudoseed('boss'))``.  Because the keyed table has
no ``sort_id`` values, ``pseudorandom_element`` sorts the surviving Boss keys
lexicographically before one inclusive LuaJIT integer draw.

Boss selection state is simulator-private.  It must not be reconstructed from
which Bosses happened to appear in policy-visible observations.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from games.balatro.env.transition import HeadlessRunState


@dataclass(frozen=True)
class BossMetadata:
    key: str
    name: str
    min_ante: int
    showdown: bool = False
    multiplier: int = 2


# Pinned to vanilla ``G.P_BLINDS`` at the repository's source-audit commit.
# ``boss.max`` is intentionally absent: vanilla ``get_new_boss`` does not consult
# it.  Showdown selection is controlled only by ``showdown`` + ``win_ante``.
_BOSS_METADATA: tuple[BossMetadata, ...] = (
    BossMetadata("bl_arm", "The Arm", 2),
    BossMetadata("bl_club", "The Club", 1),
    BossMetadata("bl_eye", "The Eye", 3),
    BossMetadata("bl_final_acorn", "Amber Acorn", 10, True),
    BossMetadata("bl_final_bell", "Cerulean Bell", 10, True),
    BossMetadata("bl_final_heart", "Crimson Heart", 10, True),
    BossMetadata("bl_final_leaf", "Verdant Leaf", 10, True),
    BossMetadata("bl_final_vessel", "Violet Vessel", 10, True, 6),
    BossMetadata("bl_fish", "The Fish", 2),
    BossMetadata("bl_flint", "The Flint", 2),
    BossMetadata("bl_goad", "The Goad", 1),
    BossMetadata("bl_head", "The Head", 1),
    BossMetadata("bl_hook", "The Hook", 1),
    BossMetadata("bl_house", "The House", 2),
    BossMetadata("bl_manacle", "The Manacle", 1),
    BossMetadata("bl_mark", "The Mark", 2),
    BossMetadata("bl_mouth", "The Mouth", 2),
    BossMetadata("bl_needle", "The Needle", 2),
    BossMetadata("bl_ox", "The Ox", 6),
    BossMetadata("bl_pillar", "The Pillar", 1),
    BossMetadata("bl_plant", "The Plant", 4),
    BossMetadata("bl_psychic", "The Psychic", 1),
    BossMetadata("bl_serpent", "The Serpent", 5),
    BossMetadata("bl_tooth", "The Tooth", 3),
    BossMetadata("bl_wall", "The Wall", 2, multiplier=4),
    BossMetadata("bl_water", "The Water", 2),
    BossMetadata("bl_wheel", "The Wheel", 2),
    BossMetadata("bl_window", "The Window", 1),
)

BOSS_METADATA_BY_KEY = {meta.key: meta for meta in _BOSS_METADATA}
BOSS_KEY_BY_NAME = {meta.name: meta.key for meta in _BOSS_METADATA}
ALL_BOSS_KEYS = frozenset(BOSS_METADATA_BY_KEY)
VANILLA_BOSS_NAMES = tuple(meta.name for meta in _BOSS_METADATA)
FACING_BOSS_NAMES = frozenset({"The House", "The Wheel", "The Mark", "The Fish"})
REQUIREMENT_ONLY_BOSS_NAMES = frozenset({"The Wall", "Violet Vessel"})


class BossSelectionError(ValueError):
    """Raised when exact vanilla Boss selection cannot be performed."""


def _fresh_usage_counts() -> dict[str, int]:
    # Vanilla ``Game:init_game_object`` initializes every ``G.P_BLINDS`` Boss to
    # zero, including showdown Bosses.
    return {key: 0 for key in sorted(ALL_BOSS_KEYS)}


@dataclass
class BossSelectionState:
    """Simulator-private state consumed by vanilla ``get_new_boss``."""

    usage_counts: dict[str, int] = field(default_factory=_fresh_usage_counts)
    banned_keys: frozenset[str] = field(default_factory=frozenset)
    win_ante: int = 8

    def __post_init__(self) -> None:
        if not isinstance(self.usage_counts, dict):
            raise BossSelectionError("usage_counts must be a dictionary")
        if set(self.usage_counts) != ALL_BOSS_KEYS:
            raise BossSelectionError(
                "usage_counts must contain every vanilla Boss key exactly once"
            )
        for key, value in self.usage_counts.items():
            if not isinstance(key, str):
                raise BossSelectionError("Boss usage keys must be strings")
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise BossSelectionError(
                    "Boss usage counts must be exact nonnegative integers"
                )
        if not isinstance(self.banned_keys, frozenset):
            raise BossSelectionError("banned_keys must be a frozenset")
        if any(not isinstance(key, str) for key in self.banned_keys):
            raise BossSelectionError("banned_keys must contain only strings")
        if isinstance(self.win_ante, bool) or not isinstance(self.win_ante, int):
            raise BossSelectionError("win_ante must be an exact integer")
        if self.win_ante <= 0:
            raise BossSelectionError("win_ante must be positive")


@dataclass(frozen=True)
class BossSelectionResult:
    boss_key: str
    boss_name: str


def red_white_boss_requirement(boss_name: str, ante: int) -> int:
    """Return the exact selected Boss target through the Ante-8 objective."""
    from games.balatro.env.blind_requirement import red_white_base_blind_amount

    key = BOSS_KEY_BY_NAME.get(boss_name)
    if key is None:
        raise BossSelectionError("Boss requirement needs a vanilla Boss identity")
    return red_white_base_blind_amount(ante) * BOSS_METADATA_BY_KEY[key].multiplier


def require_active_requirement_only_boss_state(run: "HeadlessRunState") -> None:
    """Require the exact active target owned by Wall/Violet's sole mechanic."""
    from games.balatro.blinds.blind import BlindType
    from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError

    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    blind = state.blind
    name = str(getattr(state, "boss_name", "") or "")
    if (
        name not in REQUIREMENT_ONLY_BOSS_NAMES
        or blind is None
        or getattr(blind, "type", None) is not BlindType.BOSS
    ):
        raise HeadlessTransitionError(
            "requirement-only Boss state requires its audited active Boss"
        )
    expected = red_white_boss_requirement(name, state.ante)
    requirement = getattr(blind, "requirement", None)
    blind_score = getattr(state, "blind_score", None)
    if (
        isinstance(requirement, bool)
        or not isinstance(requirement, int)
        or requirement != expected
        or isinstance(blind_score, bool)
        or not isinstance(blind_score, int)
        or blind_score != expected
        or run.boss_hands_sub is not None
        or run.boss_discards_sub is not None
        or run.boss_hand_size_sub is not None
    ):
        raise HeadlessTransitionError(
            "requirement-only Boss state requires its exact active target state"
        )


def _eligible_keys(state: BossSelectionState, ante: int) -> list[str]:
    # Vanilla deliberately clamps only the ordinary-Boss minimum-Ante test to 1.
    # The literal Ante is still used by the showdown tests, so Hieroglyph /
    # Petroglyph Ante 0 and negative values must reach this function unchanged.
    effective_ante = max(1, ante)
    eligible: list[str] = []
    for meta in _BOSS_METADATA:
        if meta.key in state.banned_keys:
            continue
        if not meta.showdown:
            if (
                meta.min_ante <= effective_ante
                and (effective_ante % state.win_ante != 0 or ante < 2)
            ):
                eligible.append(meta.key)
        elif ante % state.win_ante == 0 and ante >= 2:
            eligible.append(meta.key)

    if not eligible:
        raise BossSelectionError("Boss pool has no eligible Bosses")

    minimum_use = min(state.usage_counts[key] for key in eligible)
    # Vanilla ``pseudorandom_element`` sorts string table keys before drawing.
    return sorted(
        key for key in eligible if state.usage_counts[key] == minimum_use
    )


def reroll_retained_boss(run: "HeadlessRunState") -> "HeadlessRunState":
    """Share the vanilla boss stream and once-per-Ante flag with Boss Tag."""
    from games.balatro.env.transition import HeadlessTransitionError

    selection = run.require_boss_selection_state()
    try:
        result, updated, boss = select_normal_boss(run, selection, ante=run.public.ante)
    except BossSelectionError as exc:
        raise HeadlessTransitionError(str(exc)) from exc
    result.boss_selection_state = updated
    progression = result.require_blind_progression_state()
    progression.boss_name = boss.boss_name
    progression.boss_rerolled = True
    return result


def can_reroll_boss_exact(run: "HeadlessRunState") -> bool:
    """Validate the visible choice and funds without sampling the replacement."""
    from games.balatro.blinds.blind import BlindType
    from games.balatro.env.transition import can_afford_shop_price
    from games.balatro.env.voucher_capabilities import blind_start_vouchers_are_exact

    state = run.public
    progression = run.blind_progression_state
    selection = run.boss_selection_state
    if (
        state.phase != "BLIND_SELECT" or state.shop_active or state.hand
        or state.deck_name != "RED" or state.stake_name != "WHITE"
        or progression is None or selection is None or state.blind is None
        or state.vouchers_observed is not True or not blind_start_vouchers_are_exact(state)
        or "v_directors_cut" not in state.vouchers
        or type(progression.boss_rerolled) is not bool
        or (progression.boss_rerolled and "v_retcon" not in state.vouchers)
        or type(state.money) is not int or not can_afford_shop_price(state, 10)
        or type(state.ante) is not int or progression.blind_ante != state.ante
        or not run.pending_tags_are_exact()
    ):
        return False
    if not isinstance(selection, BossSelectionState):
        return False
    try:
        BossSelectionState(selection.usage_counts, selection.banned_keys, selection.win_ante)
    except BossSelectionError:
        return False
    blind = {BlindType.SMALL: "Small", BlindType.BIG: "Big", BlindType.BOSS: "Boss"}.get(state.blind.type)
    key = BOSS_KEY_BY_NAME.get(progression.boss_name)
    if (
        not blind or progression.blind_on_deck != blind or progression.status_for(blind) != "Select"
        or key is None or selection.usage_counts.get(key, 0) < 1
        or state.boss_name != (progression.boss_name if blind == "Boss" else None)
    ):
        return False
    try:
        return bool(_eligible_keys(selection, state.ante))
    except BossSelectionError:
        return False


def reroll_boss_exact(run: "HeadlessRunState") -> "HeadlessRunState":
    from games.balatro.blinds.blind import BlindType
    from games.balatro.env.blind_progression import project_retained_boss_choice
    from games.balatro.env.transition import HeadlessTransitionError

    if not can_reroll_boss_exact(run):
        raise HeadlessTransitionError("Boss reroll requires exact choice, Voucher authority and $10")
    result = reroll_retained_boss(run)
    result.public.money -= 10
    if result.public.blind.type is BlindType.BOSS:
        project_retained_boss_choice(result)
    return result


def select_normal_boss(
    run: "HeadlessRunState",
    selection_state: BossSelectionState,
    *,
    ante: int,
) -> tuple["HeadlessRunState", BossSelectionState, BossSelectionResult]:
    """Select one exact Boss through vanilla's normal ``get_new_boss`` path.

    Prescribed Bosses and the global debug ``FORCE_BOSS`` shortcut are outside
    Red/White normal-mode ownership and are intentionally not represented here.
    The input run/RNG and usage state are never mutated.
    """
    from games.balatro.env.transition import HeadlessRunState

    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if not isinstance(selection_state, BossSelectionState):
        raise TypeError("selection_state must be BossSelectionState")
    if isinstance(ante, bool) or not isinstance(ante, int):
        raise BossSelectionError("ante must be an exact integer")

    candidates = _eligible_keys(selection_state, ante)
    next_run = run.copy()
    next_selection = deepcopy(selection_state)
    index = next_run.rng.pseudorandom_element_index(len(candidates), "boss")
    boss_key = candidates[index]
    next_selection.usage_counts[boss_key] += 1
    metadata = BOSS_METADATA_BY_KEY[boss_key]
    return (
        next_run,
        next_selection,
        BossSelectionResult(boss_key=boss_key, boss_name=metadata.name),
    )
