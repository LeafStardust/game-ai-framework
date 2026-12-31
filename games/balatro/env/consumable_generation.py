"""Seeded center selection shared by exact consumable generation boundaries."""

from collections.abc import Collection

from games.balatro.env.consumable_centers import (
    REGULAR_SPECTRAL_CENTER_KEYS,
    current_consumable_pool_from_eligible_keys,
)
from games.balatro.env.rng import BalatroRNG


def poll_consumable_center(
    rng: BalatroRNG,
    pool: tuple[str, ...],
    pool_key: str,
) -> tuple[str, int]:
    """Advance vanilla's base node and successive unavailable-position retries."""
    center = pool[rng.pseudorandom_element_index(len(pool), pool_key)]
    resamples = 0
    while center == "UNAVAILABLE":
        resamples += 1
        retry_key = f"{pool_key}_resample{resamples + 1}"
        center = pool[rng.pseudorandom_element_index(len(pool), retry_key)]
    return center, resamples


def poll_held_tarot_center(
    rng: BalatroRNG,
    ante: int,
    eligible_keys: Collection[str],
    *,
    key_append: str,
) -> tuple[str, int]:
    """Poll a non-soulable Tarot for the specified creation event."""
    if type(ante) is not int:
        raise TypeError("held Tarot generation requires an exact integer Ante")
    if key_append not in ("8ba", "hal", "emp", "car", "sup", "vag"):
        raise ValueError("unsupported held Tarot RNG domain")
    pool = current_consumable_pool_from_eligible_keys("Tarot", eligible_keys)
    return poll_consumable_center(rng, pool, f"Tarot{key_append}{ante}")


def poll_held_spectral_center(
    rng: BalatroRNG,
    ante: int,
    eligible_keys: Collection[str],
    *,
    key_append: str = "sea",
) -> tuple[str, int]:
    """Poll a held non-soulable Spectral from authoritative eligibility."""
    if type(ante) is not int:
        raise TypeError("held Spectral generation requires an exact integer Ante")
    if key_append not in ("sea", "sixth"):
        raise ValueError("unsupported held Spectral RNG domain")
    pool = current_consumable_pool_from_eligible_keys("Spectral", eligible_keys)
    return poll_consumable_center(rng, pool, f"Spectral{key_append}{ante}")


def poll_spectral_pack_center(
    rng: BalatroRNG, ante: int, occupied: set[str], *, key_append: str = "spe",
) -> str:
    """Resolve vanilla's soulable Spectral creation in source order."""
    hidden_stream = f"soul_Spectral{ante}"
    forced = None
    if "c_soul" not in occupied and rng.random(hidden_stream) > 0.997:
        forced = "c_soul"
    if "c_black_hole" not in occupied and rng.random(hidden_stream) > 0.997:
        forced = "c_black_hole"
    if forced is not None:
        return forced
    pool = current_consumable_pool_from_eligible_keys(
        "Spectral", REGULAR_SPECTRAL_CENTER_KEYS - occupied,
    )
    center, _ = poll_consumable_center(rng, pool, f"Spectral{key_append}{ante}")
    return center


def poll_celestial_pack_center(
    rng: BalatroRNG, ante: int, eligible: Collection[str], occupied: set[str],
) -> str:
    """Resolve one soulable Planet offer using the Celestial pack streams."""
    if "c_black_hole" not in occupied and rng.random(f"soul_Planet{ante}") > 0.997:
        return "c_black_hole"
    pool = current_consumable_pool_from_eligible_keys("Planet", set(eligible) - occupied)
    center, _ = poll_consumable_center(rng, pool, f"Planetpl1{ante}")
    return center


def poll_arcana_tarot_center(
    rng: BalatroRNG, ante: int, eligible: Collection[str], occupied: set[str],
) -> str:
    """Resolve one soulable Tarot offer from the Arcana pack streams."""
    if "c_soul" not in occupied and rng.random(f"soul_Tarot{ante}") > 0.997:
        return "c_soul"
    pool = current_consumable_pool_from_eligible_keys("Tarot", set(eligible) - occupied)
    center, _ = poll_consumable_center(rng, pool, f"Tarotar1{ante}")
    return center
