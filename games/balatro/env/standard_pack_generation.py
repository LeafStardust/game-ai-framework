"""Exact seeded offers for the fixed Mega Standard Pack."""

from dataclasses import dataclass

from games.balatro.card import BalatroCard
from games.balatro.env.card_order import VANILLA_BASE_CREATION_ORDER
from games.balatro.env.shop_generation import edition_from_roll, require_exact_normal_shop_ante
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_joker_edition_rate_for_vouchers


# Vanilla Enhanced center order, excluding the forced Base center.
_ENHANCED_POOL = ("Bonus", "Mult", "Wild", "Glass", "Steel", "Stone", "Gold", "Lucky")


@dataclass(frozen=True)
class GeneratedMegaStandardPack:
    run: HeadlessRunState
    offers: tuple[BalatroCard, ...]


def generate_mega_standard_pack(run: HeadlessRunState) -> GeneratedMegaStandardPack:
    """Produce five offers and advance only their keyed RNG streams."""
    state = run.public
    ante = require_exact_normal_shop_ante(state)
    rate = state.joker_generation_edition_rate
    if (
        state.deck_name != "RED" or state.stake_name != "WHITE"
        or type(rate) not in (int, float)
        or rate != expected_joker_edition_rate_for_vouchers(state)
    ):
        raise HeadlessTransitionError("Standard Pack requires exact Red/White edition authority")

    generated = run.copy()
    rng = generated.rng
    offers = []
    for _ in range(5):
        enhancement = None
        if rng.random(f"stdset{ante}") > 0.6:
            index = rng.pseudorandom_element_index(len(_ENHANCED_POOL), f"Enhancedsta{ante}")
            enhancement = _ENHANCED_POOL[index]
        index = rng.pseudorandom_element_index(len(VANILLA_BASE_CREATION_ORDER), f"frontsta{ante}")
        rank, suit = VANILLA_BASE_CREATION_ORDER[index]
        edition = edition_from_roll(
            rng.random(f"standard_edition{ante}"), 2 * rate, allow_negative=False,
        )

        seal = None
        if rng.random(f"stdseal{ante}") > 0.8:
            roll = rng.random(f"stdsealtype{ante}")
            if roll > 0.75:
                seal = "Red"
            elif roll > 0.5:
                seal = "Blue"
            elif roll > 0.25:
                seal = "Gold"
            else:
                seal = "Purple"
        offers.append(BalatroCard(rank, suit, enhancement=enhancement, edition=edition, seal=seal))
    return GeneratedMegaStandardPack(generated, tuple(offers))
