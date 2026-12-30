import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.consumable_centers import VANILLA_PLANET_CENTER_ORDER
from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA, encode_public_observation
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.consumable_use import use_planet_exact
from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact, skip_pack_exact
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.env.celestial_pack_generation import generate_mega_celestial_pack
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_booster_generation import resolve_meteor_pack_center
from games.balatro.env.skip_blind import can_skip_blind_exact, skip_blind_exact
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.hallucination import HallucinationJoker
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


def _meteor_skip():
    run = _run(13)
    run.public.blind.tag_key = "tag_meteor"
    run.public.blind.requirement = 800
    run.public.blind_score = 800
    run.blind_progression_state.blind_ante = 2
    run.blind_progression_state.small_tag = "tag_meteor"
    run.blind_progression_state.big_tag = "tag_voucher"
    run.draw_pile = run.require_playing_card_order()
    return run


@pytest.mark.parametrize("variant", [1, 2])
def test_meteor_retains_both_picks_and_returns_to_next_blind(variant):
    run = _meteor_skip()
    before = run.serialize()
    expected = generate_mega_celestial_pack(run)
    opened = skip_blind_exact(run, meteor_variant=variant)
    assert run.serialize() == before
    assert opened.public.phase == "PLANET_PACK"
    assert opened.skips == 1 and not opened.tags
    assert opened.generated_center_discovered(f"p_celestial_mega_{variant}")
    assert tuple(opened.pack_choices) == expected.centers
    assert opened.rng_snapshot() == expected.run.rng_snapshot()
    assert opened.pack_choices_remaining == 2 and not opened.public.hand
    restored = HeadlessRunState.restore(opened.serialize())
    frame = EnvStateFrame(
        restored.public, pack_choices=tuple(restored.pack_choices),
        pack_choices_remaining=restored.pack_choices_remaining,
    )
    encoded = encode_public_observation(frame)
    features = dict(zip(PUBLIC_OBSERVATION_SCHEMA.feature_names, encoded.values, strict=True))
    centers = (*VANILLA_PLANET_CENTER_ORDER, "c_black_hole")
    assert [features[f"pack.planets.{i}.center"] for i in range(5)] == [
        centers.index(key) + 1 for key in expected.centers
    ]
    engine = PackTransitionEngine()
    choose = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    assert choose in engine.legal_actions(restored)
    partial = HeadlessRunState.restore(engine.step(restored, choose).serialize())
    assert partial.public.hand_levels["THREE_OF_A_KIND"] == 2
    assert partial.pack_choices_remaining == 1
    assert tuple(partial.pack_choices) == expected.centers[1:]
    black_hole = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2})
    finished = engine.step(partial, black_hole)
    assert finished.public.hand_levels["THREE_OF_A_KIND"] == 3
    assert finished.public.last_tarot_planet == "c_venus"
    for closed in (finished, skip_pack_exact(restored), skip_pack_exact(partial)):
        assert closed.public.phase == "BLIND_SELECT" and not closed.pack_choices
        assert closed.public.blind.tag_key == "tag_voucher"
        assert closed.blind_progression_state.big_status == "Select"
        assert closed.public.money == run.public.money and not closed.tags
        assert closed.rng_snapshot() == opened.rng_snapshot()


def test_meteor_skip_rejects_unknown_conflicting_and_stacked_packs_atomically():
    run = _meteor_skip()
    before = run.serialize()
    assert not can_skip_blind_exact(run)
    for kwargs in ({}, {"meteor_variant": True}, {"charm_variant": 1, "meteor_variant": 2}):
        with pytest.raises(HeadlessTransitionError):
            skip_blind_exact(run, **kwargs)
    assert run.serialize() == before
    for blocker in ("double", "hallucination"):
        blocked = run.copy()
        if blocker == "double":
            blocked.tags = ["tag_double"]
        else:
            blocked.public.jokers = [HallucinationJoker()]
        with pytest.raises(HeadlessTransitionError):
            skip_blind_exact(blocked, meteor_variant=1)
        assert blocked.skips == 0 and blocked.rng_snapshot() == run.rng_snapshot()


def test_meteor_snapshot_rejects_wrong_centers_and_pick_count():
    opened = skip_blind_exact(_meteor_skip(), meteor_variant=2)
    payload = opened.serialize()
    payload["private"]["pack_choices"][0] = "c_fool"
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(payload)
    opened.pack_choices_remaining = 1
    with pytest.raises(HeadlessTransitionError):
        opened.serialize()


@pytest.mark.parametrize(("tag", "phase", "variant"), [
    ("tag_charm", "TAROT_PACK", {"charm_variant": 1}),
    ("tag_meteor", "PLANET_PACK", {"meteor_variant": 2}),
    ("tag_standard", "STANDARD_PACK", {}),
    ("tag_buffoon", "BUFFOON_PACK", {}),
    ("tag_ethereal", "SPECTRAL_PACK", {}),
])
def test_held_mercury_never_spends_a_pack_pick(tag, phase, variant):
    run = _meteor_skip()
    run.public.shop_inflation_observed = True
    run = generate_forced_held_consumables(run, "c_mercury")
    run.tags = [tag]
    opened = open_pending_tag_pack_exact(run, **variant)
    before = opened.serialize()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = PackTransitionEngine()
    assert action in engine.legal_actions(opened)
    used = engine.step(HeadlessRunState.restore(before), action)
    assert opened.serialize() == before
    assert used.public.phase == phase
    assert used.public.hand_levels["PAIR"] == 2
    assert used.public.last_tarot_planet == "c_mercury"
    assert used.consumable_usage_counts == {"c_mercury": 1}
    assert not used.public.consumables
    assert used.rng_snapshot() == opened.rng_snapshot()
    restored = HeadlessRunState.restore(used.serialize())
    payload = restored.serialize()
    assert payload["private"]["pack_choices"] == before["private"]["pack_choices"]
    assert payload["public"]["hand"] == before["public"]["hand"]
    assert restored.pack_choices_remaining == opened.pack_choices_remaining
    assert action not in engine.legal_actions(restored)
    assert skip_pack_exact(restored).public.phase == "BLIND_SELECT"


def test_held_planet_cannot_interrupt_an_arcana_selection():
    run = _meteor_skip()
    run.public.shop_inflation_observed = True
    run = generate_forced_held_consumables(run, "c_mercury")
    run.tags = ["tag_charm"]
    opened = open_pending_tag_pack_exact(run, charm_variant=1)
    opened.arcana_target_selection = (0,)
    with pytest.raises(HeadlessTransitionError, match="idle pack selection"):
        use_planet_exact(opened, 0)
    assert opened.public.hand_levels["PAIR"] == 1
