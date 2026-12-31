"""Exact normal-shop Voucher metadata, pricing and slot publication.

Pinned vanilla keeps the ordinary round Voucher in
``G.GAME.current_round.voucher`` and materializes that center into the separate
``G.shop_vouchers`` card area.  The card uses ordinary ``Card:set_cost`` pricing;
there is no edition on this normal Voucher path.

This module owns only generation/publication metadata.  It deliberately does not
make Voucher redemption effects exact or broaden ``BUY_VOUCHER`` legality.
"""

from __future__ import annotations

from dataclasses import dataclass

from games.balatro.env.shop_pricing import vanilla_card_cost
from games.balatro.env.shop_voucher_generation import (
    NormalVoucherPoll,
    poll_observed_normal_voucher_key,
    poll_observed_tag_voucher_key,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


@dataclass(frozen=True)
class OrdinaryShopVoucherDescriptor:
    """Exact selected normal Voucher plus authoritative immutable base cost."""

    run: HeadlessRunState
    center_key: str
    base_cost: int
    resamples: int


@dataclass(frozen=True)
class GeneratedShopVoucherItem:
    """Exact public metadata for the ordinary normal-shop Voucher card."""

    center_key: str
    base_cost: int
    price: int
    area_index: int | None = None
    discovered: bool | None = None

    @property
    def kind(self) -> str:
        return "VOUCHER"

    @property
    def center(self) -> str:
        return self.center_key


def describe_observed_normal_shop_voucher(
    run: HeadlessRunState,
) -> OrdinaryShopVoucherDescriptor:
    """Poll the observed exact Voucher pool and attach its observed center cost."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    if run.round_voucher is not None:
        from games.balatro.env.shop_voucher_generation import validate_round_voucher

        validate_round_voucher(run)
        if not run.round_voucher:
            raise HeadlessTransitionError("ordinary round Voucher has already been redeemed")
        return _describe_polled_voucher(NormalVoucherPoll(run, run.round_voucher[0], 0))
    return _describe_polled_voucher(poll_observed_normal_voucher_key(run))


def deferred_voucher_is_exact(run: HeadlessRunState, item: GeneratedShopVoucherItem) -> bool:
    """Admit only a priced, discovered-or-discoverable offer with its prerequisites."""
    from games.balatro.env.voucher_capabilities import EXACT_DEFERRED_VOUCHER_KEYS, shop_pricing_vouchers_are_exact
    from games.balatro.env.voucher_centers import VANILLA_VOUCHER_CENTERS

    state = run.public
    if (
        type(item) is not GeneratedShopVoucherItem or item.center_key not in EXACT_DEFERRED_VOUCHER_KEYS
        or state.vouchers_observed is not True or item.center_key in state.vouchers
        or state.shop_inflation_observed is not True or state.shop_inflation != 0
        or not shop_pricing_vouchers_are_exact(state) or run.tag_profile_state is None
        or type(item.discovered) is not bool or type(item.price) is not int
        or type(item.base_cost) is not int or not state.voucher_generation_pool_observed
    ):
        return False
    if item.center_key in {"v_magic_trick", "v_illusion"} and (
        type(run.profile_unlocks_enabled) is not bool
        or type(run.playing_cards_bought) is not int or run.playing_cards_bought < 0
    ):
        return False
    if item.center_key == "v_blank":
        if type(run.blank_redeems) is not int or run.blank_redeems < 0:
            return False
        if run.blank_redeems >= 9:
            if type(run.profile_unlocks_enabled) is not bool:
                return False
            if run.profile_unlocks_enabled:
                targets = [
                    r for r in state.voucher_generation_pool
                    if isinstance(r, dict) and r.get("key") == "v_antimatter"
                ]
                if (
                    len(targets) != 1 or type(targets[0].get("unlocked")) is not bool
                    or targets[0].get("requires") != ["v_blank"]
                ):
                    return False
    if item.center_key in {"v_directors_cut", "v_retcon"} and (
        run.boss_selection_state is None or run.blind_progression_state is None
    ):
        return False
    center = next(c for c in VANILLA_VOUCHER_CENTERS if c.key == item.center_key)
    records = [r for r in state.voucher_generation_pool if isinstance(r, dict) and r.get("key") == center.key]
    if len(records) != 1:
        return False
    record = records[0]
    return (
        record.get("unlocked") is True and record.get("requires") == list(center.requires)
        and all(key in state.vouchers for key in center.requires)
        and record.get("cost") == item.base_cost == center.base_cost
        and run.generation_discovery is not None and run.generation_discovery.get(center.key) is item.discovered
        and item.discovered == (center.key in run.tag_profile_state.discovered_center_keys)
        and item.price == vanilla_card_cost(
            item.base_cost, edition=None, inflation=0, discount_percent=state.shop_discount_percent,
        )
    )


def record_voucher_purchase(run: HeadlessRunState, slot: int, key: str, price: int) -> None:
    """Commit payment, ownership, discovery and future catalogue eligibility."""
    state = run.public
    state.money -= price
    run.round_voucher = ()
    state.shop_vouchers.pop(slot)
    if key == "v_blank":
        run.blank_redeems += 1
    state.vouchers.append(key)
    state.vouchers_observed = True
    if run.tag_profile_state is not None and run.generated_center_discovered(key) is False:
        from dataclasses import replace

        run.generation_discovery[key] = True
        run.tag_profile_state = replace(
            run.tag_profile_state,
            discovered_center_keys=run.tag_profile_state.discovered_center_keys | {key},
        )
        for index, other in enumerate(state.shop_vouchers):
            if type(other) is GeneratedShopVoucherItem and other.center_key == key:
                state.shop_vouchers[index] = replace(other, discovered=True)
    if not state.voucher_generation_pool_observed:
        return
    owned = set(state.vouchers)
    for record in state.voucher_generation_pool:
        if record.get("key") == key:
            record["eligible"] = False
            continue
        if (
            key == "v_blank" and run.blank_redeems >= 10 and run.profile_unlocks_enabled is True
            and record.get("key") == "v_antimatter"
        ):
            record["unlocked"] = True
        requirements = record.get("requires")
        if isinstance(requirements, list) and key in requirements:
            record["eligible"] = (
                record.get("key") not in owned and record.get("unlocked") is True
                and not record.get("no_pool_flag") and not record.get("yes_pool_flag")
                and all(required in owned for required in requirements)
            )


def _describe_polled_voucher(poll: NormalVoucherPoll) -> OrdinaryShopVoucherDescriptor:
    records = poll.run.public.voucher_generation_pool

    matches = [record for record in records if record.get("key") == poll.center_key]
    if len(matches) != 1:
        raise HeadlessTransitionError(
            "selected Voucher center is absent from authoritative generation catalogue"
        )
    base_cost = matches[0].get("cost")
    if type(base_cost) is not int or base_cost < 0:
        raise HeadlessTransitionError("selected Voucher center cost is not authoritative")

    return OrdinaryShopVoucherDescriptor(
        run=poll.run,
        center_key=poll.center_key,
        base_cost=base_cost,
        resamples=poll.resamples,
    )


def materialize_normal_shop_voucher_descriptor(
    descriptor: OrdinaryShopVoucherDescriptor,
) -> tuple[HeadlessRunState, GeneratedShopVoucherItem]:
    """Apply exact ordinary Card:set_cost pricing without publishing the card."""
    if not isinstance(descriptor, OrdinaryShopVoucherDescriptor):
        raise TypeError("descriptor must be OrdinaryShopVoucherDescriptor")

    run = descriptor.run
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("Voucher materialization requires active SHOP")
    if not state.shop_inflation_observed:
        raise HeadlessTransitionError("shop inflation is not authoritative")
    if not state.shop_discount_percent_observed:
        raise HeadlessTransitionError("shop discount percent is not authoritative")
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError(
            "normal Voucher materialization does not own active Tag Voucher effects"
        )

    price = vanilla_card_cost(
        descriptor.base_cost,
        edition=None,
        inflation=state.shop_inflation,
        discount_percent=state.shop_discount_percent,
    )
    return run.copy(), GeneratedShopVoucherItem(
        center_key=descriptor.center_key,
        base_cost=descriptor.base_cost,
        price=price,
        discovered=run.generated_center_discovered(descriptor.center_key),
    )


def insert_generated_shop_voucher_item(
    run: HeadlessRunState,
    item: GeneratedShopVoucherItem,
) -> HeadlessRunState:
    """Publish one ordinary Voucher in its separate canonical shop slot."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if not isinstance(item, GeneratedShopVoucherItem):
        raise TypeError("item must be GeneratedShopVoucherItem")

    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("Voucher publication requires active SHOP")
    if state.shop_vouchers:
        raise HeadlessTransitionError("normal Voucher shop slot is already occupied")

    next_run = run.copy()
    next_run.public.shop_vouchers.append(item)
    return next_run


def generate_observed_normal_shop_voucher(
    run: HeadlessRunState,
) -> tuple[HeadlessRunState, GeneratedShopVoucherItem]:
    """Select, price and atomically publish the one ordinary normal-shop Voucher."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if run.public.shop_vouchers:
        raise HeadlessTransitionError("normal Voucher shop slot is already occupied")

    descriptor = describe_observed_normal_shop_voucher(run)
    priced_run, item = materialize_normal_shop_voucher_descriptor(descriptor)
    return insert_generated_shop_voucher_item(priced_run, item), item


def generate_observed_tag_shop_voucher(
    run: HeadlessRunState,
) -> tuple[HeadlessRunState, GeneratedShopVoucherItem]:
    """Append one Tag Voucher after offers already published in this shop."""
    descriptor = _describe_polled_voucher(poll_observed_tag_voucher_key(run))
    priced_run, item = materialize_normal_shop_voucher_descriptor(descriptor)
    priced_run.public.shop_vouchers.append(item)
    return priced_run, item
