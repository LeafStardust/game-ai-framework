"""First exact R1 headless transition slice.

This module owns environment-private run state that is required for deterministic
simulation but is not part of the canonical public observation.  The initial
transition engine deliberately covers only deterministic shop operations whose
outcomes do not require unowned RNG or acquisition side effects.  Joker and
Voucher acquisition are enabled only for explicitly audited identities; unknown
or lifecycle-incomplete purchases remain unavailable.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from games.balatro.env.boss_selection import BossSelectionState
    from games.balatro.env.tag_selection import TagProfileState

from games.balatro.card import BalatroCard
from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_progression import BlindProgressionState
from games.balatro.env.card_order import (
    derive_playing_card_order,
    has_bounded_base_copy_order,
    playing_card_order_matches,
    surviving_base_identities,
)
from games.balatro.env.joker_order import JokerOrderError, JokerOrderState
from games.balatro.env.rng import BalatroRNG
from games.balatro.env.voucher_capabilities import (
    EXACT_ANTE_VOUCHER_KEYS,
    EXACT_DISCOUNT_VOUCHER_KEYS,
    EXACT_EDITION_RATE_VOUCHER_KEYS,
    EXACT_INTEREST_CAP_VOUCHER_KEYS,
    EXACT_REROLL_COST_VOUCHER_KEYS,
    EXACT_SHOP_SIZE_VOUCHER_KEYS,
    EXACT_SHOP_TYPE_RATE_VOUCHER_KEYS,
)
from games.balatro.jokers.abstract_joker import AbstractJoker
from games.balatro.jokers.ancient_joker import AncientJoker
from games.balatro.jokers.arrowhead import ArrowheadJoker
from games.balatro.jokers.acrobat import AcrobatJoker
from games.balatro.jokers.arrowhead import ArrowheadJoker
from games.balatro.jokers.banner import BannerJoker
from games.balatro.jokers.credit_card import CreditCardJoker
from games.balatro.jokers.chaos_the_clown import ChaosTheClownJoker
from games.balatro.jokers.baron import BaronJoker
from games.balatro.jokers.blackboard import BlackboardJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.bootstraps import BootstrapsJoker
from games.balatro.jokers.bull import BullJoker
from games.balatro.jokers.castle import CASTLE_SUITS
from games.balatro.jokers.clever_joker import CleverJoker
from games.balatro.jokers.crafty_joker import CraftyJoker
from games.balatro.jokers.crazy_joker import CrazyJoker
from games.balatro.jokers.devious_joker import DeviousJoker
from games.balatro.jokers.drivers_license import DriversLicenseJoker
from games.balatro.jokers.droll_joker import DrollJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.dusk import DuskJoker
from games.balatro.jokers.erosion import ErosionJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.flower_pot import FlowerPotJoker
from games.balatro.jokers.four_fingers import FourFingersJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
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
from games.balatro.jokers.space_joker import SpaceJoker
from games.balatro.jokers.square_joker import SquareJoker
from games.balatro.jokers.superposition import SuperpositionJoker
from games.balatro.jokers.swashbuckler import SwashbucklerJoker
from games.balatro.jokers.throwback import ThrowbackJoker
from games.balatro.jokers.golden_ticket import GoldenTicketJoker
from games.balatro.jokers.trading_card import TradingCardJoker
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
from games.balatro.jokers.misprint import MisprintJoker
from games.balatro.jokers.mr_bones import MrBonesJoker
from games.balatro.jokers.obelisk import ObeliskJoker
from games.balatro.jokers.oops_all_6s import OopsAll6sJoker
from games.balatro.jokers.luchador import LuchadorJoker
from games.balatro.jokers.lucky_cat import LuckyCatJoker
from games.balatro.jokers.hack import HackJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.hanging_chad import HangingChadJoker
from games.balatro.jokers.joker_stencil import JokerStencil
from games.balatro.jokers.jolly_joker import JollyJoker
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.mad_joker import MadJoker
from games.balatro.jokers.mail_in_rebate import MAIL_REBATE_RANKS
from games.balatro.jokers.merry_andy import MerryAndyJoker
from games.balatro.jokers.mime import MimeJoker
from games.balatro.jokers.mystic_summit import MysticSummitJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.onyx_agate import OnyxAgateJoker
from games.balatro.jokers.pareidolia import PareidoliaJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.seeing_double import SeeingDoubleJoker
from games.balatro.jokers.shoot_the_moon import ShootTheMoonJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.jokers.sly_joker import SlyJoker
from games.balatro.jokers.smeared_joker import SmearedJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.sock_and_buskin import SockAndBuskinJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.steel_joker import SteelJoker
from games.balatro.jokers.stone_joker import StoneJoker
from games.balatro.jokers.turtle_bean import TurtleBeanJoker
from games.balatro.jokers.spare_trousers import SpareTrousersJoker
from games.balatro.jokers.stuntman import StuntmanJoker
from games.balatro.jokers.the_duo import TheDuoJoker
from games.balatro.jokers.the_family import TheFamilyJoker
from games.balatro.jokers.the_order import TheOrderJoker
from games.balatro.jokers.the_tribe import TheTribeJoker
from games.balatro.jokers.the_trio import TheTrioJoker
from games.balatro.jokers.triboulet import TribouletJoker
from games.balatro.jokers.troubadour import TroubadourJoker
from games.balatro.jokers.walkie_talkie import WalkieTalkieJoker
from games.balatro.jokers.wily_joker import WilyJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.zany_joker import ZanyJoker
from games.balatro.state import BalatroState


def can_afford_shop_price(state: BalatroState, price: int, *, voucher: bool = False) -> bool:
    """Evaluate the spending limit against the inventory before this purchase."""
    if type(price) is not int or price < 0 or type(state.money) is not int:
        return False
    available = state.money
    for joker in state.jokers:
        if isinstance(joker, CreditCardJoker):
            if (
                type(joker) is not CreditCardJoker or getattr(joker, "center", None) != "j_credit_card"
                or type(joker.debuffed) is not bool
            ):
                return False
            if not joker.debuffed:
                available += CreditCardJoker.ALLOWANCE
    # Vanilla can_buy, can_open and can_reroll waive the funds test at zero.
    # can_redeem still compares the voucher price against available funds.
    return (price == 0 and not voucher) or price <= available


_EXACT_R1_JOKER_ACQUISITION_TYPES = (
    FlatMultJoker,
    AbstractJoker,
    ArrowheadJoker,
    AcrobatJoker,
    BannerJoker,
    BaronJoker,
    BlackboardJoker,
    BlueJoker,
    EvenStevenJoker,
    FibonacciJoker,
    HalfJoker,
    MysticSummitJoker,
    OddToddJoker,
    PhotographJoker,
    RaisedFistJoker,
    ScholarJoker,
    SmileyFaceJoker,
    WalkieTalkieJoker,
    JugglerJoker,
    FourFingersJoker,
    PareidoliaJoker,
    ShortcutJoker,
    SmearedJoker,
    SplashJoker,
    JollyJoker,
    SlyJoker,
    ZanyJoker,
    WilyJoker,
    TheDuoJoker,
    CrazyJoker,
    DeviousJoker,
    DrollJoker,
    CraftyJoker,
    MadJoker,
    CleverJoker,
    TheTrioJoker,
    TheFamilyJoker,
    TheOrderJoker,
    TheTribeJoker,
    GreedyJoker,
    LustyJoker,
    WrathfulJoker,
    GluttonousJoker,
    ScaryFaceJoker,
    ArrowheadJoker,
    OnyxAgateJoker,
    FlowerPotJoker,
    SeeingDoubleJoker,
    JokerStencil,
    ShootTheMoonJoker,
    TribouletJoker,
    BullJoker,
    BootstrapsJoker,
    DuskJoker,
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
    SpaceJoker,
    SquareJoker,
    SuperpositionJoker,
    SwashbucklerJoker,
    ThrowbackJoker,
    GoldenTicketJoker,
    TradingCardJoker,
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
    MisprintJoker,
    MrBonesJoker,
    ObeliskJoker,
    OopsAll6sJoker,
    LuchadorJoker,
    LuckyCatJoker,
    HackJoker,
    HangingChadJoker,
    MimeJoker,
    SockAndBuskinJoker,
)

_OWNED_DECK_SCORING_TYPES = (
    DriversLicenseJoker,
    ErosionJoker,
    SteelJoker,
    StoneJoker,
)

_EXACT_RESOURCE_VOUCHER_KEYS = frozenset(
    {
        "v_crystal_ball",
        "v_grabber",
        "v_nacho_tong",
        "v_wasteful",
        "v_recyclomancy",
        "v_antimatter",
        "v_paint_brush",
        "v_palette",
    }
)

_HAND_ALLOWANCE_VOUCHER_KEYS = frozenset({"v_grabber", "v_nacho_tong"})
_DISCARD_ALLOWANCE_VOUCHER_KEYS = frozenset({"v_wasteful", "v_recyclomancy"})


class HeadlessTransitionError(ValueError):
    """Raised when a requested headless transition is not exact/legal."""


@dataclass
class HeadlessRunState:
    """Exact environment-owned state around the canonical public observation.

    ``public`` remains the single source of truth for information visible to the
    policy.  The other fields are simulator-owned state needed to make future
    transitions deterministic and replayable without leaking hidden information
    into observations.
    """

    public: BalatroState
    seed: str | int
    rng_state: BalatroRNG | dict[str, Any] | None = None
    playing_card_order: list[BalatroCard] | None = None
    joker_order_state: JokerOrderState | None = None
    blind_progression_state: BlindProgressionState | None = None
    boss_selection_state: BossSelectionState | None = None
    tag_profile_state: TagProfileState | None = None
    draw_pile: list[BalatroCard] = field(default_factory=list)
    discard_pile: list[BalatroCard] = field(default_factory=list)
    played_pile: list[BalatroCard] = field(default_factory=list)
    round_bonus_hands: int = 0
    round_bonus_discards: int = 0
    boss_hands_sub: int | None = None
    boss_discards_sub: int | None = None
    boss_hand_size_sub: int | None = None
    base_reroll_cost: int = 5
    d6_reroll_count: int | None = None
    reroll_cost: int = 5
    skips: int = 0
    hands_played: int | None = None
    unused_discards: int | None = None
    tags: list[str] = field(default_factory=list)
    pack_choices: list[Any] = field(default_factory=list)
    pack_return_phase: str | None = None
    pack_choices_remaining: int = 0
    arcana_target_selection: tuple[int, ...] | None = None
    # Held inventory index, target count, and committed hand indices so far.
    held_arcana_target_selection: tuple[int, ...] | None = None
    consumable_usage_observed: bool = False
    consumable_usage_counts: dict[str, int] = field(default_factory=dict)
    consumable_usage_totals: dict[str, int] = field(default_factory=dict)
    generation_discovery: dict[str, bool] | None = None
    # Observed unkeyed outcomes for the currently offered Tag, in opening order.
    tag_pack_variants: tuple[tuple[str, int], ...] = ()
    orbital_choices: tuple[tuple[int, str, str, str], ...] | None = None
    joker_hand_order: tuple[str, ...] | None = None
    castle_suit: str | None = None
    idol_target: tuple[str, str] | None = None
    mail_rebate_rank: str | None = None
    # Historical reset snapshots predate the Red Deck bonus correction.
    initial_discard_allowance: int | None = None
    saved_by_mr_bones: bool = False
    opening_draw_capacity: int | None = None
    pillar_debuff_snapshot: tuple[tuple[bool, ...], tuple[bool, ...]] | None = None
    removed_original_cards: tuple[tuple[str, str], ...] = ()
    original_card_changes: tuple[tuple[tuple[str, str], tuple[str, str]], ...] = ()
    # None is an older or isolated state without selection history. An empty
    # tuple records redemption. A singleton retains the ordinary center.
    round_voucher: tuple[str, ...] | None = None
    profile_unlocks_enabled: bool | None = None
    playing_cards_bought: int | None = None
    blank_redeems: int | None = None
    gros_michel_extinct: bool = False
    staged_shop_jokers: tuple[Any, ...] = ()
    # Private physical references. None means the round's history is unknown.
    wheel_flipped: list[BalatroCard] | None = None
    ancient_suit: str | None = None
    # None means no Chaos is owned. Zero means its free reroll was spent.
    chaos_rerolls: int | None = None

    def reset_shop_rerolls(self) -> None:
        self.d6_reroll_count = None
        self.reroll_cost = self.base_reroll_cost
        count = sum(type(joker) is ChaosTheClownJoker for joker in self.public.jokers)
        self.chaos_rerolls = count or None

    def require_tarot_count(self) -> int:
        from games.balatro.env.consumable_centers import VANILLA_TAROT_CENTER_ORDER

        count = self.consumable_usage_totals.get("tarot", 0)
        uses = [self.consumable_usage_counts.get(key, 0) for key in VANILLA_TAROT_CENTER_ORDER]
        if (
            self.consumable_usage_observed is not True or type(count) is not int
            or any(type(value) is not int or value < 0 for value in uses)
            or count != sum(uses)
        ):
            raise HeadlessTransitionError("Fortune Teller requires exact Tarot usage")
        return count

    def require_used_planets(self) -> frozenset[str]:
        from games.balatro.planets import PLANET_BY_CENTER

        total = self.consumable_usage_totals.get("planet", 0)
        uses = {key: self.consumable_usage_counts.get(key, 0) for key in PLANET_BY_CENTER}
        if (
            self.consumable_usage_observed is not True or type(total) is not int
            or any(type(value) is not int or value < 0 for value in uses.values())
            or total != sum(uses.values())
        ):
            raise HeadlessTransitionError("Satellite requires exact Planet usage")
        return frozenset(key for key, count in uses.items() if count)

    def initialize_usage_growth(self, joker) -> None:
        if type(joker) is ThrowbackJoker:
            joker.x_mult = 1.0 + self.skips * 0.25
        if type(joker) is FortuneTellerJoker:
            joker.mult = self.require_tarot_count()
        elif type(joker) is SatelliteJoker:
            joker.dollars = len(self.require_used_planets())

    def validate_usage_growth(self) -> None:
        for joker in self.public.jokers:
            if type(joker) is ThrowbackJoker and joker.x_mult != 1.0 + self.skips * 0.25:
                raise HeadlessTransitionError("Throwback disagrees with skipped Blinds")
            if type(joker) is SatelliteJoker and joker.dollars != len(self.require_used_planets()):
                raise HeadlessTransitionError("Satellite disagrees with Planet usage")
            if type(joker) is FortuneTellerJoker and joker.mult != self.require_tarot_count():
                raise HeadlessTransitionError("Fortune Teller disagrees with Tarot usage")

    def validate_chaos_rerolls(self) -> None:
        count = sum(type(joker) is ChaosTheClownJoker for joker in self.public.jokers)
        if count == 0 and self.chaos_rerolls is None:
            return
        if not count or type(self.chaos_rerolls) is not int or not 0 <= self.chaos_rerolls <= count:
            raise HeadlessTransitionError("invalid Chaos free-reroll count")

    @property
    def current_reroll_cost(self) -> int:
        """Keep the scheduled paid price while Chaos temporarily masks it."""
        self.validate_chaos_rerolls()
        return 0 if self.chaos_rerolls else self.reroll_cost

    def __post_init__(self) -> None:
        if self.round_voucher is not None:
            from games.balatro.env.shop_voucher_generation import validate_round_voucher
            validate_round_voucher(self)
        if self.profile_unlocks_enabled is not None and type(self.profile_unlocks_enabled) is not bool:
            raise ValueError("profile unlock mode must be explicit")
        if self.playing_cards_bought is not None and (
            type(self.playing_cards_bought) is not int or self.playing_cards_bought < 0
        ):
            raise ValueError("invalid playing-card purchase history")
        if self.blank_redeems is not None and (type(self.blank_redeems) is not int or self.blank_redeems < 0):
            raise ValueError("Blank usage must be an exact nonnegative count")
        if type(self.gros_michel_extinct) is not bool:
            raise ValueError("Gros Michel extinction flag must be boolean")
        snapshot = self.pillar_debuff_snapshot
        if snapshot is not None and (
            self.public.boss_name != "The Pillar"
            or type(snapshot) is not tuple
            or len(snapshot) != 2
            or any(type(group) is not tuple or any(type(flag) is not bool for flag in group)
                   for group in snapshot)
        ):
            raise HeadlessTransitionError("invalid retained Pillar debuff snapshot")
        if self.idol_target is not None and not idol_target_is_exact(self.idol_target):
            raise HeadlessTransitionError("invalid retained Idol target")
        from games.balatro.env.to_do_list_round import validate_offers

        validate_offers(self)
        if self.mail_rebate_rank is not None and (
            type(self.mail_rebate_rank) is not str or self.mail_rebate_rank not in MAIL_REBATE_RANKS
        ):
            raise HeadlessTransitionError("invalid retained Mail-In Rebate rank")
        if self.ancient_suit is not None and (
            not isinstance(self.ancient_suit, str) or self.ancient_suit not in AncientJoker.SUITS
        ):
            raise HeadlessTransitionError("invalid retained Ancient Joker suit")
        if self.castle_suit is not None and (
            not isinstance(self.castle_suit, str) or self.castle_suit not in CASTLE_SUITS
        ):
            raise HeadlessTransitionError("invalid retained Castle suit")
        if str(self.public.deck_name).upper() != "RED":
            raise HeadlessTransitionError("R1 headless state currently supports Red Deck only")
        if str(self.public.stake_name).upper() != "WHITE":
            raise HeadlessTransitionError("R1 headless state currently supports White Stake only")
        if isinstance(self.seed, bool) or not isinstance(self.seed, (str, int)):
            raise HeadlessTransitionError("seed must be a string or exact integer")

        if self.rng_state is None:
            self.rng_state = BalatroRNG(self.seed)
        elif isinstance(self.rng_state, dict):
            try:
                self.rng_state = BalatroRNG.from_snapshot(self.rng_state)
            except (TypeError, ValueError) as exc:
                raise HeadlessTransitionError("invalid Balatro RNG snapshot") from exc
        elif not isinstance(self.rng_state, BalatroRNG):
            raise HeadlessTransitionError(
                "rng_state must be BalatroRNG, an exact RNG snapshot, or None"
            )
        if self.rng_state.seed != str(self.seed):
            raise HeadlessTransitionError("rng_state seed does not match headless run seed")

        self._require_int("money", self.public.money)
        self._require_nonnegative_int("hand_size", self.public.hand_size)
        self.has_valid_round_save()
        if self.opening_draw_capacity is not None and (
            type(self.opening_draw_capacity) is not int
            or self.public.phase != "DRAW_TO_HAND"
            or self.opening_draw_capacity <= self.public.hand_size
        ):
            raise HeadlessTransitionError("invalid queued opening-draw capacity")
        self._require_nonnegative_int("hands_remaining", self.public.hands_remaining)
        if not isinstance(self.public.round_reset_hands_observed, bool):
            raise HeadlessTransitionError("round_reset_hands_observed must be a boolean")
        if self.public.round_reset_hands_observed:
            self._require_nonnegative_int("round_reset_hands", self.public.round_reset_hands)
        self._require_nonnegative_int("discards_remaining", self.public.discards_remaining)
        self._require_nonnegative_int("joker_slots", self.public.joker_slots)
        self._require_nonnegative_int("consumable_slots", self.public.consumable_slots)
        if not isinstance(self.public.round_reset_discards_observed, bool):
            raise HeadlessTransitionError("round_reset_discards_observed must be a boolean")
        if self.initial_discard_allowance is not None and (
            type(self.initial_discard_allowance) is not int or self.initial_discard_allowance not in (3, 4)
        ):
            raise HeadlessTransitionError("invalid initial discard allowance")
        if self.public.round_reset_discards_observed:
            self._require_nonnegative_int("round_reset_discards", self.public.round_reset_discards)
        if not isinstance(self.public.vouchers, list):
            raise HeadlessTransitionError("vouchers must be a list")
        if any(not isinstance(key, str) or not key for key in self.public.vouchers):
            raise HeadlessTransitionError("vouchers must contain non-empty center keys")
        if len(self.public.vouchers) != len(set(self.public.vouchers)):
            raise HeadlessTransitionError("vouchers must not contain duplicate center keys")
        self._require_int("round_bonus_hands", self.round_bonus_hands)
        self._require_int("round_bonus_discards", self.round_bonus_discards)

        if self.blind_progression_state is not None and not isinstance(
            self.blind_progression_state, BlindProgressionState
        ):
            raise HeadlessTransitionError(
                "blind_progression_state must be BlindProgressionState or None"
            )
        if self.boss_selection_state is not None:
            from games.balatro.env.boss_selection import (
                BOSS_KEY_BY_NAME,
                BossSelectionState,
            )

            if not isinstance(self.boss_selection_state, BossSelectionState):
                raise HeadlessTransitionError(
                    "boss_selection_state must be BossSelectionState or None"
                )
            if self.blind_progression_state is None:
                raise HeadlessTransitionError(
                    "Boss selection authority requires retained blind progression"
                )
            boss_name = self.blind_progression_state.boss_name
            boss_key = BOSS_KEY_BY_NAME.get(boss_name)
            if boss_key is None or self.boss_selection_state.usage_counts[boss_key] < 1:
                raise HeadlessTransitionError(
                    "retained Boss identity disagrees with Boss selection authority"
                )
            if self.public.boss_name is not None and self.public.boss_name != boss_name:
                public_boss_key = BOSS_KEY_BY_NAME.get(self.public.boss_name)
                post_boss_shop = (
                    self.public.phase == "SHOP"
                    and self.public.shop_active
                    and getattr(
                        getattr(getattr(self.public, "blind", None), "type", None),
                        "value",
                        None,
                    ) == "BOSS"
                    and self.blind_progression_state.blind_on_deck == "Small"
                    and self.blind_progression_state.small_status == "Upcoming"
                    and self.blind_progression_state.big_status == "Upcoming"
                    and self.blind_progression_state.boss_status == "Upcoming"
                    and public_boss_key is not None
                    and self.boss_selection_state.usage_counts[public_boss_key] >= 1
                )
                if not post_boss_shop:
                    raise HeadlessTransitionError(
                        "public Boss identity disagrees with retained selection authority"
                    )
        if self.tag_profile_state is not None:
            from games.balatro.env.tag_selection import TagProfileState

            if not isinstance(self.tag_profile_state, TagProfileState):
                raise HeadlessTransitionError(
                    "tag_profile_state must be TagProfileState or None"
                )
            if self.generation_discovery is not None:
                retained_discovered = {
                    key for key, discovered in self.generation_discovery.items()
                    if discovered
                }
                represented_discovered = (
                    self.tag_profile_state.discovered_center_keys
                    & self.generation_discovery.keys()
                )
                if represented_discovered != retained_discovered:
                    raise HeadlessTransitionError(
                        "Tag profile disagrees with retained generation discovery"
                    )

        if self.boss_hands_sub is not None:
            self._require_int("boss_hands_sub", self.boss_hands_sub)
            if self.public.boss_name != "The Needle":
                raise HeadlessTransitionError("boss_hands_sub is only valid for The Needle")
        if self.boss_discards_sub is not None:
            self._require_nonnegative_int("boss_discards_sub", self.boss_discards_sub)
            if self.public.boss_name != "The Water":
                raise HeadlessTransitionError("boss_discards_sub is only valid for The Water")
        if self.boss_hand_size_sub is not None:
            self._require_nonnegative_int("boss_hand_size_sub", self.boss_hand_size_sub)
            if self.public.boss_name != "The Manacle":
                raise HeadlessTransitionError("boss_hand_size_sub is only valid for The Manacle")
        if sum(
            value is not None
            for value in (self.boss_hands_sub, self.boss_discards_sub, self.boss_hand_size_sub)
        ) > 1:
            raise HeadlessTransitionError(
                "only one reversible boss resource adjustment may be active"
            )

        if self.public.owned_deck is not None:
            if not isinstance(self.public.owned_deck, list):
                raise HeadlessTransitionError("owned_deck must be a list or None")
            if any(not isinstance(card, BalatroCard) for card in self.public.owned_deck):
                raise HeadlessTransitionError("owned_deck must contain only BalatroCard values")

        if self.playing_card_order is None:
            self.playing_card_order = derive_playing_card_order(self.public)
        else:
            if not isinstance(self.playing_card_order, list):
                raise HeadlessTransitionError("playing_card_order must be a list or None")
            if any(not isinstance(card, BalatroCard) for card in self.playing_card_order):
                raise HeadlessTransitionError(
                    "playing_card_order must contain only BalatroCard values"
                )
            if not playing_card_order_matches(self.playing_card_order, self.public):
                raise HeadlessTransitionError(
                    "playing_card_order must reference the authoritative owned cards exactly"
                )

        if self.removed_original_cards != () or self.original_card_changes != ():
            self.require_playing_card_order()

        if self.joker_order_state is None:
            self.joker_order_state = JokerOrderState.from_public(self.public.jokers)
        else:
            if not isinstance(self.joker_order_state, JokerOrderState):
                raise HeadlessTransitionError("joker_order_state must be JokerOrderState or None")
            try:
                self.joker_order_state.validate_against(self.public.jokers)
            except JokerOrderError as exc:
                raise HeadlessTransitionError("invalid retained Joker order state") from exc

        for zone_name in ("draw_pile", "discard_pile", "played_pile"):
            zone = getattr(self, zone_name)
            if not isinstance(zone, list):
                raise HeadlessTransitionError(f"{zone_name} must be a list")
            if any(not isinstance(card, BalatroCard) for card in zone):
                raise HeadlessTransitionError(
                    f"{zone_name} must contain only BalatroCard values"
                )
        if not isinstance(self.tags, list):
            raise HeadlessTransitionError("tags must be a list")
        if any(not isinstance(tag, str) for tag in self.tags):
            raise HeadlessTransitionError("tags must contain only strings")
        if not isinstance(self.pack_choices, list):
            raise HeadlessTransitionError("pack_choices must be a list")
        if self.pack_return_phase not in {None, "SHOP", "BLIND_SELECT"}:
            raise HeadlessTransitionError(
                "pack_return_phase must be SHOP, BLIND_SELECT, or None"
            )
        self._require_nonnegative_int("pack_choices_remaining", self.pack_choices_remaining)
        if not isinstance(self.consumable_usage_observed, bool):
            raise HeadlessTransitionError("consumable_usage_observed must be boolean")
        for name, values in (
            ("consumable_usage_counts", self.consumable_usage_counts),
            ("consumable_usage_totals", self.consumable_usage_totals),
        ):
            if not isinstance(values, dict):
                raise HeadlessTransitionError(f"{name} must be a dictionary")
            if any(not isinstance(key, str) or type(value) is not int or value < 0 for key, value in values.items()):
                raise HeadlessTransitionError(f"{name} must map strings to nonnegative integers")
        if self.generation_discovery is not None:
            if not isinstance(self.generation_discovery, dict) or any(
                not isinstance(key, str)
                or not key
                or not isinstance(discovered, bool)
                for key, discovered in self.generation_discovery.items()
            ):
                raise HeadlessTransitionError(
                    "generation_discovery must map nonempty center keys to booleans"
                )
            for field_name in (
                "shop_jokers",
                "shop_consumables",
                "shop_vouchers",
                "shop_boosters",
            ):
                for item in getattr(self.public, field_name):
                    center_key = getattr(item, "center_key", None)
                    discovered = getattr(item, "discovered", None)
                    if center_key not in self.generation_discovery or (
                        discovered is not self.generation_discovery[center_key]
                    ):
                        raise HeadlessTransitionError(
                            "generated shop item disagrees with discovery authority"
                        )
        self._require_nonnegative_int("base_reroll_cost", self.base_reroll_cost)
        if self.d6_reroll_count is not None:
            self._require_nonnegative_int("d6_reroll_count", self.d6_reroll_count)
        self._require_nonnegative_int("reroll_cost", self.reroll_cost)
        self._require_nonnegative_int("skips", self.skips)
        if self.hands_played is not None:
            self._require_nonnegative_int("hands_played", self.hands_played)
        if self.unused_discards is not None:
            self._require_nonnegative_int("unused_discards", self.unused_discards)

    @staticmethod
    def _require_int(name: str, value: Any) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise HeadlessTransitionError(f"{name} must be an exact integer")

    @classmethod
    def _require_nonnegative_int(cls, name: str, value: Any) -> None:
        cls._require_int(name, value)
        if value < 0:
            raise HeadlessTransitionError(f"{name} cannot be negative")

    @property
    def rng(self) -> BalatroRNG:
        if not isinstance(self.rng_state, BalatroRNG):
            raise HeadlessTransitionError("headless RNG owner is unavailable")
        return self.rng_state

    def rng_snapshot(self) -> dict[str, Any]:
        return self.rng.snapshot()

    def has_exhausted_round(self) -> bool:
        from games.balatro.env.round_zones import has_exhausted_cards

        hands = self.public.hands_remaining
        return type(hands) is int and (hands == 0 or (hands > 0 and has_exhausted_cards(self)))

    def has_valid_round_save(self) -> bool:
        """Validate the consumed Joker's one-round evidence without changing chips."""
        if self.saved_by_mr_bones is False:
            return False
        state = self.public
        target = getattr(state.blind, "requirement", None)
        if (
            self.saved_by_mr_bones is not True or state.phase != "ROUND_EVAL"
            or not self.has_exhausted_round()
            or type(state.score) is not int or type(target) is not int
            or state.blind_score != target or not MrBonesJoker.saves(state.score, target)
        ):
            raise HeadlessTransitionError("invalid Mr. Bones round save")
        return True

    def require_playing_card_order(self) -> list[BalatroCard]:
        if self.playing_card_order is None:
            raise HeadlessTransitionError(
                "exact playing-card creation order is unavailable for shuffle"
            )
        if not playing_card_order_matches(self.playing_card_order, self.public):
            raise HeadlessTransitionError(
                "playing-card creation order is stale relative to the public deck"
            )
        if (self.removed_original_cards != () or self.original_card_changes != ()) and (
            self.public.owned_deck is None
            or not self.has_bounded_base_copy_order(self.playing_card_order)
        ):
            raise HeadlessTransitionError("invalid retained removed base cards or original card changes")
        if self.original_card_changes:
            from games.balatro.env.deal import require_original_suit_nominals_for_bounded_base

            require_original_suit_nominals_for_bounded_base(self.playing_card_order, self.removed_original_cards)
        return list(self.playing_card_order)

    def has_bounded_base_copy_order(self, cards: list[BalatroCard]) -> bool:
        return has_bounded_base_copy_order(cards, self.removed_original_cards, self.original_card_changes)

    @property
    def ouija_uses(self) -> int:
        """Each committed Ouija permanently takes one hand slot."""
        count = self.consumable_usage_counts.get("c_ouija", 0)
        if type(count) is not int or count < 0 or (count and not self.consumable_usage_observed):
            raise HeadlessTransitionError("Ouija requires exact use history")
        return count

    def record_original_card_changes(self) -> None:
        """Record new faces after a verified in-place change to the base deck."""
        order = self.playing_card_order
        originals = surviving_base_identities(self.removed_original_cards)
        if order is None or len(order) < len(originals) or any(card.live_id is not None for card in order):
            raise HeadlessTransitionError("original card changes require retained headless creation order")
        changes = []
        for original, card in zip(originals, order[:len(originals)], strict=True):
            current = (card.rank, card.suit)
            if current != original:
                changes.append((original, current))
        self.original_card_changes = tuple(sorted(changes))
        self.require_playing_card_order()

    def require_joker_order_state(self) -> JokerOrderState:
        if self.joker_order_state is None:
            raise HeadlessTransitionError("exact Joker creation order is unavailable")
        try:
            self.joker_order_state.validate_against(self.public.jokers)
        except JokerOrderError as exc:
            raise HeadlessTransitionError(
                "retained Joker order is stale relative to owned Jokers"
            ) from exc
        return self.joker_order_state

    def require_blind_progression_state(self) -> BlindProgressionState:
        if self.blind_progression_state is None:
            raise HeadlessTransitionError("exact blind progression state is unavailable")
        return self.blind_progression_state

    def require_boss_selection_state(self) -> "BossSelectionState":
        if self.boss_selection_state is None:
            raise HeadlessTransitionError("exact Boss selection state is unavailable")
        return self.boss_selection_state

    def pending_tags_are_exact(self) -> bool:
        """Retain exact pending copies, payouts, and hand-size bonuses."""
        from games.balatro.env.tag_selection import SHOP_EDITION_TAGS

        supported = {"tag_double", "tag_investment"}
        if self.public.phase in {"BLIND_SELECT", "DRAW_TO_HAND"} or (
            self.public.phase in {"BUFFOON_PACK", "SPECTRAL_PACK", "STANDARD_PACK"}
            and self.pack_return_phase == "BLIND_SELECT"
        ):
            supported.add("tag_juggle")
        supported.update({
            "tag_d_six", "tag_coupon", "tag_voucher", "tag_uncommon", "tag_rare",
            *SHOP_EDITION_TAGS,
        })
        if self.public.phase in {"BLIND_SELECT", "BUFFOON_PACK", "SPECTRAL_PACK", "STANDARD_PACK"}:
            from games.balatro.env.pack import PACK_TAG_KEYS

            supported.update(PACK_TAG_KEYS)
        if self.tag_pack_variants and self.public.phase in {"BLIND_SELECT", "TAROT_PACK", "PLANET_PACK"}:
            for key in ("tag_charm", "tag_meteor"):
                if self.tags.count(key) == len(self.tag_pack_variants) and all(
                    type(row) is tuple and len(row) == 2 and row[0] == key
                    and type(row[1]) is int and row[1] in (1, 2)
                    for row in self.tag_pack_variants
                ):
                    supported.add(key)
        return all(tag in supported for tag in self.tags)

    def require_tag_profile_state(self) -> "TagProfileState":
        if self.tag_profile_state is None:
            raise HeadlessTransitionError("exact Tag profile state is unavailable")
        return self.tag_profile_state

    def generated_center_discovered(self, center_key: str) -> bool | None:
        """Return retained profile discovery, or None for observed live runs."""
        if self.generation_discovery is None:
            return None
        if center_key not in self.generation_discovery:
            raise HeadlessTransitionError(
                "generated center is outside retained discovery authority"
            )
        return self.generation_discovery[center_key]

    def set_draw_facing(self, card: BalatroCard, *, stay_flipped: bool) -> None:
        """Record the hand-entry event independently of later changes in facing."""
        card.face_down = stay_flipped
        card.facing_observed = True
        if self.wheel_flipped is not None:
            self.wheel_flipped[:] = [other for other in self.wheel_flipped if other is not card]
            if stay_flipped:
                self.wheel_flipped.append(card)

    def validate_unplayed_markers(self) -> None:
        if self.wheel_flipped is None:
            return
        if not isinstance(self.wheel_flipped, list):
            raise HeadlessTransitionError("invalid unplayed markers")
        if not self.wheel_flipped:
            return
        if getattr(self.public.blind, "disabled", False):
            raise HeadlessTransitionError("disabled Boss cannot retain unplayed markers")
        eligible = {id(card) for card in self.public.hand + self.discard_pile}
        if self.public.phase != "SELECTING_HAND":
            # Shop exit drops the private draw order before the next shuffle.
            # The deck still holds the physical cards returned at cash-out.
            eligible.update(id(card) for card in self.public.deck)
        seen = set()
        for card in self.wheel_flipped:
            if id(card) in seen or id(card) not in eligible or card.face_down is not True:
                raise HeadlessTransitionError("invalid unplayed marker reference")
            seen.add(id(card))

    def require_unplayed_cards(self) -> list[BalatroCard]:
        """Private membership in permanent order, never the physical draw order."""
        if self.wheel_flipped is None:
            raise HeadlessTransitionError("unplayed membership history is unavailable")
        from games.balatro.env.round_zones import require_exact_selecting_hand_zones

        require_exact_selecting_hand_zones(self)
        self.validate_unplayed_markers()
        members = {id(card) for card in self.draw_pile}
        members.update(id(card) for card in self.wheel_flipped)
        return [card for card in self.require_playing_card_order() if id(card) in members]

    def copy(self) -> "HeadlessRunState":
        return deepcopy(self)

    def serialize(self) -> dict[str, Any]:
        """Return the versioned exact snapshot owned by the headless state."""
        from games.balatro.env.serialization import serialize_headless_run_state

        return serialize_headless_run_state(self)

    @classmethod
    def restore(cls, payload: dict[str, Any]) -> "HeadlessRunState":
        """Restore one versioned exact snapshot through the canonical owner."""
        from games.balatro.env.serialization import restore_headless_run_state

        return restore_headless_run_state(payload)


class ShopTransitionEngine:
    """Exact deterministic transitions for the currently modeled shop subset."""

    def legal_actions(self, run: HeadlessRunState) -> tuple[EnvAction, ...]:
        state = run.public
        if state.phase != "SHOP" or not state.shop_active:
            return ()
        actions: list[EnvAction] = []
        from games.balatro.env.shop_consumable_generation_state import shop_planet_purchase_is_exact
        from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
        from games.balatro.env.consumable_use import ConsumableTransitionEngine
        from games.balatro.env.joker_sale import can_sell_joker_exact

        actions.extend(
            EnvAction.from_alias("SELL_JOKER", {"joker_index": joker_index})
            for joker_index in range(len(state.jokers))
            if can_sell_joker_exact(run, joker_index)
        )
        actions.extend(
            EnvAction.from_alias("BUY_JOKER", {"slot": slot})
            for slot, item in enumerate(state.shop_jokers)
            if getattr(item, "rarity", None) != 4
            and self.joker_has_acquisition_capacity(state, item)
            and self._joker_acquisition_is_exact(run, item)
            and self._is_affordable(state, item)
        )
        if state.shop_playing_cards:
            from games.balatro.env.shop_playing_card_items import can_buy_playing_card

            actions.extend(
                EnvAction.from_alias("BUY_CARD", {"slot": slot})
                for slot in range(len(state.shop_playing_cards))
                if can_buy_playing_card(run, slot)
            )
        if len(state.consumables) < state.consumable_slots:
            actions.extend(
                EnvAction.from_alias("BUY_CONSUMABLE", {"slot": slot})
                for slot, item in enumerate(state.shop_consumables)
                if self._is_affordable(state, item)
                and (type(item) is not GeneratedShopConsumableItem or (
                    type(item.gift_bonus) is int and item.gift_bonus == 0 and item.edition is None
                )) and (
                    type(item) is not GeneratedShopConsumableItem or item.card_type != "Planet"
                    or shop_planet_purchase_is_exact(run, item)
                )
            )
        actions.extend(
            EnvAction.from_alias("BUY_VOUCHER", {"slot": slot})
            for slot, item in enumerate(state.shop_vouchers)
            if self._voucher_redemption_is_exact(run, item, slot)
            and self._is_affordable(state, item, voucher=True)
        )
        from games.balatro.env.shop_reroll import can_reroll_base_main_shop
        from games.balatro.env.pack import can_open_paid_pack_exact

        actions.extend(
            EnvAction.from_alias("OPEN_PACK", {"slot": slot})
            for slot in range(len(state.shop_boosters))
            if can_open_paid_pack_exact(run, slot)
        )

        if can_reroll_base_main_shop(run):
            actions.append(EnvAction.from_alias("REROLL_SHOP"))
        from games.balatro.env.consumable_use import can_sell_consumable_exact

        actions.extend(
            EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": index})
            for index in range(len(state.consumables))
            if can_sell_consumable_exact(run, index)
        )
        actions.extend(ConsumableTransitionEngine().legal_actions(run))
        if run.blind_progression_state is None:
            # Retain the original isolated R1 phase-transfer surface for generic
            # shop states that do not claim exact run progression.
            from games.balatro.env.held_consumables import apply_shop_exit_copies

            try:
                apply_shop_exit_copies(run.copy())
            except HeadlessTransitionError:
                pass
            else:
                actions.append(EnvAction.from_alias("END_SHOP"))
        else:
            from games.balatro.env.blind_progression import (
                can_exit_shop_to_selected_blind,
            )

            if can_exit_shop_to_selected_blind(run):
                actions.append(EnvAction.from_alias("END_SHOP"))
        return tuple(actions)

    def step(self, run: HeadlessRunState, action: EnvAction) -> HeadlessRunState:
        if action not in self.legal_actions(run):
            raise HeadlessTransitionError(f"illegal shop transition: {action.alias}")
        next_run = run.copy()
        state = next_run.public
        params = action.payload()

        if action.alias == "USE_CONSUMABLE":
            from games.balatro.env.consumable_use import use_supported_consumable_exact

            return use_supported_consumable_exact(run, params.get("consumable_index"))

        if action.alias == "SELL_CONSUMABLE":
            from games.balatro.env.consumable_use import sell_consumable_exact

            return sell_consumable_exact(run, params.get("consumable_index"))

        if action.alias == "SELL_JOKER":
            from games.balatro.env.joker_sale import sell_joker_exact

            joker_index = params.get("joker_index")
            if isinstance(joker_index, bool) or not isinstance(joker_index, int):
                raise HeadlessTransitionError("Joker sale requires integer joker_index")
            return sell_joker_exact(run, joker_index)

        if action.alias == "END_SHOP":
            if run.blind_progression_state is not None:
                from games.balatro.env.blind_progression import (
                    exit_shop_to_selected_blind,
                )

                return exit_shop_to_selected_blind(run)
            from games.balatro.env.held_consumables import apply_shop_exit_copies

            apply_shop_exit_copies(next_run)
            state.shop_active = False
            state.phase = "BLIND_SELECT"
            state.shop_jokers.clear()
            state.shop_consumables.clear()
            state.shop_playing_cards.clear()
            state.shop_boosters.clear()
            state.shop_vouchers.clear()
            return next_run

        if action.alias == "REROLL_SHOP":
            from games.balatro.env.shop_reroll import reroll_base_main_shop

            return reroll_base_main_shop(run).run

        slot = self._slot(params)
        if action.alias == "OPEN_PACK":
            from games.balatro.env.pack import open_paid_pack_exact

            return open_paid_pack_exact(run, slot)
        if action.alias == "BUY_CARD":
            from games.balatro.env.shop_playing_card_items import buy_playing_card

            return buy_playing_card(run, slot)
        if action.alias == "BUY_JOKER":
            source_item = state.shop_jokers[slot]
            from games.balatro.env.shop_items import GeneratedShopJokerItem

            if type(source_item) is GeneratedShopJokerItem:
                price = self._price(source_item)
                if not can_afford_shop_price(state, price):
                    raise HeadlessTransitionError("shop item is not affordable")
                self.acquire_generated_joker(next_run, source_item)
                state.money -= price
                state.shop_jokers.pop(slot)
                return next_run
            if next_run.joker_order_state is not None:
                try:
                    next_run.joker_order_state.acquire(source_item, state.jokers)
                except JokerOrderError as exc:
                    raise HeadlessTransitionError(
                        "cannot retain exact Joker order for purchase"
                    ) from exc
            self._buy(state, state.shop_jokers, state.jokers, slot)
            self._apply_joker_acquisition_effects(state, state.jokers[-1])
            return next_run
        if action.alias == "BUY_CONSUMABLE":
            from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

            offer = state.shop_consumables[slot]
            if type(offer) is GeneratedShopConsumableItem and offer.card_type == "Planet":
                from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

                state.money -= self._price(offer)
                state.shop_consumables.pop(slot)
                return generate_forced_held_consumables(next_run, offer.center_key)
            self._buy(state, state.shop_consumables, state.consumables, slot)
            item = state.consumables[-1]
            original_price = getattr(item, "coupon_original_price", None)
            if original_price is not None:
                state.consumables[-1] = replace(item, price=original_price, coupon_original_price=None)
            return next_run
        if action.alias == "BUY_VOUCHER":
            item = state.shop_vouchers[slot]
            key = self._voucher_key(item)
            if not self._voucher_redemption_is_exact(next_run, item, slot):
                raise HeadlessTransitionError("Voucher redemption effect is not exact")
            if key in EXACT_ANTE_VOUCHER_KEYS:
                from games.balatro.env.ante_voucher_redemption import redeem_exact_ante_voucher
                return redeem_exact_ante_voucher(next_run, slot=slot)
            if key in EXACT_DISCOUNT_VOUCHER_KEYS:
                from games.balatro.env.discount_voucher_redemption import redeem_exact_discount_voucher
                return redeem_exact_discount_voucher(next_run, slot)
            if key in EXACT_SHOP_TYPE_RATE_VOUCHER_KEYS:
                from games.balatro.env.shop_type_rate_voucher_redemption import redeem_exact_shop_type_rate_voucher
                return redeem_exact_shop_type_rate_voucher(next_run, slot)
            if key in EXACT_REROLL_COST_VOUCHER_KEYS:
                from games.balatro.env.reroll_voucher_redemption import redeem_exact_reroll_voucher
                return redeem_exact_reroll_voucher(next_run, slot)
            if key in EXACT_INTEREST_CAP_VOUCHER_KEYS:
                from games.balatro.env.interest_cap_voucher_redemption import redeem_exact_interest_cap_voucher
                return redeem_exact_interest_cap_voucher(next_run, slot)
            if key in EXACT_SHOP_SIZE_VOUCHER_KEYS:
                from games.balatro.env.shop_size_voucher_redemption import redeem_exact_shop_size_voucher
                return redeem_exact_shop_size_voucher(next_run, slot)
            price = self._price(item)
            if not can_afford_shop_price(state, price, voucher=True):
                raise HeadlessTransitionError("shop item is not affordable")
            from games.balatro.env.shop_voucher_items import record_voucher_purchase

            record_voucher_purchase(next_run, slot, key, price)
            self._apply_voucher_redemption_effects(state, key)
            return next_run
        raise HeadlessTransitionError(f"unimplemented shop transition: {action.alias}")

    @classmethod
    def acquire_generated_joker(cls, run: HeadlessRunState, item: Any) -> None:
        """Install an exact generated Joker on an isolated run."""
        from games.balatro.env.shop_items import materialize_generated_shop_joker_for_acquisition
        from games.balatro.env.tag_selection import TagProfileState

        if not cls.joker_has_acquisition_capacity(run.public, item) or not cls._joker_acquisition_is_exact(run, item):
            raise HeadlessTransitionError("generated Joker acquisition is not exact")
        joker = materialize_generated_shop_joker_for_acquisition(
            item, ancient_suit=run.ancient_suit, castle_suit=run.castle_suit,
            idol_target=run.idol_target, mail_rebate_rank=run.mail_rebate_rank,
        )
        run.initialize_usage_growth(joker)
        if not item.discovered:
            profile = run.require_tag_profile_state()
            run.generation_discovery[item.center_key] = True
            run.tag_profile_state = TagProfileState(
                profile.discovered_center_keys | {item.center_key}
            )
        if run.joker_order_state is not None:
            try:
                run.joker_order_state.acquire(joker, run.public.jokers)
            except JokerOrderError as exc:
                raise HeadlessTransitionError("cannot retain exact generated Joker order") from exc
        run.public.jokers.append(joker)
        if type(joker) is ChaosTheClownJoker:
            run.chaos_rerolls = (run.chaos_rerolls or 0) + 1
        if item.center_key == "j_astronomer":
            from games.balatro.env.shop_repricing import reprice_astronomer_items

            reprice_astronomer_items(run.public)
        if item.center_key == "j_ring_master":
            from games.balatro.env.shop_generation_state import restore_showman_pools

            restore_showman_pools(run)
        cls._apply_joker_acquisition_effects(run.public, joker)

    @staticmethod
    def joker_has_acquisition_capacity(state: BalatroState, item: Any) -> bool:
        from games.balatro.env.joker_tactical_capabilities import joker_edition_slot_bonus
        from games.balatro.env.observation_encoding import MAX_JOKERS

        capacity = state.joker_slots + joker_edition_slot_bonus(item)
        return len(state.jokers) < min(MAX_JOKERS, capacity)

    @staticmethod
    def _joker_acquisition_is_exact(run: HeadlessRunState, item: Any) -> bool:
        state = run.public
        from games.balatro.env.shop_items import (
            GeneratedShopJokerItem,
            materialize_generated_shop_joker_for_acquisition,
        )

        if type(item) is TroubadourJoker or (
            type(item) is GeneratedShopJokerItem and item.center_key == "j_troubadour"
        ):
            if (
                state.round_reset_hands_observed is not True
                or type(state.round_reset_hands) is not int or state.round_reset_hands < 1
                or type(state.hand_size) is not int or state.hand_size < 1
            ):
                return False
        if type(item) is GeneratedShopJokerItem and item.center_key == "j_turtle_bean":
            if type(state.hand_size) is not int or state.hand_size < 1:
                return False
        if type(item) is StuntmanJoker or (
            type(item) is GeneratedShopJokerItem and item.center_key == "j_stuntman"
        ):
            if type(state.hand_size) is not int or state.hand_size < 3:
                return False
        if type(item) is MerryAndyJoker or (
            type(item) is GeneratedShopJokerItem and item.center_key == "j_merry_andy"
        ):
            if (
                state.round_reset_discards_observed is not True
                or type(state.round_reset_discards) is not int or state.round_reset_discards < 0
                or type(state.hand_size) is not int or state.hand_size < 1
            ):
                return False

        if type(item) is GeneratedShopJokerItem:
            try:
                from games.balatro.env.joker_tactical_capabilities import copy_roster_is_exact

                run.validate_chaos_rerolls()
                if item.center_key == "j_todo_list":
                    from games.balatro.env.to_do_list_round import visible_targets

                    if item.target_hand not in visible_targets(run):
                        return False
                if not copy_roster_is_exact(state.jokers, item.center_key):
                    return False
                if item.center_key == "j_satellite":
                    run.require_used_planets()
                if item.center_key == "j_fortune_teller":
                    run.require_tarot_count()
                if item.center_key == "j_astronomer":
                    from games.balatro.env.shop_repricing import reprice_astronomer_items

                    reprice_astronomer_items(state, validate_only=True)
                if item.center_key == "j_cavendish" and (
                    run.gros_michel_extinct is not True or not state.joker_generation_pool_observed
                ):
                    return False
                if item.center_key == "j_gros_michel" and (
                    run.gros_michel_extinct
                    or not state.joker_generation_pool_observed
                    or run.generated_center_discovered("j_cavendish") is None
                ):
                    return False
                if item.center_key == "j_dna" and any(
                    type(joker) is DNAJoker for joker in state.jokers
                ):
                    return False
                if item.center_key == "j_erosion" and ErosionJoker.missing_card_count(state) is None:
                    return False
                if item.center_key in ("j_drivers_license", "j_steel_joker", "j_stone") and state.owned_deck is None:
                    return False
                if item.center_key in ("j_dna", "j_sixth_sense") and (
                    state.owned_deck is None or not run.has_bounded_base_copy_order(run.require_playing_card_order())
                ):
                    return False
                if item.center_key == "j_madness":
                    run.require_joker_order_state()
                if item.center_key in ("j_seance", "j_sixth_sense"):
                    from games.balatro.env.spectral_inventory import require_held_spectral_authority

                    require_held_spectral_authority(run)
                if item.center_key in ("j_8_ball", "j_hallucination", "j_cartomancer", "j_superposition", "j_vagabond"):
                    from games.balatro.env.shop_consumable_generation_state import (
                        require_held_tarot_authority,
                    )

                    require_held_tarot_authority(run)
                materialize_generated_shop_joker_for_acquisition(
                    item, ancient_suit=run.ancient_suit, castle_suit=run.castle_suit,
                    idol_target=run.idol_target, mail_rebate_rank=run.mail_rebate_rank,
                )
            except (TypeError, HeadlessTransitionError):
                return False
            try:
                discovered = run.generated_center_discovered(item.center_key)
            except HeadlessTransitionError:
                return False
            if discovered is None or discovered is not item.discovered:
                return False
            if not discovered and run.tag_profile_state is None:
                return False
            return True
        if getattr(item, "edition", None):
            return False
        if type(item) in _EXACT_R1_JOKER_ACQUISITION_TYPES:
            return True
        if type(item) in _OWNED_DECK_SCORING_TYPES:
            if state.owned_deck is None:
                return False
            if type(item) is ErosionJoker:
                return ErosionJoker.missing_card_count(state) is not None
            return True
        if type(item) is StuntmanJoker:
            return True
        if type(item) is DrunkardJoker:
            return bool(state.round_reset_discards_observed)
        if type(item) is TroubadourJoker:
            return True
        return type(item) is MerryAndyJoker

    @staticmethod
    def _apply_joker_acquisition_effects(state: BalatroState, joker: Any) -> None:
        from games.balatro.env.joker_tactical_capabilities import joker_edition_slot_bonus

        state.joker_slots += joker_edition_slot_bonus(joker)
        if type(joker) is JugglerJoker:
            state.hand_size += 1
        elif type(joker) is StuntmanJoker:
            state.hand_size -= 2
        elif type(joker) is DrunkardJoker:
            state.round_reset_discards += 1
        elif type(joker) is TurtleBeanJoker:
            state.hand_size += joker.hand_size
        elif type(joker) is TroubadourJoker:
            state.hand_size += 2
            state.round_reset_hands -= 1
        elif type(joker) is MerryAndyJoker:
            state.hand_size -= 1
            state.round_reset_discards += 3

    @classmethod
    def _voucher_redemption_is_exact(
        cls, run: HeadlessRunState, item: Any, slot: int
    ) -> bool:
        state = run.public
        try:
            key = cls._voucher_key(item)
        except HeadlessTransitionError:
            return False
        if key in EXACT_ANTE_VOUCHER_KEYS:
            from games.balatro.env.ante_voucher_redemption import ante_voucher_redemption_is_exact
            return ante_voucher_redemption_is_exact(run, slot=slot)
        if key in EXACT_DISCOUNT_VOUCHER_KEYS:
            from games.balatro.env.discount_voucher_redemption import discount_voucher_redemption_is_exact
            return discount_voucher_redemption_is_exact(run, slot)
        if key in EXACT_SHOP_TYPE_RATE_VOUCHER_KEYS:
            from games.balatro.env.shop_type_rate_voucher_redemption import shop_type_rate_voucher_redemption_is_exact
            return shop_type_rate_voucher_redemption_is_exact(run, slot)
        if key in EXACT_REROLL_COST_VOUCHER_KEYS:
            from games.balatro.env.reroll_voucher_redemption import reroll_voucher_redemption_is_exact
            return reroll_voucher_redemption_is_exact(run, slot)
        if key in EXACT_INTEREST_CAP_VOUCHER_KEYS:
            from games.balatro.env.interest_cap_voucher_redemption import interest_cap_voucher_redemption_is_exact
            return interest_cap_voucher_redemption_is_exact(run, slot)
        if key in EXACT_SHOP_SIZE_VOUCHER_KEYS:
            from games.balatro.env.shop_size_voucher_redemption import shop_size_voucher_redemption_is_exact
            return shop_size_voucher_redemption_is_exact(run, slot)
        from games.balatro.env.voucher_capabilities import EXACT_DEFERRED_VOUCHER_KEYS
        if key in EXACT_DEFERRED_VOUCHER_KEYS:
            from games.balatro.env.shop_voucher_items import deferred_voucher_is_exact
            return deferred_voucher_is_exact(run, item)
        if key not in (_EXACT_RESOURCE_VOUCHER_KEYS | EXACT_EDITION_RATE_VOUCHER_KEYS):
            return False
        if key in state.vouchers:
            return False
        if key == "v_glow_up" and "v_hone" not in state.vouchers:
            return False
        if key in _HAND_ALLOWANCE_VOUCHER_KEYS and not state.round_reset_hands_observed:
            return False
        if key in _DISCARD_ALLOWANCE_VOUCHER_KEYS and not state.round_reset_discards_observed:
            return False
        return True

    @staticmethod
    def _apply_voucher_redemption_effects(state: BalatroState, key: str) -> None:
        from games.balatro.env.voucher_capabilities import EXACT_DEFERRED_VOUCHER_KEYS
        if key in EXACT_DEFERRED_VOUCHER_KEYS:
            # These Vouchers are consumed at pack generation, scoring or blind selection.
            return
        if key == "v_crystal_ball":
            state.consumable_slots += 1
        elif key in _HAND_ALLOWANCE_VOUCHER_KEYS:
            state.round_reset_hands += 1
            state.hands_remaining += 1
        elif key in _DISCARD_ALLOWANCE_VOUCHER_KEYS:
            state.round_reset_discards += 1
            state.discards_remaining += 1
        elif key == "v_antimatter":
            state.joker_slots += 1
        elif key in {"v_paint_brush", "v_palette"}:
            state.hand_size += 1
        elif key == "v_hone":
            state.joker_generation_edition_rate = 2.0
        elif key == "v_glow_up":
            state.joker_generation_edition_rate = 4.0
        else:
            raise HeadlessTransitionError("unsupported Voucher redemption effect")

    @staticmethod
    def _voucher_key(item: Any) -> str:
        key = getattr(item, "center_key", None)
        if not isinstance(key, str) or not key:
            raise HeadlessTransitionError("shop Voucher has no exact center key")
        return key

    @classmethod
    def _is_affordable(cls, state: BalatroState, item: Any, *, voucher: bool = False) -> bool:
        try:
            price = cls._price(item)
        except HeadlessTransitionError:
            return False
        return can_afford_shop_price(state, price, voucher=voucher)

    @classmethod
    def _buy(cls, state: BalatroState, source: list, destination: list, slot: int) -> None:
        if slot < 0 or slot >= len(source):
            raise HeadlessTransitionError(f"shop slot out of range: {slot}")
        item = source[slot]
        price = cls._price(item)
        if not can_afford_shop_price(state, price):
            raise HeadlessTransitionError("shop item is not affordable")
        state.money -= price
        destination.append(source.pop(slot))

    @staticmethod
    def _slot(params: dict[str, Any]) -> int:
        value = params.get("slot")
        if isinstance(value, bool):
            raise HeadlessTransitionError("shop slot must be an integer")
        try:
            slot = int(value)
        except (TypeError, ValueError) as exc:
            raise HeadlessTransitionError("shop action requires integer slot") from exc
        if slot != value and not isinstance(value, int):
            raise HeadlessTransitionError("shop slot must be an integer")
        return slot

    @staticmethod
    def _price(item: Any) -> int:
        value = getattr(item, "price", None)
        if value is None:
            value = getattr(item, "cost", None)
        if isinstance(value, dict):
            value = value.get("buy")
        if isinstance(value, bool) or not isinstance(value, int):
            raise HeadlessTransitionError("shop item has no exact integer price")
        return value
