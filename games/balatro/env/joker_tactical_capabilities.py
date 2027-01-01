"""Exact tactical callback capability for generated gameplay Jokers."""

from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Any

from games.balatro.env.joker_centers import VANILLA_JOKER_CENTERS
from games.balatro.live.copy_projection import resolve_copy_target
from games.balatro.jokers.acrobat import AcrobatJoker
from games.balatro.jokers.abstract_joker import AbstractJoker
from games.balatro.jokers.banner import BannerJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.bull import BullJoker
from games.balatro.jokers.clever_joker import CleverJoker
from games.balatro.jokers.cloud_9 import Cloud9Joker
from games.balatro.jokers.crazy_joker import CrazyJoker
from games.balatro.jokers.crafty_joker import CraftyJoker
from games.balatro.jokers.devious_joker import DeviousJoker
from games.balatro.jokers.droll_joker import DrollJoker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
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
from games.balatro.jokers.the_idol import TheIdolJoker, idol_target_is_exact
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
from games.balatro.jokers.gros_michel import GrosMichelJoker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.hallucination import HallucinationJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.gift_card import GiftCardJoker
from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.jolly_joker import JollyJoker
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.mad_joker import MadJoker
from games.balatro.jokers.mystic_summit import MysticSummitJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.castle import CASTLE_SUITS, CastleJoker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.jokers.mime import MimeJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.mail_in_rebate import MAIL_REBATE_RANKS, MailInRebateJoker
from games.balatro.jokers.madness import MadnessJoker, madness_x_mult_is_exact
from games.balatro.jokers.seance import SeanceJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.sly_joker import SlyJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.jokers.eight_ball import EightBallJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.walkie_talkie import WalkieTalkieJoker
from games.balatro.jokers.wily_joker import WilyJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.zany_joker import ZanyJoker


def joker_edition_slot_bonus(joker: Any) -> int:
    """Return the additional Joker slot granted by an owned or offered edition."""
    return int(getattr(joker, "edition", None) == "Negative")


_FULL_EDITION_CENTERS = {
    AbstractJoker: "j_abstract",
    BannerJoker: "j_banner",
    BlueJoker: "j_blue_joker",
    BusinessCardJoker: "j_business",
    ChaosTheClownJoker: "j_chaos",
    CleverJoker: "j_clever",
    CraftyJoker: "j_crafty",
    CrazyJoker: "j_crazy",
    CreditCardJoker: "j_credit_card",
    DelayedGratificationJoker: "j_delayed_grat",
    DeviousJoker: "j_devious",
    DrollJoker: "j_droll",
    DrunkardJoker: "j_drunkard",
    EggJoker: "j_egg",
    EightBallJoker: "j_8_ball",
    EvenStevenJoker: "j_even_steven",
    FacelessJoker: "j_faceless",
    FortuneTellerJoker: "j_fortune_teller",
    GluttonousJoker: "j_gluttenous_joker",
    GoldenJoker: "j_golden",
    GreedyJoker: "j_greedy_joker",
    GrosMichelJoker: "j_gros_michel",
    HalfJoker: "j_half",
    HallucinationJoker: "j_hallucination",
    IceCreamJoker: "j_ice_cream",
    JollyJoker: "j_jolly",
    JugglerJoker: "j_juggler",
    LustyJoker: "j_lusty_joker",
    MadJoker: "j_mad",
    MailInRebateJoker: "j_mail",
    MysticSummitJoker: "j_mystic_summit",
    OddToddJoker: "j_odd_todd",
    PhotographJoker: "j_photograph",
    PopcornJoker: "j_popcorn",
    RaisedFistJoker: "j_raised_fist",
    RedCardJoker: "j_red_card",
    ReservedParkingJoker: "j_reserved_parking",
    RideTheBusJoker: "j_ride_the_bus",
    RiffRaffJoker: "j_riff_raff",
    RunnerJoker: "j_runner",
    ScaryFaceJoker: "j_scary_face",
    ScholarJoker: "j_scholar",
    SlyJoker: "j_sly",
    SmileyFaceJoker: "j_smiley",
    SplashJoker: "j_splash",
    SquareJoker: "j_square",
    SupernovaJoker: "j_supernova",
    SuperpositionJoker: "j_superposition",
    ToDoListJoker: "j_todo_list",
    WalkieTalkieJoker: "j_walkie_talkie",
    WilyJoker: "j_wily",
    WrathfulJoker: "j_wrathful_joker",
    ZanyJoker: "j_zany",
    HangingChadJoker: "j_hanging_chad",
    ShootTheMoonJoker: "j_shoot_the_moon",
    SwashbucklerJoker: "j_swashbuckler",
    GoldenTicketJoker: "j_ticket",
    CavendishJoker: "j_cavendish",
    HologramJoker: "j_hologram",
    CastleJoker: "j_castle",
    FlatMultJoker: "j_joker",
    DNAJoker: "j_dna",
    VagabondJoker: "j_vagabond",
    BaronJoker: "j_baron",
    ObeliskJoker: "j_obelisk",
    BaseballCardJoker: "j_baseball",
    AncientJoker: "j_ancient",
    CampfireJoker: "j_campfire",
    BlueprintJoker: "j_blueprint",
    WeeJoker: "j_wee",
    HitTheRoadJoker: "j_hit_the_road",
    TheDuoJoker: "j_duo",
    TheTrioJoker: "j_trio",
    TheFamilyJoker: "j_family",
    TheOrderJoker: "j_order",
    TheTribeJoker: "j_tribe",
    MisprintJoker: "j_misprint",
    GreenJoker: "j_green_joker",
    StuntmanJoker: "j_stuntman",
    InvisibleJoker: "j_invisible",
    BrainstormJoker: "j_brainstorm",
    DriversLicenseJoker: "j_drivers_license",
    BurntJoker: "j_burnt",
    CanioJoker: "j_caino",
    TribouletJoker: "j_triboulet",
    YorickJoker: "j_yorick",
    ChicotJoker: "j_chicot",
    PerkeoJoker: "j_perkeo",
}


def joker_edition_lifecycle_is_exact(joker_type: type, edition: Any, *, center_key: Any) -> bool:
    """Admit only editions whose scoring and inventory inverse are owned."""
    return edition is None or (
        joker_type in _FULL_EDITION_CENTERS and center_key == _FULL_EDITION_CENTERS[joker_type]
        and edition in ("Foil", "Holographic", "Polychrome", "Negative")
    ) or (
        joker_type is OopsAll6sJoker and center_key == "j_oops"
        and edition in ("Foil", "Holographic", "Polychrome")
    )


_CENTER_RARITIES = {center.key: center.rarity for center in VANILLA_JOKER_CENTERS}


_COPIERS = frozenset({"j_blueprint", "j_brainstorm"})
# game.lua blueprint_compat=false. The original still acts in its own slot.
INCOMPATIBLE_COPY_CENTERS = frozenset({
    "j_trading",
    "j_ring_master",
    "j_satellite",
    "j_smeared",
    "j_troubadour", "j_turtle_bean",
    "j_merry_andy",
    "j_mr_bones",
    "j_oops",
    "j_pareidolia",
    "j_luchador",
    "j_invisible",
    "j_chicot", "j_credit_card", "j_delayed_grat", "j_four_fingers",
    "j_astronomer", "j_chaos", "j_cloud_9", "j_drunkard", "j_egg", "j_gift", "j_golden", "j_juggler",
    "j_midas_mask", "j_rocket", "j_shortcut", "j_sixth_sense", "j_splash", "j_to_the_moon",
})
# Only score callbacks that are exact through the shared copier projection.
# Keep unverified effects out even after a sale or a Joker reorder.
_COPY_ROSTER = _COPIERS | INCOMPATIBLE_COPY_CENTERS | frozenset({
    "j_8_ball", "j_abstract", "j_acrobat", "j_ancient", "j_arrowhead", "j_banner",
    "j_baron", "j_baseball", "j_blackboard", "j_bloodstone", "j_blue_joker", "j_bootstraps",
    "j_drivers_license", "j_duo", "j_dusk", "j_erosion", "j_family",
    "j_flower_pot", "j_fortune_teller",
    "j_hack",
    "j_hallucination",
    "j_hanging_chad",
    "j_hiker",
    "j_hit_the_road",
    "j_hologram",
    "j_popcorn", "j_ramen",
    "j_red_card",
    "j_reserved_parking",
    "j_ride_the_bus",
    "j_riff_raff",
    "j_ice_cream",
    "j_idol",
    "j_loyalty_card",
    "j_marble",
    "j_perkeo",
    "j_mime",
    "j_matador",
    "j_misprint",
    "j_obelisk",
    "j_rough_gem",
    "j_runner",
    "j_seeing_double",
    "j_seance",
    "j_selzer",
    "j_shoot_the_moon",
    "j_space",
    "j_sock_and_buskin",
    "j_square",
    "j_steel_joker",
    "j_stencil",
    "j_stone",
    "j_superposition",
    "j_stuntman",
    "j_swashbuckler",
    "j_throwback",
    "j_ticket",
    "j_tribe",
    "j_trio",
    "j_triboulet",
    "j_trousers",
    "j_todo_list",
    "j_vagabond",
    "j_wee",
    "j_vampire",
    "j_yorick",
    "j_certificate",
    "j_onyx_agate",
    "j_order",
    "j_lucky_cat",
    "j_business", "j_card_sharp", "j_cavendish",
    "j_bull", "j_caino", "j_constellation", "j_glass", "j_joker",
    "j_sly", "j_jolly", "j_wily", "j_zany", "j_clever", "j_mad", "j_devious", "j_crazy",
    "j_crafty", "j_droll", "j_lusty_joker", "j_gluttenous_joker", "j_wrathful_joker",
    "j_greedy_joker", "j_even_steven", "j_odd_todd", "j_fibonacci", "j_scholar",
    "j_walkie_talkie", "j_scary_face", "j_smiley", "j_photograph", "j_half",
    "j_mystic_summit", "j_supernova", "j_raised_fist",
})


def normal_probability_multiplier(state, *, event: str) -> int:
    """Apply physical Oops! All 6s effects once, independently of roll count."""
    from games.balatro.env.transition import HeadlessTransitionError
    from games.balatro.joker import JokerContext

    normal = 1
    for joker in state.jokers:
        if not isinstance(joker, OopsAll6sJoker) and getattr(joker, "center", None) != "j_oops":
            continue
        if (
            type(joker) is not OopsAll6sJoker or getattr(joker, "center", None) != "j_oops"
            or type(joker.debuffed) is not bool
            or not joker_edition_lifecycle_is_exact(
                type(joker), getattr(joker, "edition", None), center_key="j_oops",
            )
        ):
            raise HeadlessTransitionError(f"{event} probability modifier has unsupported identity or flags")
        normal = joker.apply(JokerContext(
            state=state, trigger="PROBABILITY_CHECK", data={"probability": normal},
        )).data["probability"]
    return normal


def copy_roster_is_exact(jokers, incoming=None) -> bool:
    if incoming is not None and not isinstance(incoming, str):
        return False
    if incoming not in _COPIERS and not any(
        type(joker) in (BlueprintJoker, BrainstormJoker) for joker in jokers
    ):
        return True
    return (incoming is None or incoming in _COPY_ROSTER) and all(
        isinstance(getattr(joker, "center", None), str) and joker.center in _COPY_ROSTER
        for joker in jokers
    )


def generated_joker_tactical_callbacks_are_exact(
    jokers: list[Any], *, ancient_suit: str | None = None,
    idol_target: tuple[str, str] | None = None,
    castle_suit: str | None = None, mail_rebate_rank: str | None = None,
    crimson_active: bool = False,
) -> bool:
    """Return whether every owned Joker has only the currently owned callbacks."""
    if crimson_active:
        # Green also gates growth and discard decay. Acquisition,
        # growth and resource callbacks need their own disable inverses.
        if any(type(joker) not in (
            FlatMultJoker, GreenJoker, JollyJoker, ZanyJoker, MadJoker, CrazyJoker,
            DrollJoker, SlyJoker, WilyJoker, CleverJoker, DeviousJoker, CraftyJoker,
        ) for joker in jokers) or sum(joker.debuffed is True for joker in jokers) != 1:
            return False
    if not copy_roster_is_exact(jokers):
        return False
    for joker in jokers:
        if type(joker) in (BlueprintJoker, BrainstormJoker):
            _, resolved = resolve_copy_target(joker, SimpleNamespace(jokers=jokers))
            if not resolved:
                return False
    check_rarity = any(type(joker) is BaseballCardJoker for joker in jokers)
    dna_seen = False
    for joker in jokers:
        if type(joker) is AbstractJoker:
            expected_center = "j_abstract"
        elif type(joker) is AncientJoker:
            if (
                not isinstance(ancient_suit, str) or ancient_suit not in AncientJoker.SUITS
                or joker.suit != ancient_suit
            ):
                return False
            expected_center = "j_ancient"
        elif type(joker) is ArrowheadJoker:
            expected_center = "j_arrowhead"
        elif type(joker) is AstronomerJoker:
            expected_center = "j_astronomer"
        elif type(joker) is BaronJoker:
            expected_center = "j_baron"
        elif type(joker) is BaseballCardJoker:
            expected_center = "j_baseball"
        elif type(joker) is BlackboardJoker:
            expected_center = "j_blackboard"
        elif type(joker) is BloodstoneJoker:
            expected_center = "j_bloodstone"
        elif type(joker) is BlueprintJoker:
            expected_center = "j_blueprint"
        elif type(joker) is BootstrapsJoker:
            expected_center = "j_bootstraps"
        elif type(joker) is BrainstormJoker:
            expected_center = "j_brainstorm"
        elif type(joker) is BurglarJoker:
            expected_center = "j_burglar"
        elif type(joker) is BurntJoker:
            expected_center = "j_burnt"
        elif type(joker) is BusinessCardJoker:
            expected_center = "j_business"
        elif type(joker) is CardSharpJoker:
            expected_center = "j_card_sharp"
        elif type(joker) is CartomancerJoker:
            expected_center = "j_cartomancer"
        elif type(joker) is CavendishJoker:
            if joker.active is not True:
                return False
            expected_center = "j_cavendish"
        elif type(joker) is DaggerJoker:
            if type(joker.mult) is not int or joker.mult < 0 or joker.mult % 2:
                return False
            expected_center = "j_ceremonial"
        elif type(joker) is CertificateJoker:
            expected_center = "j_certificate"
        elif type(joker) is ChaosTheClownJoker:
            expected_center = "j_chaos"
        elif type(joker) is PerkeoJoker:
            expected_center = "j_perkeo"
        elif type(joker) is ChicotJoker:
            expected_center = "j_chicot"
        elif type(joker) is CreditCardJoker:
            expected_center = "j_credit_card"
        elif type(joker) is DelayedGratificationJoker:
            expected_center = "j_delayed_grat"
        elif type(joker) is DriversLicenseJoker:
            expected_center = "j_drivers_license"
        elif type(joker) is TheDuoJoker:
            expected_center = "j_duo"
        elif type(joker) is DuskJoker:
            expected_center = "j_dusk"
        elif type(joker) is ErosionJoker:
            expected_center = "j_erosion"
        elif type(joker) is TheFamilyJoker:
            expected_center = "j_family"
        elif type(joker) is FlowerPotJoker:
            expected_center = "j_flower_pot"
        elif type(joker) is FortuneTellerJoker:
            if type(joker.mult) is not int or joker.mult < 0:
                return False
            expected_center = "j_fortune_teller"
        elif type(joker) is FourFingersJoker:
            expected_center = "j_four_fingers"
        elif type(joker) is HackJoker:
            expected_center = "j_hack"
        elif type(joker) is HangingChadJoker:
            expected_center = "j_hanging_chad"
        elif type(joker) is HikerJoker:
            expected_center = "j_hiker"
        elif type(joker) is HitTheRoadJoker:
            value = getattr(joker, "x_mult", None)
            if type(value) is not float or not value >= 1.0 or value % 0.5 or math.ulp(value) > 0.5:
                return False
            expected_center = "j_hit_the_road"
        elif type(joker) is HologramJoker:
            if not joker.has_exact_growth():
                return False
            expected_center = "j_hologram"
        elif type(joker) is PopcornJoker:
            if type(joker.mult) is not int or joker.mult not in PopcornJoker.ACTIVE_VALUES:
                return False
            expected_center = "j_popcorn"
        elif type(joker) is RamenJoker:
            if type(joker.x_mult) is not float or joker.x_mult not in RamenJoker.ACTIVE_VALUES:
                return False
            expected_center = "j_ramen"
        elif type(joker) is RedCardJoker:
            if type(joker.mult) is not int or joker.mult < 0 or joker.mult % 3:
                return False
            expected_center = "j_red_card"
        elif type(joker) is ReservedParkingJoker:
            expected_center = "j_reserved_parking"
        elif type(joker) is RideTheBusJoker:
            if type(joker.mult) is not int or joker.mult < 0:
                return False
            expected_center = "j_ride_the_bus"
        elif type(joker) is RiffRaffJoker:
            expected_center = "j_riff_raff"
        elif type(joker) is ShowmanJoker:
            expected_center = "j_ring_master"
        elif type(joker) is RoughGemJoker:
            expected_center = "j_rough_gem"
        elif type(joker) is SatelliteJoker:
            if type(joker.dollars) is not int or not 0 <= joker.dollars <= 12:
                return False
            expected_center = "j_satellite"
        elif type(joker) is SeeingDoubleJoker:
            expected_center = "j_seeing_double"
        elif type(joker) is SeltzerJoker:
            if type(joker.rounds_remaining) is not int or not 1 <= joker.rounds_remaining <= 10:
                return False
            expected_center = "j_selzer"
        elif type(joker) is ShootTheMoonJoker:
            expected_center = "j_shoot_the_moon"
        elif type(joker) is SmearedJoker:
            expected_center = "j_smeared"
        elif type(joker) is SpaceJoker:
            expected_center = "j_space"
        elif type(joker) is SockAndBuskinJoker:
            expected_center = "j_sock_and_buskin"
        elif type(joker) is SquareJoker:
            if type(joker.chips) is not int or joker.chips < 0 or joker.chips % 4:
                return False
            expected_center = "j_square"
        elif type(joker) is SteelJoker:
            expected_center = "j_steel_joker"
        elif type(joker) is JokerStencil:
            expected_center = "j_stencil"
        elif type(joker) is StoneJoker:
            expected_center = "j_stone"
        elif type(joker) is SuperpositionJoker:
            expected_center = "j_superposition"
        elif type(joker) is StuntmanJoker:
            expected_center = "j_stuntman"
        elif type(joker) is SwashbucklerJoker:
            expected_center = "j_swashbuckler"
        elif type(joker) is ThrowbackJoker:
            if type(joker.x_mult) is not float or not 1.0 <= joker.x_mult or not (joker.x_mult * 4).is_integer():
                return False
            expected_center = "j_throwback"
        elif type(joker) is GoldenTicketJoker:
            expected_center = "j_ticket"
        elif type(joker) is TradingCardJoker:
            expected_center = "j_trading"
        elif type(joker) is TheTribeJoker:
            expected_center = "j_tribe"
        elif type(joker) is TheTrioJoker:
            expected_center = "j_trio"
        elif type(joker) is TribouletJoker:
            expected_center = "j_triboulet"
        elif type(joker) is TroubadourJoker:
            expected_center = "j_troubadour"
        elif type(joker) is TurtleBeanJoker:
            if not joker.has_active_bonus():
                return False
            expected_center = "j_turtle_bean"
        elif type(joker) is SpareTrousersJoker:
            if type(joker.mult) is not int or joker.mult < 0 or joker.mult % 2:
                return False
            expected_center = "j_trousers"
        elif type(joker) is ToDoListJoker:
            from games.balatro.hand import PokerHand

            if not isinstance(joker.target_hand, PokerHand):
                return False
            expected_center = "j_todo_list"
        elif type(joker) is VagabondJoker:
            expected_center = "j_vagabond"
        elif type(joker) is WeeJoker:
            if type(joker.chips) is not int or joker.chips < 0 or joker.chips % 8:
                return False
            expected_center = "j_wee"
        elif type(joker) is YorickJoker:
            if not joker.has_exact_growth():
                return False
            expected_center = "j_yorick"
        elif type(joker) is IceCreamJoker:
            chips = getattr(joker, "chips", None)
            if (
                type(chips) is not int or not 5 <= chips <= 100 or chips % 5
                or type(joker.chip_mod) is not int or joker.chip_mod != 5
            ):
                return False
            expected_center = "j_ice_cream"
        elif type(joker) is TheIdolJoker:
            if not idol_target_is_exact(idol_target) or (joker.rank, joker.suit) != idol_target:
                return False
            expected_center = "j_idol"
        elif type(joker) is InvisibleJoker:
            if type(joker.rounds) is not int or not 0 <= joker.rounds <= 2:
                return False
            expected_center = "j_invisible"
        elif type(joker) is LoyaltyCardJoker:
            if type(joker.hands) is not int or joker.hands < 0:
                return False
            expected_center = "j_loyalty_card"
        elif type(joker) is MarbleJoker:
            expected_center = "j_marble"
        elif type(joker) is MatadorJoker:
            expected_center = "j_matador"
        elif type(joker) is MerryAndyJoker:
            expected_center = "j_merry_andy"
        elif type(joker) is MisprintJoker:
            expected_center = "j_misprint"
        elif type(joker) is MrBonesJoker:
            expected_center = "j_mr_bones"
        elif type(joker) is ObeliskJoker:
            from games.balatro.env.tactical_transition import MAX_TACTICAL_ACTIONS

            if not joker.has_exact_growth(MAX_TACTICAL_ACTIONS):
                return False
            expected_center = "j_obelisk"
        elif type(joker) is OnyxAgateJoker:
            expected_center = "j_onyx_agate"
        elif type(joker) is OopsAll6sJoker:
            expected_center = "j_oops"
        elif type(joker) is TheOrderJoker:
            expected_center = "j_order"
        elif type(joker) is PareidoliaJoker:
            expected_center = "j_pareidolia"
        elif type(joker) is LuchadorJoker:
            expected_center = "j_luchador"
        elif type(joker) is LuckyCatJoker:
            value = getattr(joker, "x_mult", None)
            if type(value) is not float or not value >= 1.0 or value % 0.25 or math.ulp(value) > 0.25:
                return False
            expected_center = "j_lucky_cat"
        elif type(joker) is AcrobatJoker:
            expected_center = "j_acrobat"
        elif type(joker) is BannerJoker:
            expected_center = "j_banner"
        elif type(joker) is BlueJoker:
            expected_center = "j_blue_joker"
        elif type(joker) is BullJoker:
            expected_center = "j_bull"
        elif type(joker) is CleverJoker:
            expected_center = "j_clever"
        elif type(joker) is Cloud9Joker:
            expected_center = "j_cloud_9"
        elif type(joker) is CrazyJoker:
            expected_center = "j_crazy"
        elif type(joker) is CraftyJoker:
            expected_center = "j_crafty"
        elif type(joker) is FlashCardJoker:
            if type(joker.mult) is not int or joker.mult < 0 or joker.mult % 2:
                return False
            expected_center = "j_flash"
        elif type(joker) is HallucinationJoker:
            expected_center = "j_hallucination"
        elif type(joker) is CampfireJoker:
            if type(joker.x_mult) not in (int, float) or joker.x_mult < 1 or joker.x_mult % 0.25:
                return False
            expected_center = "j_campfire"
        elif type(joker) is ConstellationJoker:
            if not joker.has_exact_growth():
                return False
            expected_center = "j_constellation"
        elif type(joker) in (GlassJoker, CanioJoker):
            glass = type(joker) is GlassJoker
            expected_center = "j_glass" if glass else "j_caino"
            step = GlassJoker.X_MULT_GAIN_PER_DESTROYED_GLASS if glass else 1
            value = getattr(joker, "x_mult", None)
            if (
                type(value) is not float or not 1.0 <= value
                or math.ulp(value) > (0.25 if glass else 1.0)
                or (value - 1.0) % step
            ):
                return False
        elif type(joker) is GrosMichelJoker:
            if type(joker.mult) is not int or joker.mult != 15 or joker.destroyed is not False:
                return False
            expected_center = "j_gros_michel"
        elif type(joker) is FlatMultJoker:
            if type(joker.mult) is not int or joker.mult != 4:
                return False
            expected_center = "j_joker"
        elif type(joker) is DeviousJoker:
            expected_center = "j_devious"
        elif type(joker) is GiftCardJoker:
            expected_center = "j_gift"
        elif type(joker) is EggJoker:
            expected_center = "j_egg"
        elif type(joker) is DietColaJoker:
            expected_center = "j_diet_cola"
        elif type(joker) is DrollJoker:
            expected_center = "j_droll"
        elif type(joker) is DrunkardJoker:
            expected_center = "j_drunkard"
        elif type(joker) is EvenStevenJoker:
            expected_center = "j_even_steven"
        elif type(joker) is FacelessJoker:
            expected_center = "j_faceless"
        elif type(joker) is FibonacciJoker:
            expected_center = "j_fibonacci"
        elif type(joker) is GluttonousJoker:
            expected_center = "j_gluttenous_joker"
        elif type(joker) is GoldenJoker:
            expected_center = "j_golden"
        elif type(joker) is GreenJoker:
            if type(joker.mult) is not int or joker.mult < 0:
                return False
            expected_center = "j_green_joker"
        elif type(joker) is GreedyJoker:
            expected_center = "j_greedy_joker"
        elif type(joker) is HalfJoker:
            expected_center = "j_half"
        elif type(joker) is JollyJoker:
            expected_center = "j_jolly"
        elif type(joker) is JugglerJoker:
            expected_center = "j_juggler"
        elif type(joker) is LustyJoker:
            expected_center = "j_lusty_joker"
        elif type(joker) is MadJoker:
            expected_center = "j_mad"
        elif type(joker) is MysticSummitJoker:
            expected_center = "j_mystic_summit"
        elif type(joker) is MimeJoker:
            expected_center = "j_mime"
        elif type(joker) is MidasMaskJoker:
            expected_center = "j_midas_mask"
        elif type(joker) is DNAJoker:
            if dna_seen:
                return False
            dna_seen = True
            expected_center = "j_dna"
        elif type(joker) is MailInRebateJoker:
            if (
                type(mail_rebate_rank) is not str
                or mail_rebate_rank not in MAIL_REBATE_RANKS
                or joker.rank != mail_rebate_rank
            ):
                return False
            expected_center = "j_mail"
        elif type(joker) is MadnessJoker:
            if not madness_x_mult_is_exact(joker.x_mult):
                return False
            expected_center = "j_madness"
        elif type(joker) is OddToddJoker:
            expected_center = "j_odd_todd"
        elif type(joker) is PhotographJoker:
            expected_center = "j_photograph"
        elif type(joker) is RaisedFistJoker:
            expected_center = "j_raised_fist"
        elif type(joker) is RocketJoker:
            if not joker.has_valid_payout():
                return False
            expected_center = "j_rocket"
        elif type(joker) is RunnerJoker:
            if type(joker.chips) is not int or joker.chips < 0 or joker.chips % 15:
                return False
            expected_center = "j_runner"
        elif type(joker) is ScholarJoker:
            expected_center = "j_scholar"
        elif type(joker) is SeanceJoker:
            expected_center = "j_seance"
        elif type(joker) is ScaryFaceJoker:
            expected_center = "j_scary_face"
        elif type(joker) is SlyJoker:
            expected_center = "j_sly"
        elif type(joker) is SixthSenseJoker:
            expected_center = "j_sixth_sense"
        elif type(joker) is ShortcutJoker:
            expected_center = "j_shortcut"
        elif type(joker) is EightBallJoker:
            expected_center = "j_8_ball"
        elif type(joker) is SplashJoker:
            expected_center = "j_splash"
        elif type(joker) is ToTheMoonJoker:
            expected_center = "j_to_the_moon"
        elif type(joker) is SupernovaJoker:
            expected_center = "j_supernova"
        elif type(joker) is SmileyFaceJoker:
            expected_center = "j_smiley"
        elif type(joker) is CastleJoker:
            if (
                not isinstance(castle_suit, str)
                or castle_suit not in CASTLE_SUITS
                or joker.suit != castle_suit
                or type(joker.chip_mod) is not int
                or joker.chip_mod != 3
                or type(joker.chips) is not int
                or joker.chips < 0
                or joker.chips % 3
            ):
                return False
            expected_center = "j_castle"
        elif type(joker) is VampireJoker:
            if (
                isinstance(joker.x_mult, bool)
                or not isinstance(joker.x_mult, (int, float))
                or not math.isfinite(float(joker.x_mult))
                or float(joker.x_mult) < 1.0
            ):
                return False
            growth_steps = (float(joker.x_mult) - 1.0) / 0.1
            if not math.isclose(
                growth_steps,
                round(growth_steps),
                rel_tol=0.0,
                abs_tol=1e-9,
            ):
                return False
            expected_center = "j_vampire"
        elif type(joker) is WalkieTalkieJoker:
            expected_center = "j_walkie_talkie"
        elif type(joker) is WilyJoker:
            expected_center = "j_wily"
        elif type(joker) is WrathfulJoker:
            expected_center = "j_wrathful_joker"
        elif type(joker) is ZanyJoker:
            expected_center = "j_zany"
        else:
            return False
        if check_rarity and (
            type(getattr(joker, "rarity", None)) is not int
            or joker.rarity != _CENTER_RARITIES.get(expected_center)
        ):
            return False
        if getattr(joker, "center", None) != expected_center:
            return False
        if not joker_edition_lifecycle_is_exact(type(joker), getattr(joker, "edition", None), center_key=expected_center):
            return False
        if type(getattr(joker, "debuffed", False)) is not bool or (getattr(joker, "debuffed", False) and not crimson_active):
            return False
    return True
