"""Source-ordered normal-shop generation through main cards and Boosters."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, replace

from games.balatro.blinds.blind import BlindType
from games.balatro.env.shop_booster_generation import (
    GeneratedNormalShopBoosters,
    first_shop_buffoon_center,
    generate_first_normal_shop_boosters,
    generate_weighted_normal_shop_boosters,
)
from games.balatro.env.shop_main_generation import (
    GeneratedMainShop,
    generate_base_main_shop,
)
from games.balatro.env.shop_voucher_generation import voucher_pool_from_observed_state
from games.balatro.env.shop_voucher_items import (
    GeneratedShopVoucherItem,
    generate_observed_normal_shop_voucher,
    generate_observed_tag_shop_voucher,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


@dataclass(frozen=True)
class GeneratedShopWithoutVoucher:
    """Exact inventory result before normal Voucher publication."""

    run: HeadlessRunState
    main: GeneratedMainShop
    boosters: GeneratedNormalShopBoosters


@dataclass(frozen=True)
class GeneratedNormalShopInventory:
    """Exact source-ordered main, Voucher, and Booster inventory."""

    run: HeadlessRunState
    main: GeneratedMainShop
    voucher: GeneratedShopVoucherItem | None
    boosters: GeneratedNormalShopBoosters


def first_shop_from_retained_progression(run: HeadlessRunState) -> bool:
    """Classify the one first shop from exact public/private progression."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("shop classification requires active SHOP")
    progression = run.require_blind_progression_state()
    blind_type = getattr(state.blind, "type", None)
    if blind_type is BlindType.BOSS:
        if (
            progression.blind_ante != state.ante
            or progression.blind_on_deck != "Small"
            or progression.small_status != "Upcoming"
            or progression.big_status != "Upcoming"
            or progression.boss_status != "Upcoming"
            or not progression.boss_name
            or not state.boss_name
            or type(state.round) is not int
            or state.round < 1
        ):
            raise HeadlessTransitionError(
                "post-Boss shop conflicts with reset blind progression"
            )
        return False
    if blind_type not in {BlindType.SMALL, BlindType.BIG}:
        raise HeadlessTransitionError(
            "ordinary shop classification requires a Small or Big Blind"
        )
    blind_name = blind_type.value.title()
    if (
        progression.blind_ante != state.ante
        or progression.blind_on_deck != blind_name
        or progression.status_for(blind_name) != "Defeated"
        or "Current" in (
            progression.small_status,
            progression.big_status,
            progression.boss_status,
        )
        or type(state.round) is not int
        or state.round < 1
    ):
        raise HeadlessTransitionError(
            "shop boundary conflicts with retained blind progression"
        )
    return state.ante == 1 and state.round == 1


def generate_progression_normal_shop_inventory(
    run: HeadlessRunState,
    *,
    first_buffoon_variant: int,
    banned_booster_keys: Collection[str] = (),
) -> GeneratedNormalShopInventory:
    """Generate a normal shop with first-shop status owned by progression."""
    if run.round_voucher is None:
        raise HeadlessTransitionError("shop progression requires retained round Voucher history")
    first_shop = first_shop_from_retained_progression(run)
    return generate_normal_shop_inventory(
        run,
        first_shop=first_shop,
        first_buffoon_variant=first_buffoon_variant if first_shop else None,
        banned_booster_keys=banned_booster_keys,
    )


def _validate_first_shop_authority(
    *,
    first_shop: bool,
    first_buffoon_variant: int | None,
    banned_booster_keys: Collection[str],
) -> None:
    if not isinstance(first_shop, bool):
        raise TypeError("first_shop must be a boolean")
    if first_shop:
        if first_buffoon_variant is None:
            raise HeadlessTransitionError(
                "first shop requires exact unkeyed Buffoon variant authority"
            )
        first_shop_buffoon_center(
            first_buffoon_variant,
            banned_center_keys=banned_booster_keys,
        )
    elif first_buffoon_variant is not None:
        raise HeadlessTransitionError(
            "later shop cannot carry first-shop Buffoon variant authority"
        )


def generate_normal_shop_without_voucher(
    run: HeadlessRunState,
    *,
    first_shop: bool,
    first_buffoon_variant: int | None = None,
    banned_booster_keys: Collection[str] = (),
) -> GeneratedShopWithoutVoucher:
    """Generate main inventory then both Boosters in vanilla source order.

    Voucher publication is intentionally excluded. On the first shop, vanilla's
    unkeyed Buffoon art-variant result must be supplied exactly. On later shops,
    supplying such a variant is contradictory and rejected.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    _validate_first_shop_authority(
        first_shop=first_shop,
        first_buffoon_variant=first_buffoon_variant,
        banned_booster_keys=banned_booster_keys,
    )

    main = generate_base_main_shop(run)
    if first_shop:
        boosters = generate_first_normal_shop_boosters(
            main.run,
            first_buffoon_variant=first_buffoon_variant,
            banned_center_keys=banned_booster_keys,
        )
    else:
        boosters = generate_weighted_normal_shop_boosters(
            main.run,
            banned_center_keys=banned_booster_keys,
        )
    if boosters.run.public.shop_vouchers:
        raise HeadlessTransitionError(
            "pre-Voucher shop generation unexpectedly published a Voucher"
        )
    return GeneratedShopWithoutVoucher(
        run=boosters.run,
        main=main,
        boosters=boosters,
    )


def generate_normal_shop_inventory(
    run: HeadlessRunState,
    *,
    first_shop: bool,
    first_buffoon_variant: int | None = None,
    banned_booster_keys: Collection[str] = (),
) -> GeneratedNormalShopInventory:
    """Generate main cards, Voucher, then Boosters in vanilla source order."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    _validate_first_shop_authority(
        first_shop=first_shop,
        first_buffoon_variant=first_buffoon_variant,
        banned_booster_keys=banned_booster_keys,
    )
    # Validate the complete Voucher authority before the first RNG-consuming
    # main-shop poll. Every generated stage works on copies, so later rejection
    # cannot mutate the caller's state or RNG.
    voucher_pool_from_observed_state(run)

    if "tag_d_six" in run.tags and run.d6_reroll_count is None:
        run = run.copy()
        run.tags.remove("tag_d_six")
        run.d6_reroll_count = 0
        run.reroll_cost = 0

    main = generate_base_main_shop(run)
    if main.run.round_voucher == ():
        voucher_run, voucher = main.run, None
    else:
        voucher_run, voucher = generate_observed_normal_shop_voucher(main.run)
        voucher_run.round_voucher = (voucher.center_key,)
    if first_shop:
        boosters = generate_first_normal_shop_boosters(
            voucher_run,
            first_buffoon_variant=first_buffoon_variant,
            banned_center_keys=banned_booster_keys,
        )
    else:
        boosters = generate_weighted_normal_shop_boosters(
            voucher_run,
            banned_center_keys=banned_booster_keys,
        )
    final_run = boosters.run
    for _ in range(final_run.tags.count("tag_voucher")):
        final_run, _ = generate_observed_tag_shop_voucher(final_run)
        final_run.tags.remove("tag_voucher")

    if "tag_coupon" in final_run.tags:
        final_run.tags.remove("tag_coupon")
        state = final_run.public
        state.shop_jokers = [
            item if item.coupon_original_price is not None else
            replace(item, price=0, coupon_original_price=item.price)
            for item in state.shop_jokers
        ]
        state.shop_consumables = [
            replace(item, price=0, coupon_original_price=item.price)
            for item in state.shop_consumables
        ]
        state.shop_playing_cards = [
            replace(item, price=0, coupon_original_price=item.price)
            for item in state.shop_playing_cards
        ]
        state.shop_boosters = [
            replace(item, price=0, coupon_original_price=item.price)
            for item in state.shop_boosters
        ]
    if final_run is not boosters.run or tuple(final_run.public.shop_boosters) != boosters.items:
        boosters = replace(boosters, run=final_run, items=tuple(final_run.public.shop_boosters))
    return GeneratedNormalShopInventory(
        run=boosters.run,
        main=main,
        voucher=voucher,
        boosters=boosters,
    )
