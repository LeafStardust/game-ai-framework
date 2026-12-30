from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.consumable_centers import VANILLA_PLANET_CENTER_ORDER
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.shop_consumable_generation_state import (
    eligible_consumable_records_from_state,
    generate_ordinary_shop_consumable_descriptor_from_state,
    suppress_visible_shop_consumables_from_generation_pool,
)
from games.balatro.env.shop_consumable_items import (
    insert_generated_shop_consumable_item,
    OrdinaryShopConsumableDescriptor,
    materialize_base_shop_consumable_descriptor,
)
from games.balatro.env.shop_pricing import vanilla_card_cost
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine
from games.balatro.state import BalatroState


def _run() -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "SHOP"
    state.shop_active = True
    state.shop_inflation = 1
    state.shop_inflation_observed = True
    state.shop_discount_percent = 25
    state.shop_discount_percent_observed = True
    state.vouchers_observed = True
    state.vouchers = ["v_clearance_sale"]
    return HeadlessRunState(public=state, seed="PLANET-COST")


def test_env_r2_explicit_post_discount_multiplier_remains_available():
    assert vanilla_card_cost(
        3,
        edition=None,
        inflation=1,
        discount_percent=25,
        post_discount_multiplier=2,
    ) == 6


def test_env_r2_planet_and_tarot_materialization_use_vanilla_card_cost_once():
    run = _run()

    planet_run, planet = materialize_base_shop_consumable_descriptor(
        OrdinaryShopConsumableDescriptor(
            run=run,
            card_type="Planet",
            center_key="c_pluto",
            base_cost=3,
            resamples=0,
        )
    )
    tarot_run, tarot = materialize_base_shop_consumable_descriptor(
        OrdinaryShopConsumableDescriptor(
            run=run,
            card_type="Tarot",
            center_key="c_strength",
            base_cost=3,
            resamples=0,
        )
    )

    assert planet.price == 3
    assert tarot.price == 3
    assert planet_run.public.shop_discount_percent == 25
    assert tarot_run.public.shop_inflation == 1
    assert run.public.shop_consumables == []


def test_env_r2_post_discount_multiplier_is_exact_positive_integer():
    for value in (0, -1, True, 1.5, "2"):
        with pytest.raises(HeadlessTransitionError):
            vanilla_card_cost(
                3,
                edition=None,
                inflation=0,
                discount_percent=0,
                post_discount_multiplier=value,
            )



def _keys(run):
    return tuple(item["key"] for item in eligible_consumable_records_from_state(run, "Planet"))


def _planet_shop():
    run = pristine_red_white_reset(48)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.shop_inflation_observed = True
    descriptor = generate_ordinary_shop_consumable_descriptor_from_state(run, "Planet")
    generated, item = materialize_base_shop_consumable_descriptor(descriptor)
    assert item.center_key == "c_neptune" and item.price == 3
    shop = insert_generated_shop_consumable_item(generated, item)
    return suppress_visible_shop_consumables_from_generation_pool(shop, [item])


@pytest.mark.parametrize("coupon", [False, True])
def test_generated_planet_purchase_restores_and_spends_at_the_normal_held_price(coupon):
    run = _planet_shop()
    if coupon:
        offer = run.public.shop_consumables[0]
        run.public.shop_consumables[0] = replace(offer, price=0, coupon_original_price=3)
    run.public.money = 0 if coupon else 3
    before = run.serialize()
    engine = ShopTransitionEngine()
    buy = EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0})
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    assert buy in engine.legal_actions(run)
    held = HeadlessRunState.restore(engine.step(run, buy).serialize())
    assert run.serialize() == before
    assert held.public.money == 0 and not held.public.shop_consumables
    assert held.generated_center_discovered("c_neptune")
    assert "c_neptune" in held.tag_profile_state.discovered_center_keys
    assert "c_neptune" not in _keys(held)
    planet, = held.public.consumables
    assert (planet.name, planet.hand_type, planet.price) == ("Neptune", "STRAIGHT_FLUSH", 3)
    assert use in engine.legal_actions(held)
    spent = engine.step(held, use)
    assert spent.public.hand_levels["STRAIGHT_FLUSH"] == 2
    assert not spent.public.consumables and spent.public.last_tarot_planet == "c_neptune"
    assert _keys(spent) == VANILLA_PLANET_CENTER_ORDER[:9]
    assert spent.rng_snapshot() == held.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("invalid", ["money", "slots", "duplicate", "pool", "price", "coupon", "center", "discovery"])
def test_unavailable_planet_shop_purchase_is_rejected_before_payment(invalid):
    run = _planet_shop()
    state = run.public
    offer = state.shop_consumables[0]
    if invalid == "money":
        state.money = 2
    elif invalid == "slots":
        state.consumable_slots = 0
    elif invalid == "duplicate":
        state.shop_consumables.append(offer)
    elif invalid == "pool":
        state.consumable_generation_pools = pristine_red_white_reset(48).public.consumable_generation_pools
    else:
        fields = {
            "price": {"price": 1},
            "coupon": {"price": 0, "coupon_original_price": 1},
            "center": {"center_key": "c_eris"},
            "discovery": {"discovered": True},
        }
        state.shop_consumables[0] = replace(offer, **fields[invalid])
    engine = ShopTransitionEngine()
    buy = EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0})
    before = (state.money, run.rng_snapshot(), list(state.shop_consumables))
    assert buy not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="illegal shop transition"):
        engine.step(run, buy)
    assert before == (state.money, run.rng_snapshot(), state.shop_consumables)
    assert not state.consumables
