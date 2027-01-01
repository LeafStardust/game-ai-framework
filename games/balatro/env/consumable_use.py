"""Exact effects for held and immediately used consumables."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from games.balatro.jokers.satellite import SatelliteJoker
from games.balatro.jokers.showman import showman_active
from games.balatro.blinds.blind import BlindType
from games.balatro.card import BalatroCard
from games.balatro.consumable import Consumable, ConsumableContext, PlanetCard, SpectralCard, TarotCard
from games.balatro.env.actions import EnvAction
from games.balatro.env.boss_debuffs import (
    STATIC_SUIT_DEBUFF_BOSS_NAMES,
    refresh_pillar_card_debuffs,
    refresh_plant_face_debuffs,
    refresh_static_suit_boss_card_debuffs,
)
from games.balatro.env.boss_selection import FACING_BOSS_NAMES, REQUIREMENT_ONLY_BOSS_NAMES
from games.balatro.env.card_removal import remove_retained_hand_cards
from games.balatro.env.card_order import (
    permanent_bonus_is_exact,
    BASE_DECK_CARD_COUNT,
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
    MAX_DNA_DECK_CARDS,
    VANILLA_ENHANCED_POOL,
)
from games.balatro.env.joker_removal import (
    destroy_inventory_only_joker_exact,
)
from games.balatro.env.deal import (
    _card_original_suit_nominal,
    require_original_suit_nominals_for_bounded_base,
    retain_original_suit_nominals,
)
from games.balatro.env.dna_copy import (
    append_new_playing_card_to_hand, append_playing_card_copy, require_card_addition_callbacks,
)
from games.balatro.env.round_zones import require_exact_selecting_hand_zones, require_retained_spectral_pack_zones
from games.balatro.env.consumable_centers import VANILLA_SPECTRAL_CENTER_ORDER, VANILLA_TAROT_CENTER_ORDER
from games.balatro.env.shop_generation import edition_from_roll
from games.balatro.env.joker_copy import copy_inventory_joker
from games.balatro.env.shop_pricing import held_joker_sell_cost, set_owned_joker_edition, shop_inflation_is_exact
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_joker_generation import (
    acquire_generated_owned_joker,
    generate_ordinary_shop_joker_descriptor,
)
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, require_held_spectral_authority
from games.balatro.env.shop_consumable_generation_state import (
    forced_held_consumable_price,
    generate_forced_held_consumables,
    generate_held_tarot,
    generate_high_priestess_planet,
    require_held_consumable_generation_authority,
    restore_removed_shop_consumables_to_generation_pool,
    restored_consumable_generation_pools,
)
from games.balatro.env.transition import (
    HeadlessRunState,
    HeadlessTransitionError,
    ShopTransitionEngine,
)
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.env.voucher_capabilities import shop_pricing_vouchers_are_exact
from games.balatro.hand import PokerHand
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.glass_joker import GlassJoker
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier
from games.balatro.jokers.oops_all_6s import OopsAll6sJoker
from games.balatro.planets import PLANET_CARDS, PLANET_CENTER_BY_NAME, has_exact_planet_identity
from games.balatro.spectrals import (
    Ankh, Ectoplasm, Hex, Wraith,
    Aura, BlackHole, Cryptid, DejaVu, Familiar, Grim, Immolate, Incantation, Medium, Ouija, Sigil, Talisman, Trance,
)
from games.balatro.tarots import (
    Chariot, Death, Devil, Emperor, Empress, Fool, HangedMan, Hermit, Hierophant, HighPriestess,
    Judgement, Justice, Lovers, Magician, Moon, Star, Strength, Sun, Temperance, Tower,
    WheelOfFortune, World,
)


_USE_PHASES = frozenset({"SHOP", "SELECTING_HAND"})
_TAROT_USE_PACK_PHASES = frozenset({"TAROT_PACK", "SPECTRAL_PACK", "STANDARD_PACK", "BUFFOON_PACK"})
_ECONOMY_TAROTS = {"c_hermit": Hermit, "c_temperance": Temperance}
_GENERATION_TAROTS = {"c_emperor": "Tarot", "c_high_priestess": "Planet"}
_RANDOM_TACTICAL_TAROTS = {
    "c_emperor": Emperor, "c_high_priestess": HighPriestess, "c_wheel_of_fortune": WheelOfFortune,
}
_TACTICAL_NO_TARGET_TAROTS = {**_ECONOMY_TAROTS, "c_fool": Fool, **_RANDOM_TACTICAL_TAROTS}
_SUPPORTED_TAROTS = {**_TACTICAL_NO_TARGET_TAROTS, "c_judgement": Judgement}


def validate_use_planet_exact(run: HeadlessRunState, consumable_index: int) -> None:
    planet = _require_held_consumable(run, consumable_index)
    state = run.public
    if type(planet) is not PlanetCard:
        raise HeadlessTransitionError("exact USE_CONSUMABLE currently supports Planet cards only")
    if not has_exact_planet_identity(planet):
        raise HeadlessTransitionError("Planet identity is not canonical")
    level = state.hand_levels.get(planet.hand_type)
    if type(level) is not int or level < 1:
        raise HeadlessTransitionError("Planet target hand level is not exact")
    context = ConsumableContext(state=state)
    if not planet.can_use(context):
        raise HeadlessTransitionError("Planet cannot be used in current state")


def _require_held_consumable(
    run: HeadlessRunState, consumable_index: int, *, targeted_pack_use: bool = False,
):
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    pack_has_hand = state.phase in {"TAROT_PACK", "SPECTRAL_PACK"}
    open_pack = state.phase in _TAROT_USE_PACK_PHASES or state.phase == "PLANET_PACK"
    if state.phase not in _USE_PHASES and not open_pack:
        raise HeadlessTransitionError(
            "exact consumable use requires active SHOP or SELECTING_HAND"
        )
    if state.phase == "SHOP" and not state.shop_active:
        raise HeadlessTransitionError("exact consumable use requires active SHOP")
    if run.played_pile:
        raise HeadlessTransitionError("consumable use requires an empty played pile")
    if not run.consumable_usage_observed:
        raise HeadlessTransitionError("consumable use requires authoritative usage history")
    if isinstance(consumable_index, bool) or not isinstance(consumable_index, int):
        raise HeadlessTransitionError("consumable index must be an exact integer")
    if consumable_index < 0 or consumable_index >= len(state.consumables):
        raise HeadlessTransitionError("consumable index is out of range")

    from games.balatro.env.held_consumables import validate_negative_inventory

    validate_negative_inventory(state)
    item = state.consumables[consumable_index]
    if getattr(item, "debuffed", False):
        raise HeadlessTransitionError("debuffed consumable cannot be used")
    if open_pack:
        from games.balatro.env.pack import validate_skip_pack_exact

        if type(item) is PlanetCard:
            if targeted_pack_use or run.arcana_target_selection is not None or run.held_arcana_target_selection is not None:
                raise HeadlessTransitionError("held Planet requires an idle pack selection")
            validate_skip_pack_exact(run)
            return item
        if state.phase == "PLANET_PACK":
            raise HeadlessTransitionError("Celestial Pack only supports held Planets")
        if pack_has_hand and type(item) is GeneratedHeldSpectral:
            from games.balatro.env.spectral_inventory import require_valid_held_spectrals

            centers = HELD_TARGETED_SPECTRALS if targeted_pack_use else HELD_HAND_SPECTRALS
            if (
                item.center_key not in centers
                or run.arcana_target_selection is not None
                or run.held_arcana_target_selection is not None
            ):
                raise HeadlessTransitionError("held Spectral requires an available card target")
            validate_skip_pack_exact(run)
            require_valid_held_spectrals(run)
            return item
        supported_keys = ARCANA_TARGETED_TAROTS if pack_has_hand and targeted_pack_use else _SUPPORTED_TAROTS
        if (
            run.arcana_target_selection is not None
            or (run.held_arcana_target_selection is not None and not targeted_pack_use)
            or type(item) is not GeneratedShopConsumableItem
            or item.card_type != "Tarot"
            or item.center_key not in supported_keys
        ):
            raise HeadlessTransitionError("held consumable effect is outside the exact open pack boundary")
        validate_skip_pack_exact(run)
    return item


def can_use_planet_exact(run: HeadlessRunState, consumable_index: int) -> bool:
    try:
        validate_use_planet_exact(run, consumable_index)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def use_planet_exact(run: HeadlessRunState, consumable_index: int) -> HeadlessRunState:
    validate_use_planet_exact(run, consumable_index)
    next_run = run.copy()
    planet = _remove_held_card(next_run.public, consumable_index)
    _apply_planet_effect(next_run, planet)
    return _restore_consumed_center(next_run, planet)


def _apply_planet_effect(run: HeadlessRunState, planet: PlanetCard) -> None:
    planet.use(ConsumableContext(state=run.public))
    _record_consumable_use(run, PLANET_CENTER_BY_NAME[planet.name], "planet")
    for joker in run.public.jokers:
        if type(joker) is SatelliteJoker:
            joker.dollars = len(run.require_used_planets())
        if type(joker) is ConstellationJoker:
            joker.on_planet_used()


def _record_consumable_use(run: HeadlessRunState, key: str, category: str) -> None:
    state = run.public
    if category in {"tarot", "planet"}:
        state.last_tarot_planet = key
    if run.generation_discovery is not None and key in run.generation_discovery:
        run.generation_discovery[key] = True
        if run.tag_profile_state is not None:
            run.tag_profile_state = TagProfileState(run.tag_profile_state.discovered_center_keys | {key})
    run.consumable_usage_counts[key] = run.consumable_usage_counts.get(key, 0) + 1
    totals = (category, "all") if category == "spectral" else (category, "tarot_planet", "all")
    for total_key in totals:
        run.consumable_usage_totals[total_key] = (
            run.consumable_usage_totals.get(total_key, 0) + 1
        )


def _require_pack_spectral_offer(
    run: HeadlessRunState, option_index: int, key: str, name: str,
) -> None:
    from games.balatro.env.pack import generated_pack_shape_is_exact

    state = run.public
    centers = VANILLA_SPECTRAL_CENTER_ORDER
    if state.phase == "TAROT_PACK":
        centers = (*VANILLA_TAROT_CENTER_ORDER, *centers)
    if (
        state.phase not in {"TAROT_PACK", "SPECTRAL_PACK"}
        or not generated_pack_shape_is_exact(
            state.phase, run.pack_return_phase, run.pack_choices_remaining, len(run.pack_choices),
        )
        or (state.phase == "SPECTRAL_PACK" and len(set(run.pack_choices)) != len(run.pack_choices) and not showman_active(run))
        or state.shop_active
        or state.deck_name != "RED" or state.stake_name != "WHITE" or run.played_pile
        or any(center not in centers for center in run.pack_choices)
        or type(option_index) is not int or not 0 <= option_index < len(run.pack_choices)
        or key not in VANILLA_SPECTRAL_CENTER_ORDER or run.pack_choices[option_index] != key
    ):
        raise HeadlessTransitionError(f"{name} requires an exact Ethereal pack offer or Arcana Spectral offer")
    discovered = run.generated_center_discovered(key)
    if (
        run.consumable_usage_observed is not True
        or type(discovered) is not bool or run.tag_profile_state is None
        or discovered != (key in run.tag_profile_state.discovered_center_keys)
    ):
        raise HeadlessTransitionError(f"{name} requires authoritative usage and discovery")


def _require_pack_hand_target(run: HeadlessRunState, target_index: int, name: str) -> None:
    require_retained_spectral_pack_zones(run)
    _require_visible_hand_target(run, target_index, name)


def _require_visible_hand_target(run: HeadlessRunState, target_index: int, name: str) -> None:
    hand = run.public.hand
    if (
        type(target_index) is not int or not 0 <= target_index < len(hand)
        or hand[target_index].face_down or not hand[target_index].facing_observed
    ):
        raise HeadlessTransitionError(f"{name} requires one visible hand target")


SEAL_SPECTRALS = {
    "c_talisman": Talisman,
    "c_deja_vu": DejaVu,
    "c_trance": Trance,
    "c_medium": Medium,
}
HELD_TARGETED_SPECTRALS = {**SEAL_SPECTRALS, "c_aura": Aura, "c_cryptid": Cryptid}


def use_pack_seal_spectral_exact(
    run: HeadlessRunState, option_index: int, target_index: int,
) -> HeadlessRunState:
    """Apply a seal to one visible temporary hand card."""
    if type(option_index) is not int or not 0 <= option_index < len(run.pack_choices):
        raise HeadlessTransitionError("Seal Spectral requires an exact Ethereal pack offer")
    key = run.pack_choices[option_index]
    _require_pack_spectral_offer(run, option_index, key, "Seal Spectral")
    require_retained_spectral_pack_zones(run)
    return _apply_seal(run, key, target_index)


def _apply_seal(
    run: HeadlessRunState, key: str, target_index: int,
) -> HeadlessRunState:
    effect = SEAL_SPECTRALS.get(key)
    if effect is None:
        raise HeadlessTransitionError("Selected Spectral does not apply a seal")
    _require_visible_hand_target(run, target_index, "Seal Spectral")

    next_run = run.copy()
    state = next_run.public
    effect().use(ConsumableContext(state=state, cards=[state.hand[target_index]]))
    _record_consumable_use(next_run, key, "spectral")
    return next_run


def use_pack_aura_exact(run: HeadlessRunState, option_index: int, target_index: int) -> HeadlessRunState:
    """Apply Aura's guaranteed non-Negative edition to an unedited hand card."""
    _require_pack_spectral_offer(run, option_index, "c_aura", "Aura")
    require_retained_spectral_pack_zones(run)
    return _apply_aura(run, target_index)


def _require_aura_target(run: HeadlessRunState, target_index: int) -> None:
    _require_visible_hand_target(run, target_index, "Aura")
    if run.public.hand[target_index].edition is not None:
        raise HeadlessTransitionError("Aura requires a card without an edition")


def _apply_aura(run: HeadlessRunState, target_index: int) -> HeadlessRunState:
    _require_aura_target(run, target_index)
    next_run = run.copy()
    # Vanilla's guaranteed branch uses a fixed multiplier and an unsuffixed stream.
    next_run.public.hand[target_index].edition = edition_from_roll(
        next_run.rng.random("aura"), 25.0, allow_negative=False,
    )
    _record_consumable_use(next_run, "c_aura", "spectral")
    return next_run


def use_pack_cryptid_exact(
    run: HeadlessRunState, option_index: int, target_index: int,
) -> HeadlessRunState:
    """Copy one visible card twice into the temporary hand and permanent deck."""
    _require_pack_spectral_offer(run, option_index, "c_cryptid", "Cryptid")
    require_retained_spectral_pack_zones(run)
    return _apply_cryptid(run, target_index)


def _require_cryptid_target(run: HeadlessRunState, target_index: int) -> None:
    from games.balatro.env.observation_encoding import MAX_HAND_CARDS

    _require_visible_hand_target(run, target_index, "Cryptid")
    state = run.public
    order = run.require_playing_card_order()
    if (
        not run.has_bounded_base_copy_order(order)
        or len(order) + 2 > MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
        or len(state.hand) + 2 > MAX_HAND_CARDS
    ):
        raise HeadlessTransitionError("Cryptid copies exceed the exact deck or hand boundary")
    source = state.hand[target_index]
    if (
        (
            not source.is_stone
            and source.enhancement not in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
        )
        or source.edition not in EXACT_PLAYING_CARD_EDITIONS
        or source.seal not in EXACT_PLAYING_CARD_SEALS
        or not permanent_bonus_is_exact(source) or source.forced_selection or source.debuffed
        or type(source.played_this_ante) is not bool or source.played_this_ante_observed is not True
    ):
        raise HeadlessTransitionError("Cryptid source card modifiers or history are not exact")
    if run.pillar_debuff_snapshot is not None:
        raise HeadlessTransitionError("Cryptid acquisition callbacks are not owned")
    require_card_addition_callbacks(run)


def _apply_cryptid(run: HeadlessRunState, target_index: int) -> HeadlessRunState:
    _require_cryptid_target(run, target_index)
    next_run = run.copy()
    copied_source = next_run.public.hand[target_index]
    for _ in range(2):
        append_playing_card_copy(next_run, copied_source)
    _record_consumable_use(next_run, "c_cryptid", "spectral")
    return next_run


def _require_destruction_callbacks(run: HeadlessRunState, source: str) -> None:
    from games.balatro.env.shop_items import owned_joker_metadata

    if not run.has_bounded_base_copy_order(run.require_playing_card_order()):
        raise HeadlessTransitionError(f"{source} removal requires exact base and copy order")
    # Validate every affected Joker before changing any retained card.
    # A disabled destruction Joker is inert but must still round-trip.
    for joker in run.public.jokers:
        if getattr(joker, "debuffed", False) is not False and type(joker) not in (CanioJoker, GlassJoker):
            raise HeadlessTransitionError(f"{source} destruction callbacks are not owned")
        try:
            owned_joker_metadata(joker, run)
        except HeadlessTransitionError as exc:
            raise HeadlessTransitionError(f"{source} destruction callbacks are not owned") from exc


def _require_spectral_removal(run: HeadlessRunState, source: str) -> None:
    if run.pillar_debuff_snapshot is not None:
        raise HeadlessTransitionError(f"{source} destruction callbacks are not owned")
    # Check every possible victim before selecting one using the private RNG.
    if any(card.enhancement == "Glass" for card in run.public.hand) or any(
        isinstance(joker, (CanioJoker, GlassJoker)) for joker in run.public.jokers
    ):
        _require_destruction_callbacks(run, source)


def use_pack_immolate_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Destroy up to five seeded hand cards and pay the exact Immolate reward."""
    _require_pack_spectral_offer(run, option_index, "c_immolate", "Immolate")
    require_retained_spectral_pack_zones(run)
    _require_immolate(run)
    return _apply_immolate(run)


def _require_immolate(run: HeadlessRunState) -> None:
    state = run.public
    if type(state.money) is not int or len(state.hand) < 2:
        raise HeadlessTransitionError("Immolate requires exact cash and at least two hand cards")
    _require_spectral_removal(run, "Immolate")
    if state.phase == "SELECTING_HAND" and len(state.hand) <= 5:
        raise HeadlessTransitionError("active Immolate requires a surviving hand card")


def _apply_immolate(run: HeadlessRunState) -> HeadlessRunState:
    next_run = run.copy()
    next_state = next_run.public
    hand_ids = {id(card) for card in next_state.hand}
    candidates = [card for card in next_run.require_playing_card_order() if id(card) in hand_ids]
    next_run.rng.shuffle_in_place(candidates, "immolate")
    destroyed = candidates[:5]
    remove_retained_hand_cards(next_run, destroyed, spectral=True)
    next_state.money += 20
    _record_consumable_use(next_run, "c_immolate", "spectral")
    return next_run


_CONVERSION_SPECTRALS = {"c_sigil": Sigil, "c_ouija": Ouija}
_JOKER_SPECTRALS = {"c_ankh": Ankh, "c_ectoplasm": Ectoplasm, "c_hex": Hex}
HELD_HAND_SPECTRALS = {
    **_CONVERSION_SPECTRALS, **_JOKER_SPECTRALS, "c_wraith": Wraith,
    "c_familiar": Familiar, "c_grim": Grim, "c_incantation": Incantation, "c_immolate": Immolate,
}


_SPECTRAL_CARD_CREATION = {
    "c_familiar": ("familiar_create", 3, ("J", "Q", "K")),
    "c_grim": ("grim_create", 2, ("A",)),
    "c_incantation": ("incantation_create", 4, ("2", "3", "4", "5", "6", "7", "8", "9", "10")),
}
_SPECTRAL_CREATION_SUITS = ("Spades", "Hearts", "Diamonds", "Clubs")
_SPECTRAL_CREATION_ENHANCEMENTS = tuple(
    enhancement for enhancement in VANILLA_ENHANCED_POOL if enhancement != "Stone"
)


def use_pack_creation_spectral_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Destroy one random hand card, then create the selected Spectral's cards."""
    if type(option_index) is not int or not 0 <= option_index < len(run.pack_choices):
        raise HeadlessTransitionError("Creation Spectral requires an exact Ethereal pack offer")
    key = run.pack_choices[option_index]
    _require_pack_spectral_offer(run, option_index, key, "Creation Spectral")
    if key not in _SPECTRAL_CARD_CREATION:
        raise HeadlessTransitionError("Selected Spectral does not replace a hand card")
    require_retained_spectral_pack_zones(run)
    _require_creation_spectral(run, key)
    return _apply_creation_spectral(run, key)


def _require_creation_spectral(run: HeadlessRunState, key: str) -> None:
    from games.balatro.env.observation_encoding import MAX_HAND_CARDS

    state = run.public
    _, count, _ = _SPECTRAL_CARD_CREATION[key]
    order = run.require_playing_card_order()
    # Removing an original does not free a copy slot. Validate the worst
    # possible victim before a random choice can influence availability.
    capacity = MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
    if run.has_bounded_base_copy_order(order):
        original_ids = {id(card) for card in order[:BASE_DECK_CARD_COUNT - len(run.removed_original_cards)]}
        if any(id(card) in original_ids for card in state.hand):
            capacity -= 1
    if (
        len(state.hand) < 2 or len(state.hand) - 1 + count > MAX_HAND_CARDS
        or len(order) - 1 + count > capacity
    ):
        raise HeadlessTransitionError("Creation Spectral exceeds the exact deck or hand boundary")
    require_card_addition_callbacks(run)
    _require_spectral_removal(run, "Creation Spectral")


def _apply_creation_spectral(run: HeadlessRunState, key: str) -> HeadlessRunState:
    stream, count, ranks = _SPECTRAL_CARD_CREATION[key]
    next_run = run.copy()
    hand = next_run.public.hand
    rng = next_run.rng
    destroyed = hand[rng.pseudorandom_element_index(len(hand), "random_destroy")]
    remove_retained_hand_cards(next_run, [destroyed], spectral=True)
    for _ in range(count):
        rank = ranks[rng.pseudorandom_element_index(len(ranks), stream)] if len(ranks) > 1 else ranks[0]
        suit = _SPECTRAL_CREATION_SUITS[rng.pseudorandom_element_index(len(_SPECTRAL_CREATION_SUITS), stream)]
        enhancement = _SPECTRAL_CREATION_ENHANCEMENTS[
            rng.pseudorandom_element_index(len(_SPECTRAL_CREATION_ENHANCEMENTS), "spe_card")
        ]
        card = BalatroCard(rank, suit, enhancement=enhancement, facing_observed=True, played_this_ante_observed=True)
        card.original_suit_nominal = _card_original_suit_nominal(card, pristine=True)
        append_new_playing_card_to_hand(next_run, card)
    _record_consumable_use(next_run, key, "spectral")
    return next_run


_OUIJA_RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")


def use_pack_conversion_spectral_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply Sigil's shared suit or Ouija's shared rank to the temporary hand."""
    if type(option_index) is not int or not 0 <= option_index < len(run.pack_choices):
        raise HeadlessTransitionError("Conversion Spectral requires an exact Ethereal pack offer")
    key = run.pack_choices[option_index]
    _require_pack_spectral_offer(run, option_index, key, "Conversion Spectral")
    if key not in {"c_sigil", "c_ouija"}:
        raise HeadlessTransitionError("Selected Spectral does not convert the hand")
    require_retained_spectral_pack_zones(run)
    _require_conversion_spectral(run, key)
    return _apply_conversion_spectral(run, key)


def _require_conversion_spectral(run: HeadlessRunState, key: str) -> None:
    state = run.public
    if len(state.hand) < 2 or type(state.hand_size) is not int or state.hand_size < 1:
        raise HeadlessTransitionError("Conversion Spectral requires at least two cards and exact hand capacity")
    if key == "c_ouija" and state.hand_size <= 1:
        raise HeadlessTransitionError("Ouija must leave positive hand capacity")
    order = run.require_playing_card_order()
    if not run.has_bounded_base_copy_order(order) or any(card.live_id is not None for card in order):
        raise HeadlessTransitionError("conversion requires exact original and copy history")
    if run.pillar_debuff_snapshot is not None or any(
        card.face_down or not card.facing_observed or card.debuffed or card.forced_selection
        or card.rank not in _OUIJA_RANKS or card.suit not in _SPECTRAL_CREATION_SUITS
        or (
            not card.is_stone
            and card.enhancement not in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
        )
        or card.edition not in EXACT_PLAYING_CARD_EDITIONS or card.seal not in EXACT_PLAYING_CARD_SEALS
        for card in state.hand
    ):
        raise HeadlessTransitionError("Conversion Spectral hand variants are not exact")


def _apply_conversion_spectral(run: HeadlessRunState, key: str) -> HeadlessRunState:
    next_run = run.copy()
    next_state = next_run.public
    retain_original_suit_nominals(next_run.require_playing_card_order(), next_run.removed_original_cards)
    if key == "c_sigil":
        suit = _SPECTRAL_CREATION_SUITS[next_run.rng.pseudorandom_element_index(len(_SPECTRAL_CREATION_SUITS), "sigil")]
        for card in next_state.hand:
            card.suit = suit
    else:
        rank = _OUIJA_RANKS[next_run.rng.pseudorandom_element_index(len(_OUIJA_RANKS), "ouija")]
        for card in next_state.hand:
            card.rank = rank
        next_state.hand_size -= 1
    next_run.record_original_card_changes()
    _record_consumable_use(next_run, key, "spectral")
    return next_run


def _editionless_pack_joker_indices(state, name: str) -> list[int]:
    if not shop_pricing_vouchers_are_exact(state) or not shop_inflation_is_exact(state):
        raise HeadlessTransitionError(f"{name} requires authoritative Joker pricing")
    if any(not hasattr(joker, "edition") for joker in state.jokers):
        raise HeadlessTransitionError(f"{name} requires exact owned Joker editions")
    eligible = [index for index, joker in enumerate(state.jokers) if joker.edition is None]
    if not eligible:
        raise HeadlessTransitionError(f"{name} requires an editionless Joker")
    return eligible


def _joker_indices_in_creation_order(run: HeadlessRunState, indices: list[int]) -> list[int]:
    # pseudorandom_element sorts cards by sort_id, even after a reorder.
    row = run.public.jokers
    positions = {id(joker): index for index, joker in enumerate(row)}
    order = run.require_joker_order_state()
    return [positions[id(joker)] for joker in order.ordered_candidates([row[i] for i in indices])]


def _wheel_joker_pool(run: HeadlessRunState) -> list:
    state = run.public
    if state.deck_name != "RED" or state.stake_name != "WHITE":
        raise HeadlessTransitionError("Wheel requires exact normal probabilities")
    normal_probability_multiplier(state, event="Wheel")
    indices = _editionless_pack_joker_indices(state, "Wheel")
    pool = [state.jokers[index] for index in _joker_indices_in_creation_order(run, indices)]
    if any(
        not (
            (type(joker) is FlatMultJoker and getattr(joker, "center", None) == "j_joker"
             and getattr(joker, "base_cost", None) == 2 and joker.mult == 4)
            or (type(joker) is OopsAll6sJoker and getattr(joker, "base_cost", None) == 4
                and getattr(joker, "rarity", None) == 2)
        )
        or getattr(joker, "debuffed", False) is not False
        or type(getattr(joker, "cost", None)) is not int
        or type(getattr(joker, "sell_cost", None)) is not int
        or joker.sell_cost != held_joker_sell_cost(joker)
        for joker in pool
    ):
        raise HeadlessTransitionError("Wheel requires an exact editionless base Joker pool")
    return pool


def use_pack_ectoplasm_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply a seeded Negative edition and the persistent Ectoplasm penalty."""
    _require_pack_spectral_offer(run, option_index, "c_ectoplasm", "Ectoplasm")
    require_retained_spectral_pack_zones(run)
    return _apply_joker_spectral(run, "c_ectoplasm")


def _ectoplasm_candidates(run: HeadlessRunState) -> list[int]:
    from games.balatro.env.observation_encoding import MAX_JOKERS

    state = run.public
    penalty = state.ectoplasm_hand_size_penalty
    if (
        type(state.joker_slots) is not int
        or not len(state.jokers) <= state.joker_slots < MAX_JOKERS
        or type(penalty) is not int or penalty < 1
        or type(state.hand_size) is not int or state.hand_size <= penalty
    ):
        raise HeadlessTransitionError("Ectoplasm exceeds the supported Joker or hand capacity")
    eligible = _editionless_pack_joker_indices(state, "Ectoplasm")
    return eligible


def _resolve_ectoplasm(next_run: HeadlessRunState, index: int) -> HeadlessRunState:
    next_state = next_run.public
    penalty = next_state.ectoplasm_hand_size_penalty
    set_owned_joker_edition(next_state, next_state.jokers[index], "Negative", "Ectoplasm")
    next_state.joker_slots += 1
    next_state.hand_size -= penalty
    next_state.ectoplasm_hand_size_penalty += 1
    _record_consumable_use(next_run, "c_ectoplasm", "spectral")
    return next_run


def use_pack_hex_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply Polychrome to a seeded Joker and destroy the other non-Eternal Jokers."""
    _require_pack_spectral_offer(run, option_index, "c_hex", "Hex")
    require_retained_spectral_pack_zones(run)
    return _apply_joker_spectral(run, "c_hex")


def _hex_candidates(run: HeadlessRunState) -> list[int]:
    state = run.public
    eligible = _editionless_pack_joker_indices(state, "Hex")
    if any(type(getattr(joker, "eternal", None)) is not bool for joker in state.jokers):
        raise HeadlessTransitionError("Hex requires exact Eternal Joker flags")
    return eligible


def _resolve_hex(next_run: HeadlessRunState, selected: int) -> HeadlessRunState:
    set_owned_joker_edition(next_run.public, next_run.public.jokers[selected], "Polychrome", "Hex")
    next_run = _destroy_other_non_eternal_jokers(next_run, selected)
    _record_consumable_use(next_run, "c_hex", "spectral")
    return next_run


def _destroy_other_non_eternal_jokers(
    run: HeadlessRunState, selected: int,
) -> HeadlessRunState:
    destroyed = [
        index for index, joker in enumerate(run.public.jokers)
        if index != selected and not joker.eternal
    ]
    for previous_removals, index in enumerate(destroyed):
        run = destroy_inventory_only_joker_exact(run, index - previous_removals)
    return run


def use_pack_ankh_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Copy a seeded Joker after destroying the other non-Eternal Jokers."""
    _require_pack_spectral_offer(run, option_index, "c_ankh", "Ankh")
    require_retained_spectral_pack_zones(run)
    return _apply_joker_spectral(run, "c_ankh")


def _ankh_candidates(run: HeadlessRunState) -> list[int]:
    state = run.public
    if (
        type(state.joker_slots) is not int or state.joker_slots < 2
        or not 0 < len(state.jokers) < state.joker_slots
    ):
        raise HeadlessTransitionError("Ankh requires an owned Joker and a vacant Joker slot")
    if any(type(getattr(joker, "eternal", None)) is not bool for joker in state.jokers):
        raise HeadlessTransitionError("Ankh requires exact Eternal Joker flags")
    if not shop_pricing_vouchers_are_exact(state) or state.shop_inflation_observed is not True:
        raise HeadlessTransitionError("Ankh requires authoritative Joker pricing")
    run.require_joker_order_state()
    eligible = list(range(len(state.jokers)))
    return eligible


def _resolve_ankh(next_run: HeadlessRunState, selected: int) -> HeadlessRunState:
    source = next_run.public.jokers[selected]
    copied = copy_inventory_joker(next_run, source, "Ankh")
    next_run = _destroy_other_non_eternal_jokers(next_run, selected)
    if not ShopTransitionEngine.joker_has_acquisition_capacity(next_run.public, copied):
        raise HeadlessTransitionError("Ankh copy exceeds supported Joker capacity")
    next_run.require_joker_order_state().acquire(copied, next_run.public.jokers)
    next_run.public.jokers.append(copied)
    _record_consumable_use(next_run, "c_ankh", "spectral")
    return next_run


_JOKER_SPECTRAL_EFFECTS = {
    "c_ectoplasm": ("ectoplasm", _ectoplasm_candidates, _resolve_ectoplasm),
    "c_hex": ("hex", _hex_candidates, _resolve_hex),
    "c_ankh": ("ankh_choice", _ankh_candidates, _resolve_ankh),
}


def _apply_joker_spectral(run: HeadlessRunState, key: str) -> HeadlessRunState:
    stream, candidates, resolve = _JOKER_SPECTRAL_EFFECTS[key]
    eligible = _joker_indices_in_creation_order(run, candidates(run))
    result = run.copy()
    selected = eligible[result.rng.pseudorandom_element_index(len(eligible), stream)]
    return resolve(result, selected)


def _require_held_joker_spectral(run: HeadlessRunState, key: str) -> None:
    """All possible resulting inventories must be supported before the private draw."""
    from games.balatro.env.shop_items import owned_joker_metadata
    from games.balatro.env.spectral_inventory import require_valid_held_spectrals

    require_valid_held_spectrals(run)
    run.require_joker_order_state()
    for joker in run.public.jokers:
        owned_joker_metadata(joker, run)
    _, candidates, resolve = _JOKER_SPECTRAL_EFFECTS[key]
    for index in candidates(run):
        possible = resolve(run.copy(), index)
        possible.require_joker_order_state()
        for joker in possible.public.jokers:
            owned_joker_metadata(joker, possible)
        if possible.public.phase == "SELECTING_HAND":
            from games.balatro.env.play_transition import require_supported_play_context

            require_supported_play_context(possible)


def use_pack_black_hole_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply an immediate Black Hole. The pack transition owns choice and cleanup."""
    _require_pack_spectral_offer(run, option_index, "c_black_hole", "Black Hole")
    return _apply_black_hole_effect(run)


def use_celestial_offer_exact(run: HeadlessRunState, key: str) -> HeadlessRunState:
    """Resolve the effect of an offer validated by the pack transition."""
    if not run.consumable_usage_observed or type(run.generated_center_discovered(key)) is not bool:
        raise HeadlessTransitionError("Celestial offer requires exact usage and discovery")
    if key == "c_black_hole":
        return _apply_black_hole_effect(run)
    planet = PLANET_CARDS.get(key.removeprefix("c_").upper())
    if planet is None:
        raise HeadlessTransitionError("Celestial offer is not a canonical Planet")
    level = run.public.hand_levels.get(planet.hand_type)
    if type(level) is not int or level < 1:
        raise HeadlessTransitionError("Planet target hand level is not exact")
    next_run = run.copy()
    _apply_planet_effect(next_run, planet)
    return next_run


def _apply_black_hole_effect(run: HeadlessRunState) -> HeadlessRunState:
    state = run.public
    if state.hand_levels.keys() != {hand.value for hand in PokerHand} or any(
        type(level) is not int or level < 1 for level in state.hand_levels.values()
    ):
        raise HeadlessTransitionError("Black Hole requires exact levels for every poker hand")

    next_run = run.copy()
    BlackHole().use(ConsumableContext(state=next_run.public))
    _record_consumable_use(next_run, "c_black_hole", "spectral")
    return next_run


def _remove_held_card(state, index: int):
    """Remove a held consumable and its own slot before resolving replacement cards."""
    card = state.consumables.pop(index)
    if getattr(card, "edition", None) == "Negative":
        state.consumable_slots -= 1
    return card


def _restore_consumed_center(run: HeadlessRunState, item) -> HeadlessRunState:
    if run.public.consumable_generation_pool_observed:
        return restore_removed_shop_consumables_to_generation_pool(
            run, (item,), retained_offers=run.public.shop_consumables,
        )
    return run


def _consumable_sale_price(run: HeadlessRunState, index: int) -> int:
    from games.balatro.env.card_sale import require_sale_callbacks
    from games.balatro.env.held_consumables import expected_consumable_slots
    from games.balatro.env.shop_consumable_generation_state import (
        forced_held_consumable_price, restored_consumable_generation_pools,
    )
    from games.balatro.env.shop_pricing import held_consumable_sell_cost, shop_inflation_is_exact
    from games.balatro.env.spectral_inventory import require_valid_held_spectrals

    state = run.public
    if state.phase != "SHOP" or state.shop_active is not True or type(state.money) is not int:
        raise HeadlessTransitionError("consumable sale requires an active shop and exact money")
    item = _require_held_consumable(run, index)
    if (
        type(state.consumable_slots) is not int or state.consumable_slots != expected_consumable_slots(state)
        or len(state.consumables) > state.consumable_slots
        or len({id(card) for card in state.consumables}) != len(state.consumables)
        or not shop_inflation_is_exact(state)
    ):
        raise HeadlessTransitionError("consumable sale requires exact inventory and pricing")
    require_sale_callbacks(state)
    require_valid_held_spectrals(run)
    if type(item) is not GeneratedHeldSpectral:
        if not (
            (type(item) is PlanetCard and has_exact_planet_identity(item))
            or (type(item) is GeneratedShopConsumableItem and item.card_type == "Tarot")
        ):
            raise HeadlessTransitionError("unsupported held sale identity")
        center = getattr(item, "center_key", None)
        if (
            type(center) is not str or run.generated_center_discovered(center) is not True
            or getattr(item, "base_cost", None) != 3
        ):
            raise HeadlessTransitionError("consumable sale requires exact discovery and base cost")
        ordinary_price = forced_held_consumable_price(run, center)
        if getattr(item, "edition", None) is None and item.price != ordinary_price:
            raise HeadlessTransitionError("consumable sale price is stale")
        remaining = (*state.consumables[:index], *state.consumables[index + 1:], *state.shop_consumables)
        restored_consumable_generation_pools(run, remaining, (item,))
    return held_consumable_sell_cost(item)


def can_sell_consumable_exact(run: HeadlessRunState, index: int) -> bool:
    try:
        _consumable_sale_price(run, index)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def sell_consumable_exact(run: HeadlessRunState, index: int) -> HeadlessRunState:
    """Selling releases this slot and center without using the card."""
    from games.balatro.env.card_sale import settle_card_sale

    proceeds = _consumable_sale_price(run, index)
    result = run.copy()
    item = _remove_held_card(result.public, index)
    if type(item) is not GeneratedHeldSpectral:
        result = _restore_consumed_center(result, item)
    settle_card_sale(result.public, proceeds)
    return result


def _supported_tarot_key(run: HeadlessRunState, index: int) -> str:
    item = _require_held_consumable(run, index)
    if type(item) is GeneratedShopConsumableItem and item.card_type == "Tarot":
        key = item.center_key
    else:
        key = next((key for key, kind in _SUPPORTED_TAROTS.items() if type(item) is kind), None)
    if key not in _SUPPORTED_TAROTS:
        raise HeadlessTransitionError("held Tarot effect is not exact")
    if key == "c_wheel_of_fortune":
        _wheel_joker_pool(run)
        return key
    if key == "c_judgement":
        _require_judgement_slot(run)
        return key
    if key in _GENERATION_TAROTS or key == "c_fool":
        _supported_generation_tarot(run, key)
        return key
    _validate_economy_tarot(run, key)
    return key


def _supported_generation_tarot(run: HeadlessRunState, key: str) -> None:
    if key in _GENERATION_TAROTS:
        require_held_consumable_generation_authority(run, _GENERATION_TAROTS[key])
        return
    if key == "c_fool":
        state = run.public
        target = state.last_tarot_planet
        if not isinstance(target, str) or target == "c_fool":
            raise HeadlessTransitionError("The Fool requires an exact last Tarot or Planet")
        if type(state.consumable_slots) is not int or len(state.consumables) > state.consumable_slots:
            raise HeadlessTransitionError("The Fool requires an exact inventory slot")
        forced_held_consumable_price(run, target)
        return


def _validate_economy_tarot(run: HeadlessRunState, key: str) -> None:
    if type(run.public.money) is not int:
        raise HeadlessTransitionError("economy Tarot requires exact money")
    if key == "c_temperance":
        from games.balatro.env.shop_pricing import require_current_gift_price

        for joker in run.public.jokers:
            require_current_gift_price(joker)
    if key == "c_temperance" and any(
        type(getattr(joker, "sell_cost", None)) is not int or joker.sell_cost < 0
        for joker in run.public.jokers
    ):
        raise HeadlessTransitionError("Temperance requires exact Joker sell costs")


def _require_judgement_slot(run: HeadlessRunState) -> None:
    if type(run.public.joker_slots) is not int or len(run.public.jokers) >= run.public.joker_slots:
        raise HeadlessTransitionError("Judgement requires a vacant Joker slot")


_ARCANA_BASE_CONVERSION_TAROTS = {
    "c_death": Death,
    "c_moon": Moon,
    "c_star": Star,
    "c_strength": Strength,
    "c_sun": Sun,
    "c_world": World,
}


ARCANA_THREE_TARGET_TAROTS = frozenset({"c_moon", "c_star", "c_sun", "c_world"})


ARCANA_TWO_TARGET_TAROTS = frozenset({
    *_ARCANA_BASE_CONVERSION_TAROTS, "c_empress", "c_hanged_man", "c_heirophant", "c_magician",
})


_ENHANCEMENT_TAROTS = {
    "c_chariot": Chariot,
    "c_devil": Devil,
    "c_empress": Empress,
    "c_heirophant": Hierophant,
    "c_justice": Justice,
    "c_lovers": Lovers,
    "c_magician": Magician,
    "c_tower": Tower,
}


ARCANA_TARGETED_TAROTS = {
    **_ARCANA_BASE_CONVERSION_TAROTS,
    **_ENHANCEMENT_TAROTS,
    "c_hanged_man": HangedMan,
}


def _is_exact_tarot_target(card: BalatroCard, *, allow_debuffed: bool = False) -> bool:
    return (
        (card.is_stone or card.enhancement in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS)
        and card.edition in EXACT_PLAYING_CARD_EDITIONS and card.seal in EXACT_PLAYING_CARD_SEALS
        and permanent_bonus_is_exact(card) and (allow_debuffed or not card.debuffed) and not card.forced_selection
    )


def _require_tarot_enhancement_deck(run: HeadlessRunState, key: str) -> None:
    if key in {"c_justice", "c_tower"} and not run.has_bounded_base_copy_order(run.require_playing_card_order()):
        raise HeadlessTransitionError(f"{ARCANA_TARGETED_TAROTS[key]().name} requires a supported physical deck")


def _death_history_unknown_or_played(card: BalatroCard) -> bool:
    return card.played_this_ante_observed is not True or card.played_this_ante is not False


def _require_tarot_base_conversion(
    run: HeadlessRunState, key: str, cards: list[BalatroCard], *, allow_active_pillar: bool = False,
) -> None:
    if (run.pillar_debuff_snapshot is not None and not allow_active_pillar) or any(
        card.rank not in _OUIJA_RANKS or card.suit not in _SPECTRAL_CREATION_SUITS for card in cards
    ):
        raise HeadlessTransitionError("Tarot base conversion target is not exact")
    if key == "c_death" and any(_death_history_unknown_or_played(card) for card in cards):
        raise HeadlessTransitionError("Death requires authoritative unplayed target history")


def _require_hanged_man_targets(
    run: HeadlessRunState, cards: list[BalatroCard], *, allow_active_pillar: bool = False,
    possible_hidden_glass: bool = False,
) -> None:
    shatters = possible_hidden_glass or any(card.enhancement == "Glass" for card in cards)
    reacts = any(isinstance(joker, (CanioJoker, GlassJoker)) for joker in run.public.jokers)
    if shatters or reacts:
        _require_destruction_callbacks(run, "Hanged Man")

    if run.pillar_debuff_snapshot is not None and not allow_active_pillar:
        raise HeadlessTransitionError("Hanged Man destruction callbacks are not owned")


def use_pack_targeted_tarot_exact(
    run: HeadlessRunState, key: str, target_index: int, *,
    second_target_index: int | None = None, third_target_index: int | None = None,
) -> HeadlessRunState:
    """Apply a verified targeted Tarot within the retained deck lifecycle."""
    if run.public.phase not in {"TAROT_PACK", "SPECTRAL_PACK"} or key not in ARCANA_TARGETED_TAROTS:
        raise HeadlessTransitionError("Targeted Arcana use is outside the exact boundary")
    if run.consumable_usage_observed is not True or type(run.generated_center_discovered(key)) is not bool:
        raise HeadlessTransitionError("Arcana Tarot requires exact usage and discovery")
    _require_pack_hand_target(run, target_index, "Arcana Tarot")
    indices = (target_index,)
    if second_target_index is not None:
        _require_pack_hand_target(run, second_target_index, "Arcana Tarot")
        if key not in ARCANA_TWO_TARGET_TAROTS or second_target_index <= target_index:
            raise HeadlessTransitionError("Arcana Tarot requires distinct targets in hand order")
        indices = (target_index, second_target_index)
    if third_target_index is not None:
        _require_pack_hand_target(run, third_target_index, "Arcana Tarot")
        if (
            key not in ARCANA_THREE_TARGET_TAROTS or second_target_index is None
            or third_target_index <= second_target_index
        ):
            raise HeadlessTransitionError("Arcana suit conversion requires three distinct targets in hand order")
        indices += (third_target_index,)
    targets = [run.public.hand[index] for index in indices]
    effect = ARCANA_TARGETED_TAROTS[key]()
    if (key in ARCANA_TWO_TARGET_TAROTS or key == "c_lovers") and not effect.can_use(
        ConsumableContext(state=run.public, cards=targets)
    ):
        raise HeadlessTransitionError("Arcana Tarot cannot affect the selected cards")
    if not all(_is_exact_tarot_target(card) for card in targets):
        raise HeadlessTransitionError("Arcana Tarot target variant is not exact")
    _require_tarot_enhancement_deck(run, key)

    bounded_base = False
    if key in _ARCANA_BASE_CONVERSION_TAROTS or key == "c_hanged_man":
        order = run.require_playing_card_order()
        bounded_base = run.has_bounded_base_copy_order(order)
    if key in _ARCANA_BASE_CONVERSION_TAROTS:
        _require_tarot_base_conversion(run, key, targets)
        if run.pack_return_phase == "SHOP" and not bounded_base:
            raise HeadlessTransitionError("paid Arcana conversion requires exact base and copy order")

    if key == "c_hanged_man":
        _require_hanged_man_targets(run, targets)

    next_run = run.copy()
    state = next_run.public
    if key in _ARCANA_BASE_CONVERSION_TAROTS:
        retain_original_suit_nominals(next_run.require_playing_card_order(), next_run.removed_original_cards)
    copied_targets = [state.hand[index] for index in indices]
    if key == "c_hanged_man":
        remove_retained_hand_cards(
            next_run, copied_targets, spectral=False,
            track_original_removals=bounded_base or run.pack_return_phase == "SHOP",
        )
    else:
        effect.use(ConsumableContext(state=state, cards=copied_targets))
    if (
        key in _ARCANA_BASE_CONVERSION_TAROTS and bounded_base
        and not next_run.has_bounded_base_copy_order(next_run.playing_card_order)
    ):
        next_run.record_original_card_changes()
    if key in _ARCANA_BASE_CONVERSION_TAROTS and (next_run.removed_original_cards or next_run.original_card_changes):
        next_run.require_playing_card_order()
    _record_tarot_use(next_run, key)
    return next_run


def use_arcana_tarot_exact(run: HeadlessRunState, key: str) -> HeadlessRunState:
    """Resolve a verified immediate Tarot without occupying a held slot."""
    if key not in _SUPPORTED_TAROTS:
        raise HeadlessTransitionError("Arcana Tarot effect is outside the exact immediate-use boundary")
    if run.consumable_usage_observed is not True or type(run.generated_center_discovered(key)) is not bool:
        raise HeadlessTransitionError("Arcana Tarot requires exact usage and discovery")
    if key in _ECONOMY_TAROTS:
        _validate_economy_tarot(run, key)
    elif key == "c_judgement":
        _require_judgement_slot(run)
    elif key == "c_wheel_of_fortune":
        _wheel_joker_pool(run)
    else:
        state = run.public
        if type(state.consumable_slots) is not int or len(state.consumables) >= state.consumable_slots:
            raise HeadlessTransitionError("Arcana generation requires free held capacity")
        _supported_generation_tarot(run, key)
    next_run = _apply_tarot_effect(run.copy(), key, occupied=frozenset(run.pack_choices))
    _record_tarot_use(next_run, key)
    return next_run


def validate_held_pack_aura_target(run: HeadlessRunState, index: int, target: int) -> None:
    """Validate the pack action without sampling a future edition."""
    item = _require_held_consumable(run, index, targeted_pack_use=True)
    if type(item) is not GeneratedHeldSpectral or item.center_key != "c_aura":
        raise HeadlessTransitionError("held Aura requires its exact inventory slot")
    require_retained_spectral_pack_zones(run)
    _require_aura_target(run, target)


def _spend_targeted_spectral(
    run: HeadlessRunState, index: int, key: str, target: int,
) -> HeadlessRunState:
    if key == "c_aura":
        result = _apply_aura(run, target)
    elif key == "c_cryptid":
        result = _apply_cryptid(run, target)
    else:
        result = _apply_seal(run, key, target)
    _remove_held_card(result.public, index)
    return result


def use_held_pack_targeted_consumable_exact(
    run: HeadlessRunState, index: int, target_index: int, *,
    second_target_index: int | None = None, third_target_index: int | None = None,
) -> HeadlessRunState:
    """Consume a held card without taking an offer from the open pack."""
    if run.public.phase not in {"TAROT_PACK", "SPECTRAL_PACK"}:
        raise HeadlessTransitionError("held targeted consumable requires an open pack hand")
    item = _require_held_consumable(run, index, targeted_pack_use=True)
    if type(item) is GeneratedHeldSpectral:
        if second_target_index is not None or third_target_index is not None:
            raise HeadlessTransitionError("Held Spectral requires exactly one target")
        require_retained_spectral_pack_zones(run)
        return _spend_targeted_spectral(run, index, item.center_key, target_index)
    next_run = use_pack_targeted_tarot_exact(
        run, item.center_key, target_index,
        second_target_index=second_target_index, third_target_index=third_target_index,
    )
    consumed = _remove_held_card(next_run.public, index)
    next_run.held_arcana_target_selection = None
    return _restore_consumed_center(next_run, consumed)


_HELD_FACE_EDITS = ARCANA_THREE_TARGET_TAROTS | {"c_strength"}
_HELD_TWO_TARGET_TAROTS = frozenset({"c_death", "c_empress", "c_hanged_man", "c_heirophant", "c_magician", "c_strength"})
_HELD_TARGETED_TAROTS = _HELD_TWO_TARGET_TAROTS | ARCANA_THREE_TARGET_TAROTS | {
    "c_chariot", "c_devil", "c_justice", "c_lovers", "c_tower",
}
_HELD_TAROT_BOSSES = REQUIREMENT_ONLY_BOSS_NAMES | {
    "The Manacle", "The Needle", "The Water", "The Flint", "The Tooth", "The Psychic",
    "The Eye", "The Mouth", "The Arm", "The Hook", "The Plant", "Verdant Leaf", *FACING_BOSS_NAMES,
}


def _apply_held_tarot_card_effect(
    effect: TarotCard, context: ConsumableContext, *, run: HeadlessRunState | None = None,
) -> ConsumableContext:
    result = effect.use(context)
    if (
        run is not None and type(effect) in _ARCANA_BASE_CONVERSION_TAROTS.values()
        and not run.has_bounded_base_copy_order(run.playing_card_order)
    ):
        run.record_original_card_changes()
    if getattr(context.state.blind, "type", None) is not BlindType.BOSS or isinstance(effect, HangedMan):
        return result
    if context.state.blind.disabled:
        return result
    if context.state.boss_name in STATIC_SUIT_DEBUFF_BOSS_NAMES:
        refresh_static_suit_boss_card_debuffs(context.state, context.cards)
    elif context.state.boss_name == "The Pillar":
        refresh_pillar_card_debuffs(context.cards, run=run)
    elif context.state.boss_name == "The Plant":
        refresh_plant_face_debuffs(context.state, context.cards)
    return result


def _require_held_tarot_context(run: HeadlessRunState, index: int) -> GeneratedShopConsumableItem:
    item = _require_held_consumable(run, index)
    state = run.public
    blind_type = getattr(state.blind, "type", None)
    suit_boss = blind_type is BlindType.BOSS and state.boss_name in STATIC_SUIT_DEBUFF_BOSS_NAMES
    pillar = blind_type is BlindType.BOSS and state.boss_name == "The Pillar"
    supported_boss = suit_boss or pillar or (blind_type is BlindType.BOSS and state.boss_name in _HELD_TAROT_BOSSES)
    if (
        state.phase != "SELECTING_HAND" or state.deck_name != "RED" or state.stake_name != "WHITE"
        or (blind_type not in {BlindType.SMALL, BlindType.BIG} and not supported_boss)
        or (getattr(state.blind, "disabled", False) and not suit_boss)
        or getattr(state.blind, "tag_key", None) is not None
        or getattr(state.blind, "modifiers", ()) or type(item) is not GeneratedShopConsumableItem
        or item.card_type != "Tarot" or item.center_key not in _HELD_TARGETED_TAROTS
        or (pillar and run.pillar_debuff_snapshot is None)
        or type(run.generated_center_discovered(item.center_key)) is not bool
    ):
        raise HeadlessTransitionError("held targeted Tarot requires an exact consumable and supported active blind")
    if supported_boss:
        from games.balatro.env.play_transition import require_supported_play_context

        require_supported_play_context(run)
    require_exact_selecting_hand_zones(run)
    _require_tarot_enhancement_deck(run, item.center_key)
    return item


def _supports_concealed_tarot(run: HeadlessRunState, key: str) -> bool:
    state = run.public
    if (
        getattr(state.blind, "type", None) is not BlindType.BOSS
        or state.boss_name not in FACING_BOSS_NAMES or run.wheel_flipped is None
    ):
        return False

    if key not in _ENHANCEMENT_TAROTS:
        # A back can be any original or copy. Missing creation history
        # rules out this commitment without suppressing exact visible uses.
        order = run.require_playing_card_order()
        if run.pillar_debuff_snapshot is not None or any(card.live_id is not None for card in order):
            return False
        try:
            require_original_suit_nominals_for_bounded_base(order, run.removed_original_cards)
        except HeadlessTransitionError:
            return False

    def possible_on_back(predicate):
        # All cards are accounted for by the zone guard. Subtract only
        # publicly identified positions, never a private draw or hand slot.
        total = sum(predicate(card) for card in state.owned_deck)
        visible = sum(predicate(card) for card in state.hand + state.discard_pile if not card.face_down)
        return total != visible

    if key == "c_death":
        return not possible_on_back(_death_history_unknown_or_played)
    if key == "c_hanged_man":
        try:
            _require_hanged_man_targets(
                run, [], possible_hidden_glass=possible_on_back(lambda card: card.enhancement == "Glass"),
            )
        except HeadlessTransitionError:
            return False
        return True
    return key in _ENHANCEMENT_TAROTS or key in _HELD_FACE_EDITS


def _require_held_tarot_targets(
    run: HeadlessRunState, item: GeneratedShopConsumableItem, target_indices: tuple[int, ...],
) -> TarotCard:
    state = run.public
    boss = state.boss_name if state.blind.type is BlindType.BOSS else None
    maximum = 1
    if item.center_key in _HELD_TWO_TARGET_TAROTS:
        maximum = 2
    elif item.center_key in ARCANA_THREE_TARGET_TAROTS:
        maximum = 3
    if (
        type(target_indices) is not tuple or not 1 <= len(target_indices) <= maximum
        or any(type(target) is not int for target in target_indices)
        or tuple(sorted(set(target_indices))) != target_indices
    ):
        raise HeadlessTransitionError("Held Tarot requires distinct targets in hand order")
    if item.center_key == "c_death" and len(target_indices) != 2:
        raise HeadlessTransitionError("Held Tarot target is not exact: Death requires two cards")
    if (
        all(0 <= i < len(state.hand) for i in target_indices)
        and any(state.hand[i].face_down for i in target_indices)
        and _supports_concealed_tarot(run, item.center_key)
    ):
        run.validate_unplayed_markers()
        return ARCANA_TARGETED_TAROTS[item.center_key]()
    for target in target_indices:
        _require_visible_hand_target(run, target, "Held Tarot")
    cards = [state.hand[target] for target in target_indices]
    effect = ARCANA_TARGETED_TAROTS[item.center_key]()
    # Enhancement changes commit without previewing the Stone's hidden base.
    # The Plant then checks the new ability on the authoritative card.
    if boss == "The Plant" and item.center_key not in _ENHANCEMENT_TAROTS and any(card.is_stone for card in cards):
        raise HeadlessTransitionError("Plant held Tarot does not own changes to a concealed Stone base")
    allow_debuffed = boss in STATIC_SUIT_DEBUFF_BOSS_NAMES or boss in {"The Pillar", "The Plant", "Verdant Leaf"}
    if not all(
        _is_exact_tarot_target(card, allow_debuffed=allow_debuffed) for card in cards
    ) or not effect.can_use(
        ConsumableContext(state=state, cards=cards)
    ):
        raise HeadlessTransitionError("Held Tarot target is not exact")
    return effect


def use_held_targeted_tarot_exact(
    run: HeadlessRunState, index: int, target_indices: tuple[int, ...],
) -> HeadlessRunState:
    """Apply an admitted held Tarot without changing the active blind mechanic."""
    item = _require_held_tarot_context(run, index)
    effect = _require_held_tarot_targets(run, item, target_indices)
    state = run.public
    cards = [state.hand[target] for target in target_indices]
    pillar = state.blind.type is BlindType.BOSS and state.boss_name == "The Pillar"
    converts_base = item.center_key in _ARCANA_BASE_CONVERSION_TAROTS
    destroys_cards = item.center_key == "c_hanged_man"
    if converts_base:
        _require_tarot_base_conversion(run, item.center_key, cards, allow_active_pillar=pillar)
    if destroys_cards:
        _require_hanged_man_targets(run, cards, allow_active_pillar=pillar)
        if len(cards) == len(state.hand):
            raise HeadlessTransitionError("Held Hanged Man requires a card remaining for the tactical phase")
    if (converts_base or destroys_cards) and not run.has_bounded_base_copy_order(run.require_playing_card_order()):
        raise HeadlessTransitionError("Held Tarot deck change requires exact base and copy order")
    next_run = run.copy()
    next_state = next_run.public
    consumed = _remove_held_card(next_state, index)
    if converts_base:
        retain_original_suit_nominals(next_run.require_playing_card_order(), next_run.removed_original_cards)
    copied_targets = [next_state.hand[target] for target in target_indices]
    if not destroys_cards and any(card.face_down for card in copied_targets):
        # The first flip clears wheel_flipped. The second restores the back
        # without restoring membership, even on repeated use at the same slot.
        selected = {id(card) for card in copied_targets}
        next_run.wheel_flipped[:] = [card for card in next_run.wheel_flipped if id(card) not in selected]
    if destroys_cards:
        remove_retained_hand_cards(next_run, copied_targets, spectral=False, track_original_removals=True)
    else:
        _apply_held_tarot_card_effect(
            effect, ConsumableContext(state=next_state, cards=copied_targets), run=next_run,
        )
    if (converts_base or destroys_cards) and not next_run.has_bounded_base_copy_order(next_run.require_playing_card_order()):
        raise HeadlessTransitionError("Held Tarot deck change exceeds supported next-play deck composition")
    _record_tarot_use(next_run, item.center_key)
    return _restore_consumed_center(next_run, consumed)


def _face_up_consumable_target(card: BalatroCard) -> bool:
    return card.facing_observed and not card.face_down


def _previewable_consumable_target(card: BalatroCard) -> bool:
    return _face_up_consumable_target(card) and not card.is_stone


@dataclass
class _ObservedHeldConsumable(Consumable):
    """Separate safe previews from actions that need a fresh observation after use."""

    effect: TarotCard | SpectralCard
    target_groups: tuple[tuple[int, ...], ...]
    price: int = 3
    discovered: bool | None = None
    fool_copy: GeneratedShopConsumableItem | PlanetCard | None = None
    unscored_groups: tuple[tuple[int, ...], ...] = ()
    concealed_positions: tuple[int, ...] = ()

    @property
    def name(self) -> str:
        return self.effect.name

    @property
    def category(self) -> str:
        return self.effect.category

    def can_use(self, context: ConsumableContext) -> bool:
        if isinstance(self.effect, Fool):
            return (
                not context.cards and self.fool_copy is not None
                and context.state.last_tarot_planet == self.fool_copy.center_key
                and len(context.state.consumables) <= context.state.consumable_slots
            )
        positions = {id(card): index for index, card in enumerate(context.state.hand)}
        indices = tuple(positions.get(id(card), -1) for card in context.cards)
        return (
            indices in self.target_groups
            and all(_previewable_consumable_target(card) for card in context.cards)
            and self.effect.can_use(context)
        )

    def use(self, context: ConsumableContext) -> ConsumableContext:
        if type(self.effect) in _RANDOM_TACTICAL_TAROTS.values():
            raise HeadlessTransitionError("random Tarot effects require a committed tactical action")
        if isinstance(self.effect, Fool):
            if not self.can_use(context):
                raise HeadlessTransitionError("The Fool requires its observed copy target")
            # The planner removes the used consumable after applying its effect.
            created = deepcopy(self.fool_copy)
            context.state.consumables.append(created)
            context.state.last_tarot_planet = "c_fool"
            context.data["copy"] = created
            return context
        if self.target_groups != ((),) and not self.can_use(context):
            kind = "Spectral" if isinstance(self.effect, SpectralCard) else "Tarot"
            raise HeadlessTransitionError(f"preview requires currently visible {kind} targets")
        if isinstance(self.effect, SpectralCard):
            return self.effect.use(context)
        return _apply_held_tarot_card_effect(self.effect, context)

    def get_target_cards(self, state) -> list[list[BalatroCard]]:
        return [
            [state.hand[index] for index in group]
            for group in self.target_groups
            if all(index < len(state.hand) and _previewable_consumable_target(state.hand[index]) for index in group)
        ]


    def get_unscored_target_cards(self, state) -> list[list[BalatroCard]]:
        """Return commitments only. Concealed bases and private rolls cannot be previewed."""
        choices = []
        for group in self.unscored_groups:
            if any(index >= len(state.hand) for index in group):
                continue
            cards = [state.hand[index] for index in group]
            if not all(
                (card.face_down and state.unplayed_cards is not None)
                if i in self.concealed_positions else _face_up_consumable_target(card)
                for i, card in zip(group, cards, strict=True)
            ):
                continue
            if not group or isinstance(self.effect, Cryptid):
                choices.append(cards)
            elif isinstance(self.effect, Aura):
                if cards[0].edition is None:
                    choices.append(cards)
            elif any(card.face_down or card.is_stone for card in cards):
                choices.append(cards)
        return choices


def _require_held_hand_effect(run: HeadlessRunState, item: GeneratedHeldSpectral) -> None:
    key = item.center_key
    if key not in HELD_HAND_SPECTRALS:
        raise HeadlessTransitionError("unsupported held hand effect")
    if run.public.phase == "SELECTING_HAND":
        _require_active_spectral(run, item)
        if run.public.blind.type not in {BlindType.SMALL, BlindType.BIG}:
            raise HeadlessTransitionError("held hand effect requires an ordinary blind")
    elif run.public.phase in {"TAROT_PACK", "SPECTRAL_PACK"}:
        require_retained_spectral_pack_zones(run)
    elif run.public.phase != "SHOP" or (key not in _JOKER_SPECTRALS and key != "c_wraith"):
        raise HeadlessTransitionError("held Spectral requires a hand")
    if key == "c_wraith":
        _require_held_wraith_outcomes(run)
        return
    if key in _JOKER_SPECTRALS:
        _require_held_joker_spectral(run, key)
        return
    if not run.has_bounded_base_copy_order(run.require_playing_card_order()):
        raise HeadlessTransitionError("held hand effect requires retained card order")
    if key in _CONVERSION_SPECTRALS:
        _require_conversion_spectral(run, key)
    elif key == "c_immolate":
        _require_immolate(run)
    else:
        _require_creation_spectral(run, key)


def _spend_hand_spectral(run: HeadlessRunState, index: int, item: GeneratedHeldSpectral) -> HeadlessRunState:
    _require_held_hand_effect(run, item)
    key = item.center_key
    if key == "c_wraith":
        result = _apply_wraith_effect(run)
    elif key in _JOKER_SPECTRALS:
        result = _apply_joker_spectral(run, key)
    elif key in _CONVERSION_SPECTRALS:
        result = _apply_conversion_spectral(run, key)
    elif key == "c_immolate":
        result = _apply_immolate(run)
    else:
        result = _apply_creation_spectral(run, key)
    _remove_held_card(result.public, index)
    return result


def _require_active_spectral(run: HeadlessRunState, item: GeneratedHeldSpectral) -> None:
    from games.balatro.env.play_transition import require_supported_play_context
    from games.balatro.env.spectral_inventory import require_valid_held_spectrals

    if (
        run.public.deck_name != "RED" or run.public.stake_name != "WHITE"
        or run.consumable_usage_observed is not True
    ):
        raise HeadlessTransitionError("active targeting requires a supported held Spectral")
    require_valid_held_spectrals(run)
    require_supported_play_context(run)


def expose_held_spectrals_to_tactical_policy(run: HeadlessRunState, observation) -> None:
    """Use public positions only. Stone can be selected without previewing its base."""
    for index, item in enumerate(run.public.consumables):
        if type(item) is not GeneratedHeldSpectral:
            continue
        try:
            _require_held_consumable(run, index)
            if item.center_key in HELD_HAND_SPECTRALS:
                _require_held_hand_effect(run, item)
                observation.consumables[index] = _ObservedHeldConsumable(
                    HELD_HAND_SPECTRALS[item.center_key](), (), item.price, item.discovered,
                    unscored_groups=((),),
                )
                continue
            if item.center_key not in HELD_TARGETED_SPECTRALS:
                continue
            _require_active_spectral(run, item)
        except HeadlessTransitionError:
            continue
        effect = HELD_TARGETED_SPECTRALS[item.center_key]()
        previews = []
        commitments = []
        for i, card in enumerate(observation.hand):
            if not _face_up_consumable_target(card):
                continue
            if isinstance(effect, Aura) and card.edition is not None:
                continue
            if isinstance(effect, Cryptid):
                try:
                    _require_cryptid_target(run, i)
                except HeadlessTransitionError:
                    continue
            if card.is_stone or isinstance(effect, (Aura, Cryptid)):
                commitments.append((i,))
            else:
                previews.append((i,))
        if previews or commitments:
            observation.consumables[index] = _ObservedHeldConsumable(
                effect, tuple(previews), item.price, item.discovered,
                unscored_groups=tuple(commitments),
            )


def use_tactical_targeted_consumable_exact(
    run: HeadlessRunState, index: int, target_indices: tuple[int, ...],
) -> HeadlessRunState:
    item = _require_held_consumable(run, index)
    if type(item) is PlanetCard:
        raise HeadlessTransitionError("held Planet does not accept playing-card targets")
    if type(item) is GeneratedHeldSpectral:
        if len(target_indices) != 1:
            raise HeadlessTransitionError("Held Spectral requires exactly one target")
        _require_active_spectral(run, item)
        return _spend_targeted_spectral(run, index, item.center_key, target_indices[0])
    return use_held_targeted_tarot_exact(run, index, target_indices)


def _require_tactical_no_target_tarot(run: HeadlessRunState, index: int) -> None:
    item = _require_held_consumable(run, index)
    if (
        run.public.phase != "SELECTING_HAND" or type(item) is not GeneratedShopConsumableItem
        or item.card_type != "Tarot" or item.center_key not in _TACTICAL_NO_TARGET_TAROTS
    ):
        raise HeadlessTransitionError("tactical use requires a supported held Tarot without playing-card targets")
    from games.balatro.env.play_transition import require_supported_play_context

    require_supported_play_context(run)


def use_tactical_no_target_consumable_exact(run: HeadlessRunState, index: int) -> HeadlessRunState:
    item = _require_held_consumable(run, index)
    if type(item) is PlanetCard and run.public.phase == "SELECTING_HAND":
        return use_planet_exact(run, index)
    if type(item) is GeneratedHeldSpectral and run.public.phase == "SELECTING_HAND":
        return _spend_hand_spectral(run, index, item)
    return use_tactical_no_target_tarot_exact(run, index)


def use_tactical_no_target_tarot_exact(run: HeadlessRunState, index: int) -> HeadlessRunState:
    """Consume a verified no-target Tarot during an active hand."""
    _require_tactical_no_target_tarot(run, index)
    return use_supported_consumable_exact(run, index)


def expose_held_tarot_to_tactical_policy(run: HeadlessRunState, observation) -> None:
    """Publish only held Tarot targets the exact transition can execute."""
    positions = {id(card): index for index, card in enumerate(observation.hand)}
    for index, item in enumerate(run.public.consumables):
        if (
            type(item) is not GeneratedShopConsumableItem or item.card_type != "Tarot"
        ):
            continue
        if item.center_key in _TACTICAL_NO_TARGET_TAROTS:
            fool_copy = None
            try:
                if item.center_key in _RANDOM_TACTICAL_TAROTS:
                    # Availability must not depend on the next private RNG draw.
                    _require_tactical_no_target_tarot(run, index)
                    _supported_tarot_key(run, index)
                else:
                    preview = use_tactical_no_target_tarot_exact(run, index)
                    if item.center_key == "c_fool":
                        fool_copy = preview.public.consumables[-1]
            except HeadlessTransitionError:
                continue
            effect = _TACTICAL_NO_TARGET_TAROTS[item.center_key]()
            observation.consumables[index] = _ObservedHeldConsumable(
                effect, ((),), item.price, item.discovered,
                fool_copy=fool_copy,
            )
            continue
        if item.center_key not in _HELD_TARGETED_TAROTS:
            continue
        effect = ARCANA_TARGETED_TAROTS[item.center_key]()
        try:
            _require_held_tarot_context(run, index)
            if run.public.consumable_generation_pool_observed:
                held = run.public.consumables
                restored_consumable_generation_pools(
            run, (*held[:index], *held[index + 1:], *run.public.shop_consumables), (item,),
        )
            if observation.unplayed_cards is not None:
                run.validate_unplayed_markers()
        except HeadlessTransitionError:
            continue
        supports_backs = _supports_concealed_tarot(run, item.center_key)
        validate_without_trial = item.center_key in _ENHANCEMENT_TAROTS or supports_backs
        # Hanged Man can remove a visible Stone without exposing its base
        # identity. Keep the full removal trial and offer no score preview.
        selectable = (
            _face_up_consumable_target
            if validate_without_trial or item.center_key == "c_hanged_man"
            else _previewable_consumable_target
        )
        concealed = ()
        if observation.unplayed_cards is not None and supports_backs:
            concealed = tuple(i for i, card in enumerate(observation.hand) if card.face_down)
        candidates = [
            tuple(positions[id(card)] for card in group) for group in effect.get_target_cards(observation)
            if all(positions[id(card)] in concealed or selectable(card) for card in group)
        ]
        if not candidates:
            continue
        groups: list[tuple[int, ...]] = []
        unscored: list[tuple[int, ...]] = []
        rejected_targets: set[int] = set()
        for indices in candidates:
            if any(target in rejected_targets for target in indices):
                continue
            try:
                if supports_backs and item.center_key in {"c_death", "c_hanged_man"}:
                    visible = [observation.hand[i] for i in indices if i not in concealed]
                    if item.center_key == "c_death":
                        if any(_death_history_unknown_or_played(card) for card in visible):
                            continue
                    else:
                        if len(indices) == len(observation.hand):
                            continue
                        _require_hanged_man_targets(run, visible)
                if any(i in concealed for i in indices):
                    unscored.append(indices)
                    continue
                if validate_without_trial:
                    _require_held_tarot_targets(run, item, indices)
                else:
                    # Other edits and removals still need the post-use deck check.
                    use_held_targeted_tarot_exact(run, index, indices)
            except HeadlessTransitionError:
                if len(indices) == 1:
                    rejected_targets.add(indices[0])
                continue
            if any(observation.hand[i].is_stone for i in indices):
                unscored.append(indices)
            else:
                groups.append(indices)
        if groups or unscored:
            observation.consumables[index] = _ObservedHeldConsumable(
                effect, tuple(groups), item.price, item.discovered,
                unscored_groups=tuple(unscored), concealed_positions=concealed,
            )


def use_supported_consumable_exact(run: HeadlessRunState, index: int) -> HeadlessRunState:
    held = _require_held_consumable(run, index)
    if type(held) is GeneratedHeldSpectral:
        if held.center_key in HELD_HAND_SPECTRALS:
            return _spend_hand_spectral(run, index, held)
        raise HeadlessTransitionError("held Spectral effect requires a selected hand target")
    if type(held) is PlanetCard:
        return use_planet_exact(run, index)
    key = _supported_tarot_key(run, index)
    next_run = run.copy()
    item = _remove_held_card(next_run.public, index)
    occupied = frozenset(run.pack_choices) if run.public.phase == "TAROT_PACK" else frozenset()
    next_run = _apply_tarot_effect(next_run, key, occupied=occupied)
    _record_tarot_use(next_run, key)
    return _restore_consumed_center(next_run, item)


def _apply_tarot_effect(
    next_run: HeadlessRunState, key: str, *, occupied: frozenset[str] = frozenset(),
) -> HeadlessRunState:
    if key == "c_fool":
        next_run = generate_forced_held_consumables(next_run, next_run.public.last_tarot_planet)
    elif key == "c_judgement":
        next_run = acquire_generated_owned_joker(
            generate_ordinary_shop_joker_descriptor(next_run, key_append="jud"),
        )
    elif key == "c_wheel_of_fortune":
        pool = _wheel_joker_pool(next_run)
        stream = "wheel_of_fortune"
        normal = normal_probability_multiplier(next_run.public, event="Wheel")
        if next_run.rng.random(stream) < normal / 4:
            target = pool[next_run.rng.pseudorandom_element_index(len(pool), stream)]
            edition = edition_from_roll(next_run.rng.random(stream), 25, allow_negative=False)
            if edition is not None:
                set_owned_joker_edition(next_run.public, target, edition, "Wheel")
    elif key in _GENERATION_TAROTS:
        # The used card leaves its slot before creation and remains in use
        # until the queued draws finish, so its center stays suppressed.
        state = next_run.public
        for _ in range(min(2, state.consumable_slots - len(state.consumables))):
            if key == "c_emperor":
                next_run = generate_held_tarot(next_run, key_append="emp", occupied=occupied)
            else:
                next_run = generate_high_priestess_planet(next_run, occupied=occupied)
    else:
        _ECONOMY_TAROTS[key]().use(ConsumableContext(state=next_run.public))
    return next_run


def _record_tarot_use(run: HeadlessRunState, key: str) -> None:
    _record_consumable_use(run, key, "tarot")
    for joker in run.public.jokers:
        if type(joker) is FortuneTellerJoker:
            joker.mult = run.consumable_usage_totals["tarot"]


def _require_held_wraith_outcomes(run: HeadlessRunState) -> None:
    """Validate public possibilities without sampling the private center or edition."""
    from games.balatro.env.play_transition import require_supported_play_context
    from games.balatro.env.shop_generation import validate_joker_generation_boundary
    from games.balatro.env.shop_generation_state import eligible_joker_keys_from_state, joker_center_cost_from_state
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor
    from games.balatro.env.spectral_inventory import require_valid_held_spectrals

    require_valid_held_spectrals(run)
    _require_wraith_capacity(run)
    validate_joker_generation_boundary(run, "wra")
    run.require_joker_order_state()
    centers = eligible_joker_keys_from_state(run, 3) or ("j_joker",)
    for center in centers:
        cost = joker_center_cost_from_state(run, 3, center)
        rarity = 1 if center == "j_joker" else 3
        for edition in (None, "Foil", "Holographic", "Polychrome", "Negative"):
            descriptor = OrdinaryShopJokerDescriptor(run, center, rarity, cost, edition, 0)
            possible = acquire_generated_owned_joker(descriptor)
            possible.public.money = 0
            if run.public.phase == "SELECTING_HAND":
                require_supported_play_context(possible)


def use_pack_wraith_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply an immediate Wraith. The pack transition owns choice and cleanup."""
    _require_pack_spectral_offer(run, option_index, "c_wraith", "Wraith")
    return _apply_wraith_effect(run)


def use_pack_soul_exact(run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    """Apply The Soul's immediate Legendary acquisition."""
    _require_pack_spectral_offer(run, option_index, "c_soul", "The Soul")
    return _apply_soul_effect(run)


def _apply_soul_effect(run: HeadlessRunState) -> HeadlessRunState:
    state = run.public
    if type(state.joker_slots) is not int or len(state.jokers) >= state.joker_slots:
        raise HeadlessTransitionError("The Soul requires a vacant Joker slot")
    require_held_spectral_authority(run)
    descriptor = generate_ordinary_shop_joker_descriptor(run, key_append="sou", forced_rarity=4)
    if descriptor.rarity != 4:
        raise HeadlessTransitionError("The Soul requires an exact Legendary result")
    next_run = acquire_generated_owned_joker(descriptor)
    _record_consumable_use(next_run, "c_soul", "spectral")
    return next_run


def _require_wraith_capacity(run: HeadlessRunState) -> None:
    state = run.public
    if type(state.joker_slots) is not int or len(state.jokers) >= state.joker_slots:
        raise HeadlessTransitionError("Wraith requires a vacant Joker slot")
    if type(state.money) is not int:
        raise HeadlessTransitionError("Wraith requires exact money")
    require_held_spectral_authority(run)


def _apply_wraith_effect(run: HeadlessRunState) -> HeadlessRunState:
    _require_wraith_capacity(run)
    descriptor = generate_ordinary_shop_joker_descriptor(run, key_append="wra", forced_rarity=3)
    next_run = acquire_generated_owned_joker(descriptor)
    next_run.public.money = 0
    _record_consumable_use(next_run, "c_wraith", "spectral")
    return next_run


def _can_use_supported_consumable(run: HeadlessRunState, index: int) -> bool:
    try:
        item = _require_held_consumable(run, index)
        if type(item) is PlanetCard:
            validate_use_planet_exact(run, index)
        elif type(item) is GeneratedHeldSpectral:
            if item.center_key in HELD_HAND_SPECTRALS:
                _require_held_hand_effect(run, item)
            else:
                return False
        elif run.public.phase in _TAROT_USE_PACK_PHASES or _supported_tarot_key(run, index) == "c_judgement":
            use_supported_consumable_exact(run, index)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


class ConsumableTransitionEngine:
    def legal_actions(self, run: HeadlessRunState) -> tuple[EnvAction, ...]:
        return tuple(
            EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": index})
            for index in range(len(run.public.consumables))
            if _can_use_supported_consumable(run, index)
        )

    def step(self, run: HeadlessRunState, action: EnvAction) -> HeadlessRunState:
        if action not in self.legal_actions(run):
            raise HeadlessTransitionError(f"illegal consumable transition: {action.alias}")
        if action.alias == "USE_CONSUMABLE":
            return use_supported_consumable_exact(run, action.payload().get("consumable_index"))
        raise HeadlessTransitionError(f"unimplemented consumable transition: {action.alias}")
