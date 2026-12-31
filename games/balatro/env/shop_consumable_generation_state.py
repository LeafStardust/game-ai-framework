"""Canonical-state bridge into exact Tarot/Planet shop generation.

The live observer and translator own dynamic eligibility. This module validates
that canonical observation all-or-nothing before any RNG-consuming shop poll.
Both Tarot and Planet catalogues must be present even when only one type is being
selected; accepting a partially translated observation would weaken the runtime
boundary.

Ordinary shop visibility participates in Balatro's duplicate suppression through
``G.GAME.used_jokers``. A visible Tarot/Planet card is absent from the current
eligible pool unless Showman is active; removing that card can make it eligible
again before the next shop generation. The first accepted play of a secret
hand lifts the matching Planet softlock. Other eligibility predicates remain
owned by the authoritative observed records.
"""

from __future__ import annotations

from copy import deepcopy

from games.balatro.env.consumable_centers import (
    current_consumable_pool_from_eligible_keys,
    vanilla_consumable_center_order,
)
from games.balatro.env.consumable_generation import poll_consumable_center, poll_held_tarot_center
from games.balatro.env.shop_consumable_items import (
    GeneratedShopConsumableItem,
    OrdinaryShopConsumableDescriptor,
    describe_base_shop_consumable_from_records,
)
from games.balatro.env.shop_pricing import consumable_or_pack_cost, shop_inflation_is_exact, vanilla_card_cost
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.jokers.showman import showman_active as _showman_present
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_shop_discount_percent_for_vouchers
from games.balatro.planets import (
    PLANET_BY_CENTER, PLANET_CARDS, PLANET_CENTER_BY_NAME, SECRET_PLANET_UNLOCK_HANDS,
)


_REQUIRED_TYPES = ("Tarot", "Planet")

_TAROT_NAME_TO_KEY = {
    "The Fool": "c_fool",
    "The Magician": "c_magician",
    "The High Priestess": "c_high_priestess",
    "The Empress": "c_empress",
    "The Emperor": "c_emperor",
    "The Hierophant": "c_heirophant",
    "The Lovers": "c_lovers",
    "The Chariot": "c_chariot",
    "Justice": "c_justice",
    "The Hermit": "c_hermit",
    "The Wheel of Fortune": "c_wheel_of_fortune",
    "Strength": "c_strength",
    "The Hanged Man": "c_hanged_man",
    "Death": "c_death",
    "Temperance": "c_temperance",
    "The Devil": "c_devil",
    "The Tower": "c_tower",
    "The Star": "c_star",
    "The Moon": "c_moon",
    "The Sun": "c_sun",
    "Judgement": "c_judgement",
    "The World": "c_world",
}

_SECRET_PLANET_HAND_TYPES = {
    f"c_{name.lower()}": hand for name, hand in SECRET_PLANET_UNLOCK_HANDS.items()
}


def _validate_observed_consumable_generation_pools(
    run: HeadlessRunState,
) -> dict[str, list[dict]]:
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    state = run.public
    if not isinstance(state.consumable_generation_pool_observed, bool):
        raise HeadlessTransitionError(
            "consumable_generation_pool_observed must be a boolean"
        )
    if not state.consumable_generation_pool_observed:
        raise HeadlessTransitionError(
            "Tarot/Planet generation pool is not authoritatively observed"
        )

    pools = state.consumable_generation_pools
    if not isinstance(pools, dict) or set(pools) != set(_REQUIRED_TYPES):
        raise HeadlessTransitionError(
            "authoritative consumable generation pool must contain exact Tarot and Planet catalogues"
        )

    seen_keys: set[str] = set()
    validated: dict[str, list[dict]] = {}
    for card_type in _REQUIRED_TYPES:
        records = pools[card_type]
        if not isinstance(records, list):
            raise HeadlessTransitionError(
                "authoritative consumable generation catalogue must be a list"
            )
        copied: list[dict] = []
        for record in records:
            if not isinstance(record, dict):
                raise HeadlessTransitionError(
                    "consumable generation pool record must be a mapping"
                )
            if record.get("type") != card_type:
                raise HeadlessTransitionError(
                    "consumable generation pool record type mismatch"
                )
            key = record.get("key")
            if not isinstance(key, str) or not key:
                raise HeadlessTransitionError(
                    "consumable generation pool record has invalid center key"
                )
            if key in seen_keys:
                raise HeadlessTransitionError(
                    "consumable generation pool contains duplicate center keys"
                )
            seen_keys.add(key)

            cost = record.get("cost")
            if type(cost) is not int or cost < 0:
                raise HeadlessTransitionError(
                    "consumable generation pool record has invalid center cost"
                )
            unlocked = record.get("unlocked")
            if unlocked is not None and not isinstance(unlocked, bool):
                raise HeadlessTransitionError(
                    "consumable generation pool record has invalid unlocked state"
                )
            for flag_name in ("no_pool_flag", "yes_pool_flag"):
                flag = record.get(flag_name)
                if flag is not None and (not isinstance(flag, str) or not flag):
                    raise HeadlessTransitionError(
                        f"consumable generation pool record has invalid {flag_name}"
                    )
            softlock = record.get("softlock")
            if not isinstance(softlock, bool):
                raise HeadlessTransitionError(
                    "consumable generation pool record has invalid softlock state"
                )
            hand_type = record.get("hand_type")
            if hand_type is not None and (not isinstance(hand_type, str) or not hand_type):
                raise HeadlessTransitionError(
                    "consumable generation pool record has invalid hand_type"
                )
            if card_type == "Tarot" and (softlock or hand_type is not None):
                raise HeadlessTransitionError(
                    "Tarot generation record cannot carry Planet softlock metadata"
                )
            if card_type == "Planet" and softlock and hand_type is None:
                raise HeadlessTransitionError(
                    "softlocked Planet generation record requires hand_type"
                )
            copied.append(dict(record))
        validated[card_type] = copied

    return validated


def _visible_consumable_record(item) -> dict | None:
    """Reconstruct exact static generation metadata for one visible Tarot/Planet.

    Presence in the shop/owned consumable area already proves the center passed
    its dynamic unlock/flag/softlock predicates when it was created. During an
    ordinary paid reroll none of those predicates change; only duplicate
    visibility changes. Vanilla Tarot/Planet base cost is 3. Secret Planets carry
    their pinned softlock hand metadata.
    """
    explicit_type = getattr(item, "card_type", None)
    explicit_key = getattr(item, "center_key", None)
    if explicit_type in _REQUIRED_TYPES and isinstance(explicit_key, str):
        card_type = explicit_type
        key = explicit_key
        base_cost = getattr(item, "base_cost", 3)
        if type(base_cost) is not int or base_cost < 0:
            raise HeadlessTransitionError("visible consumable base cost is not exact")
    else:
        category = str(getattr(item, "category", "")).upper()
        name = getattr(item, "name", None)
        if not isinstance(name, str) or not name:
            return None
        if category == "TAROT":
            card_type = "Tarot"
            key = _TAROT_NAME_TO_KEY.get(name)
        elif category == "PLANET":
            card_type = "Planet"
            key = PLANET_CENTER_BY_NAME.get(name)
        else:
            return None
        if key is None:
            raise HeadlessTransitionError("visible consumable center is not pinned")
        base_cost = 3

    if key not in vanilla_consumable_center_order(card_type):
        raise HeadlessTransitionError("visible consumable center is outside pinned vanilla order")

    hand_type = _SECRET_PLANET_HAND_TYPES.get(key)
    return {
        "type": card_type,
        "key": key,
        "cost": base_cost,
        "unlocked": None,
        "no_pool_flag": None,
        "yes_pool_flag": None,
        "softlock": hand_type is not None,
        "hand_type": hand_type,
    }


def _ordered_records(card_type: str, records_by_key: dict[str, dict]) -> list[dict]:
    order = vanilla_consumable_center_order(card_type)
    return [dict(records_by_key[key]) for key in order if key in records_by_key]


def publish_first_play_planet(run: HeadlessRunState, hand_type: str) -> None:
    """Lift only the matching softlock on the play transition's private copy."""
    center = next((key for key, hand in _SECRET_PLANET_HAND_TYPES.items() if hand == hand_type), None)
    if center is None or run.public.consumable_generation_pool_observed is False:
        return
    pools = _validate_observed_consumable_generation_pools(run)
    planets = {record["key"]: record for record in pools["Planet"]}
    if center in planets:
        raise HeadlessTransitionError("secret Planet already eligible before its first play")
    if not _showman_present(run) and any(
        record["key"] == center for item in run.public.consumables
        if (record := _visible_consumable_record(item)) is not None
    ):
        return
    planets[center] = _visible_consumable_record(PLANET_BY_CENTER[center])
    run.public.consumable_generation_pools["Planet"] = _ordered_records("Planet", planets)


def restore_removed_shop_consumables_to_generation_pool(
    run: HeadlessRunState,
    removed_consumables,
    *, retained_offers=(),
) -> HeadlessRunState:
    """Re-admit removed visible Tarot/Planet cards before reroll generation."""
    pools = restored_consumable_generation_pools(
        run, (*run.public.consumables, *retained_offers), removed_consumables,
    )
    next_run = run.copy()
    if pools is not None:
        next_run.public.consumable_generation_pools = pools
    return next_run


def restored_consumable_generation_pools(
    run: HeadlessRunState, retained_consumables, removed_consumables,
) -> dict[str, list[dict]] | None:
    """Resolve pool restoration without applying an effect. Showman leaves the pools alone."""
    pools = _validate_observed_consumable_generation_pools(run)
    if _showman_present(run):
        return None

    return _restore_consumable_records(run, pools, retained_consumables, removed_consumables)


def _restore_consumable_records(run, pools, retained_consumables, removed_consumables):
    held_keys = {
        record["key"]
        for item in retained_consumables
        if (record := _visible_consumable_record(item)) is not None
    }
    by_type = {
        card_type: {record["key"]: dict(record) for record in pools[card_type]}
        for card_type in _REQUIRED_TYPES
    }
    for item in removed_consumables:
        record = _visible_consumable_record(item)
        if record is None or record["key"] in held_keys:
            continue
        if record["softlock"]:
            # Forced creation can bypass the ordinary pool (common_events.lua 2009).
            counts = run.public.hand_play_counts
            played = counts.get(record["hand_type"]) if isinstance(counts, dict) else None
            if type(played) is not int or played < 0:
                raise HeadlessTransitionError("secret Planet requires exact hand play history")
            if not played:
                continue
        by_type[record["type"]].setdefault(record["key"], record)

    return {
        card_type: _ordered_records(card_type, by_type[card_type])
        for card_type in _REQUIRED_TYPES
    }


def restore_showman_consumable_pool(run):
    state = run.public
    pools = _validate_observed_consumable_generation_pools(run)
    return _restore_consumable_records(
        run, pools, (), (*state.consumables, *state.shop_consumables),
    )


def suppress_visible_shop_consumables_from_generation_pool(
    run: HeadlessRunState,
    visible_consumables,
) -> HeadlessRunState:
    """Apply vanilla duplicate suppression for newly visible shop consumables."""
    pools = _validate_observed_consumable_generation_pools(run)
    next_run = run.copy()
    if _showman_present(run):
        return next_run

    visible_keys = {
        record["key"]
        for item in visible_consumables
        if (record := _visible_consumable_record(item)) is not None
    }
    next_run.public.consumable_generation_pools = {
        card_type: [
            dict(record)
            for record in pools[card_type]
            if record["key"] not in visible_keys
        ]
        for card_type in _REQUIRED_TYPES
    }
    return next_run


def eligible_consumable_records_from_state(
    run: HeadlessRunState,
    card_type: str,
) -> tuple[dict, ...]:
    if card_type not in _REQUIRED_TYPES:
        raise HeadlessTransitionError("ordinary consumable type must be Tarot or Planet")
    pools = _validate_observed_consumable_generation_pools(run)
    return tuple(dict(record) for record in pools[card_type])


def require_held_tarot_authority(run: HeadlessRunState) -> dict[str, list[dict]]:
    """Validate the observed pool and inventory needed for held Tarot creation."""
    return require_held_consumable_generation_authority(run, "Tarot")


def require_held_consumable_generation_authority(
    run: HeadlessRunState, card_type: str,
) -> dict[str, list[dict]]:
    pools = _validate_observed_consumable_generation_pools(run)
    state = run.public
    if type(state.ante) is not int:
        raise HeadlessTransitionError(f"Held {card_type} generation requires an exact integer Ante")
    if (
        type(state.consumable_slots) is not int
        or not 0 <= len(state.consumables) <= state.consumable_slots
        or not run.pending_tags_are_exact()
    ):
        raise HeadlessTransitionError(f"Held {card_type} generation requires exact open inventory")
    discount = expected_shop_discount_percent_for_vouchers(state)
    if (
        discount is None
        or state.shop_discount_percent_observed is not True
        or type(state.shop_discount_percent) is not int
        or state.shop_discount_percent != discount
        or not shop_inflation_is_exact(state)
    ):
        raise HeadlessTransitionError(f"Held {card_type} generation requires exact price inputs")
    records = {record["key"]: record for record in pools[card_type]}
    visible = set()
    for item in (*state.consumables, *state.shop_consumables):
        record = _visible_consumable_record(item)
        if record is None:
            category = getattr(item, "category", getattr(item, "card_type", ""))
            if category not in ("Spectral", "SPECTRAL"):
                raise HeadlessTransitionError(f"Held {card_type} generation requires exact visible consumable identities")
        elif record["type"] == card_type:
            visible.add(record["key"])
    if not _showman_present(run) and records.keys() & visible:
        raise HeadlessTransitionError(f"Held {card_type} pool contains a visible duplicate")
    profile = run.tag_profile_state
    if profile is None or any(
        type(run.generated_center_discovered(key)) is not bool
        or run.generated_center_discovered(key) != (key in profile.discovered_center_keys)
        for key in vanilla_consumable_center_order(card_type)
    ):
        raise HeadlessTransitionError(f"Held {card_type} generation requires profile discovery authority")
    return pools


def generate_held_tarot(
    run: HeadlessRunState, *, key_append: str, occupied: frozenset[str] = frozenset(),
) -> HeadlessRunState:
    """Publish one reserved Tarot on an isolated run."""
    pools = require_held_tarot_authority(run)
    state = run.public
    if len(state.consumables) == state.consumable_slots:
        raise HeadlessTransitionError("Held Tarot generation requires exact open inventory")
    records = {record["key"]: record for record in pools["Tarot"]}
    profile = run.tag_profile_state
    next_run = run.copy()
    eligible = records.keys() if _showman_present(run) else records.keys() - occupied
    center, _ = poll_held_tarot_center(next_run.rng, state.ante, eligible, key_append=key_append)
    base_cost = records[center]["cost"] if eligible else 3
    price = vanilla_card_cost(
        base_cost, edition=None, inflation=state.shop_inflation,
        discount_percent=state.shop_discount_percent,
    )
    next_run.public.consumables.append(
        GeneratedShopConsumableItem("Tarot", center, base_cost, price, discovered=True)
    )
    pools["Tarot"] = [record for key, record in records.items() if key != center]
    next_run.public.consumable_generation_pools = pools
    next_run.generation_discovery[center] = True
    next_run.tag_profile_state = TagProfileState(profile.discovered_center_keys | {center})
    return next_run


def generate_high_priestess_planet(
    run: HeadlessRunState, *, occupied: frozenset[str] = frozenset(),
) -> HeadlessRunState:
    """Draw one non-soulable Planet from the High Priestess stream."""
    pools = require_held_consumable_generation_authority(run, "Planet")
    ante = run.public.ante
    pool = current_consumable_pool_from_eligible_keys(
        "Planet", {record["key"] for record in pools["Planet"]} - (set() if _showman_present(run) else occupied),
    )
    next_run = run.copy()
    center, _ = poll_consumable_center(next_run.rng, pool, f"Planetpri{ante}")
    return generate_forced_held_consumables(next_run, center)


def generate_held_planets_for_hand(
    run: HeadlessRunState, hand_type: str, count: int,
) -> HeadlessRunState:
    """Create reserved forced-key Planets without a pool draw or duplicate check."""
    prototype = next((card for card in PLANET_CARDS.values() if card.hand_type == hand_type), None)
    if prototype is None:
        raise HeadlessTransitionError("Blue Seal requires an exact last played hand")
    return generate_forced_held_consumables(run, PLANET_CENTER_BY_NAME[prototype.name], count)


def forced_held_consumable_price(run: HeadlessRunState, center: str) -> int:
    """Validate exact forced-key Tarot or Planet creation and price inputs."""
    if center not in PLANET_BY_CENTER and center not in vanilla_consumable_center_order("Tarot"):
        raise HeadlessTransitionError("forced held consumable center is not exact")
    _validate_observed_consumable_generation_pools(run)
    state = run.public
    profile = run.tag_profile_state
    if (
        profile is None or type(run.generated_center_discovered(center)) is not bool
        or state.shop_inflation_observed is not True
        or state.shop_discount_percent_observed is not True
        or state.shop_discount_percent != expected_shop_discount_percent_for_vouchers(state)
    ):
        raise HeadlessTransitionError("forced held consumable requires exact discovery and pricing authority")

    return consumable_or_pack_cost(state, "Planet" if center in PLANET_BY_CENTER else "Tarot", 3)


def shop_planet_purchase_is_exact(run: HeadlessRunState, item: GeneratedShopConsumableItem) -> bool:
    """Require the generated offer's original price, eligibility and discovery."""
    center = item.center_key
    if not isinstance(center, str) or center not in PLANET_BY_CENTER:
        return False
    try:
        require_held_consumable_generation_authority(run, "Planet")
        price = forced_held_consumable_price(run, center)
    except HeadlessTransitionError:
        return False
    hand = _SECRET_PLANET_HAND_TYPES.get(center)
    if hand is not None:
        counts = run.public.hand_play_counts
        played = counts.get(hand) if isinstance(counts, dict) else None
        if type(played) is not int or played < 1:
            return False
    state = run.public
    visible = (
        record["key"] for card in (*state.shop_consumables, *state.consumables)
        if (record := _visible_consumable_record(card)) is not None
    )
    return (
        type(item.base_cost) is int and item.base_cost == 3
        and item.discovered is run.generated_center_discovered(center)
        and type(item.price) is int
        and (
            (item.coupon_original_price is None and item.price == price)
            or (type(item.coupon_original_price) is int and item.coupon_original_price == price and item.price == 0)
        )
        and (_showman_present(run) or sum(key == center for key in visible) == 1)
    )


def generate_forced_held_consumables(
    run: HeadlessRunState, center: str, count: int = 1,
) -> HeadlessRunState:
    """Create held cards by center key without a pool draw or duplicate check."""
    state = run.public
    if (
        type(count) is not int or count < 1 or type(state.consumable_slots) is not int
        or len(state.consumables) + count > state.consumable_slots
    ):
        raise HeadlessTransitionError("forced held consumable requires open inventory")
    price = forced_held_consumable_price(run, center)
    prototype = PLANET_BY_CENTER.get(center)
    items = []
    for _ in range(count):
        if prototype is None:
            item = GeneratedShopConsumableItem("Tarot", center, 3, price, discovered=True)
        else:
            item = deepcopy(prototype)
            item.center_key = center
            item.base_cost = 3
            item.price = price
            item.discovered = True
        items.append(item)
    next_run = suppress_visible_shop_consumables_from_generation_pool(run, items)
    next_run.public.consumables.extend(items)
    next_run.generation_discovery[center] = True
    next_run.tag_profile_state = TagProfileState(run.tag_profile_state.discovered_center_keys | {center})
    return next_run


def generate_ordinary_shop_consumable_descriptor_from_state(
    run: HeadlessRunState,
    card_type: str,
) -> OrdinaryShopConsumableDescriptor:
    """Generate one exact Tarot/Planet descriptor from canonical eligibility."""
    records = eligible_consumable_records_from_state(run, card_type)
    return describe_base_shop_consumable_from_records(run, card_type, records)
