"""Canonical-state bridge into exact R2 shop Joker identity RNG.

Dynamic eligibility is observed/translated into :class:`BalatroState`. The RNG
owner in ``shop_generation`` deliberately accepts only explicit eligible keys.
This module is the narrow adapter between those two existing contracts; it does
not reimplement pool filtering or identity RNG.

The whole canonical catalogue is validated before any rarity is consumed. Each
record also carries the exact immutable center ``cost`` needed by the downstream
``Card:set_cost`` boundary.
"""

from __future__ import annotations

from games.balatro.env.joker_centers import joker_rarity_id, vanilla_joker_pool
from games.balatro.env.shop_generation import (
    ShopJokerCenterPoll,
    poll_base_shop_joker_center,
)
from games.balatro.jokers.showman import showman_active as _showman_present
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


_REQUIRED_RARITY_KEYS = ("1", "2", "3", "4")
_VANILLA_JOKER_KEYS = frozenset(
    key
    for rarity in (1, 2, 3, 4)
    for key in vanilla_joker_pool(rarity)
)


def _visible_joker_record(run: HeadlessRunState, item) -> dict:
    center_key = getattr(item, "center_key", None) or getattr(item, "center", None)
    if not isinstance(center_key, str) or center_key not in _VANILLA_JOKER_KEYS:
        raise HeadlessTransitionError("visible shop Joker center is not pinned")

    raw_rarity = getattr(item, "rarity", None)
    if isinstance(raw_rarity, str):
        raw_rarity = raw_rarity.title()
    try:
        rarity = joker_rarity_id(raw_rarity)
    except (TypeError, ValueError) as exc:
        raise HeadlessTransitionError("visible shop Joker rarity is not exact") from exc

    raw_base_cost = getattr(item, "base_cost", None)
    if type(raw_base_cost) is int and raw_base_cost >= 0:
        base_cost = raw_base_cost
    elif (
        isinstance(raw_base_cost, float)
        and raw_base_cost.is_integer()
        and raw_base_cost >= 0
    ):
        base_cost = int(raw_base_cost)
    else:
        # Compatibility for already-captured checkpoints which predate direct
        # Card.base_cost observation. Only a unique inverse is exact; discounted
        # or minimum-price ambiguity remains fail-closed.
        from games.balatro.env.shop_pricing import vanilla_card_cost

        price = getattr(item, "price", None)
        if price is None:
            price = getattr(item, "cost", None)
        if isinstance(price, float) and price.is_integer():
            price = int(price)
        edition = getattr(item, "edition", None)
        if isinstance(edition, str):
            edition = edition.title()
        candidates = [
            candidate
            for candidate in range(21)
            if vanilla_card_cost(
                candidate,
                edition=edition,
                inflation=run.public.shop_inflation,
                discount_percent=run.public.shop_discount_percent,
            )
            == price
        ] if type(price) is int and price >= 0 else []
        if len(candidates) != 1:
            raise HeadlessTransitionError("visible shop Joker base cost is not exact")
        base_cost = candidates[0]

    return {
        "rarity": rarity,
        "key": center_key,
        "cost": base_cost,
        # Ordinary shop generation cannot create a locked non-Legendary Joker.
        # Visibility therefore proves this dynamic predicate was true.
        "unlocked": rarity != 4,
        "no_pool_flag": "gros_michel_extinct" if center_key == "j_gros_michel" else None,
        "yes_pool_flag": "gros_michel_extinct" if center_key == "j_cavendish" else None,
    }


def _ordered_joker_records(rarity: int, records_by_key: dict[str, dict]) -> list[dict]:
    return [
        dict(records_by_key[key])
        for key in vanilla_joker_pool(rarity)
        if key in records_by_key
    ]


def restore_removed_shop_jokers_to_generation_pool(
    run: HeadlessRunState,
    removed_jokers,
    *, retained_offers=(),
) -> HeadlessRunState:
    """Re-admit removed visible Jokers before ordinary reroll generation."""
    pools = _validate_observed_joker_generation_pools(run)
    next_run = run.copy()
    if _showman_present(run):
        return next_run

    next_run.public.joker_generation_pools = _restore_records(
        run, pools, (*run.public.jokers, *retained_offers), removed_jokers,
    )
    return next_run


def _restore_records(run, pools, retained, removed_jokers):
    owned_keys = {
        getattr(joker, "center_key", None) or getattr(joker, "center", None)
        for joker in retained
    }
    by_rarity = {
        rarity: {
            record["key"]: dict(record)
            for record in pools[str(rarity)]
        }
        for rarity in (1, 2, 3, 4)
    }
    for item in removed_jokers:
        record = _visible_joker_record(run, item)
        if record["key"] in owned_keys or (
            run.gros_michel_extinct and record["key"] == "j_gros_michel"
        ):
            continue
        by_rarity[record["rarity"]].setdefault(record["key"], record)

    return {
        str(rarity): _ordered_joker_records(rarity, by_rarity[rarity])
        for rarity in (1, 2, 3, 4)
    }


def restore_showman_pools(run: HeadlessRunState) -> None:
    """Lift visibility suppression only. Preserve all other eligibility rules."""
    from games.balatro.env.shop_consumable_generation_state import restore_showman_consumable_pool

    state = run.public
    offered = run.pack_choices if state.phase == "BUFFOON_PACK" else ()
    jokers = _restore_records(
        run, _validate_observed_joker_generation_pools(run), (),
        (*state.jokers, *state.shop_jokers, *offered),
    )
    consumables = restore_showman_consumable_pool(run)
    state.joker_generation_pools = jokers
    state.consumable_generation_pools = consumables


def update_showman_activity(before: HeadlessRunState, run: HeadlessRunState) -> HeadlessRunState:
    """Only a change in active Showman presence changes visible pool suppression."""
    from games.balatro.env.spectral_inventory import require_valid_held_spectrals, retain_showman_duplicates
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool

    if _showman_present(before) == _showman_present(run):
        return run
    if _showman_present(run):
        restore_showman_pools(run)
        return run
    require_valid_held_spectrals(before)
    retain_showman_duplicates(run)
    require_valid_held_spectrals(run)
    state = run.public
    offered = run.pack_choices if state.phase == "BUFFOON_PACK" else ()
    result = suppress_visible_shop_jokers_from_generation_pool(
        run, (*state.jokers, *state.shop_jokers, *offered),
    )
    return suppress_visible_shop_consumables_from_generation_pool(
        result, (*state.consumables, *state.shop_consumables),
    )


def record_gros_michel_extinction(run: HeadlessRunState) -> HeadlessRunState:
    """Persist extinction and switch the common pool before the next shop."""
    pools = _validate_observed_joker_generation_pools(run)
    if run.generated_center_discovered("j_cavendish") is None:
        raise HeadlessTransitionError("Gros Michel extinction requires exact profile authority")
    next_run = run.copy()
    next_run.gros_michel_extinct = True
    common = {record["key"]: record for record in pools["1"]}
    common.pop("j_gros_michel", None)
    if _showman_present(run) or not any(
        (getattr(item, "center_key", None) or getattr(item, "center", None)) == "j_cavendish"
        for item in (*run.public.jokers, *run.public.shop_jokers)
    ):
        common["j_cavendish"] = {
            "rarity": 1,
            "key": "j_cavendish",
            "cost": 4,
            "unlocked": True,
            "no_pool_flag": None,
            "yes_pool_flag": "gros_michel_extinct",
        }
    next_run.public.joker_generation_pools["1"] = _ordered_joker_records(1, common)
    return next_run


def suppress_visible_shop_jokers_from_generation_pool(
    run: HeadlessRunState,
    visible_jokers,
) -> HeadlessRunState:
    """Apply vanilla used_jokers suppression to newly visible shop Jokers."""
    pools = _validate_observed_joker_generation_pools(run)
    next_run = run.copy()
    if _showman_present(run):
        return next_run

    visible_keys = {
        _visible_joker_record(run, item)["key"]
        for item in visible_jokers
    }
    next_run.public.joker_generation_pools = {
        rarity: [
            dict(record)
            for record in pools[rarity]
            if record["key"] not in visible_keys
        ]
        for rarity in _REQUIRED_RARITY_KEYS
    }
    return next_run


def _validate_observed_joker_generation_pools(run: HeadlessRunState) -> dict[str, list[dict]]:
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    state = run.public
    if not state.joker_generation_pool_observed:
        raise HeadlessTransitionError("Joker generation pool is not authoritatively observed")

    pools = state.joker_generation_pools
    if not isinstance(pools, dict) or set(pools) != set(_REQUIRED_RARITY_KEYS):
        raise HeadlessTransitionError(
            "authoritative Joker generation pool must contain exact rarities 1 through 4"
        )

    seen_keys: set[str] = set()
    for rarity_key in _REQUIRED_RARITY_KEYS:
        records = pools[rarity_key]
        if not isinstance(records, list):
            raise HeadlessTransitionError(
                "authoritative Joker generation rarity pool must be a list"
            )
        rarity = int(rarity_key)
        for record in records:
            if not isinstance(record, dict):
                raise HeadlessTransitionError("Joker generation pool record must be a mapping")
            if type(record.get("rarity")) is not int or record["rarity"] != rarity:
                raise HeadlessTransitionError("Joker generation pool record rarity mismatch")

            key = record.get("key")
            if not isinstance(key, str) or not key:
                raise HeadlessTransitionError("Joker generation pool record has invalid center key")
            if key in seen_keys:
                raise HeadlessTransitionError("Joker generation pool contains duplicate center keys")
            seen_keys.add(key)

            cost = record.get("cost")
            if type(cost) is not int or cost < 0:
                raise HeadlessTransitionError(
                    "Joker generation pool record has invalid center cost"
                )

            unlocked = record.get("unlocked")
            if unlocked is not None and not isinstance(unlocked, bool):
                raise HeadlessTransitionError("Joker generation pool record has invalid unlocked state")
            for flag_name in ("no_pool_flag", "yes_pool_flag"):
                flag = record.get(flag_name)
                if flag is not None and (not isinstance(flag, str) or not flag):
                    raise HeadlessTransitionError(
                        f"Joker generation pool record has invalid {flag_name}"
                    )

    return pools


def resolved_joker_generation_pools(run: HeadlessRunState) -> dict[str, list[dict]]:
    """Apply unlocked enhancement gates using the PPO profile and permanent deck."""
    from games.balatro.env.ppo_training_profile import uses_ppo_generation_profile

    pools = _validate_observed_joker_generation_pools(run)
    # A retained record can prove an unlock. The matching enhancement
    # alone cannot. Filter the view without losing the unlock on the run.
    for rarity, key, enhancement, label in (
        ("2", "j_glass", "Glass", "Glass Joker"),
        ("1", "j_ticket", "Gold", "Golden Ticket"),
    ):
        offer = next((entry for entry in pools[rarity] if entry["key"] == key), None)
        if offer is None:
            continue
        deck = run.public.owned_deck
        if deck is None or offer.get("unlocked") is None:
            raise HeadlessTransitionError(f"{label} requires exact unlock and permanent deck state")
        if not offer["unlocked"] or not any(card.enhancement == enhancement for card in deck):
            pools = {**pools, rarity: [entry for entry in pools[rarity] if entry is not offer]}
    if not uses_ppo_generation_profile(run):
        return pools

    state = run.public
    if state.owned_deck is None:
        raise HeadlessTransitionError("Enhancement-gated Joker eligibility requires the permanent deck")
    baseline = {record["key"]: record for record in pools["2"]}
    records = baseline.copy()
    visible = (*state.jokers, *state.shop_jokers, *run.pack_choices, *run.staged_shop_jokers)
    used = set() if _showman_present(run) else {
        getattr(item, "center_key", None) or getattr(item, "center", None)
        for item in visible
    }
    enhancements = {card.enhancement for card in state.owned_deck}
    for enhancement, key, cost in (
        ("Steel", "j_steel_joker", 7),
        ("Stone", "j_stone", 6),
        ("Lucky", "j_lucky_cat", 6),
    ):
        if enhancement in enhancements and key not in used:
            records.setdefault(key, {
                "rarity": 2, "key": key, "cost": cost, "unlocked": True,
                "no_pool_flag": None, "yes_pool_flag": None,
            })
        else:
            records.pop(key, None)
    if records.keys() == baseline.keys():
        return pools
    return {**pools, "2": _ordered_joker_records(2, records)}


def eligible_joker_keys_from_state(run: HeadlessRunState, rarity: int) -> tuple[str, ...]:
    """Return one exact observed rarity's eligible center keys or fail closed."""
    if type(rarity) is not int or rarity not in (1, 2, 3, 4):
        raise HeadlessTransitionError("Joker rarity must be exact 1, 2, 3, or 4")

    pools = resolved_joker_generation_pools(run)
    records = pools[str(rarity)]
    return tuple(record["key"] for record in records)


def joker_center_cost_from_state(run: HeadlessRunState, rarity: int, center_key: str) -> int:
    """Return the exact observed immutable base cost for one eligible center."""
    if type(rarity) is not int or rarity not in (1, 2, 3, 4):
        raise HeadlessTransitionError("Joker rarity must be exact 1, 2, 3, or 4")
    if not isinstance(center_key, str) or not center_key:
        raise HeadlessTransitionError("Joker center key must be a nonempty string")

    pools = resolved_joker_generation_pools(run)
    records = pools[str(rarity)]
    for record in records:
        if record["key"] == center_key:
            return record["cost"]
    if center_key == "j_joker" and not records:
        # Pinned vanilla replaces a completely unavailable Joker pool with the
        # base Joker. Its immutable P_CENTERS cost is 2.
        return 2
    raise HeadlessTransitionError(
        "selected Joker center is absent from the authoritative eligible pool"
    )


def poll_base_shop_joker_center_from_state(
    run: HeadlessRunState,
    rarity: int,
    *,
    key_append: str = "sho",
) -> ShopJokerCenterPoll:
    """Select an exact shop Joker identity from canonical observed eligibility."""
    eligible_keys = eligible_joker_keys_from_state(run, rarity)
    try:
        return poll_base_shop_joker_center(run, rarity, eligible_keys, key_append=key_append)
    except (TypeError, ValueError) as exc:
        raise HeadlessTransitionError(
            "observed Joker generation pool is incompatible with the pinned vanilla catalogue"
        ) from exc
