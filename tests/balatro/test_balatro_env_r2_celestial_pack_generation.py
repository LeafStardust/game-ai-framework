import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.pack import PackTransitionEngine
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.env.celestial_pack_generation import generate_mega_celestial_pack
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_booster_generation import resolve_meteor_pack_center
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.planets import PLANET_CARDS


def _run(seed):
    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    return run


@pytest.mark.parametrize(("seed", "offers", "rare_node"), [
    (1, ("c_jupiter", "c_mercury", "c_earth", "c_mars", "c_saturn"), "0x1.ee7981283f26cp-2"),
    (13, ("c_venus", "c_saturn", "c_mercury", "c_black_hole", "c_jupiter"), "0x1.14d8ef05bf5d7p-1"),
])
def test_mega_celestial_seeded_offers_suppress_duplicates_and_roll_black_hole(seed, offers, rare_node):
    run = _run(seed)
    before = run.rng_snapshot()

    result = generate_mega_celestial_pack(run)

    assert result.centers == offers
    assert result.run.rng.nodes["soul_Planet2"].hex() == rare_node
    assert "Planetpl12_resample2" in result.run.rng.nodes
    assert result.run.public.consumable_generation_pools == run.public.consumable_generation_pools
    assert not result.run.pack_choices and not result.run.public.consumables
    assert run.rng_snapshot() == before


def test_mega_celestial_telescope_uses_visible_source_order_even_if_planet_is_held():
    run = _run(1)
    run.public.vouchers = ["v_telescope"]
    run.public.hand_play_counts.update(PAIR=3, FLUSH=3, FLUSH_FIVE=20)
    run.public.visible_poker_hands = ("PAIR", "FLUSH")
    run.public.consumables = [PLANET_CARDS["JUPITER"]]

    result = generate_mega_celestial_pack(run)

    assert result.centers == ("c_jupiter", "c_earth", "c_mercury", "c_mars", "c_saturn")
    assert result.run.rng.nodes["soul_Planet2"].hex() == "0x1.9dd6ec4e3d351p-3"
    assert len(result.run.public.consumables) == 1


def test_mega_celestial_telescope_without_positive_visible_history_uses_regular_roll():
    run = _run(1)
    ordinary = generate_mega_celestial_pack(run)
    run.public.vouchers = ["v_telescope"]
    run.public.visible_poker_hands = ("FLUSH",)
    result = generate_mega_celestial_pack(run)
    assert result.centers == ordinary.centers
    assert result.run.rng_snapshot() == ordinary.run.rng_snapshot()


def test_mega_celestial_requires_authoritative_planet_pool():
    run = _run(1)
    run.public.consumable_generation_pool_observed = False
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="not authoritatively observed"):
        generate_mega_celestial_pack(run)
    assert run.rng_snapshot() == before


def test_celestial_pack_applies_planet_then_black_hole_without_consuming_inventory():
    generated = generate_mega_celestial_pack(_run(13))
    run = generated.run
    run.public.phase = "PLANET_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = list(generated.centers)
    run.pack_choices_remaining = 2
    run.public.consumables = [PLANET_CARDS["JUPITER"]]
    run.public.jokers = [ConstellationJoker()]
    engine = PackTransitionEngine()
    planet = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    black_hole = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2})

    partial = engine.step(run, planet)
    assert partial.public.hand_levels["THREE_OF_A_KIND"] == 2
    assert partial.public.last_tarot_planet == "c_venus"
    assert partial.public.jokers[0].x_mult == pytest.approx(1.1)
    assert partial.pack_choices == list(generated.centers[1:])
    assert partial.pack_choices_remaining == 1
    assert black_hole in engine.legal_actions(partial)
    assert engine.step(partial, EnvAction.from_alias("SKIP_PACK")).public.phase == "BLIND_SELECT"

    closed = engine.step(partial, black_hole)
    assert closed.public.phase == "BLIND_SELECT"
    assert not closed.pack_choices and closed.pack_choices_remaining == 0
    assert closed.public.hand_levels == {
        key: 3 if key == "THREE_OF_A_KIND" else 2 for key in run.public.hand_levels
    }
    assert closed.public.jokers[0].x_mult == pytest.approx(1.1)
    assert closed.public.last_tarot_planet == "c_venus"
    assert closed.consumable_usage_counts == {"c_venus": 1, "c_black_hole": 1}
    assert closed.consumable_usage_totals == {"planet": 1, "tarot_planet": 1, "spectral": 1, "all": 2}
    assert [item.name for item in closed.public.consumables] == ["Jupiter"]
    assert closed.rng_snapshot() == run.rng_snapshot()
    assert run.public.hand_levels["THREE_OF_A_KIND"] == 1


@pytest.mark.parametrize("variant", [1, 2])
def test_meteor_uses_authoritative_center_variant(variant):
    assert resolve_meteor_pack_center(variant).center_key == f"p_celestial_mega_{variant}"


@pytest.mark.parametrize("variant", [None, True, 0, 3, "1"])
def test_meteor_rejects_missing_or_inexact_rng_authority(variant):
    with pytest.raises(HeadlessTransitionError, match="exact unkeyed RNG authority"):
        resolve_meteor_pack_center(variant)
