"""Exact immediate repricing for generated visible shop inventory.

Clearance Sale and Liquidation assign ``G.GAME.discount_percent`` and then call
``Card:set_cost`` for existing cards.  This owner is deliberately narrower than
that engine-wide loop: it reprices exact generated shop metadata and admitted
held items. Their immutable base costs and applicable editions are authoritative.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from games.balatro.env.transition import HeadlessRunState


def reprice_exact_generated_shop(
    run: "HeadlessRunState",
    *,
    discount_percent: int,
) -> "HeadlessRunState":
    """Return an isolated shop snapshot repriced at ``discount_percent``.

    No RNG is consumed.  Booster cards and legacy/live item representations are
    intentionally unsupported because the current headless model cannot prove
    their immutable base cost plus all booster-specific price modifiers.
    """
    # Local imports avoid a transition -> repricing -> shop item -> transition
    # module cycle while keeping the runtime type boundary explicit.
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
    from games.balatro.env.shop_items import GeneratedShopJokerItem
    from games.balatro.env.joker_tactical_capabilities import joker_edition_lifecycle_is_exact
    from games.balatro.env.shop_pricing import reprice_held_egg, vanilla_card_cost, vanilla_card_sell_cost
    from games.balatro.jokers.egg import EggJoker
    from games.balatro.jokers.flat_mult import FlatMultJoker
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
    if state.shop_boosters:
        raise HeadlessTransitionError(
            "shop repricing does not yet own Booster price modifiers"
        )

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

    def reprice_main_offer(item):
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
        if type(joker) is EggJoker:
            reprice_held_egg(
                joker, inflation=next_state.shop_inflation, discount_percent=discount_percent
            )
        elif type(joker) is FlatMultJoker and getattr(joker, "edition", None) is not None:
            if (
                not joker_edition_lifecycle_is_exact(
                    type(joker), joker.edition, center_key=getattr(joker, "center", None),
                )
                or getattr(joker, "base_cost", None) != 2
                or getattr(joker, "extra_value", 0) != 0
            ):
                raise HeadlessTransitionError("edited base Joker repricing requires exact metadata")
            joker.cost = vanilla_card_cost(
                joker.base_cost, edition=joker.edition, inflation=next_state.shop_inflation,
                discount_percent=discount_percent,
            )
            joker.sell_cost = vanilla_card_sell_cost(joker.cost)
    next_state.shop_discount_percent_observed = True
    next_state.shop_discount_percent = discount_percent
    for index, item in enumerate(next_state.consumables):
        if type(item) is GeneratedHeldSpectral:
            next_state.consumables[index] = reprice_held_spectral(
                item, inflation=next_state.shop_inflation, discount_percent=discount_percent
            )
        elif type(item) is GeneratedShopConsumableItem and item.card_type == "Tarot":
            next_state.consumables[index] = replace(
                item,
                price=vanilla_card_cost(
                    item.base_cost, edition=None, inflation=next_state.shop_inflation,
                    discount_percent=discount_percent,
                ),
            )
    return next_run
