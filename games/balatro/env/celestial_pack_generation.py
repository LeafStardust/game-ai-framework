"""Seeded Celestial Pack generation for shop and Meteor entry."""

from dataclasses import dataclass

from games.balatro.env.consumable_centers import VANILLA_PLANET_CENTER_ORDER
from games.balatro.env.consumable_generation import poll_celestial_pack_center
from games.balatro.env.shop_consumable_generation_state import (
    _showman_present,
    _visible_consumable_record,
    eligible_consumable_records_from_state,
)
from games.balatro.env.shop_generation import require_exact_normal_shop_ante
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.hand import PokerHand
from games.balatro.planets import PLANET_CARDS


_PLANET_BY_HAND = {planet.hand_type: f"c_{key.lower()}" for key, planet in PLANET_CARDS.items()}
# G.handlist uses the strongest hand first. A tie retains its first entry.
_TELESCOPE_HAND_ORDER = tuple(hand.value for hand in reversed(PokerHand))


@dataclass(frozen=True)
class GeneratedMegaCelestialPack:
    run: HeadlessRunState
    centers: tuple[str, ...]


def _telescope_center(run: HeadlessRunState) -> str | None:
    state = run.public
    if "v_telescope" not in state.vouchers:
        return None
    played = state.hand_play_counts
    visible = set(state.visible_poker_hands)
    if (
        played.keys() != _PLANET_BY_HAND.keys() or not visible <= _PLANET_BY_HAND.keys()
        or any(type(count) is not int or count < 0 for count in played.values())
    ):
        raise HeadlessTransitionError("Telescope requires exact visible hand history")
    hand = max(
        (key for key in _TELESCOPE_HAND_ORDER if key in visible and played[key] > 0),
        key=played.__getitem__,
        default=None,
    )
    return _PLANET_BY_HAND.get(hand)


def generate_mega_celestial_pack(run: HeadlessRunState) -> GeneratedMegaCelestialPack:
    return generate_celestial_pack(run, pack_size=5)


def generate_celestial_pack(run: HeadlessRunState, *, pack_size: int) -> GeneratedMegaCelestialPack:
    """Draw only the offers present in the selected pack."""
    if type(pack_size) is not int or pack_size not in (3, 5):
        raise HeadlessTransitionError("Celestial Pack requires three or five offers")
    state = run.public
    ante = require_exact_normal_shop_ante(state)
    if (
        state.deck_name != "RED" or state.stake_name != "WHITE"
        or state.vouchers_observed is not True
        or not run.pending_tags_are_exact()
        or type(run.generated_center_discovered("c_black_hole")) is not bool
    ):
        raise HeadlessTransitionError("Celestial Pack requires exact Red/White generation authority")

    eligible = {record["key"] for record in eligible_consumable_records_from_state(run, "Planet")}
    if not eligible <= set(VANILLA_PLANET_CENTER_ORDER):
        raise HeadlessTransitionError("Celestial Pack Planet pool contains an unknown center")
    occupied: set[str] = set()
    for item in state.consumables:
        if type(item) is GeneratedHeldSpectral:
            continue
        record = _visible_consumable_record(item)
        if record is None:
            raise HeadlessTransitionError("Celestial Pack requires exact held consumable identities")
        if record["type"] == "Planet":
            occupied.add(record["key"])

    forced = _telescope_center(run)
    duplicates = _showman_present(run)
    if duplicates:
        occupied.clear()
    generated = run.copy()
    offers = []
    for index in range(pack_size):
        center = forced if index == 0 and forced is not None else poll_celestial_pack_center(
            generated.rng, ante, eligible, occupied,
        )
        offers.append(center)
        if not duplicates:
            occupied.add(center)
    return GeneratedMegaCelestialPack(generated, tuple(offers))
