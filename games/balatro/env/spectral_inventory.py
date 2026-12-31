"""Exact held Spectral generation for the admitted game profile."""

from dataclasses import dataclass, replace

from games.balatro.jokers.showman import showman_active
from games.balatro.env.consumable_centers import REGULAR_SPECTRAL_CENTER_KEYS
from games.balatro.env.consumable_generation import poll_held_spectral_center, poll_spectral_pack_center
from games.balatro.env.shop_pricing import vanilla_card_cost
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_shop_discount_percent_for_vouchers


@dataclass(frozen=True, slots=True)
class GeneratedHeldSpectral:
    center_key: str
    price: int
    gift_bonus: int = 0
    edition: str | None = None
    retained_duplicate: bool = False

    category = "SPECTRAL"
    base_cost = 4
    discovered = True

    def __post_init__(self) -> None:
        if type(self.retained_duplicate) is not bool:
            raise HeadlessTransitionError("invalid Spectral duplicate history")
        if not isinstance(self.center_key, str) or self.center_key not in REGULAR_SPECTRAL_CENTER_KEYS:
            raise HeadlessTransitionError("held Spectral requires an exact regular center")
        if type(self.price) is not int or self.price < 1:
            raise HeadlessTransitionError("held Spectral requires exact pricing")


def reprice_held_spectral(
    item: GeneratedHeldSpectral, *, inflation: int, discount_percent: int
) -> GeneratedHeldSpectral:
    return replace(item, price=vanilla_card_cost(
        item.base_cost,
        edition=item.edition,
        inflation=inflation,
        discount_percent=discount_percent,
    ))


def require_held_spectral_authority(run: HeadlessRunState) -> None:
    """Require the pinned Spectral profile and absence of unowned modifiers."""
    discovery = run.generation_discovery
    profile = run.tag_profile_state
    if discovery is None or profile is None or any(
        type(discovery.get(key)) is not bool
        or discovery[key] != (key in profile.discovered_center_keys)
        for key in REGULAR_SPECTRAL_CENTER_KEYS
    ):
        raise HeadlessTransitionError("Held Spectral generation requires pristine-profile Spectral authority")
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError("Held Spectral pool modifiers are not owned")


def _held_spectral_centers(run: HeadlessRunState) -> set[str]:
    held = set()
    for item in run.public.consumables:
        if type(item) is GeneratedHeldSpectral:
            held.add(item.center_key)
        elif str(getattr(item, "category", getattr(item, "card_type", ""))).upper() not in {
            "TAROT", "PLANET",
        }:
            raise HeadlessTransitionError("Held Spectral generation requires exact held consumable identities")
    return set() if showman_active(run) else held


@dataclass(frozen=True)
class GeneratedNormalSpectralPack:
    run: HeadlessRunState
    centers: tuple[str, ...]


def generate_normal_spectral_pack(run: HeadlessRunState) -> GeneratedNormalSpectralPack:
    return generate_spectral_pack(run, pack_size=2)


def generate_spectral_pack(run: HeadlessRunState, *, pack_size: int) -> GeneratedNormalSpectralPack:
    if type(pack_size) is not int or pack_size not in (2, 4):
        raise HeadlessTransitionError("Spectral Pack requires two or four offers")
    state = run.public
    if state.deck_name != "RED" or state.stake_name != "WHITE" or type(state.ante) is not int:
        raise HeadlessTransitionError("Spectral Pack requires exact Red/White Ante")
    require_held_spectral_authority(run)
    occupied = _held_spectral_centers(run)
    next_run = run.copy()
    centers = []
    duplicates = showman_active(run)
    for _ in range(pack_size):
        center = poll_spectral_pack_center(next_run.rng, state.ante, occupied)
        centers.append(center)
        if not duplicates:
            occupied.add(center)
    return GeneratedNormalSpectralPack(next_run, tuple(centers))


def held_spectral_price(state, *, edition: str | None = None) -> int:
    """Use the same authoritative modifiers for generation and snapshot validation."""
    discount = expected_shop_discount_percent_for_vouchers(state)
    if (
        discount is None
        or state.shop_discount_percent_observed is not True
        or type(state.shop_discount_percent) is not int
        or state.shop_discount_percent != discount
        or state.shop_inflation_observed is not True
    ):
        raise HeadlessTransitionError("Held Spectral generation requires exact Spectral price inputs")
    return vanilla_card_cost(
        GeneratedHeldSpectral.base_cost,
        edition=edition,
        inflation=state.shop_inflation,
        discount_percent=discount,
    )


def retain_showman_duplicates(run: HeadlessRunState) -> None:
    """Preserve existing physical copies when Showman's generation exception ends."""
    seen = set()
    for index, item in enumerate(run.public.consumables):
        if type(item) is not GeneratedHeldSpectral or item.edition is not None:
            continue
        if item.center_key in seen:
            run.public.consumables[index] = replace(item, retained_duplicate=True)
        else:
            seen.add(item.center_key)


def require_valid_held_spectrals(run: HeadlessRunState) -> None:
    """Check the inventory before restoring or spending a held Spectral."""
    held = [item for item in run.public.consumables if type(item) is GeneratedHeldSpectral]
    if held:
        require_held_spectral_authority(run)
        if any(item.retained_duplicate for item in held) and run.generated_center_discovered("j_ring_master") is not True:
            raise HeadlessTransitionError("retained Spectral duplicates require Showman discovery")
        if len({id(item) for item in held}) != len(held):
            raise HeadlessTransitionError("duplicate held Spectral identity")
        ordinary = [
            item.center_key for item in held if item.edition is None and not item.retained_duplicate
        ]
        if (not showman_active(run) and len(set(ordinary)) != len(ordinary)) or any(
            item.edition not in (None, "Negative")
            or item.price != held_spectral_price(run.public, edition=item.edition)
            for item in held
        ):
            raise HeadlessTransitionError("invalid held Spectral inventory or price")
        slots = run.public.consumable_slots
        if type(slots) is not int or len(run.public.consumables) > slots:
            raise HeadlessTransitionError("held Spectral exceeds consumable capacity")
        if any(run.generated_center_discovered(item.center_key) is not True for item in held):
            raise HeadlessTransitionError("held Spectral disagrees with discovery authority")


def generate_held_spectral(run: HeadlessRunState, *, key_append: str = "sea") -> None:
    """Generate and publish one Spectral on the caller's isolated play state."""
    state = run.public
    if type(state.consumable_slots) is not int or state.consumable_slots < 0:
        raise HeadlessTransitionError("Held Spectral generation requires exact consumable capacity")
    if len(state.consumables) >= state.consumable_slots:
        return

    require_held_spectral_authority(run)
    held = _held_spectral_centers(run)

    price = held_spectral_price(state)
    center, _ = poll_held_spectral_center(
        run.rng, state.ante, REGULAR_SPECTRAL_CENTER_KEYS - held, key_append=key_append
    )
    state.consumables.append(GeneratedHeldSpectral(center, price))
    run.generation_discovery[center] = True
    run.tag_profile_state = TagProfileState(run.tag_profile_state.discovered_center_keys | {center})
