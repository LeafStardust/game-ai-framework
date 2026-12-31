"""Inventory effects of Negative Tarot, Planet and Spectral cards."""

from copy import deepcopy
from dataclasses import replace

from games.balatro.consumable import PlanetCard
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_pricing import consumable_or_pack_cost, shop_inflation_is_exact
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_shop_discount_percent_for_vouchers


def expected_consumable_slots(state) -> int:
    return 2 + int("v_crystal_ball" in state.vouchers) + sum(
        getattr(card, "edition", None) == "Negative" for card in state.consumables
    )


def _negative_price(state, card) -> int:
    if (
        not shop_inflation_is_exact(state) or state.shop_discount_percent_observed is not True
        or type(state.shop_discount_percent) is not int
        or state.shop_discount_percent != expected_shop_discount_percent_for_vouchers(state)
    ):
        raise HeadlessTransitionError("Negative consumables require exact price inputs")
    if type(card) is PlanetCard:
        kind = "Planet"
    elif type(card) is GeneratedShopConsumableItem and card.card_type == "Tarot":
        kind = "Tarot"
    elif type(card) is GeneratedHeldSpectral:
        kind = "Spectral"
    else:
        raise HeadlessTransitionError("Negative copy requires an exact held card")
    base = 4 if kind == "Spectral" else 3
    if getattr(card, "base_cost", None) != base:
        raise HeadlessTransitionError("Negative copy requires the original base cost")
    return consumable_or_pack_cost(state, kind, base, edition="Negative")


def validate_negative_inventory(state) -> None:
    for card in state.consumables:
        edition = getattr(card, "edition", None)
        if edition is None:
            continue
        if edition != "Negative" or type(card.price) is not int or card.price != _negative_price(state, card):
            raise HeadlessTransitionError("invalid held edition or Negative price")
    if any(getattr(card, "edition", None) is not None for card in state.consumables):
        if state.consumable_slots != expected_consumable_slots(state):
            raise HeadlessTransitionError("Negative consumable capacity mismatch")


def add_negative_copy(state, card) -> None:
    """Copy ability data, including Gift Card value, and set the edition once."""
    price = _negative_price(state, card)
    if type(card) is PlanetCard:
        duplicate = deepcopy(card)
        duplicate.edition = "Negative"
        duplicate.price = price
    else:
        duplicate = replace(card, price=price, edition="Negative")
    state.consumable_slots += 1
    state.consumables.append(duplicate)


def apply_shop_exit_copies(run) -> None:
    """Resolve each queued Perkeo on the isolated shop-exit state in order."""
    from games.balatro.env.observation_encoding import MAX_CONSUMABLES
    from games.balatro.joker import JokerContext
    from games.balatro.jokers.perkeo import PerkeoJoker
    from games.balatro.live.copy_projection import resolve_copy_target

    state = run.public
    if not state.consumables or not any(type(joker) is PerkeoJoker for joker in state.jokers):
        return
    validate_negative_inventory(state)
    if (
        type(state.consumable_slots) is not int
        or state.consumable_slots != expected_consumable_slots(state)
        or len(state.consumables) > state.consumable_slots
    ):
        raise HeadlessTransitionError("Perkeo requires exact consumable capacity")
    for joker in state.jokers:
        if getattr(joker, "debuffed", False):
            continue
        target, resolved = resolve_copy_target(joker, state)
        if not resolved:
            raise HeadlessTransitionError("Perkeo requires exact copy order")
        if type(target) is not PerkeoJoker:
            continue
        if len(state.consumables) >= MAX_CONSUMABLES:
            raise HeadlessTransitionError("Perkeo exceeds supported inventory")
        context = JokerContext(state=state, trigger="END_SHOP", data={"rng": run.rng})
        selected = target.apply(context).data.get("create_negative_copy")
        if selected is not None:
            add_negative_copy(state, selected)
