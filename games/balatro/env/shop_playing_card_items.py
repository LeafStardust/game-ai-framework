"""Playing-card offers created by the ordinary shop, before acquisition."""

from dataclasses import dataclass, replace

from games.balatro.card import BalatroCard
from games.balatro.env.card_order import VANILLA_BASE_CREATION_ORDER, VANILLA_ENHANCED_POOL
from games.balatro.env.shop_generation import ShopCardTypePoll, require_exact_normal_shop_ante
from games.balatro.env.shop_pricing import vanilla_card_cost
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


@dataclass(frozen=True)
class GeneratedShopPlayingCardItem:
    rank: str
    suit: str
    enhancement: str | None
    edition: str | None
    price: int
    coupon_original_price: int | None = None

    # Number of retained physical cards older than this offer. This is private
    # shuffle metadata, never a policy input.
    created_after: int | None = None

    @property
    def base_cost(self) -> int:
        return 1

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if (
            (self.rank, self.suit) not in VANILLA_BASE_CREATION_ORDER
            or self.enhancement not in (None, *VANILLA_ENHANCED_POOL)
            or self.edition not in (None, "Foil", "Holographic", "Polychrome")
            or (self.created_after is not None and (
                type(self.created_after) is not int or self.created_after < 0
            ))
            or type(self.price) is not int
            or self.price < 0
            or (self.coupon_original_price is None and self.price == 0)
            or (self.coupon_original_price is not None and (
                type(self.coupon_original_price) is not int
                or self.coupon_original_price < 1 or self.price != 0
            ))
        ):
            raise HeadlessTransitionError("invalid shop playing card")

    def materialize(self) -> BalatroCard:
        return BalatroCard(self.rank, self.suit, enhancement=self.enhancement, edition=self.edition)


def validate_playing_card_inventory(state) -> None:
    from games.balatro.env.voucher_capabilities import (
        expected_main_shop_slots_for_vouchers, shop_pricing_vouchers_are_exact,
    )

    if type(state.shop_playing_cards) is not list:
        raise HeadlessTransitionError("invalid playing-card inventory")
    if not state.shop_playing_cards:
        return
    slots = expected_main_shop_slots_for_vouchers(state)
    if (
        slots is None or "v_magic_trick" not in state.vouchers
        or not shop_pricing_vouchers_are_exact(state)
        or state.shop_inflation_observed is not True
        or len(state.shop_playing_cards) + len(state.shop_consumables) + len(state.shop_jokers) > slots
    ):
        raise HeadlessTransitionError("invalid playing-card shop authority")
    previous = 0
    for item in state.shop_playing_cards:
        if type(item) is not GeneratedShopPlayingCardItem:
            raise HeadlessTransitionError("missing playing-card metadata")
        item.validate()
        if item.created_after is not None:
            if state.owned_deck is None or not previous <= item.created_after <= len(state.owned_deck):
                raise HeadlessTransitionError("shop playing-card creation order is invalid")
            previous = item.created_after
        if (item.edition or item.enhancement) and "v_illusion" not in state.vouchers:
            raise HeadlessTransitionError("shop modifier requires Illusion")
        expected = vanilla_card_cost(
            item.base_cost, edition=item.edition, inflation=state.shop_inflation,
            discount_percent=state.shop_discount_percent,
        )
        if (item.coupon_original_price or item.price) != expected:
            raise HeadlessTransitionError("invalid playing-card price")


def generate_shop_playing_card(
    poll: ShopCardTypePoll,
) -> tuple[HeadlessRunState, GeneratedShopPlayingCardItem]:
    """Use shop-specific front and enhancement streams. No Standard Pack seal roll."""
    state = poll.run.public
    ante = require_exact_normal_shop_ante(state)
    if (
        poll.card_type not in ("Base", "Enhanced")
        or state.vouchers_observed is not True
        or "v_magic_trick" not in state.vouchers
        or ((poll.card_type == "Enhanced" or poll.playing_card_edition is not None)
            and "v_illusion" not in state.vouchers)
        or state.shop_inflation_observed is not True
        or state.shop_discount_percent_observed is not True
    ):
        raise HeadlessTransitionError("shop playing card requires exact Voucher and pricing authority")
    generated = poll.run.copy()
    rng = generated.rng
    enhancement = None
    if poll.card_type == "Enhanced":
        idx = rng.pseudorandom_element_index(len(VANILLA_ENHANCED_POOL), f"Enhancedsho{ante}")
        enhancement = VANILLA_ENHANCED_POOL[idx]
    idx = rng.pseudorandom_element_index(len(VANILLA_BASE_CREATION_ORDER), f"frontsho{ante}")
    rank, suit = VANILLA_BASE_CREATION_ORDER[idx]
    price = vanilla_card_cost(
        1, edition=poll.playing_card_edition, inflation=state.shop_inflation,
        discount_percent=state.shop_discount_percent,
    )
    return generated, GeneratedShopPlayingCardItem(
        rank, suit, enhancement, poll.playing_card_edition, price,
        created_after=len(generated.require_playing_card_order()) if generated.playing_card_order is not None else None,
    )


def can_buy_playing_card(run: HeadlessRunState, slot: int) -> bool:
    from games.balatro.env.card_order import BASE_DECK_CARD_COUNT, MAX_DNA_DECK_CARDS
    from games.balatro.env.dna_copy import require_card_addition_callbacks
    from games.balatro.env.round_zones import require_full_retained_preblind_deck
    from games.balatro.env.transition import can_afford_shop_price

    state = run.public
    if (
        state.phase != "SHOP" or not state.shop_active
        or type(slot) is not int or not 0 <= slot < len(state.shop_playing_cards)
        or type(run.profile_unlocks_enabled) is not bool
        or type(run.playing_cards_bought) is not int or run.playing_cards_bought < 0
    ):
        return False
    # Game:main_menu checks the career threshold, not the in-shop purchase.
    try:
        validate_playing_card_inventory(state)
        require_full_retained_preblind_deck(run)
        require_card_addition_callbacks(run)
        order = run.require_playing_card_order()
        offer = state.shop_playing_cards[slot]
        return (
            offer.created_after is not None
            and offer.created_after >= BASE_DECK_CARD_COUNT - len(run.removed_original_cards)
            and can_afford_shop_price(state, offer.price)
            and len(order) < MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
            and run.has_bounded_base_copy_order([*order, offer.materialize()])
        )
    except HeadlessTransitionError:
        return False


def buy_playing_card(run: HeadlessRunState, slot: int) -> HeadlessRunState:
    from games.balatro.env.dna_copy import append_permanent_playing_card
    from games.balatro.env.round_zones import emplace_standard_card

    if not can_buy_playing_card(run, slot):
        raise HeadlessTransitionError("illegal shop playing-card purchase")
    result = run.copy()
    state = result.public
    offer = state.shop_playing_cards.pop(slot)
    card = offer.materialize()
    card.facing_observed = True
    card.played_this_ante_observed = True
    state.money -= offer.price
    if result.profile_unlocks_enabled:
        result.playing_cards_bought += 1
    # The physical offer predates any later pack additions. Buying display
    # slots in reverse order must not reverse the next seeded shuffle.
    if result.playing_card_order is state.owned_deck:
        result.playing_card_order = list(state.owned_deck)
    append_permanent_playing_card(result, card)
    order = result.playing_card_order
    order.insert(offer.created_after, order.pop())
    state.shop_playing_cards[slot:] = [
        replace(other, created_after=other.created_after + 1)
        if other.created_after is not None else other
        for other in state.shop_playing_cards[slot:]
    ]
    emplace_standard_card(result, card)
    return result
