"""Exact R2 normal paid shop-reroll lifecycle.

Pinned vanilla order for ``G.FUNCS.reroll_shop`` is:

1. charge the current effective reroll cost;
2. consume free-reroll state / increment reroll counters;
3. ``calculate_reroll_cost(final_free)``;
4. remove every card in the shared main-shop area;
5. regenerate missing slots through ``create_card_for_shop``.
6. resolve owned Joker reroll callbacks.

The owned boundary covers ordinary paid rerolls with exact Voucher-derived base
reroll cost and main-shop capacity, including the temporary D6 base.
Chaos spends its free rerolls before the paid or D6 price advances.
Inventory RNG is delegated to ``generate_base_main_shop``.
"""

from __future__ import annotations

from dataclasses import dataclass

from games.balatro.env.shop_consumable_generation_state import (
    restore_removed_shop_consumables_to_generation_pool,
)
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_generation_state import (
    restore_removed_shop_jokers_to_generation_pool,
)
from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem, validate_playing_card_inventory
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.shop_main_generation import GeneratedMainShop, generate_base_main_shop
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, can_afford_shop_price
from games.balatro.env.voucher_capabilities import (
    expected_base_reroll_cost_for_vouchers,
    expected_main_shop_slots_for_vouchers,
    reroll_cost_is_exact,
    shop_generation_vouchers_are_exact,
)
from games.balatro.jokers.chaos_the_clown import ChaosTheClownJoker
from games.balatro.joker import JokerContext
from games.balatro.jokers.flash_card import FlashCardJoker


@dataclass(frozen=True)
class PaidBaseShopReroll:
    run: HeadlessRunState
    previous_cost: int
    next_cost: int
    items: tuple[GeneratedShopJokerItem | GeneratedShopConsumableItem | GeneratedShopPlayingCardItem, ...]


def validate_paid_base_reroll(run: HeadlessRunState) -> None:
    """Validate the exact ordinary paid-reroll boundary.

    This is the single mechanics owner used by both legality/masking code and
    ``reroll_base_main_shop``. Callers must not duplicate these conditions.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("paid reroll requires active SHOP")
    if not shop_generation_vouchers_are_exact(state):
        raise HeadlessTransitionError("paid reroll does not own current Voucher modifiers")
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError("paid reroll does not own active Tag modifiers")
    run.validate_chaos_rerolls()
    if any(type(joker) is ChaosTheClownJoker and joker.debuffed is not False for joker in state.jokers):
        raise HeadlessTransitionError("shop cannot resolve a debuffed Chaos free-reroll")
    if any(
        type(joker) is FlashCardJoker
        and (
            type(joker.mult) is not int
            or joker.mult < 0
            or joker.mult % 2
            or type(joker.debuffed) is not bool
        )
        for joker in state.jokers
    ):
        raise HeadlessTransitionError("paid reroll requires exact Flash Card state")

    expected_base = expected_base_reroll_cost_for_vouchers(state)
    if expected_base is None or run.base_reroll_cost != expected_base:
        raise HeadlessTransitionError(
            "persistent reroll cost does not match current Voucher ownership"
        )
    if not reroll_cost_is_exact(run.base_reroll_cost, run.reroll_cost, run.d6_reroll_count):
        raise HeadlessTransitionError(
            "paid reroll requires an exact current cost without temporary/free modifiers"
        )
    if type(state.money) is not int:
        raise HeadlessTransitionError("paid reroll requires exact integer money")
    if not can_afford_shop_price(state, run.current_reroll_cost):
        raise HeadlessTransitionError("cannot afford paid shop reroll with current bankruptcy allowance")

    expected_slots = expected_main_shop_slots_for_vouchers(state)
    if expected_slots is None:
        raise HeadlessTransitionError("paid reroll main-shop capacity is not exact")
    validate_playing_card_inventory(state)
    occupied = len(state.shop_jokers) + len(state.shop_consumables) + len(state.shop_playing_cards)
    if occupied > expected_slots:
        raise HeadlessTransitionError(
            "paid reroll main-shop occupancy exceeds current capacity"
        )


def can_reroll_base_main_shop(run: HeadlessRunState) -> bool:
    """Return whether the exact ordinary paid-reroll transition is available."""
    try:
        validate_paid_base_reroll(run)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def reroll_base_main_shop(run: HeadlessRunState) -> PaidBaseShopReroll:
    """Perform one exact ordinary paid reroll and regenerate all main slots."""
    validate_paid_base_reroll(run)

    previous_cost = run.current_reroll_cost
    next_run = run.copy()
    next_run.public.money -= previous_cost
    if next_run.chaos_rerolls:
        next_run.chaos_rerolls -= 1
        if next_run.d6_reroll_count is not None:
            next_run.reroll_cost = next_run.d6_reroll_count
    elif next_run.d6_reroll_count is None:
        next_run.reroll_cost = previous_cost + 1
    else:
        next_run.d6_reroll_count += 1
        next_run.reroll_cost = next_run.d6_reroll_count

    existing_boosters = list(next_run.public.shop_boosters)
    existing_vouchers = list(next_run.public.shop_vouchers)
    removed_jokers = list(next_run.public.shop_jokers)
    removed_consumables = list(next_run.public.shop_consumables)

    # Removing visible Jokers clears their used_jokers suppression before the
    # first replacement slot is generated.
    next_run = restore_removed_shop_jokers_to_generation_pool(
        next_run,
        removed_jokers,
    )
    # Removing visible Tarot/Planet cards can re-admit their centers to
    # get_current_pool before the first replacement slot is generated.
    next_run = restore_removed_shop_consumables_to_generation_pool(
        next_run,
        removed_consumables,
    )

    next_run.public.shop_jokers = []
    next_run.public.shop_consumables = []
    next_run.public.shop_playing_cards = []
    next_run.public.shop_boosters = []
    next_run.public.shop_vouchers = []

    generated: GeneratedMainShop = generate_base_main_shop(next_run)
    generated.run.public.shop_boosters = existing_boosters
    generated.run.public.shop_vouchers = existing_vouchers
    for joker in generated.run.public.jokers:
        if type(joker) is FlashCardJoker:
            joker.apply(JokerContext(state=generated.run.public, trigger="SHOP_REROLLED"))

    return PaidBaseShopReroll(
        run=generated.run,
        previous_cost=previous_cost,
        next_cost=generated.run.current_reroll_cost,
        items=generated.items,
    )
