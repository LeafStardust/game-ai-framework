"""Exact Voucher selection through the admitted vanilla source pools.

Vanilla obtains an authoritative source-position pool from
``get_current_pool('Voucher')``. Every original Voucher position remains present
as either its center key or ``UNAVAILABLE``. If every original position is
unavailable, vanilla replaces the pool with Blank Voucher. The Tag path can
use that fallback when its immutable metadata is retained.

Normal run Voucher selection performs ``pseudorandom_element`` with
``pseudoseed('Voucher')`` and retries unavailable positions with
``Voucher_resample2``, ``Voucher_resample3``, etc. Voucher Tag uses
``Voucher_fromtag`` and excludes current shop offers in place.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_UNAVAILABLE = "UNAVAILABLE"
_NORMAL_POOL_KEY = "Voucher"
_TAG_POOL_KEY = "Voucher_fromtag"
_OBSERVED_RECORD_FIELDS = {
    "key",
    "cost",
    "unlocked",
    "requires",
    "no_pool_flag",
    "yes_pool_flag",
    "eligible",
}


@dataclass(frozen=True)
class NormalVoucherPoll:
    run: HeadlessRunState
    center_key: str
    resamples: int


def _validated_voucher_pool(pool: Sequence[str]) -> tuple[str, ...]:
    if isinstance(pool, (str, bytes)) or not isinstance(pool, Sequence):
        raise HeadlessTransitionError("authoritative Voucher pool must be a sequence")
    if not pool:
        raise HeadlessTransitionError("authoritative Voucher pool cannot be empty")

    result: list[str] = []
    available = 0
    seen: set[str] = set()
    for value in pool:
        if not isinstance(value, str) or not value:
            raise HeadlessTransitionError("Voucher pool positions must be nonempty strings")
        if value == _UNAVAILABLE:
            result.append(value)
            continue
        if not value.startswith("v_"):
            raise HeadlessTransitionError("Voucher pool contains a non-Voucher center key")
        if value in seen:
            raise HeadlessTransitionError("Voucher pool contains duplicate available center keys")
        seen.add(value)
        available += 1
        result.append(value)

    # A raw position list cannot establish Blank metadata. Only an observed
    # catalogue can supply vanilla's exhausted Voucher fallback.
    if available == 0:
        raise HeadlessTransitionError(
            "Voucher pool must contain an available/fallback center; "
            "all-ineligible input requires vanilla Blank Voucher fallback"
        )
    return tuple(result)


def voucher_pool_from_observed_state(run: HeadlessRunState) -> tuple[str, ...]:
    """Build vanilla Voucher/UNAVAILABLE positions from canonical public state.

    Validation is deliberately complete before callers copy or advance RNG. A
    malformed, missing, partial or all-ineligible catalogue is therefore a
    zero-side-effect failure boundary.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.voucher_generation_pool_observed is not True:
        raise HeadlessTransitionError("authoritative Voucher generation pool is unobserved")
    records = state.voucher_generation_pool
    if not isinstance(records, list) or not records:
        raise HeadlessTransitionError("authoritative Voucher generation pool is empty")

    positions: list[str] = []
    seen: set[str] = set()
    for record in records:
        if not isinstance(record, dict) or set(record) != _OBSERVED_RECORD_FIELDS:
            raise HeadlessTransitionError("Voucher generation catalogue record is malformed")
        key = record.get("key")
        if not isinstance(key, str) or not key.startswith("v_") or key in seen:
            raise HeadlessTransitionError("Voucher generation catalogue key is invalid")
        seen.add(key)
        cost = record.get("cost")
        if type(cost) is not int or cost < 0:
            raise HeadlessTransitionError("Voucher generation catalogue cost is invalid")
        unlocked = record.get("unlocked")
        if unlocked is not None and not isinstance(unlocked, bool):
            raise HeadlessTransitionError("Voucher generation catalogue unlock state is invalid")
        requires = record.get("requires")
        if not isinstance(requires, list):
            raise HeadlessTransitionError("Voucher generation catalogue requirements are invalid")
        if any(not isinstance(value, str) or not value.startswith("v_") for value in requires):
            raise HeadlessTransitionError("Voucher generation catalogue requirement key is invalid")
        if len(requires) != len(set(requires)):
            raise HeadlessTransitionError("Voucher generation catalogue requirements contain duplicates")
        for field in ("no_pool_flag", "yes_pool_flag"):
            value = record.get(field)
            if value is not None and (not isinstance(value, str) or not value):
                raise HeadlessTransitionError("Voucher generation catalogue pool flag is invalid")
        eligible = record.get("eligible")
        if not isinstance(eligible, bool):
            raise HeadlessTransitionError("Voucher generation catalogue eligibility is invalid")
        positions.append(key if eligible else _UNAVAILABLE)

    if all(position == _UNAVAILABLE for position in positions):
        # common_events.lua get_current_pool uses a single Blank even if used.
        if "v_blank" not in seen:
            raise HeadlessTransitionError("Voucher pool has no available/fallback metadata")
        return ("v_blank",)
    return _validated_voucher_pool(positions)


def poll_normal_voucher_key(
    run: HeadlessRunState,
    pool: Sequence[str],
) -> NormalVoucherPoll:
    """Select the exact normal current-round Voucher from a canonical source pool."""
    return _poll_voucher_key(run, pool, _NORMAL_POOL_KEY)


def _poll_voucher_key(
    run: HeadlessRunState, pool: Sequence[str], pool_key: str,
) -> NormalVoucherPoll:
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    validated = _validated_voucher_pool(pool)

    # Validate before copying/advancing RNG so malformed observed catalogues are
    # a zero-side-effect failure boundary.
    next_run = run.copy()
    index = next_run.rng.pseudorandom_element_index(len(validated), pool_key)
    center = validated[index]
    source_it = 1
    resamples = 0
    while center == _UNAVAILABLE:
        source_it += 1
        resamples += 1
        index = next_run.rng.pseudorandom_element_index(
            len(validated),
            f"{pool_key}_resample{source_it}",
        )
        center = validated[index]

    return NormalVoucherPoll(
        run=next_run,
        center_key=center,
        resamples=resamples,
    )


def poll_observed_normal_voucher_key(run: HeadlessRunState) -> NormalVoucherPoll:
    """Select a normal Voucher directly from the strict observed catalogue."""
    return poll_normal_voucher_key(run, voucher_pool_from_observed_state(run))


def reserve_round_voucher(run: HeadlessRunState) -> HeadlessRunState:
    """Roll at new-game setup or Boss defeat, before the following shops."""
    poll = poll_observed_normal_voucher_key(run)
    poll.run.round_voucher = (poll.center_key,)
    return poll.run


def validate_round_voucher(run: HeadlessRunState) -> None:
    selection = run.round_voucher
    if type(selection) is not tuple or len(selection) > 1:
        raise HeadlessTransitionError("invalid retained round Voucher")
    if selection:
        pool = voucher_pool_from_observed_state(run)
        if type(selection[0]) is not str or selection[0] not in pool or selection[0] == _UNAVAILABLE:
            raise HeadlessTransitionError("retained round Voucher is outside the observed pool")


def poll_observed_tag_voucher_key(run: HeadlessRunState) -> NormalVoucherPoll:
    """Poll the Tag stream after suppressing offers already visible in this shop."""
    pool = voucher_pool_from_observed_state(run)
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("Voucher Tag requires active SHOP")
    visible = {getattr(item, "center_key", None) for item in state.shop_vouchers}
    if any(not isinstance(key, str) or not key.startswith("v_") for key in visible):
        raise HeadlessTransitionError("Voucher Tag requires exact visible Voucher centers")
    eligible = tuple(_UNAVAILABLE if key in visible else key for key in pool)
    if all(key == _UNAVAILABLE for key in eligible):
        if not any(record["key"] == "v_blank" for record in state.voucher_generation_pool):
            raise HeadlessTransitionError("Voucher Tag pool has no available/fallback metadata")
        eligible = ("v_blank",)
    return _poll_voucher_key(run, eligible, _TAG_POOL_KEY)
