import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.consumable_use import (
    ConsumableTransitionEngine,
    can_use_planet_exact,
    use_planet_exact,
)
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_consumable_generation_state import (
    suppress_visible_shop_consumables_from_generation_pool,
)
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine
from games.balatro.jokers.constellation import ConstellationJoker
from games.balatro.jokers.fortune_teller import FortuneTellerJoker
from games.balatro.planets import create_planet
from games.balatro.state import BalatroState
from games.balatro.tarots import create_tarot


def _run() -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "SHOP"
    state.shop_active = True
    state.consumables = [create_planet("PLUTO")]
    constellation = ConstellationJoker()
    constellation.x_mult = 1.4
    state.jokers = [constellation]
    return HeadlessRunState(
        public=state,
        seed="USE-PLANET",
        consumable_usage_observed=True,
        consumable_usage_counts={"c_pluto": 2},
        consumable_usage_totals={"planet": 2, "tarot_planet": 2, "all": 2},
    )


def test_env_r3_planet_use_updates_all_exact_run_state_and_isolates_input():
    run = _run()
    before_rng = run.rng_snapshot()
    assert can_use_planet_exact(run, 0)
    result = use_planet_exact(run, 0)

    assert result.public.consumables == []
    assert result.public.hand_levels["HIGH_CARD"] == 2
    assert result.public.last_tarot_planet == "c_pluto"
    assert result.public.jokers[0].x_mult == pytest.approx(1.5)
    assert result.consumable_usage_counts["c_pluto"] == 3
    assert result.consumable_usage_totals == {
        "planet": 3,
        "tarot_planet": 3,
        "all": 3,
    }
    assert result.rng_snapshot() == before_rng
    assert len(run.public.consumables) == 1
    assert run.public.hand_levels["HIGH_CARD"] == 1
    assert run.public.jokers[0].x_mult == pytest.approx(1.4)


def test_env_r3_consumable_engine_masks_and_executes_exact_planet_use():
    run = _run()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = ConsumableTransitionEngine()
    assert engine.legal_actions(run) == (action,)
    assert engine.step(run, action).public.hand_levels["HIGH_CARD"] == 2


def test_env_r3_planet_use_fails_closed_without_usage_history_or_active_shop():
    run = _run()
    run.consumable_usage_observed = False
    assert not can_use_planet_exact(run, 0)

    run = _run()
    run.public.shop_active = False
    assert not can_use_planet_exact(run, 0)


def test_env_r3_planet_use_masks_tarot_and_invalid_index():
    run = _run()
    run.public.consumables = [create_tarot("The Hermit")]
    assert not can_use_planet_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="Planet cards only"):
        use_planet_exact(run, 0)
    assert not can_use_planet_exact(run, True)
    assert not can_use_planet_exact(run, 1)


def test_env_r3_planet_use_rejects_non_run_input():
    assert not can_use_planet_exact(object(), 0)
    with pytest.raises(TypeError, match="HeadlessRunState"):
        use_planet_exact(object(), 0)


@pytest.mark.parametrize(("center", "cash", "sell_costs", "gain"), [
    ("c_hermit", -4, (), 0),
    ("c_hermit", 7, (), 7),
    ("c_hermit", 31, (), 20),
    ("c_temperance", 5, (), 0),
    ("c_temperance", 5, (2, 4), 6),
    ("c_temperance", 5, (33, 27), 50),
])
def test_env_r3_shop_economy_tarots_settle_cash_history_and_pool(center, cash, sell_costs, gain):
    run = pristine_red_white_reset(24)
    item = GeneratedShopConsumableItem("Tarot", center, 3, 3, True)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    state = run.public
    state.phase = "SHOP"
    state.shop_active = True
    state.money = cash
    state.consumables = [item]
    for sell_cost in sell_costs:
        joker = FortuneTellerJoker()
        joker.sell_cost = sell_cost
        joker.sell_value = 1
        state.jokers.append(joker)
    run.consumable_usage_totals = {"tarot": 2, "tarot_planet": 2, "all": 2}

    result = ShopTransitionEngine().step(
        run, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}),
    )
    assert result.public.money == cash + gain
    assert result.public.consumables == []
    assert result.public.last_tarot_planet == center
    assert result.consumable_usage_counts[center] == 1
    assert result.consumable_usage_totals == {"tarot": 3, "tarot_planet": 3, "all": 3}
    assert all(joker.mult == 3 for joker in result.public.jokers)
    assert center in {record["key"] for record in result.public.consumable_generation_pools["Tarot"]}
    assert result.rng_snapshot() == run.rng_snapshot()
    assert state.money == cash
    EnvStateFrame(result.public).encoded_observation()


def test_env_r3_economy_tarot_masks_missing_sell_cost_and_unowned_tarot():
    run = _run()
    run.public.consumables = [create_tarot("Temperance"), create_tarot("The Fool")]
    assert ConsumableTransitionEngine().legal_actions(run) == ()


@pytest.mark.parametrize("target", ["c_hermit", "c_pluto"])
def test_env_r3_fool_reuses_its_full_inventory_slot_without_rng(target):
    run = pristine_red_white_reset(24)
    fool = GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3, False)
    existing = (
        create_planet("PLUTO") if target == "c_pluto"
        else GeneratedShopConsumableItem("Tarot", target, 3, 3)
    )
    run = suppress_visible_shop_consumables_from_generation_pool(run, (fool, existing))
    state = run.public
    state.phase = "SHOP"
    state.shop_active = True
    state.shop_inflation_observed = True
    state.last_tarot_planet = target
    state.consumables = [fool, existing]
    run.consumable_usage_counts[target] = 1
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})

    result = ShopTransitionEngine().step(run, action)

    assert len(result.public.consumables) == len(state.consumables) == 2
    copy = result.public.consumables[-1]
    assert copy.center_key == target
    assert copy.discovered and result.generated_center_discovered(target)
    assert result.generated_center_discovered("c_fool")
    assert result.public.last_tarot_planet == "c_fool"
    assert state.last_tarot_planet == target
    assert result.consumable_usage_counts == {target: 1, "c_fool": 1}
    assert result.consumable_usage_totals == {"tarot": 1, "tarot_planet": 1, "all": 1}
    pools = result.public.consumable_generation_pools
    assert "c_fool" in {item["key"] for item in pools["Tarot"]}
    assert all(item["key"] != target for pool in pools.values() for item in pool)
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("target", [None, "c_fool", "c_soul"])
def test_env_r3_fool_masks_missing_recursive_and_spectral_targets(target):
    run = pristine_red_white_reset(24)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    run.public.last_tarot_planet = target
    run.public.consumables = [create_tarot("The Fool")]
    assert ConsumableTransitionEngine().legal_actions(run) == ()


@pytest.mark.parametrize(("seed", "center", "full", "created", "nodes"), [
    (2, "c_emperor", False, ["c_justice", "c_lovers"], {"Tarotemp1", "Tarotemp1_resample2"}),
    (24, "c_emperor", True, ["c_chariot"], {"Tarotemp1"}),
    (24, "c_high_priestess", False, ["c_pluto", "c_uranus"], {"Planetpri1"}),
    (24, "c_high_priestess", True, ["c_pluto"], {"Planetpri1"}),
])
def test_env_r3_generator_tarots_fill_freed_slots_in_seeded_order(seed, center, full, created, nodes):
    run = pristine_red_white_reset(seed)
    items = [GeneratedShopConsumableItem("Tarot", center, 3, 3)]
    if full:
        items.append(GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3))
    run = suppress_visible_shop_consumables_from_generation_pool(run, items)
    state = run.public
    state.phase = "SHOP"
    state.shop_active = True
    state.shop_inflation_observed = True
    state.consumables = items
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})

    result = ShopTransitionEngine().step(run, action)

    assert [item.center_key for item in result.public.consumables] == (
        ["c_fool"] * int(full) + created
    )
    assert set(result.rng.nodes) - set(run.rng.nodes) == nodes
    assert result.public.last_tarot_planet == center
    assert result.consumable_usage_counts == {center: 1}
    pools = result.public.consumable_generation_pools
    assert center in {item["key"] for item in pools["Tarot"]}
    assert not set(created).intersection(item["key"] for pool in pools.values() for item in pool)
    assert all(result.generated_center_discovered(key) for key in created)
    assert len(run.public.consumables) == 1 + int(full)


def _judgement_run(seed):
    run = pristine_red_white_reset(seed)
    item = GeneratedShopConsumableItem("Tarot", "c_judgement", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    run.public.consumables = [item]
    return run


def test_env_r3_judgement_draws_free_joker_with_acquisition_callback():
    run = _judgement_run(6)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = ShopTransitionEngine()
    rng_before = run.rng_snapshot()
    assert action in engine.legal_actions(run)
    assert run.rng_snapshot() == rng_before

    result = engine.step(run, action)
    assert [joker.center for joker in result.public.jokers] == ["j_drunkard"]
    assert result.public.round_reset_discards == run.public.round_reset_discards + 1
    assert result.public.money == run.public.money
    assert result.public.consumables == []
    assert result.public.last_tarot_planet == "c_judgement"
    assert result.generated_center_discovered("j_drunkard") is True
    assert "j_drunkard" not in {
        item["key"] for pool in result.public.joker_generation_pools.values() for item in pool
    }
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"rarity1jud", "Joker1jud1", "edijud1"}


def test_env_r3_judgement_grants_chaos_free_reroll_without_spending_cash():
    run = _judgement_run(1)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = ShopTransitionEngine()
    before = run.rng_snapshot()
    assert action in engine.legal_actions(run)
    assert run.rng_snapshot() == before
    result = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert [joker.center for joker in result.public.jokers] == ["j_chaos"]
    assert result.generated_center_discovered("j_chaos")
    assert result.public.money == run.public.money and not result.public.consumables
    assert result.chaos_rerolls == 1 and result.current_reroll_cost == 0
    assert result.reroll_cost == run.reroll_cost and run.chaos_rerolls is None


def test_env_r3_judgement_admits_ride_the_bus_with_fresh_counter():
    run = _judgement_run(4)
    before = run.rng_snapshot()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    result = ShopTransitionEngine().step(run, action)
    joker, = result.public.jokers
    assert (joker.center, joker.mult) == ("j_ride_the_bus", 0)
    assert result.generated_center_discovered("j_ride_the_bus")
    assert result.public.consumables == []
    assert run.rng_snapshot() == before
    assert run.public.consumables[0].center_key == 'c_judgement'


def test_judgement_seed_24_grants_holographic_crazy_joker():
    run = _judgement_run(24)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    result = ShopTransitionEngine().step(run, action)
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.sell_cost) == ("j_crazy", "Holographic", 3)
    assert result.public.money == run.public.money and not result.public.consumables


def test_judgement_seed_7_acquires_trading_card_without_purchase_cost():
    run = _judgement_run(7)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    result = ShopTransitionEngine().step(run, action)
    assert result.generated_center_discovered("j_trading")
    assert result.public.jokers[0].center == "j_trading"
    assert result.public.money == run.public.money and not result.public.consumables


@pytest.mark.parametrize(("seed", "slots"), [
    (34, 5),  # To Do List requires authoritative hand order
    (6, 0),  # No vacant slot for Drunkard
])
def test_env_r3_judgement_masks_missing_hand_order_and_full_slots(seed, slots):
    run = _judgement_run(seed)
    run.public.joker_slots = slots
    before = run.rng_snapshot()
    assert ConsumableTransitionEngine().legal_actions(run) == ()
    assert run.rng_snapshot() == before
    assert len(run.public.consumables) == 1


def _set_held_spectral(run, center):
    from games.balatro.env.tag_selection import TagProfileState

    run.public.consumables = [GeneratedHeldSpectral(center, 4)]
    run.generation_discovery[center] = True
    run.tag_profile_state = TagProfileState(run.tag_profile_state.discovered_center_keys | {center})


@pytest.mark.parametrize("cash", [-9, 0, 12])
def test_env_r3_wraith_draws_forced_rare_and_resets_cash(cash):
    run = _judgement_run(1)
    _set_held_spectral(run, "c_wraith")
    run.public.money = cash
    run.public.last_tarot_planet = "c_hermit"
    result = ShopTransitionEngine().step(run, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}))
    assert [joker.center for joker in result.public.jokers] == ["j_dna"]
    assert result.public.money == 0
    assert result.public.consumables == []
    assert result.public.last_tarot_planet == "c_hermit"
    assert result.consumable_usage_counts == {"c_wraith": 1}
    assert result.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert result.generated_center_discovered("c_wraith")
    assert result.generated_center_discovered("j_dna")
    assert "j_dna" not in {record["key"] for record in result.public.joker_generation_pools["3"]}
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"Joker3wra1", "Joker3wra1_resample2", "ediwra1"}
    assert run.public.money == cash and len(run.public.consumables) == 1


def test_env_r3_wraith_grants_holographic_vagabond_and_clears_cash():
    run = _judgement_run(53)
    _set_held_spectral(run, "c_wraith")
    before = run.rng_snapshot()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    assert ConsumableTransitionEngine().legal_actions(run) == (action,)
    assert run.rng_snapshot() == before
    result = ShopTransitionEngine().step(run, action)
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.cost, joker.sell_cost) == ("j_vagabond", "Holographic", 11, 5)
    assert not result.public.consumables and result.public.money == 0
    assert result.generated_center_discovered("j_vagabond")
    assert len(run.public.consumables) == 1 and run.rng_snapshot() == before


def test_env_r3_wraith_admits_obelisk_and_spends_only_the_held_card():
    run = _judgement_run(2)
    _set_held_spectral(run, "c_wraith")
    before = run.rng_snapshot()
    result = ShopTransitionEngine().step(run, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}))
    assert [joker.center for joker in result.public.jokers] == ["j_obelisk"]
    assert result.public.money == 0 and result.public.consumables == []
    assert result.generated_center_discovered("j_obelisk")
    assert run.rng_snapshot() == before and len(run.public.consumables) == 1


@pytest.mark.parametrize(("seed", "slots", "center"), [
    (1, 0, "c_wraith"), (1, 5, "c_ankh"),
])
def test_env_r3_wraith_fails_closed_without_advancing_rng(seed, slots, center):
    run = _judgement_run(seed)
    run.public.joker_slots = slots
    _set_held_spectral(run, center)
    before = run.rng_snapshot()
    assert ConsumableTransitionEngine().legal_actions(run) == ()
    assert run.rng_snapshot() == before


def test_env_r3_wraith_spends_only_the_gifted_spectral_and_does_not_transfer_its_bonus():
    from games.balatro.env.round_end import apply_round_end_sell_growth
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition
    from games.balatro.env.joker_order import JokerOrderState

    run = _judgement_run(1)
    _set_held_spectral(run, "c_wraith")
    gift = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_gift", 2, 6, None, 6, True)
    )
    run.public.jokers = [gift]
    run.joker_order_state = JokerOrderState([gift], [gift])
    apply_round_end_sell_growth(run)
    assert run.public.consumables[0].gift_bonus == 1
    result = ShopTransitionEngine().step(
        run, EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    )
    assert result.public.consumables == []
    assert [(j.center, j.sell_cost) for j in result.public.jokers] == [("j_gift", 4), ("j_dna", 4)]
    assert not hasattr(result.public.jokers[1], "gift_bonus")
