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


def test_arcana_picks_apply_hermit_and_temperance_without_held_inventory_changes():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.jokers.fortune_teller import FortuneTellerJoker

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_hermit", "c_temperance", "c_lovers", "c_fool", "c_soul"]
    run.pack_choices_remaining = 2
    run.public.consumables = [GeneratedShopConsumableItem("Tarot", "c_moon", 3, 3)]
    joker = FortuneTellerJoker()
    joker.sell_cost = 3
    run.public.jokers = [joker]
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    assert tuple(action.alias for action in engine.legal_actions(run)) == (
        "CHOOSE_PACK_OPTION", "CHOOSE_PACK_OPTION", "SKIP_PACK",
    )

    partial = engine.step(run, pick)
    assert partial.public.money == run.public.money * 2
    assert partial.public.last_tarot_planet == "c_hermit"
    assert partial.pack_choices_remaining == 1
    assert len(partial.public.hand) == 8

    result = engine.step(partial, pick)
    assert result.public.money == partial.public.money + 3
    assert result.public.last_tarot_planet == "c_temperance"
    assert result.public.jokers[0].mult == 2
    assert result.consumable_usage_counts == {"c_hermit": 1, "c_temperance": 1}
    assert result.public.consumables == run.public.consumables
    assert not result.public.hand and len(result.draw_pile) == 52
    assert result.public.phase == "BLIND_SELECT"
    assert result.rng_snapshot() == run.rng_snapshot()
