"""Magic Trick and Illusion shop cards use their own RNG and permanent identity."""

from dataclasses import replace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.ppo_campaign import make_ppo_training_environment
from games.balatro.env.shop_generation import poll_base_shop_card_type
from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem, generate_shop_playing_card
from games.balatro.env.shop_reroll import reroll_base_main_shop
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine
from games.balatro.state import BalatroState


@pytest.mark.parametrize(("seed", "item"), [
    ("MAGIC2", GeneratedShopPlayingCardItem("4", "Clubs", None, None, 1)),
    ("MAGIC6", GeneratedShopPlayingCardItem("A", "Diamonds", "Bonus", "Foil", 3)),
])
def test_separate_shop_streams_and_prices(seed, item):
    state = BalatroState()
    state.phase, state.shop_active, state.ante = "SHOP", True, 1
    state.deck_name, state.stake_name = "RED", "WHITE"
    state.shop_inflation_observed = state.shop_discount_percent_observed = True
    state.vouchers = ["v_magic_trick", "v_illusion"]
    state.vouchers_observed = True
    run = HeadlessRunState(public=state, seed=seed)
    poll = poll_base_shop_card_type(run)
    before = poll.run.rng_snapshot()
    result, offer = generate_shop_playing_card(poll)
    assert offer == replace(item, created_after=52)
    assert offer.materialize().seal is None
    assert poll.run.rng_snapshot() == before
    keys = {"cdt1", "illusion", "frontsho1"}
    if item.enhancement:
        keys.add("Enhancedsho1")
    assert set(result.rng.nodes) == keys


def _shop():
    env = make_ppo_training_environment(0)
    env.reset(seed=3)
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    run = env._backend.run
    run.public.vouchers = ["v_magic_trick", "v_illusion"]
    run.public.vouchers_observed = True
    run.public.money = 200
    return run


def test_reroll_publishes_then_removes_stone_and_preserves_snapshot():
    run = _shop()
    assert "shop_playing_cards" not in run.serialize()["public"]
    for _ in range(8):
        run = reroll_base_main_shop(run).run
    offer = GeneratedShopPlayingCardItem("9", "Diamonds", "Stone", None, 1, created_after=52)
    assert run.public.shop_playing_cards == [offer]
    restored = HeadlessRunState.restore(run.serialize())
    assert restored.public.shop_playing_cards == [offer]
    assert not reroll_base_main_shop(restored).run.public.shop_playing_cards
    assert restored.public.shop_playing_cards == [offer]
    assert restored.public.shop_playing_cards is not restored.copy().public.shop_playing_cards
    restored.public.shop_playing_cards = [replace(offer, price=0, coupon_original_price=1)]
    snapshot = restored.serialize()
    assert HeadlessRunState.restore(snapshot).public.shop_playing_cards[0].price == 0
    snapshot["public"]["shop_playing_cards"][0]["fields"]["coupon_original_price"] = 2
    with pytest.raises(HeadlessTransitionError, match="price"):
        HeadlessRunState.restore(snapshot)


@pytest.mark.parametrize("change", [
    {"rank": "1"}, {"suit": "Stars"}, {"edition": "Negative"},
    {"enhancement": "Red"}, {"price": True}, {"price": 0}, {"coupon_original_price": 1},
])
def test_reject_invalid_shop_card(change):
    with pytest.raises(HeadlessTransitionError):
        replace(GeneratedShopPlayingCardItem("2", "Hearts", None, None, 1), **change)


BUY = EnvAction.from_alias("BUY_CARD", {"slot": 0})


def _stone_shop():
    run = _shop()
    for _ in range(8):
        run = reroll_base_main_shop(run).run
    return run


def test_paid_stone_enters_physical_deck_and_next_blind():
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.select_blind import select_blind_exact

    run = _stone_shop()
    engine = ShopTransitionEngine()
    bought = engine.step(run, BUY)
    assert bought.public.money == run.public.money - 1
    assert bought.playing_cards_bought == 1 and run.playing_cards_bought == 0
    assert run.public.shop_playing_cards and not bought.public.shop_playing_cards
    assert run.rng_snapshot() == bought.rng_snapshot()
    restored = HeadlessRunState.restore(bought.serialize())
    card = restored.draw_pile[0]
    assert card is restored.require_playing_card_order()[-1]
    assert card is restored.public.owned_deck[-1] and card.is_stone
    assert restored.playing_cards_bought == 1
    end = engine.step(restored, EnvAction.from_alias("END_SHOP"))
    active = select_blind_exact(activate_selected_blind_progression(end))
    assert len(active.public.hand) == 8 and len(active.draw_pile) == 45
    assert sum(c.is_stone for c in active.public.hand + active.draw_pile) == 1


@pytest.mark.parametrize("reason", ["cash", "unknown", "unknown_order", "missing_order", "missing_illusion"])
def test_playing_card_purchase_fails_closed(reason):
    run = _stone_shop()
    if reason == "cash":
        run.public.money = 0
    elif reason == "unknown":
        run.playing_cards_bought = None
        run = HeadlessRunState.restore(run.serialize())
    elif reason == "unknown_order":
        run.public.shop_playing_cards[0] = replace(run.public.shop_playing_cards[0], created_after=None)
    elif reason == "missing_order":
        run.draw_pile.clear()
    else:
        run.public.vouchers.remove("v_illusion")
    assert BUY not in ShopTransitionEngine().legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        ShopTransitionEngine().step(run, BUY)


def test_coupon_card_is_free_and_edition_survives_purchase():
    run = _stone_shop()
    run.public.money = 0
    run.public.shop_playing_cards = [
        GeneratedShopPlayingCardItem("A", "Diamonds", "Bonus", "Foil", 0, 3, created_after=52)
    ]
    bought = ShopTransitionEngine().step(run, BUY)
    assert bought.public.money == 0
    assert (bought.draw_pile[0].enhancement, bought.draw_pile[0].edition) == ("Bonus", "Foil")


@pytest.mark.parametrize("reverse", [True, False])
def test_offer_creation_order_survives_reverse_purchase_and_restore(reverse):
    run = _shop()
    state = run.public
    state.shop_jokers.clear()
    state.shop_consumables.clear()
    state.shop_playing_cards = [
        GeneratedShopPlayingCardItem("A", "Hearts", None, None, 1, created_after=52),
        GeneratedShopPlayingCardItem("2", "Clubs", None, None, 1, created_after=52),
    ]
    engine = ShopTransitionEngine()
    first = engine.step(run, EnvAction.from_alias("BUY_CARD", {"slot": int(reverse)}))
    second = engine.step(HeadlessRunState.restore(first.serialize()), BUY)
    assert [c.rank for c in second.require_playing_card_order()[-2:]] == ["A", "2"]
    assert [c.rank for c in second.draw_pile[:2]] == (["A", "2"] if reverse else ["2", "A"])


def test_custom_seed_purchase_leaves_career_unchanged_and_trace_public():
    from games.balatro.env.ppo_strategic_shop_trace import _shop_dict

    run = _stone_shop()
    run.profile_unlocks_enabled = False
    engine = ShopTransitionEngine()
    trace = _shop_dict(run, engine.legal_actions(run))
    assert any(a["alias"] == "BUY_CARD" for a in trace["affordable_purchase_actions"])
    offer = trace["visible"]["playing_cards"][0]
    assert offer["enhancement"] == "Stone" and "created_after" not in offer
    assert engine.step(run, BUY).playing_cards_bought == 0


def test_twentieth_shop_card_tracks_career_but_does_not_grant_mid_run_illusion():
    run = _stone_shop()
    run.public.vouchers.remove("v_illusion")
    run.public.shop_playing_cards[0] = replace(run.public.shop_playing_cards[0], enhancement=None)
    run.playing_cards_bought = 19
    bought = ShopTransitionEngine().step(run, BUY)
    record = next(r for r in bought.public.voucher_generation_pool if r["key"] == "v_illusion")
    assert not record["unlocked"] and not record["eligible"]
    assert HeadlessRunState.restore(bought.serialize()).playing_cards_bought == 20
