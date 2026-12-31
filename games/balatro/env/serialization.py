"""Versioned exact serialization for the admitted headless run-state surface."""

from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import asdict, fields, replace
from typing import Any, Mapping

from games.balatro.jokers.showman import showman_active
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.consumable import PlanetCard
from games.balatro.env.consumable_centers import VANILLA_SPECTRAL_CENTER_ORDER, VANILLA_TAROT_CENTER_ORDER
from games.balatro.card import BalatroCard
from games.balatro.env.blind_progression import BlindProgressionState
from games.balatro.env.boss_selection import BossSelectionState
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.pack import generated_pack_shape_is_exact, validate_arcana_target_selection, validate_skip_pack_exact
from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_items import (
    JOKER_GROWTH_FIELDS,
    REBUILDABLE_JOKER_CENTERS,
    GeneratedShopJokerItem,
    materialize_generated_shop_joker_for_acquisition,
    owned_joker_metadata,
    restore_joker_gift,
    restore_joker_growth,
)
from games.balatro.env.shop_pricing import gift_bonus
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, require_valid_held_spectrals
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.joker import Joker
from games.balatro.planets import PLANET_BY_CENTER
from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem
from games.balatro.state import BalatroState


HEADLESS_RUN_STATE_SCHEMA = "balatro-headless-run-state-v5"
_PRE_MARKER_SCHEMA = "balatro-headless-run-state-v4"
_CARD_ZONE_FIELDS = frozenset({"deck", "owned_deck", "hand", "discard_pile"})
_OPTIONAL_PROGRESSION_FIELDS = frozenset({"small_orbital_hand", "big_orbital_hand"})
_SHOP_ITEM_TYPES = {
    "PLAYING_CARD": GeneratedShopPlayingCardItem,
    "JOKER": GeneratedShopJokerItem,
    "CONSUMABLE": GeneratedShopConsumableItem,
    "BOOSTER": GeneratedShopBoosterItem,
    "VOUCHER": GeneratedShopVoucherItem,
}
_SHOP_FIELDS = {
    "shop_playing_cards": "PLAYING_CARD",
    "shop_jokers": "JOKER",
    "shop_consumables": "CONSUMABLE",
    "shop_boosters": "BOOSTER",
    "shop_vouchers": "VOUCHER",
}
_PRIVATE_SCALARS = (
    "round_bonus_hands",
    "round_bonus_discards",
    "boss_hands_sub",
    "boss_discards_sub",
    "boss_hand_size_sub",
    "base_reroll_cost",
    "reroll_cost",
    "skips",
    "tags",
    "pack_return_phase",
    "pack_choices_remaining",
    "consumable_usage_observed",
    "consumable_usage_counts",
    "consumable_usage_totals",
    "generation_discovery",
)


def _plain_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise HeadlessTransitionError("headless snapshot cannot contain non-finite floats")
        return value
    if isinstance(value, list):
        return [_plain_value(item) for item in value]
    if isinstance(value, tuple):
        return {"$tuple": [_plain_value(item) for item in value]}
    if isinstance(value, set):
        encoded = [_plain_value(item) for item in value]
        return {"$set": sorted(encoded, key=repr)}
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise HeadlessTransitionError("headless snapshot dictionaries require string keys")
        return {key: _plain_value(item) for key, item in sorted(value.items())}
    raise HeadlessTransitionError(
        f"headless snapshot does not support {type(value).__name__} objects"
    )


def _restore_plain(value: Any) -> Any:
    if isinstance(value, list):
        return [_restore_plain(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {"$tuple"} and isinstance(value["$tuple"], list):
            return tuple(_restore_plain(item) for item in value["$tuple"])
        if set(value) == {"$set"} and isinstance(value["$set"], list):
            restored = [_restore_plain(item) for item in value["$set"]]
            try:
                return set(restored)
            except TypeError as exc:
                raise HeadlessTransitionError("invalid set value in headless snapshot") from exc
        if any(not isinstance(key, str) for key in value):
            raise HeadlessTransitionError("invalid dictionary key in headless snapshot")
        return {key: _restore_plain(item) for key, item in value.items()}
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise HeadlessTransitionError("invalid plain value in headless snapshot")


def _card_payload(card: BalatroCard) -> dict[str, Any]:
    return _plain_value(asdict(card))


def _blind_payload(blind: Blind | None) -> dict[str, Any] | None:
    if blind is None:
        return None
    if type(blind) is not Blind or blind.modifiers:
        raise HeadlessTransitionError("headless snapshot supports only modifier-free base Blind")
    return {
        "type": blind.type.value,
        "requirement": blind.requirement,
        "reward": blind.reward,
        "disabled": blind.disabled,
        "tag_key": blind.tag_key,
    }


def _boss_selection_payload(
    selection: BossSelectionState | None,
) -> dict[str, Any] | None:
    if selection is None:
        return None
    if not isinstance(selection, BossSelectionState):
        raise HeadlessTransitionError("invalid retained Boss selection state")
    return {
        "usage_counts": _plain_value(selection.usage_counts),
        "banned_keys": sorted(selection.banned_keys),
        "win_ante": selection.win_ante,
    }


def _restore_boss_selection(value: Any) -> BossSelectionState | None:
    if value is None:
        return None
    if not isinstance(value, Mapping) or set(value) != {
        "usage_counts", "banned_keys", "win_ante"
    }:
        raise HeadlessTransitionError("invalid retained Boss selection record")
    banned = value["banned_keys"]
    if (
        not isinstance(banned, list)
        or any(not isinstance(key, str) for key in banned)
        or len(banned) != len(set(banned))
    ):
        raise HeadlessTransitionError("invalid retained Boss ban state")
    try:
        return BossSelectionState(
            usage_counts=_restore_plain(value["usage_counts"]),
            banned_keys=frozenset(banned),
            win_ante=value["win_ante"],
        )
    except (TypeError, ValueError) as exc:
        raise HeadlessTransitionError("invalid retained Boss selection record") from exc


def _tag_profile_payload(profile: TagProfileState | None) -> list[str] | None:
    if profile is None:
        return None
    if not isinstance(profile, TagProfileState):
        raise HeadlessTransitionError("invalid retained Tag profile state")
    return sorted(profile.discovered_center_keys)


def _restore_tag_profile(value: Any) -> TagProfileState | None:
    if value is None:
        return None
    if (
        not isinstance(value, list)
        or any(not isinstance(key, str) for key in value)
        or len(value) != len(set(value))
    ):
        raise HeadlessTransitionError("invalid retained Tag profile record")
    return TagProfileState(frozenset(value))


def _shop_item_payload(item: Any, expected_kind: str, *, owned: bool = False) -> dict[str, Any]:
    item_type = _SHOP_ITEM_TYPES[expected_kind]
    if type(item) is not item_type:
        raise HeadlessTransitionError(
            f"headless snapshot requires exact generated {expected_kind} metadata"
        )
    _validate_shop_item(item, expected_kind, owned=owned)
    if expected_kind == "CONSUMABLE" and gift_bonus(item):
        raise HeadlessTransitionError("shop offers cannot carry a Gift Card bonus")
    payload = asdict(item)
    if expected_kind == "CONSUMABLE" and payload.pop("edition") is not None:
        raise HeadlessTransitionError("shop offers cannot carry held editions")
    payload.pop("gift_bonus", None)
    if payload.get("target_hand") is None:
        payload.pop("target_hand", None)
    if payload.get("coupon_original_price") is None:
        payload.pop("coupon_original_price", None)
    return {
        "type": expected_kind,
        "fields": _plain_value(payload),
    }


def _validate_shop_item(item: Any, kind: str, *, owned: bool = False) -> None:
    if kind == "PLAYING_CARD":
        item.validate()
        return
    if kind == "JOKER" and item.target_hand is not None:
        from games.balatro.hand import PokerHand

        if item.center_key != "j_todo_list" or type(item.target_hand) is not str or item.target_hand not in PokerHand.__members__:
            raise HeadlessTransitionError("invalid To Do List offer target")
    original_price = getattr(item, "coupon_original_price", None)
    can_be_free = (
        (kind == "CONSUMABLE" and item.card_type == "Planet")
        or (kind == "BOOSTER" and item.family == "Celestial")
    )
    if original_price is not None and (
        type(original_price) is not int or original_price < (0 if can_be_free else 1) or item.price != 0
    ):
        raise HeadlessTransitionError("generated Coupon price is invalid")
    if not isinstance(item.center_key, str) or not item.center_key:
        raise HeadlessTransitionError("generated shop center key is invalid")
    for name in ("base_cost", "price"):
        value = getattr(item, name)
        if type(value) is not int or value < 0:
            raise HeadlessTransitionError(f"generated shop {name} is invalid")
    if item.discovered is not None and not isinstance(item.discovered, bool):
        raise HeadlessTransitionError("generated shop discovery is invalid")
    if kind == "JOKER":
        rarities = (1, 2, 3, 4) if owned else (1, 2, 3)
        if type(item.rarity) is not int or item.rarity not in rarities:
            raise HeadlessTransitionError("generated Joker rarity is invalid")
        if item.edition not in {None, "Foil", "Holographic", "Polychrome", "Negative"}:
            raise HeadlessTransitionError("generated Joker edition is invalid")
    elif kind == "CONSUMABLE":
        if item.card_type not in {"Tarot", "Planet"}:
            raise HeadlessTransitionError("generated consumable type is invalid")
    elif kind == "VOUCHER":
        if item.area_index is not None and (
            type(item.area_index) is not int or item.area_index < 0
        ):
            raise HeadlessTransitionError("generated Voucher area index is invalid")
    elif kind == "BOOSTER":
        if any(
            not isinstance(getattr(item, name), str) or not getattr(item, name)
            for name in ("family", "label")
        ):
            raise HeadlessTransitionError("generated Booster labels are invalid")
        if any(
            type(getattr(item, name)) is not int or getattr(item, name) < 1
            for name in ("pack_size", "choices")
        ) or item.booster_position not in (1, 2):
            raise HeadlessTransitionError("generated Booster dimensions are invalid")


def _restore_shop_item(value: Any, expected_kind: str, *, owned: bool = False) -> Any:
    item_type = _SHOP_ITEM_TYPES[expected_kind]
    expected_fields = {field.name for field in fields(item_type)} - {"gift_bonus"}
    if expected_kind == "CONSUMABLE":
        expected_fields.discard("edition")
    optional_fields = expected_fields & {"coupon_original_price", "target_hand"}
    if (
        not isinstance(value, Mapping)
        or set(value) != {"type", "fields"}
        or value["type"] != expected_kind
        or not isinstance(value["fields"], Mapping)
        or set(value["fields"]) - optional_fields != expected_fields - optional_fields
    ):
        raise HeadlessTransitionError("invalid generated shop item record")
    try:
        item = item_type(**{
            key: _restore_plain(field_value)
            for key, field_value in value["fields"].items()
        })
    except (TypeError, ValueError) as exc:
        raise HeadlessTransitionError("invalid generated shop item record") from exc
    # Re-encoding enforces the admitted concrete type, metadata invariants, and
    # plain-value surface.
    _shop_item_payload(item, expected_kind, owned=owned)
    return item


def _validate_held_snapshot_item(item: GeneratedShopConsumableItem) -> None:
    centers = VANILLA_TAROT_CENTER_ORDER if item.card_type == "Tarot" else PLANET_BY_CENTER
    if (
        item.center_key not in centers or item.base_cost != 3 or (item.card_type == "Tarot" and item.price < 1)
        or item.discovered is not True or item.coupon_original_price is not None
    ):
        raise HeadlessTransitionError("invalid held consumable snapshot metadata")


def _held_snapshot_payload(item: Any) -> dict[str, Any]:
    bonus = gift_bonus(item)
    extra = {"gift_bonus": bonus} if bonus else {}
    if getattr(item, "edition", None) is not None:
        if item.edition != "Negative":
            raise HeadlessTransitionError("unsupported held edition")
        extra["edition"] = item.edition
    if type(item) is GeneratedHeldSpectral:
        if item.retained_duplicate:
            extra["retained_duplicate"] = True
        return {"type": "SPECTRAL", "fields": {"center_key": item.center_key, "price": item.price}, **extra}
    if type(item) is PlanetCard:
        center = getattr(item, "center_key", None)
        prototype = PLANET_BY_CENTER.get(center) if isinstance(center, str) else None
        price = getattr(item, "price", None)
        if prototype is None or vars(item) != {
            **vars(prototype), "center_key": center, "base_cost": 3,
            "price": price, "discovered": True, **extra,
        } or type(item.chips) is not int or type(item.mult) is not int:
            raise HeadlessTransitionError("invalid held Planet snapshot identity")
        metadata = GeneratedShopConsumableItem("Planet", center, item.base_cost, price, item.discovered)
    elif type(item) is GeneratedShopConsumableItem and item.card_type == "Tarot":
        metadata = replace(item, gift_bonus=0, edition=None)
    else:
        raise HeadlessTransitionError("headless snapshot does not support this held consumable")
    payload = _shop_item_payload(metadata, "CONSUMABLE")
    _validate_held_snapshot_item(metadata)
    return {**payload, **extra}


def _restore_held_snapshot_item(value: Any) -> PlanetCard | GeneratedShopConsumableItem | GeneratedHeldSpectral:
    edition = None
    if isinstance(value, Mapping) and "edition" in value:
        value = dict(value)
        edition = value.pop("edition")
        if edition != "Negative":
            raise HeadlessTransitionError("unsupported held edition")
    bonus = 0
    if isinstance(value, Mapping) and "gift_bonus" in value:
        value = dict(value)
        bonus = value.pop("gift_bonus")
        if type(bonus) is not int or bonus <= 0:
            raise HeadlessTransitionError("invalid held Gift Card bonus")
    if isinstance(value, Mapping) and value.get("type") == "SPECTRAL":
        retained = False
        if "retained_duplicate" in value:
            value = dict(value)
            retained = value.pop("retained_duplicate")
            if retained is not True:
                raise HeadlessTransitionError("invalid Spectral duplicate history")
        record = value.get("fields")
        if (
            set(value) != {"type", "fields"} or not isinstance(record, Mapping)
            or set(record) != {"center_key", "price"}
        ):
            raise HeadlessTransitionError("invalid held Spectral record")
        return GeneratedHeldSpectral(
            record["center_key"], record["price"], gift_bonus=bonus, edition=edition,
            retained_duplicate=retained,
        )
    metadata = _restore_shop_item(value, "CONSUMABLE")
    _validate_held_snapshot_item(metadata)
    if metadata.card_type == "Tarot":
        return replace(metadata, gift_bonus=bonus, edition=edition)
    card = deepcopy(PLANET_BY_CENTER[metadata.center_key])
    card.center_key = metadata.center_key
    card.base_cost = metadata.base_cost
    card.price = metadata.price
    if bonus:
        card.gift_bonus = bonus
    if edition is not None:
        card.edition = edition
    card.discovered = metadata.discovered
    return card


def _validate_snapshot_consumable_capacity(state: BalatroState) -> None:
    from games.balatro.env.held_consumables import validate_negative_inventory

    validate_negative_inventory(state)
    held = state.consumables
    if held and (
        type(state.consumable_slots) is not int or len(held) > state.consumable_slots
        or len({id(item) for item in held}) != len(held)
    ):
        raise HeadlessTransitionError("invalid held consumable snapshot capacity")


def _validate_snapshot_inventory(run: HeadlessRunState) -> None:
    from games.balatro.env.shop_playing_card_items import validate_playing_card_inventory
    from games.balatro.env.orbital import validate_presented_orbital_choices
    from games.balatro.env.pack import validate_tag_pack_variants
    validate_tag_pack_variants(run)
    validate_presented_orbital_choices(run)
    validate_playing_card_inventory(run.public)
    from games.balatro.env.shop_pricing import astronomer_active
    from games.balatro.env.shop_repricing import reprice_astronomer_items

    state = run.public
    if (
        state.phase == "SPECTRAL_PACK"
        and len(set(run.pack_choices)) != len(run.pack_choices) and not showman_active(run)
    ):
        raise HeadlessTransitionError("invalid Spectral Pack offers in snapshot")
    if astronomer_active(state) or any(
        getattr(item, "price", None) == 0 for item in state.consumables
    ) or any(
        getattr(item, "coupon_original_price", None) == 0
        for item in (*state.shop_boosters, *state.shop_consumables)
    ):
        reprice_astronomer_items(state, validate_only=True)
    if not run.gros_michel_extinct and any(
        getattr(joker, "center", None) == "j_cavendish" for joker in state.jokers
    ):
        raise HeadlessTransitionError("owned Cavendish requires Gros Michel extinction")
    run.validate_usage_growth()
    run.validate_chaos_rerolls()
    require_valid_held_spectrals(run)
    if any(
        run.generated_center_discovered(item.center_key) is not True
        for item in run.public.consumables
    ):
        raise HeadlessTransitionError("held consumable snapshot disagrees with discovery authority")


def _owned_joker_payload(joker: Any, run: HeadlessRunState) -> dict[str, Any]:
    metadata = owned_joker_metadata(joker, run)
    payload = {
        "item": _shop_item_payload(metadata, "JOKER", owned=True),
        "debuffed": getattr(joker, "debuffed", False),
    }
    if gift_bonus(joker):
        payload["gift_bonus"] = joker.gift_bonus
    for field in JOKER_GROWTH_FIELDS.get(metadata.center_key, ()):
        payload[field] = getattr(joker, field)
    return payload


def _restore_owned_joker(payload: Any, private: Mapping[str, Any]) -> Joker:
    if not isinstance(payload, Mapping) or "item" not in payload or type(payload.get("debuffed")) is not bool:
        raise HeadlessTransitionError("invalid owned Joker snapshot")
    metadata = _restore_shop_item(payload["item"], "JOKER", owned=True)
    if (
        metadata.center_key not in REBUILDABLE_JOKER_CENTERS
        or metadata.discovered is not True or metadata.coupon_original_price is not None
    ):
        raise HeadlessTransitionError("unsupported owned Joker snapshot")
    fields = JOKER_GROWTH_FIELDS.get(metadata.center_key, ())
    expected = {"item", "debuffed"}
    if "gift_bonus" in payload:
        expected.add("gift_bonus")
    expected.update(fields)
    if set(payload) != expected:
        raise HeadlessTransitionError("invalid owned Joker snapshot fields")
    joker = materialize_generated_shop_joker_for_acquisition(
        metadata, ancient_suit=private.get("ancient_suit"),
        idol_target=_restore_plain(private.get("idol_target")),
        castle_suit=private.get("castle_suit"), mail_rebate_rank=private.get("mail_rebate_rank"),
    )
    if fields:
        restore_joker_growth(joker, payload)
    if "gift_bonus" in payload:
        restore_joker_gift(joker, payload["gift_bonus"])
    joker.debuffed = payload["debuffed"]
    return joker


def _restore_owned_joker_order(state: BalatroState, payload: Any) -> JokerOrderState:
    if payload is None and not state.jokers:
        return JokerOrderState([], [])
    if not state.jokers or not isinstance(payload, Mapping) or set(payload) != {"creation", "physical"}:
        raise HeadlessTransitionError("owned Joker snapshot requires exact creation and physical order")
    orders = []
    expected = list(range(len(state.jokers)))
    for key in ("creation", "physical"):
        indices = payload[key]
        if not isinstance(indices, list) or any(type(index) is not int for index in indices) or sorted(indices) != expected:
            raise HeadlessTransitionError("owned Joker snapshot order is not a permutation")
        orders.append([state.jokers[index] for index in indices])
    return JokerOrderState(*orders)


def _has_initial_three_discards(state: BalatroState) -> bool:
    """Only the untouched historical starting boundary encodes its own allowance."""
    return (
        state.phase == "BLIND_SELECT" and state.round == 0 and state.ante == 1
        and not state.jokers and not state.vouchers and state.round_reset_discards_observed
        and state.round_reset_discards == state.discards_remaining == 3
    )


def serialize_headless_run_state(run: HeadlessRunState) -> dict[str, Any]:
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")
    if run.staged_shop_jokers:
        raise HeadlessTransitionError("headless snapshot requires published shop inventory")
    standard_pack = run.public.phase == "STANDARD_PACK"
    spectral_pack = run.public.phase == "SPECTRAL_PACK"
    mega_consumable_pack = run.public.phase in {"TAROT_PACK", "PLANET_PACK"}
    consumable_pack = spectral_pack or mega_consumable_pack
    item_type = BalatroCard if standard_pack else str if consumable_pack else GeneratedShopJokerItem
    if (run.pack_choices or consumable_pack) and (
        not generated_pack_shape_is_exact(
            run.public.phase, run.pack_return_phase, run.pack_choices_remaining,
            len(run.pack_choices),
        )
        or any(type(item) is not item_type for item in run.pack_choices)
        or (spectral_pack and (
            any(item not in VANILLA_SPECTRAL_CENTER_ORDER for item in run.pack_choices)
        ))
    ):
        raise HeadlessTransitionError("headless snapshot does not yet support pack-choice objects")
    if mega_consumable_pack:
        validate_skip_pack_exact(run)
    validate_arcana_target_selection(run)
    _validate_snapshot_consumable_capacity(run.public)
    run.validate_unplayed_markers()

    cards = run.require_playing_card_order()
    indices = {id(card): index for index, card in enumerate(cards)}

    def refs(values: list[BalatroCard] | None) -> list[int] | None:
        if values is None:
            return None
        try:
            return [indices[id(card)] for card in values]
        except KeyError as exc:
            raise HeadlessTransitionError("headless snapshot card zone is outside owned order") from exc

    public_payload: dict[str, Any] = {}
    for name, value in vars(run.public).items():
        if name == "unplayed_cards":
            if value is not None:
                raise HeadlessTransitionError("a derived Remaining view cannot be a snapshot zone")
            continue
        if name == "shop_playing_cards" and value == []:
            continue
        if name == "temporary_tag_hand_size" and value == 0:
            continue
        if name in _CARD_ZONE_FIELDS:
            public_payload[name] = refs(value)
        elif name == "blind":
            public_payload[name] = _blind_payload(value)
        elif name == "jokers":
            public_payload[name] = [_owned_joker_payload(joker, run) for joker in value]
        elif name == "consumables":
            public_payload[name] = [_held_snapshot_payload(item) for item in value]
        elif name in _SHOP_FIELDS:
            public_payload[name] = [
                _shop_item_payload(item, _SHOP_FIELDS[name]) for item in value
            ]
        else:
            public_payload[name] = _plain_value(value)

    _validate_snapshot_inventory(run)

    joker_order = run.require_joker_order_state()

    progression = (
        None
        if run.blind_progression_state is None
        else _plain_value({
            key: value for key, value in asdict(run.blind_progression_state).items()
            if key not in _OPTIONAL_PROGRESSION_FIELDS or value is not None
        })
    )
    private = {name: _plain_value(getattr(run, name)) for name in _PRIVATE_SCALARS}
    if run.arcana_target_selection is not None:
        private["arcana_target_selection"] = _plain_value(run.arcana_target_selection)
    if run.held_arcana_target_selection is not None:
        private["held_arcana_target_selection"] = _plain_value(run.held_arcana_target_selection)
    if run.original_card_changes:
        private["original_card_changes"] = _plain_value(run.original_card_changes)
    if run.public.jokers:
        joker_indices = {id(joker): index for index, joker in enumerate(run.public.jokers)}
        private["joker_order"] = {
            "creation": [joker_indices[id(joker)] for joker in joker_order.creation_order],
            "physical": [joker_indices[id(joker)] for joker in joker_order.physical_order],
        }

    for name in ("hands_played", "unused_discards", "d6_reroll_count", "chaos_rerolls"):
        counter = getattr(run, name)
        if counter is not None:
            private[name] = counter
    if run.idol_target is not None:
        private["idol_target"] = _plain_value(run.idol_target)
    if run.mail_rebate_rank is not None:
        private["mail_rebate_rank"] = run.mail_rebate_rank
    if run.ancient_suit is not None:
        private["ancient_suit"] = run.ancient_suit
    from games.balatro.env.to_do_list_round import validate_offers

    validate_offers(run)
    if run.tag_pack_variants:
        private["tag_pack_variants"] = _plain_value(run.tag_pack_variants)
    if run.orbital_choices is not None:
        private["orbital_choices"] = _plain_value(run.orbital_choices)
    if run.joker_hand_order is not None:
        private["joker_hand_order"] = _plain_value(run.joker_hand_order)
    if run.castle_suit is not None:
        private["castle_suit"] = run.castle_suit
    # Preserve the historical wire format while the public counters prove
    # the baseline. Persist it privately as soon as that stops being true.
    if run.initial_discard_allowance is not None and not (
        run.initial_discard_allowance == 3 and _has_initial_three_discards(run.public)
    ):
        private["initial_discard_allowance"] = run.initial_discard_allowance
    if run.has_valid_round_save():
        private["saved_by_mr_bones"] = True
    if run.opening_draw_capacity is not None:
        private["opening_draw_capacity"] = run.opening_draw_capacity
    if run.pillar_debuff_snapshot is not None:
        private["pillar_debuff_snapshot"] = _plain_value(run.pillar_debuff_snapshot)
    if run.removed_original_cards:
        if all(rank == "6" for rank, _ in run.removed_original_cards):
            private["removed_base_six_suits"] = _plain_value(
                tuple(suit for _, suit in run.removed_original_cards)
            )
        else:
            private["removed_original_cards"] = _plain_value(run.removed_original_cards)
    if run.round_voucher is not None:
        from games.balatro.env.shop_voucher_generation import validate_round_voucher
        validate_round_voucher(run)
        private["round_voucher"] = _plain_value(run.round_voucher)
    if run.profile_unlocks_enabled is not None:
        if type(run.profile_unlocks_enabled) is not bool:
            raise HeadlessTransitionError("invalid profile unlock mode")
        private["profile_unlocks_enabled"] = run.profile_unlocks_enabled
    if run.playing_cards_bought is not None:
        if type(run.playing_cards_bought) is not int or run.playing_cards_bought < 0:
            raise HeadlessTransitionError("invalid playing-card purchase history")
        private["playing_cards_bought"] = run.playing_cards_bought
    if run.blank_redeems is not None:
        if type(run.blank_redeems) is not int or run.blank_redeems < 0:
            raise HeadlessTransitionError("invalid Blank usage in snapshot")
        private["blank_redeems"] = run.blank_redeems
    if run.gros_michel_extinct:
        private["gros_michel_extinct"] = True
    if run.pack_choices:
        private["pack_choices"] = [
            _card_payload(item) if standard_pack else item if consumable_pack else _shop_item_payload(item, "JOKER")
            for item in run.pack_choices
        ]
    return {
        "schema": HEADLESS_RUN_STATE_SCHEMA,
        "seed": run.seed,
        "rng": run.rng_snapshot(),
        "cards": [_card_payload(card) for card in cards],
        "public": public_payload,
        "private_zones": {
            "draw_pile": refs(run.draw_pile),
            "discard_pile": refs(run.discard_pile),
            "played_pile": refs(run.played_pile),
            "wheel_flipped": refs(run.wheel_flipped),
        },
        "blind_progression": progression,
        "boss_selection": _boss_selection_payload(run.boss_selection_state),
        "tag_profile": _tag_profile_payload(run.tag_profile_state),
        "private": private,
    }


def _restore_card(record: Any, card_fields: set[str]) -> BalatroCard:
    if not isinstance(record, Mapping) or set(record) != card_fields:
        raise HeadlessTransitionError("invalid card record in headless snapshot")
    return BalatroCard(**{key: _restore_plain(value) for key, value in record.items()})


def restore_headless_run_state(payload: Mapping[str, Any]) -> HeadlessRunState:
    if not isinstance(payload, Mapping) or payload.get("schema") not in (
        HEADLESS_RUN_STATE_SCHEMA, _PRE_MARKER_SCHEMA,
    ):
        raise HeadlessTransitionError("unsupported headless run-state snapshot schema")
    expected_keys = {
        "schema", "seed", "rng", "cards", "public", "private_zones",
        "blind_progression", "boss_selection", "tag_profile", "private",
    }
    if set(payload) != expected_keys:
        raise HeadlessTransitionError("headless run-state snapshot fields are incomplete")

    card_payloads = payload["cards"]
    if not isinstance(card_payloads, list):
        raise HeadlessTransitionError("headless snapshot cards must be a list")
    card_fields = {field.name for field in fields(BalatroCard)}
    cards: list[BalatroCard] = []
    for record in card_payloads:
        cards.append(_restore_card(record, card_fields))

    def card_refs(value: Any) -> list[BalatroCard] | None:
        if value is None:
            return None
        if (
            not isinstance(value, list)
            or any(type(index) is not int or index < 0 or index >= len(cards) for index in value)
        ):
            raise HeadlessTransitionError("invalid card references in headless snapshot")
        return [cards[index] for index in value]

    public_payload = payload["public"]
    private = payload["private"]
    optional_fields = {
        "ancient_suit",
        "initial_discard_allowance",
        "saved_by_mr_bones",
        "idol_target", "castle_suit", "joker_hand_order", "orbital_choices", "tag_pack_variants", "mail_rebate_rank", "opening_draw_capacity",
        "pillar_debuff_snapshot", "removed_base_six_suits", "removed_original_cards", "gros_michel_extinct", "blank_redeems", "playing_cards_bought",
        "profile_unlocks_enabled", "round_voucher",
        "pack_choices", "joker_order", "arcana_target_selection", "held_arcana_target_selection", "original_card_changes",
        "hands_played", "unused_discards", "d6_reroll_count", "chaos_rerolls",
    }
    if not isinstance(private, Mapping) or set(private) - optional_fields != set(_PRIVATE_SCALARS):
        raise HeadlessTransitionError("invalid private fields in headless snapshot")
    if "saved_by_mr_bones" in private and private["saved_by_mr_bones"] is not True:
        raise HeadlessTransitionError("invalid Mr. Bones evidence")
    if any(private[key] is None for key in optional_fields & private.keys()):
        raise HeadlessTransitionError("invalid null optional field in headless snapshot")

    optional_public = {"temporary_tag_hand_size", "shop_playing_cards"}
    expected_public = set(vars(BalatroState())) - optional_public - {"unplayed_cards"}
    if not isinstance(public_payload, Mapping) or set(public_payload) - optional_public != expected_public:
        raise HeadlessTransitionError("headless public snapshot fields are incomplete")
    temporary_hand_size = public_payload.get("temporary_tag_hand_size", 0)
    if type(temporary_hand_size) is not int or temporary_hand_size < 0 or temporary_hand_size % 3:
        raise HeadlessTransitionError("invalid temporary Tag hand size in headless snapshot")
    state = BalatroState()
    for name, value in public_payload.items():
        if name in _CARD_ZONE_FIELDS:
            setattr(state, name, card_refs(value))
        elif name == "blind":
            if value is None:
                state.blind = None
            elif isinstance(value, Mapping) and set(value) == {
                "type", "requirement", "reward", "disabled", "tag_key"
            }:
                try:
                    state.blind = Blind(
                        BlindType(value["type"]),
                        value["requirement"],
                        value["reward"],
                        disabled=value["disabled"],
                        tag_key=value["tag_key"],
                    )
                except (TypeError, ValueError) as exc:
                    raise HeadlessTransitionError("invalid Blind in headless snapshot") from exc
            else:
                raise HeadlessTransitionError("invalid Blind record in headless snapshot")
        elif name == "jokers":
            if not isinstance(value, list):
                raise HeadlessTransitionError("invalid owned Joker snapshot inventory")
            state.jokers = [_restore_owned_joker(item, private) for item in value]
        elif name == "consumables":
            if not isinstance(value, list):
                raise HeadlessTransitionError("invalid held consumable snapshot inventory")
            state.consumables = [_restore_held_snapshot_item(item) for item in value]
        elif name in _SHOP_FIELDS:
            if not isinstance(value, list):
                raise HeadlessTransitionError("invalid generated shop inventory")
            setattr(
                state,
                name,
                [_restore_shop_item(item, _SHOP_FIELDS[name]) for item in value],
            )
        else:
            setattr(state, name, _restore_plain(value))

    _validate_snapshot_consumable_capacity(state)
    zones = payload["private_zones"]
    zone_keys = {"draw_pile", "discard_pile", "played_pile"}
    if payload["schema"] == HEADLESS_RUN_STATE_SCHEMA:
        zone_keys.add("wheel_flipped")
    if not isinstance(zones, Mapping) or set(zones) != zone_keys:
        raise HeadlessTransitionError("invalid private zones in headless snapshot")
    private_values = {
        key: _restore_plain(value) for key, value in private.items() if key not in {"pack_choices", "joker_order"}
    }
    # Only an untouched initial boundary proves the historical allowance.
    # Never infer it from a later Voucher/Joker-adjusted counter.
    if (
        "initial_discard_allowance" not in private_values
        and _has_initial_three_discards(state)
    ):
        private_values["initial_discard_allowance"] = 3
    if "removed_base_six_suits" in private_values:
        six_suits = private_values.pop("removed_base_six_suits")
        if "removed_original_cards" in private_values or type(six_suits) is not tuple:
            raise HeadlessTransitionError("invalid original-card removal history")
        private_values["removed_original_cards"] = tuple(("6", suit) for suit in six_suits)
    pack_payload = private.get("pack_choices", [])
    if "pack_choices" in private and (
        not isinstance(pack_payload, list)
        or not generated_pack_shape_is_exact(
            state.phase, private["pack_return_phase"], private["pack_choices_remaining"],
            len(pack_payload),
        )
    ):
        raise HeadlessTransitionError("invalid generated pack snapshot")
    if state.phase == "SPECTRAL_PACK" and (
        any(item not in VANILLA_SPECTRAL_CENTER_ORDER for item in pack_payload)
    ):
        raise HeadlessTransitionError("invalid Spectral Pack offers in snapshot")
    progression_payload = payload["blind_progression"]
    progression = None
    if progression_payload is not None:
        expected_progression = {field.name for field in fields(BlindProgressionState)}
        if (
            not isinstance(progression_payload, Mapping)
            or set(progression_payload) - _OPTIONAL_PROGRESSION_FIELDS
            != expected_progression - _OPTIONAL_PROGRESSION_FIELDS
        ):
            raise HeadlessTransitionError("invalid blind progression in headless snapshot")
        try:
            progression = BlindProgressionState(**{
                key: _restore_plain(value) for key, value in progression_payload.items()
            })
        except (TypeError, ValueError) as exc:
            raise HeadlessTransitionError("invalid blind progression in headless snapshot") from exc

    joker_order = _restore_owned_joker_order(state, private.get("joker_order"))
    try:
        restored = HeadlessRunState(
            public=state,
            seed=payload["seed"],
            rng_state=payload["rng"],
            playing_card_order=cards,
            joker_order_state=joker_order,
            blind_progression_state=progression,
            boss_selection_state=_restore_boss_selection(payload["boss_selection"]),
            tag_profile_state=_restore_tag_profile(payload["tag_profile"]),
            draw_pile=card_refs(zones["draw_pile"]) or [],
            discard_pile=card_refs(zones["discard_pile"]) or [],
            played_pile=card_refs(zones["played_pile"]) or [],
            # A legacy snapshot carries no history. Facing cannot reconstruct it.
            wheel_flipped=card_refs(zones.get("wheel_flipped")),
            pack_choices=[
                _restore_card(item, card_fields) if state.phase == "STANDARD_PACK"
                else item if state.phase in {"SPECTRAL_PACK", "TAROT_PACK", "PLANET_PACK"}
                else _restore_shop_item(item, "JOKER")
                for item in pack_payload
            ],
            **private_values,
        )
    except (TypeError, ValueError) as exc:
        raise HeadlessTransitionError("invalid headless run-state snapshot") from exc
    restored.validate_unplayed_markers()
    from games.balatro.env.shop_pricing import require_owned_edition_price

    for joker in restored.public.jokers:
        require_owned_edition_price(restored.public, joker)
    _validate_snapshot_inventory(restored)
    if state.phase in {"TAROT_PACK", "PLANET_PACK"}:
        validate_skip_pack_exact(restored)
    validate_arcana_target_selection(restored)
    return restored
