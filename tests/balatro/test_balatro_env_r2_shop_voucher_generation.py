import pytest

from games.balatro.env.rng import BalatroRNG
from games.balatro.env.shop_voucher_generation import (
    poll_normal_voucher_key,
    poll_observed_tag_voucher_key,
)
from games.balatro.env.shop_voucher_items import (
    GeneratedShopVoucherItem,
    generate_observed_tag_shop_voucher,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run(seed="VOUCHER-SEED", ante=1):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.ante = ante
    return HeadlessRunState(public=state, seed=seed)


def test_env_r2_normal_voucher_single_fallback_is_exact_and_input_isolated():
    run = _run()
    before = run.rng_snapshot()

    result = poll_normal_voucher_key(run, ["v_blank"])

    assert result.center_key == "v_blank"
    assert result.resamples == 0
    assert run.rng_snapshot() == before
    assert result.run.rng_snapshot() != before
    assert "Voucher" in result.run.rng.nodes


def test_env_r2_normal_voucher_key_is_not_ante_scoped():
    first = poll_normal_voucher_key(_run("VOUCHER-ANTE", ante=1), ["v_blank"])
    second = poll_normal_voucher_key(_run("VOUCHER-ANTE", ante=2), ["v_blank"])

    assert "Voucher" in first.run.rng.nodes
    assert "Voucher" in second.run.rng.nodes
    assert "Voucher1" not in first.run.rng.nodes
    assert "Voucher2" not in second.run.rng.nodes
    assert first.run.rng_snapshot() == second.run.rng_snapshot()


def test_env_r2_normal_voucher_does_not_invent_an_ante_precondition():
    first = poll_normal_voucher_key(_run("VOUCHER-NO-ANTE", ante=0), ["v_blank"])
    second = poll_normal_voucher_key(_run("VOUCHER-NO-ANTE", ante=9), ["v_blank"])

    assert first.center_key == second.center_key == "v_blank"
    assert first.run.rng_snapshot() == second.run.rng_snapshot()


def test_env_r2_normal_voucher_retries_unavailable_with_source_resample_suffix():
    # Find a deterministic seed whose first two-position poll selects position 0.
    seed = None
    for candidate in range(1, 10000):
        rng = BalatroRNG(candidate)
        if rng.pseudorandom_element_index(2, "Voucher") == 0:
            seed = candidate
            break
    assert seed is not None

    result = poll_normal_voucher_key(
        _run(seed),
        ["UNAVAILABLE", "v_blank"],
    )

    assert result.center_key == "v_blank"
    assert result.resamples >= 1
    assert "Voucher" in result.run.rng.nodes
    assert "Voucher_resample2" in result.run.rng.nodes


def test_env_r2_normal_voucher_replay_is_deterministic():
    pool = ["v_overstock_norm", "UNAVAILABLE", "v_clearance_sale", "v_blank"]

    first = poll_normal_voucher_key(_run("VOUCHER-REPLAY"), pool)
    second = poll_normal_voucher_key(_run("VOUCHER-REPLAY"), pool)

    assert first.center_key == second.center_key
    assert first.resamples == second.resamples
    assert first.run.rng_snapshot() == second.run.rng_snapshot()


def test_env_r2_voucher_tag_resamples_visible_offers_on_its_own_stream():
    seed = next(
        candidate for candidate in range(1, 100)
        if BalatroRNG(candidate).pseudorandom_element_index(2, "Voucher_fromtag") == 0
    )
    run = _run(seed)
    state = run.public
    state.phase, state.shop_active = "SHOP", True
    state.voucher_generation_pool_observed = True
    state.voucher_generation_pool = [
        dict(key=key, cost=10, unlocked=True, requires=[], no_pool_flag=None,
             yes_pool_flag=None, eligible=True)
        for key in ("v_overstock_norm", "v_blank")
    ]
    state.shop_vouchers = [GeneratedShopVoucherItem("v_overstock_norm", 10, 10)]
    before = run.rng_snapshot()
    result = poll_observed_tag_voucher_key(run)
    assert result.center_key == "v_blank"
    assert result.resamples >= 1
    assert "Voucher_fromtag_resample2" in result.run.rng.nodes
    assert "Voucher" not in result.run.rng.nodes
    assert run.rng_snapshot() == before

    state.shop_inflation_observed = state.shop_discount_percent_observed = True
    priced, extra = generate_observed_tag_shop_voucher(run)
    assert [offer.center_key for offer in priced.public.shop_vouchers] == [
        "v_overstock_norm", "v_blank",
    ]
    assert extra.price == 10
    assert priced.rng_snapshot() == result.run.rng_snapshot()
    assert len(state.shop_vouchers) == 1

    state.shop_vouchers.append(GeneratedShopVoucherItem("v_blank", 10, 10))
    fallback = poll_observed_tag_voucher_key(run)
    assert fallback.center_key == "v_blank"
    assert fallback.resamples == 0
    assert run.rng_snapshot() == before


@pytest.mark.parametrize(
    "pool,match",
    [
        ([], "cannot be empty"),
        (["UNAVAILABLE"], "available/fallback"),
        (["j_joker"], "non-Voucher"),
        (["v_blank", "v_blank"], "duplicate"),
        (["v_blank", 3], "nonempty strings"),
    ],
)
def test_env_r2_normal_voucher_rejects_malformed_pool_before_rng(pool, match):
    run = _run()
    before = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match=match):
        poll_normal_voucher_key(run, pool)

    assert run.rng_snapshot() == before
