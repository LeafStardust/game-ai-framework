import pytest
from types import SimpleNamespace

from games.balatro.env.shop_generation_state import (
    eligible_joker_keys_from_state,
    joker_center_cost_from_state,
    restore_removed_shop_jokers_to_generation_pool,
    suppress_visible_shop_jokers_from_generation_pool,
)
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run() -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.joker_generation_pool_observed = True
    state.joker_generation_pools = {
        "1": [
            {"rarity": 1, "key": "j_joker", "cost": 2},
            {"rarity": 1, "key": "j_greedy_joker", "cost": 5},
        ],
        "2": [],
        "3": [],
        "4": [],
    }
    return HeadlessRunState(public=state, seed="POOLKEYS")


def test_env_r2_shop_generation_state_reads_canonical_string_rarity_key():
    assert eligible_joker_keys_from_state(_run(), 1) == (
        "j_joker",
        "j_greedy_joker",
    )


def test_env_r2_shop_generation_state_returns_exact_selected_center_cost():
    run = _run()

    assert joker_center_cost_from_state(run, 1, "j_joker") == 2
    assert joker_center_cost_from_state(run, 1, "j_greedy_joker") == 5


def test_env_r2_shop_generation_state_rejects_invalid_center_cost():
    for bad_cost in (None, True, -1, 2.5, "2"):
        run = _run()
        run.public.joker_generation_pools["1"][0]["cost"] = bad_cost
        with pytest.raises(HeadlessTransitionError, match="invalid center cost"):
            eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_generation_state_rejects_noncanonical_integer_rarity_key():
    run = _run()
    run.public.joker_generation_pools = {
        1: [{"rarity": 1, "key": "j_joker", "cost": 2}],
    }

    with pytest.raises(HeadlessTransitionError, match="exact rarities 1 through 4"):
        eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_generation_state_rejects_unobserved_pool():
    run = _run()
    run.public.joker_generation_pool_observed = False

    with pytest.raises(HeadlessTransitionError, match="not authoritatively observed"):
        eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_generation_state_validates_all_rarities_before_selected_one():
    run = _run()
    run.public.joker_generation_pools["4"] = [
        {"rarity": 3, "key": "j_caino", "cost": 20},
    ]

    with pytest.raises(HeadlessTransitionError, match="rarity mismatch"):
        eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_generation_state_rejects_malformed_record_metadata():
    run = _run()
    run.public.joker_generation_pools["2"] = [
        {"rarity": 2, "key": "j_stencil", "cost": 8, "unlocked": "yes"},
    ]
    with pytest.raises(HeadlessTransitionError, match="invalid unlocked state"):
        eligible_joker_keys_from_state(run, 1)

    run = _run()
    run.public.joker_generation_pools["3"] = [
        {"rarity": 3, "key": "j_dna", "cost": 8, "no_pool_flag": ""},
    ]
    with pytest.raises(HeadlessTransitionError, match="invalid no_pool_flag"):
        eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_generation_state_rejects_duplicate_keys_across_catalogue():
    run = _run()
    run.public.joker_generation_pools["2"] = [
        {"rarity": 2, "key": "j_joker", "cost": 2},
    ]

    with pytest.raises(HeadlessTransitionError, match="duplicate center keys"):
        eligible_joker_keys_from_state(run, 1)


def test_env_r2_shop_joker_visibility_restores_then_suppresses_exact_pool_record():
    run = _run()
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.public.joker_generation_pools["1"] = [
        record
        for record in run.public.joker_generation_pools["1"]
        if record["key"] != "j_greedy_joker"
    ]
    removed = SimpleNamespace(
        center="j_greedy_joker",
        rarity="COMMON",
        base_cost=5,
        cost=5,
        edition=None,
    )

    restored = restore_removed_shop_jokers_to_generation_pool(run, (removed,))

    assert [record["key"] for record in restored.public.joker_generation_pools["1"]] == [
        "j_joker",
        "j_greedy_joker",
    ]
    assert restored.public.joker_generation_pools["1"][1]["cost"] == 5
    assert restored.public.joker_generation_pools["1"][1]["unlocked"] is True

    visible = GeneratedShopJokerItem("j_joker", 1, 2, None, 2)
    suppressed = suppress_visible_shop_jokers_from_generation_pool(restored, (visible,))
    assert [record["key"] for record in suppressed.public.joker_generation_pools["1"]] == [
        "j_greedy_joker",
    ]


@pytest.mark.parametrize("zone", ["jokers", "shop_jokers", "pack_choices"])
def test_ppo_stone_joker_pool_follows_the_owned_deck_and_used_centers(zone):
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.joker_centers import vanilla_joker_pool
    from games.balatro.env.shop_generation_state import (
        joker_center_cost_from_state,
        resolved_joker_generation_pools,
    )

    run = pristine_red_white_reset(37)
    baseline = eligible_joker_keys_from_state(run, 2)
    assert "j_stone" not in baseline

    stone = run.public.owned_deck[0]
    stone.enhancement = "Stone"
    available = eligible_joker_keys_from_state(run, 2)
    assert available == tuple(
        key for key in vanilla_joker_pool(2) if key in {*baseline, "j_stone"}
    )
    assert joker_center_cost_from_state(run, 2, "j_stone") == 6

    area = run.pack_choices if zone == "pack_choices" else getattr(run.public, zone)
    area.append(SimpleNamespace(center_key="j_stone"))
    assert eligible_joker_keys_from_state(run, 2) == baseline
    area.pop()
    assert eligible_joker_keys_from_state(run, 2) == available

    run.public.joker_generation_pools = resolved_joker_generation_pools(run)
    stone.enhancement = "Steel"
    assert eligible_joker_keys_from_state(run, 2) == baseline

def test_ppo_seeded_uncommon_offer_changes_when_the_last_stone_is_replaced():
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_generation_state import poll_base_shop_joker_center_from_state

    run = pristine_red_white_reset(2)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    stone = run.public.owned_deck[0]
    stone.enhancement = "Stone"

    with_stone = poll_base_shop_joker_center_from_state(run, 2)
    assert with_stone.center_key == "j_stone"
    assert with_stone.run.rng_snapshot()["nodes"]["Joker2sho1"] == "0x1.782e525b66537p-2"

    stone.enhancement = None
    without_stone = poll_base_shop_joker_center_from_state(run, 2)
    assert without_stone.center_key == "j_bull"
    assert with_stone.resamples == 0
    assert without_stone.resamples == 2
    assert {"Joker2sho1_resample2", "Joker2sho1_resample3"} <= without_stone.run.rng.nodes.keys()

def test_ppo_stone_joker_eligibility_requires_the_permanent_deck():
    from games.balatro.env.episode_backend import pristine_red_white_reset

    run = pristine_red_white_reset(2)
    run.public.owned_deck = None
    with pytest.raises(HeadlessTransitionError, match="eligibility requires the permanent deck"):
        eligible_joker_keys_from_state(run, 2)


def test_ppo_main_shop_suppresses_stone_joker_before_its_first_slot_is_published(monkeypatch):
    from games.balatro.env import shop_main_generation
    from games.balatro.env.episode_backend import pristine_red_white_reset

    run = pristine_red_white_reset(122)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    run.public.owned_deck[0].enhancement = "Stone"

    generate_one = shop_main_generation._generate_one_main_shop_item
    checkpoints = []

    def observe_generation(current):
        checkpoints.append("j_stone" in eligible_joker_keys_from_state(current, 2))
        assert current.public.shop_jokers == []
        if current.staged_shop_jokers:
            with pytest.raises(HeadlessTransitionError, match="requires published shop inventory"):
                current.serialize()
        return generate_one(current)

    monkeypatch.setattr(shop_main_generation, "_generate_one_main_shop_item", observe_generation)
    generated = shop_main_generation.generate_base_main_shop(run)

    assert checkpoints == [True, False]
    assert [item.center_key for item in generated.items] == ["j_stone", "j_delayed_grat"]
    assert generated.run.staged_shop_jokers == ()
    assert "j_stone" not in eligible_joker_keys_from_state(generated.run, 2)


def test_ppo_extra_shop_slot_keeps_visible_stone_joker_suppressed():
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_main_generation import (
        generate_base_main_shop,
        generate_one_base_main_shop_addition,
    )

    run = pristine_red_white_reset(122)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    run.public.owned_deck[0].enhancement = "Stone"
    initial = generate_base_main_shop(run)
    visible = initial.items[0]
    assert visible.center_key == "j_stone"
    # Keep the initial RNG boundary so the replenishment deterministically
    # targets Stone Joker first and must fall through to the next eligible one.
    run.public.shop_jokers = [visible]

    addition = generate_one_base_main_shop_addition(run)

    assert addition.item.center_key == "j_fibonacci"
    assert [item.center_key for item in addition.run.public.shop_jokers] == ["j_stone", "j_fibonacci"]
    assert addition.run.staged_shop_jokers == ()

@pytest.mark.parametrize(
    ("enhancement", "key", "cost"),
    [("Lucky", "j_lucky_cat", 6), ("Steel", "j_steel_joker", 7)],
)
def test_ppo_uncommon_pool_follows_lucky_and_steel_enhancement_gates(enhancement, key, cost):
    from games.balatro.env.episode_backend import pristine_red_white_reset

    run = pristine_red_white_reset(2)
    card = run.public.owned_deck[-1]
    assert key not in eligible_joker_keys_from_state(run, 2)

    card.enhancement = enhancement
    assert key in eligible_joker_keys_from_state(run, 2)
    assert joker_center_cost_from_state(run, 2, key) == cost

    card.enhancement = "Gold"
    assert key not in eligible_joker_keys_from_state(run, 2)
