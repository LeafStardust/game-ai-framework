"""Exact ordinary blind-clear / cash-out transition for R2.

This module composes the already-owned round-end card-zone repopulation with the
Red Deck / White Stake economy slice whose vanilla semantics are exact. It stops
at an active, ungenerated SHOP; deterministic shop inventory generation remains a
separate owner.
"""

from __future__ import annotations

from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.deal import _public_card_sort_key
from games.balatro.env.round_zones import repopulate_round_end_deck
from games.balatro.env.transition import (
    _EXACT_R1_JOKER_ACQUISITION_TYPES,
    _OWNED_DECK_SCORING_TYPES,
    HeadlessRunState,
    HeadlessTransitionError,
)
from games.balatro.env.voucher_capabilities import (
    expected_base_reroll_cost_for_vouchers,
    reroll_cost_is_exact,
    expected_interest_cap_for_vouchers,
    expected_joker_edition_rate_for_vouchers,
    expected_planet_rate_for_vouchers,
    expected_shop_discount_percent_for_vouchers,
    expected_tarot_rate_for_vouchers,
    interest_cap_vouchers_are_exact,
    shop_generation_vouchers_are_exact,
    shop_pricing_vouchers_are_exact,
)
from games.balatro.joker import JokerContext
from games.balatro.jokers.satellite import SatelliteJoker
from games.balatro.jokers.cloud_9 import Cloud9Joker
from games.balatro.jokers.delayed_gratification import DelayedGratificationJoker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.seance import SeanceJoker
from games.balatro.jokers.eight_ball import EightBallJoker
from games.balatro.jokers.flash_card import FlashCardJoker
from games.balatro.jokers.madness import MadnessJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.invisible_joker import InvisibleJoker
from games.balatro.jokers.hit_the_road import HitTheRoadJoker
from games.balatro.jokers.gift_card import GiftCardJoker
from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.jokers.ancient_joker import AncientJoker
from games.balatro.jokers.arrowhead import ArrowheadJoker
from games.balatro.jokers.astronomer import AstronomerJoker
from games.balatro.jokers.baron import BaronJoker
from games.balatro.jokers.baseball_card import BaseballCardJoker
from games.balatro.jokers.blackboard import BlackboardJoker
from games.balatro.jokers.bloodstone import BloodstoneJoker
from games.balatro.jokers.blueprint import BlueprintJoker
from games.balatro.jokers.bootstraps import BootstrapsJoker
from games.balatro.jokers.brainstorm import BrainstormJoker
from games.balatro.jokers.burglar import BurglarJoker
from games.balatro.jokers.burnt_joker import BurntJoker
from games.balatro.jokers.business_card import BusinessCardJoker
from games.balatro.jokers.card_sharp import CardSharpJoker
from games.balatro.jokers.cartomancer import CartomancerJoker
from games.balatro.jokers.cavendish import CavendishJoker
from games.balatro.jokers.dagger import DaggerJoker
from games.balatro.jokers.certificate import CertificateJoker
from games.balatro.jokers.chaos_the_clown import ChaosTheClownJoker
from games.balatro.jokers.perkeo import PerkeoJoker
from games.balatro.jokers.chicot import ChicotJoker
from games.balatro.jokers.credit_card import CreditCardJoker
from games.balatro.jokers.the_duo import TheDuoJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.glass_joker import GlassJoker
from games.balatro.jokers.popcorn import PopcornJoker
from games.balatro.jokers.gros_michel import GrosMichelJoker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.hallucination import HallucinationJoker
from games.balatro.jokers.to_do_list import ToDoListJoker
from games.balatro.jokers.mail_in_rebate import MailInRebateJoker
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.mime import MimeJoker
from games.balatro.scoring import BalatroScorer
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.troubadour import TroubadourJoker


_BASE_INTEREST_AMOUNT = 1

_ROUND_END_INERT_JOKER_TYPES = (
    *_EXACT_R1_JOKER_ACQUISITION_TYPES,
    *_OWNED_DECK_SCORING_TYPES,
    CastleJoker,
    SeanceJoker,
    EightBallJoker,
    FlashCardJoker,
    MadnessJoker,
    DNAJoker,
    FacelessJoker,
    DietColaJoker,
    GiftCardJoker,
    EggJoker,
    ConstellationJoker,
    AncientJoker,
    ArrowheadJoker,
    AstronomerJoker,
    BaronJoker,
    BaseballCardJoker,
    BlackboardJoker,
    BloodstoneJoker,
    BlueprintJoker,
    BootstrapsJoker,
    BrainstormJoker,
    BurglarJoker,
    BurntJoker,
    BusinessCardJoker,
    CardSharpJoker,
    CartomancerJoker,
    CavendishJoker,
    DaggerJoker,
    CertificateJoker,
    ChaosTheClownJoker,
    PerkeoJoker,
    ChicotJoker,
    CreditCardJoker,
    FortuneTellerJoker,
    TheDuoJoker,
    CanioJoker,
    GlassJoker,
    GrosMichelJoker,
    CampfireJoker,
    VampireJoker,
    HallucinationJoker,
    GreenJoker,
    MailInRebateJoker,
    RunnerJoker,
    SixthSenseJoker,
    SupernovaJoker,
    MidasMaskJoker,
    StuntmanJoker,
    DrunkardJoker,
    TurtleBeanJoker,
    TroubadourJoker,
    ToTheMoonJoker,
    MerryAndyJoker,
)

_ROUND_END_DOLLAR_JOKER_TYPES = (
    GoldenJoker,
    Cloud9Joker,
    DelayedGratificationJoker,
    SatelliteJoker,
    RocketJoker,
)


def _unsupported_round_end_jokers(jokers) -> list[str]:
    supported = (*_ROUND_END_INERT_JOKER_TYPES, *_ROUND_END_DOLLAR_JOKER_TYPES)
    return [
        type(joker).__name__
        for joker in jokers
        if type(joker) not in supported
        or (type(joker) is BurglarJoker and getattr(joker, "center", None) != "j_burglar")
    ]


def _require_exact_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise HeadlessTransitionError(f"{name} must be an exact integer")
    return value


def baseline_interest_dollars(money: int, interest_cap: int = 25) -> int:
    """Return vanilla normal-mode interest from pre-payout current money."""
    money = _require_exact_int("money", money)
    interest_cap = _require_exact_int("interest_cap", interest_cap)
    if interest_cap < 0:
        raise HeadlessTransitionError("interest_cap cannot be negative")
    if money < 5:
        return 0
    return _BASE_INTEREST_AMOUNT * min(money // 5, interest_cap // 5)


def _round_end_interest_dollars(run: HeadlessRunState, money: int, interest_cap: int) -> int:
    interest = baseline_interest_dollars(money, interest_cap)
    if not interest:
        return 0
    moons = [joker for joker in run.public.jokers if type(joker) is ToTheMoonJoker]
    if not moons:
        return interest
    context = JokerContext(state=run.public, trigger="INTEREST_CALCULATED")
    for joker in moons:
        joker.apply(context)
    return interest * (_BASE_INTEREST_AMOUNT + context.data.get("interest_bonus", 0))


def _held_mime_retriggers(state) -> int:
    """Resolve copies in physical order, as for held cards during scoring."""
    from games.balatro.live.copy_projection import resolve_copy_target

    if not any(type(joker) is MimeJoker for joker in state.jokers):
        return 0
    count = 0
    for joker in state.jokers:
        target, resolved = resolve_copy_target(joker, state)
        if not resolved:
            raise HeadlessTransitionError("Mime requires exact held-card copy targets")
        if type(target) is MimeJoker:
            count += 1
    return count


def _held_gold_dollars(run: HeadlessRunState) -> int:
    """Resolve Gold held effects before vanilla reads the interest balance."""
    state = run.public
    gold_cards = [
        card for card in state.hand
        if card.enhancement == "Gold" and not card.debuffed
    ]
    if not gold_cards:
        return 0
    mime_retriggers = _held_mime_retriggers(state)
    return 3 * sum(
        BalatroScorer._held_card_trigger_count(card, mime_retriggers)
        for card in gold_cards
    )


def apply_round_end_blue_seals(run: HeadlessRunState) -> HeadlessRunState:
    """Reserve free slots for active Blue Seals and their Mime retriggers."""
    from games.balatro.env.shop_consumable_generation_state import generate_held_planets_for_hand

    state = run.public
    seals = [card for card in state.hand if card.seal == "Blue" and not card.debuffed]
    if not seals:
        return run
    if type(state.consumable_slots) is not int or state.consumable_slots < 0:
        raise HeadlessTransitionError("Blue Seal requires exact consumable capacity")
    room = state.consumable_slots - len(state.consumables)
    if room <= 0:
        return run
    mime = _held_mime_retriggers(state)
    return generate_held_planets_for_hand(run, state.last_played_hand, min(room, len(seals) * (1 + mime)))


def apply_round_end_effects(run: HeadlessRunState) -> HeadlessRunState:
    """Resolve shared winning-round effects before removing any Boss debuffs."""
    result = run.copy()
    for joker in result.public.jokers:
        if type(joker) is ToDoListJoker and not joker.debuffed:
            from games.balatro.env.to_do_list_round import draw_target

            joker.set_target_hand(draw_target(result, joker.target_hand.value))
        if type(joker) in (HitTheRoadJoker, InvisibleJoker) and not joker.debuffed:
            joker.apply(JokerContext(state=result.public, trigger="ROUND_ENDED"))
    apply_round_end_sell_growth(result)
    result = apply_round_end_blue_seals(result)
    return apply_round_end_joker_extinction(result)


def apply_round_end_sell_growth(run: HeadlessRunState) -> None:
    """Process owned sale values before held Blue Seals generate new cards."""
    from dataclasses import replace

    from games.balatro.consumable import PlanetCard
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
    from games.balatro.env.shop_items import owned_joker_metadata, restore_joker_gift
    from games.balatro.env.shop_pricing import gift_bonus, held_consumable_sell_cost
    from games.balatro.env.spectral_inventory import GeneratedHeldSpectral

    state = run.public
    context = JokerContext(state=state, trigger="ROUND_ENDED", data={})
    for joker in state.jokers:
        if type(joker) is GiftCardJoker:
            joker.apply(context)
    increment = context.data.get("gift_bonus", 0)
    if increment:
        for joker in state.jokers:
            owned_joker_metadata(joker, run)
        for card in state.consumables:
            if not (
                type(card) is GeneratedHeldSpectral
                or type(card) is GeneratedShopConsumableItem and card.card_type == "Tarot"
                or type(card) is PlanetCard and hasattr(card, "price")
            ):
                raise HeadlessTransitionError("Gift Card requires exact held consumables")
            held_consumable_sell_cost(card)
        for joker in state.jokers:
            restore_joker_gift(joker, gift_bonus(joker) + increment)
        for index, card in enumerate(state.consumables):
            bonus = gift_bonus(card) + increment
            if type(card) is PlanetCard:
                card.gift_bonus = bonus
            else:
                state.consumables[index] = replace(card, gift_bonus=bonus)
    apply_round_end_egg_growth(run)


def apply_round_end_egg_growth(run: HeadlessRunState) -> None:
    from games.balatro.env.shop_pricing import reprice_held_egg

    state = run.public
    for joker in state.jokers:
        if type(joker) is not EggJoker or joker.debuffed:
            continue
        reprice_held_egg(joker, inflation=state.shop_inflation, discount_percent=state.shop_discount_percent)
        joker.apply(JokerContext(state=state, trigger="ROUND_ENDED"))
        reprice_held_egg(joker, inflation=state.shop_inflation, discount_percent=state.shop_discount_percent)


def apply_round_end_joker_extinction(run: HeadlessRunState) -> HeadlessRunState:
    from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact, remove_validated_owned_joker
    from games.balatro.env.joker_tactical_capabilities import joker_edition_lifecycle_is_exact
    from games.balatro.env.shop_generation_state import record_gros_michel_extinction

    normal = normal_probability_multiplier(run.public, event="Extinction")
    gros_michel_extinct = False
    extinct_indices = []
    for index, joker in enumerate(run.public.jokers):
        if type(joker) is TurtleBeanJoker:
            if (
                not joker.has_active_bonus() or getattr(joker, "center", None) != "j_turtle_bean"
                or joker.debuffed is not False or getattr(joker, "edition", None) is not None
                or getattr(joker, "eternal", False) is not False
                or type(run.public.hand_size) is not int or run.public.hand_size <= joker.hand_size
            ):
                raise HeadlessTransitionError("round end requires exact Turtle Bean capacity")
            if joker.hand_size == 1:
                run.require_joker_order_state()
                extinct_indices.append(index)
            else:
                joker.apply(JokerContext(state=run.public, trigger="ROUND_ENDED"))
                run.public.hand_size -= 1
            continue
        if type(joker) is PopcornJoker:
            if type(joker.mult) is not int or joker.mult not in PopcornJoker.ACTIVE_VALUES:
                raise HeadlessTransitionError("round end requires exact Popcorn Mult")
            joker.apply(JokerContext(state=run.public, trigger="ROUND_ENDED"))
            if joker.mult == 0:
                extinct_indices.append(index)
            continue
        if type(joker) is CavendishJoker:
            if (
                run.gros_michel_extinct is not True or getattr(joker, "center", None) != "j_cavendish"
                or joker.active is not True or type(joker.debuffed) is not bool
                or not joker_edition_lifecycle_is_exact(
                    type(joker), getattr(joker, "edition", None), center_key="j_cavendish",
                )
                or getattr(joker, "eternal", False) is not False
            ):
                raise HeadlessTransitionError("round end requires exact Cavendish state")
            if not joker.debuffed and run.rng.random("cavendish") < normal / 1000:
                extinct_indices.append(index)
            continue
        if type(joker) is not GrosMichelJoker:
            continue
        if (
            getattr(joker, "center", None) != "j_gros_michel"
            or joker.destroyed is not False
            or type(joker.mult) is not int
            or joker.mult != 15
            or type(joker.debuffed) is not bool
            or not joker_edition_lifecycle_is_exact(
                type(joker), getattr(joker, "edition", None), center_key="j_gros_michel",
            )
            or getattr(joker, "eternal", False) is not False
        ):
            raise HeadlessTransitionError("round end requires exact Gros Michel state")
        if not joker.debuffed and run.rng.random("gros_michel") < normal / 6:
            extinct_indices.append(index)
            gros_michel_extinct = True
    if gros_michel_extinct:
        run = record_gros_michel_extinction(run)
    for index in reversed(extinct_indices):
        if type(run.public.jokers[index]) is TurtleBeanJoker:
            # Removal reverses the last slot, just as selling the Bean would.
            run = remove_validated_owned_joker(run, index)
        else:
            run = destroy_inventory_only_joker_exact(run, index)
    return run


def _round_end_joker_dollars(run: HeadlessRunState) -> int:
    state = run.public
    total = 0
    for joker in state.jokers:
        if type(joker) not in _ROUND_END_DOLLAR_JOKER_TYPES:
            continue
        data: dict[str, object] = {}
        if type(joker) is Cloud9Joker:
            if state.owned_deck is None:
                raise HeadlessTransitionError(
                    "Cloud 9 cash-out requires authoritative owned_deck"
                )
            data["deck"] = state.owned_deck
        elif type(joker) is DelayedGratificationJoker:
            discards_used = _require_exact_int("discards_used", state.discards_used)
            discards_remaining = _require_exact_int(
                "discards_remaining", state.discards_remaining
            )
            if discards_used < 0:
                raise HeadlessTransitionError("discards_used cannot be negative")
            if discards_remaining < 0:
                raise HeadlessTransitionError("discards_remaining cannot be negative")
            data["discards_used"] = discards_used
            data["discards_remaining"] = discards_remaining
        elif type(joker) is SatelliteJoker:
            planets = run.require_used_planets()
            if joker.dollars != len(planets):
                raise HeadlessTransitionError("Satellite disagrees with Planet usage")
            if joker.debuffed:
                continue
            data["used_planets"] = planets
        elif type(joker) is RocketJoker:
            if not joker.has_valid_payout():
                raise HeadlessTransitionError("Rocket requires an odd positive payout and $2 growth")
            data["boss_blind"] = (
                state.blind is not None
                and getattr(state.blind, "type", None) is BlindType.BOSS
            )
        context = JokerContext(state=state, trigger="ROUND_ENDED", data=data)
        joker.apply(context)
        total += _require_exact_int("Joker cash-out dollars", context.data.get("money", 0))
        total += _require_exact_int(
            "Joker cash-out dollars",
            context.data.get("delayed_gratification_money", 0),
        )
    return total


def _require_exact_voucher_shop_state(
    run: HeadlessRunState,
) -> tuple[int, float, float, float, int, int]:
    """Validate supported Voucher consequences needed at cash-out/shop entry."""
    state = run.public
    if not shop_generation_vouchers_are_exact(state):
        raise HeadlessTransitionError(
            "ordinary cash-out does not own current Voucher generation modifiers"
        )
    if not shop_pricing_vouchers_are_exact(state):
        raise HeadlessTransitionError(
            "ordinary cash-out does not own current Voucher pricing modifiers"
        )
    if not interest_cap_vouchers_are_exact(state):
        raise HeadlessTransitionError(
            "ordinary cash-out does not own current Voucher interest-cap modifier"
        )

    discount = expected_shop_discount_percent_for_vouchers(state)
    edition = expected_joker_edition_rate_for_vouchers(state)
    tarot = expected_tarot_rate_for_vouchers(state)
    planet = expected_planet_rate_for_vouchers(state)
    base_reroll = expected_base_reroll_cost_for_vouchers(state)
    interest_cap = expected_interest_cap_for_vouchers(state)
    if any(
        value is None
        for value in (discount, edition, tarot, planet, base_reroll, interest_cap)
    ):
        raise HeadlessTransitionError("ordinary cash-out does not own Voucher consequences")
    if run.base_reroll_cost != base_reroll:
        raise HeadlessTransitionError(
            "persistent reroll cost does not match Voucher ownership"
        )
    if not reroll_cost_is_exact(run.base_reroll_cost, run.reroll_cost, run.d6_reroll_count):
        raise HeadlessTransitionError(
            "ordinary cash-out does not own temporary/free reroll modifiers"
        )
    return (
        int(discount),
        float(edition),
        float(tarot),
        float(planet),
        int(base_reroll),
        int(interest_cap),
    )


def cash_out_baseline_ordinary_blind(run: HeadlessRunState) -> HeadlessRunState:
    """Cash out one exactly supported ordinary Red/White blind."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase != "ROUND_EVAL":
        raise HeadlessTransitionError("baseline cash-out requires ROUND_EVAL phase")
    if state.blind is None:
        raise HeadlessTransitionError("baseline cash-out requires an active blind")
    blind_type = getattr(state.blind, "type", None)
    if blind_type not in {BlindType.SMALL, BlindType.BIG}:
        raise HeadlessTransitionError(
            "baseline cash-out currently supports Small/Big blinds only"
        )

    score = _require_exact_int("score", state.score)
    requirement = _require_exact_int(
        "blind requirement", getattr(state.blind, "requirement", None)
    )
    if requirement < 0:
        raise HeadlessTransitionError("blind requirement cannot be negative")
    saved = run.has_valid_round_save()
    if score < requirement and not saved:
        raise HeadlessTransitionError("cannot cash out an uncleared blind")

    money = _require_exact_int("money", state.money)
    hands_remaining = _require_exact_int("hands_remaining", state.hands_remaining)
    if hands_remaining < 0:
        raise HeadlessTransitionError("hands_remaining cannot be negative")
    blind_reward = _require_exact_int(
        "blind reward", getattr(state.blind, "reward", None)
    )
    if blind_reward < 0:
        raise HeadlessTransitionError("blind reward cannot be negative")

    unsupported_jokers = _unsupported_round_end_jokers(state.jokers)
    if unsupported_jokers:
        raise HeadlessTransitionError(
            "baseline cash-out does not yet own end-of-round Joker effects: "
            + ", ".join(unsupported_jokers)
        )
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError(
            "baseline cash-out does not yet own tag cash-out effects"
        )

    discount, edition, tarot, planet, base_reroll, interest_cap = (
        _require_exact_voucher_shop_state(run)
    )

    if state.shop_active or any(
        (
            state.shop_jokers,
            state.shop_consumables,
            state.shop_playing_cards,
            state.shop_boosters,
            state.shop_vouchers,
        )
    ):
        raise HeadlessTransitionError(
            "baseline cash-out requires an ungenerated shop boundary"
        )

    money += _held_gold_dollars(run)
    interest = _round_end_interest_dollars(run, money, interest_cap)
    round_end_run = apply_round_end_effects(run)
    joker_dollars = _round_end_joker_dollars(round_end_run)
    payout = (0 if saved else blind_reward) + hands_remaining + joker_dollars + interest

    if not state.round_reset_hands_observed or not state.round_reset_discards_observed:
        raise HeadlessTransitionError(
            "ordinary cash-out requires authoritative round-reset resources"
        )
    reset_hands = _require_exact_int("round_reset_hands", state.round_reset_hands)
    reset_discards = _require_exact_int(
        "round_reset_discards", state.round_reset_discards
    )
    if reset_hands < 0 or reset_discards < 0:
        raise HeadlessTransitionError("round-reset resources cannot be negative")

    next_run = repopulate_round_end_deck(round_end_run)
    next_state = next_run.public
    creation_order = next_run.require_playing_card_order()
    creation_index = {id(card): index for index, card in enumerate(creation_order)}
    next_run.rng.shuffle_in_place(
        next_run.draw_pile,
        f"cashout{state.ante}",
        sort_key=lambda card: creation_index[id(card)],
    )
    next_state.deck = sorted(next_run.draw_pile, key=_public_card_sort_key)
    next_state.money = money + payout
    next_state.score = 0
    next_state.blind_score = 0
    next_state.hands_remaining = max(1, reset_hands + next_run.round_bonus_hands)
    next_state.discards_remaining = max(
        0, reset_discards + next_run.round_bonus_discards
    )
    next_state.blind = Blind(blind_type, requirement=0, reward=0)
    next_run.saved_by_mr_bones = False
    next_state.phase = "SHOP"
    next_state.shop_active = True
    next_state.shop_inflation_observed = True
    next_state.shop_inflation = 0
    next_state.shop_discount_percent_observed = True
    next_state.shop_discount_percent = discount
    next_state.joker_generation_edition_rate = edition
    next_state.tarot_rate = tarot
    next_state.planet_rate = planet
    next_state.interest_cap = interest_cap
    if set(next_state.vouchers) & {"v_seed_money", "v_money_tree"}:
        next_state.interest_cap_observed = True

    next_run.base_reroll_cost = base_reroll
    next_run.reset_shop_rerolls()

    next_state.shop_jokers.clear()
    next_state.shop_consumables.clear()
    next_state.shop_playing_cards.clear()
    next_state.shop_boosters.clear()
    next_state.shop_vouchers.clear()
    return next_run
