"""Exact deterministic round-start resource lifecycle helpers.

Vanilla ``new_round`` computes current-round allowances from persistent
``round_resets`` plus one-shot ``round_bonus`` values, then immediately clears
those one-shot bonuses *before* ``Blind:set_blind`` and Joker ``setting_blind``
processing. Preserve that ordering so later lifecycle effects cannot observe a
bonus that vanilla has already consumed.
"""

from __future__ import annotations

from games.balatro.blinds.blind import BlindType
from games.balatro.env.boss_disable import disable_supported_boss
from games.balatro.env.transition import (
    _EXACT_R1_JOKER_ACQUISITION_TYPES,
    _OWNED_DECK_SCORING_TYPES,
    HeadlessRunState,
    HeadlessTransitionError,
)
from games.balatro.jokers.mr_bones import MrBonesJoker
from games.balatro.jokers.marble_joker import MarbleJoker
from games.balatro.live.copy_projection import resolve_copy_target
from games.balatro.joker import JokerContext
from games.balatro.jokers.burglar import BurglarJoker
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.riff_raff import RiffRaffJoker
from games.balatro.jokers.perkeo import PerkeoJoker
from games.balatro.jokers.chicot import ChicotJoker
from games.balatro.jokers.cloud_9 import Cloud9Joker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.madness import MadnessJoker, madness_x_mult_is_exact
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.gift_card import GiftCardJoker
from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.mail_in_rebate import MailInRebateJoker
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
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
from games.balatro.jokers.burnt_joker import BurntJoker
from games.balatro.jokers.business_card import BusinessCardJoker
from games.balatro.jokers.card_sharp import CardSharpJoker
from games.balatro.jokers.cartomancer import CartomancerJoker
from games.balatro.jokers.cavendish import CavendishJoker
from games.balatro.jokers.dagger import DaggerJoker
from games.balatro.jokers.certificate import CertificateJoker
from games.balatro.jokers.chaos_the_clown import ChaosTheClownJoker
from games.balatro.jokers.credit_card import CreditCardJoker
from games.balatro.jokers.delayed_gratification import DelayedGratificationJoker
from games.balatro.jokers.the_duo import TheDuoJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.glass_joker import GlassJoker
from games.balatro.jokers.gros_michel import GrosMichelJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.hallucination import HallucinationJoker
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.troubadour import TroubadourJoker
from games.balatro.state import BalatroState


# Vanilla starts with three discards. Red Deck adds one before round
# resets are initialized (game.lua 628, 2061, 2152 and back.lua 209-210).
PRISTINE_RED_WHITE_DISCARDS = 3 + 1


_BLIND_START_INERT_JOKER_TYPES = (
    *(cls for cls in _EXACT_R1_JOKER_ACQUISITION_TYPES if cls is not MarbleJoker),
    PerkeoJoker,
    *_OWNED_DECK_SCORING_TYPES,
    CastleJoker,
    Cloud9Joker,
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
    BurntJoker,
    BusinessCardJoker,
    CardSharpJoker,
    CavendishJoker,
    CertificateJoker,
    ChaosTheClownJoker,
    CreditCardJoker,
    DelayedGratificationJoker,
    FortuneTellerJoker,
    TheDuoJoker,
    CanioJoker,
    GlassJoker,
    GrosMichelJoker,
    GoldenJoker,
    RocketJoker,
    VampireJoker,
    CampfireJoker,
    HallucinationJoker,
    DNAJoker,
    FacelessJoker,
    DietColaJoker,
    GiftCardJoker,
    EggJoker,
    GreenJoker,
    ToTheMoonJoker,
    MailInRebateJoker,
    RunnerJoker,
    SixthSenseJoker,
    SupernovaJoker,
    MidasMaskJoker,
    StuntmanJoker,
    DrunkardJoker,
    TroubadourJoker,
    MerryAndyJoker,
)


def initialize_red_white_resources(state: BalatroState) -> None:
    """Initialize both counters on a new game only (game.lua 2380-2382)."""
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = PRISTINE_RED_WHITE_DISCARDS
    state.hands_remaining = state.round_reset_hands
    state.discards_remaining = state.round_reset_discards


def resolve_exhausted_hand(run: HeadlessRunState) -> HeadlessRunState:
    """Resolve spent hands or an exhausted deck on an isolated branch, before cash-out."""
    from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact

    state = run.public
    if not run.has_exhausted_round() or state.score >= state.blind.requirement:
        raise HeadlessTransitionError("expected an exhausted losing hand")
    for index, joker in enumerate(state.jokers):
        if type(joker) is not MrBonesJoker:
            continue
        context = joker.apply(JokerContext(
            state=state, trigger="RUN_FAILED",
            data={"score": state.score, "required_score": state.blind.requirement},
        ))
        if context.data.get("prevented_loss"):
            saved = destroy_inventory_only_joker_exact(run, index)
            saved.saved_by_mr_bones = True
            _enter_round_eval(saved)
            saved.has_valid_round_save()
            return saved
    state.phase = "GAME_OVER"
    return run


def enter_round_eval_on_clear(run: HeadlessRunState) -> bool:
    """Settle a winning Play or an immediate requirement reduction once."""
    state = run.public
    if state.score < state.blind.requirement:
        return False
    _enter_round_eval(run)
    return True


def _enter_round_eval(run: HeadlessRunState) -> None:
    state = run.public
    if run.unused_discards is not None:
        discards = state.discards_remaining
        if type(discards) is not int or discards < 0:
            raise HeadlessTransitionError("exact unused discards on clear are required")
        run.unused_discards += discards
    state.phase = "ROUND_EVAL"


def apply_round_resource_baseline(run: HeadlessRunState) -> HeadlessRunState:
    """Apply vanilla hands/discards baseline and consume one-shot bonuses.

    Source order in ``new_round`` is exact here:

    1. compute ``discards_left`` from reset + round bonus;
    2. compute ``hands_left`` from reset + round bonus;
    3. reset per-round counters;
    4. clear ``round_bonus.next_hands`` and ``round_bonus.discards``;
    5. only later run ``Blind:set_blind`` / Joker ``setting_blind``.
    """
    state = run.public
    if not state.round_reset_hands_observed or not state.round_reset_discards_observed:
        raise HeadlessTransitionError(
            "round resource reset requires authoritative reset allowances"
        )

    next_run = run.copy()
    next_state = next_run.public

    next_run.wheel_flipped = []
    next_state.discards_remaining = max(
        0,
        next_state.round_reset_discards + next_run.round_bonus_discards,
    )
    next_state.hands_remaining = max(
        1,
        next_state.round_reset_hands + next_run.round_bonus_hands,
    )
    next_state.discards_used = 0
    next_state.last_played_hand = None
    next_state.round_hand_play_counts = {
        hand: 0 for hand in next_state.round_hand_play_counts
    }
    next_state.score = 0

    # Vanilla clears these before Blind:set_blind and setting_blind Jokers.
    next_run.round_bonus_hands = 0
    next_run.round_bonus_discards = 0

    return next_run


def apply_supported_setting_blind_effects(run: HeadlessRunState) -> HeadlessRunState:
    """Apply the currently owned ``setting_blind`` Joker lifecycle subset.

    Burglar mutates current round resources immediately during Joker calculation.
    Chicot queues ``Blind:disable()``; vanilla executes that event only after all
    Jokers have received the setting-blind context. We therefore collect Chicot's
    disable request during the same pass, install all Joker resource outputs, and
    only then call the canonical Boss-disable owner.

    Chicot is a Legendary from The Soul. Unknown identities remain fail-closed.
    """
    state = run.public
    supported_types = (
        *_BLIND_START_INERT_JOKER_TYPES,
        DaggerJoker,
        CartomancerJoker,
        BurglarJoker,
        ChicotJoker,
        MarbleJoker,
        MadnessJoker,
    )
    if any(
        type(joker) not in supported_types and not (
            type(joker) is TurtleBeanJoker and joker.has_active_bonus()
            and getattr(joker, "center", None) == "j_turtle_bean"
        )
        for joker in state.jokers
    ):
        raise HeadlessTransitionError(
            "blind-start Joker lifecycle contains unsupported identity"
        )

    next_run = run.copy()
    next_state = next_run.public
    blind_type = getattr(next_state.blind, "type", None)
    is_boss = blind_type is BlindType.BOSS
    data = {
        "hands_gained": 0,
        "discards_remaining": next_state.discards_remaining,
        "boss_blind": is_boss,
        "boss_disable_requests": 0,
    }

    creates_cards = any(type(joker) in (MarbleJoker, RiffRaffJoker) for joker in next_state.jokers)
    reserved_jokers = 0
    if creates_cards:
        next_run.require_joker_order_state()
    reserved_tarots = 0
    queued_destructions = []
    for position, joker in enumerate(next_state.jokers):
        if any(joker is pending for pending in queued_destructions):
            continue
        if creates_cards and type(joker) in (MarbleJoker, RiffRaffJoker, BlueprintJoker, BrainstormJoker):
            if type(joker.debuffed) is not bool or type(getattr(joker, "getting_sliced", False)) is not bool:
                raise HeadlessTransitionError("Blind creation requires exact activity flags")
            if joker.debuffed or getattr(joker, "getting_sliced", False):
                continue
            target, resolved = resolve_copy_target(joker, next_state)
            if not resolved:
                raise HeadlessTransitionError("Blind creation copy target is ambiguous")
            if type(target) is RiffRaffJoker and not target.debuffed:
                if type(next_state.joker_slots) is not int or next_state.joker_slots < 0:
                    raise HeadlessTransitionError("Riff-raff requires exact Joker capacity")
                free = next_state.joker_slots - len(next_state.jokers) - reserved_jokers
                if free > 0:
                    ctx = JokerContext(state=next_state, trigger="BLIND_SELECTED")
                    reserved_jokers += min(free, target.apply(ctx).data["create_random_jokers"])
            if type(target) is MarbleJoker:
                data = target.apply(JokerContext(state=next_state, trigger="BLIND_SELECTED", data=data)).data
            continue
        if type(joker) is DaggerJoker:
            next_run.require_joker_order_state()
            if (
                type(joker.mult) is not int or joker.mult < 0 or joker.mult % 2
                or type(joker.debuffed) is not bool or type(getattr(joker, "getting_sliced", False)) is not bool
            ):
                raise HeadlessTransitionError("Ceremonial Dagger requires exact growth and debuff")
            if joker.debuffed or getattr(joker, "getting_sliced", False) or position + 1 >= len(next_state.jokers):
                continue
            target = next_state.jokers[position + 1]
            if any(type(getattr(target, flag, False)) is not bool for flag in ("eternal", "getting_sliced")):
                raise HeadlessTransitionError("Ceremonial Dagger requires exact target flags")
            if (
                getattr(target, "eternal", False) or getattr(target, "getting_sliced", False)
                or any(target is pending for pending in queued_destructions)
            ):
                continue
            if type(getattr(target, "sell_cost", None)) is not int or target.sell_cost < 0:
                raise HeadlessTransitionError("Ceremonial Dagger requires an exact sell price")
            from games.balatro.env.shop_pricing import require_current_gift_price

            require_current_gift_price(target)
            context = JokerContext(state=next_state, trigger="BLIND_SELECTED", data={})
            queued_destructions.append(joker.apply(context).data["destroy_joker"])
            continue
        if type(joker) is CartomancerJoker:
            if joker.debuffed is False:
                if type(next_state.consumable_slots) is not int or next_state.consumable_slots < 0:
                    raise HeadlessTransitionError("Cartomancer needs exact consumable capacity")
                if len(next_state.consumables) + reserved_tarots < next_state.consumable_slots:
                    if any(type(other) is MadnessJoker for other in next_state.jokers) and not is_boss:
                        raise HeadlessTransitionError("Cartomancer and Madness queue order is unsupported")
                    reserved_tarots += 1
            continue
        if type(joker) is MadnessJoker:
            if not is_boss and not getattr(joker, "debuffed", False):
                if blind_type not in {BlindType.SMALL, BlindType.BIG}:
                    raise HeadlessTransitionError("Madness requires an exact selected Blind")
                order = next_run.require_joker_order_state()
                if any(
                    type(getattr(owned, field, False)) is not bool
                    for owned in next_state.jokers
                    for field in ("eternal", "getting_sliced")
                ):
                    raise HeadlessTransitionError("Madness target flags are not exact")
                if not madness_x_mult_is_exact(joker.x_mult):
                    raise HeadlessTransitionError("Madness requires exact XMult")
                context = JokerContext(
                    state=next_state,
                    trigger="BLIND_SELECTED",
                    data={
                        "boss_blind": False,
                        "queued_joker_destructions": queued_destructions,
                    },
                )
                candidates = joker.apply(context).data.get("destroy_joker_candidates", ())
                if candidates:
                    # Effects trigger in area order, but pseudorandom_element
                    # sorts the surviving card objects by sort_id before drawing.
                    candidates = order.ordered_candidates(candidates)
                    index = next_run.rng.pseudorandom_element_index(len(candidates), "madness")
                    if not getattr(joker, "getting_sliced", False) and all(
                        joker is not target for target in queued_destructions
                    ):
                        queued_destructions.append(candidates[index])
            continue
        if type(joker) not in {BurglarJoker, ChicotJoker}:
            continue
        context = JokerContext(
            state=next_state,
            trigger="BLIND_SELECTED",
            data=data,
        )
        data = joker.apply(context).data

    hands_gained = data.get("hands_gained")
    discards_remaining = data.get("discards_remaining")
    disable_requests = data.get("boss_disable_requests")
    if isinstance(hands_gained, bool) or not isinstance(hands_gained, int):
        raise HeadlessTransitionError("blind-start hands_gained must be an exact integer")
    if (
        isinstance(discards_remaining, bool)
        or not isinstance(discards_remaining, int)
        or discards_remaining < 0
    ):
        raise HeadlessTransitionError(
            "blind-start discards_remaining must be an exact nonnegative integer"
        )
    if (
        isinstance(disable_requests, bool)
        or not isinstance(disable_requests, int)
        or disable_requests < 0
    ):
        raise HeadlessTransitionError(
            "blind-start boss_disable_requests must be an exact nonnegative integer"
        )
    if disable_requests > 1:
        raise HeadlessTransitionError(
            "multiple queued Chicot Boss disables are not yet exactly owned"
        )

    next_state.hands_remaining += hands_gained
    next_state.discards_remaining = discards_remaining

    if reserved_jokers:
        from games.balatro.env.shop_joker_generation import (
            acquire_generated_owned_joker, generate_ordinary_shop_joker_descriptor,
        )

        if queued_destructions or disable_requests or reserved_tarots or data.get("marble_stones"):
            raise HeadlessTransitionError("Riff-raff requires verified blind-start queue order")
        # Riff-raff resolves after this round's allowances have been set.
        # Apply only the new discard grant, preserving earlier blind effects.
        prior_allowance = next_run.public.round_reset_discards
        for _ in range(reserved_jokers):
            descriptor = generate_ordinary_shop_joker_descriptor(next_run, key_append="rif", forced_rarity=1)
            next_run = acquire_generated_owned_joker(descriptor)
        next_run.public.discards_remaining += next_run.public.round_reset_discards - prior_allowance

    if data.get("marble_stones"):
        from games.balatro.env.deal import add_marble_stones_before_shuffle

        if queued_destructions or disable_requests:
            raise HeadlessTransitionError("Marble Joker queue order is unsupported with destruction or disable")
        add_marble_stones_before_shuffle(next_run, data["marble_stones"])

    if disable_requests == 1:
        # Chicot's event was queued from the setting_blind calculation and runs
        # before new_round's later DRAW_TO_HAND/nr{ante} shuffle event.
        next_run = disable_supported_boss(next_run, pre_deal=True)

    if reserved_tarots:
        from games.balatro.env.shop_consumable_generation_state import generate_held_tarot

        for _ in range(reserved_tarots):
            next_run = generate_held_tarot(next_run, key_append="car")

    if queued_destructions:
        from games.balatro.env.joker_removal import destroy_joker_at_round_start_exact

        remaining = list(next_state.jokers)
        for target in queued_destructions:
            index = next(index for index, joker in enumerate(remaining) if joker is target)
            next_run = destroy_joker_at_round_start_exact(next_run, index)
            remaining.pop(index)

    return next_run


def consume_round_bonuses(run: HeadlessRunState) -> HeadlessRunState:
    """Idempotently clear one-shot round bonuses."""
    next_run = run.copy()
    next_run.round_bonus_hands = 0
    next_run.round_bonus_discards = 0
    return next_run
