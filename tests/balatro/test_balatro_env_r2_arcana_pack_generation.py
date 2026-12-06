import pytest

from games.balatro.env.arcana_pack_generation import generate_mega_arcana_pack
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.transition import HeadlessTransitionError


@pytest.mark.parametrize(("omen_globe", "centers", "streams"), [
    (False, ("c_lovers", "c_moon", "c_magician", "c_soul", "c_heirophant"),
     {"Tarotar12", "soul_Tarot2"}),
    (True, ("c_lovers", "c_ankh", "c_moon", "c_magician", "c_soul"),
     {"Spectralar22", "Tarotar12", "omen_globe", "soul_Spectral2", "soul_Tarot2"}),
])
def test_mega_arcana_order_and_soul_with_and_without_omen_globe(omen_globe, centers, streams):
    run = pristine_red_white_reset(25)
    run.public.ante = 2
    if omen_globe:
        run.public.vouchers = ["v_omen_globe"]
    before = run.rng_snapshot()

    result = generate_mega_arcana_pack(run)

    assert result.centers == centers
    assert set(result.run.rng.nodes) - set(run.rng.nodes) == streams
    assert run.rng_snapshot() == before
    assert not result.run.pack_choices and not result.run.public.consumables


def test_mega_arcana_suppresses_held_tarot_and_retries_unavailable_position():
    run = pristine_red_white_reset(1)
    run.public.ante = 2
    run.public.consumables = [GeneratedShopConsumableItem("Tarot", "c_lovers", 3, 3)]

    result = generate_mega_arcana_pack(run)

    assert result.centers == ("c_judgement", "c_world", "c_star", "c_tower", "c_devil")
    assert "Tarotar12_resample2" in result.run.rng.nodes
    assert result.run.public.consumables == run.public.consumables
    assert result.run.public.consumable_generation_pools == run.public.consumable_generation_pools


def test_omen_globe_requires_spectral_authority_before_drawing():
    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.vouchers = ["v_omen_globe"]
    del run.generation_discovery["c_ankh"]
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="Spectral authority"):
        generate_mega_arcana_pack(run)
    assert run.rng_snapshot() == before
