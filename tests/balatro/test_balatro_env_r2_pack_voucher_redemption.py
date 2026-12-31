"""Paid pack Vouchers change future offers and scoring, never existing rolls."""

from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine


BUY = EnvAction.from_alias("BUY_VOUCHER", {"slot": 0})


def _shop(key):
    env = make_ppo_training_environment(0)
    env.reset(seed=3)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    run = env._backend.run
    run.public.money = 30
    run.public.shop_vouchers = [GeneratedShopVoucherItem(key, 10, 10, discovered=False)]
    return run


def _record(run, key):
    return next(r for r in run.public.voucher_generation_pool if r["key"] == key)


@pytest.mark.parametrize("upgrade_unlocked", [True, False])
def test_telescope_changes_next_paid_offer_without_replacing_current_shop(upgrade_unlocked):
    from games.balatro.env.pack import open_paid_pack_exact

    run = _shop("v_telescope")
    _record(run, "v_observatory")["unlocked"] = upgrade_unlocked
    # The fixture played a Straight. Give Pair a strictly larger history.
    run.public.hand_play_counts["PAIR"] = 2
    before = run.serialize()
    bought = ShopTransitionEngine().step(run, BUY)
    assert run.serialize() == before
    assert bought.public.vouchers == ["v_telescope"] and bought.public.money == 20
    assert bought.public.shop_boosters == run.public.shop_boosters and not bought.public.shop_vouchers
    assert bought.generated_center_discovered("v_telescope") is True
    assert bought.rng_snapshot() == run.rng_snapshot()
    assert _record(bought, "v_telescope")["eligible"] is False
    assert _record(bought, "v_observatory")["eligible"] is upgrade_unlocked
    restored = HeadlessRunState.restore(bought.serialize())
    assert open_paid_pack_exact(restored, 1).pack_choices[0] == "c_mercury"
    assert open_paid_pack_exact(run, 1).pack_choices[0] != "c_mercury"


@pytest.mark.parametrize("base,upgrade", [
    ("v_telescope", "v_observatory"), ("v_crystal_ball", "v_omen_globe"),
])
def test_upgrade_requires_observed_unlock_and_ownership(base, upgrade):
    run = _shop(upgrade)
    engine = ShopTransitionEngine()
    assert BUY not in engine.legal_actions(run)
    _record(run, upgrade)["unlocked"] = True
    assert BUY not in engine.legal_actions(run)
    run.public.shop_vouchers = [GeneratedShopVoucherItem(base, 10, 10, discovered=False)]
    acquired = engine.step(run, BUY)
    acquired.public.shop_vouchers = [GeneratedShopVoucherItem(upgrade, 10, 10, discovered=False)]
    assert _record(acquired, upgrade)["eligible"]
    _record(acquired, upgrade)["unlocked"] = False
    assert BUY not in engine.legal_actions(acquired)
    _record(acquired, upgrade)["unlocked"] = True
    result = engine.step(acquired, BUY)
    assert result.public.vouchers == [base, upgrade]
    assert result.public.money == 10 and result.generated_center_discovered(upgrade)
    assert not _record(result, upgrade)["eligible"]
    assert HeadlessRunState.restore(result.serialize()).serialize() == result.serialize()

    if upgrade == "v_omen_globe":
        from games.balatro.env.arcana_pack_generation import generate_arcana_pack

        assert result.public.consumable_slots == 3
        assert generate_arcana_pack(result, pack_size=5).centers == (
            "c_death", "c_aura", "c_judgement", "c_hermit", "c_star",
        )
    else:
        from games.balatro.env.blind_start import start_supported_nonboss_blind
        from games.balatro.env.play_transition import apply_supported_ordinary_play
        from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

        for shop, expected in ((acquired, 15), (result, 22)):
            held = generate_forced_held_consumables(shop, "c_pluto")
            blind = engine.step(held, EnvAction.from_alias("END_SHOP"))
            active = start_supported_nonboss_blind(blind)
            assert active.public.hand[0].rank == "K"
            assert apply_supported_ordinary_play(active, (0,)).public.score == expected


@pytest.mark.parametrize("change", [{"price": 9}, {"base_cost": 11}, {"discovered": True}, {"price": 10.0}])
def test_invalid_pack_voucher_is_not_redeemable(change):
    run = _shop("v_telescope")
    run.public.shop_vouchers[0] = replace(run.public.shop_vouchers[0], **change)
    engine = ShopTransitionEngine()
    assert BUY not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        engine.step(run, BUY)
    assert run.public.money == 30 and not run.public.vouchers


@pytest.mark.parametrize("key", ["v_magic_trick", "v_illusion"])
def test_playing_card_vouchers_apply_only_to_future_generation(key):
    run = _shop(key)
    if key == "v_illusion":
        assert BUY not in ShopTransitionEngine().legal_actions(run)
        run.public.vouchers = ["v_magic_trick"]
        assert BUY not in ShopTransitionEngine().legal_actions(run)
        _record(run, key).update(unlocked=True, eligible=True)
    bought = ShopTransitionEngine().step(run, BUY)
    assert bought.public.money == 20
    assert bought.public.vouchers[-1] == key
    assert bought.rng_snapshot() == run.rng_snapshot()
    assert not bought.public.shop_playing_cards
    assert bought.public.shop_jokers == run.public.shop_jokers
    assert not _record(bought, "v_illusion")["eligible"]


@pytest.mark.parametrize("coupon", [False, True])
def test_clearance_sale_reprices_the_full_shop_including_playing_cards(coupon):
    from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem

    run = _shop("v_clearance_sale")
    state = run.public
    state.vouchers = ["v_magic_trick", "v_illusion"]
    state.shop_jokers.clear()
    state.shop_consumables.clear()
    state.shop_playing_cards = [
        GeneratedShopPlayingCardItem("A", "Hearts", None, "Foil", 3, created_after=52)
    ]
    if coupon:
        for items in (state.shop_boosters, state.shop_playing_cards):
            items[:] = [replace(item, price=0, coupon_original_price=item.price) for item in items]
    engine = ShopTransitionEngine()
    bought = engine.step(run, BUY)
    after = HeadlessRunState.restore(bought.serialize())
    offers = [*after.public.shop_boosters, *after.public.shop_playing_cards]
    assert [item.price for item in offers] == ([0, 0, 0] if coupon else [3, 4, 2])
    if coupon:
        assert [item.coupon_original_price for item in offers] == [3, 4, 2]
    assert after.rng_snapshot() == run.rng_snapshot()
    assert len([a for a in engine.legal_actions(after) if a.alias == "OPEN_PACK"]) == 2
    state.shop_boosters[0] = replace(state.shop_boosters[0], base_cost=7)
    assert BUY not in engine.legal_actions(run)


def test_missing_round_voucher_history_cannot_silently_poll_a_later_shop():
    from games.balatro.env.shop_inventory_generation import generate_progression_normal_shop_inventory

    run = _shop("v_blank")
    run.round_voucher = None
    restored = HeadlessRunState.restore(run.serialize())
    assert "round_voucher" not in restored.serialize()["private"]
    before = restored.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="round Voucher history"):
        generate_progression_normal_shop_inventory(restored, first_buffoon_variant=1)
    assert restored.rng_snapshot() == before


@pytest.mark.parametrize("bad", [["v_blank"], ("UNKNOWN",), ("v_blank", "v_blank"), ("v_illusion",)])
def test_invalid_round_voucher_history_is_not_serializable(bad):
    run = _shop("v_blank")
    run.round_voucher = bad
    with pytest.raises(HeadlessTransitionError, match="round Voucher"):
        run.serialize()


def test_first_blank_tracks_profile_history_and_preserves_locked_antimatter():
    run = _shop("v_blank")
    assert run.blank_redeems == 0
    bought = ShopTransitionEngine().step(run, BUY)
    assert bought.public.money == 20 and bought.public.vouchers == ["v_blank"]
    assert not _record(bought, "v_antimatter")["eligible"]
    assert HeadlessRunState.restore(bought.serialize()).blank_redeems == 1
    assert run.blank_redeems == 0 and bought.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("uses", [8, 9, 10])
def test_blank_threshold_changes_only_the_authorized_profile(enabled, uses):
    run = _shop("v_blank")
    run.profile_unlocks_enabled = enabled
    run.blank_redeems = uses
    bought = ShopTransitionEngine().step(HeadlessRunState.restore(run.serialize()), BUY)
    assert bought.blank_redeems == uses + 1
    record = _record(bought, "v_antimatter")
    assert record["unlocked"] is (enabled and uses >= 9)
    assert record["eligible"] is record["unlocked"]
    assert not _record(run, "v_antimatter")["unlocked"]
    assert bought.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("reason", ["unknown_mode", "missing_record", "unknown_unlock", "duplicate"])
def test_blank_threshold_requires_profile_authority(reason):
    run = _shop("v_blank")
    run.blank_redeems = 9
    target = _record(run, "v_antimatter")
    if reason == "unknown_mode":
        run.profile_unlocks_enabled = None
        run = HeadlessRunState.restore(run.serialize())
    elif reason == "missing_record":
        run.public.voucher_generation_pool.remove(target)
    elif reason == "unknown_unlock":
        target["unlocked"] = None
    else:
        run.public.voucher_generation_pool.append(target.copy())
    assert BUY not in ShopTransitionEngine().legal_actions(run)


@pytest.mark.parametrize("uses", [None, True, -1])
def test_blank_cannot_infer_unlock_or_prior_usage(uses):
    run = _shop("v_blank")
    run.blank_redeems = uses
    assert BUY not in ShopTransitionEngine().legal_actions(run)
    if uses is None:
        legacy = HeadlessRunState.restore(run.serialize())
        assert legacy.blank_redeems is None and "blank_redeems" not in legacy.serialize()["private"]


def test_seed_money_does_not_unlock_money_tree_or_an_unrelated_voucher():
    run = _shop("v_seed_money")
    other = _record(run, "v_hone")
    other["eligible"] = False
    result = ShopTransitionEngine().step(run, BUY)
    assert not _record(result, "v_money_tree")["eligible"]
    assert _record(result, "v_hone") == other
