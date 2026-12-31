"""Exact descriptor generation for one ordinary base-shop Joker card.

This module composes already-owned vanilla boundaries without inventing a runtime
Joker constructor. It begins after ``create_card_for_shop`` has selected the
slot type ``Joker`` and reproduces the Joker-specific portion of
``create_card(..., key_append='sho')``:

1. rarity poll;
2. authoritative dynamic pool materialization + center identity/resampling;
3. immutable center base-cost lookup from that same authoritative pool;
4. Joker ability initialization before sticker and edition rolls;
5. unconditional eternal/perishable poll consumed by vanilla shop Jokers;
6. edition poll.

The result is a deterministic descriptor only. Pricing, placement in public shop
inventory, runtime strategy-object construction, and purchase legality remain
separate exactness boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass

from games.balatro.env.shop_generation import (
    poll_base_shop_joker_edition,
    poll_base_shop_joker_rarity,
)
from games.balatro.env.shop_generation_state import (
    joker_center_cost_from_state,
    poll_base_shop_joker_center_from_state,
)
from games.balatro.env.transition import HeadlessRunState


@dataclass(frozen=True)
class OrdinaryShopJokerDescriptor:
    run: HeadlessRunState
    center_key: str
    rarity: int
    base_cost: int
    edition: str | None
    resamples: int
    target_hand: str | None = None


def _initialize_generated_ability(run: HeadlessRunState, center_key: str) -> str | None:
    """Apply creation draws to the center poll's private copy of the run."""
    if center_key == "j_todo_list":
        if run.joker_hand_order is not None:
            from games.balatro.env.to_do_list_round import draw_target

            return draw_target(run)
        # card.lua 311-324. New cards have no previous target, so the first
        # draw always succeeds. The keyed state advances even for unsold
        # offers. No target can be assigned without the VM's visible hand order.
        run.rng.pseudoseed("to_do")
    return None


def generate_ordinary_shop_joker_descriptor(
    run: HeadlessRunState,
    *,
    key_append: str = "sho",
    forced_rarity: int | None = None,
) -> OrdinaryShopJokerDescriptor:
    """Generate one source-ordered ordinary base-shop Joker descriptor."""
    if forced_rarity is None:
        rarity_poll = poll_base_shop_joker_rarity(run, key_append=key_append)
        run, rarity = rarity_poll.run, rarity_poll.rarity
    else:
        rarity = forced_rarity
    center_poll = poll_base_shop_joker_center_from_state(
        run,
        rarity,
        key_append=key_append,
    )
    base_cost = joker_center_cost_from_state(
        center_poll.run,
        rarity,
        center_poll.center_key,
    )
    target = _initialize_generated_ability(center_poll.run, center_poll.center_key)
    pre_edition_run = center_poll.run
    if key_append not in {"jud", "wra", "sou", "rif"}:
        pre_edition_run = pre_edition_run.copy()
        sticker_stream = "packetper" if key_append == "buf" else "etperpoll"
        pre_edition_run.rng.random(f"{sticker_stream}{run.public.ante}")
    edition_poll = poll_base_shop_joker_edition(pre_edition_run, key_append=key_append)
    return OrdinaryShopJokerDescriptor(
        run=edition_poll.run,
        center_key=center_poll.center_key,
        rarity=1 if center_poll.center_key == "j_joker" else rarity,
        base_cost=base_cost,
        edition=edition_poll.edition,
        target_hand=target,
        resamples=center_poll.resamples,
    )


def generate_top_up_joker_descriptor(run: HeadlessRunState) -> OrdinaryShopJokerDescriptor:
    """Generate one forced-Common Joker directly into the owned area."""
    center = poll_base_shop_joker_center_from_state(run, 1, key_append="top")
    base_cost = joker_center_cost_from_state(center.run, 1, center.center_key)
    target = _initialize_generated_ability(center.run, center.center_key)
    edition = poll_base_shop_joker_edition(center.run, key_append="top")
    return OrdinaryShopJokerDescriptor(
        run=edition.run,
        center_key=center.center_key,
        rarity=1,
        base_cost=base_cost,
        edition=edition.edition,
        target_hand=target,
        resamples=center.resamples,
    )


def apply_top_up_exact(run: HeadlessRunState, copies: int) -> HeadlessRunState:
    """Fill up to two vacant Joker slots per Top-up copy without charging cash."""
    from games.balatro.env.transition import HeadlessTransitionError

    state = run.public
    if type(state.joker_slots) is not int or state.joker_slots < 0:
        raise HeadlessTransitionError("Top-up requires exact Joker slot capacity")
    for _ in range(copies * 2):
        # Acquiring a Negative Joker can open a slot for the next draw.
        if len(run.public.jokers) >= run.public.joker_slots:
            break
        run = acquire_generated_owned_joker(generate_top_up_joker_descriptor(run))
    return run


def acquire_generated_owned_joker(descriptor: OrdinaryShopJokerDescriptor) -> HeadlessRunState:
    """Acquire a directly generated Joker at its normal value without a purchase."""
    from games.balatro.env.shop_generation_state import suppress_visible_shop_jokers_from_generation_pool
    from games.balatro.env.shop_items import GeneratedShopJokerItem
    from games.balatro.env.shop_pricing import vanilla_card_cost
    from games.balatro.env.transition import HeadlessTransitionError, ShopTransitionEngine

    state = descriptor.run.public
    if not (state.shop_inflation_observed and state.shop_discount_percent_observed):
        raise HeadlessTransitionError("Generated Joker requires exact pricing modifiers")
    item = GeneratedShopJokerItem(
        center_key=descriptor.center_key,
        rarity=descriptor.rarity,
        base_cost=descriptor.base_cost,
        edition=descriptor.edition,
        price=vanilla_card_cost(
            descriptor.base_cost,
            edition=descriptor.edition,
            inflation=state.shop_inflation,
            discount_percent=state.shop_discount_percent,
        ),
        target_hand=descriptor.target_hand,
        discovered=descriptor.run.generated_center_discovered(descriptor.center_key),
    )
    run = suppress_visible_shop_jokers_from_generation_pool(descriptor.run, (item,))
    ShopTransitionEngine.acquire_generated_joker(run, item)
    return run
