"""All paid pack centers share discovery across independent shop slots."""

from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.pack import open_paid_pack_exact, skip_pack_exact
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.shop_booster_generation import (
    VANILLA_BOOSTER_CENTERS, materialize_normal_shop_booster,
)
from games.balatro.env.transition import HeadlessRunState


@pytest.fixture(scope="module")
def first_shop():
    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    shop.public.shop_boosters.clear()
    return shop


@pytest.mark.parametrize("center", VANILLA_BOOSTER_CENTERS, ids=lambda c: c.center_key)
def test_duplicate_paid_pack_discovery_survives_restore_and_skip(first_shop, center):
    shop = first_shop.copy()
    first, second = [
        materialize_normal_shop_booster(shop, center, booster_position=slot)
        for slot in (1, 2)
    ]
    shop.public.shop_boosters = [first, second]
    assert first.discovered is False
    opened = open_paid_pack_exact(shop, 1)
    assert shop.public.shop_boosters == [first, second] and first.discovered is False
    assert len(opened.pack_choices) == center.pack_size
    assert opened.pack_choices_remaining == center.choices
    assert opened.generated_center_discovered(center.center_key) is True
    restored = HeadlessRunState.restore(opened.serialize())
    before_skip = restored.rng_snapshot()
    returned = skip_pack_exact(restored)
    assert returned.public.phase == "SHOP" and returned.public.shop_active
    assert returned.public.shop_boosters == [replace(first, discovered=True)]
    assert returned.public.money == shop.public.money - center.base_cost
    assert returned.rng_snapshot() == before_skip
    assert not returned.pack_choices and returned.pack_return_phase is None
