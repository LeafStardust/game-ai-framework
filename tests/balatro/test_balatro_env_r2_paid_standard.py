from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.ppo_contract import PPORolloutBoundary
from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem


def test_mega_standard_gold_then_steel_survive_next_pack_and_next_blind():
    from games.balatro.env.shop_booster_generation import (
        VANILLA_BOOSTER_CENTERS, materialize_normal_shop_booster,
    )

    env = make_ppo_training_environment(0)
    env.reset(seed=3)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    shop.public.shop_boosters.clear()
    centers = {item.center_key: item for item in VANILLA_BOOSTER_CENTERS}
    first = materialize_normal_shop_booster(shop, centers["p_standard_mega_2"], booster_position=1)
    second = materialize_normal_shop_booster(shop, centers["p_arcana_normal_2"], booster_position=2)
    shop.public.shop_boosters = [first, replace(second, price=0, coupon_original_price=4)]
    top = [(c.rank, c.suit) for c in shop.draw_pile[-8:]]
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    env.step(opening)
    for index in (0, 2):
        env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index}))
    env.restore(env.serialize())
    run = env._backend.run
    steel, gold = run.draw_pile[:2]
    assert (gold.rank, gold.suit, gold.enhancement) == ("7", "Hearts", "Gold")
    assert (steel.rank, steel.suit, steel.enhancement, steel.edition) == ("2", "Clubs", "Steel", "Foil")
    assert run.require_playing_card_order()[-2] is gold
    assert run.require_playing_card_order()[-1] is steel
    env.step(opening)
    assert sorted((c.rank, c.suit) for c in env.frame.state.hand) == sorted(top)
    env.step(EnvAction.from_alias("SKIP_PACK"))
    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert len(env._backend.run.require_playing_card_order()) == 54


@pytest.mark.parametrize("variant,cost,count,picks", [
    ("normal", 4, 3, 1), ("jumbo", 6, 5, 1), ("mega", 8, 5, 2),
])
@pytest.mark.parametrize("coupon", [False, True])
def test_paid_standard(variant, cost, count, picks, coupon):
    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    key = f"p_standard_{variant}_1"
    label = "Standard Pack" if variant == "normal" else f"{variant.title()} Standard Pack"
    price = 0 if coupon else cost
    offer = GeneratedShopBoosterItem(
        key, "Standard", label, cost, price, count, picks, 2, shop.generated_center_discovered(key),
        coupon_original_price=cost if coupon else None,
    )
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 1})
    for invalid in (replace(offer, pack_size=4), replace(offer, price=price + 1),
                    replace(offer, choices=float(picks)), replace(offer, coupon_original_price=cost + 1)):
        shop.public.shop_boosters[1] = invalid
        assert opening not in env.legal_actions()
    shop.public.shop_boosters[1] = offer
    remaining = shop.public.shop_boosters[:1]
    assert opening in env.legal_actions()
    env.step(opening)
    opened = env._backend.run
    assert opened.public.phase == "STANDARD_PACK" and not opened.public.hand
    assert opened.pack_return_phase == "SHOP" and not opened.public.shop_active
    assert PPORolloutBoundary.from_frame(env.frame).blind_requirement is None
    assert opened.public.money == shop.public.money - price
    assert opened.pack_choices_remaining == picks
    assert [(c.rank, c.suit, c.enhancement, c.edition, c.seal) for c in opened.pack_choices] == [
        ("4", "Spades", None, None, None),
        ("8", "Diamonds", "Mult", None, "Blue"),
        ("8", "Diamonds", "Steel", None, None),
        ("8", "Spades", None, None, None),
        ("5", "Diamonds", None, None, "Gold"),
    ][:count]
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
        assert len(result.draw_pile) == 52 + picks - int(coupon) and not result.public.hand
        order = result.require_playing_card_order()
        for index in range(picks - int(coupon)):
            assert result.draw_pile[index] is order[-index - 1]
            assert any(card is result.draw_pile[index] for card in result.public.deck)
    assert env.serialize() == restored.serialize()
    restored.restore(env.serialize())
    restored.step(EnvAction.from_alias("END_SHOP"))
    assert restored.frame.state.phase == "BLIND_SELECT"
