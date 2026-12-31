"""Exact seeded offer generation for Arcana Packs."""

from dataclasses import dataclass

from games.balatro.env.consumable_centers import VANILLA_TAROT_CENTER_ORDER
from games.balatro.env.consumable_generation import poll_arcana_tarot_center, poll_spectral_pack_center
from games.balatro.env.shop_consumable_generation_state import (
    _showman_present,
    _visible_consumable_record,
    eligible_consumable_records_from_state,
)
from games.balatro.env.shop_generation import require_exact_normal_shop_ante
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, require_held_spectral_authority
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


@dataclass(frozen=True)
class GeneratedMegaArcanaPack:
    run: HeadlessRunState
    centers: tuple[str, ...]


def generate_mega_arcana_pack(run: HeadlessRunState) -> GeneratedMegaArcanaPack:
    """Generate the five ordered offers for a known Mega Arcana Pack."""
    return generate_arcana_pack(run, pack_size=5)


def generate_arcana_pack(run: HeadlessRunState, *, pack_size: int) -> GeneratedMegaArcanaPack:
    """Generate ordered offers for an authoritative Arcana size."""
    if type(pack_size) is not int or pack_size not in {3, 5}:
        raise HeadlessTransitionError("Arcana Pack requires an exact offer count")
    state = run.public
    ante = require_exact_normal_shop_ante(state)
    if (
        state.deck_name != "RED" or state.stake_name != "WHITE"
        or state.vouchers_observed is not True
        or not run.pending_tags_are_exact()
        or type(run.generated_center_discovered("c_soul")) is not bool
    ):
        raise HeadlessTransitionError("Arcana Pack requires exact Red/White generation authority")
    omen_globe = "v_omen_globe" in state.vouchers
    if omen_globe:
        require_held_spectral_authority(run)
        if type(run.generated_center_discovered("c_black_hole")) is not bool:
            raise HeadlessTransitionError("Omen Globe requires exact hidden Spectral authority")

    eligible = {record["key"] for record in eligible_consumable_records_from_state(run, "Tarot")}
    if not eligible <= set(VANILLA_TAROT_CENTER_ORDER):
        raise HeadlessTransitionError("Arcana Pack Tarot pool contains an unknown center")
    occupied: set[str] = set()
    for item in state.consumables:
        if type(item) is GeneratedHeldSpectral:
            occupied.add(item.center_key)
            continue
        record = _visible_consumable_record(item)
        if record is None:
            raise HeadlessTransitionError("Arcana Pack requires exact held consumable identities")
        occupied.add(record["key"])

    duplicates = _showman_present(run)
    if duplicates:
        occupied.clear()
    generated = run.copy()
    offers = []
    for _ in range(pack_size):
        if omen_globe and generated.rng.random("omen_globe") > 0.8:
            center = poll_spectral_pack_center(generated.rng, ante, occupied, key_append="ar2")
        else:
            center = poll_arcana_tarot_center(generated.rng, ante, eligible, occupied)
        offers.append(center)
        if not duplicates:
            occupied.add(center)
    return GeneratedMegaArcanaPack(generated, tuple(offers))
