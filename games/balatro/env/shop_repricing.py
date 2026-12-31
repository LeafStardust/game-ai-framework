"""Exact immediate repricing for generated visible shop inventory.

Astronomer affects Planets and Celestial packs on acquisition, removal and
debuff changes. Clearance Sale and Liquidation assign ``G.GAME.discount_percent`` and then call
``Card:set_cost`` for existing cards.  This owner is deliberately narrower than
that engine-wide loop: it reprices exact generated shop metadata and admitted
held items. Their immutable base costs and applicable editions are authoritative.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from games.balatro.env.transition import HeadlessRunState


def reprice_astronomer_items(state, *, validate_only: bool = False) -> None:
    """Check or refresh the affected cards on an isolated inventory change."""
    from games.balatro.consumable import PlanetCard
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem, VANILLA_BOOSTER_CENTERS
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
    from games.balatro.env.shop_pricing import consumable_or_pack_cost, shop_inflation_is_exact
    from games.balatro.env.transition import HeadlessTransitionError
    from games.balatro.env.voucher_capabilities import shop_pricing_vouchers_are_exact
    from games.balatro.planets import PLANET_BY_CENTER

    def cost(kind, base, edition=None):
        if (
            not shop_inflation_is_exact(state) or state.shop_discount_percent_observed is not True
            or not shop_pricing_vouchers_are_exact(state)
        ):
            raise HeadlessTransitionError("Astronomer needs exact shop pricing authority")
        return consumable_or_pack_cost(state, kind, base, edition=edition)

    for offers, expected_type in (
        (state.shop_consumables, GeneratedShopConsumableItem),
        (state.shop_boosters, GeneratedShopBoosterItem),
    ):
        for index, item in enumerate(offers):
            if type(item) is not expected_type:
                raise HeadlessTransitionError("Astronomer requires generated shop offers")
            if expected_type is GeneratedShopConsumableItem:
                if item.card_type != "Planet":
                    continue
                if item.center_key not in PLANET_BY_CENTER or item.base_cost != 3:
                    raise HeadlessTransitionError("Astronomer requires exact Planet metadata")
                price = cost("Planet", 3)
            else:
                if item.family != "Celestial":
                    continue
                if not any(
                    c.center_key == item.center_key and c.family == item.family and c.base_cost == item.base_cost
                    for c in VANILLA_BOOSTER_CENTERS
                ):
                    raise HeadlessTransitionError("Astronomer requires exact Celestial metadata")
                price = cost("Celestial", item.base_cost)
            updated = (
                replace(item, price=price) if item.coupon_original_price is None
                else replace(item, price=0, coupon_original_price=price)
            )
            if validate_only:
                if (
                    item != updated or type(item.price) is not int
                    or (item.coupon_original_price is not None and type(item.coupon_original_price) is not int)
                ):
                    raise HeadlessTransitionError("Astronomer requires exact offer prices")
            else:
                offers[index] = updated
    for item in state.consumables:
        if type(item) is PlanetCard:
            if getattr(item, "center_key", None) not in PLANET_BY_CENTER or getattr(item, "base_cost", None) != 3:
                raise HeadlessTransitionError("Astronomer requires exact held Planet metadata")
            price = cost("Planet", 3, getattr(item, "edition", None))
            if validate_only:
                if type(getattr(item, "price", None)) is not int or item.price != price:
                    raise HeadlessTransitionError("Astronomer requires exact held Planet prices")
            else:
                item.price = price


def reprice_exact_generated_shop(
    run: "HeadlessRunState",
    *,
    discount_percent: int,
) -> "HeadlessRunState":
    """Return an isolated shop snapshot repriced at ``discount_percent``.

    No RNG is consumed. Booster offers must retain their pinned identity, dimensions
    and any Coupon override. Astronomer applies after the ordinary discount.
    """
    # Local imports avoid a transition -> repricing -> shop item -> transition
    # module cycle while keeping the runtime type boundary explicit.
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
    from games.balatro.env.shop_items import GeneratedShopJokerItem, owned_joker_metadata
    from games.balatro.consumable import PlanetCard
    from games.balatro.env.shop_pricing import (
        consumable_or_pack_cost, held_joker_sell_cost, reprice_held_egg, vanilla_card_cost,
    )
    from games.balatro.jokers.egg import EggJoker
    from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
    from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, reprice_held_spectral
    from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError

    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise HeadlessTransitionError(
            "target shop discount percent must be an exact integer within 0..100"
        )

    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("shop repricing requires active SHOP")
    if state.shop_inflation_observed is not True:
        raise HeadlessTransitionError("shop inflation is not authoritative")
    if type(state.shop_inflation) is not int or state.shop_inflation < 0:
        raise HeadlessTransitionError(
            "shop inflation must be a nonnegative exact integer"
        )
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError(
            "shop repricing does not own active Tag price effects"
        )
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem, VANILLA_BOOSTER_CENTERS
    from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem

    positions = set()
    for item in state.shop_boosters:
        if type(item) is not GeneratedShopBoosterItem:
            raise HeadlessTransitionError("shop repricing requires exact Booster price modifiers and metadata")
        center = next((c for c in VANILLA_BOOSTER_CENTERS if c.center_key == item.center_key), None)
        if (
            center is None or type(item.booster_position) is not int
            or item.booster_position not in (1, 2) or item.booster_position in positions
            or any(type(v) is not int for v in (item.base_cost, item.price, item.pack_size, item.choices))
            or (item.coupon_original_price is not None and type(item.coupon_original_price) is not int)
            or (item.family, item.base_cost, item.pack_size, item.choices, item.label)
            != (center.family, center.base_cost, center.pack_size, center.choices, center.label)
        ):
            raise HeadlessTransitionError("shop repricing requires pinned Booster metadata")
        positions.add(item.booster_position)
    for item in state.shop_playing_cards:
        if type(item) is not GeneratedShopPlayingCardItem:
            raise HeadlessTransitionError("shop repricing requires exact playing-card metadata")
        item.validate()

    if any(not isinstance(item, GeneratedShopJokerItem) for item in state.shop_jokers):
        raise HeadlessTransitionError(
            "shop repricing requires exact generated Joker metadata"
        )
    if any(
        not isinstance(item, GeneratedShopConsumableItem)
        for item in state.shop_consumables
    ):
        raise HeadlessTransitionError(
            "shop repricing requires exact generated consumable metadata"
        )
    if any(
        not isinstance(item, GeneratedShopVoucherItem)
        for item in state.shop_vouchers
    ):
        raise HeadlessTransitionError(
            "shop repricing requires exact generated Voucher metadata"
        )

    next_run = run.copy()
    next_state = next_run.public

    next_state.shop_discount_percent_observed = True
    next_state.shop_discount_percent = discount_percent

    def reprice_main_offer(item):
        if type(item) is GeneratedShopConsumableItem:
            price = consumable_or_pack_cost(next_state, item.card_type, item.base_cost)
        elif type(item) is GeneratedShopBoosterItem:
            price = consumable_or_pack_cost(next_state, item.family, item.base_cost)
        else:
            price = vanilla_card_cost(
                item.base_cost,
                edition=getattr(item, "edition", None),
                inflation=next_state.shop_inflation,
                discount_percent=discount_percent,
            )
        if item.coupon_original_price is not None:
            return replace(item, coupon_original_price=price)
        return replace(item, price=price)

    next_state.shop_jokers = [reprice_main_offer(item) for item in next_state.shop_jokers]
    next_state.shop_consumables = [reprice_main_offer(item) for item in next_state.shop_consumables]
    next_state.shop_boosters = [reprice_main_offer(item) for item in next_state.shop_boosters]
    next_state.shop_playing_cards = [reprice_main_offer(item) for item in next_state.shop_playing_cards]
    next_state.shop_vouchers = [
        replace(
            item,
            price=vanilla_card_cost(
                item.base_cost,
                edition=None,
                inflation=next_state.shop_inflation,
                discount_percent=discount_percent,
            ),
        )
        for item in next_state.shop_vouchers
    ]
    for joker in next_state.jokers:
        metadata = owned_joker_metadata(joker, next_run)
        if type(joker) is EggJoker:
            reprice_held_egg(
                joker, inflation=next_state.shop_inflation, discount_percent=discount_percent
            )
        else:
            joker.cost = vanilla_card_cost(
                metadata.base_cost, edition=metadata.edition, inflation=next_state.shop_inflation,
                discount_percent=discount_percent,
            )
            joker.sell_cost = held_joker_sell_cost(joker)
    for index, item in enumerate(next_state.consumables):
        if type(item) is GeneratedHeldSpectral:
            next_state.consumables[index] = reprice_held_spectral(
                item, inflation=next_state.shop_inflation, discount_percent=discount_percent
            )
        elif type(item) is GeneratedShopConsumableItem and item.card_type == "Tarot":
            next_state.consumables[index] = replace(
                item,
                price=vanilla_card_cost(
                    item.base_cost, edition=item.edition, inflation=next_state.shop_inflation,
                    discount_percent=discount_percent,
                ),
            )
        elif type(item) is PlanetCard and getattr(item, "base_cost", None) == 3:
            item.price = consumable_or_pack_cost(
                next_state, "Planet", item.base_cost, edition=getattr(item, "edition", None),
            )
    return next_run
