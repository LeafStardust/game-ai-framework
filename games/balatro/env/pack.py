"""Exact fail-closed booster-pack strategic transitions.

Pinned vanilla G.FUNCS.skip_booster first notifies every Joker with the
skipping_booster context, where Red Card is the only gameplay mutation, then
closes the pack and restores G.GAME.PACK_INTERRUPT. This owner requires that
return origin explicitly because public pack phase alone cannot distinguish a
purchased pack from a Tag-opened pack.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations

from games.balatro.jokers.showman import showman_active
from games.balatro.env.joker_tactical_capabilities import normal_probability_multiplier
from games.balatro.card import BalatroCard
from games.balatro.blinds.blind import BlindType
from games.balatro.env.actions import EnvAction
from games.balatro.env.arcana_pack_generation import generate_arcana_pack
from games.balatro.env.dna_copy import append_permanent_playing_card, require_card_addition_callbacks
from games.balatro.env.card_order import (
    EXACT_PLAYING_CARD_EDITIONS,
    EXACT_PLAYING_CARD_SEALS,
    EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS,
    MAX_DNA_DECK_CARDS,
)
from games.balatro.env.consumable_centers import VANILLA_PLANET_CENTER_ORDER, VANILLA_SPECTRAL_CENTER_ORDER, VANILLA_TAROT_CENTER_ORDER
from games.balatro.env.round_zones import (
    emplace_standard_card,
    require_full_retained_preblind_deck,
    draw_retained_spectral_pack_hand,
    require_retained_spectral_pack_zones,
    return_retained_spectral_pack_hand,
)
from games.balatro.env.spectral_inventory import generate_normal_spectral_pack, generate_spectral_pack
from games.balatro.env.joker_tactical_capabilities import joker_edition_slot_bonus
from games.balatro.env.joker_order import JokerOrderError
from games.balatro.env.celestial_pack_generation import generate_celestial_pack, generate_mega_celestial_pack
from games.balatro.env.shop_booster_generation import (
    GeneratedShopBoosterItem, VANILLA_BOOSTER_CENTERS, resolve_charm_pack_center, resolve_meteor_pack_center,
)
from games.balatro.env.shop_consumable_generation_state import (
    generate_held_tarot,
    require_held_tarot_authority,
)
from games.balatro.env.shop_generation_state import (
    eligible_joker_keys_from_state,
    restore_removed_shop_jokers_to_generation_pool,
    suppress_visible_shop_jokers_from_generation_pool,
)
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.shop_joker_generation import generate_ordinary_shop_joker_descriptor
from games.balatro.env.shop_pricing import consumable_or_pack_cost, vanilla_card_cost
from games.balatro.env.standard_pack_generation import generate_mega_standard_pack, generate_standard_pack
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.env.voucher_capabilities import shop_pricing_vouchers_are_exact
from games.balatro.jokers.hallucination import HallucinationJoker
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, can_afford_shop_price, ShopTransitionEngine
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.events import BalatroEvent, BalatroEventType
from games.balatro.joker import JokerContext
from games.balatro.jokers.red_card import RedCardJoker
from games.balatro.env.transition import _EXACT_R1_JOKER_ACQUISITION_TYPES


PACK_PHASES = frozenset(
    {"BUFFOON_PACK", "PLANET_PACK", "SPECTRAL_PACK", "STANDARD_PACK", "TAROT_PACK"}
)
TAG_BUFFOON_CENTER = "p_buffoon_mega_1"
TAG_STANDARD_CENTER = "p_standard_mega_1"
TAG_ETHEREAL_CENTER = "p_spectral_normal_1"
PACK_TAG_CENTERS = {
    "tag_buffoon": TAG_BUFFOON_CENTER,
    "tag_standard": TAG_STANDARD_CENTER,
    "tag_ethereal": TAG_ETHEREAL_CENTER,
}
PACK_TAG_KEYS = frozenset(PACK_TAG_CENTERS)


def _validate_paid_offer(run: HeadlessRunState, slot: int, family: str) -> GeneratedShopBoosterItem:
    state = run.public
    if (
        state.phase != "SHOP" or not state.shop_active or state.hand
        or run.pack_choices or run.pack_return_phase is not None or run.pack_choices_remaining
        or not run.pending_tags_are_exact()
        or not shop_pricing_vouchers_are_exact(state)
        or state.shop_inflation_observed is not True or state.shop_inflation != 0
    ):
        raise HeadlessTransitionError(f"paid {family} opening requires exact shop state")
    if type(slot) is not int or not 0 <= slot < len(state.shop_boosters):
        raise HeadlessTransitionError(f"paid {family} slot is out of range")
    item = state.shop_boosters[slot]
    center = next((
        center for center in VANILLA_BOOSTER_CENTERS
        if center.family == family and center.center_key == getattr(item, "center_key", None)
    ), None)
    if (
        type(item) is not GeneratedShopBoosterItem or center is None
        or any(type(value) is not int for value in (item.base_cost, item.pack_size, item.choices))
        or (item.family, item.base_cost, item.pack_size, item.choices, item.label)
        != (center.family, center.base_cost, center.pack_size, center.choices, center.label)
        or (family != "Buffoon" and getattr(state.blind, "type", None) not in {BlindType.SMALL, BlindType.BIG})
    ):
        raise HeadlessTransitionError(f"paid {family} requires exact offer and ordinary cash-out state")
    price = consumable_or_pack_cost(state, family, item.base_cost)
    if item.coupon_original_price is not None:
        if type(item.coupon_original_price) is not int or item.coupon_original_price < (0 if family == "Celestial" else 1):
            raise HeadlessTransitionError(f"{family} Coupon price is not exact")
        if item.coupon_original_price != price:
            raise HeadlessTransitionError(f"{family} Coupon must preserve the exact paid price")
        price = 0
    discovery = run.generated_center_discovered(item.center_key)
    if (
        type(item.price) is not int or item.price != price
        or not can_afford_shop_price(state, price)
        or type(discovery) is not bool or item.discovered is not discovery
        or run.tag_profile_state is None
    ):
        raise HeadlessTransitionError(f"paid {family} opening requires exact price and discovery")

    if family == "Buffoon":
        eligible_joker_keys_from_state(run, 1)
    return item


def can_open_paid_buffoon_pack_exact(run: HeadlessRunState, slot: int) -> bool:
    try:
        _validate_paid_offer(run, slot, "Buffoon")
        _active_hallucinations(run)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def open_paid_buffoon_pack_exact(run: HeadlessRunState, slot: int) -> HeadlessRunState:
    """Open a paid Buffoon pack with authoritative profile state."""
    item = _validate_paid_offer(run, slot, "Buffoon")
    next_run = run.copy()
    next_run.public.money -= item.price
    next_run.public.shop_boosters.pop(slot)
    return _open_buffoon(next_run, item.center_key, item.pack_size, item.choices)


def _is_paid_non_joker_offer(run: HeadlessRunState, slot: int) -> bool:
    return (
        type(slot) is int and 0 <= slot < len(run.public.shop_boosters)
        and getattr(run.public.shop_boosters[slot], "family", None) in ("Arcana", "Celestial", "Standard", "Spectral")
    )


def can_open_paid_pack_exact(run: HeadlessRunState, slot: int) -> bool:
    if not _is_paid_non_joker_offer(run, slot):
        return can_open_paid_buffoon_pack_exact(run, slot)
    try:
        open_paid_pack_exact(run, slot)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def open_paid_pack_exact(run: HeadlessRunState, slot: int) -> HeadlessRunState:
    if not _is_paid_non_joker_offer(run, slot):
        return open_paid_buffoon_pack_exact(run, slot)
    item = _validate_paid_offer(run, slot, run.public.shop_boosters[slot].family)
    if item.family == "Standard":
        generated = generate_standard_pack(run, pack_size=item.pack_size)
        next_run = generated.run
        phase = "STANDARD_PACK"
    elif item.family == "Spectral":
        generated = generate_spectral_pack(run, pack_size=item.pack_size)
        next_run = draw_retained_spectral_pack_hand(generated.run)
        phase = "SPECTRAL_PACK"
    elif item.family == "Celestial":
        generated = generate_celestial_pack(run, pack_size=item.pack_size)
        next_run = generated.run
        phase = "PLANET_PACK"
    else:
        generated = generate_arcana_pack(run, pack_size=item.pack_size)
        next_run = draw_retained_spectral_pack_hand(generated.run)
        phase = "TAROT_PACK"
    next_run.public.money -= item.price
    next_run.public.shop_boosters.pop(slot)
    _enter_pack(next_run, phase, item.center_key, item.choices)
    next_run.pack_choices.extend(generated.offers if phase == "STANDARD_PACK" else generated.centers)
    return _resolve_pack_open(next_run)


def validate_tag_pack_variants(run: HeadlessRunState) -> None:
    """Require one recorded result per physical Charm or Meteor opening."""
    records = run.tag_pack_variants
    if type(records) is not tuple:
        raise HeadlessTransitionError("invalid Tag variant history")
    if not records:
        return
    if run.public.phase == "BLIND_SELECT":
        key = getattr(run.public.blind, "tag_key", None)
        count = 1 + run.tags.count("tag_double")
    elif run.pack_return_phase == "BLIND_SELECT" and run.public.phase in {"TAROT_PACK", "PLANET_PACK"}:
        key = "tag_charm" if run.public.phase == "TAROT_PACK" else "tag_meteor"
        count = run.tags.count(key)
    else:
        raise HeadlessTransitionError("Tag variants outside their blind or pack")
    if (
        key not in ("tag_charm", "tag_meteor") or len(records) != count
        or any(type(row) is not tuple or len(row) != 2 or row[0] != key
               or type(row[1]) is not int or row[1] not in (1, 2) for row in records)
    ):
        raise HeadlessTransitionError("Tag variants must match every offered pack")


def open_pending_tag_pack_exact(
    run: HeadlessRunState, *, charm_variant: int | None = None, meteor_variant: int | None = None,
) -> HeadlessRunState:
    state = run.public
    if charm_variant is not None and "tag_charm" not in run.tags:
        raise HeadlessTransitionError("Charm pack variant requires a pending Charm Tag")
    if meteor_variant is not None and "tag_meteor" not in run.tags:
        raise HeadlessTransitionError("Meteor pack variant requires a pending Meteor Tag")
    # These two tags use an unkeyed Lua draw. Never substitute a seeded draw.
    if "tag_charm" in run.tags or "tag_meteor" in run.tags:
        meteor = "tag_meteor" in run.tags
        tag = "tag_meteor" if meteor else "tag_charm"
        if run.tag_pack_variants:
            if (
                charm_variant is not None or meteor_variant is not None
                or len(run.tag_pack_variants) != run.tags.count(tag)
                or any(row[0] != tag for row in run.tag_pack_variants)
            ):
                raise HeadlessTransitionError("conflicting Tag variant authority")
            if meteor:
                meteor_variant = run.tag_pack_variants[0][1]
            else:
                charm_variant = run.tag_pack_variants[0][1]
        center = resolve_meteor_pack_center(meteor_variant) if meteor else resolve_charm_pack_center(charm_variant)
        if (
            state.phase != "BLIND_SELECT" or state.shop_active or state.hand or run.played_pile
            or run.pack_choices or run.pack_return_phase is not None or run.pack_choices_remaining
            or run.tags.count("tag_charm") + run.tags.count("tag_meteor") != (len(run.tag_pack_variants) or 1)
            or PACK_TAG_KEYS.intersection(run.tags) or "tag_juggle" in run.tags
            or type(run.generated_center_discovered(center.center_key)) is not bool
            or run.tag_profile_state is None
        ):
            raise HeadlessTransitionError("Charm or Meteor opening requires an exact single pending pack and callbacks")
        staged = run.copy()
        staged.tags.remove(tag)
        staged.tag_pack_variants = staged.tag_pack_variants[1:]
        if meteor:
            generated = generate_mega_celestial_pack(staged)
            next_run = generated.run
            phase = "PLANET_PACK"
        else:
            generated = generate_arcana_pack(staged, pack_size=center.pack_size)
            next_run = draw_retained_spectral_pack_hand(generated.run)
            phase = "TAROT_PACK"
        _enter_pack(next_run, phase, center.center_key, center.choices)
        next_run.pack_choices.extend(generated.centers)
        return _resolve_pack_open(next_run)
    tag = next((tag for tag in run.tags if tag in PACK_TAG_KEYS), None)
    center = PACK_TAG_CENTERS.get(tag)
    if (
        state.phase != "BLIND_SELECT" or state.shop_active or state.hand
        or run.pack_choices or run.pack_return_phase is not None or run.pack_choices_remaining
        or tag is None or not run.pending_tags_are_exact()
        or type(run.generated_center_discovered(center)) is not bool
        or run.tag_profile_state is None
    ):
        raise HeadlessTransitionError("Tag pack opening requires exact blind-choice state")
    pending_packs = PACK_TAG_KEYS.intersection(run.tags)
    if "tag_ethereal" in pending_packs and len(pending_packs) > 1:
        raise HeadlessTransitionError("Mixed Ethereal and other Tag packs are not owned")
    if tag == "tag_ethereal":
        if type(state.ante) is not int or state.ante < 2:
            raise HeadlessTransitionError("Ethereal requires exact Ante and pack callbacks")
        generated = generate_normal_spectral_pack(run)
        next_run = draw_retained_spectral_pack_hand(generated.run)
        next_run.tags.remove(tag)
        _enter_pack(next_run, "SPECTRAL_PACK", center, 1)
        next_run.pack_choices.extend(generated.centers)
        return _resolve_pack_open(next_run)
    if tag == "tag_standard":
        generated = generate_mega_standard_pack(run)
        next_run = generated.run
        next_run.tags.remove(tag)
        _enter_pack(next_run, "STANDARD_PACK", center, 2)
        next_run.pack_choices.extend(generated.offers)
        return _resolve_pack_open(next_run)

    if (
        not shop_pricing_vouchers_are_exact(state)
        or state.shop_inflation_observed is not True or state.shop_inflation != 0
    ):
        raise HeadlessTransitionError("Tag Buffoon opening requires exact Joker pricing")
    eligible_joker_keys_from_state(run, 1)
    next_run = run.copy()
    next_run.tags.remove(tag)
    return _open_buffoon(next_run, center, 4, 2)


def _enter_pack(run: HeadlessRunState, phase: str, center_key: str, picks: int) -> None:
    run.pack_return_phase = run.public.phase
    run.public.phase = phase
    run.public.shop_active = False
    run.pack_choices_remaining = picks
    # Both weighted slots may contain the same center. Discovery belongs
    # to the center, even though only the selected slot leaves the shop.
    for index, item in enumerate(run.public.shop_boosters):
        if type(item) is GeneratedShopBoosterItem and item.center_key == center_key:
            run.public.shop_boosters[index] = replace(item, discovered=True)
    run.generation_discovery[center_key] = True
    run.tag_profile_state = TagProfileState(
        run.tag_profile_state.discovered_center_keys | {center_key}
    )


def _open_buffoon(
    run: HeadlessRunState, center_key: str, pack_size: int, picks: int,
) -> HeadlessRunState:
    state = run.public
    next_run = run.copy()
    _enter_pack(next_run, "BUFFOON_PACK", center_key, picks)
    for _ in range(pack_size):
        descriptor = generate_ordinary_shop_joker_descriptor(next_run, key_append="buf")
        option = GeneratedShopJokerItem(
            descriptor.center_key, descriptor.rarity, descriptor.base_cost,
            descriptor.edition, vanilla_card_cost(
                descriptor.base_cost, edition=descriptor.edition, inflation=0,
                discount_percent=state.shop_discount_percent,
            ),
            target_hand=descriptor.target_hand,
            discovered=descriptor.run.generated_center_discovered(descriptor.center_key),
        )
        next_run = suppress_visible_shop_jokers_from_generation_pool(descriptor.run, (option,))
        next_run.pack_choices.append(option)
    return _resolve_pack_open(next_run)


def _active_hallucinations(run: HeadlessRunState) -> int:
    jokers = run.public.jokers
    effects = [
        joker for joker in jokers
        if isinstance(joker, HallucinationJoker) or getattr(joker, "center", None) == "j_hallucination"
    ]
    if not effects:
        return 0
    require_held_tarot_authority(run)
    if any(
        type(joker) is not HallucinationJoker
        or getattr(joker, "center", None) != "j_hallucination"
        or getattr(joker, "edition", None) is not None
        or type(getattr(joker, "debuffed", None)) is not bool
        for joker in effects
    ):
        raise HeadlessTransitionError("Pack opening requires exact Hallucination state and odds")
    normal_probability_multiplier(run.public, event="Hallucination")
    from games.balatro.live.copy_projection import resolve_copy_target

    count = 0
    for joker in jokers:
        target, resolved = resolve_copy_target(joker, run.public)
        if not resolved:
            raise HeadlessTransitionError("Pack opening cannot resolve a Joker copy cycle")
        if type(target) is HallucinationJoker:
            count += 1
    return count


def _resolve_pack_open(opened: HeadlessRunState) -> HeadlessRunState:
    """Resolve open_booster on the isolated pack, before the first choice."""
    effects = _active_hallucinations(opened)
    if not effects:
        return opened
    state = opened.public
    available = state.consumable_slots - len(state.consumables)
    reserved = 0
    normal = normal_probability_multiplier(state, event="Hallucination")
    for _ in range(effects):
        if reserved == available:
            break
        if opened.rng.random(f"halu{state.ante}") < normal / 2:
            reserved += 1

    # The queued Tarot is created after the pack cards (card.lua 1725-1797,
    # 2335-2346). Visible Arcana choices are occupied only until the pack closes.
    occupied = frozenset(opened.pack_choices) if state.phase == "TAROT_PACK" else frozenset()
    for _ in range(reserved):
        opened = generate_held_tarot(opened, key_append="hal", occupied=occupied)
    return opened


def generated_pack_shape_is_exact(phase, origin, picks, size) -> bool:
    if phase == "SPECTRAL_PACK":
        return (
            (origin == "BLIND_SELECT" and (picks, size) == (1, 2))
            or (origin == "SHOP" and (picks, size) in {(1, 2), (1, 4), (2, 4), (1, 3)})
        )
    if phase in {"TAROT_PACK", "PLANET_PACK", "STANDARD_PACK"} and origin == "SHOP":
        return (picks, size) in {(1, 3), (1, 5), (2, 5), (1, 4)}
    if phase in {"STANDARD_PACK", "TAROT_PACK", "PLANET_PACK"}:
        return origin == "BLIND_SELECT" and (picks, size) in {(2, 5), (1, 4)}
    return phase == "BUFFOON_PACK" and (
        (origin == "SHOP" and (picks, size) in {(1, 2), (1, 4), (2, 4), (1, 3)})
        or (origin == "BLIND_SELECT" and (picks, size) in {(2, 4), (1, 3)})
    )


def validate_skip_pack_exact(run: HeadlessRunState) -> None:
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if state.phase not in PACK_PHASES:
        raise HeadlessTransitionError("SKIP_PACK requires an exact open-pack phase")
    if run.pack_return_phase not in {"SHOP", "BLIND_SELECT"}:
        raise HeadlessTransitionError(
            "SKIP_PACK requires authoritative SHOP or BLIND_SELECT return phase"
        )
    if not run.pack_choices:
        raise HeadlessTransitionError("SKIP_PACK requires authoritative offered choices")
    if state.phase in {"PLANET_PACK", "TAROT_PACK"}:
        celestial = state.phase == "PLANET_PACK"
        centers = (*VANILLA_PLANET_CENTER_ORDER, "c_black_hole") if celestial else (
            *VANILLA_TAROT_CENTER_ORDER, *VANILLA_SPECTRAL_CENTER_ORDER,
        )
        shape = (run.pack_choices_remaining, len(run.pack_choices))
        valid_shape = generated_pack_shape_is_exact(state.phase, run.pack_return_phase, *shape)
        if (
            not valid_shape or run.played_pile
            or any(key not in centers for key in run.pack_choices)
        ):
            raise HeadlessTransitionError("Mega consumable pack requires an exact blind-choice offer state")
    if state.phase == "SPECTRAL_PACK":
        require_retained_spectral_pack_zones(run)
        if (
            not generated_pack_shape_is_exact(
                state.phase, run.pack_return_phase, run.pack_choices_remaining, len(run.pack_choices),
            )
            or any(key not in VANILLA_SPECTRAL_CENTER_ORDER for key in run.pack_choices)
            or (len(set(run.pack_choices)) != len(run.pack_choices) and not showman_active(run))
        ):
            raise HeadlessTransitionError("Spectral Pack requires exactly two distinct offers and one pick")
    elif state.phase == "TAROT_PACK":
        require_retained_spectral_pack_zones(run)
    elif state.hand:
        raise HeadlessTransitionError("SKIP_PACK does not own nonempty hand-to-deck cleanup")
    if state.shop_active:
        raise HeadlessTransitionError("open-pack public state cannot remain an active main shop")


_TARGETED_SPECTRAL_CENTERS = frozenset({
    "c_aura", "c_cryptid", "c_talisman", "c_deja_vu", "c_trance", "c_medium",
})


def _choose_spectral(
    run: HeadlessRunState, index: int, target_index: int | None,
) -> HeadlessRunState:
    from games.balatro.env import consumable_use

    validate_skip_pack_exact(run)
    if type(index) is not int or not 0 <= index < len(run.pack_choices):
        raise HeadlessTransitionError("Spectral Pack option index is out of range")
    effects = {
        "c_ankh": consumable_use.use_pack_ankh_exact,
        "c_black_hole": consumable_use.use_pack_black_hole_exact,
        "c_ectoplasm": consumable_use.use_pack_ectoplasm_exact,
        "c_familiar": consumable_use.use_pack_creation_spectral_exact,
        "c_grim": consumable_use.use_pack_creation_spectral_exact,
        "c_hex": consumable_use.use_pack_hex_exact,
        "c_immolate": consumable_use.use_pack_immolate_exact,
        "c_incantation": consumable_use.use_pack_creation_spectral_exact,
        "c_ouija": consumable_use.use_pack_conversion_spectral_exact,
        "c_sigil": consumable_use.use_pack_conversion_spectral_exact,
        "c_soul": consumable_use.use_pack_soul_exact,
        "c_wraith": consumable_use.use_pack_wraith_exact,
    }
    center = run.pack_choices[index]
    if center in _TARGETED_SPECTRAL_CENTERS:
        if target_index is None:
            raise HeadlessTransitionError("Spectral Pack offer requires a visible target")
        if center == "c_aura":
            result = consumable_use.use_pack_aura_exact(run, index, target_index)
        elif center == "c_cryptid":
            result = consumable_use.use_pack_cryptid_exact(run, index, target_index)
        else:
            result = consumable_use.use_pack_seal_spectral_exact(run, index, target_index)
    else:
        if target_index is not None or center not in effects:
            raise HeadlessTransitionError("Spectral Pack offer does not accept a target")
        result = effects[center](run, index)
    return _finish_pick(result, index)


def _choose_mega_consumable(
    run: HeadlessRunState, index: int, target_index: int | None, *,
    second_target_index: int | None = None, third_target_index: int | None = None,
) -> HeadlessRunState:
    from games.balatro.env.consumable_use import (
        ARCANA_TARGETED_TAROTS, use_pack_targeted_tarot_exact, use_arcana_tarot_exact, use_celestial_offer_exact,
    )

    validate_skip_pack_exact(run)
    if type(index) is not int or not 0 <= index < len(run.pack_choices):
        raise HeadlessTransitionError("Mega consumable pack option index is out of range")
    center = run.pack_choices[index]
    if run.public.phase == "TAROT_PACK" and center in ARCANA_TARGETED_TAROTS:
        result = use_pack_targeted_tarot_exact(
            run, center, target_index,
            second_target_index=second_target_index, third_target_index=third_target_index,
        )
        return _finish_pick(result, index)
    if second_target_index is not None or third_target_index is not None:
        raise HeadlessTransitionError("Pack offer does not accept multiple hand targets")
    if run.public.phase == "TAROT_PACK" and center in VANILLA_SPECTRAL_CENTER_ORDER:
        return _choose_spectral(run, index, target_index)
    if target_index is not None:
        raise HeadlessTransitionError("Pack offer does not accept a hand target")
    if run.public.phase == "PLANET_PACK":
        result = use_celestial_offer_exact(run, center)
    else:
        result = use_arcana_tarot_exact(run, center)
    return _finish_pick(result, index)


def validate_choose_pack_option_exact(
    run: HeadlessRunState,
    option_index: int,
    target_index: int | None = None,
    *,
    second_target_index: int | None = None,
    third_target_index: int | None = None,
) -> None:
    """Validate an exact pack choice and its optional visible hand targets."""
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    state = run.public
    if (second_target_index is not None or third_target_index is not None) and state.phase != "TAROT_PACK":
        raise HeadlessTransitionError("Pack phase does not accept multiple hand targets")
    if state.phase == "SPECTRAL_PACK":
        _choose_spectral(run, option_index, target_index)
        return
    if state.phase in {"PLANET_PACK", "TAROT_PACK"}:
        _choose_mega_consumable(
            run, option_index, target_index,
            second_target_index=second_target_index, third_target_index=third_target_index,
        )
        return
    if target_index is not None:
        raise HeadlessTransitionError("Pack phase does not accept a hand target")
    if state.phase == "STANDARD_PACK":
        _validate_standard_pick(run, option_index)
        return
    if state.phase != "BUFFOON_PACK":
        raise HeadlessTransitionError(
            "exact CHOOSE_PACK_OPTION currently supports BUFFOON_PACK only"
        )
    if run.pack_return_phase not in {"SHOP", "BLIND_SELECT"}:
        raise HeadlessTransitionError(
            "CHOOSE_PACK_OPTION requires authoritative pack return phase"
        )
    if not (
        run.pack_choices_remaining == 1
        or (len(run.pack_choices) == 4 and run.pack_choices_remaining == 2)
    ):
        raise HeadlessTransitionError(
            "CHOOSE_PACK_OPTION requires an exact remaining pick count"
        )
    if isinstance(option_index, bool) or not isinstance(option_index, int):
        raise HeadlessTransitionError("pack option index must be an exact integer")
    if option_index < 0 or option_index >= len(run.pack_choices):
        raise HeadlessTransitionError("pack option index is out of range")
    if state.hand or state.shop_active:
        raise HeadlessTransitionError("Buffoon choice requires exact isolated pack state")
    joker = run.pack_choices[option_index]
    if not ShopTransitionEngine.joker_has_acquisition_capacity(state, joker):
        raise HeadlessTransitionError("no Joker capacity for Buffoon choice")
    if type(joker) is not GeneratedShopJokerItem and getattr(joker, "edition", None) is not None:
        raise HeadlessTransitionError("Buffoon Joker editions require exact generated metadata")
    if type(joker) is GeneratedShopJokerItem:
        if not ShopTransitionEngine._joker_acquisition_is_exact(run, joker):
            raise HeadlessTransitionError("generated Buffoon Joker acquisition is not exact")
        run.require_joker_order_state()
        return
    if type(joker) not in _EXACT_R1_JOKER_ACQUISITION_TYPES:
        raise HeadlessTransitionError(
            "Buffoon Joker acquisition lifecycle is not exactly owned"
        )
    if type(joker) is JugglerJoker:
        raise HeadlessTransitionError(
            "resource-mutating Buffoon Joker acquisition remains fail-closed"
        )
    run.require_joker_order_state()


def _validate_standard_pick(run: HeadlessRunState, index: int) -> None:
    validate_skip_pack_exact(run)
    if (
        not generated_pack_shape_is_exact(
            "STANDARD_PACK", run.pack_return_phase, run.pack_choices_remaining, len(run.pack_choices),
        )
        or type(index) is not int or not 0 <= index < len(run.pack_choices)
    ):
        raise HeadlessTransitionError("Standard Pack pick requires an exact offer")
    if run.pack_return_phase == "SHOP" or run.draw_pile:
        require_full_retained_preblind_deck(run)
    card = run.pack_choices[index]
    if (
        type(card) is not BalatroCard
        or (
            card.enhancement not in EXACT_RANK_SUIT_PRESERVING_ENHANCEMENTS
            and not card.is_stone
        )
        or card.edition not in EXACT_PLAYING_CARD_EDITIONS or card.seal not in EXACT_PLAYING_CARD_SEALS or card.face_down
        or card.debuffed or card.forced_selection or card.permanent_bonus != 0
    ):
        raise HeadlessTransitionError("Standard Pack card modifiers are not fully owned")
    require_card_addition_callbacks(run)
    order = run.require_playing_card_order()
    if (
        run.public.owned_deck is None
        or not run.has_bounded_base_copy_order([*order, card])
        or len(order) >= MAX_DNA_DECK_CARDS - len(run.removed_original_cards)
    ):
        raise HeadlessTransitionError("Standard Pack pick exceeds retained deck authority")


def can_choose_pack_option_exact(
    run: HeadlessRunState, option_index: int, target_index: int | None = None,
    *, second_target_index: int | None = None, third_target_index: int | None = None,
) -> bool:
    try:
        validate_choose_pack_option_exact(
            run, option_index, target_index,
            second_target_index=second_target_index, third_target_index=third_target_index,
        )
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def choose_pack_option_exact(
    run: HeadlessRunState,
    option_index: int,
    target_index: int | None = None,
    *,
    second_target_index: int | None = None,
    third_target_index: int | None = None,
) -> HeadlessRunState:
    if (second_target_index is not None or third_target_index is not None) and (
        not isinstance(run, HeadlessRunState) or run.public.phase != "TAROT_PACK"
    ):
        raise HeadlessTransitionError("Pack phase does not accept multiple hand targets")
    if isinstance(run, HeadlessRunState) and run.public.phase == "SPECTRAL_PACK":
        return _choose_spectral(run, option_index, target_index)
    if isinstance(run, HeadlessRunState) and run.public.phase in {"PLANET_PACK", "TAROT_PACK"}:
        return _choose_mega_consumable(
            run, option_index, target_index,
            second_target_index=second_target_index, third_target_index=third_target_index,
        )
    validate_choose_pack_option_exact(run, option_index, target_index)
    next_run = run.copy()
    offered = next_run.pack_choices[option_index]
    if next_run.public.phase == "STANDARD_PACK":
        added = replace(offered, live_id=None, facing_observed=True, played_this_ante_observed=True)
        append_permanent_playing_card(next_run, added)
        emplace_standard_card(next_run, added)
        return _finish_pick(next_run, option_index)
    if next_run.public.joker_generation_pool_observed and next_run.pack_choices_remaining == 1:
        # Live used_jokers suppression covers every visible Buffoon option while
        # the pack is open. Closing the pack re-admits each unchosen Joker; the
        # acquired Joker remains suppressed by ownership.
        next_run = restore_removed_shop_jokers_to_generation_pool(
            next_run,
            (
                offered
                for index, offered in enumerate(next_run.pack_choices)
                if index != option_index
            ),
        )
    if type(offered) is GeneratedShopJokerItem:
        ShopTransitionEngine.acquire_generated_joker(next_run, offered)
        return _finish_pick(next_run, option_index)
    joker = offered
    if next_run.joker_order_state is not None:
        try:
            next_run.joker_order_state.acquire(joker, next_run.public.jokers)
        except JokerOrderError as exc:
            raise HeadlessTransitionError(
                "cannot retain exact Joker order after Buffoon choice"
            ) from exc
    next_run.public.jokers.append(joker)
    if getattr(joker, "center", None) == "j_ring_master":
        from games.balatro.env.shop_generation_state import restore_showman_pools

        restore_showman_pools(next_run)
    next_run.public.joker_slots += joker_edition_slot_bonus(joker)
    return _finish_pick(next_run, option_index)


def _require_paid_pack_deck_composition(next_run: HeadlessRunState) -> None:
    if (
        next_run.public.phase in {"TAROT_PACK", "SPECTRAL_PACK"} and next_run.pack_return_phase == "SHOP"
        and not next_run.has_bounded_base_copy_order(next_run.require_playing_card_order())
    ):
        family = "Arcana" if next_run.public.phase == "TAROT_PACK" else "Spectral"
        raise HeadlessTransitionError(f"paid {family} pick exceeds supported next-blind deck composition")


def _use_held_pack_consumable(
    run: HeadlessRunState, index: int, targets: tuple[int, ...],
) -> HeadlessRunState:
    from games.balatro.env.consumable_use import use_held_pack_targeted_consumable_exact

    first, second, third = targets + (None,) * (3 - len(targets))
    next_run = use_held_pack_targeted_consumable_exact(
        run, index, first, second_target_index=second, third_target_index=third,
    )
    _require_paid_pack_deck_composition(next_run)
    return next_run


def _finish_pick(next_run: HeadlessRunState, option_index: int) -> HeadlessRunState:
    _require_paid_pack_deck_composition(next_run)
    next_run.arcana_target_selection = None
    next_run.held_arcana_target_selection = None
    next_run.pack_choices.pop(option_index)
    next_run.pack_choices_remaining -= 1
    if next_run.pack_choices_remaining:
        return next_run
    return _close_pack(next_run)


def can_skip_pack_exact(run: HeadlessRunState) -> bool:
    try:
        if isinstance(run, HeadlessRunState) and run.public.phase == "SPECTRAL_PACK":
            skip_pack_exact(run)
        else:
            validate_skip_pack_exact(run)
    except (TypeError, HeadlessTransitionError):
        return False
    return True


def skip_pack_exact(run: HeadlessRunState) -> HeadlessRunState:
    validate_skip_pack_exact(run)
    next_run = run.copy()
    if (
        run.public.phase == "BUFFOON_PACK"
        and run.public.joker_generation_pool_observed
        and all(type(option) is GeneratedShopJokerItem for option in run.pack_choices)
    ):
        next_run = restore_removed_shop_jokers_to_generation_pool(next_run, next_run.pack_choices)
    for joker in next_run.public.jokers:
        if type(joker) is RedCardJoker and not getattr(joker, "debuffed", False):
            joker.apply(JokerContext(
                state=next_run.public, event=BalatroEvent(BalatroEventType.BOOSTER_SKIPPED),
            ))
    return _close_pack(next_run)


def _close_pack(next_run: HeadlessRunState) -> HeadlessRunState:
    if next_run.public.phase in {"SPECTRAL_PACK", "TAROT_PACK"}:
        next_run = return_retained_spectral_pack_hand(next_run)
    next_run.public.phase = next_run.pack_return_phase
    next_run.public.shop_active = next_run.pack_return_phase == "SHOP"
    next_run.arcana_target_selection = None
    next_run.held_arcana_target_selection = None
    next_run.pack_choices.clear()
    next_run.pack_choices_remaining = 0
    next_run.pack_return_phase = None
    if next_run.public.phase == "BLIND_SELECT" and (next_run.tag_pack_variants or PACK_TAG_KEYS.intersection(next_run.tags)):
        return open_pending_tag_pack_exact(next_run)
    return next_run


def _can_complete_three_targets(run: HeadlessRunState, option: int, selected: tuple[int, ...]) -> bool:
    from games.balatro.env.consumable_use import ARCANA_THREE_TARGET_TAROTS
    from games.balatro.env.observation_encoding import MAX_HAND_CARDS

    if (
        run.public.phase != "TAROT_PACK" or not 0 <= option < len(run.pack_choices)
        or run.pack_choices[option] not in ARCANA_THREE_TARGET_TAROTS
    ):
        return False
    hand_size = min(len(run.public.hand), MAX_HAND_CARDS)
    if selected and selected[-1] >= hand_size:
        return False
    lower_bound = selected[-1] + 1 if selected else 0
    for remaining in combinations(range(lower_bound, hand_size), 3 - len(selected)):
        first, second, third = selected + remaining
        if can_choose_pack_option_exact(run, option, first, second_target_index=second, third_target_index=third):
            return True
    return False


def _can_complete_held_pack_targets(
    run: HeadlessRunState, index: int, count: int, selected: tuple[int, ...],
) -> bool:
    from games.balatro.env.consumable_use import ARCANA_THREE_TARGET_TAROTS, ARCANA_TWO_TARGET_TAROTS
    from games.balatro.env.observation_encoding import MAX_HAND_CARDS

    if run.public.phase not in {"TAROT_PACK", "SPECTRAL_PACK"} or not 0 <= index < len(run.public.consumables):
        return False
    centers = ARCANA_TWO_TARGET_TAROTS if count == 2 else ARCANA_THREE_TARGET_TAROTS
    if getattr(run.public.consumables[index], "center_key", None) not in centers:
        return False
    hand_size = min(len(run.public.hand), MAX_HAND_CARDS)
    if selected and selected[-1] >= hand_size:
        return False
    lower_bound = selected[-1] + 1 if selected else 0
    for remaining in combinations(range(lower_bound, hand_size), count - len(selected)):
        try:
            _use_held_pack_consumable(run, index, selected + remaining)
        except HeadlessTransitionError:
            continue
        return True
    return False


def validate_arcana_target_selection(run: HeadlessRunState) -> None:
    selection = run.arcana_target_selection
    held = run.held_arcana_target_selection
    if held is not None:
        if (
            selection is not None or type(held) is not tuple or not 2 <= len(held) <= 4
            or any(type(value) is not int or value < 0 for value in held)
            or held[1] not in {2, 3} or len(held) - 2 >= held[1]
            or tuple(sorted(set(held[2:]))) != held[2:]
            or not _can_complete_held_pack_targets(run, held[0], held[1], held[2:])
        ):
            raise HeadlessTransitionError("held Arcana target selection has no exact completion")
    if selection is None:
        return
    if (
        type(selection) is not tuple or not 1 <= len(selection) <= 3
        or any(type(index) is not int or index < 0 for index in selection)
        or tuple(sorted(set(selection[1:]))) != selection[1:]
        or not _can_complete_three_targets(run, selection[0], selection[1:])
    ):
        raise HeadlessTransitionError("Arcana target selection has no exact three-card completion")


class PackTransitionEngine:
    def legal_actions(self, run: HeadlessRunState) -> tuple[EnvAction, ...]:
        if run.held_arcana_target_selection is not None:
            validate_arcana_target_selection(run)
            index, count, *selected = run.held_arcana_target_selection
            first_candidate = selected[-1] + 1 if selected else 0
            return tuple(
                EnvAction.from_alias("USE_CONSUMABLE", {"select_held_target": target})
                for target in range(first_candidate, len(run.public.hand))
                if _can_complete_held_pack_targets(run, index, count, (*selected, target))
            )
        if run.arcana_target_selection is not None:
            validate_arcana_target_selection(run)
            option, *selected = run.arcana_target_selection
            first_candidate = selected[-1] + 1 if selected else 0
            return tuple(
                EnvAction.from_alias("CHOOSE_PACK_OPTION", {"select_three_target": target})
                for target in range(first_candidate, len(run.public.hand))
                if _can_complete_three_targets(run, option, (*selected, target))
            )
        actions = [
            EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index})
            for index in range(len(run.pack_choices))
            if can_choose_pack_option_exact(run, index)
        ]
        if run.public.phase in {"SPECTRAL_PACK", "TAROT_PACK"}:
            from games.balatro.env.consumable_use import (
                ARCANA_TARGETED_TAROTS, ARCANA_TWO_TARGET_TAROTS, HELD_TARGETED_SPECTRALS,
                validate_held_pack_aura_target,
            )

            for option, center in enumerate(run.pack_choices):
                if center in _TARGETED_SPECTRAL_CENTERS or (
                    run.public.phase == "TAROT_PACK" and center in ARCANA_TARGETED_TAROTS
                ):
                    for target in range(len(run.public.hand)):
                        if can_choose_pack_option_exact(run, option, target):
                            actions.append(EnvAction.from_alias(
                                "CHOOSE_PACK_OPTION", {"option_index": option, "target_index": target},
                            ))
                if run.public.phase == "TAROT_PACK" and center in ARCANA_TWO_TARGET_TAROTS:
                    for first, second in combinations(range(len(run.public.hand)), 2):
                        if can_choose_pack_option_exact(run, option, first, second_target_index=second):
                            actions.append(EnvAction.from_alias("CHOOSE_PACK_OPTION", {
                                "option_index": option, "target_index": first, "second_target_index": second,
                            }))
                    if _can_complete_three_targets(run, option, ()):
                        actions.append(EnvAction.from_alias("CHOOSE_PACK_OPTION", {
                            "option_index": option, "begin_three_targets": 1,
                        }))
        if can_skip_pack_exact(run):
            actions.append(EnvAction.from_alias("SKIP_PACK"))
        if run.public.phase in PACK_PHASES:
            from games.balatro.env.consumable_use import ConsumableTransitionEngine

            actions.extend(ConsumableTransitionEngine().legal_actions(run))
        if run.public.phase in {"TAROT_PACK", "SPECTRAL_PACK"}:
            for index, item in enumerate(run.public.consumables):
                key = getattr(item, "center_key", None)
                if key not in ARCANA_TARGETED_TAROTS and key not in HELD_TARGETED_SPECTRALS:
                    continue
                for target in range(len(run.public.hand)):
                    try:
                        if key == "c_aura":
                            validate_held_pack_aura_target(run, index, target)
                            _require_paid_pack_deck_composition(run)
                        else:
                            _use_held_pack_consumable(run, index, (target,))
                    except HeadlessTransitionError:
                        continue
                    actions.append(EnvAction.from_alias(
                        "USE_CONSUMABLE", {"consumable_index": index, "target_index": target},
                    ))
                for count in (2, 3):
                    if _can_complete_held_pack_targets(run, index, count, ()):
                        actions.append(EnvAction.from_alias("USE_CONSUMABLE", {
                            "consumable_index": index, "begin_held_targets": count,
                        }))
        return tuple(actions)

    def step(self, run: HeadlessRunState, action: EnvAction) -> HeadlessRunState:
        if any(type(value) is not int for _, value in action.params) or action not in self.legal_actions(run):
            raise HeadlessTransitionError(f"illegal pack transition: {action.alias}")
        if action.alias == "USE_CONSUMABLE":
            from games.balatro.env.consumable_use import use_supported_consumable_exact

            payload = action.payload()
            if "begin_held_targets" in payload:
                next_run = run.copy()
                next_run.held_arcana_target_selection = (payload["consumable_index"], payload["begin_held_targets"])
                return next_run
            if "select_held_target" in payload:
                index, count, *selected = run.held_arcana_target_selection
                targets = (*selected, payload["select_held_target"])
                if len(targets) == count:
                    return _use_held_pack_consumable(run, index, targets)
                next_run = run.copy()
                next_run.held_arcana_target_selection = (index, count, *targets)
                return next_run
            index = payload["consumable_index"]
            if "target_index" in payload:
                return _use_held_pack_consumable(run, index, (payload["target_index"],))
            return use_supported_consumable_exact(run, index)
        if action.alias == "CHOOSE_PACK_OPTION":
            payload = action.payload()
            if "begin_three_targets" in payload:
                next_run = run.copy()
                next_run.arcana_target_selection = (payload["option_index"],)
                return next_run
            if "select_three_target" in payload:
                selection = (*run.arcana_target_selection, payload["select_three_target"])
                if len(selection) == 4:
                    option, first, second, third = selection
                    return choose_pack_option_exact(
                        run, option, first, second_target_index=second, third_target_index=third,
                    )
                next_run = run.copy()
                next_run.arcana_target_selection = selection
                return next_run
            return choose_pack_option_exact(
                run, payload["option_index"], payload.get("target_index"),
                second_target_index=payload.get("second_target_index"),
            )
        if action.alias == "SKIP_PACK":
            return skip_pack_exact(run)
        raise HeadlessTransitionError(f"unimplemented pack transition: {action.alias}")
