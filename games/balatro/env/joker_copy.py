"""Physical inventory-only copies shared by Ankh and Invisible Joker."""

from copy import deepcopy

from games.balatro.blinds.blind import BlindType
from games.balatro.env.joker_removal import INVENTORY_ONLY_JOKER_REMOVAL_TYPES
from games.balatro.env.joker_tactical_capabilities import joker_edition_lifecycle_is_exact
from games.balatro.env.shop_pricing import set_owned_joker_edition
from games.balatro.env.transition import (
    _EXACT_R1_JOKER_ACQUISITION_TYPES, HeadlessRunState, HeadlessTransitionError,
)
from games.balatro.joker import Joker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.canio import CanioJoker
from games.balatro.jokers.chicot import ChicotJoker
from games.balatro.jokers.perkeo import PerkeoJoker


def copy_inventory_joker(run: HeadlessRunState, source: Joker, name: str) -> Joker:
    source_edition = getattr(source, "edition", False)
    if (
        not joker_edition_lifecycle_is_exact(
            type(source), source_edition, center_key=getattr(source, "center", None),
        )
        or type(source) not in (
            *_EXACT_R1_JOKER_ACQUISITION_TYPES, CampfireJoker, CanioJoker, ChicotJoker, PerkeoJoker,
        )
        or type(source) not in INVENTORY_ONLY_JOKER_REMOVAL_TYPES
    ):
        raise HeadlessTransitionError(f"{name} selected Joker copy variant is not exact")
    if type(source) is ChicotJoker:
        blind = run.public.blind
        if blind is not None and blind.type == BlindType.BOSS and blind.disabled is not True:
            # card.lua 596. Disabling a live Boss is not an inventory-only copy.
            raise HeadlessTransitionError(f"{name} requires the active Chicot Boss callback")
    copied = deepcopy(source)
    copied.live_id = None
    if hasattr(copied, "area_index"):
        copied.area_index = None
    copied_edition = None if source_edition == "Negative" else source_edition
    set_owned_joker_edition(run.public, copied, copied_edition, name)
    return copied
