import pytest

from games.balatro.env.discount_voucher_redemption import (
    discount_voucher_redemption_is_exact,
    redeem_exact_discount_voucher,
)
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run(*, vouchers=(), discount=0, money=30):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "SHOP"
    state.shop_active = True
    state.money = money
    state.vouchers_observed = True
    state.vouchers = list(vouchers)
    state.joker_generation_edition_rate = 1.0
    state.shop_inflation_observed = True
    state.shop_inflation = 0
    state.shop_discount_percent_observed = True
    state.shop_discount_percent = discount
    return HeadlessRunState(public=state, seed="DISCOUNT-REDEEM")


def _install_visible_inventory(run, voucher):
    run.public.shop_jokers = [
        GeneratedShopJokerItem(
            center_key="j_joker",
            rarity=1,
            base_cost=5,
            edition="Foil",
            price=7 if run.public.shop_discount_percent == 0 else 5,
        )
    ]
    run.public.shop_consumables = [
        GeneratedShopConsumableItem(
            card_type="Planet",
            center_key="c_mercury",
            base_cost=3,
            price=3 if run.public.shop_discount_percent == 0 else 2,
        )
    ]
    run.public.shop_vouchers = [voucher]
    return run


def test_env_r2_clearance_redemption_pays_old_price_then_reprices_remaining_shop():
    run = _install_visible_inventory(
        _run(),
        GeneratedShopVoucherItem(
            center_key="v_clearance_sale",
            base_cost=10,
            price=10,
        ),
    )
    before_rng = run.rng_snapshot()

    assert discount_voucher_redemption_is_exact(run, 0)
    result = redeem_exact_discount_voucher(run, 0)

    assert result.public.money == 20
    assert result.public.vouchers == ["v_clearance_sale"]
    assert result.public.shop_vouchers == []
    assert result.public.shop_discount_percent_observed is True
    assert result.public.shop_discount_percent == 25
    assert result.public.shop_jokers[0].price == 5
    assert result.public.shop_consumables[0].price == 2
    assert result.rng_snapshot() == before_rng

    # Input isolation: neither economy nor visible metadata may be mutated in place.
    assert run.public.money == 30
    assert run.public.vouchers == []
    assert run.public.shop_discount_percent == 0
    assert run.public.shop_jokers[0].price == 7
    assert run.public.shop_consumables[0].price == 3
    assert run.public.shop_vouchers[0].price == 10
    assert run.rng_snapshot() == before_rng


def test_env_r2_liquidation_requires_clearance_then_reprices_25_to_50_percent():
    impossible = _install_visible_inventory(
        _run(discount=0),
        GeneratedShopVoucherItem(
            center_key="v_liquidation",
            base_cost=10,
            price=10,
        ),
    )
    assert not discount_voucher_redemption_is_exact(impossible, 0)
    with pytest.raises(HeadlessTransitionError, match="requires Clearance"):
        redeem_exact_discount_voucher(impossible, 0)

    run = _install_visible_inventory(
        _run(vouchers=("v_clearance_sale",), discount=25),
        GeneratedShopVoucherItem(
            center_key="v_liquidation",
            base_cost=10,
            price=7,
        ),
    )
    before_rng = run.rng_snapshot()

    result = redeem_exact_discount_voucher(run, 0)

    assert result.public.money == 23
    assert result.public.vouchers == ["v_clearance_sale", "v_liquidation"]
    assert result.public.shop_discount_percent == 50
    assert result.public.shop_jokers[0].price == 3
    assert result.public.shop_consumables[0].price == 1
    assert result.rng_snapshot() == before_rng


def test_env_r2_discount_redemption_preflight_rejects_boosters_without_mutation():
    run = _install_visible_inventory(
        _run(),
        GeneratedShopVoucherItem(
            center_key="v_clearance_sale",
            base_cost=10,
            price=10,
        ),
    )
    run.public.shop_boosters = [object()]
    before_rng = run.rng_snapshot()

    assert not discount_voucher_redemption_is_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="Booster price modifiers"):
        redeem_exact_discount_voucher(run, 0)

    assert run.public.money == 30
    assert run.public.vouchers == []
    assert run.public.shop_discount_percent == 0
    assert run.rng_snapshot() == before_rng


def test_env_r2_discount_redemption_preflight_rejects_legacy_visible_inventory():
    run = _run()
    run.public.shop_jokers = [object()]
    run.public.shop_vouchers = [
        GeneratedShopVoucherItem(
            center_key="v_clearance_sale",
            base_cost=10,
            price=10,
        )
    ]

    assert not discount_voucher_redemption_is_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="generated Joker metadata"):
        redeem_exact_discount_voucher(run, 0)


def test_env_r2_discount_redemption_rejects_current_ownership_percent_mismatch():
    run = _install_visible_inventory(
        _run(vouchers=("v_clearance_sale",), discount=0),
        GeneratedShopVoucherItem(
            center_key="v_liquidation",
            base_cost=10,
            price=10,
        ),
    )

    assert not discount_voucher_redemption_is_exact(run, 0)
    with pytest.raises(HeadlessTransitionError, match="discount state are not exact"):
        redeem_exact_discount_voucher(run, 0)


def test_env_r2_discount_redemption_rejects_unaffordable_and_non_discount_voucher():
    unaffordable = _run(money=9)
    unaffordable.public.shop_vouchers = [
        GeneratedShopVoucherItem(
            center_key="v_clearance_sale",
            base_cost=10,
            price=10,
        )
    ]
    assert not discount_voucher_redemption_is_exact(unaffordable, 0)

    other = _run()
    other.public.shop_vouchers = [
        GeneratedShopVoucherItem(
            center_key="v_hone",
            base_cost=10,
            price=10,
        )
    ]
    assert not discount_voucher_redemption_is_exact(other, 0)
    with pytest.raises(HeadlessTransitionError, match="exact discount family"):
        redeem_exact_discount_voucher(other, 0)

def test_env_r2_clearance_reprices_owned_negative_joker_without_changing_capacity():
    from games.balatro.env.shop_items import materialize_generated_shop_joker_for_acquisition

    run = _run()
    run.public.shop_vouchers = [GeneratedShopVoucherItem("v_clearance_sale", 10, 10)]
    owned = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, "Negative", 7, True)
    )
    run.public.jokers = [owned]
    run.public.joker_slots = 6

    redeemed = redeem_exact_discount_voucher(run, 0)

    (repriced,) = redeemed.public.jokers
    assert (repriced.edition, repriced.cost, repriced.sell_cost) == ("Negative", 5, 2)
    assert redeemed.public.joker_slots == 6
    assert (owned.cost, owned.sell_cost) == (7, 3)
    assert redeemed.rng_snapshot() == run.rng_snapshot()


def test_env_r2_discount_reprices_held_growth_jokers_without_erasing_counters():
    from games.balatro.env.shop_items import materialize_generated_shop_joker_for_acquisition
    from games.balatro.env.joker_order import JokerOrderState
    from games.balatro.env.round_end import apply_round_end_egg_growth

    run = _run()
    run.public.shop_vouchers = [GeneratedShopVoucherItem("v_clearance_sale", 10, 10)]
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(item) for item in (
            GeneratedShopJokerItem("j_constellation", 2, 6, None, 6, True),
            GeneratedShopJokerItem("j_egg", 1, 4, None, 4, True),
        )
    ]
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    run.public.jokers[0].x_mult = 1.1
    apply_round_end_egg_growth(run)
    first = redeem_exact_discount_voucher(run, 0)
    assert [(j.cost, j.sell_cost) for j in first.public.jokers] == [(4, 2), (3, 4)]
    first.public.shop_vouchers = [GeneratedShopVoucherItem("v_liquidation", 10, 7)]
    second = redeem_exact_discount_voucher(first, 0)
    constellation, egg = HeadlessRunState.restore(second.serialize()).public.jokers
    assert (constellation.cost, constellation.sell_cost, constellation.x_mult) == (3, 1, 1.1)
    assert (egg.cost, egg.sell_cost, egg.sell_value) == (2, 4, 3)
    assert [(j.cost, j.sell_cost) for j in run.public.jokers] == [(6, 3), (4, 5)]
    assert run.rng_snapshot() == second.rng_snapshot()


def test_env_r2_discount_rejects_unowned_sell_value_instead_of_resetting_it():
    from games.balatro.env.shop_items import materialize_generated_shop_joker_for_acquisition

    run = _run()
    run.public.shop_vouchers = [GeneratedShopVoucherItem("v_clearance_sale", 10, 10)]
    owned = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_constellation", 2, 6, None, 6, True)
    )
    run.public.jokers = [owned]
    owned.sell_cost += 1
    with pytest.raises(HeadlessTransitionError):
        redeem_exact_discount_voucher(run, 0)
    assert run.public.money == 30 and owned.sell_cost == 4
