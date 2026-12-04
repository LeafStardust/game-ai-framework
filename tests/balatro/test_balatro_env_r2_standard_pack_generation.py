import pytest

from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_generation import edition_from_roll
from games.balatro.env.standard_pack_generation import generate_mega_standard_pack
from games.balatro.env.transition import HeadlessTransitionError


def test_env_r2_mega_standard_pack_five_seeded_offers_and_rng_nodes():
    run = pristine_red_white_reset(3)
    run.public.ante = 2
    before = run.serialize()

    result = generate_mega_standard_pack(run)

    assert [(c.rank, c.suit, c.enhancement, c.edition, c.seal) for c in result.offers] == [
        ("2", "Clubs", "Steel", None, None),
        ("6", "Spades", "Stone", "Foil", "Gold"),
        ("7", "Clubs", None, None, None),
        ("6", "Diamonds", None, None, None),
        ("4", "Spades", "Stone", None, None),
    ]
    expected_nodes = {
        "Enhancedsta2": "0x1.e69333a84853ap-2",
        "frontsta2": "0x1.a51631dfa55d2p-1",
        "standard_edition2": "0x1.365577ebc2c99p-1",
        "stdseal2": "0x1.ac796794e37a7p-2",
        "stdsealtype2": "0x1.63890d3e8a450p-3",
        "stdset2": "0x1.b630256d25631p-1",
    }
    assert result.run.rng_snapshot()["nodes"] == before["rng"]["nodes"] | expected_nodes
    assert run.serialize() == before
    assert result.run.public.owned_deck == run.public.owned_deck
    assert result.run.public.phase == "BLIND_SELECT"


def test_env_r2_mega_standard_uses_voucher_rate_without_allowing_negative():
    run = pristine_red_white_reset(3)
    run.public.ante = 2
    run.public.vouchers.append("v_hone")
    with pytest.raises(HeadlessTransitionError, match="edition authority"):
        generate_mega_standard_pack(run)

    run.public.joker_generation_edition_rate = 2.0
    upgraded = generate_mega_standard_pack(run)
    assert upgraded.offers[1].edition == "Holographic"
    assert edition_from_roll(0.999, 2.0, allow_negative=False) == "Polychrome"
