"""Exact fail-closed Joker-sale ownership for training and Verdant Leaf.

Vanilla selling a Joker removes it from the Joker area, runs the card's
``remove_from_deck`` inverse lifecycle, credits ``sell_cost``, and disables
Verdant Leaf. The headless shop boundary permits explicitly audited inventory-
only Jokers plus the audited resource inverses for Juggler, Drunkard and
Merry Andy. Other resource-sensitive and persistent-state Jokers remain fail-
closed until their inverse lifecycle is owned.
"""

from __future__ import annotations

from games.balatro.card import BalatroCard
from games.balatro.env.card_sale import require_sale_callbacks, settle_card_sale
from games.balatro.env.joker_removal import (
    INVENTORY_ONLY_JOKER_REMOVAL_TYPES,
    remove_validated_owned_joker,
)
from games.balatro.env.joker_tactical_capabilities import joker_edition_lifecycle_is_exact
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.tag_selection import acquire_double_tag
from games.balatro.joker import JokerContext
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.invisible_joker import InvisibleJoker
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.troubadour import TroubadourJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.juggler import JugglerJoker


def _validate_owned_joker_identity(
    run: HeadlessRunState,
    joker_index: int,
    *,
    allow_shop_resources: bool = False,
) -> int:
    """Validate an owned Joker sale and return its exact sell value."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if isinstance(joker_index, bool) or not isinstance(joker_index, int):
        raise HeadlessTransitionError("joker index must be an exact integer")
    if joker_index < 0 or joker_index >= len(state.jokers):
        raise HeadlessTransitionError("joker index is out of range")
    if isinstance(state.money, bool) or not isinstance(state.money, int):
        raise HeadlessTransitionError("Joker sale requires exact integer money")

    joker = state.jokers[joker_index]
    owned_inverse = (
        type(joker) in INVENTORY_ONLY_JOKER_REMOVAL_TYPES
        or (allow_shop_resources and type(joker) in (
            JugglerJoker, DrunkardJoker, MerryAndyJoker, StuntmanJoker, TroubadourJoker, TurtleBeanJoker,
        ))
    )
    if not owned_inverse:
        raise HeadlessTransitionError(
            "Joker sale inverse lifecycle is not exactly owned for this Joker"
        )
    if type(joker) is TroubadourJoker and (
        type(state.hand_size) is not int or state.hand_size < 3
        or state.round_reset_hands_observed is not True
        or type(state.round_reset_hands) is not int or state.round_reset_hands < 0
    ):
        raise HeadlessTransitionError("Troubadour sale requires exact hand size and hand allowance")
    if type(joker) is TurtleBeanJoker and (
        not joker.has_active_bonus() or type(state.hand_size) is not int or state.hand_size <= joker.hand_size
    ):
        raise HeadlessTransitionError("Turtle Bean sale requires exact remaining hand size")
    if type(joker) is StuntmanJoker and (type(state.hand_size) is not int or state.hand_size < 1):
        raise HeadlessTransitionError("Stuntman sale requires exact positive hand size")
    if type(joker) is JugglerJoker and (
        type(state.hand_size) is not int or state.hand_size < 1
    ):
        raise HeadlessTransitionError(
            "Juggler sale requires exact positive hand size"
        )
    if type(joker) is MerryAndyJoker and (
        type(state.hand_size) is not int or state.hand_size < 0
        or state.round_reset_discards_observed is not True
        or type(state.round_reset_discards) is not int or state.round_reset_discards < 3
    ):
        raise HeadlessTransitionError("Merry Andy sale requires exact hand size and discard allowance")
    if type(joker) is DrunkardJoker:
        if state.round_reset_discards_observed is not True:
            raise HeadlessTransitionError(
                "Drunkard sale requires authoritative round-reset discards"
            )
        if (
            type(state.round_reset_discards) is not int
            or state.round_reset_discards < 1
        ):
            raise HeadlessTransitionError(
                "Drunkard sale requires exact positive round-reset discards"
            )
    if getattr(joker, "eternal", False):
        raise HeadlessTransitionError("Eternal Joker cannot be sold")
    if not joker_edition_lifecycle_is_exact(
        type(joker), getattr(joker, "edition", None), center_key=getattr(joker, "center", None),
    ):
        raise HeadlessTransitionError("Joker editions remain fail-closed for sale")
    require_sale_callbacks(state, joker_index=joker_index)

    from games.balatro.env.shop_pricing import require_current_gift_price

    require_current_gift_price(joker)
    sell_cost = getattr(joker, "sell_cost", None)
    if isinstance(sell_cost, bool) or not isinstance(sell_cost, int) or sell_cost < 0:
        raise HeadlessTransitionError("Joker sale requires exact nonnegative sell_cost")
    if run.joker_order_state is not None:
        run.require_joker_order_state()
    return sell_cost


def _validate_invisible_sale(run: HeadlessRunState, index: int) -> None:
    from games.balatro.env.joker_copy import copy_inventory_joker
    from games.balatro.env.shop_items import owned_joker_metadata
    from games.balatro.env.voucher_capabilities import shop_pricing_vouchers_are_exact

    state = run.public
    sold = state.jokers[index]
    if type(sold) is not InvisibleJoker:
        return
    owned_joker_metadata(sold, run)
    if sold.debuffed or sold.rounds < 2 or len(state.jokers) == 1:
        return
    if (
        type(state.joker_slots) is not int or len(state.jokers) > state.joker_slots
        or not shop_pricing_vouchers_are_exact(state) or state.shop_inflation_observed is not True
    ):
        raise HeadlessTransitionError("Invisible Joker requires exact slots and pricing")
    run.require_joker_order_state()
    # Do not consult private RNG to decide whether the sale is legal.
    for i, source in enumerate(state.jokers):
        if i != index:
            owned_joker_metadata(source, run)
            copy_inventory_joker(run, source, "Invisible Joker")


def _copy_on_invisible_sale(run: HeadlessRunState) -> None:
    from games.balatro.env.joker_copy import copy_inventory_joker
    from games.balatro.env.transition import ShopTransitionEngine

    state = run.public
    if not state.jokers:
        return
    index = run.rng.pseudorandom_element_index(len(state.jokers), "invisible")
    source = run.require_joker_order_state().creation_order[index]
    copied = copy_inventory_joker(run, source, "Invisible Joker")
    if type(copied) is InvisibleJoker:
        copied.rounds = 0
    if not ShopTransitionEngine.joker_has_acquisition_capacity(state, copied):
        raise HeadlessTransitionError("Invisible Joker copy exceeds exact capacity")
    run.require_joker_order_state().acquire(copied, state.jokers)
    state.jokers.append(copied)


def _sell_owned_joker(
    run: HeadlessRunState,
    joker_index: int,
    sell_cost: int,
) -> HeadlessRunState:
    """Credit sale proceeds after the shared exact inverse succeeds."""
    next_run = remove_validated_owned_joker(run, joker_index)
    sold = run.public.jokers[joker_index]
    if type(sold) is DietColaJoker:
        context = JokerContext(
            state=next_run.public, trigger="SOLD", data={"sold_joker": sold}
        )
        if sold.apply(context).data.get("double_tag"):
            acquire_double_tag(next_run)
    if type(sold) is InvisibleJoker and not sold.debuffed and sold.rounds == 2:
        _copy_on_invisible_sale(next_run)
    settle_card_sale(next_run.public, sell_cost)
    return next_run


def validate_joker_sale_exact(run: HeadlessRunState, joker_index: int) -> None:
    """Validate the first exact strategic SELL_JOKER boundary.

    Main-shop sales require an audited inverse. Resource changes here
    affect the next round and must not alter remaining discards mid-hand.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if run.public.phase != "SHOP" or not run.public.shop_active:
        raise HeadlessTransitionError("exact SELL_JOKER requires active SHOP")
    _validate_owned_joker_identity(
        run,
        joker_index,
        allow_shop_resources=True,
    )
    if getattr(run.public.jokers[joker_index], "center", None) == "j_ring_master":
        # Removing the last exception must leave a supported inventory.
        remove_validated_owned_joker(run, joker_index)
    _validate_invisible_sale(run, joker_index)
    joker = run.public.jokers[joker_index]
    if type(joker) is DietColaJoker:
        if (
            joker.center != "j_diet_cola"
            or joker.debuffed is not False
            or not run.pending_tags_are_exact()
        ):
            raise HeadlessTransitionError("Diet Cola sale requires exact active Joker and Tags")
        run.require_tag_profile_state()


def can_sell_joker_exact(run: HeadlessRunState, joker_index: int) -> bool:
    """Return exact sale legality without mutating state or RNG."""
    try:
        validate_joker_sale_exact(run, joker_index)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def sell_joker_exact(run: HeadlessRunState, joker_index: int) -> HeadlessRunState:
    """Sell one audited Joker with an owned inverse during the active shop."""
    validate_joker_sale_exact(run, joker_index)
    sell_cost = _validate_owned_joker_identity(
        run,
        joker_index,
        allow_shop_resources=True,
    )

    return _sell_owned_joker(run, joker_index, sell_cost)


def _permanent_cards(run: HeadlessRunState) -> list[BalatroCard]:
    cards = run.require_playing_card_order()
    if not cards:
        raise HeadlessTransitionError("Verdant Leaf requires authoritative permanent cards")
    if any(not isinstance(card, BalatroCard) for card in cards):
        raise HeadlessTransitionError("Verdant Leaf permanent cards are malformed")
    return cards


def _require_verdant_all_card_debuff(run: HeadlessRunState) -> None:
    """Prove the exact active Verdant all-playing-card debuff boundary."""
    state = run.public
    if state.boss_name != "Verdant Leaf":
        raise HeadlessTransitionError("Verdant Leaf cleanup requires Verdant Leaf boss")
    if state.blind is None:
        raise HeadlessTransitionError("Verdant Leaf cleanup requires blind state")
    cards = _permanent_cards(run)
    if any(not card.debuffed for card in cards):
        raise HeadlessTransitionError(
            "Verdant Leaf cleanup requires the owned all-card debuff state"
        )


def require_verdant_leaf_debuff_state(run: HeadlessRunState) -> None:
    """Validate the canonical active all-playing-card debuff state."""
    _require_verdant_all_card_debuff(run)


def _clear_verdant_playing_cards(run: HeadlessRunState) -> HeadlessRunState:
    next_run = run.copy()
    for card in next_run.require_playing_card_order():
        card.debuffed = False
    return next_run


def apply_verdant_leaf_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Mirror active Verdant Leaf debuffing every non-Joker playing card."""
    state = run.public
    if state.boss_name != "Verdant Leaf":
        raise HeadlessTransitionError("Verdant Leaf debuff requires Verdant Leaf boss")
    if state.blind is None:
        raise HeadlessTransitionError("Verdant Leaf requires active blind state")
    if getattr(state.blind, "disabled", False):
        raise HeadlessTransitionError("disabled Verdant Leaf cannot apply card debuffs")
    cards = _permanent_cards(run)
    if any(card.debuffed for card in cards):
        raise HeadlessTransitionError(
            "Verdant Leaf start requires clean pre-blind card debuff state"
        )

    next_run = run.copy()
    for card in next_run.require_playing_card_order():
        card.debuffed = True
    return next_run


def clear_verdant_leaf_defeat_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Mirror normal ``Blind:defeat`` reset clearing Verdant card debuffs.

    Vanilla normal defeat eventually calls ``set_blind(nil, nil, true)``.  The
    blank reset blind re-evaluates every permanent playing card as non-debuffed,
    but this path is *not* a ``Blind:disable`` event and must not manufacture
    ``blind.disabled = true``.  Keep this distinct from sale/Chicot cleanup.
    """
    _require_verdant_all_card_debuff(run)
    if bool(getattr(run.public.blind, "disabled", False)):
        raise HeadlessTransitionError(
            "Verdant normal defeat cleanup requires an active, non-disabled blind"
        )
    return _clear_verdant_playing_cards(run)


def clear_verdant_leaf_debuff(run: HeadlessRunState) -> HeadlessRunState:
    """Mirror disabled Verdant re-evaluating all permanent cards as non-debuffed.

    Vanilla ``Blind:disable`` sets ``self.disabled`` before calling
    ``debuff_card`` across playing cards. Verdant's disabled path therefore
    clears every playing-card debuff. Keep that inverse centralized so Chicot
    and the minimum Verdant sale lifecycle cannot diverge.
    """
    _require_verdant_all_card_debuff(run)

    next_run = _clear_verdant_playing_cards(run)
    next_run.public.blind.disabled = True
    return next_run


def _require_visible_boss_sale(run: HeadlessRunState) -> None:
    from games.balatro.env.round_zones import require_exact_selecting_hand_zones

    state = run.public
    if (
        state.phase != "SELECTING_HAND" or state.shop_active
        or state.boss_name in (None, "Amber Acorn", "Crimson Heart")
        or getattr(state.blind, "disabled", None) is not False
        or state.blind.modifiers or state.blind.tag_key is not None
        or type(state.blind.requirement) is not int or type(state.score) is not int
        or not 0 <= state.score < state.blind.requirement
    ):
        raise HeadlessTransitionError("Joker sale requires an exact active visible Boss")
    require_exact_selecting_hand_zones(run)


def sell_during_boss(run: HeadlessRunState, joker_index: int) -> HeadlessRunState:
    """Dispatch a public tactical sale without extending shop-only inverses."""
    from games.balatro.jokers.luchador import LuchadorJoker

    if (run.public.boss_name == "Verdant Leaf" and type(joker_index) is int
            and 0 <= joker_index < len(run.public.jokers)
            and type(run.public.jokers[joker_index]) is not LuchadorJoker):
        _require_visible_boss_sale(run)
        return sell_static_joker_during_verdant(run, joker_index)
    return sell_luchador_during_boss(run, joker_index)


def sell_luchador_during_boss(run: HeadlessRunState, joker_index: int) -> HeadlessRunState:
    """Sell a visible Luchador and resolve its active Boss inverse exactly once."""
    from games.balatro.env.boss_disable import disable_supported_boss, require_disabled_boss_tactics
    from games.balatro.env.round_lifecycle import enter_round_eval_on_clear
    from games.balatro.env.shop_items import owned_joker_metadata
    from games.balatro.jokers.luchador import LuchadorJoker

    state = run.public
    _require_visible_boss_sale(run)
    price = _validate_owned_joker_identity(run, joker_index)
    sold = state.jokers[joker_index]
    if type(sold) is not LuchadorJoker:
        raise HeadlessTransitionError("tactical sale requires Luchador")
    owned_joker_metadata(sold, run)
    context = JokerContext(state=state, trigger="SOLD", data={"sold_joker": sold})
    if not sold.apply(context).data.get("boss_blind_disabled"):
        raise HeadlessTransitionError("Luchador requires an active effect")
    result = disable_supported_boss(_sell_owned_joker(run, joker_index, price))
    require_disabled_boss_tactics(result)
    enter_round_eval_on_clear(result)
    return result


def sell_static_joker_during_verdant(
    run: HeadlessRunState,
    joker_index: int,
) -> HeadlessRunState:
    """Sell one exact inventory-only Joker and disable active Verdant Leaf.

    This is intentionally not the final general ``SELL_JOKER`` action owner.
    It establishes the exact mechanical boundary required by Verdant while the
    environment contract remains ``PLANNED``.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase != "SELECTING_HAND":
        raise HeadlessTransitionError(
            "Verdant Joker sale currently requires SELECTING_HAND phase"
        )
    if state.boss_name != "Verdant Leaf" or state.blind is None:
        raise HeadlessTransitionError("Verdant Joker sale requires active Verdant Leaf")
    if getattr(state.blind, "disabled", False):
        raise HeadlessTransitionError("Verdant Leaf is already disabled")
    sell_cost = _validate_owned_joker_identity(run, joker_index)
    _validate_invisible_sale(run, joker_index)
    if type(state.jokers[joker_index]) is DietColaJoker:
        raise HeadlessTransitionError("Diet Cola sale during Verdant Leaf is not owned")

    cards = _permanent_cards(run)
    if any(not card.debuffed for card in cards):
        raise HeadlessTransitionError(
            "Verdant Joker sale requires active owned all-card debuff"
        )

    next_run = _sell_owned_joker(run, joker_index, sell_cost)
    return clear_verdant_leaf_debuff(next_run)
