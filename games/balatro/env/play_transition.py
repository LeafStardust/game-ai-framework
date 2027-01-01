"""Exact narrow Play lifecycle for Phase R4.

This owner intentionally admits only deterministic Red Deck / White Stake slices
whose action-time semantics are already exact: ordinary Small/Big blinds and the
narrow Psychic / Flint / Tooth / Hook / Pillar / Arm / House / Fish / Wheel /
Mark / Eye / Mouth / Water / Needle / Manacle / Verdant Leaf / static suit-debuff Boss
paths,
with an unmodified base playing-card deck and no Joker, Tag, random-card, or
other unowned callbacks. Observatory scores exact held Planets after Joker effects.
The boundary can widen only when those source-order mechanics have canonical
environment owners.
"""

from __future__ import annotations

from copy import copy
from collections.abc import Iterable

from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier
from games.balatro.blinds.blind import BlindType
from games.balatro.boss_trigger import (
    matador_boss_hand_triggered,
    boss_hand_is_debuffed,
    record_accepted_boss_hand,
)
from games.balatro.env.boss_debuffs import (
    require_pillar_history_debuff_state,
    require_plant_face_debuff_state,
    require_static_suit_boss_debuff_state,
)
from games.balatro.env.boss_facing import (
    draw_fish_post_play_cards,
    draw_mark_post_play_cards,
    draw_wheel_post_play_cards,
)
from games.balatro.env.boss_hand import apply_arm_debuff_hand_level, apply_ox_debuff_hand_economy
from games.balatro.env.boss_play import (
    apply_hook_press_play_discards_from_played_pile,
    apply_tooth_press_play_economy_from_played_pile,
)
from games.balatro.env.boss_resources import (
    require_active_manacle_state,
    require_active_needle_state,
    require_active_water_state,
)
from games.balatro.env.boss_selection import (
    FACING_BOSS_NAMES,
    REQUIREMENT_ONLY_BOSS_NAMES,
    require_active_requirement_only_boss_state,
)
from games.balatro.env.consumable_centers import (
    VANILLA_PLANET_CENTER_ORDER,
    VANILLA_TAROT_CENTER_ORDER,
)
from games.balatro.env.boss_draw import apply_cerulean_bell_drawn_to_hand, consume_forced_selection
from games.balatro.env.deal import draw_one_supported_card_to_hand
from games.balatro.env.joker_sale import require_verdant_leaf_debuff_state
from games.balatro.env.round_zones import (
    normalize_visible_card_indices,
    require_exact_selecting_hand_zones,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import (
    EXACT_ANTE_VOUCHER_KEYS,
    EXACT_DISCOUNT_VOUCHER_KEYS,
    EXACT_EDITION_RATE_VOUCHER_KEYS,
    EXACT_INTEREST_CAP_VOUCHER_KEYS,
    EXACT_REROLL_COST_VOUCHER_KEYS,
    EXACT_RESOURCE_VOUCHER_KEYS,
    EXACT_SHOP_SIZE_VOUCHER_KEYS,
    EXACT_SHOP_TYPE_RATE_VOUCHER_KEYS,
    expected_red_deck_tactical_hand_size,
)
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_consumable_generation_state import (
    generate_held_tarot,
    publish_first_play_planet,
)
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, generate_held_spectral
from games.balatro.jokers.seance import SeanceJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.acrobat import AcrobatJoker
from games.balatro.jokers.abstract_joker import AbstractJoker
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
from games.balatro.jokers.drivers_license import DriversLicenseJoker
from games.balatro.jokers.the_duo import TheDuoJoker
from games.balatro.jokers.dusk import DuskJoker
from games.balatro.jokers.erosion import ErosionJoker
from games.balatro.jokers.the_family import TheFamilyJoker
from games.balatro.jokers.flower_pot import FlowerPotJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.four_fingers import FourFingersJoker
from games.balatro.jokers.hack import HackJoker
from games.balatro.jokers.hanging_chad import HangingChadJoker
from games.balatro.jokers.hiker import HikerJoker
from games.balatro.jokers.hit_the_road import HitTheRoadJoker
from games.balatro.jokers.hologram import HologramJoker
from games.balatro.jokers.popcorn import PopcornJoker
from games.balatro.jokers.ramen import RamenJoker
from games.balatro.jokers.red_card import RedCardJoker
from games.balatro.jokers.reserved_parking import ReservedParkingJoker
from games.balatro.jokers.ride_the_bus import RideTheBusJoker
from games.balatro.jokers.riff_raff import RiffRaffJoker
from games.balatro.jokers.showman import ShowmanJoker
from games.balatro.jokers.rough_gem import RoughGemJoker
from games.balatro.jokers.satellite import SatelliteJoker
from games.balatro.jokers.seeing_double import SeeingDoubleJoker
from games.balatro.jokers.seltzer import SeltzerJoker
from games.balatro.jokers.shoot_the_moon import ShootTheMoonJoker
from games.balatro.jokers.smeared_joker import SmearedJoker
from games.balatro.jokers.space_joker import SpaceJoker
from games.balatro.jokers.sock_and_buskin import SockAndBuskinJoker
from games.balatro.jokers.square_joker import SquareJoker
from games.balatro.jokers.steel_joker import SteelJoker
from games.balatro.jokers.joker_stencil import JokerStencil
from games.balatro.jokers.stone_joker import StoneJoker
from games.balatro.jokers.superposition import SuperpositionJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.swashbuckler import SwashbucklerJoker
from games.balatro.jokers.throwback import ThrowbackJoker
from games.balatro.jokers.golden_ticket import GoldenTicketJoker
from games.balatro.jokers.trading_card import TradingCardJoker
from games.balatro.jokers.the_tribe import TheTribeJoker
from games.balatro.jokers.the_trio import TheTrioJoker
from games.balatro.jokers.triboulet import TribouletJoker
from games.balatro.jokers.troubadour import TroubadourJoker
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.spare_trousers import SpareTrousersJoker
from games.balatro.jokers.to_do_list import ToDoListJoker
from games.balatro.jokers.vagabond import VagabondJoker
from games.balatro.jokers.wee_joker import WeeJoker
from games.balatro.jokers.yorick import YorickJoker
from games.balatro.jokers.ice_cream import IceCreamJoker
from games.balatro.jokers.the_idol import TheIdolJoker
from games.balatro.jokers.invisible_joker import InvisibleJoker
from games.balatro.jokers.loyalty_card import LoyaltyCardJoker
from games.balatro.jokers.marble_joker import MarbleJoker
from games.balatro.jokers.matador import MatadorJoker
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.misprint import MisprintJoker
from games.balatro.jokers.mr_bones import MrBonesJoker
from games.balatro.jokers.obelisk import ObeliskJoker
from games.balatro.jokers.onyx_agate import OnyxAgateJoker
from games.balatro.jokers.oops_all_6s import OopsAll6sJoker
from games.balatro.jokers.the_order import TheOrderJoker
from games.balatro.jokers.pareidolia import PareidoliaJoker
from games.balatro.jokers.luchador import LuchadorJoker
from games.balatro.jokers.lucky_cat import LuckyCatJoker
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.glass_joker import GlassJoker
from games.balatro.jokers.banner import BannerJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker, sixth_sense_destroys
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.env.dna_copy import append_dna_copy
from games.balatro.env.card_order import (
    permanent_bonus_is_exact,
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
)
from games.balatro.env.card_removal import remove_played_glass, remove_played_six
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.planets import has_exact_planet_identity
from games.balatro.hand import PokerHand
from games.balatro.joker import JokerContext
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.consumable import PlanetCard, TarotCard
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.jokers.eight_ball import EightBallJoker
from games.balatro.live.boss_score_transform import BossBaseScoreScorer
from games.balatro.scoring import BalatroScorer, apply_before_score_jokers


_PLAY_TIME_NO_EFFECT_VOUCHERS = (
    EXACT_RESOURCE_VOUCHER_KEYS
    | EXACT_EDITION_RATE_VOUCHER_KEYS
    | EXACT_DISCOUNT_VOUCHER_KEYS
    | EXACT_SHOP_TYPE_RATE_VOUCHER_KEYS
    | EXACT_REROLL_COST_VOUCHER_KEYS
    | EXACT_INTEREST_CAP_VOUCHER_KEYS
    | EXACT_SHOP_SIZE_VOUCHER_KEYS
    | EXACT_ANTE_VOUCHER_KEYS
    | {"v_telescope", "v_omen_globe", "v_directors_cut", "v_retcon", "v_blank", "v_magic_trick", "v_illusion"}
)
_PLAY_TIME_NO_EFFECT_CONSUMABLE_CENTERS = {
    "Tarot": frozenset(VANILLA_TAROT_CENTER_ORDER),
    "Planet": frozenset(VANILLA_PLANET_CENTER_ORDER),
}


def _require_exact_int(name: str, value: object, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise HeadlessTransitionError(f"{name} must be an exact integer")
    if value < minimum:
        raise HeadlessTransitionError(f"{name} must be at least {minimum}")
    return value


def _is_play_time_supported_consumable(item: object, *, observatory: bool) -> bool:
    if observatory and isinstance(item, PlanetCard):
        return has_exact_planet_identity(item) and not getattr(item, "debuffed", False)
    if observatory and getattr(item, "card_type", None) == "Planet":
        return False
    if type(item) is GeneratedHeldSpectral:
        return True
    if isinstance(item, (PlanetCard, TarotCard)):
        return True
    if type(item) is not GeneratedShopConsumableItem:
        return False

    centers = _PLAY_TIME_NO_EFFECT_CONSUMABLE_CENTERS.get(item.card_type)
    return (
        centers is not None
        and type(item.center_key) is str
        and item.center_key in centers
        and type(item.base_cost) is int
        and item.base_cost >= 0
        and type(item.price) is int
        and item.price >= 0
        and (item.discovered is None or type(item.discovered) is bool)
    )


def _require_plain_base_cards(
    run: HeadlessRunState,
    *,
    allow_pillar_history_debuffs: bool,
    allow_facing_boss: bool,
    allow_static_suit_debuffs: bool,
    allow_verdant_leaf_debuffs: bool,
) -> None:
    order = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(order):
        raise HeadlessTransitionError(
            "R4 baseline Play currently requires the unmodified base-card composition"
        )

    # The ordinary scorer owns Stone's bonus and rank exclusion across one or more
    # Stones. Requirement-only Bosses and audited Play Bosses share that scorer,
    # and all tactical Jokers exclude Stone's base rank/suit/face identity.
    allow_stone = (
        run.public.blind.type in (BlindType.SMALL, BlindType.BIG)
        or run.public.blind.disabled
        or _boss_name(run.public) in REQUIREMENT_ONLY_BOSS_NAMES
        or allow_static_suit_debuffs
        or _boss_name(run.public) == "The Plant"
        or _boss_name(run.public) in {
            "The Psychic", "The Flint", "The Needle", "The Water", "The Eye", "The Mouth",
            "The Arm", "The Tooth", "The Ox", "The Serpent", "Cerulean Bell",
            "Amber Acorn", "Crimson Heart", *FACING_BOSS_NAMES,
            "The Hook", "The Manacle", "The Pillar", "Verdant Leaf",
        }
    )
    for card in order:
        enhancement_supported = (
            card.enhancement in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
            or (allow_stone and card.is_stone)
        )
        if (
            not enhancement_supported
            or card.edition not in EXACT_PLAYING_CARD_EDITIONS
            or card.seal not in EXACT_PLAYING_CARD_SEALS
            or not permanent_bonus_is_exact(card)
            or (card.forced_selection and _boss_name(run.public) != "Cerulean Bell")
        ):
            raise HeadlessTransitionError(
                "R4 baseline Play does not yet own modified/debuffed/forced/face-down card effects"
            )

    if not allow_facing_boss:
        public_deck_ids = {id(card) for card in run.public.deck}
        private_draw_ids = {id(card) for card in run.draw_pile}
        hidden_ids = public_deck_ids & private_draw_ids
        # Disabling a facing Boss reveals the hand, not earlier discards.
        if (run.public.blind.type is BlindType.BOSS and run.public.blind.disabled is True
                and run.public.boss_name in FACING_BOSS_NAMES):
            hidden_ids.update(id(card) for card in run.public.discard_pile)
        if any(
            card.face_down and (not card.facing_observed or id(card) not in hidden_ids)
            for card in order
        ):
            raise HeadlessTransitionError(
                "R4 baseline Play does not yet own modified/debuffed/forced/face-down card effects"
            )
    else:
        facing_boss_name = _boss_name(run.public)
        hand_ids = {id(card) for card in run.public.hand}
        discard_ids = {id(card) for card in run.public.discard_pile}
        admitted_facing_ids = hand_ids | discard_ids
        if any(not card.facing_observed for card in run.public.hand):
            raise HeadlessTransitionError(
                f"{facing_boss_name} Play requires authoritative current-hand facing state"
            )
        if any(
            card.face_down
            and (not card.facing_observed or id(card) not in admitted_facing_ids)
            for card in order
        ):
            raise HeadlessTransitionError(
                f"{facing_boss_name} Play encountered face-down state outside the current hand/discard zones"
            )

    if allow_verdant_leaf_debuffs:
        require_verdant_leaf_debuff_state(run)
        return

    if allow_static_suit_debuffs:
        require_static_suit_boss_debuff_state(run)
        return

    if _boss_name(run.public) == "The Plant":
        if not allow_stone:
            raise HeadlessTransitionError("Plant Play requires the audited Stone deck")
        require_plant_face_debuff_state(run)
        return

    if not allow_pillar_history_debuffs:
        if any(card.debuffed for card in order):
            raise HeadlessTransitionError(
                "R4 baseline Play does not yet own modified/debuffed/forced/face-down card effects"
            )
        return

    require_pillar_history_debuff_state(run)


def _boss_name(state) -> str:
    if getattr(state.blind, "disabled", False):
        return ""
    return str(getattr(state, "boss_name", "") or "")


def _is_tooth_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Tooth"
    )


def _is_hook_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Hook"
    )


def _is_arm_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Arm"
    )


def _is_fish_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Fish"
    )


def _is_house_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The House"
    )


def _is_wheel_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Wheel"
    )


def _is_mark_context(state) -> bool:
    return (
        getattr(state.blind, "type", None) == BlindType.BOSS
        and _boss_name(state) == "The Mark"
    )


def require_supported_play_context(run: HeadlessRunState) -> None:
    state = run.public
    if state.phase != "SELECTING_HAND":
        raise HeadlessTransitionError("R4 baseline Play requires SELECTING_HAND phase")
    if state.blind is None:
        raise HeadlessTransitionError("R4 baseline Play requires an active blind")

    run.validate_usage_growth()
    if any(type(joker) in (StoneJoker, SteelJoker) for joker in state.jokers):
        run.require_playing_card_order()
    if any(type(joker) is JokerStencil for joker in state.jokers):
        _require_exact_int("joker_slots", state.joker_slots, minimum=len(state.jokers))
    if any(type(joker) is ErosionJoker for joker in state.jokers):
        if ErosionJoker.missing_card_count(state) is None:
            raise HeadlessTransitionError("Erosion needs the permanent deck and its starting size")

    blind_type = getattr(state.blind, "type", None)
    boss_name = _boss_name(state)
    ordinary = blind_type in {BlindType.SMALL, BlindType.BIG} and not boss_name
    supported_boss = blind_type == BlindType.BOSS and boss_name in {
        "The Psychic",
        "The Flint",
        "The Tooth",
        "The Hook",
        "The Pillar",
        "The Ox",
        "Amber Acorn",
        "Crimson Heart",
        "Cerulean Bell",
        "The Serpent",
        "The Arm",
        *FACING_BOSS_NAMES,
        "The Eye",
        "The Mouth",
        "The Water",
        "The Needle",
        "The Manacle",
        "The Wall",
        "Violet Vessel",
        "Verdant Leaf",
        "The Goad",
        "The Window",
        "The Head",
        "The Club",
    }
    plant_with_supported_scoring_jokers = (
        blind_type == BlindType.BOSS
        and boss_name == "The Plant"
        and all(
            type(joker) in (
                BaronJoker, BaseballCardJoker, BlackboardJoker, BloodstoneJoker,
                BlueprintJoker, BootstrapsJoker, BrainstormJoker,
                BurglarJoker, BurntJoker, BusinessCardJoker,
                CardSharpJoker, CartomancerJoker, CavendishJoker,
                DaggerJoker,
                CertificateJoker,
                ChaosTheClownJoker,
                PerkeoJoker,
                ChicotJoker,
                CreditCardJoker,
                DelayedGratificationJoker, DriversLicenseJoker, TheDuoJoker, DuskJoker, ErosionJoker, TheFamilyJoker,
                FlowerPotJoker, FortuneTellerJoker, FourFingersJoker,
                HackJoker,
                HangingChadJoker,
                HikerJoker,
                HitTheRoadJoker,
                HologramJoker,
                PopcornJoker,
                RamenJoker,
                RedCardJoker,
                ReservedParkingJoker,
                RideTheBusJoker,
                RiffRaffJoker,
                ShowmanJoker,
                RoughGemJoker,
                SatelliteJoker,
                SeeingDoubleJoker,
                SeltzerJoker,
                ShootTheMoonJoker,
                SmearedJoker,
                SpaceJoker,
                SockAndBuskinJoker,
                SquareJoker,
                SteelJoker,
                JokerStencil,
                StoneJoker,
                SuperpositionJoker,
                StuntmanJoker,
                SwashbucklerJoker,
                ThrowbackJoker,
                GoldenTicketJoker,
                TradingCardJoker,
                TheTribeJoker,
                TheTrioJoker,
                TribouletJoker,
                TroubadourJoker,
                TurtleBeanJoker,
                SpareTrousersJoker,
                ToDoListJoker,
                VagabondJoker,
                WeeJoker,
                YorickJoker,
                IceCreamJoker,
                TheIdolJoker,
                InvisibleJoker,
                LoyaltyCardJoker,
                MarbleJoker,
                MatadorJoker,
                MerryAndyJoker,
                MisprintJoker,
                MrBonesJoker,
                ObeliskJoker,
                OnyxAgateJoker,
                OopsAll6sJoker,
                TheOrderJoker,
                PareidoliaJoker,
                LuchadorJoker,
                LuckyCatJoker,
                AstronomerJoker, AncientJoker, ArrowheadJoker,
                AcrobatJoker, AbstractJoker, BannerJoker, BlueJoker, ConstellationJoker, CanioJoker, EvenStevenJoker, GlassJoker,
                FibonacciJoker, FlatMultJoker, GluttonousJoker, GreedyJoker, HalfJoker, PhotographJoker, LustyJoker, OddToddJoker, RaisedFistJoker,
                ScaryFaceJoker, ScholarJoker, SmileyFaceJoker, SplashJoker, WrathfulJoker,
            )
            for joker in state.jokers
        )
    )
    if getattr(state.blind, "disabled", False):
        from games.balatro.env.boss_disable import require_disabled_boss_tactics

        require_disabled_boss_tactics(run)
        supported_boss = True
    if not (ordinary or supported_boss or plant_with_supported_scoring_jokers):
        raise HeadlessTransitionError(
            "R4 baseline Play does not yet support active Boss "
            f"{boss_name!r}"
        )
    if boss_name == "The Manacle":
        require_active_manacle_state(run)
    if boss_name == "The Water":
        require_active_water_state(run)
    if boss_name in REQUIREMENT_ONLY_BOSS_NAMES:
        require_active_requirement_only_boss_state(run)
    if getattr(state.blind, "modifiers", None):
        raise HeadlessTransitionError(
            "R4 baseline Play does not yet own additional blind modifiers"
        )
    if getattr(state.blind, "tag_key", None) is not None:
        raise HeadlessTransitionError("R4 baseline Play does not yet own blind-tag callbacks")
    if state.jokers:
        from games.balatro.env.joker_tactical_capabilities import (
            generated_joker_tactical_callbacks_are_exact,
        )

        if (
            boss_name == "Verdant Leaf"
            or not generated_joker_tactical_callbacks_are_exact(
                state.jokers, ancient_suit=run.ancient_suit, castle_suit=run.castle_suit,
                idol_target=run.idol_target, mail_rebate_rank=run.mail_rebate_rank,
                crimson_active=state.boss_name == "Crimson Heart" and not state.blind.disabled,
            )
        ):
            raise HeadlessTransitionError(
                "R4 baseline Play does not yet own Joker callbacks"
            )
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError("R4 baseline Play does not yet own Tag callbacks")
    observatory = "v_observatory" in state.vouchers
    if any(not _is_play_time_supported_consumable(item, observatory=observatory) for item in state.consumables):
        raise HeadlessTransitionError(
            "R4 baseline Play does not own this held consumable scoring interaction"
        )
    if (observatory and "v_telescope" not in state.vouchers) or any(
        key != "v_observatory" and key not in _PLAY_TIME_NO_EFFECT_VOUCHERS for key in state.vouchers
    ):
        raise HeadlessTransitionError(
            "R4 baseline Play does not yet own Voucher action-time interactions"
        )
    if boss_name != "The Manacle":
        expected_hand_size = expected_red_deck_tactical_hand_size(state, ouija_uses=run.ouija_uses)
        if expected_hand_size is None or state.hand_size != expected_hand_size:
            raise HeadlessTransitionError(
                "R4 baseline Play requires exact Red Deck Voucher hand size"
            )
    if boss_name == "The Eye":
        played = state.boss_blind_hands
        if (
            state.boss_blind_state_observed is not True
            or not isinstance(played, set)
            or not played.issubset({hand.value for hand in PokerHand})
        ):
            raise HeadlessTransitionError("Eye Play requires authoritative used-hand state")
    if boss_name == "The Mouth":
        if state.boss_blind_state_observed is not True:
            raise HeadlessTransitionError(
                "Mouth Play requires authoritative mutable Boss state"
            )
        only_hand = state.boss_blind_only_hand
        if only_hand is not None and only_hand not in state.hand_levels:
            raise HeadlessTransitionError(
                "Mouth Play requires a canonical locked hand"
            )
    if boss_name == "The Needle":
        require_active_needle_state(run)

    _require_exact_int("score", state.score)
    _require_exact_int("hands_remaining", state.hands_remaining, minimum=1)
    requirement = _require_exact_int(
        "blind requirement",
        getattr(state.blind, "requirement", None),
    )
    if requirement < 0:
        raise HeadlessTransitionError("blind requirement cannot be negative")

    require_exact_selecting_hand_zones(run)
    _require_plain_base_cards(
        run,
        allow_pillar_history_debuffs=(
            blind_type is BlindType.BOSS and boss_name == "The Pillar"
        ),
        allow_facing_boss=(
            blind_type is BlindType.BOSS
            and boss_name in FACING_BOSS_NAMES
        ),
        allow_static_suit_debuffs=(
            blind_type is BlindType.BOSS
            and boss_name in {"The Goad", "The Window", "The Head", "The Club"}
        ),
        allow_verdant_leaf_debuffs=(
            blind_type is BlindType.BOSS and boss_name == "Verdant Leaf"
        ),
    )


def _increment_hand_counter(mapping: dict, hand_name: str, *, label: str) -> None:
    if not isinstance(mapping, dict):
        raise HeadlessTransitionError(f"{label} must be an exact mapping")
    current = mapping.get(hand_name)
    _require_exact_int(f"{label}[{hand_name}]", current)
    mapping[hand_name] = current + 1


def _project_scoring_jokers(state):
    from games.balatro.env.joker_tactical_capabilities import INCOMPATIBLE_COPY_CENTERS
    from games.balatro.live.copy_projection import project_independent_copy_jokers

    return project_independent_copy_jokers(
        state.jokers, state, incompatible_centers=INCOMPATIBLE_COPY_CENTERS,
    )


def apply_supported_ordinary_play(
    run: HeadlessRunState,
    card_indices: Iterable[int],
) -> HeadlessRunState:
    """Apply one exact admitted Play through clear, loss, or deterministic redraw.

    ``card_indices`` are zero-based visible-hand positions. The input run and RNG
    are never mutated. A cleared blind stops at the established headless
    ``ROUND_EVAL`` boundary with zones still distributed; R2 cash-out owns later
    round-end repopulation. An unsaved failed final hand ends the run. Otherwise
    the retained physical draw order refills the visible hand up to capacity,
    stopping at the exact remaining-deck boundary without a mid-blind reshuffle.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    require_supported_play_context(run)
    state = run.public
    indices = normalize_visible_card_indices(card_indices, hand_size=len(state.hand))

    if state.boss_name == "Crimson Heart" and not state.blind.disabled:
        from games.balatro.actions import PLAY_CARDS, BalatroAction
        from games.balatro.env.crimson_heart import arm_crimson_heart_after_play

        action = BalatroAction(PLAY_CARDS, cards=[state.hand[i] for i in indices])
        next_run = arm_crimson_heart_after_play(run, action)
    else:
        next_run = run.copy()
    consume_forced_selection(next_run, indices)
    next_state = next_run.public
    selected = [next_state.hand[index] for index in indices]
    selected_ids = {id(card) for card in selected}

    # Vanilla spends the hand before moving highlighted cards into G.play.
    next_state.hands_remaining -= 1
    if next_run.hands_played is not None:
        next_run.hands_played += 1
    next_state.hand = [
        card for card in next_state.hand if id(card) not in selected_ids
    ]
    next_run.played_pile.extend(selected)

    # Pinned vanilla moves highlighted cards to G.play facing up. This reveals
    # House/Fish/Wheel/Mark-hidden identities to mechanics before hand
    # classification while the policy only ever saw their masked public
    # observation.
    if (
        _is_house_context(next_state)
        or _is_fish_context(next_state)
        or _is_wheel_context(next_state)
        or _is_mark_context(next_state)
    ):
        if next_run.wheel_flipped:
            next_run.wheel_flipped[:] = [
                card for card in next_run.wheel_flipped if id(card) not in selected_ids
            ]
        for card in selected:
            card.face_down = False
            card.facing_observed = True

    # Permanent Ante history is written immediately on hand->play movement.
    for card in selected:
        card.played_this_ante = True
        card.played_this_ante_observed = True

    poker_hand = HandEvaluator().evaluate(selected, hand_rules_for_state(next_state))
    # Capture before The Arm lowers the level or Eye/Mouth history changes.
    matador_triggered = False
    if any(type(joker) is MatadorJoker for joker in next_state.jokers):
        result = matador_boss_hand_triggered(next_state, poker_hand, selected)
        if not result.resolvable:
            raise HeadlessTransitionError("Matador requires an exact Boss trigger")
        matador_triggered = result.triggered
    hand_name = poker_hand.value
    first_hand = None
    if any(type(joker) in (DNAJoker, SixthSenseJoker) for joker in next_state.jokers):
        counts = next_state.round_hand_play_counts
        if (
            not isinstance(counts, dict)
            or counts.keys() != {hand.value for hand in PokerHand}
            or any(type(count) is not int or count < 0 for count in counts.values())
        ):
            raise HeadlessTransitionError("first-hand callback requires exact round hand history")
        first_hand = not any(counts.values())
    _increment_hand_counter(
        next_state.hand_play_counts,
        hand_name,
        label="hand_play_counts",
    )
    _increment_hand_counter(
        next_state.round_hand_play_counts,
        hand_name,
        label="round_hand_play_counts",
    )
    hand_level = next_state.hand_levels.get(hand_name)
    _require_exact_int(f"hand_levels[{hand_name}]", hand_level, minimum=1)
    if hand_name not in next_state.visible_poker_hands:
        next_state.visible_poker_hands = (
            *next_state.visible_poker_hands,
            hand_name,
        )
    if next_state.hand_play_counts[hand_name] == 1:
        publish_first_play_planet(next_run, hand_name)
    next_state.last_played_hand = hand_name

    # Pinned vanilla calls Blind:press_play() here, after hand/counter history is
    # committed but before evaluate_play(). Admit only Boss mutations with exact
    # canonical owners at this source-order boundary.
    if _is_tooth_context(next_state):
        next_run = apply_tooth_press_play_economy_from_played_pile(next_run)
        next_state = next_run.public
        selected = list(next_run.played_pile)
    elif _is_hook_context(next_state):
        next_run = apply_hook_press_play_discards_from_played_pile(next_run)
        next_state = next_run.public
        selected = list(next_run.played_pile)

    hand_scores_zero = False
    if _is_arm_context(next_state):
        # Arm's debuff_hand trigger is a persistent level mutation, not a
        # whole-hand scoring debuff. Vanilla applies it immediately before the
        # ordinary score reads that hand level.
        next_run = apply_arm_debuff_hand_level(next_run, hand_name)
        next_state = next_run.public
        selected = list(next_run.played_pile)
    elif next_state.boss_name == "The Ox" and not next_state.blind.disabled:
        next_run = apply_ox_debuff_hand_economy(next_run, hand_name)
        next_state = next_run.public
        selected = list(next_run.played_pile)
    elif not next_state.blind.disabled:
        boss_hand = boss_hand_is_debuffed(next_state, poker_hand, selected)
        if not boss_hand.resolvable:
            raise HeadlessTransitionError(
                "R4 baseline Play cannot resolve the active Boss hand constraint"
            )
        hand_scores_zero = boss_hand.triggered
    # Loyalty counts elapsed plays since acquisition, including rejected
    # hands. Only physical cards advance, before the scoring copies resolve.
    for joker in next_state.jokers:
        if type(joker) is LoyaltyCardJoker:
            joker.apply(JokerContext(state=next_state, trigger="HAND_PLAYED"))

    if not hand_scores_zero:
        if not next_state.blind.disabled:
            record_accepted_boss_hand(next_state, poker_hand)
        generated: list[str] | None = (
            [] if any(type(joker) in (SeanceJoker, SuperpositionJoker, VagabondJoker) for joker in next_state.jokers) else None
        )
        scorer = (
            BossBaseScoreScorer()
            if _boss_name(next_state) == "The Flint"
            else BalatroScorer()
        )
        # Use the original poker hand before Vampire reveals any Stone ranks.
        trousers = [joker for joker in next_state.jokers if type(joker) is SpareTrousersJoker]
        for joker in trousers:
            joker.advance(selected, hand_rules_for_state(next_state))
        before_score = [
            joker for joker in next_state.jokers
            if type(joker) in (DNAJoker, MidasMaskJoker, RunnerJoker, VampireJoker)
        ]
        joker_data = (
            apply_before_score_jokers(
                scorer, poker_hand, next_state, selected, before_score,
                hand_rules=hand_rules_for_state(next_state),
                first_hand=first_hand,
                append_dna_copy=lambda source: append_dna_copy(next_run, source),
            )
            if before_score else {}
        )
        if trousers:
            joker_data["trousers_advanced"] = True
        # Vanilla evaluates Acrobat after spending this hand (card.lua 3688).
        joker_data["final_hand"] = next_state.hands_remaining == 0
        joker_data["round_play_count"] = next_state.round_hand_play_counts[hand_name]
        joker_data["scoring_hand_play_count"] = next_state.hand_play_counts[hand_name]
        normal = normal_probability_multiplier(next_state, event="Play")
        joker_data["normal_probability"] = normal
        joker_data["parking_roll"] = next_run.rng.random
        joker_data["business_roll"] = next_run.rng.random
        joker_data["bloodstone_roll"] = next_run.rng.random
        joker_data["misprint_roll"] = next_run.rng.randint
        joker_data["lucky_roll"] = next_run.rng.random
        if any(type(joker) is VagabondJoker for joker in next_state.jokers):
            if (
                type(next_state.money) is not int
                or type(next_state.consumable_slots) is not int or next_state.consumable_slots < 0
            ):
                raise HeadlessTransitionError("Vagabond requires exact money and consumable capacity")
            joker_data["money_at_hand_play"] = next_state.money
            joker_data["vagabond_reward"] = "Tarot_vag"
        if generated is not None:
            joker_data["created_consumables"] = generated
        reserved_tarots = 0
        if any(type(joker) is EightBallJoker for joker in next_state.jokers):
            capacity = next_state.consumable_slots
            if type(capacity) is not int or capacity < 0:
                raise HeadlessTransitionError("8 Ball requires exact consumable capacity")
            available = capacity - len(next_state.consumables)

            def reserve_eight_ball_tarot() -> None:
                nonlocal reserved_tarots
                if reserved_tarots < available and next_run.rng.random("8ball") < normal / 4:
                    reserved_tarots += 1

            joker_data["reserve_eight_ball_tarot"] = reserve_eight_ball_tarot
        if any(type(joker) is ObeliskJoker for joker in next_state.jokers):
            counts = next_state.hand_play_counts
            visible = next_state.visible_poker_hands
            if (
                counts.keys() != {hand.value for hand in PokerHand}
                or any(type(n) is not int or n < 0 for n in counts.values())
                or any(name not in counts for name in visible)
                or any(n and name not in visible for name, n in counts.items())
            ):
                raise HeadlessTransitionError("Obelisk requires exact visible hand history")
            # The hand counter already includes this play. A tie after
            # increment means the chosen hand was behind and should grow.
            joker_data["obelisk_resets"] = all(
                counts[name] < counts[hand_name] for name in visible if name != hand_name
            )
            for joker in next_state.jokers:
                if type(joker) is ObeliskJoker:
                    joker.apply(JokerContext(state=next_state, trigger="BEFORE_SCORE", data=joker_data))
        if any(type(joker) is RideTheBusJoker for joker in next_state.jokers):
            rules = hand_rules_for_state(next_state)
            scoring = scorer.scoring_cards(poker_hand, selected, rules=rules)
            for joker in next_state.jokers:
                if type(joker) is RideTheBusJoker:
                    joker.advance(scoring, rules)
            joker_data["bus_advanced"] = True
        if any(type(joker) is JokerStencil for joker in next_state.jokers):
            # Blueprint copies the multiplier but never vacates its own slot.
            joker_data["stencil_multiplier"] = JokerStencil.multiplier(next_state)
        for joker in next_state.jokers:
            if type(joker) is SquareJoker:
                joker.advance(selected)
                joker_data["square_advanced"] = True
        joker_data["defer_scored_dollars"] = True
        joker_data["matador_triggered"] = matador_triggered
        scoring_state = next_state
        if any(type(joker) in (BlueprintJoker, BrainstormJoker) for joker in next_state.jokers):
            scoring_state = copy(next_state)
            scoring_state.jokers = _project_scoring_jokers(next_state)
        for joker in scoring_state.jokers:
            # Projected copies retain the source class name. Chad targets the
            # first scoring card before the scorer filters debuffed cards.
            name = type(joker).__name__
            if name == "SpaceJoker":
                joker.apply(JokerContext(
                    state=scoring_state, poker_hand=poker_hand, trigger="BEFORE_SCORE",
                    data={"space_roll": next_run.rng.random, "normal_probability": normal},
                ))
            if name in ("HackJoker", "HangingChadJoker", "SockAndBuskinJoker"):
                joker_data["hand_rules"] = hand_rules_for_state(scoring_state)
                if "pre_score_scoring_cards" not in joker_data:
                    joker_data["pre_score_scoring_cards"] = scorer.scoring_cards(
                        poker_hand, selected, rules=hand_rules_for_state(scoring_state),
                    )
                joker_data["scoring_cards"] = joker_data["pre_score_scoring_cards"]
            if name in ("DuskJoker", "HackJoker", "HangingChadJoker", "SeltzerJoker", "SockAndBuskinJoker"):
                joker.apply(JokerContext(state=scoring_state, trigger="HAND_PLAYED", data=joker_data))
        hand_score = scorer.score(
            poker_hand,
            state=scoring_state,
            cards=selected,
            include_card_chips=True,
            resolve_random_effects=False,
            joker_data=joker_data,
        )
        next_state.score += hand_score.total
        # Vanilla queues ease_dollars during evaluation and settles it after scoring.
        if hand_score.scored_card_dollars:
            next_state.money += hand_score.scored_card_dollars
        sixth_sense = sixth_sense_destroys(next_state.jokers, selected, first_hand=first_hand)
        if any(card.enhancement == "Glass" for card in selected):
            rules = hand_rules_for_state(next_state)
            for card in scorer.scoring_cards(poker_hand, selected, rules=rules):
                if (
                    card.enhancement == "Glass"
                    and not scorer.is_card_debuffed(card)
                    and next_run.rng.random("glass") < normal / 4
                    and not sixth_sense
                ):
                    remove_played_glass(next_run, card)
        if reserved_tarots:
            for _ in range(reserved_tarots):
                next_run = generate_held_tarot(next_run, key_append="8ba")
            next_state = next_run.public
            selected = list(next_run.played_pile)
        for category in generated or ():
            if category == "Spectral":
                generate_held_spectral(next_run)
            elif category in ("Tarot", "Tarot_vag"):
                if len(next_state.consumables) < next_state.consumable_slots:
                    key = "vag" if category == "Tarot_vag" else "sup"
                    next_run = generate_held_tarot(next_run, key_append=key)
                    next_state = next_run.public
            else:
                raise HeadlessTransitionError("Play generated an unsupported consumable category")
        if sixth_sense:
            remove_played_six(next_run, selected[0])
            generate_held_spectral(next_run, key_append="sixth")

    else:
        # The after-hand phase also runs on a Boss-rejected hand.
        from games.balatro.scoring import apply_after_hand_jokers

        if matador_triggered:
            for joker in _project_scoring_jokers(next_state):
                if type(joker).__name__ == "MatadorJoker" and not getattr(joker, "debuffed", False):
                    joker.apply(JokerContext(
                        state=next_state, trigger="HAND_REJECTED", data={"matador_triggered": True},
                    ))
        apply_after_hand_jokers(next_state)

    for index in reversed(range(len(next_state.jokers))):
        joker = next_state.jokers[index]
        if type(joker) is SeltzerJoker:
            joker.apply(JokerContext(state=next_state, trigger="AFTER_HAND"))
        if (
            type(joker) is IceCreamJoker and joker.chips == 0
            or type(joker) is SeltzerJoker and joker.rounds_remaining == 0
        ):
            from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact

            next_run = destroy_inventory_only_joker_exact(next_run, index)
            next_state = next_run.public

    # Surviving played cards move from G.play to the discard tail in play order.
    next_run.discard_pile.extend(next_run.played_pile)
    next_state.discard_pile.extend(next_run.played_pile)
    next_run.played_pile.clear()

    from games.balatro.env.round_lifecycle import enter_round_eval_on_clear, resolve_exhausted_hand

    if enter_round_eval_on_clear(next_run):
        return next_run

    if next_state.hands_remaining < 1:
        return resolve_exhausted_hand(next_run)

    if next_state.boss_name == "The Serpent" and not next_state.blind.disabled:
        from games.balatro.env.serpent_draw import draw_serpent_post_action_cards

        return draw_serpent_post_action_cards(next_run)
    if _is_fish_context(next_state):
        return draw_fish_post_play_cards(next_run)
    if _is_wheel_context(next_state):
        return draw_wheel_post_play_cards(next_run)
    if _is_mark_context(next_state):
        return draw_mark_post_play_cards(next_run)
    # Vanilla draws only the available remainder when the deck contains fewer
    # cards than the free hand capacity. Discarded/played cards do not reshuffle
    # during the blind, so the next decision may legitimately have a short hand.
    while (
        len(next_run.public.hand) < next_run.public.hand_size
        and next_run.draw_pile
    ):
        next_run = draw_one_supported_card_to_hand(next_run)

    if next_run.public.boss_name == "Crimson Heart" and not next_run.public.blind.disabled:
        from games.balatro.env.crimson_heart import apply_crimson_heart_drawn_to_hand

        return apply_crimson_heart_drawn_to_hand(next_run)
    if next_run.public.boss_name == "Cerulean Bell" and next_run.public.hand:
        return apply_cerulean_bell_drawn_to_hand(next_run)
    return next_run
