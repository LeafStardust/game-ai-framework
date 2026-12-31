"""Exact seeded offers for Standard Packs."""

from dataclasses import dataclass

from games.balatro.card import BalatroCard
from games.balatro.env.card_order import VANILLA_BASE_CREATION_ORDER, VANILLA_ENHANCED_POOL, seal_from_roll
from games.balatro.env.shop_generation import edition_from_roll, require_exact_normal_shop_ante
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import expected_joker_edition_rate_for_vouchers


@dataclass(frozen=True)
class GeneratedMegaStandardPack:
    run: HeadlessRunState
    offers: tuple[BalatroCard, ...]


def generate_mega_standard_pack(run: HeadlessRunState) -> GeneratedMegaStandardPack:
    return generate_standard_pack(run, pack_size=5)


def generate_standard_pack(run: HeadlessRunState, *, pack_size: int) -> GeneratedMegaStandardPack:
    """Advance the keyed streams once per offered card."""
    if type(pack_size) is not int or pack_size not in (3, 5):
        raise HeadlessTransitionError("Standard Pack requires three or five offers")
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
    for _ in range(pack_size):
        enhancement = None
        if rng.random(f"stdset{ante}") > 0.6:
            index = rng.pseudorandom_element_index(len(VANILLA_ENHANCED_POOL), f"Enhancedsta{ante}")
            enhancement = VANILLA_ENHANCED_POOL[index]
        index = rng.pseudorandom_element_index(len(VANILLA_BASE_CREATION_ORDER), f"frontsta{ante}")
        rank, suit = VANILLA_BASE_CREATION_ORDER[index]
        edition = edition_from_roll(
            rng.random(f"standard_edition{ante}"), 2 * rate, allow_negative=False,
        )

        seal = None
        if rng.random(f"stdseal{ante}") > 0.8:
            seal = seal_from_roll(rng.random(f"stdsealtype{ante}"))
        offers.append(BalatroCard(rank, suit, enhancement=enhancement, edition=edition, seal=seal))
    return GeneratedMegaStandardPack(generated, tuple(offers))
