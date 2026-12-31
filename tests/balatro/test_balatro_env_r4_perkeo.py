"""Perkeo from a seeded Ethereal pack through shop exit and later card use."""

from dataclasses import replace

import pytest

from games.balatro.env.action_encoding import action_from_index, action_index, legal_action_mask
from games.balatro.env.actions import EnvAction
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition
from games.balatro.env.shop_pricing import held_consumable_sell_cost
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine


END = EnvAction.from_alias("END_SHOP")


def _shop(*centers):
    run = pristine_red_white_reset("ETH-55")
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.draw_pile = list(run.require_playing_card_order())
    run.tags.append("tag_ethereal")
    offer = open_pending_tag_pack_exact(run)
    result = PackTransitionEngine().step(offer, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1}))
    result.public.phase = "SHOP"
    result.public.shop_active = True
    result.blind_progression_state = replace(result.blind_progression_state, blind_ante=2, small_status="Defeated")
    for center in centers:
        result = generate_forced_held_consumables(result, center)
    return result


def _next_shop(run):
    run = HeadlessRunState.restore(run.serialize())
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.draw_pile = list(run.require_playing_card_order())
    run.blind_progression_state = replace(run.blind_progression_state, big_status="Defeated")
    return run


def _exit(run):
    before = run.serialize()
    engine = ShopTransitionEngine()
    assert END in engine.legal_actions(run)
    result = engine.step(run, END)
    assert run.serialize() == before
    return HeadlessRunState.restore(result.serialize())


def test_full_shop_repeated_exits_copy_distinct_cards_and_release_only_their_slots():
    run = _shop("c_hermit", "c_pluto")
    run.public.consumables[0] = replace(run.public.consumables[0], gift_bonus=2)
    first = _exit(run)
    original, planet, copied = first.public.consumables
    assert first.public.consumable_slots == 3
    assert copied is not original and original.edition is None
    assert (copied.center_key, copied.edition, copied.price) == ("c_hermit", "Negative", 8)
    assert held_consumable_sell_cost(copied) == 6
    assert first.rng.nodes["perkeo"] == 0.5372868309781
    second = _exit(_next_shop(first))
    assert second.public.consumable_slots == len(second.public.consumables) == 4
    fourth = second.public.consumables[3]
    assert (fourth.center_key, fourth.edition, fourth.price) == ("c_pluto", "Negative", 8)
    assert fourth is not second.public.consumables[1]
    second.public.phase = "SHOP"
    second.public.shop_active = True
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 3})
    engine = ShopTransitionEngine()
    mask = legal_action_mask(engine.legal_actions(second))
    assert mask.values[action_index(action)]
    used = engine.step(second, action_from_index(action_index(action)))
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.public.consumable_slots == len(restored.public.consumables) == 3
    assert restored.public.hand_levels["HIGH_CARD"] == 2
    assert restored.public.consumables[1].center_key == "c_pluto"


def test_perkeo_empty_or_debuffed_does_not_advance_rng():
    empty = _shop()
    assert _exit(empty).rng_snapshot() == empty.rng_snapshot()
    muted = _shop("c_hermit")
    muted.public.jokers[0].debuffed = True
    assert _exit(muted).rng_snapshot() == muted.rng_snapshot()


def test_perkeo_blueprint_rolls_sequentially_and_does_not_double_negative_surcharge():
    run = _shop("c_hermit")
    blueprint = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_blueprint", 3, 10, None, 10, True)
    )
    run.public.jokers.insert(0, blueprint)
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    expected = run.copy()
    for size in (1, 2):
        expected.rng.pseudorandom_element_index(size, "perkeo")
    result = _exit(run)
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert [c.price for c in result.public.consumables] == [3, 8, 8]
    assert result.public.consumable_slots == 4


def test_perkeo_sale_stops_future_triggers_without_destroying_existing_copies():
    run = _next_shop(_exit(_shop("c_hermit")))
    sale = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    sold = ShopTransitionEngine().step(run, sale)
    assert sold.public.money == run.public.money + 10
    assert not sold.public.jokers
    after = _exit(sold)
    assert after.public.consumables == run.public.consumables
    assert after.public.consumable_slots == 3
    assert after.rng_snapshot() == sold.rng_snapshot()


def test_corrupt_negative_copy_cannot_restore():
    saved = _exit(_shop("c_hermit")).serialize()
    saved["public"]["consumable_slots"] -= 1
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(saved)


def test_perkeo_visible_negative_edition_and_price_follow_the_physical_slot():
    from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA
    from games.balatro.env.state import EnvStateFrame, RunStatus, TurnOwner

    run = _exit(_shop("c_hermit", "c_pluto"))
    frame = EnvStateFrame(run.public, RunStatus.RUNNING, TurnOwner.TACTICAL_POLICY)
    observed = dict(zip(PUBLIC_OBSERVATION_SCHEMA.feature_names, frame.encoded_observation().values))
    assert observed["consumables.0.negative"] == 0
    assert observed["consumables.2.negative"] == 1
    assert observed["consumables.2.price"] == 8 and observed["consumables.2.sell_cost"] == 4
    assert observed["consumables.2.center"] == observed["consumables.0.center"]
    assert observed["consumables.3.present"] == observed["consumables.3.negative"] == 0
    saved = run.serialize()
    saved["public"]["consumables"][2]["fields"]["price"] = 3
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(saved)


def test_perkeo_cannot_copy_without_authoritative_capacity_or_pricing():
    run = _shop("c_pluto")
    run.public.consumable_slots += 1
    before = run.rng_snapshot()
    assert END not in ShopTransitionEngine().legal_actions(run)
    run.public.consumable_slots -= 1
    run.public.shop_inflation_observed = False
    assert END not in ShopTransitionEngine().legal_actions(run)
    assert run.rng_snapshot() == before


def test_perkeo_survives_round_end_without_copying_until_shop_exit():
    from games.balatro.env.round_end import _unsupported_round_end_jokers, apply_round_end_effects

    run = _shop("c_pluto")
    assert not _unsupported_round_end_jokers(run.public.jokers)
    ended = apply_round_end_effects(run)
    assert len(ended.public.consumables) == 1 and ended.rng_snapshot() == run.rng_snapshot()


def test_shop_exit_with_perkeo_can_start_next_blind_without_copying_again():
    from games.balatro.env.blind_start import start_supported_nonboss_blind

    exited = _exit(_shop("c_hermit"))
    started = start_supported_nonboss_blind(exited)
    assert started.public.phase == "SELECTING_HAND"
    assert started.public.consumables == exited.public.consumables
    assert started.rng.nodes["perkeo"] == exited.rng.nodes["perkeo"]



@pytest.mark.parametrize("index", [0, 2])
def test_sale_releases_only_sold_slot_and_restores_center_after_last_copy(index):
    from games.balatro.env.shop_consumable_generation_state import eligible_consumable_records_from_state

    def tarots(run):
        return {record["key"] for record in eligible_consumable_records_from_state(run, "Tarot")}

    run = _shop("c_hermit", "c_pluto")
    run.public.consumables[0] = replace(run.public.consumables[0], gift_bonus=2)
    shop = _next_shop(_exit(run))
    before = shop.serialize()
    engine = ShopTransitionEngine()
    sale = EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": index})
    assert legal_action_mask(engine.legal_actions(shop)).values[5916 + index]
    sold = HeadlessRunState.restore(engine.step(shop, sale).serialize())
    assert shop.serialize() == before
    assert sold.public.money == shop.public.money + (3 if index == 0 else 6)
    assert sold.public.consumable_slots == (3 if index == 0 else 2)
    assert "c_hermit" not in tarots(sold)
    assert sold.public.last_tarot_planet == shop.public.last_tarot_planet
    assert sold.consumable_usage_counts == shop.consumable_usage_counts
    assert sold.rng_snapshot() == shop.rng_snapshot()
    last = engine.step(sold, action_from_index(5916 + (1 if index == 0 else 0)))
    assert last.public.money == shop.public.money + 9
    assert last.public.consumable_slots == 2 and "c_hermit" in tarots(last)
    assert [card.center_key for card in last.public.consumables] == ["c_pluto"]



def test_symbolic_sale_targets_the_physical_index_of_the_negative_copy():
    from games.balatro.env.state import EnvStateFrame
    from games.balatro.env.symbolic_baseline import DeterministicSymbolicHeadlessBaseline

    shop = _next_shop(_exit(_shop("c_hermit")))
    actions = tuple(EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": i}) for i in (0, 1))
    baseline = DeterministicSymbolicHeadlessBaseline(
        lambda state, choices: next(choice for choice in choices if choice.target == 1)
    )
    assert baseline.select(EnvStateFrame(shop.public), actions).action == actions[1]
