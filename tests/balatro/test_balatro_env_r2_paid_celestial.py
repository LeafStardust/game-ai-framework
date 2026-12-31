from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.ppo_contract import PPORolloutBoundary
from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem


@pytest.mark.parametrize("variant,cost,count,picks", [
    ("normal", 4, 3, 1), ("jumbo", 6, 5, 1), ("mega", 8, 5, 2),
])
@pytest.mark.parametrize("coupon", [False, True])
def test_paid_celestial(variant, cost, count, picks, coupon):
    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    key = f"p_celestial_{variant}_1"
    label = "Celestial Pack" if variant == "normal" else f"{variant.title()} Celestial Pack"
    price = 0 if coupon else cost
    offer = GeneratedShopBoosterItem(
        key, "Celestial", label, cost, price, count, picks, 1, shop.generated_center_discovered(key),
        coupon_original_price=cost if coupon else None,
    )
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    for invalid in (replace(offer, pack_size=4), replace(offer, price=price + 1),
                    replace(offer, choices=float(picks)), replace(offer, coupon_original_price=cost + 1)):
        shop.public.shop_boosters[0] = invalid
        assert opening not in env.legal_actions()
    shop.public.shop_boosters[0] = offer
    remaining = shop.public.shop_boosters[1:]
    assert opening in env.legal_actions()
    env.step(opening)
    opened = env._backend.run
    assert opened.public.phase == "PLANET_PACK" and not opened.public.hand
    assert opened.pack_return_phase == "SHOP" and not opened.public.shop_active
    assert PPORolloutBoundary.from_frame(env.frame).blind_requirement is None
    assert opened.public.money == shop.public.money - price
    assert opened.pack_choices_remaining == picks
    assert opened.pack_choices == ["c_saturn", "c_earth", "c_pluto", "c_jupiter", "c_uranus"][:count]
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
        assert len(result.draw_pile) == 52 and not result.public.hand
    assert env.serialize() == restored.serialize()


@pytest.mark.parametrize("coupon", [False, True])
def test_astronomer_celestial_is_free_even_with_coupon(coupon):
    from games.balatro.env.pack import can_open_paid_pack_exact, open_paid_pack_exact
    from games.balatro.jokers.astronomer import AstronomerJoker

    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    key = "p_celestial_normal_4"
    shop.public.money = 0
    offer = GeneratedShopBoosterItem(
        key, "Celestial", "Celestial Pack", 4, 0, 3, 1, 1, shop.generated_center_discovered(key),
        coupon_original_price=0 if coupon else None,
    )
    shop.public.shop_boosters[0] = offer
    assert not can_open_paid_pack_exact(shop, 0)
    joker = AstronomerJoker()
    shop.public.jokers = [joker]
    opened = open_paid_pack_exact(shop, 0)
    assert opened.public.phase == "PLANET_PACK" and opened.public.money == 0
    joker.debuffed = True
    assert not can_open_paid_pack_exact(shop, 0)
