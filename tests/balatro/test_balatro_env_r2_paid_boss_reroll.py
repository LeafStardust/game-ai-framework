"""Paid rerolls share Boss selection, while the price and action are explicit."""

import pytest

from games.balatro.blinds.blind import BlindType
from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_progression import project_retained_boss_choice
from games.balatro.env.boss_selection import can_reroll_boss_exact, reroll_boss_exact
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.observation_encoding import BOSS_NAMES
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


REROLL = EnvAction.from_alias("REROLL_BOSS")


def _choice(retcon=False):
    run = pristine_red_white_reset(3)
    run.public.money = 20
    run.public.vouchers = ["v_directors_cut"]
    if retcon:
        run.public.vouchers.append("v_retcon")
    return run


@pytest.mark.parametrize("retcon", [False, True])
def test_reroll_preserves_small_choice_and_consumes_one_boss_draw(retcon):
    run = _choice(retcon)
    before = run.serialize()
    assert can_reroll_boss_exact(run)
    result = reroll_boss_exact(run)
    assert run.serialize() == before
    assert result.public.money == 10 and result.public.blind.type is BlindType.SMALL
    assert result.public.boss_name is None
    assert result.blind_progression_state.boss_name == "The Head"
    assert result.blind_progression_state.boss_rerolled
    assert result.boss_selection_state.usage_counts["bl_head"] == 1
    assert result.boss_selection_state.usage_counts["bl_club"] == 1
    restored = HeadlessRunState.restore(result.serialize())
    assert can_reroll_boss_exact(restored) is retcon
    if retcon:
        again = reroll_boss_exact(restored)
        assert again.public.money == 0 and again.blind_progression_state.boss_name == "The Pillar"
        assert not can_reroll_boss_exact(again)
    else:
        with pytest.raises(HeadlessTransitionError):
            reroll_boss_exact(restored)


def test_credit_card_allows_exact_bankruptcy_limit_for_reroll():
    from games.balatro.jokers.credit_card import CreditCardJoker

    run = _choice()
    card = CreditCardJoker()
    card.center, card.debuffed = "j_credit_card", False
    run.public.jokers = [card]
    run.public.money = -10
    assert reroll_boss_exact(run).public.money == -20
    run.public.money = -11
    assert not can_reroll_boss_exact(run)
    run.public.money = 9
    card.debuffed = True
    assert not can_reroll_boss_exact(run)


def test_retcon_requires_unlocked_profile_and_directors_cut_before_purchase():
    env = make_ppo_training_environment(0)
    env.reset(seed=3)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    shop.public.money = 40
    buy = EnvAction.from_alias("BUY_VOUCHER", {"slot": 0})
    retcon = GeneratedShopVoucherItem("v_retcon", 10, 10, discovered=False)
    shop.public.shop_vouchers = [retcon]
    record = next(r for r in shop.public.voucher_generation_pool if r["key"] == "v_retcon")
    record["unlocked"] = True
    assert buy not in env.legal_actions()
    shop.public.shop_vouchers = [GeneratedShopVoucherItem("v_directors_cut", 10, 10, discovered=False)]
    env.step(buy)
    env._backend.run.public.shop_vouchers = [retcon]
    env.step(buy)
    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(REROLL)
    env.restore(env.serialize())
    env.step(REROLL)
    assert env.frame.state.money == 0 and REROLL not in env.legal_actions()
    assert env.frame.info["offered_boss"] == "The Pillar"


def test_reroll_reprojects_the_selected_boss():
    run = _choice()
    progression = run.blind_progression_state
    progression.small_status = progression.big_status = "Defeated"
    progression.boss_status, progression.blind_on_deck = "Select", "Boss"
    project_retained_boss_choice(run)
    result = reroll_boss_exact(run)
    assert result.public.blind.type is BlindType.BOSS
    assert result.public.boss_name == result.blind_progression_state.boss_name == "The Head"
    assert run.public.boss_name == "The Club"


@pytest.mark.parametrize("reason", ["funds", "missing", "orphan", "stale", "tag", "usage"])
def test_paid_boss_reroll_requires_authority(reason):
    run = _choice()
    if reason == "funds":
        run.public.money = 9
    elif reason == "missing":
        run.public.vouchers.clear()
    elif reason == "orphan":
        run.public.vouchers = ["v_retcon"]
    elif reason == "stale":
        run.blind_progression_state.blind_ante += 1
    elif reason == "tag":
        run.blind_progression_state.boss_rerolled = True
    else:
        run.boss_selection_state.usage_counts["bl_club"] = 0
    before = run.rng_snapshot()
    assert not can_reroll_boss_exact(run)
    with pytest.raises(HeadlessTransitionError):
        reroll_boss_exact(run)
    assert run.rng_snapshot() == before


def test_directors_cut_purchase_exposes_paid_reroll_and_restores_the_new_offer():
    env = make_ppo_training_environment(0)
    env.reset(seed=3)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    shop.public.money = 30
    shop.public.shop_vouchers = [GeneratedShopVoucherItem("v_directors_cut", 10, 10, discovered=False)]
    env.step(EnvAction.from_alias("BUY_VOUCHER", {"slot": 0}))
    assert REROLL not in env.legal_actions()
    env.step(EnvAction.from_alias("END_SHOP"))
    assert REROLL in env.legal_actions()
    assert env.frame.encoded_observation().values[5277:5279] == (BOSS_NAMES.index("The Club") + 1, 0)
    env.step(REROLL)
    env.restore(env.serialize())
    assert env.frame.state.money == 10
    assert env.frame.state.blind.type is BlindType.BIG
    assert env.frame.encoded_observation().values[5277:5279] == (BOSS_NAMES.index("The Head") + 1, 1)
    assert REROLL not in env.legal_actions()
