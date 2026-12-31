import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.action_encoding import action_index, legal_action_mask
from games.balatro.env.observation_encoding import JOKER_CENTER_KEYS, PUBLIC_OBSERVATION_SCHEMA
from games.balatro.env.pack import (
    choose_pack_option_exact,
    open_paid_buffoon_pack_exact,
    skip_pack_exact,
)
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.ppo_contract import PPORolloutBoundary
from games.balatro.env.serialization import restore_headless_run_state
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.jokers.hallucination import HallucinationJoker


@pytest.mark.parametrize("variant,cost,count,picks", [("jumbo", 6, 4, 1), ("mega", 8, 4, 2)])
@pytest.mark.parametrize("coupon", [False, True])
def test_large_paid_buffoon(variant, cost, count, picks, coupon):
    from dataclasses import replace
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem

    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    key = f"p_buffoon_{variant}_1"
    label = f"{variant.title()} Buffoon Pack"
    price = 0 if coupon else cost
    offer = GeneratedShopBoosterItem(
        key, "Buffoon", label, cost, price, count, picks, 1, shop.generated_center_discovered(key),
        coupon_original_price=cost if coupon else None,
    )
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    for invalid in (replace(offer, pack_size=3), replace(offer, price=price + 1),
                    replace(offer, choices=float(picks)), replace(offer, coupon_original_price=cost + 1)):
        shop.public.shop_boosters[0] = invalid
        assert opening not in env.legal_actions()
    shop.public.shop_boosters[0] = offer
    remaining = shop.public.shop_boosters[1:]
    assert opening in env.legal_actions()
    env.step(opening)
    opened = env._backend.run
    assert opened.public.phase == "BUFFOON_PACK" and not opened.public.hand
    assert opened.pack_return_phase == "SHOP" and not opened.public.shop_active
    assert PPORolloutBoundary.from_frame(env.frame).blind_requirement is None
    assert opened.public.money == shop.public.money - price
    assert opened.pack_choices_remaining == picks
    assert [item.center_key for item in opened.pack_choices] == [
        "j_red_card", "j_mystic_summit", "j_raised_fist", "j_delayed_grat",
    ]
    if picks == 2:
        env.step(next(a for a in env.legal_actions() if a.alias == "CHOOSE_PACK_OPTION"))
        assert env.frame.pack_choices_remaining == 1
    restored = make_ppo_training_environment(0)
    restored.restore(env.serialize())
    assert restored.frame.encoded_observation() == env.frame.encoded_observation()
    for current in (env, restored):
        action = "SKIP_PACK" if coupon else "CHOOSE_PACK_OPTION"
        current.step(next(a for a in current.legal_actions() if a.alias == action))
        result = current._backend.run
        assert result.public.phase == "SHOP" and result.public.shop_active
        assert result.public.shop_boosters == remaining and not result.pack_choices
        assert [joker.center for joker in result.public.jokers] == [
            "j_red_card", "j_mystic_summit",
        ][:picks - int(coupon)]
        assert len(result.draw_pile) == 52 and not result.public.hand
    assert env.serialize() == restored.serialize()


@pytest.mark.parametrize("key,rarity,cost,hand,hands,discards", [
    ("j_juggler", 1, 4, 9, 4, 4),
    ("j_drunkard", 1, 4, 8, 4, 5),
    ("j_stuntman", 3, 7, 6, 4, 4),
    ("j_troubadour", 2, 6, 10, 3, 4),
    ("j_merry_andy", 2, 7, 7, 4, 7),
    ("j_turtle_bean", 2, 6, 13, 4, 4),
])
def test_generated_buffoon_pick_applies_resources_once(key, rarity, cost, hand, hands, discards):
    from games.balatro.env.shop_items import GeneratedShopJokerItem

    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    pack = open_paid_buffoon_pack_exact(env._backend.run, 0)
    pack.pack_choices[0] = GeneratedShopJokerItem(
        key, rarity, cost, None, cost, discovered=pack.generated_center_discovered(key),
    )
    result = choose_pack_option_exact(pack, 0)
    state = result.public
    assert (state.hand_size, state.round_reset_hands, state.round_reset_discards) == (hand, hands, discards)
    assert state.money == pack.public.money and result.generated_center_discovered(key)
    assert pack.public.hand_size == 8 and not pack.public.jokers
    assert restore_headless_run_state(result.serialize()).serialize() == result.serialize()


@pytest.mark.parametrize("edition,extra", [("Foil", 2), ("Holographic", 3), ("Polychrome", 5), ("Negative", 5)])
def test_buffoon_edition_keeps_value_and_capacity(edition, extra):
    from dataclasses import replace

    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    pack = open_paid_buffoon_pack_exact(env._backend.run, 0)
    original = pack.pack_choices[0]
    pack.pack_choices[0] = replace(original, edition=edition, price=original.base_cost + extra)
    picked = choose_pack_option_exact(pack, 0)
    red, = picked.public.jokers
    assert (red.center, red.edition, red.sell_cost) == ("j_red_card", edition, (5 + extra) // 2)
    assert picked.public.joker_slots == 5 + int(edition == "Negative")
    assert not pack.public.jokers and pack.pack_choices_remaining == 1
    original = replace(original, center_key="j_stuntman", rarity=3, base_cost=7,
                       discovered=pack.generated_center_discovered("j_stuntman"))
    pack.pack_choices[0] = replace(original, edition=edition, price=original.base_cost + extra)
    result = choose_pack_option_exact(pack, 0)
    joker, = result.public.jokers
    assert (joker.edition, joker.cost, joker.sell_cost) == (
        edition, original.base_cost + extra, (original.base_cost + extra) // 2,
    )
    assert result.public.hand_size == 6
    assert result.public.joker_slots == pack.public.joker_slots + int(edition == "Negative")
    assert restore_headless_run_state(result.serialize()).serialize() == result.serialize()


def test_paid_buffoon_opens_exact_choices_and_skip_restores_shop_pool():
    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    before = environment._backend.run
    snapshot = before.rng_snapshot()
    eligible = before.public.joker_generation_pools

    with pytest.raises(HeadlessTransitionError, match="paid Buffoon requires exact offer"):
        open_paid_buffoon_pack_exact(before, 1)
    opened = open_paid_buffoon_pack_exact(before, 0)
    assert opened.public.phase == "BUFFOON_PACK"
    assert opened.public.shop_active is False
    assert opened.public.money == 4
    assert opened.public.shop_boosters == before.public.shop_boosters[1:]
    assert opened.pack_choices_remaining == 1
    assert [item.center_key for item in opened.pack_choices] == [
        "j_red_card", "j_mystic_summit",
    ]
    assert opened.generated_center_discovered("p_buffoon_normal_1") is True
    frame = EnvStateFrame(
        opened.public, pack_choices=tuple(opened.pack_choices), pack_choices_remaining=1,
    )
    features = dict(zip(PUBLIC_OBSERVATION_SCHEMA.feature_names, frame.encoded_observation().values))
    assert features["pack.choices_remaining"] == 1
    assert features["pack.jokers.0.center"] == JOKER_CENTER_KEYS.index("j_red_card") + 1
    assert features["pack.jokers.1.center"] == JOKER_CENTER_KEYS.index("j_mystic_summit") + 1
    assert before.public.money == 8
    assert before.rng_snapshot() == snapshot
    assert len(opened.public.joker_generation_pools["1"]) == len(eligible["1"]) - 2

    restored = restore_headless_run_state(opened.serialize())
    assert restored.serialize() == opened.serialize()
    skipped = skip_pack_exact(restored)
    assert skipped.public.phase == "SHOP"
    assert skipped.public.shop_active is True
    assert skipped.public.money == 4
    assert skipped.pack_choices == []
    assert skipped.public.joker_generation_pools == eligible
    assert skipped.rng_snapshot() == opened.rng_snapshot()

    chosen = choose_pack_option_exact(restored, 1)
    assert chosen.public.phase == "SHOP"
    assert chosen.public.money == 4
    assert [joker.center for joker in chosen.public.jokers] == ["j_mystic_summit"]
    assert chosen.generated_center_discovered("j_mystic_summit") is True
    common = {record["key"] for record in chosen.public.joker_generation_pools["1"]}
    assert "j_red_card" in common
    assert "j_mystic_summit" not in common
    assert chosen.rng_snapshot() == opened.rng_snapshot()


@pytest.mark.parametrize(
    "seed, slots, debuffed, rolled, centers",
    [
        (4, 2, False, True, ["c_high_priestess"]),
        (0, 2, False, True, []),
        (4, 0, False, False, []),
        (4, 2, True, False, []),
    ],
)
def test_paid_buffoon_hallucination_rolls_only_with_an_active_joker_and_room(
    seed, slots, debuffed, rolled, centers,
):
    environment = make_ppo_training_environment(0)
    environment.reset(seed=seed)
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    run = environment._backend.run
    joker = HallucinationJoker()
    joker.center = "j_hallucination"
    joker.debuffed = debuffed
    run.public.jokers = [joker]
    run.public.consumable_slots = slots

    opened = open_paid_buffoon_pack_exact(run, 0)

    assert ("halu1" in opened.rng.nodes) is rolled
    assert ("Tarothal1" in opened.rng.nodes) is bool(centers)
    assert [item.center_key for item in opened.public.consumables] == centers
    assert "halu1" not in run.rng.nodes


@pytest.mark.parametrize("copier", ["blueprint", "brainstorm"])
@pytest.mark.parametrize("debuffed,slots", [(False, 2), (True, 2), (False, 1)])
def test_pack_open_copies_hallucination_without_overbooking(copier, debuffed, slots):
    from games.balatro.jokers.blueprint import BlueprintJoker
    from games.balatro.jokers.brainstorm import BrainstormJoker
    from games.balatro.env.joker_tactical_capabilities import copy_roster_is_exact

    env = make_ppo_training_environment(0)
    env.reset(seed=4)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    shop.public.consumable_slots = slots
    source = HallucinationJoker()
    source.center = "j_hallucination"
    source.debuffed = False
    copy = BlueprintJoker() if copier == "blueprint" else BrainstormJoker()
    copy.center = f"j_{copier}"
    copy.debuffed = debuffed
    shop.public.jokers = [copy, source] if copier == "blueprint" else [source, copy]
    assert copy_roster_is_exact(shop.public.jokers)
    opened = open_paid_buffoon_pack_exact(shop, 0)
    shop.public.jokers = [source]
    single = open_paid_buffoon_pack_exact(shop, 0)
    assert opened.pack_choices == single.pack_choices
    assert len(opened.public.consumables) <= slots
    assert (opened.rng.nodes["halu1"] == single.rng.nodes["halu1"]) == (debuffed or slots == 1)


@pytest.mark.parametrize("debuffed,bonus", [(False, 3), (True, 0)])
def test_red_card_skip_respects_debuff(debuffed, bonus):
    from games.balatro.jokers.red_card import RedCardJoker

    env = make_ppo_training_environment(0)
    env.reset(seed=4)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    pack = open_paid_buffoon_pack_exact(env._backend.run, 0)
    red = RedCardJoker()
    red.debuffed = debuffed
    pack.public.jokers = [red]
    assert skip_pack_exact(pack).public.jokers[0].mult == bonus
    assert red.mult == 0


def test_ppo_routes_paid_buffoon_open_and_choose_as_public_actions():
    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    standard = EnvAction.from_alias("OPEN_PACK", {"slot": 1})
    legal = environment.legal_actions()
    assert opening in legal
    assert standard in legal
    environment.step(opening)

    assert environment.frame.state.phase == "BUFFOON_PACK"
    boundary = PPORolloutBoundary.from_frame(environment.frame)
    assert boundary.blind_requirement is None
    assert environment.frame.pack_choices_remaining == 1
    assert [item.center_key for item in environment.frame.pack_choices] == [
        "j_red_card", "j_mystic_summit",
    ]
    choice = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})
    assert legal_action_mask(environment.legal_actions()).values[action_index(choice)]
    environment.step(choice)
    assert environment.frame.state.phase == "SHOP"
    assert environment.frame.pack_choices == ()
