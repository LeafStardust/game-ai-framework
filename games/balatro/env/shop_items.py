"""Canonical headless representations for generated shop inventory.

A generated shop Joker is not automatically a mechanically executable Joker
instance.  Shop generation first owns public item identity, rarity, edition, and
purchase price.  Strategy/runtime Joker construction and acquisition semantics are
separate boundaries and remain fail-closed independently.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from games.balatro.env.joker_tactical_capabilities import (
    generated_joker_tactical_callbacks_are_exact,
    joker_edition_lifecycle_is_exact,
)
from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor
from games.balatro.env.shop_pricing import (
    gift_bonus,
    held_joker_sell_cost,
    held_egg_sell_cost,
    price_base_shop_joker_descriptor,
    vanilla_card_sell_cost,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_main_shop_slots_for_vouchers
from games.balatro.joker import Joker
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
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.golden_joker import GoldenJoker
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
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.mime import MimeJoker
from games.balatro.jokers.madness import MadnessJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.faceless_joker import FacelessJoker
from games.balatro.jokers.diet_cola import DietColaJoker
from games.balatro.jokers.gift_card import GiftCardJoker
from games.balatro.jokers.egg import EggJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.mail_in_rebate import MAIL_REBATE_RANKS, MailInRebateJoker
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
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.sly_joker import SlyJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.triboulet import TribouletJoker
from games.balatro.jokers.walkie_talkie import WalkieTalkieJoker
from games.balatro.jokers.wily_joker import WilyJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.zany_joker import ZanyJoker


@dataclass(frozen=True)
class GeneratedShopJokerItem:
    """Exact public shop metadata for one generated ordinary Joker card."""

    center_key: str
    rarity: int
    base_cost: int
    edition: str | None
    price: int
    discovered: bool | None = None
    coupon_original_price: int | None = None
    target_hand: str | None = None

    @property
    def kind(self) -> str:
        return "JOKER"

    @property
    def center(self) -> str:
        return self.center_key


# Counters are mandatory for these centers. Other admitted centers keep
# the original item and debuff payload.
JOKER_GROWTH_FIELDS = {
    "j_ceremonial": ("mult",),
    "j_green_joker": ("mult",), "j_flash": ("mult",), "j_runner": ("chips",),
    "j_egg": ("sell_value",), "j_rocket": ("dollars",), "j_castle": ("chips",),
    "j_campfire": ("x_mult",), "j_madness": ("x_mult",), "j_vampire": ("x_mult",),
    "j_fortune_teller": ("mult",),
    "j_hit_the_road": ("x_mult",),
    "j_hologram": ("x_mult",),
    "j_popcorn": ("mult",), "j_ramen": ("x_mult",),
    "j_red_card": ("mult",),
    "j_ride_the_bus": ("mult",),
    "j_satellite": ("dollars",),
    "j_selzer": ("rounds_remaining",),
    "j_square": ("chips",),
    "j_throwback": ("x_mult",),
    "j_turtle_bean": ("hand_size",),
    "j_trousers": ("mult",),
    "j_wee": ("chips",),
    "j_yorick": ("x_mult", "discarded_cards"),
    "j_ice_cream": ("chips",),
    "j_loyalty_card": ("hands",),
    "j_invisible": ("rounds",),
    "j_obelisk": ("x_mult",),
    "j_lucky_cat": ("x_mult",),
    "j_constellation": ("x_mult",),
    "j_glass": ("x_mult",), "j_caino": ("x_mult",),
}
REBUILDABLE_JOKER_CENTERS = frozenset({
    "j_baron", "j_baseball", "j_blackboard", "j_bloodstone",
    "j_blueprint", "j_bootstraps", "j_brainstorm",
    "j_burglar", "j_burnt", "j_business",
    "j_card_sharp", "j_cartomancer", "j_cavendish",
    "j_certificate",
    "j_chaos",
    "j_gift",
    "j_reserved_parking",
    "j_riff_raff",
    "j_ring_master",
    "j_rough_gem",
    "j_seeing_double",
    "j_shoot_the_moon",
    "j_smeared",
    "j_space",
    "j_sock_and_buskin",
    "j_steel_joker",
    "j_stencil",
    "j_stone",
    "j_superposition",
    "j_stuntman",
    "j_swashbuckler",
    "j_ticket",
    "j_trading",
    "j_tribe",
    "j_trio",
    "j_triboulet",
    "j_troubadour",
    "j_todo_list",
    "j_vagabond",
    "j_perkeo",
    "j_chicot",
    "j_credit_card",
    "j_delayed_grat", "j_drivers_license", "j_duo", "j_dusk", "j_erosion", "j_family",
    "j_flower_pot", "j_four_fingers",
    "j_hack",
    "j_hanging_chad",
    "j_hiker",
    "j_idol",
    "j_marble",
    "j_matador",
    "j_merry_andy",
    "j_misprint",
    "j_mr_bones",
    "j_onyx_agate",
    "j_oops",
    "j_order",
    "j_pareidolia",
    "j_luchador",
    "j_ancient", "j_arrowhead", "j_astronomer",
    "j_acrobat",
    "j_joker", "j_abstract", "j_banner", "j_blue_joker", "j_bull",
    "j_sly", "j_jolly", "j_wily", "j_zany", "j_clever", "j_mad",
    "j_devious", "j_crazy", "j_crafty", "j_droll",
    "j_lusty_joker", "j_gluttenous_joker", "j_wrathful_joker", "j_greedy_joker",
    "j_even_steven", "j_odd_todd", "j_fibonacci", "j_scholar", "j_walkie_talkie",
    "j_scary_face", "j_smiley", "j_photograph",
    "j_half", "j_mystic_summit", "j_supernova", "j_raised_fist", "j_mime", "j_splash", "j_shortcut",
    "j_cloud_9", "j_golden", "j_to_the_moon", "j_drunkard", "j_juggler",
    "j_dna", "j_midas_mask", "j_faceless", "j_8_ball",
    "j_diet_cola", "j_hallucination", "j_gros_michel", "j_mail",
    "j_sixth_sense", "j_seance",
    *JOKER_GROWTH_FIELDS,
})


def restore_joker_growth(joker: Joker, values: Mapping[str, object]) -> None:
    """Restore all counters together, then validate the same state that Play uses."""
    fields = JOKER_GROWTH_FIELDS[joker.center]
    if fields == ("x_mult",) and type(joker) not in (CanioJoker, GlassJoker, ConstellationJoker, RamenJoker):
        value = values["x_mult"]
        # Once float spacing exceeds one increment the next trigger is lossy.
        step = {
            "j_throwback": 0.25, "j_campfire": 0.25, "j_madness": 0.5, "j_vampire": 0.1,
            "j_obelisk": ObeliskJoker.INCREMENT,
            "j_lucky_cat": 0.25,
            "j_hit_the_road": 0.5, "j_hologram": 0.25,
        }
        if type(value) is not float or not 1.0 <= value or math.ulp(value) > step[joker.center]:
            raise HeadlessTransitionError("invalid owned Joker growth")
    for field in fields:
        setattr(joker, field, values.get(field))
    # A freshly materialized Castle already carries the authoritative round suit.
    suit = joker.suit if type(joker) is CastleJoker else None
    if not generated_joker_tactical_callbacks_are_exact([joker], castle_suit=suit):
        raise HeadlessTransitionError("invalid owned Joker growth")
    if type(joker) is EggJoker:
        joker.sell_cost = held_egg_sell_cost(joker, joker.cost)


def restore_joker_gift(joker: Joker, value: int) -> None:
    if type(value) is not int or value <= 0:
        raise HeadlessTransitionError("invalid owned Gift Card bonus")
    joker.gift_bonus = value
    joker.sell_cost = held_joker_sell_cost(joker)


def owned_joker_metadata(joker: Joker, run: HeadlessRunState) -> GeneratedShopJokerItem:
    """Require exact reconstruction from the item and any verified growth."""
    center = getattr(joker, "center", None)
    if type(center) is not str or center not in REBUILDABLE_JOKER_CENTERS:
        raise HeadlessTransitionError("headless snapshot does not yet support nonempty jokers of this type")
    metadata = GeneratedShopJokerItem(
        center, getattr(joker, "rarity", None), getattr(joker, "base_cost", None),
        getattr(joker, "edition", None), getattr(joker, "cost", None), getattr(joker, "discovered", None),
        target_hand=getattr(joker.target_hand, "value", None) if type(joker) is ToDoListJoker else None,
    )
    rebuilt = materialize_generated_shop_joker_for_acquisition(
        metadata, ancient_suit=run.ancient_suit, castle_suit=run.castle_suit,
        idol_target=run.idol_target, mail_rebate_rank=run.mail_rebate_rank,
    )
    if type(joker) is not type(rebuilt) or type(getattr(joker, "debuffed", False)) is not bool:
        raise HeadlessTransitionError("headless snapshot requires an exact Joker and debuff")
    from games.balatro.env.shop_pricing import require_owned_edition_price

    require_owned_edition_price(run.public, joker)
    if center in JOKER_GROWTH_FIELDS:
        restore_joker_growth(rebuilt, vars(joker))
    if gift_bonus(joker):
        restore_joker_gift(rebuilt, joker.gift_bonus)
    runtime = {key: value for key, value in vars(joker).items() if key != "debuffed"}
    for key in ("live_id", "area_index"):
        if runtime.get(key) is None:
            runtime.pop(key, None)
    expected = vars(rebuilt)
    if runtime != expected or any(type(runtime[key]) is not type(value) for key, value in expected.items()):
        raise HeadlessTransitionError("headless snapshot does not yet support nonempty jokers with these fields")
    return metadata


def materialize_generated_shop_joker_for_acquisition(
    item: GeneratedShopJokerItem,
    *,
    ancient_suit: str | None = None,
    castle_suit: str | None = None,
    idol_target: tuple[str, str] | None = None,
    mail_rebate_rank: str | None = None,
) -> Joker:
    """Construct the first exactly owned generated gameplay Joker.

    Only explicitly audited vanilla center identities are admitted. Every other
    generated center stays metadata-only until its runtime mechanics and
    lifecycle are independently owned.
    """
    if type(item) is not GeneratedShopJokerItem:
        raise TypeError("item must be an exact GeneratedShopJokerItem")
    if item.center_key == "j_abstract":
        joker_type = AbstractJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Abstract Joker"
    elif item.center_key == "j_banner":
        joker_type = BannerJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Banner"
    elif item.center_key == "j_joker":
        joker_type = FlatMultJoker
        expected_rarity = 1
        expected_base_cost = 2
        label = "Joker"
    elif item.center_key == "j_blue_joker":
        joker_type = BlueJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Blue Joker"
    elif item.center_key == "j_bull":
        joker_type = BullJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Bull"
    elif item.center_key == "j_clever":
        joker_type = CleverJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Clever Joker"
    elif item.center_key == "j_cloud_9":
        joker_type = Cloud9Joker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Cloud 9"
    elif item.center_key == "j_crazy":
        joker_type = CrazyJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Crazy Joker"
    elif item.center_key == "j_crafty":
        joker_type = CraftyJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Crafty Joker"
    elif item.center_key == "j_devious":
        joker_type = DeviousJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Devious Joker"
    elif item.center_key == "j_droll":
        joker_type = DrollJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Droll Joker"
    elif item.center_key == "j_drunkard":
        joker_type = DrunkardJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Drunkard"
    elif item.center_key == "j_even_steven":
        joker_type = EvenStevenJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Even Steven"
    elif item.center_key == "j_fibonacci":
        joker_type = FibonacciJoker
        expected_rarity = 2
        expected_base_cost = 8
        label = "Fibonacci"
    elif item.center_key == "j_gluttenous_joker":
        joker_type = GluttonousJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Gluttonous Joker"
    elif item.center_key == "j_golden":
        joker_type = GoldenJoker
        expected_rarity = 1
        expected_base_cost = 6
        label = "Golden Joker"
    elif item.center_key == "j_green_joker":
        joker_type = GreenJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Green Joker"
    elif item.center_key == "j_greedy_joker":
        joker_type = GreedyJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Greedy Joker"
    elif item.center_key == "j_half":
        joker_type = HalfJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Half Joker"
    elif item.center_key == "j_jolly":
        joker_type = JollyJoker
        expected_rarity = 1
        expected_base_cost = 3
        label = "Jolly Joker"
    elif item.center_key == "j_juggler":
        joker_type = JugglerJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Juggler"
    elif item.center_key == "j_lusty_joker":
        joker_type = LustyJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Lusty Joker"
    elif item.center_key == "j_mad":
        joker_type = MadJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Mad Joker"
    elif item.center_key == "j_mystic_summit":
        joker_type = MysticSummitJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Mystic Summit"
    elif item.center_key == "j_mime":
        joker_type = MimeJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Mime"
    elif item.center_key == "j_madness":
        joker_type = MadnessJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Madness"
    elif item.center_key == "j_dna":
        joker_type = DNAJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "DNA"
    elif item.center_key == "j_faceless":
        joker_type = FacelessJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Faceless Joker"
    elif item.center_key == "j_mail":
        if type(mail_rebate_rank) is not str or mail_rebate_rank not in MAIL_REBATE_RANKS:
            raise HeadlessTransitionError("generated Mail-In Rebate requires the exact round rank")
        joker_type = MailInRebateJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Mail-In Rebate"
    elif item.center_key == "j_midas_mask":
        joker_type = MidasMaskJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Midas Mask"
    elif item.center_key == "j_odd_todd":
        joker_type = OddToddJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Odd Todd"
    elif item.center_key == "j_photograph":
        joker_type = PhotographJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Photograph"
    elif item.center_key == "j_raised_fist":
        joker_type = RaisedFistJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Raised Fist"
    elif item.center_key == "j_rocket":
        joker_type = RocketJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Rocket"
    elif item.center_key == "j_runner":
        joker_type = RunnerJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Runner"
    elif item.center_key == "j_scholar":
        joker_type = ScholarJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Scholar"
    elif item.center_key == "j_hallucination":
        joker_type = HallucinationJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Hallucination"
    elif item.center_key == "j_campfire":
        joker_type = CampfireJoker
        expected_rarity = 3
        expected_base_cost = 9
        label = "Campfire"
    elif item.center_key == "j_ancient":
        if not isinstance(ancient_suit, str) or ancient_suit not in AncientJoker.SUITS:
            raise HeadlessTransitionError("generated Ancient Joker requires the exact round suit")
        joker_type = AncientJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Ancient Joker"
    elif item.center_key == "j_arrowhead":
        joker_type = ArrowheadJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Arrowhead"
    elif item.center_key == "j_astronomer":
        joker_type = AstronomerJoker
        expected_rarity = 2
        expected_base_cost = 8
        label = "Astronomer"
    elif item.center_key == "j_baron":
        joker_type = BaronJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Baron"
    elif item.center_key == "j_baseball":
        joker_type = BaseballCardJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Baseball Card"
    elif item.center_key == "j_blackboard":
        joker_type = BlackboardJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Blackboard"
    elif item.center_key == "j_bloodstone":
        joker_type = BloodstoneJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Bloodstone"
    elif item.center_key == "j_blueprint":
        joker_type = BlueprintJoker
        expected_rarity = 3
        expected_base_cost = 10
        label = "Blueprint"
    elif item.center_key == "j_bootstraps":
        joker_type = BootstrapsJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Bootstraps"
    elif item.center_key == "j_brainstorm":
        joker_type = BrainstormJoker
        expected_rarity = 3
        expected_base_cost = 10
        label = "Brainstorm"
    elif item.center_key == "j_burglar":
        joker_type = BurglarJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Burglar"
    elif item.center_key == "j_burnt":
        joker_type = BurntJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Burnt Joker"
    elif item.center_key == "j_business":
        joker_type = BusinessCardJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Business Card"
    elif item.center_key == "j_card_sharp":
        joker_type = CardSharpJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Card Sharp"
    elif item.center_key == "j_cartomancer":
        joker_type = CartomancerJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Cartomancer"
    elif item.center_key == "j_cavendish":
        joker_type = CavendishJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Cavendish"
    elif item.center_key == "j_ceremonial":
        joker_type = DaggerJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Ceremonial Dagger"
    elif item.center_key == "j_certificate":
        joker_type = CertificateJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Certificate"
    elif item.center_key == "j_chaos":
        joker_type = ChaosTheClownJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Chaos the Clown"
    elif item.center_key == "j_perkeo":
        joker_type = PerkeoJoker
        expected_rarity = 4
        expected_base_cost = 20
        label = "Perkeo"
    elif item.center_key == "j_chicot":
        joker_type = ChicotJoker
        expected_rarity = 4
        expected_base_cost = 20
        label = "Chicot"
    elif item.center_key == "j_credit_card":
        joker_type = CreditCardJoker
        expected_rarity = 1
        expected_base_cost = 1
        label = "Credit Card"
    elif item.center_key == "j_delayed_grat":
        joker_type = DelayedGratificationJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Delayed Gratification"
    elif item.center_key == "j_drivers_license":
        joker_type = DriversLicenseJoker
        expected_rarity = 3
        expected_base_cost = 7
        label = "Driver's License"
    elif item.center_key == "j_duo":
        joker_type = TheDuoJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "The Duo"
    elif item.center_key == "j_dusk":
        joker_type = DuskJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Dusk"
    elif item.center_key == "j_erosion":
        joker_type = ErosionJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Erosion"
    elif item.center_key == "j_family":
        joker_type = TheFamilyJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "The Family"
    elif item.center_key == "j_flower_pot":
        joker_type = FlowerPotJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Flower Pot"
    elif item.center_key == "j_fortune_teller":
        joker_type = FortuneTellerJoker
        expected_rarity = 1
        expected_base_cost = 6
        label = "Fortune Teller"
    elif item.center_key == "j_four_fingers":
        joker_type = FourFingersJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Four Fingers"
    elif item.center_key == "j_hack":
        joker_type = HackJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Hack"
    elif item.center_key == "j_hanging_chad":
        joker_type = HangingChadJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Hanging Chad"
    elif item.center_key == "j_hiker":
        joker_type = HikerJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Hiker"
    elif item.center_key == "j_hit_the_road":
        joker_type = HitTheRoadJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Hit the Road"
    elif item.center_key == "j_hologram":
        joker_type = HologramJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Hologram"
    elif item.center_key == "j_popcorn":
        joker_type = PopcornJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Popcorn"
    elif item.center_key == "j_ramen":
        joker_type = RamenJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Ramen"
    elif item.center_key == "j_red_card":
        joker_type = RedCardJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Red Card"
    elif item.center_key == "j_reserved_parking":
        joker_type = ReservedParkingJoker
        expected_rarity = 1
        expected_base_cost = 6
        label = "Reserved Parking"
    elif item.center_key == "j_ride_the_bus":
        joker_type = RideTheBusJoker
        expected_rarity = 1
        expected_base_cost = 6
        label = "Ride the Bus"
    elif item.center_key == "j_riff_raff":
        joker_type = RiffRaffJoker
        expected_rarity = 1
        expected_base_cost = 6
        label = "Riff-raff"
    elif item.center_key == "j_ring_master":
        joker_type = ShowmanJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Showman"
    elif item.center_key == "j_rough_gem":
        joker_type = RoughGemJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Rough Gem"
    elif item.center_key == "j_satellite":
        joker_type = SatelliteJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Satellite"
    elif item.center_key == "j_seeing_double":
        joker_type = SeeingDoubleJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Seeing Double"
    elif item.center_key == "j_selzer":
        joker_type = SeltzerJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Seltzer"
    elif item.center_key == "j_shoot_the_moon":
        joker_type = ShootTheMoonJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Shoot the Moon"
    elif item.center_key == "j_smeared":
        joker_type = SmearedJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Smeared Joker"
    elif item.center_key == "j_space":
        joker_type = SpaceJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Space Joker"
    elif item.center_key == "j_sock_and_buskin":
        joker_type = SockAndBuskinJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Sock and Buskin"
    elif item.center_key == "j_square":
        joker_type = SquareJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Square Joker"
    elif item.center_key == "j_steel_joker":
        joker_type = SteelJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Steel Joker"
    elif item.center_key == "j_stencil":
        joker_type = JokerStencil
        expected_rarity = 2
        expected_base_cost = 8
        label = "Joker Stencil"
    elif item.center_key == "j_stone":
        joker_type = StoneJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Stone Joker"
    elif item.center_key == "j_superposition":
        joker_type = SuperpositionJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Superposition"
    elif item.center_key == "j_stuntman":
        joker_type = StuntmanJoker
        expected_rarity = 3
        expected_base_cost = 7
        label = "Stuntman"
    elif item.center_key == "j_swashbuckler":
        joker_type = SwashbucklerJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Swashbuckler"
    elif item.center_key == "j_throwback":
        joker_type = ThrowbackJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Throwback"
    elif item.center_key == "j_ticket":
        joker_type = GoldenTicketJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Golden Ticket"
    elif item.center_key == "j_trading":
        joker_type = TradingCardJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Trading Card"
    elif item.center_key == "j_tribe":
        joker_type = TheTribeJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "The Tribe"
    elif item.center_key == "j_trio":
        joker_type = TheTrioJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "The Trio"
    elif item.center_key == "j_troubadour":
        joker_type = TroubadourJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Troubadour"
    elif item.center_key == "j_turtle_bean":
        joker_type = TurtleBeanJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Turtle Bean"
    elif item.center_key == "j_trousers":
        joker_type = SpareTrousersJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Spare Trousers"
    elif item.center_key == "j_todo_list":
        from games.balatro.hand import PokerHand

        if type(item.target_hand) is not str or item.target_hand not in PokerHand.__members__:
            raise HeadlessTransitionError("To Do List requires an observed target")
        joker_type = ToDoListJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "To Do List"
    elif item.center_key == "j_vagabond":
        joker_type = VagabondJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Vagabond"
    elif item.center_key == "j_wee":
        joker_type = WeeJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Wee Joker"
    elif item.center_key == "j_yorick":
        joker_type = YorickJoker
        expected_rarity = 4
        expected_base_cost = 20
        label = "Yorick"
    elif item.center_key == "j_ice_cream":
        joker_type = IceCreamJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Ice Cream"
    elif item.center_key == "j_idol":
        if not idol_target_is_exact(idol_target):
            raise HeadlessTransitionError("The Idol requires an exact round target")
        joker_type = TheIdolJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "The Idol"
    elif item.center_key == "j_invisible":
        joker_type = InvisibleJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Invisible Joker"
    elif item.center_key == "j_loyalty_card":
        joker_type = LoyaltyCardJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Loyalty Card"
    elif item.center_key == "j_marble":
        joker_type = MarbleJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Marble Joker"
    elif item.center_key == "j_matador":
        joker_type = MatadorJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Matador"
    elif item.center_key == "j_merry_andy":
        joker_type = MerryAndyJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Merry Andy"
    elif item.center_key == "j_misprint":
        joker_type = MisprintJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Misprint"
    elif item.center_key == "j_mr_bones":
        joker_type = MrBonesJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Mr. Bones"
    elif item.center_key == "j_obelisk":
        joker_type = ObeliskJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "Obelisk"
    elif item.center_key == "j_onyx_agate":
        joker_type = OnyxAgateJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Onyx Agate"
    elif item.center_key == "j_oops":
        joker_type = OopsAll6sJoker
        expected_rarity = 2
        expected_base_cost = 4
        label = "Oops! All 6s"
    elif item.center_key == "j_order":
        joker_type = TheOrderJoker
        expected_rarity = 3
        expected_base_cost = 8
        label = "The Order"
    elif item.center_key == "j_pareidolia":
        joker_type = PareidoliaJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Pareidolia"
    elif item.center_key == "j_luchador":
        joker_type = LuchadorJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Luchador"
    elif item.center_key == "j_lucky_cat":
        joker_type = LuckyCatJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Lucky Cat"
    elif item.center_key == "j_acrobat":
        joker_type = AcrobatJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Acrobat"
    elif item.center_key == "j_constellation":
        joker_type = ConstellationJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Constellation"
    elif item.center_key == "j_glass":
        joker_type = GlassJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Glass Joker"
    elif item.center_key == "j_caino":
        joker_type = CanioJoker
        expected_rarity = 4
        expected_base_cost = 20
        label = "Canio"
    elif item.center_key == "j_gros_michel":
        joker_type = GrosMichelJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Gros Michel"
    elif item.center_key == "j_flash":
        joker_type = FlashCardJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "Flash Card"
    elif item.center_key == "j_8_ball":
        joker_type = EightBallJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "8 Ball"
    elif item.center_key == "j_seance":
        joker_type = SeanceJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Seance"
    elif item.center_key == "j_scary_face":
        joker_type = ScaryFaceJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Scary Face"
    elif item.center_key == "j_shortcut":
        joker_type = ShortcutJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Shortcut"
    elif item.center_key == "j_splash":
        joker_type = SplashJoker
        expected_rarity = 1
        expected_base_cost = 3
        label = "Splash"
    elif item.center_key == "j_sixth_sense":
        joker_type = SixthSenseJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Sixth Sense"
    elif item.center_key == "j_gift":
        joker_type = GiftCardJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Gift Card"
    elif item.center_key == "j_egg":
        joker_type = EggJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Egg"
    elif item.center_key == "j_diet_cola":
        joker_type = DietColaJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Diet Cola"
    elif item.center_key == "j_sly":
        joker_type = SlyJoker
        expected_rarity = 1
        expected_base_cost = 3
        label = "Sly Joker"
    elif item.center_key == "j_smiley":
        joker_type = SmileyFaceJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Smiley Face"
    elif item.center_key == "j_castle":
        if not isinstance(castle_suit, str) or castle_suit not in CASTLE_SUITS:
            raise HeadlessTransitionError("generated Castle requires the exact round suit")
        joker_type = CastleJoker
        expected_rarity = 2
        expected_base_cost = 6
        label = "Castle"
    elif item.center_key == "j_supernova":
        joker_type = SupernovaJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Supernova"
    elif item.center_key == "j_to_the_moon":
        joker_type = ToTheMoonJoker
        expected_rarity = 2
        expected_base_cost = 5
        label = "To the Moon"
    elif item.center_key == "j_vampire":
        joker_type = VampireJoker
        expected_rarity = 2
        expected_base_cost = 7
        label = "Vampire"
    elif item.center_key == "j_walkie_talkie":
        joker_type = WalkieTalkieJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Walkie Talkie"
    elif item.center_key == "j_triboulet":
        joker_type = TribouletJoker
        expected_rarity = 4
        expected_base_cost = 20
        label = "Triboulet"
    elif item.center_key == "j_wily":
        joker_type = WilyJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Wily Joker"
    elif item.center_key == "j_wrathful_joker":
        joker_type = WrathfulJoker
        expected_rarity = 1
        expected_base_cost = 5
        label = "Wrathful Joker"
    elif item.center_key == "j_zany":
        joker_type = ZanyJoker
        expected_rarity = 1
        expected_base_cost = 4
        label = "Zany Joker"
    else:
        raise HeadlessTransitionError("generated Joker center is not materializable")
    if item.target_hand is not None and joker_type is not ToDoListJoker:
        raise HeadlessTransitionError("unexpected Joker target")
    if type(item.rarity) is not int or item.rarity != expected_rarity:
        raise HeadlessTransitionError("generated Joker rarity must be exact")
    if type(item.base_cost) is not int or item.base_cost != expected_base_cost:
        raise HeadlessTransitionError("generated Joker base cost must be exact")
    if not joker_edition_lifecycle_is_exact(joker_type, item.edition, center_key=item.center_key):
        raise HeadlessTransitionError("generated Joker edition is not materializable")
    original_price = item.coupon_original_price
    if original_price is None:
        original_price = item.price
    elif item.price != 0:
        raise HeadlessTransitionError("couponed Joker must have a zero purchase price")
    if type(item.price) is not int or type(original_price) is not int or original_price < 1:
        raise HeadlessTransitionError("generated Joker price must be exact")
    if not isinstance(item.discovered, bool):
        raise HeadlessTransitionError("generated Joker discovery state must be exact")

    if joker_type is CastleJoker:
        joker = CastleJoker(castle_suit)
    elif joker_type is TheIdolJoker:
        joker = TheIdolJoker(*idol_target)
    elif joker_type is ToDoListJoker:
        joker = ToDoListJoker(item.target_hand)
    elif joker_type is MailInRebateJoker:
        joker = MailInRebateJoker(mail_rebate_rank)
    else:
        joker = joker_type()
    if type(joker) is AncientJoker:
        joker.suit = ancient_suit
    if type(joker) is EggJoker:
        joker.sell_value = 0
    joker.center = item.center_key
    joker.label = label
    joker.rarity = item.rarity
    joker.edition = item.edition
    joker.base_cost = item.base_cost
    joker.cost = original_price
    joker.sell_cost = vanilla_card_sell_cost(original_price)
    # Vanilla ``Card:add_to_deck`` discovers the center as part of acquisition.
    joker.discovered = True
    joker.eternal = False
    return joker


def materialize_shop_joker_descriptor(
    descriptor: OrdinaryShopJokerDescriptor,
) -> tuple[HeadlessRunState, GeneratedShopJokerItem]:
    """Materialize exact public metadata without constructing a gameplay Joker.

    The returned run is the descriptor's post-generation snapshot.  It is copied
    so later inventory insertion cannot mutate the descriptor's retained replay
    state.  This function intentionally does not append the item to ``shop_jokers``
    and does not make BUY_JOKER legal.
    """
    if not isinstance(descriptor, OrdinaryShopJokerDescriptor):
        raise TypeError("descriptor must be OrdinaryShopJokerDescriptor")

    center_key = descriptor.center_key
    if not isinstance(center_key, str) or not center_key:
        raise HeadlessTransitionError("generated Joker center key must be nonempty")
    if type(descriptor.rarity) is not int or descriptor.rarity not in (1, 2, 3):
        raise HeadlessTransitionError("generated Joker rarity must be exact 1, 2, or 3")
    if type(descriptor.base_cost) is not int or descriptor.base_cost < 0:
        raise HeadlessTransitionError("generated Joker base cost must be a nonnegative exact integer")

    price = price_base_shop_joker_descriptor(descriptor)
    item = GeneratedShopJokerItem(
        center_key=center_key,
        rarity=descriptor.rarity,
        base_cost=descriptor.base_cost,
        edition=descriptor.edition,
        price=price,
        target_hand=descriptor.target_hand,
        discovered=descriptor.run.generated_center_discovered(center_key),
    )
    return descriptor.run.copy(), item


def insert_generated_shop_joker_item(
    run: HeadlessRunState,
    item: GeneratedShopJokerItem,
) -> HeadlessRunState:
    """Insert one exact generated Joker card into the public main-shop area.

    The canonical state stores main-shop Jokers and consumables in category-specific
    lists, so shared main-shop capacity is enforced across their sum. Voucher-derived
    capacity is owned by ``voucher_capabilities`` rather than duplicated here. This
    operation owns placement only; it intentionally does not convert the metadata
    item into a gameplay Joker and therefore does not widen BUY_JOKER legality.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if not isinstance(item, GeneratedShopJokerItem):
        raise TypeError("item must be GeneratedShopJokerItem")
    state = run.public
    if state.phase != "SHOP" or not state.shop_active:
        raise HeadlessTransitionError("generated shop insertion requires active SHOP")
    capacity = expected_main_shop_slots_for_vouchers(state)
    if capacity is None:
        raise HeadlessTransitionError("main shop capacity is not exact")
    occupied = len(state.shop_jokers) + len(state.shop_consumables) + len(state.shop_playing_cards)
    if occupied >= capacity:
        raise HeadlessTransitionError("main shop inventory is already full")

    next_run = run.copy()
    next_run.public.shop_jokers.append(item)
    return next_run
