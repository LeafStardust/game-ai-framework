"""Exact Balatro ``Card:set_cost`` pricing for generated shop cards.

Vanilla pricing consumes immutable center base cost plus ordinary ``G.GAME``
``inflation`` and ``discount_percent`` state.  Astronomer overrides the ordinary
price for Planets and Celestial packs before coupons.

Active Tag effects remain a separate materialization boundary and therefore stay
fail-closed until their price/creation consequences are audited end-to-end.
"""

from __future__ import annotations

import math

from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.astronomer import AstronomerJoker
from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor
from games.balatro.env.transition import HeadlessTransitionError


_EDITION_SURCHARGE: dict[str | None, int] = {
    None: 0,
    "Foil": 2,
    "Holographic": 3,
    "Polychrome": 5,
    "Negative": 5,
}


def shop_inflation_is_exact(state) -> bool:
    """Validate pricing before offering an action that may roll a new card or edition."""
    return (
        state.shop_inflation_observed is True
        and type(state.shop_inflation) is int
        and state.shop_inflation >= 0
    )


def vanilla_card_cost(
    base_cost: int,
    *,
    edition: str | None,
    inflation: int,
    discount_percent: int,
    post_discount_multiplier: int = 1,
) -> int:
    """Return vanilla ``Card:set_cost`` purchase cost for exact integer inputs.

    ``post_discount_multiplier`` owns effects that vanilla applies only after the
    ordinary rounded/discounted card cost. Ordinary cards use ``1``.
    Keeping this operation explicit prevents an
    equivalent-looking but incorrect ``(base * 2) then discount`` shortcut.
    """
    for name, value in (
        ("base_cost", base_cost),
        ("inflation", inflation),
        ("discount_percent", discount_percent),
        ("post_discount_multiplier", post_discount_multiplier),
    ):
        if type(value) is not int:
            raise HeadlessTransitionError(f"{name} must be an exact integer")
    if base_cost < 0:
        raise HeadlessTransitionError("base_cost cannot be negative")
    if inflation < 0:
        raise HeadlessTransitionError("inflation cannot be negative")
    if discount_percent < 0 or discount_percent > 100:
        raise HeadlessTransitionError("discount_percent must be within 0..100")
    if post_discount_multiplier < 1:
        raise HeadlessTransitionError("post_discount_multiplier must be positive")
    if edition not in _EDITION_SURCHARGE:
        raise HeadlessTransitionError("unsupported Joker edition for exact pricing")

    extra_cost = inflation + _EDITION_SURCHARGE[edition]
    ordinary_cost = max(
        1,
        math.floor((base_cost + extra_cost + 0.5) * (100 - discount_percent) / 100),
    )
    return ordinary_cost * post_discount_multiplier


def astronomer_active(state) -> bool:
    return any(
        type(joker) is AstronomerJoker and getattr(joker, "debuffed", False) is False
        for joker in state.jokers
    )


def consumable_or_pack_cost(state, kind: str, base_cost: int, *, edition: str | None = None) -> int:
    """Card:set_cost checks for an active Astronomer after ordinary discounts."""
    price = vanilla_card_cost(
        base_cost, edition=edition, inflation=state.shop_inflation,
        discount_percent=state.shop_discount_percent,
    )
    return 0 if kind in ("Planet", "Celestial") and astronomer_active(state) else price


def gift_bonus(card) -> int:
    """Gift Card value stays with the owned physical item after the source leaves."""
    value = getattr(card, "gift_bonus", 0)
    if type(value) is not int or value < 0:
        raise HeadlessTransitionError("invalid Gift Card bonus")
    return value


def held_consumable_sell_cost(item) -> int:
    return vanilla_card_sell_cost(item.price, extra_value=gift_bonus(item))


def held_joker_sell_cost(joker) -> int:
    if getattr(joker, "center", None) == "j_egg":
        return held_egg_sell_cost(joker, joker.cost)
    return vanilla_card_sell_cost(joker.cost, extra_value=gift_bonus(joker))


def set_owned_joker_edition(state, joker, edition: str | None, name: str) -> None:
    if (
        isinstance(joker, EggJoker) or getattr(joker, "debuffed", False)
        or type(getattr(joker, "base_cost", None)) is not int
        or type(getattr(joker, "cost", None)) is not int
        or type(getattr(joker, "sell_cost", None)) is not int
        or joker.sell_cost != held_joker_sell_cost(joker)
    ):
        raise HeadlessTransitionError(f"{name} target Joker variant or sell value is not exact")
    joker.cost = vanilla_card_cost(
        joker.base_cost, edition=edition,
        inflation=state.shop_inflation, discount_percent=state.shop_discount_percent,
    )
    joker.sell_cost = held_joker_sell_cost(joker)
    joker.edition = edition


def require_owned_edition_price(state, joker) -> None:
    """A changed edition cannot retain a price below its discounted base."""
    edition = getattr(joker, "edition", None)
    if edition is None or not state.shop_discount_percent_observed:
        return
    observed = state.shop_inflation_observed
    expected = vanilla_card_cost(
        joker.base_cost, edition=edition, inflation=state.shop_inflation if observed else 0,
        discount_percent=state.shop_discount_percent,
    )
    if type(joker.cost) is not int or joker.cost < expected or (observed and joker.cost != expected):
        raise HeadlessTransitionError("owned Joker price disagrees with edition")


def require_current_gift_price(joker) -> None:
    if not hasattr(joker, "gift_bonus"):
        return
    if (
        not gift_bonus(joker) or type(getattr(joker, "cost", None)) is not int
        or type(getattr(joker, "sell_cost", None)) is not int
        or joker.sell_cost != held_joker_sell_cost(joker)
    ):
        raise HeadlessTransitionError("stale Gift Card sell price")


def held_egg_sell_cost(joker, cost: int) -> int:
    """Price an owned Egg using only its exact accumulated round-end growth."""
    if (
        getattr(joker, "center", None) != "j_egg"
        or getattr(joker, "base_cost", None) != 4
        or getattr(joker, "edition", None) not in _EDITION_SURCHARGE
        or type(joker.sell_value) is not int
        or joker.sell_value < 0
        or joker.sell_value % 3
    ):
        raise HeadlessTransitionError("Egg pricing requires exact owned sell-value state for growth")
    return vanilla_card_sell_cost(cost, extra_value=joker.sell_value + gift_bonus(joker))


def reprice_held_egg(joker, *, inflation: int, discount_percent: int) -> None:
    """Apply Card:set_cost to an owned Egg with exact accumulated extra value."""
    cost = vanilla_card_cost(
        4, edition=getattr(joker, "edition", None), inflation=inflation, discount_percent=discount_percent
    )
    joker.sell_cost = held_egg_sell_cost(joker, cost)
    joker.cost = cost


def vanilla_card_sell_cost(cost: int, *, extra_value: int = 0) -> int:
    """Return vanilla ``Card:set_cost`` sale value for an exact card cost."""
    for name, value in (("cost", cost), ("extra_value", extra_value)):
        if type(value) is not int:
            raise HeadlessTransitionError(f"{name} must be an exact integer")
    if cost < 0:
        raise HeadlessTransitionError("cost cannot be negative")
    if extra_value < 0:
        raise HeadlessTransitionError("extra_value cannot be negative")
    return max(1, math.floor(cost / 2)) + extra_value


def price_base_shop_joker_descriptor(descriptor: OrdinaryShopJokerDescriptor) -> int:
    """Price one descriptor from authoritative canonical pricing state."""
    if not isinstance(descriptor, OrdinaryShopJokerDescriptor):
        raise TypeError("descriptor must be OrdinaryShopJokerDescriptor")
    run = descriptor.run
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("base Joker pricing requires an active SHOP")
    if not isinstance(state.shop_inflation_observed, bool):
        raise HeadlessTransitionError("shop_inflation_observed must be a boolean")
    if not state.shop_inflation_observed:
        raise HeadlessTransitionError("shop inflation is not authoritative")
    if not isinstance(state.shop_discount_percent_observed, bool):
        raise HeadlessTransitionError("shop_discount_percent_observed must be a boolean")
    if not state.shop_discount_percent_observed:
        raise HeadlessTransitionError("shop discount percent is not authoritative")
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError("base Joker pricing does not own active Tag price effects")

    return vanilla_card_cost(
        descriptor.base_cost,
        edition=descriptor.edition,
        inflation=state.shop_inflation,
        discount_percent=state.shop_discount_percent,
    )
