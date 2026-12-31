from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.ppo_contract import PPORolloutBoundary
from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem


@pytest.mark.parametrize("variant,cost,count,picks", [
    ("normal", 4, 2, 1), ("jumbo", 6, 4, 1), ("mega", 8, 4, 2),
])
@pytest.mark.parametrize("coupon", [False, True])
def test_paid_spectral(variant, cost, count, picks, coupon):
    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    key = f"p_spectral_{variant}_1"
    label = "Spectral Pack" if variant == "normal" else f"{variant.title()} Spectral Pack"
    price = 0 if coupon else cost
    offer = GeneratedShopBoosterItem(
        key, "Spectral", label, cost, price, count, picks, 2, shop.generated_center_discovered(key),
        coupon_original_price=cost if coupon else None,
    )
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 1})
    for invalid in (replace(offer, pack_size=3), replace(offer, price=price + 1),
                    replace(offer, choices=float(picks)), replace(offer, coupon_original_price=cost + 1)):
        shop.public.shop_boosters[1] = invalid
        assert opening not in env.legal_actions()
    shop.public.shop_boosters[1] = offer
    remaining = shop.public.shop_boosters[:1]
    assert opening in env.legal_actions()
    env.step(opening)
    opened = env._backend.run
    assert opened.public.phase == "SPECTRAL_PACK" and len(opened.public.hand) == 8
    assert opened.pack_return_phase == "SHOP" and not opened.public.shop_active
    assert PPORolloutBoundary.from_frame(env.frame).blind_requirement is None
    assert opened.public.money == shop.public.money - price
    assert opened.pack_choices_remaining == picks
    assert opened.pack_choices == ["c_incantation", "c_cryptid", "c_ouija", "c_medium"][:count]
    extra = env.frame.encoded_observation().values[5275:5277]
    if count == 4:
        from games.balatro.env.consumable_centers import VANILLA_SPECTRAL_CENTER_ORDER
        from games.balatro.env.observation_encoding import PublicObservationEncodingError
        from games.balatro.env.transition import HeadlessTransitionError
        from games.balatro.env.pack import validate_skip_pack_exact

        assert extra == tuple(VANILLA_SPECTRAL_CENTER_ORDER.index(k) + 1 for k in ("c_ouija", "c_medium"))
        invalid = opened.copy()
        invalid.pack_choices[-1] = invalid.pack_choices[0]
        with pytest.raises(HeadlessTransitionError):
            validate_skip_pack_exact(invalid)
        with pytest.raises(PublicObservationEncodingError):
            replace(env.frame, pack_choices=tuple(invalid.pack_choices)).encoded_observation()
    else:
        assert extra == (0, 0)
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1, "target_index": 0}) in env.legal_actions()
    if picks == 2:
        env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}))
        assert env.frame.pack_choices_remaining == 1 and len(env.frame.pack_choices) == 3
    restored = make_ppo_training_environment(0)
    restored.restore(env.serialize())
    assert restored.frame.encoded_observation() == env.frame.encoded_observation()
    for current in (env, restored):
        action = "SKIP_PACK" if coupon else "CHOOSE_PACK_OPTION"
        current.step(next(a for a in current.legal_actions() if a.alias == action))
        result = current._backend.run
        assert result.public.phase == "SHOP" and result.public.shop_active
        assert result.public.shop_boosters == remaining and not result.pack_choices
        assert not result.public.hand
        expected = 55 if picks == 2 or not coupon else 52
        assert len(result.draw_pile) == len(result.require_playing_card_order()) == expected
    assert env.serialize() == restored.serialize()
    restored.restore(env.serialize())
    restored.step(EnvAction.from_alias("END_SHOP"))
    assert restored.frame.state.phase == "BLIND_SELECT"
