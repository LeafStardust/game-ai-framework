"""Shared inverse Joker lifecycle for the admitted headless boundaries."""

from games.balatro.env.joker_order import JokerOrderError
from games.balatro.env.joker_tactical_capabilities import (
    joker_edition_lifecycle_is_exact,
    joker_edition_slot_bonus,
)
from games.balatro.env.transition import (
    HeadlessRunState,
    HeadlessTransitionError,
    _EXACT_R1_JOKER_ACQUISITION_TYPES,
    _OWNED_DECK_SCORING_TYPES,
)
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.cloud_9 import Cloud9Joker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.troubadour import TroubadourJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.jokers.madness import MadnessJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.gift_card import GiftCardJoker
from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.mail_in_rebate import MailInRebateJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.seance import SeanceJoker
from games.balatro.jokers.eight_ball import EightBallJoker
from games.balatro.jokers.flash_card import FlashCardJoker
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
from games.balatro.jokers.delayed_gratification import DelayedGratificationJoker
from games.balatro.jokers.the_duo import TheDuoJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.glass_joker import GlassJoker
from games.balatro.jokers.gros_michel import GrosMichelJoker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.hallucination import HallucinationJoker
from games.balatro.jokers.vampire import VampireJoker


INVENTORY_ONLY_JOKER_REMOVAL_TYPES = tuple(
    joker_type
    for joker_type in (
        *_EXACT_R1_JOKER_ACQUISITION_TYPES,
        *_OWNED_DECK_SCORING_TYPES,
        GoldenJoker,
        CastleJoker,
        Cloud9Joker,
        MadnessJoker,
        DNAJoker,
        FacelessJoker,
        DietColaJoker,
        GiftCardJoker,
        EggJoker,
        GreenJoker,
        ToTheMoonJoker,
        MailInRebateJoker,
        MidasMaskJoker,
        RocketJoker,
        RunnerJoker,
        SixthSenseJoker,
        SupernovaJoker,
        SeanceJoker,
        EightBallJoker,
        FlashCardJoker,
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
        DelayedGratificationJoker,
        FortuneTellerJoker,
        TheDuoJoker,
        CanioJoker,
        GlassJoker,
        GrosMichelJoker,
        CampfireJoker,
        HallucinationJoker,
        VampireJoker,
    )
    if joker_type is not JugglerJoker
)


def remove_validated_owned_joker(
    run: HeadlessRunState, joker_index: int
) -> HeadlessRunState:
    """Apply the validated inverse and retain the exact inventory and pool order."""
    next_run = run.copy()
    state = next_run.public
    removed = state.jokers[joker_index]
    if next_run.joker_order_state is not None:
        try:
            next_run.joker_order_state.remove(removed, state.jokers)
        except JokerOrderError as exc:
            raise HeadlessTransitionError(
                "cannot retain exact Joker order after removal"
            ) from exc
    if type(removed) is TroubadourJoker:
        state.hand_size -= 2
        state.round_reset_hands += 1
    elif type(removed) is TurtleBeanJoker:
        state.hand_size -= removed.hand_size
    elif type(removed) is StuntmanJoker:
        state.hand_size += 2
    elif type(removed) is JugglerJoker:
        state.hand_size -= 1
    elif type(removed) is DrunkardJoker:
        state.round_reset_discards -= 1
    elif type(removed) is MerryAndyJoker:
        state.hand_size += 1
        state.round_reset_discards -= 3
    slot_bonus = joker_edition_slot_bonus(removed)
    if slot_bonus and (type(state.joker_slots) is not int or state.joker_slots < slot_bonus):
        raise HeadlessTransitionError("Negative removal requires exact Joker capacity")
    state.joker_slots -= slot_bonus
    if type(removed) is ChaosTheClownJoker:
        next_run.validate_chaos_rerolls()
    state.jokers.pop(joker_index)
    if type(removed) is ChaosTheClownJoker:
        next_run.chaos_rerolls = (
            max(0, next_run.chaos_rerolls - 1)
            if any(type(joker) is ChaosTheClownJoker for joker in state.jokers) else None
        )
    if type(removed) is AstronomerJoker:
        from games.balatro.env.shop_repricing import reprice_astronomer_items

        reprice_astronomer_items(state)
    if getattr(removed, "center", None) == "j_ring_master":
        from games.balatro.env.shop_generation_state import suppress_after_showman_removal
        from games.balatro.env.spectral_inventory import require_valid_held_spectrals

        require_valid_held_spectrals(next_run)
        return suppress_after_showman_removal(next_run)
    if state.joker_generation_pool_observed:
        from games.balatro.env.shop_generation_state import (
            restore_removed_shop_jokers_to_generation_pool,
        )

        return restore_removed_shop_jokers_to_generation_pool(
            next_run, (removed,), retained_offers=state.shop_jokers,
        )
    return next_run


def _require_destructible_joker(run: HeadlessRunState, joker_index: int):
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if type(joker_index) is not int or not 0 <= joker_index < len(run.public.jokers):
        raise HeadlessTransitionError("destroyed Joker index must reference an owned Joker")
    joker = run.public.jokers[joker_index]
    if getattr(joker, "eternal", False) is not False:
        raise HeadlessTransitionError("Eternal Joker destruction is unavailable")
    if not joker_edition_lifecycle_is_exact(
        type(joker), getattr(joker, "edition", None), center_key=getattr(joker, "center", None),
    ):
        raise HeadlessTransitionError("Joker editions remain fail-closed for destruction")
    run.require_joker_order_state()
    return joker


def destroy_inventory_only_joker_exact(
    run: HeadlessRunState, joker_index: int
) -> HeadlessRunState:
    """Resolve an already selected destruction with an exact inventory inverse."""
    joker = _require_destructible_joker(run, joker_index)
    if type(joker) not in INVENTORY_ONLY_JOKER_REMOVAL_TYPES:
        raise HeadlessTransitionError("Joker destruction inverse lifecycle is not exactly owned")
    return remove_validated_owned_joker(run, joker_index)


def destroy_joker_at_round_start_exact(
    run: HeadlessRunState, joker_index: int
) -> HeadlessRunState:
    """Resolve destruction and retain the opening draw's earlier capacity read."""
    joker = _require_destructible_joker(run, joker_index)
    state = run.public
    if type(joker) is JugglerJoker:
        if type(state.hand_size) is not int or state.hand_size < 2:
            raise HeadlessTransitionError("Juggler destruction requires exact opening capacity")
        result = remove_validated_owned_joker(run, joker_index)
        if result.opening_draw_capacity is None:
            # CardArea:change_size queues its delta behind the opening draw.
            result.opening_draw_capacity = state.hand_size
        return result
    if type(joker) is DrunkardJoker:
        if (
            state.round_reset_discards_observed is not True
            or type(state.round_reset_discards) is not int
            or state.round_reset_discards < 1
            or type(state.discards_remaining) is not int
            or state.discards_remaining < 0
        ):
            raise HeadlessTransitionError("Drunkard destruction requires exact discard allowances")
        result = remove_validated_owned_joker(run, joker_index)
        # The baseline already includes Drunkard. The queued ease clamps at zero.
        result.public.discards_remaining = max(0, state.discards_remaining - 1)
        return result
    if type(joker) not in INVENTORY_ONLY_JOKER_REMOVAL_TYPES:
        raise HeadlessTransitionError("Joker destruction inverse lifecycle is not exactly owned")
    return remove_validated_owned_joker(run, joker_index)
