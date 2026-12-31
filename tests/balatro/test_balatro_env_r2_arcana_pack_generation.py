import pytest

from games.balatro.env.arcana_pack_generation import generate_arcana_pack, generate_mega_arcana_pack
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.transition import HeadlessTransitionError


def _held_target_fields(frame):
    values = frame.encoded_observation().values
    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    return tuple(
        values[names.index(f"pack.held_arcana_selection.{field}")]
        for field in ("slot", "count", "first", "second")
    )


@pytest.mark.parametrize(("omen_globe", "centers", "streams"), [
    (False, ("c_lovers", "c_moon", "c_magician", "c_soul", "c_heirophant"),
     {"Tarotar12", "soul_Tarot2"}),
    (True, ("c_lovers", "c_ankh", "c_moon", "c_magician", "c_soul"),
     {"Spectralar22", "Tarotar12", "omen_globe", "soul_Spectral2", "soul_Tarot2"}),
])
def test_mega_arcana_order_and_soul_with_and_without_omen_globe(omen_globe, centers, streams):
    run = pristine_red_white_reset(25)
    run.public.ante = 2
    if omen_globe:
        run.public.vouchers = ["v_omen_globe"]
    before = run.rng_snapshot()

    result = generate_mega_arcana_pack(run)

    assert result.centers == centers
    assert set(result.run.rng.nodes) - set(run.rng.nodes) == streams
    assert run.rng_snapshot() == before
    assert not result.run.pack_choices and not result.run.public.consumables


def test_mega_arcana_suppresses_held_tarot_and_retries_unavailable_position():
    run = pristine_red_white_reset(1)
    run.public.ante = 2
    run.public.consumables = [GeneratedShopConsumableItem("Tarot", "c_lovers", 3, 3)]

    result = generate_mega_arcana_pack(run)

    assert result.centers == ("c_judgement", "c_world", "c_star", "c_tower", "c_devil")
    assert "Tarotar12_resample2" in result.run.rng.nodes
    assert result.run.public.consumables == run.public.consumables
    assert result.run.public.consumable_generation_pools == run.public.consumable_generation_pools


def test_omen_globe_requires_spectral_authority_before_drawing():
    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.vouchers = ["v_omen_globe"]
    del run.generation_discovery["c_ankh"]
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="Spectral authority"):
        generate_mega_arcana_pack(run)
    assert run.rng_snapshot() == before


def test_normal_arcana_stops_after_three_offers():
    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.vouchers = ["v_omen_globe"]
    before = run.rng_snapshot()

    for invalid_size in (True, 2, 4, 6):
        with pytest.raises(HeadlessTransitionError, match="exact offer count"):
            generate_arcana_pack(run, pack_size=invalid_size)

    result = generate_arcana_pack(run, pack_size=3)
    mega = generate_mega_arcana_pack(run)
    assert result.centers == ("c_lovers", "c_ankh", "c_moon")
    assert result.run.rng.nodes["omen_globe"] != mega.run.rng.nodes["omen_globe"]
    assert not result.run.pack_choices
    assert run.rng_snapshot() == before


def test_paid_mega_arcana_restores_three_targets_then_applies_two_in_shifted_slot():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.shop_booster_generation import (
        VANILLA_BOOSTER_CENTERS, materialize_normal_shop_booster,
    )

    env = make_ppo_training_environment(0)
    env.reset(seed="B2189F31")
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = env._backend.run
    center = next(c for c in VANILLA_BOOSTER_CENTERS if c.center_key == "p_arcana_mega_1")
    shop.public.shop_boosters.pop()
    shop.public.shop_boosters.append(materialize_normal_shop_booster(shop, center, booster_position=2))
    env.step(EnvAction.from_alias("OPEN_PACK", {"slot": 1}))
    assert env.frame.pack_choices == ("c_sun", "c_chariot", "c_lovers", "c_empress", "c_world")
    run = env._backend.run
    creation = {id(c): i for i, c in enumerate(run.require_playing_card_order())}
    targeted = [creation[id(c)] for c in run.public.hand[:3]]
    original = [c.suit for c in run.require_playing_card_order()]
    choose = "CHOOSE_PACK_OPTION"
    env.step(EnvAction.from_alias(choose, {"option_index": 0, "begin_three_targets": 1}))
    for target in (0, 1, 2):
        payload = env.serialize()
        env.restore(payload)
        assert env.serialize() == payload and env.frame.pack_choices_remaining == 2
        env.step(EnvAction.from_alias(choose, {"select_three_target": target}))
    assert env.frame.pack_choices[2] == "c_empress" and env.frame.pack_choices_remaining == 1
    assert [card.suit for card in env._backend.run.require_playing_card_order()] == [
        "Hearts" if i in targeted else suit for i, suit in enumerate(original)
    ]
    env.step(EnvAction.from_alias(choose, {"option_index": 2, "target_index": 0, "second_target_index": 1}))
    env.restore(env.serialize())
    assert env.frame.state.phase == "SHOP"
    assert sum(c.enhancement == "Mult" for c in env._backend.run.draw_pile) == 2
    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert len(env._backend.run.require_playing_card_order()) == 52


@pytest.mark.parametrize(("variant", "cost", "count", "picks", "coupon"), [
    ("normal", 4, 3, 1, False), ("jumbo", 6, 5, 1, False),
    ("mega", 8, 5, 2, False), ("normal", 4, 3, 1, True),
])
def test_paid_arcana_opens_and_returns_to_the_same_shop(variant, cost, count, picks, coupon):
    from dataclasses import replace

    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.ppo_contract import PPORolloutBoundary
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem

    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = environment._backend.run
    center = f"p_arcana_{variant}_1"
    label = "Arcana Pack" if variant == "normal" else f"{variant.title()} Arcana Pack"
    price = 0 if coupon else cost
    offer = GeneratedShopBoosterItem(
        center, "Arcana", label, cost, price, count, picks, 1, shop.generated_center_discovered(center),
        coupon_original_price=cost if coupon else None,
    )
    opening = EnvAction.from_alias("OPEN_PACK", {"slot": 0})
    shop.public.shop_boosters[0] = replace(offer, pack_size=4)
    assert opening not in environment.legal_actions()
    shop.public.shop_boosters[0] = replace(offer, choices=float(picks))
    assert opening not in environment.legal_actions()
    if coupon:
        shop.public.shop_boosters[0] = replace(offer, coupon_original_price=cost + 1)
        assert opening not in environment.legal_actions()
    shop.public.shop_boosters[0] = offer
    untouched_offers = shop.public.shop_boosters[1:]
    expected_hand = {(card.rank, card.suit) for card in shop.draw_pile[-shop.public.hand_size:]}
    assert opening in environment.legal_actions()

    environment.step(opening)
    opened = environment._backend.run
    assert opened.public.phase == "TAROT_PACK" and not opened.public.shop_active
    assert opened.pack_return_phase == "SHOP"
    assert PPORolloutBoundary.from_frame(environment.frame).blind_requirement is None
    assert opened.public.money == shop.public.money - price
    assert opened.public.shop_boosters == untouched_offers
    assert (len(opened.pack_choices), opened.pack_choices_remaining) == (count, picks)
    assert {(card.rank, card.suit) for card in opened.public.hand} == expected_hand
    snapshot = environment.serialize()
    restored = make_ppo_training_environment(0)
    restored.restore(snapshot)
    assert restored.serialize() == snapshot
    assert restored.frame.encoded_observation() == environment.frame.encoded_observation()

    if variant != "jumbo":
        pick = next(action for action in environment.legal_actions() if action.alias == "CHOOSE_PACK_OPTION")
        assert pick in restored.legal_actions()
        for current in (environment, restored):
            current.step(pick)
            if picks == 2:
                assert current.frame.state.phase == "TAROT_PACK"
                assert current.frame.pack_choices_remaining == 1

    for current in (environment, restored):
        before_skip = current._backend.run.rng_snapshot()
        if current.frame.state.phase == "TAROT_PACK":
            current.step(EnvAction.from_alias("SKIP_PACK"))
        run = current._backend.run
        assert run.public.phase == "SHOP" and run.public.shop_active and not run.public.hand
        assert len(run.draw_pile) == 52
        assert run.public.shop_boosters == untouched_offers
        assert run.rng_snapshot() == before_skip
    assert environment.serialize() == restored.serialize()


@pytest.mark.parametrize("center", ["c_hermit", "c_temperance"])
def test_paid_arcana_allows_held_economy_tarot_without_spending_a_pick(center):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem

    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    environment._backend.run.public.money = 40
    if center == "c_temperance":
        shop = environment._backend.run
        shop.public.shop_jokers[0] = GeneratedShopJokerItem(
            "j_joker", 1, 2, None, 2, shop.generated_center_discovered("j_joker"),
        )
        environment.step(EnvAction.from_alias("BUY_JOKER", {"slot": 0}))
    shop = generate_forced_held_consumables(environment._backend.run, center)
    environment._backend._run = shop
    pack = "p_arcana_mega_1"
    shop.public.shop_boosters[0] = GeneratedShopBoosterItem(
        pack, "Arcana", "Mega Arcana Pack", 8, 8, 5, 2, 1, shop.generated_center_discovered(pack),
    )
    environment.step(EnvAction.from_alias("OPEN_PACK", {"slot": 0}))
    opened = environment._backend.run
    gain = 20 if center == "c_hermit" else sum(joker.sell_cost for joker in opened.public.jokers)
    assert gain > 0
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    assert action in environment.legal_actions()
    engine = PackTransitionEngine()
    begin = next(action for action in environment.legal_actions() if "begin_three_targets" in action.payload())
    staged = engine.step(opened, begin)
    assert action not in engine.legal_actions(staged)
    with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
        engine.step(staged, action)
    assert len(staged.public.consumables) == 1

    snapshot = environment.serialize()
    replay = make_ppo_training_environment(0)
    replay.restore(snapshot)
    for current in (environment, replay):
        current.step(action)
        result = current._backend.run
        assert result.public.phase == "TAROT_PACK"
        assert result.public.money == opened.public.money + gain
        assert result.pack_choices == opened.pack_choices
        assert result.pack_choices_remaining == opened.pack_choices_remaining == 2
        assert result.public.hand == opened.public.hand
        assert result.rng_snapshot() == opened.rng_snapshot()
        assert result.consumable_usage_counts == {center: 1}
        assert not result.public.consumables and action not in current.legal_actions()
        current.step(EnvAction.from_alias("SKIP_PACK"))
        assert current._backend.run.public.phase == "SHOP"
    assert environment.serialize() == replay.serialize()


@pytest.mark.parametrize("center,seed", [
    ("c_fool", 6), ("c_emperor", 6), ("c_high_priestess", 6),
    ("c_judgement", 6), ("c_wheel_of_fortune", 3),
])
def test_open_arcana_keeps_offers_when_held_tarot_generates_or_edits_cards(center, seed):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.shop_consumable_generation_state import (
        generate_forced_held_consumables,
        generate_held_tarot,
    )
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(run, center)
    if center == "c_fool":
        run.public.last_tarot_planet = "c_hermit"
    if center == "c_wheel_of_fortune":
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True)
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    run.draw_pile = list(run.require_playing_card_order())
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices_remaining = 2
    run.pack_choices = ["c_lovers", "c_moon", "c_magician", "c_tower", "c_devil"]
    if center == "c_emperor":
        unblocked = generate_held_tarot(run, key_append="emp").public.consumables[-1].center_key
        if unblocked not in run.pack_choices:
            run.pack_choices[0] = unblocked
    if center in {"c_fool", "c_emperor", "c_high_priestess"}:
        run = generate_forced_held_consumables(run, "c_world")
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = PackTransitionEngine()
    before = run.rng_snapshot()
    assert action in engine.legal_actions(run)
    assert run.rng_snapshot() == before

    result = engine.step(run, action)
    assert result.pack_choices == run.pack_choices
    assert result.pack_choices_remaining == 2
    assert result.public.hand == run.public.hand
    assert result.public.money == run.public.money
    assert result.consumable_usage_counts == {center: 1}
    if center == "c_fool":
        assert [item.center_key for item in result.public.consumables] == ["c_world", "c_hermit"]
        assert result.rng_snapshot() == before
    elif center == "c_emperor":
        retained, generated = result.public.consumables
        assert retained.center_key == "c_world"
        assert generated.card_type == "Tarot" and generated.center_key not in run.pack_choices
        assert unblocked in run.pack_choices
        assert any(key.startswith("Tarotemp") and "_resample" in key for key in result.rng.nodes)
    elif center == "c_high_priestess":
        retained, generated = result.public.consumables
        assert retained.center_key == "c_world"
        assert generated.category == "PLANET"
        assert result.rng_snapshot() != before
    elif center == "c_judgement":
        assert [joker.center for joker in result.public.jokers] == ["j_drunkard"]
        assert result.rng_snapshot() != before
    else:
        (joker,) = result.public.jokers
        assert (joker.edition, joker.cost, joker.sell_cost) == ("Foil", 4, 2)
        assert result.rng_snapshot() != before


def test_paid_arcana_exposes_exact_single_targets_for_held_tarot():
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = generate_forced_held_consumables(environment._backend.run, "c_lovers")
    shop = generate_forced_held_consumables(shop, "c_strength")
    environment._backend._run = shop
    pack = "p_arcana_normal_1"
    shop.public.shop_boosters[0] = GeneratedShopBoosterItem(
        pack, "Arcana", "Arcana Pack", 4, 4, 3, 1, 1, shop.generated_center_discovered(pack),
    )
    environment.step(EnvAction.from_alias("OPEN_PACK", {"slot": 0}))
    opened = environment._backend.run
    target = opened.public.hand[0]
    identity = (target.rank, target.suit)
    position = next(i for i, card in enumerate(opened.require_playing_card_order()) if card is target)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 0})
    strength = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 1, "target_index": 0})
    mask = legal_action_mask(environment.legal_actions())
    assert mask.values[action_index(action)]
    assert mask.values[action_index(strength)]

    snapshot = environment.serialize()
    replay = make_ppo_training_environment(0)
    replay.restore(snapshot)
    for current in (environment, replay):
        current.step(action)
        result = current._backend.run
        assert result.public.hand[0].enhancement == "Wild"
        assert result.pack_choices == opened.pack_choices and result.pack_choices_remaining == 1
        assert [item.center_key for item in result.public.consumables] == ["c_strength"]
        assert result.consumable_usage_counts == {"c_lovers": 1}
        assert action in current.legal_actions()
        assert result.rng_snapshot() == opened.rng_snapshot()
        current.step(action)
        converted = current._backend.run
        ranks = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
        new_identity = (ranks[(ranks.index(identity[0]) + 1) % len(ranks)], identity[1])
        assert converted.original_card_changes == ((identity, new_identity),)
        assert converted.pack_choices_remaining == 1
        current.step(EnvAction.from_alias("SKIP_PACK"))
        retained = current._backend.run.require_playing_card_order()[position]
        assert (retained.rank, retained.suit) == new_identity
        assert retained.enhancement == "Wild"
    assert environment.serialize() == replay.serialize()


@pytest.mark.parametrize("center,count,copy_targets", [("c_empress", 2, False), ("c_sun", 3, True), ("c_sun", 3, False)])
def test_paid_arcana_restores_staged_held_multi_target_selection(center, count, copy_targets):
    from copy import deepcopy
    from dataclasses import replace

    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = generate_forced_held_consumables(environment._backend.run, center)
    environment._backend._run = shop
    pack = "p_arcana_normal_1"
    shop.public.shop_boosters[0] = GeneratedShopBoosterItem(
        pack, "Arcana", "Arcana Pack", 4, 4, 3, 1, 1, shop.generated_center_discovered(pack),
    )
    if copy_targets:
        sources = [card for card in shop.require_playing_card_order() if card.suit == "Clubs"][:3]
        for source in sources:
            copied = replace(source)
            if shop.playing_card_order is not shop.public.owned_deck:
                shop.playing_card_order.append(copied)
            shop.public.owned_deck.append(copied)
            shop.public.deck.append(copied)
            shop.draw_pile.append(copied)
    environment.step(EnvAction.from_alias("OPEN_PACK", {"slot": 0}))
    opened = environment._backend.run
    if copy_targets:
        copies = {id(card) for card in opened.require_playing_card_order()[-3:]}
        targets = tuple(index for index, card in enumerate(opened.public.hand) if id(card) in copies)
        assert len(targets) == 3
        assert all(opened.public.hand[index].suit == "Clubs" for index in targets)
    elif center == "c_sun":
        targets = tuple(i for i, card in enumerate(opened.public.hand) if card.suit != "Hearts")[:3]
        assert len(targets) == 3
    else:
        targets = (0, 1)
    begin = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "begin_held_targets": count})
    assert legal_action_mask(environment.legal_actions()).values[action_index(begin)]
    environment.step(begin)

    for step, target in enumerate(targets):
        snapshot = environment.serialize()
        if step == 0:
            tampered = deepcopy(snapshot)
            tampered["run"]["private"]["held_arcana_target_selection"] = {"$tuple": [2, count]}
            with pytest.raises(HeadlessTransitionError, match="held Arcana target selection has no exact completion"):
                make_ppo_training_environment(0).restore(tampered)
        replay = make_ppo_training_environment(0)
        replay.restore(snapshot)
        staged = replay._backend.run
        assert staged.held_arcana_target_selection == (0, count, *targets[:step])
        assert staged.pack_choices == opened.pack_choices and staged.pack_choices_remaining == 1
        assert staged.public.consumables == opened.public.consumables
        assert not staged.consumable_usage_counts
        assert staged.rng_snapshot() == opened.rng_snapshot()
        assert _held_target_fields(replay.frame) == (
            (1.0, float(count))
            + tuple(float(index + 1) for index in targets[:step])
            + (0.0,) * (2 - step)
        )
        assert all("select_held_target" in action.payload() for action in replay.legal_actions())
        highlight = EnvAction.from_alias("USE_CONSUMABLE", {"select_held_target": target})
        assert legal_action_mask(replay.legal_actions()).values[action_index(highlight)]
        environment.step(highlight)
        replay.step(highlight)
        assert environment.serialize() == replay.serialize()

    result = environment._backend.run
    assert result.held_arcana_target_selection is None and not result.public.consumables
    assert result.pack_choices == opened.pack_choices and result.pack_choices_remaining == 1
    assert result.consumable_usage_counts == {center: 1}
    assert result.rng_snapshot() == opened.rng_snapshot()
    if center == "c_empress":
        assert [result.public.hand[index].enhancement for index in targets] == ["Mult"] * 2
    else:
        assert [result.public.hand[index].suit for index in targets] == ["Hearts"] * 3
        if copy_targets:
            assert all(card.suit == "Clubs" for card in opened.require_playing_card_order()[-3:])
            assert result.original_card_changes == ()
        else:
            assert result.original_card_changes == tuple(sorted(
                ((opened.public.hand[index].rank, opened.public.hand[index].suit),
                 (opened.public.hand[index].rank, "Hearts"))
                for index in targets
            ))


@pytest.mark.parametrize("held", [False, True])
@pytest.mark.parametrize("glass", [False, True])
def test_paid_arcana_tracks_original_hanged_man_removals_before_returning_to_shop(held, glass):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.shop_booster_generation import GeneratedShopBoosterItem
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    environment = make_ppo_training_environment(0)
    environment.reset(seed="B2189F31")
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = environment._backend.run
    shop.public.money = 20
    if held:
        shop = generate_forced_held_consumables(shop, "c_hanged_man")
        environment._backend._run = shop
    pack = "p_arcana_mega_1"
    shop.public.shop_boosters[0] = GeneratedShopBoosterItem(
        pack, "Arcana", "Mega Arcana Pack", 8, 8, 5, 2, 1, shop.generated_center_discovered(pack),
    )
    environment.step(EnvAction.from_alias("OPEN_PACK", {"slot": 0}))
    opened = environment._backend.run
    if glass:
        opened.public.hand[1].enhancement = "Glass"
    expected_removed = tuple(sorted((card.rank, card.suit) for card in opened.public.hand[:2]))
    if held:
        environment.step(EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "begin_held_targets": 2}))
        for target in (0, 1):
            environment.step(EnvAction.from_alias("USE_CONSUMABLE", {"select_held_target": target}))
    else:
        if "c_hanged_man" not in opened.pack_choices:
            opened.pack_choices[0] = "c_hanged_man"
        option = opened.pack_choices.index("c_hanged_man")
        environment.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {
            "option_index": option, "target_index": 0, "second_target_index": 1,
        }))

    partial = environment._backend.run
    assert partial.pack_choices_remaining == (2 if held else 1)
    assert partial.public.glass_cards_destroyed == int(glass)
    assert partial.removed_original_cards == expected_removed
    assert len(partial.public.hand) == 6
    assert partial.consumable_usage_counts == {"c_hanged_man": 1}
    assert not partial.public.consumables
    assert partial.rng_snapshot() == opened.rng_snapshot()
    if held:
        assert partial.pack_choices == opened.pack_choices
    partial = generate_forced_held_consumables(partial, "c_sun")
    environment._backend._run = partial
    changed_suit = next(i for i, card in enumerate(partial.public.hand) if card.suit != "Hearts")
    origin = partial.public.hand[changed_suit]
    action = EnvAction.from_alias(
        "USE_CONSUMABLE", {"consumable_index": 0, "target_index": changed_suit},
    )
    assert action in environment.legal_actions()
    environment.step(action)
    assert environment._backend.run.original_card_changes == (((origin.rank, origin.suit), (origin.rank, "Hearts")),)
    assert environment._backend.run.removed_original_cards == expected_removed
    assert environment._backend.run.pack_choices_remaining == partial.pack_choices_remaining
    snapshot = environment.serialize()
    environment.restore(snapshot)
    environment.step(EnvAction.from_alias("SKIP_PACK"))
    assert environment._backend.run.public.phase == "SHOP"
    assert len(environment._backend.run.draw_pile) == 50
    environment.step(EnvAction.from_alias("END_SHOP"))
    dealt = start_supported_nonboss_blind(environment._backend.run)
    assert dealt.public.glass_cards_destroyed == int(glass)
    assert dealt.removed_original_cards == expected_removed
    assert len(dealt.require_playing_card_order()) == 50
    assert len(dealt.public.hand) == 8


@pytest.mark.parametrize("variant", [1, 2])
def test_charm_pack_requires_explicit_variant_and_opens_free_mega_arcana(variant):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.tags = ["tag_charm"]
    run.draw_pile = run.require_playing_card_order()
    before = run.rng_snapshot()
    for invalid in (None, True, 0, 3):
        with pytest.raises(HeadlessTransitionError, match="unkeyed RNG authority"):
            open_pending_tag_pack_exact(run, charm_variant=invalid)
    assert run.tags == ["tag_charm"] and run.rng_snapshot() == before

    opened = open_pending_tag_pack_exact(run, charm_variant=variant)
    assert opened.public.phase == "TAROT_PACK" and opened.pack_return_phase == "BLIND_SELECT"
    assert opened.public.money == run.public.money and not opened.tags
    assert opened.generated_center_discovered(f"p_arcana_mega_{variant}") is True
    assert opened.generated_center_discovered(f"p_arcana_mega_{3 - variant}") is False
    assert opened.pack_choices == ["c_lovers", "c_moon", "c_magician", "c_soul", "c_heirophant"]
    assert opened.pack_choices_remaining == 2 and len(opened.public.hand) == 8
    restored = restore_headless_run_state(serialize_headless_run_state(opened))
    closed = PackTransitionEngine().step(restored, EnvAction.from_alias("SKIP_PACK"))
    assert closed.public.phase == "BLIND_SELECT" and len(closed.draw_pile) == 52
    assert closed.rng_snapshot() == opened.rng_snapshot()


def _open_charm_tower(variant, *, held):
    from games.balatro.env.pack import open_pending_tag_pack_exact
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(1)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.tags = ["tag_charm"]
    run.draw_pile = run.require_playing_card_order()
    if held:
        run = generate_forced_held_consumables(run, "c_tower")
    return open_pending_tag_pack_exact(run, charm_variant=variant)


@pytest.mark.parametrize("variant", [1, 2])
@pytest.mark.parametrize("held,replace_stone", [(False, False), (False, True), (True, False)])
def test_charm_tower_preserves_target_and_spends_only_its_source(variant, held, replace_stone):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    opened = _open_charm_tower(variant, held=held)
    engine = PackTransitionEngine()
    ace = opened.public.hand[0]
    assert (ace.rank, ace.suit, ace.enhancement) == ("A", "Spades", None)
    position = next(i for i, card in enumerate(opened.require_playing_card_order()) if card is ace)
    offers = opened.pack_choices.copy()
    assert opened.pack_choices_remaining == 2
    if held:
        assert "c_tower" not in offers
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 0})
    else:
        action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {
            "option_index": offers.index("c_tower"), "target_index": 0,
        })
        offers.remove("c_tower")

    before = serialize_headless_run_state(opened)
    assert action in engine.legal_actions(opened)
    picked = engine.step(opened, action)
    assert serialize_headless_run_state(opened) == before
    restored = restore_headless_run_state(serialize_headless_run_state(picked))
    assert restored.public.phase == "TAROT_PACK"
    assert restored.pack_choices == offers
    assert restored.pack_choices_remaining == (2 if held else 1)
    assert not restored.public.consumables
    assert restored.consumable_usage_counts == {"c_tower": 1}
    assert restored.rng_snapshot() == opened.rng_snapshot()
    stone = restored.public.hand[0]
    assert stone is restored.require_playing_card_order()[position]
    assert stone.is_stone and (stone.rank, stone.suit) == ("A", "Spades")

    if replace_stone:
        finish = EnvAction.from_alias("CHOOSE_PACK_OPTION", {
            "option_index": offers.index("c_lovers"), "target_index": 0,
        })
    else:
        finish = EnvAction.from_alias("SKIP_PACK")
    assert finish in engine.legal_actions(restored)
    closed = engine.step(restored, finish)
    assert closed.public.phase == "BLIND_SELECT"
    assert closed.consumable_usage_counts == ({"c_tower": 1, "c_lovers": 1} if replace_stone else {"c_tower": 1})
    dealt = start_supported_nonboss_blind(closed)
    order = dealt.require_playing_card_order()
    assert len(order) == 52
    assert [(i, card.rank, card.suit, card.enhancement) for i, card in enumerate(order) if card.enhancement] == [
        (position, "A", "Spades", "Wild" if replace_stone else "Stone"),
    ]


@pytest.mark.parametrize("variant", [1, 2])
@pytest.mark.parametrize("held", [False, True])
def test_charm_tower_policy_mask_and_hidden_stone_after_restore(variant, held):
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ppo_campaign import make_ppo_training_environment
    from games.balatro.env.serialization import serialize_headless_run_state

    opened = _open_charm_tower(variant, held=held)
    env = make_ppo_training_environment(0)
    env.reset(seed=1)
    env.restore(dict(env.serialize(), run=serialize_headless_run_state(opened)))
    assert env.frame.pack_choices == tuple(opened.pack_choices)
    if held:
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 0})
    else:
        assert env.frame.pack_choices[3:] == ("c_tower", "c_devil")
        action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 3, "target_index": 0})
    slot = action_index(action)
    assert legal_action_mask(env.legal_actions()).values[slot]
    observed, *_ = env.step(action)
    replay = make_ppo_training_environment(0)
    restored, _ = replay.restore(env.serialize())
    assert replay.frame.encoded_observation() == env.frame.encoded_observation()
    for observation in (observed, restored):
        stone = observation.hand[0]
        assert stone.is_stone and (stone.rank, stone.suit) == ("?", "?")
    assert replay.frame.pack_choices_remaining == (2 if held else 1)
    mask = legal_action_mask(replay.legal_actions())
    if held:
        assert not mask.values[slot]
        assert replay.frame.pack_choices == tuple(opened.pack_choices)
        return

    # The slot now selects Devil. Reusing it must not replay Tower.
    assert mask.values[slot] and replay.frame.pack_choices[3:] == ("c_devil",)
    replay.step(action)
    closed = replay._backend.run
    assert closed.public.phase == "BLIND_SELECT"
    assert closed.consumable_usage_counts == {"c_tower": 1, "c_devil": 1}
    assert [(c.rank, c.suit, c.enhancement) for c in closed.require_playing_card_order() if c.enhancement] == [
        ("A", "Spades", "Gold"),
    ]


def test_charm_arcana_preserves_original_identity_through_conversion_and_destruction():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.tags = ["tag_charm"]
    run.draw_pile = run.require_playing_card_order()
    run = generate_forced_held_consumables(run, "c_hanged_man")
    opened = open_pending_tag_pack_exact(run, charm_variant=2)
    engine = PackTransitionEngine()
    target = next(i for i, card in enumerate(opened.public.hand) if card.suit != "Clubs")
    card = opened.public.hand[target]
    original = (card.rank, card.suit)
    current = (card.rank, "Clubs")
    converted = engine.step(opened, EnvAction.from_alias("CHOOSE_PACK_OPTION", {
        "option_index": opened.pack_choices.index("c_moon"), "target_index": target,
    }))
    assert converted.original_card_changes == ((original, current),)
    assert converted.pack_choices_remaining == 1
    restored = restore_headless_run_state(serialize_headless_run_state(converted))
    removed = engine.step(restored, EnvAction.from_alias("USE_CONSUMABLE", {
        "consumable_index": 0, "target_index": target,
    }))
    assert removed.removed_original_cards == (original,)
    assert not removed.original_card_changes
    assert removed.pack_choices_remaining == 1
    assert removed.rng_snapshot() == opened.rng_snapshot()
    assert sum((card.rank, card.suit) == current for card in removed.require_playing_card_order()) == 1
    closed = engine.step(removed, EnvAction.from_alias("SKIP_PACK"))
    dealt = start_supported_nonboss_blind(closed)
    assert dealt.removed_original_cards == (original,)
    assert len(dealt.require_playing_card_order()) == 51
    assert len(dealt.public.hand) == 8


@pytest.mark.parametrize("tag,phase", [
    ("tag_ethereal", "SPECTRAL_PACK"), ("tag_standard", "STANDARD_PACK"), ("tag_buffoon", "BUFFOON_PACK"),
])
@pytest.mark.parametrize("center,expected_money", [("c_hermit", 50), ("c_temperance", 31)])
def test_held_economy_tarot_preserves_non_arcana_pack_offers_and_picks(tag, phase, center, expected_money):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.money = 30
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.tags = [tag]
    run.draw_pile = run.require_playing_card_order()
    run = generate_forced_held_consumables(run, center)
    if center == "c_temperance":
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True),
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
        assert joker.sell_cost == 1
    opened = open_pending_tag_pack_exact(run)
    assert opened.public.phase == phase
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = PackTransitionEngine()
    before = serialize_headless_run_state(opened)
    assert action in engine.legal_actions(opened)
    consumed = engine.step(restore_headless_run_state(before), action)
    assert consumed.public.money == expected_money
    assert consumed.public.phase == phase
    assert consumed.pack_choices == opened.pack_choices
    assert consumed.pack_choices_remaining == opened.pack_choices_remaining
    assert consumed.public.hand == opened.public.hand
    assert consumed.rng_snapshot() == opened.rng_snapshot()
    assert consumed.consumable_usage_counts == {center: 1}
    assert not consumed.public.consumables and action not in engine.legal_actions(consumed)
    closed = engine.step(consumed, EnvAction.from_alias("SKIP_PACK"))
    assert closed.public.phase == "BLIND_SELECT" and closed.public.money == expected_money
    assert serialize_headless_run_state(opened) == before


@pytest.mark.parametrize("center,tag,seed,held_centers,joker_centers", [
    ("c_fool", "tag_standard", 6, ["c_hermit"], []),
    ("c_emperor", "tag_ethereal", 6, ["c_magician", "c_fool"], []),
    ("c_high_priestess", "tag_ethereal", 6, ["c_saturn", "c_earth"], []),
    ("c_wheel_of_fortune", "tag_standard", 3, [], ["j_joker"]),
    ("c_judgement", "tag_buffoon", 2, [], ["j_joker"]),
])
def test_held_tarot_generation_during_other_packs_preserves_offers(center, tag, seed, held_centers, joker_centers):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.tags = [tag]
    run.draw_pile = run.require_playing_card_order()
    run = generate_forced_held_consumables(run, center)
    if center == "c_fool":
        run.public.last_tarot_planet = "c_hermit"
    elif center == "c_wheel_of_fortune":
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True),
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    opened = open_pending_tag_pack_exact(run)
    engine = PackTransitionEngine()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    before = opened.rng_snapshot()
    assert action in engine.legal_actions(opened)
    assert opened.rng_snapshot() == before
    result = engine.step(opened, action)
    assert result.pack_choices == opened.pack_choices
    assert result.pack_choices_remaining == opened.pack_choices_remaining
    assert result.public.hand == opened.public.hand
    assert result.public.money == opened.public.money
    assert result.consumable_usage_counts == {center: 1}
    assert [item.center_key for item in result.public.consumables] == held_centers
    assert [joker.center for joker in result.public.jokers] == joker_centers
    assert (result.rng_snapshot() == before) is (center == "c_fool")
    if center == "c_wheel_of_fortune":
        (joker,) = result.public.jokers
        assert (joker.edition, joker.cost) == ("Foil", 4)
    elif center == "c_judgement":
        assert joker_centers[0] not in {offer.center_key for offer in result.pack_choices}
    closed = engine.step(result, EnvAction.from_alias("SKIP_PACK"))
    assert closed.public.phase == "BLIND_SELECT"
    assert not closed.pack_choices


@pytest.mark.parametrize("center,count,expected", [
    ("c_lovers", 1, "Wild"),
    ("c_chariot", 1, "Steel"),
    ("c_justice", 1, "Glass"),
    ("c_devil", 1, "Gold"),
    ("c_tower", 1, "Stone"),
    ("c_empress", 2, "Mult"),
    ("c_magician", 2, "Lucky"),
    ("c_heirophant", 2, "Bonus"),
    ("c_sun", 3, "Hearts"),
    ("c_moon", 3, "Clubs"),
    ("c_star", 3, "Diamonds"),
    ("c_world", 3, "Spades"),
    ("c_strength", 2, ("2", "A")),
    ("c_death", 2, ("K", "K")),
    ("c_hanged_man", 2, None),
])
def test_held_targeted_tarot_uses_ethereal_temporary_hand_without_spending_pack_pick(center, count, expected):
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.state import EnvStateFrame

    run = pristine_red_white_reset(6)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.tags = ["tag_ethereal"]
    run.draw_pile = run.require_playing_card_order()
    run = generate_forced_held_consumables(run, center)
    opened = open_pending_tag_pack_exact(run)
    engine = PackTransitionEngine()
    order = opened.require_playing_card_order()
    positions = [next(i for i, card in enumerate(order) if card is target) for target in opened.public.hand[:count]]
    expected_order = [(card.rank, card.suit, card.enhancement) for card in order]
    targets = tuple(range(count))
    if count == 1:
        result = engine.step(opened, EnvAction.from_alias("USE_CONSUMABLE", {
            "consumable_index": 0, "target_index": 0,
        }))
    else:
        begin = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "begin_held_targets": count})
        assert legal_action_mask(engine.legal_actions(opened)).values[action_index(begin)]
        result = engine.step(opened, begin)
        for i, target in enumerate(targets):
            result = restore_headless_run_state(serialize_headless_run_state(result))
            frame = EnvStateFrame(
                result.public, pack_choices=tuple(result.pack_choices), pack_choices_remaining=1,
                held_arcana_target_selection=result.held_arcana_target_selection,
            )
            assert _held_target_fields(frame) == (
                (1.0, float(count)) + tuple(float(index + 1) for index in targets[:i]) + (0.0,) * (2 - i)
            )
            assert result.public.consumables and not result.consumable_usage_counts
            highlight = EnvAction.from_alias("USE_CONSUMABLE", {"select_held_target": target})
            assert legal_action_mask(engine.legal_actions(result)).values[action_index(highlight)]
            result = engine.step(result, highlight)
    assert result.pack_choices == opened.pack_choices
    assert result.pack_choices_remaining == opened.pack_choices_remaining == 1
    assert result.rng_snapshot() == opened.rng_snapshot()
    assert result.consumable_usage_counts == {center: 1} and not result.public.consumables
    assert result.held_arcana_target_selection is None
    if center == "c_hanged_man":
        assert result.removed_original_cards == tuple(sorted(
            (card.rank, card.suit) for card in opened.public.hand[:count]
        ))
        for position in sorted(positions, reverse=True):
            expected_order.pop(position)
    else:
        for index, position in enumerate(positions):
            rank, suit, enhancement = expected_order[position]
            if center in {"c_strength", "c_death"}:
                rank = expected[index]
            elif count == 3:
                suit = expected
            else:
                enhancement = expected
            expected_order[position] = (rank, suit, enhancement)
    assert [(card.rank, card.suit, card.enhancement) for card in result.require_playing_card_order()] == expected_order
    closed = engine.step(result, EnvAction.from_alias("SKIP_PACK"))
    assert closed.public.phase == "BLIND_SELECT"
    assert closed.has_bounded_base_copy_order(closed.require_playing_card_order())
    assert len(closed.draw_pile) == len(expected_order)
    assert [(card.rank, card.suit, card.enhancement) for card in closed.require_playing_card_order()] == expected_order


def test_charm_skip_requires_variant_authority_before_advancing_the_blind():
    from games.balatro.blinds.blind import BlindType
    from games.balatro.env.pack import skip_pack_exact
    from games.balatro.env.skip_blind import can_skip_blind_exact, skip_blind_exact

    run = pristine_red_white_reset(25)
    run.public.blind.tag_key = "tag_charm"
    run.blind_progression_state.small_tag = "tag_charm"
    run.blind_progression_state.big_tag = "tag_voucher"
    run.draw_pile = run.require_playing_card_order()
    before = run.rng_snapshot()
    assert not can_skip_blind_exact(run)
    with pytest.raises(HeadlessTransitionError, match="unkeyed RNG authority"):
        skip_blind_exact(run, charm_variant=True)
    assert (run.skips, run.blind_progression_state.small_status, run.rng_snapshot()) == (0, "Select", before)

    opened = skip_blind_exact(run, charm_variant=2)
    assert opened.public.phase == "TAROT_PACK" and opened.skips == 1
    assert opened.blind_progression_state.small_status == "Skipped"
    assert opened.blind_progression_state.big_status == "Select"
    assert opened.generated_center_discovered("p_arcana_mega_2") is True
    closed = skip_pack_exact(opened)
    assert closed.public.phase == "BLIND_SELECT" and closed.public.blind.type is BlindType.BIG
    assert closed.public.blind.tag_key == "tag_voucher"
    assert closed.public.money == run.public.money and not closed.tags


def test_seeded_shop_arcana_offer_can_be_bought_and_used_before_the_next_blind():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.ppo_campaign import make_ppo_training_environment

    environment = make_ppo_training_environment(0)
    environment.reset(seed=4)
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    shop = environment._backend.run
    assert [(offer.center_key, offer.price) for offer in shop.public.shop_boosters] == [
        ("p_buffoon_normal_1", 4), ("p_arcana_normal_3", 4),
    ]

    environment.step(EnvAction.from_alias("OPEN_PACK", {"slot": 1}))
    opened = environment._backend.run
    assert environment.frame.pack_choices == ("c_devil", "c_tower", "c_star")
    assert opened.generated_center_discovered("p_arcana_normal_3") is True
    other_suit = next(i for i, card in enumerate(opened.public.hand) if card.suit != "Diamonds")
    original = opened.public.hand[other_suit]
    conversion = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2, "target_index": other_suit})
    before = environment.serialize()
    assert conversion in environment.legal_actions()
    converted = PackTransitionEngine().step(opened, conversion)
    assert converted.public.phase == "SHOP"
    assert converted.original_card_changes == (((original.rank, original.suit), (original.rank, "Diamonds")),)
    assert environment.serialize() == before
    target = opened.public.hand[0]
    position = next(i for i, card in enumerate(opened.require_playing_card_order()) if card is target)
    environment.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0}))

    closed = environment._backend.run
    assert closed.public.phase == "SHOP" and closed.public.shop_active
    assert closed.public.money == shop.public.money - 4
    assert closed.public.shop_boosters == shop.public.shop_boosters[:1]
    assert closed.consumable_usage_counts == {"c_devil": 1}
    assert any(card is closed.require_playing_card_order()[position] for card in closed.draw_pile)
    environment.step(EnvAction.from_alias("END_SHOP"))
    next_blind = environment._backend.run
    assert next_blind.public.phase == "BLIND_SELECT"
    retained = next_blind.require_playing_card_order()[position]
    assert (retained.rank, retained.suit, retained.enhancement) == (target.rank, target.suit, "Gold")
    assert any(card is retained for card in next_blind.public.owned_deck)


def test_arcana_picks_apply_hermit_and_temperance_without_held_inventory_changes():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.jokers.fortune_teller import FortuneTellerJoker

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_hermit", "c_temperance", "c_lovers", "c_fool", "c_soul"]
    run.pack_choices_remaining = 2
    run.public.consumables = [GeneratedShopConsumableItem("Tarot", "c_moon", 3, 3)]
    joker = FortuneTellerJoker()
    joker.sell_cost = 3
    run.public.jokers = [joker]
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    assert engine.legal_actions(run) == (
        pick,
        EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1}),
        *(
            EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2, "target_index": index})
            for index in range(len(run.public.hand))
        ),
        EnvAction.from_alias("SKIP_PACK"),
        *(
            EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": index})
            for index in range(len(run.public.hand))
        ),
        EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "begin_held_targets": 2}),
        EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "begin_held_targets": 3}),
    )

    partial = engine.step(run, pick)
    assert partial.public.money == run.public.money * 2
    assert partial.public.last_tarot_planet == "c_hermit"
    assert partial.pack_choices_remaining == 1
    assert len(partial.public.hand) == 8

    result = engine.step(partial, pick)
    assert result.public.money == partial.public.money + 3
    assert result.public.last_tarot_planet == "c_temperance"
    assert result.public.jokers[0].mult == 2
    assert result.consumable_usage_counts == {"c_hermit": 1, "c_temperance": 1}
    assert result.public.consumables == run.public.consumables
    assert not result.public.hand and len(result.draw_pile) == 52
    assert result.public.phase == "BLIND_SELECT"
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize(("center", "history", "category"), [
    ("c_emperor", None, "Tarot"),
    ("c_high_priestess", None, "Planet"),
    ("c_fool", "c_lovers", "Tarot"),
])
def test_arcana_generation_uses_free_held_capacity_without_letting_go_of_offers(center, history, category):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool

    run = pristine_red_white_reset(25)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = [center, "c_lovers", "c_moon", "c_magician", "c_soul"]
    run.pack_choices_remaining = 2
    run.public.last_tarot_planet = history
    held = GeneratedShopConsumableItem("Tarot", "c_tower", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (held,))
    run.public.consumables.append(held)
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})

    result = engine.step(run, pick)

    assert len(result.public.consumables) == 2
    retained, created = result.public.consumables
    assert retained == held
    assert getattr(created, "category", getattr(created, "card_type", "")).upper() == category.upper()
    if center == "c_fool":
        assert created.center_key == "c_lovers"
        assert result.rng_snapshot() == run.rng_snapshot()
    else:
        assert created.center_key not in run.pack_choices
    assert result.pack_choices == run.pack_choices[1:]
    assert result.public.last_tarot_planet == center
    assert result.consumable_usage_counts == {center: 1}
    assert len(run.public.consumables) == 1

    run.public.consumable_slots = 1
    assert pick not in engine.legal_actions(run)


@pytest.mark.parametrize("second_pick", [False, True])
def test_arcana_judgement_acquires_supported_seeded_joker_on_either_pick(second_pick):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset(6)
    run.public.shop_inflation_observed = True
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_judgement", "c_lovers", "c_moon", "c_magician"]
    if not second_pick:
        run.pack_choices.append("c_soul")
    run.pack_choices_remaining = 1 if second_pick else 2
    run.public.consumables = [GeneratedShopConsumableItem("Tarot", "c_tower", 3, 3)]
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    before = run.rng_snapshot()
    assert pick in engine.legal_actions(run)
    assert run.rng_snapshot() == before

    result = engine.step(run, pick)

    assert [joker.center for joker in result.public.jokers] == ["j_drunkard"]
    assert result.public.round_reset_discards == run.public.round_reset_discards + 1
    assert result.public.money == run.public.money
    assert result.public.consumables == run.public.consumables
    assert result.consumable_usage_counts == {"c_judgement": 1}
    assert result.pack_choices_remaining == (0 if second_pick else 1)
    assert result.public.phase == ("BLIND_SELECT" if second_pick else "TAROT_PACK")
    run.public.joker_slots = 0
    assert pick not in engine.legal_actions(run)


@pytest.mark.parametrize("second_pick", [False, True])
def test_arcana_soul_shares_legendary_effect_on_either_pick(second_pick):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset("ETH-1144")
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_soul", "c_lovers", "c_moon", "c_magician"]
    if not second_pick:
        run.pack_choices.append("c_hermit")
    run.pack_choices_remaining = 1 if second_pick else 2
    run.public.last_tarot_planet = "c_fool"
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    before = run.rng_snapshot()
    assert pick in engine.legal_actions(run)
    assert run.rng_snapshot() == before
    result = engine.step(run, pick)

    assert [joker.center for joker in result.public.jokers] == ["j_triboulet"]
    assert result.public.last_tarot_planet == "c_fool"
    assert result.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert result.pack_choices_remaining == (0 if second_pick else 1)
    assert result.public.phase == ("BLIND_SELECT" if second_pick else "TAROT_PACK")
    run.public.joker_slots = 0
    assert pick not in engine.legal_actions(run)


@pytest.mark.parametrize("first", ["c_black_hole", "c_immolate"])
def test_omen_globe_untargeted_spectrals_work_on_both_picks(first):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset(15)
    run.public.ante = 2
    run.public.vouchers = ["v_omen_globe"]
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    second = "c_immolate" if first == "c_black_hole" else "c_black_hole"
    run.pack_choices = [first, "c_aura", second, "c_lovers", "c_moon"]
    run.pack_choices_remaining = 2
    engine = PackTransitionEngine()
    first_pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    second_pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})

    partial = engine.step(run, first_pick)
    assert partial.public.phase == "TAROT_PACK"
    assert partial.pack_choices == ["c_aura", second, "c_lovers", "c_moon"]
    assert len(partial.public.hand) == (8 if first == "c_black_hole" else 3)
    assert first_pick not in engine.legal_actions(partial)
    targeted = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0})
    assert targeted in engine.legal_actions(partial)

    closed = engine.step(partial, second_pick)
    assert closed.public.phase == "BLIND_SELECT"
    assert not closed.public.hand
    assert len(closed.draw_pile) == 47
    assert set(closed.public.hand_levels.values()) == {2}
    assert closed.public.money == run.public.money + 20
    assert closed.consumable_usage_counts == {"c_black_hole": 1, "c_immolate": 1}
    assert len(run.public.hand) == 8


@pytest.mark.parametrize(("index", "center", "seal"), [
    (0, "c_talisman", "Gold"),
    (1, "c_deja_vu", "Red"),
    (2, "c_medium", "Purple"),
    (3, "c_trance", "Blue"),
    (4, "c_aura", None),
    (4, "c_cryptid", None),
])
def test_arcana_targeted_spectral_on_first_and_shifted_second_pick(index, center, seal):
    from games.balatro.env.action_encoding import action_index
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset(15)
    run.public.ante = 2
    run.public.vouchers = ["v_omen_globe"]
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_hermit", "c_magician", "c_moon", "c_lovers"]
    run.pack_choices.insert(index, center)
    run.pack_choices_remaining = 2
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index, "target_index": 2})
    assert action_index(pick) == 30 + index * 22 + 2
    assert pick in engine.legal_actions(run)
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index}) not in engine.legal_actions(run)
    if center == "c_aura":
        run.public.hand[0].edition = "Foil"
        assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index, "target_index": 0}) not in engine.legal_actions(run)

    partial = engine.step(run, pick)
    assert partial.pack_choices_remaining == 1
    assert partial.consumable_usage_counts == {center: 1}

    hermit_index = run.pack_choices.index("c_hermit")
    after_hermit = engine.step(run, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": hermit_index}))
    shifted = index - int(hermit_index < index)
    second_pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": shifted, "target_index": 2})
    assert second_pick in engine.legal_actions(after_hermit)
    order = after_hermit.require_playing_card_order()
    position = next(i for i, card in enumerate(order) if card is after_hermit.public.hand[2])
    closed = engine.step(after_hermit, second_pick)
    target = closed.require_playing_card_order()[position]
    assert closed.public.phase == "BLIND_SELECT"
    assert not closed.public.hand and closed.pack_choices_remaining == 0
    assert closed.consumable_usage_counts == {"c_hermit": 1, center: 1}
    if seal:
        assert target.seal == seal
    elif center == "c_aura":
        assert target.edition in {"Foil", "Holographic", "Polychrome"}
    else:
        assert len(closed.draw_pile) == 54
        assert all((card.rank, card.suit) == (target.rank, target.suit) for card in closed.require_playing_card_order()[-2:])


@pytest.mark.parametrize(("center", "enhancement"), [
    ("c_chariot", "Steel"), ("c_devil", "Gold"), ("c_justice", "Glass"),
    ("c_lovers", "Wild"), ("c_empress", "Mult"), ("c_heirophant", "Bonus"),
    ("c_magician", "Lucky"),
])
@pytest.mark.parametrize("previous_enhancement", [None, "Stone"])
def test_arcana_enhancement_preserves_authoritative_card_on_pack_close(
    center, enhancement, previous_enhancement,
):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset(15)
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_tower", "c_star", "c_moon", center]
    run.pack_choices_remaining = 1
    engine = PackTransitionEngine()
    def pick(option, target):
        return EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": option, "target_index": target})

    blocked_tower = pick(0, len(run.public.hand))
    choices_before = tuple(run.pack_choices)
    hand_before = tuple(run.public.hand)
    enhancements_before = tuple(card.enhancement for card in hand_before)
    rng_before = run.rng_snapshot()

    assert blocked_tower not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
        engine.step(run, blocked_tower)

    assert run.public.phase == "TAROT_PACK"
    assert tuple(run.pack_choices) == choices_before
    assert run.pack_choices_remaining == 1
    assert all(card is original for card, original in zip(run.public.hand, hand_before, strict=True))
    assert tuple(card.enhancement for card in run.public.hand) == enhancements_before
    assert run.rng_snapshot() == rng_before
    target = 0
    if center == "c_justice":
        assert pick(3, 0) in engine.legal_actions(run)
        append_playing_card_copy(run, run.public.hand[0])
        target = len(run.public.hand) - 1
    source = run.public.hand[target]
    if center in {"c_empress", "c_heirophant", "c_lovers", "c_magician"}:
        untargeted = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 3})
        assert untargeted not in engine.legal_actions(run)
        source.face_down = True
        assert pick(3, target) not in engine.legal_actions(run)
        source.face_down = False
    source.enhancement = previous_enhancement
    source.seal = "Gold"
    position = next(i for i, card in enumerate(run.require_playing_card_order()) if card is source)
    result = engine.step(run, pick(3, target))
    card = result.require_playing_card_order()[position]
    assert card.enhancement == enhancement and card.seal == "Gold"
    assert any(other is card for other in result.draw_pile)
    assert source.enhancement == previous_enhancement
    assert (card.rank, card.suit) == (source.rank, source.suit)
    assert result.public.phase == "BLIND_SELECT"
    assert result.consumable_usage_counts == {center: 1}
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("fortune_teller,copies", [
    pytest.param(False, 1, id="snapshot"),
    pytest.param(False, 2, id="full-inventory"),
    pytest.param(True, 1, id="fortune-teller"),
])
def test_arcana_fool_copies_reapplied_empress(fortune_teller, copies):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.jokers.fortune_teller import FortuneTellerJoker

    run = pristine_red_white_reset(15)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(run, "c_empress", count=copies)
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_fool", "c_star", "c_moon", "c_devil", "c_hermit"]
    run.pack_choices_remaining = 2
    run.public.hand[0].enhancement = "Mult"
    if fortune_teller:
        joker = FortuneTellerJoker()
        joker.sell_cost = 3
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)

    engine = PackTransitionEngine()
    fool = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    assert fool not in engine.legal_actions(run)
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 0})
    after_empress = engine.step(run, use)
    assert after_empress.public.hand[0].enhancement == "Mult"
    assert len(after_empress.public.consumables) == copies - 1
    assert after_empress.public.last_tarot_planet == "c_empress"
    assert after_empress.pack_choices_remaining == 2
    assert after_empress.pack_choices == run.pack_choices
    if fortune_teller:
        assert after_empress.public.jokers[0].mult == 1
    else:
        after_empress = restore_headless_run_state(serialize_headless_run_state(after_empress))

    assert fool in engine.legal_actions(after_empress)
    result = engine.step(after_empress, fool)
    assert [item.center_key for item in result.public.consumables] == ["c_empress"] * copies
    assert result.pack_choices_remaining == 1
    assert result.pack_choices == run.pack_choices[1:]
    assert result.public.last_tarot_planet == "c_fool"
    assert result.consumable_usage_counts == {"c_empress": 1, "c_fool": 1}
    assert result.consumable_usage_totals["tarot"] == 2
    assert result.rng_snapshot() == run.rng_snapshot()
    if fortune_teller:
        assert result.public.jokers[0].mult == 2
        assert after_empress.public.jokers[0].mult == 1
    else:
        for remaining in reversed(range(copies)):
            result = restore_headless_run_state(serialize_headless_run_state(result))
            assert all(item["key"] != "c_empress" for item in result.public.consumable_generation_pools["Tarot"])
            result = engine.step(result, use)
            assert len(result.public.consumables) == remaining
            assert result.pack_choices_remaining == 1
        pool = result.public.consumable_generation_pools["Tarot"]
        assert sum(item["key"] == "c_empress" for item in pool) == 1
        assert result.consumable_usage_counts == {"c_empress": 1 + copies, "c_fool": 1}
        assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("held", [False, True])
@pytest.mark.parametrize("center,enhancement", [
    ("c_lovers", "Wild"), ("c_chariot", "Steel"), ("c_justice", "Glass"),
    ("c_devil", "Gold"), ("c_tower", "Stone"), ("c_empress", "Mult"),
    ("c_magician", "Lucky"), ("c_heirophant", "Bonus"),
])
def test_arcana_repeated_enhancement_spends_only_its_source(center, enhancement, held):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(15)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    if held:
        run = generate_forced_held_consumables(run, center)
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_sun" if held else center, "c_star", "c_moon", "c_hermit", "c_world"]
    run.pack_choices_remaining = 2
    run.public.hand[0].enhancement = enhancement
    run.public.hand[0].seal = "Gold"
    if held:
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 0})
    else:
        action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0})
    engine = PackTransitionEngine()
    restored = restore_headless_run_state(serialize_headless_run_state(run))
    assert action in engine.legal_actions(restored)
    result = engine.step(restored, action)
    assert result.pack_choices == (run.pack_choices if held else run.pack_choices[1:])
    assert result.pack_choices_remaining == (2 if held else 1)
    assert not result.public.consumables
    assert result.consumable_usage_counts == {center: 1}
    assert result.public.last_tarot_planet == center
    assert result.rng_snapshot() == run.rng_snapshot()
    assert result.public.hand[0].enhancement == enhancement
    assert result.public.hand[0].seal == "Gold"


@pytest.mark.parametrize("repeat_second", [False, True])
@pytest.mark.parametrize(("center", "enhancement"), [
    ("c_empress", "Mult"), ("c_heirophant", "Bonus"), ("c_magician", "Lucky"),
])
def test_two_target_arcana_pick_applies_atomically(center, enhancement, repeat_second):
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, choose_pack_option_exact
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(15)
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = [center, "c_lovers", "c_devil", "c_tower", "c_hermit"]
    run.pack_choices_remaining = 2
    first, second = run.public.hand[:2]
    first.enhancement, first.edition = "Stone", "Foil"
    second.seal = "Gold"
    engine = PackTransitionEngine()
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {
        "option_index": 0, "target_index": 0, "second_target_index": 1,
    })

    for pair in ((0, 0), (1, 0), (0, True)):
        with pytest.raises(HeadlessTransitionError):
            choose_pack_option_exact(run, 0, pair[0], second_target_index=pair[1])
    with pytest.raises(HeadlessTransitionError):
        choose_pack_option_exact(run, 1, 0, second_target_index=1)
    second.face_down = True
    assert not legal_action_mask(engine.legal_actions(run)).values[action_index(action)]
    with pytest.raises(HeadlessTransitionError):
        choose_pack_option_exact(run, 0, 0, second_target_index=1)
    second.face_down = False
    if repeat_second:
        second.enhancement = enhancement
    assert first.enhancement == "Stone" and not run.consumable_usage_counts
    baseline = serialize_headless_run_state(run)
    assert legal_action_mask(engine.legal_actions(run)).values[action_index(action)]
    partial = engine.step(run, action)
    replayed = engine.step(restore_headless_run_state(baseline), action)
    assert serialize_headless_run_state(replayed) == serialize_headless_run_state(partial)
    assert [card.enhancement for card in partial.public.hand[:3]] == [enhancement, enhancement, None]
    assert (partial.public.hand[0].edition, partial.public.hand[1].seal) == ("Foil", "Gold")
    assert partial.pack_choices == run.pack_choices[1:] and partial.pack_choices_remaining == 1
    assert partial.consumable_usage_counts == {center: 1}
    assert partial.rng_snapshot() == run.rng_snapshot()
    assert serialize_headless_run_state(run) == baseline
    restored = restore_headless_run_state(serialize_headless_run_state(partial))
    assert serialize_headless_run_state(restored) == serialize_headless_run_state(partial)


@pytest.mark.parametrize(("center", "suit"), [
    ("c_moon", "Clubs"), ("c_star", "Diamonds"),
    ("c_sun", "Hearts"), ("c_world", "Spades"),
])
@pytest.mark.parametrize("same_suit", [False, True])
def test_arcana_suit_tarot_preserves_card_identity_and_modifiers(center, suit, same_suit):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(15)
    order = run.require_playing_card_order()
    position, source = next(
        (index, card) for index, card in enumerate(order)
        if (card.suit == suit) == same_suit
    )
    run.draw_pile = [card for index, card in enumerate(order) if index != position] + [source]
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = [center, "c_tower", "c_devil", "c_justice", "c_lovers"]
    run.pack_choices_remaining = 2
    source = run.require_playing_card_order()[position]
    target = next(index for index, card in enumerate(run.public.hand) if card is source)
    source.enhancement, source.edition, source.seal = "Bonus", "Foil", "Gold"
    original = (source.rank, source.suit)
    engine = PackTransitionEngine()
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target})
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}) not in engine.legal_actions(run)
    source.face_down = True
    assert action not in engine.legal_actions(run)
    source.face_down = False

    partial = engine.step(run, action)
    converted = partial.require_playing_card_order()[position]
    assert converted is partial.public.hand[target]
    assert (converted.rank, converted.suit) == (original[0], suit)
    assert (converted.enhancement, converted.edition, converted.seal) == ("Bonus", "Foil", "Gold")
    assert converted.original_suit_nominal == {
        "Diamonds": 0.001, "Clubs": 0.002, "Hearts": 0.003, "Spades": 0.004,
    }[original[1]]
    assert public_observation_state(partial.public).hand[target].suit == suit
    assert (source.rank, source.suit) == original
    assert partial.consumable_usage_counts == {center: 1}

    restored = restore_headless_run_state(serialize_headless_run_state(partial))
    closed = engine.step(restored, EnvAction.from_alias("SKIP_PACK"))
    retained = closed.require_playing_card_order()[position]
    assert (retained.rank, retained.suit) == (original[0], suit)
    assert any(card is retained for card in closed.draw_pile)
    assert closed.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize(("center", "suit"), [
    ("c_moon", "Clubs"), ("c_star", "Diamonds"), ("c_sun", "Hearts"), ("c_world", "Spades"),
])
@pytest.mark.parametrize("count", [2, 3])
def test_arcana_suit_tarot_can_select_multiple_cards_including_one_already_matching(center, suit, count):
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, can_choose_pack_option_exact, choose_pack_option_exact
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.state import EnvStateFrame

    run = pristine_red_white_reset(15)
    order = run.require_playing_card_order()
    matching = next(i for i, card in enumerate(order) if card.suit == suit)
    different = [i for i, card in enumerate(order) if card.suit != suit]
    selected = [matching, *different[:count - 1]]
    run.draw_pile = [card for i, card in enumerate(order) if i not in selected]
    run.draw_pile.extend(order[i] for i in selected)
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = [center, "c_tower", "c_lovers", "c_devil"]
    run.pack_choices_remaining = 1
    order = run.require_playing_card_order()
    hand_index = {id(card): i for i, card in enumerate(run.public.hand)}
    indices = sorted(hand_index[id(order[i])] for i in selected)
    first, second = indices[:2]
    extra = {"second_target_index": second}
    if count == 3:
        extra["third_target_index"] = indices[2]
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {
        "option_index": 0, "target_index": first, **extra,
    })
    engine = PackTransitionEngine()
    run.public.hand[indices[-1]].face_down = True
    before = serialize_headless_run_state(run)
    assert not can_choose_pack_option_exact(run, 0, first, **extra)
    with pytest.raises(HeadlessTransitionError):
        choose_pack_option_exact(run, 0, first, **extra)
    assert serialize_headless_run_state(run) == before
    run.public.hand[indices[-1]].face_down = False

    order[selected[0]].enhancement = "Stone"
    order[selected[1]].seal = "Blue"
    if count == 2:
        result = engine.step(run, action)
    else:
        assert action not in engine.legal_actions(run)
        assert can_choose_pack_option_exact(run, 0, first, **extra)
        assert not can_choose_pack_option_exact(run, 0, first, third_target_index=indices[2])
        assert not can_choose_pack_option_exact(run, 0, first, second_target_index=second, third_target_index=second)
        assert not can_choose_pack_option_exact(run, 1, first, **extra)
        result = choose_pack_option_exact(run, 0, first, **extra)
        begin = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "begin_three_targets": 1})
        staged = engine.step(run, begin)
        invalid = serialize_headless_run_state(staged)
        invalid["private"]["arcana_target_selection"] = {"$tuple": [0, len(staged.public.hand) - 1]}
        with pytest.raises(HeadlessTransitionError, match="no exact three-card completion"):
            restore_headless_run_state(invalid)
        for i, target in enumerate(indices):
            snapshot = serialize_headless_run_state(staged)
            staged = restore_headless_run_state(snapshot)
            assert staged.arcana_target_selection == (0, *indices[:i])
            assert staged.pack_choices_remaining == 1 and not staged.consumable_usage_counts
            assert staged.rng_snapshot() == run.rng_snapshot()
            frame = EnvStateFrame(
                staged.public, pack_choices=tuple(staged.pack_choices), pack_choices_remaining=1,
                arcana_target_selection=staged.arcana_target_selection,
            )
            assert frame.encoded_observation().values[3455:3458] == (
                (1.0,) + tuple(float(index + 1) for index in indices[:i]) + (0.0,) * (2 - i)
            )
            actions = engine.legal_actions(staged)
            assert all("select_three_target" in action.payload() for action in actions)
            highlight = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"select_three_target": target})
            assert legal_action_mask(actions).values[action_index(highlight)]
            staged = engine.step(staged, highlight)
        assert staged.arcana_target_selection is None
        assert serialize_headless_run_state(staged) == serialize_headless_run_state(result)
    after = result.require_playing_card_order()
    assert [(card.rank, card.suit) for card in after] == [
        (card.rank, suit if i in selected else card.suit) for i, card in enumerate(order)
    ]
    assert after[selected[0]].enhancement == "Stone" and after[selected[1]].seal == "Blue"
    assert result.consumable_usage_counts == {center: 1}
    assert not result.pack_choices and result.public.phase == "BLIND_SELECT"
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize(("rank", "expected"), [("9", "10"), ("K", "A"), ("A", "2")])
def test_arcana_strength_raises_one_rank_and_preserves_the_physical_card(rank, expected):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand

    run = pristine_red_white_reset(15)
    order = run.require_playing_card_order()
    position, original = next(
        (index, card) for index, card in enumerate(order)
        if (card.rank, card.suit) == (rank, "Hearts")
    )
    run.draw_pile = [card for card in order if card is not original] + [original]
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_strength", "c_tower", "c_hermit", "c_lovers"]
    run.pack_choices_remaining = 1
    source = run.require_playing_card_order()[position]
    target = next(index for index, card in enumerate(run.public.hand) if card is source)
    source.enhancement, source.edition, source.seal = "Steel", "Holographic", "Red"
    engine = PackTransitionEngine()
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target})
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}) not in engine.legal_actions(run)
    source.face_down = True
    assert pick not in engine.legal_actions(run)
    source.face_down = False

    result = engine.step(run, pick)
    retained = result.require_playing_card_order()[position]
    assert (retained.rank, retained.suit, retained.original_suit_nominal) == (expected, "Hearts", 0.003)
    assert (retained.enhancement, retained.edition, retained.seal) == ("Steel", "Holographic", "Red")
    assert any(card is retained for card in result.draw_pile)
    assert source.rank == rank and result.public.phase == "BLIND_SELECT"
    assert result.consumable_usage_counts == {"c_strength": 1}
    assert result.rng_snapshot() == run.rng_snapshot()


def test_arcana_strength_advances_both_targets_in_one_pick():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import serialize_headless_run_state

    run = pristine_red_white_reset(15)
    order = run.require_playing_card_order()
    originals = [card for card in order if card.suit == "Hearts" and card.rank in {"K", "A"}]
    run.draw_pile = [card for card in order if all(card is not target for target in originals)] + originals
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_strength", "c_tower", "c_hermit", "c_lovers"]
    run.pack_choices_remaining = 1
    targets = [(index, card) for index, card in enumerate(run.public.hand)
               if card.suit == "Hearts" and card.rank in {"K", "A"}]
    assert len(targets) == 2
    for _, card in targets:
        card.enhancement, card.edition, card.seal = "Steel", "Foil", "Red"
    positions = {id(card): index for index, card in enumerate(run.require_playing_card_order())}
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {
        "option_index": 0, "target_index": targets[0][0], "second_target_index": targets[1][0],
    })
    engine = PackTransitionEngine()
    targets[1][1].face_down = True
    before = serialize_headless_run_state(run)
    assert action not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
        engine.step(run, action)
    assert serialize_headless_run_state(run) == before
    targets[1][1].face_down = False

    result = engine.step(run, action)
    for _, source in targets:
        card = result.require_playing_card_order()[positions[id(source)]]
        assert (card.rank, card.suit) == ({"K": "A", "A": "2"}[source.rank], "Hearts")
        assert (card.enhancement, card.edition, card.seal) == ("Steel", "Foil", "Red")
        assert any(retained is card for retained in result.draw_pile)
    assert result.public.phase == "BLIND_SELECT"
    assert result.consumable_usage_counts == {"c_strength": 1}
    assert result.rng_snapshot() == run.rng_snapshot()

    run.pack_return_phase = "SHOP"
    run.pack_choices.append("c_devil")
    paid = engine.step(run, action)
    assert paid.public.phase == "SHOP"
    assert paid.original_card_changes == result.original_card_changes == (
        (("A", "Hearts"), ("2", "Hearts")),
        (("K", "Hearts"), ("A", "Hearts")),
    )


def test_arcana_death_copies_right_card_onto_left_without_replacing_either_identity():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(15)
    order = run.require_playing_card_order()
    run.draw_pile = order[1:-1] + [order[0], order[-1]]
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_death", "c_tower", "c_lovers", "c_hermit", "c_devil"]
    run.pack_choices_remaining = 2
    order = run.require_playing_card_order()
    offsets = sorted(index for index, card in enumerate(run.public.hand) if card is order[0] or card is order[-1])
    assert len(offsets) == 2
    left, right = (run.public.hand[index] for index in offsets)
    assert left.suit != right.suit
    left.enhancement, left.edition, left.seal = "Steel", "Polychrome", "Blue"
    right.enhancement, right.edition, right.seal = "Stone", "Foil", "Gold"
    engine = PackTransitionEngine()
    def pick(first, second=None):
        payload = {"option_index": 0, "target_index": first}
        if second is not None:
            payload["second_target_index"] = second
        return EnvAction.from_alias("CHOOSE_PACK_OPTION", payload)

    action = pick(*offsets)
    assert pick(offsets[0]) not in engine.legal_actions(run)
    assert pick(*reversed(offsets)) not in engine.legal_actions(run)
    right.played_this_ante = True
    before = serialize_headless_run_state(run)
    assert action not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
        engine.step(run, action)
    assert serialize_headless_run_state(run) == before
    right.played_this_ante = False

    snapshot = serialize_headless_run_state(run)
    result = engine.step(run, action)
    replayed = engine.step(restore_headless_run_state(snapshot), action)
    assert serialize_headless_run_state(result) == serialize_headless_run_state(replayed)
    after = result.require_playing_card_order()
    assert len(after) == len(order)
    for original in (left, right):
        position = next(i for i, card in enumerate(order) if card is original)
        card = after[position]
        assert card is result.public.hand[offsets[0] if original is left else offsets[1]]
        assert (card.rank, card.suit, card.enhancement, card.edition, card.seal) == (
            right.rank, right.suit, "Stone", "Foil", "Gold",
        )
        assert card.original_suit_nominal == {
            "Diamonds": 0.001, "Clubs": 0.002, "Hearts": 0.003, "Spades": 0.004,
        }[original.suit]
    assert result.consumable_usage_counts == {"c_death": 1}
    assert result.pack_choices_remaining == 1
    assert result.rng_snapshot() == run.rng_snapshot()
    assert serialize_headless_run_state(run) == snapshot

    run.pack_return_phase = "SHOP"
    paid = engine.step(run, action)
    assert paid.pack_choices_remaining == 1
    assert paid.original_card_changes == result.original_card_changes == (
        ((left.rank, left.suit), (right.rank, right.suit)),
    )


@pytest.mark.parametrize("source", ["hand", "inventory", "offer"])
@pytest.mark.parametrize("key,rarity,cost,edition,price,score", [
    ("j_joker", 1, 2, None, 2, 75),
    ("j_joker", 1, 2, "Foil", 4, 325),
    ("j_joker", 1, 2, "Holographic", 5, 225),
    ("j_joker", 1, 2, "Polychrome", 7, 112),
    ("j_joker", 1, 2, "Negative", 7, 75),
    ("j_abstract", 1, 4, None, 4, 60),
    ("j_banner", 1, 5, None, 5, 135),
    ("j_blue_joker", 1, 5, None, 5, 103),
    ("j_bull", 2, 6, None, 6, 23),
])
def test_hanged_man_shatters_glass_with_exact_scorer(source, key, rarity, cost, edition, price, score):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    ready = _shatter_glass_with_scorer(0, source, key, rarity, cost, edition, price)
    if source == "hand":
        assert ready.removed_original_cards == (("A", "Hearts"),)
        assert ready.public.hand[0].rank == "K"
        assert apply_supported_ordinary_play(ready, (0,)).public.score == score


@pytest.mark.parametrize("source", ["hand", "offer"])
@pytest.mark.parametrize("chips_joker,mult_joker,bonus_chips,bonus_mult,mult,held,offered", [
    # Seed, surviving card indices, base Chips including cards, High Card score.
    ("sly", "jolly", 50, 8, 2, (0, (3, 4), 26, 15), (0, (6, 7), 18, 16)),
    ("wily", "zany", 100, 12, 3, (11, (4, 5, 6), 36, 15), (30, (1, 2, 3), 60, 15)),
    ("clever", "mad", 80, 10, 2, (4, (0, 1, 2, 3), 54, 15), (5, (4, 5, 6, 7), 34, 16)),
    ("devious", "crazy", 100, 12, 4, (3, (0, 1, 2, 3, 4), 74, 15), (4, (3, 4, 5, 6, 7), 55, 16)),
    ("crafty", "droll", 80, 10, 4, (9, (0, 1, 3, 4, 6), 82, 15), (9, (0, 1, 3, 4, 7), 81, 15)),
])
@pytest.mark.parametrize("boost_chips", [True, False])
def test_hanged_man_preserves_hand_pattern_scorers(
    source, chips_joker, mult_joker, bonus_chips, bonus_mult, mult, held, offered, boost_chips,
):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    seed, indices, chips, high_card = held if source == "hand" else offered
    key = "j_" + (chips_joker if boost_chips else mult_joker)
    cost = 3 if chips_joker == "sly" else 4
    ready = _shatter_glass_with_scorer(seed, source, key, 1, cost, None, cost)
    assert ready.public.discards_remaining == 4
    assert apply_supported_ordinary_play(ready, (0,)).public.score == high_card
    played = apply_supported_ordinary_play(ready, indices)
    expected = (chips + bonus_chips) * mult if boost_chips else chips * (mult + bonus_mult)
    assert played.public.score == expected
    assert played.public.glass_cards_destroyed == 1


@pytest.mark.parametrize("source", ["hand", "offer"])
@pytest.mark.parametrize("key,rarity,cost,rank,suit,expected", [
    ("j_lusty_joker", 1, 5, "4", "Hearts", 9 * 4),
    ("j_gluttenous_joker", 1, 5, "8", "Clubs", 13 * 4),
    ("j_wrathful_joker", 1, 5, "10", "Spades", 15 * 4),
    ("j_greedy_joker", 1, 5, "K", "Diamonds", 15 * 4),
    ("j_even_steven", 1, 4, "10", "Spades", 15 * 5),
    ("j_odd_todd", 1, 4, "A", "Clubs", 16 + 31),
    ("j_fibonacci", 2, 8, "8", "Clubs", 13 * 9),
    ("j_scholar", 1, 4, "A", "Clubs", (16 + 20) * 5),
    ("j_walkie_talkie", 1, 4, "4", "Hearts", (9 + 10) * 5),
    ("j_scary_face", 1, 4, "K", "Diamonds", 15 + 30),
    ("j_smiley", 1, 4, "K", "Diamonds", 15 * 6),
    ("j_photograph", 1, 5, "K", "Diamonds", 15 * 2),
])
def test_hanged_man_preserves_rank_and_suit_scorers(source, key, rarity, cost, rank, suit, expected):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    # Seed 0 has the same five control cards in both hands. Use two
    # additional deals to retain an Ace of Clubs after destroying Glass.
    seed = (14 if source == "hand" else 5) if rank == "A" else 0
    ready = _shatter_glass_with_scorer(seed, source, key, rarity, cost, None, cost)

    def play_one(identity):
        index = next(i for i, c in enumerate(ready.public.hand) if (c.rank, c.suit) == identity)
        played = apply_supported_ordinary_play(ready, (index,))
        assert played.public.glass_cards_destroyed == 1
        assert played.public.discards_remaining == 4
        return played.public.score

    assert play_one((rank, suit)) == expected
    if rank == "K":
        assert play_one(("4", "Hearts")) == 9
    elif rank == "A":
        assert play_one(("10", "Clubs")) == 15
    else:
        assert play_one(("K", "Diamonds")) == 15


@pytest.mark.parametrize("source", ["hand", "offer"])
@pytest.mark.parametrize("key", ["j_half", "j_mystic_summit", "j_supernova"])
def test_hanged_man_preserves_play_and_discard_conditions(source, key):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    ready = _shatter_glass_with_scorer(0, source, key, 1, 5, None, 5)
    base = 15 if source == "hand" else 16
    assert ready.public.discards_remaining == 4
    if key == "j_half":
        assert apply_supported_ordinary_play(ready, (0, 1, 2)).public.score == base * 21
        assert apply_supported_ordinary_play(ready, (0, 1, 2, 3)).public.score == base
    elif key == "j_mystic_summit":
        assert apply_supported_ordinary_play(ready, (0,)).public.score == base
        for _ in range(4):
            ready = apply_supported_tactical_discard(ready, (len(ready.public.hand) - 1,))
        assert ready.public.discards_remaining == 0
        assert apply_supported_ordinary_play(ready, (0,)).public.score == base * 16
    else:
        first = apply_supported_ordinary_play(ready, (0,))
        assert first.public.score == base * 2
        queen = next(i for i, c in enumerate(first.public.hand) if c.rank == "Q")
        second = apply_supported_ordinary_play(first, (queen,))
        assert second.public.score == first.public.score + 15 * 3


@pytest.mark.parametrize("source", ["hand", "offer"])
@pytest.mark.parametrize("key,rarity,cost,indices,held_score,offered_score", [
    ("j_raised_fist", 1, 5, (0,), 16 * 11, 16 * 9),
    ("j_mime", 2, 5, (0,), 33, 36),
    ("j_splash", 1, 3, (0, 1), 25, 26),
    ("j_shortcut", 2, 7, (0, 1, 2, 3, 4), 62 * 4, 79 * 4),
])
def test_hanged_man_preserves_held_effects_and_hand_rules(
    source, key, rarity, cost, indices, held_score, offered_score,
):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.transition import HeadlessRunState

    seed = 1 if key == "j_shortcut" and source == "hand" else 0
    ready = _shatter_glass_with_scorer(
        seed, source, key, rarity, cost, None, cost, target_index=7 if key == "j_raised_fist" else 0,
    )
    if key == "j_raised_fist":
        assert ready.public.hand[-1].rank == ("5" if source == "hand" else "4")
    if key == "j_mime":
        ready.public.hand[-1].enhancement = "Steel"
        ready = HeadlessRunState.restore(ready.serialize())
    played = apply_supported_ordinary_play(ready, indices)
    assert played.public.score == (held_score if source == "hand" else offered_score)
    assert played.public.glass_cards_destroyed == 1
    assert played.public.discards_remaining == 4


@pytest.mark.parametrize("source", ["hand", "offer"])
@pytest.mark.parametrize("removed", ["9", "A"])
@pytest.mark.parametrize("key,rarity,cost", [
    ("j_cloud_9", 2, 7), ("j_golden", 1, 6), ("j_to_the_moon", 2, 5),
])
def test_hanged_man_preserves_cashout_and_cloud_nine_survivors(source, removed, key, rarity, cost):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.transition import HeadlessRunState

    nine = 1 if source == "hand" else 5
    ready = _shatter_glass_with_scorer(
        1, source, key, rarity, cost, None, cost, target_index=nine if removed == "9" else 0,
    )
    assert ready.removed_original_cards == ((removed, "Spades"),)
    ready.public.money = 10
    ready.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(ready, (0,))
    assert cleared.public.phase == "ROUND_EVAL"
    assert (cleared.public.hands_remaining, cleared.public.discards_remaining) == (3, 4)
    shop = HeadlessRunState.restore(cash_out_baseline_ordinary_blind(cleared).serialize())
    nines = 3 if removed == "9" else 4
    assert sum(card.has_rank("9") for card in shop.public.owned_deck) == nines
    bonus = {"j_cloud_9": nines, "j_golden": 4, "j_to_the_moon": 2}[key]
    assert shop.public.money == 10 + 3 + 3 + 2 + bonus
    assert shop.public.phase == "SHOP"
    assert shop.public.glass_cards_destroyed == 1
    assert len(shop.require_playing_card_order()) == 51


@pytest.mark.parametrize("key,seed,indices,reward,node,score", [
    ("j_sixth_sense", 4, (4,), "c_trance", "Spectralsixth1", 11),
    ("j_seance", 1004, (2, 3, 4, 5, 6), "c_medium", "Spectralsea1", 960),
])
def test_hanged_man_retains_exact_spectral_rewards_through_restore(key, seed, indices, reward, node, score):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, generate_normal_spectral_pack
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.env.transition import HeadlessRunState

    run = _glass_removal_with_generated_joker(key, seed)
    ranks = [run.public.hand[i].rank for i in indices]
    assert ranks == list("65432" if key == "j_seance" else "6")
    played = apply_supported_ordinary_play(run, indices)
    restored = HeadlessRunState.restore(played.serialize())
    assert restored.serialize() == played.serialize()
    assert restored.public.score == score
    assert restored.public.glass_cards_destroyed == 1
    assert len(restored.require_playing_card_order()) == (50 if key == "j_sixth_sense" else 51)
    assert set(restored.rng.nodes) - set(run.rng.nodes) == {node}
    assert restored.public.consumables == [GeneratedHeldSpectral(reward, 4)]
    assert restored.generated_center_discovered(reward) is True
    assert reward not in generate_normal_spectral_pack(restored).centers

    if key == "j_sixth_sense":
        def advance(state):
            return apply_supported_tactical_discard(state, (0,))
    else:
        advance = cash_out_baseline_ordinary_blind
    following = advance(restored)
    assert following.serialize() == advance(played).serialize()
    assert following.public.consumables == restored.public.consumables


def _glass_removal_with_generated_joker(key, seed, *, growth=None, before_use=False):
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker
    from games.balatro.env.transition import HeadlessRunState

    rarity, price = {
        "j_faceless": (1, 4), "j_dna": (3, 8), "j_midas_mask": (2, 7),
        "j_8_ball": (1, 5), "j_diet_cola": (2, 6), "j_hallucination": (1, 4),
        "j_green_joker": (1, 4), "j_flash": (2, 5), "j_runner": (1, 5),
        "j_egg": (1, 4), "j_rocket": (2, 6), "j_gros_michel": (1, 5),
        "j_sixth_sense": (2, 6), "j_seance": (2, 6),
        "j_campfire": (3, 9), "j_madness": (2, 7), "j_vampire": (2, 7),
        "j_mail": (1, 4), "j_castle": (2, 6),
    }[key]
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    owned = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=run, center_key=key, rarity=rarity, base_cost=price, edition=None, resamples=0,
    ))
    started = select_blind_exact(activate_selected_blind_progression(owned))
    held = generate_forced_held_consumables(started, "c_hanged_man")
    held.public.hand[0].enhancement = "Glass"
    if growth is not None:
        setattr(held.public.jokers[0], *growth)
    if before_use:
        return held
    result = use_held_targeted_tarot_exact(held, 0, (0,))
    restored = HeadlessRunState.restore(result.serialize())
    assert restored.public.glass_cards_destroyed == 1
    assert len(restored.require_playing_card_order()) == 51
    assert not restored.tags and not restored.public.consumables
    assert restored.public.money == 4
    assert restored.public.jokers[0].center == key
    assert restored.rng_snapshot() == held.rng_snapshot()
    return restored


@pytest.mark.parametrize("key,seed,field,value,indices,score,after_play,after_discard", [
    ("j_green_joker", 0, "mult", 3, (0,), 15 * 5, 4, 2),
    ("j_flash", 0, "mult", 6, (0,), 15 * 7, 6, 6),
    ("j_runner", 3, "chips", 30, (0, 1, 2, 3, 4), (74 + 45) * 4, 45, 30),
])
def test_hanged_man_preserves_existing_growth_through_play_and_discard(
    key, seed, field, value, indices, score, after_play, after_discard,
):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.env.transition import HeadlessRunState

    run = _glass_removal_with_generated_joker(key, seed, growth=(field, value))
    assert getattr(run.public.jokers[0], field) == value
    played = HeadlessRunState.restore(apply_supported_ordinary_play(run, indices).serialize())
    discarded = HeadlessRunState.restore(apply_supported_tactical_discard(run, (0,)).serialize())
    assert played.public.score == score
    assert getattr(played.public.jokers[0], field) == after_play
    assert getattr(discarded.public.jokers[0], field) == after_discard
    assert getattr(run.public.jokers[0], field) == value


@pytest.mark.parametrize("key,field,value,bad_step", [
    ("j_green_joker", "mult", 3, -1), ("j_flash", "mult", 6, 5), ("j_runner", "chips", 30, 16),
    ("j_egg", "sell_value", 0, 1), ("j_rocket", "dollars", 3, 2),
    ("j_campfire", "x_mult", 1.25, 1.3), ("j_madness", "x_mult", 1.5, 1.25),
    ("j_vampire", "x_mult", 1.1, 1.15), ("j_castle", "chips", 6, 4),
])
def test_hanged_man_requires_explicit_exact_growth_on_restore_and_before_shattering(key, field, value, bad_step):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError

    held = _glass_removal_with_generated_joker(key, 0, growth=(field, value), before_use=True)
    snapshot = held.serialize()
    saved = snapshot["public"]["jokers"][0]
    assert saved.pop(field) == value
    with pytest.raises(HeadlessTransitionError, match="snapshot fields"):
        HeadlessRunState.restore(snapshot)
    wrong_type = 1 if field == "x_mult" else float(value)
    invalid_values = (False, wrong_type, None, -1, bad_step)
    if field == "x_mult":
        invalid_values += (float("nan"), float("inf"), 1e308)
    for invalid in invalid_values:
        saved[field] = invalid
        with pytest.raises(HeadlessTransitionError, match="growth"):
            HeadlessRunState.restore(snapshot)
        setattr(held.public.jokers[0], field, invalid)
        with pytest.raises(HeadlessTransitionError, match="growth"):
            held.serialize()
        view = public_tactical_observation(held)
        expose_held_tarot_to_tactical_policy(held, view)
        assert all(0 not in group for group in view.consumables[0].target_groups)
        with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
            use_held_targeted_tarot_exact(held, 0, (0,))
    assert not held.removed_original_cards
    assert not held.consumable_usage_counts


@pytest.mark.parametrize("key", ["j_egg", "j_rocket"])
def test_hanged_man_preserves_earned_value_through_next_cashout_and_sale(key):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import apply_round_end_egg_growth, cash_out_baseline_ordinary_blind
    from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine
    from games.balatro.joker import JokerContext

    held = _glass_removal_with_generated_joker(key, 0, before_use=True)
    joker = held.public.jokers[0]
    if key == "j_egg":
        apply_round_end_egg_growth(held)
        assert (joker.sell_value, joker.sell_cost) == (3, 5)
        invalid_field, invalid_value = "sell_cost", 2
    else:
        payout = joker.apply(JokerContext(state=held.public, trigger="ROUND_ENDED", data={"boss_blind": True}))
        assert (joker.dollars, payout.data["money"]) == (3, 3)
        invalid_field, invalid_value = "increase", 1

    invalid = HeadlessRunState.restore(held.serialize())
    setattr(invalid.public.jokers[0], invalid_field, invalid_value)
    with pytest.raises(HeadlessTransitionError):
        invalid.serialize()
    with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
        use_held_targeted_tarot_exact(invalid, 0, (0,))

    run = HeadlessRunState.restore(use_held_targeted_tarot_exact(held, 0, (0,)).serialize())
    assert run.public.glass_cards_destroyed == 1 and run.public.money == 4
    restored = run.public.jokers[0]
    assert vars(restored) == {**vars(joker), "debuffed": False}
    run.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(run, (0,))
    shop = HeadlessRunState.restore(cash_out_baseline_ordinary_blind(cleared).serialize())
    grown = shop.public.jokers[0]
    if key == "j_egg":
        assert (grown.sell_value, grown.sell_cost) == (6, 8)
        assert shop.public.money == 4 + 3 + 3
        sale = 8
    else:
        assert (grown.dollars, grown.increase) == (3, 2)
        assert shop.public.money == 4 + 3 + 3 + 3
        sale = 3
    sold = ShopTransitionEngine().step(shop, EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
    assert not sold.public.jokers and sold.public.money == shop.public.money + sale


@pytest.mark.parametrize("seed,extinct", [(0, True), (2, False)])
def test_hanged_man_leaves_gros_michel_extinction_for_round_end(seed, extinct):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.transition import HeadlessRunState

    run = _glass_removal_with_generated_joker("j_gros_michel", seed)
    assert not run.gros_michel_extinct and not run.public.jokers[0].destroyed
    assert "gros_michel" not in run.rng.nodes
    run.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(run, (0,))
    assert "gros_michel" not in cleared.rng.nodes
    expected_rng = cleared.copy().rng
    expected_rng.random("gros_michel")
    expected_rng.shuffle_in_place(list(range(51)), "cashout1", sort_key=int)
    shop = HeadlessRunState.restore(cash_out_baseline_ordinary_blind(cleared).serialize())
    assert shop.rng.nodes == expected_rng.nodes
    assert shop.gros_michel_extinct is extinct
    assert [joker.center for joker in shop.public.jokers] == ([] if extinct else ["j_gros_michel"])
    shop.require_joker_order_state()
    keys = {item["key"] for item in shop.public.joker_generation_pools["1"]}
    assert "j_gros_michel" not in keys
    assert ("j_cavendish" in keys) is extinct


@pytest.mark.parametrize("field,value", [("destroyed", True), ("mult", 14)])
def test_hanged_man_rejects_invalid_gros_michel_before_removal(field, value):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.transition import HeadlessTransitionError

    held = _glass_removal_with_generated_joker("j_gros_michel", 0, before_use=True)
    setattr(held.public.jokers[0], field, value)
    with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
        use_held_targeted_tarot_exact(held, 0, (0,))
    assert not held.removed_original_cards and not held.gros_michel_extinct


def test_hanged_man_leaves_vampire_growth_for_enhanced_scoring_cards():
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.transition import HeadlessRunState

    run = _glass_removal_with_generated_joker("j_vampire", 0, growth=("x_mult", 1.1))
    assert run.public.jokers[0].x_mult == 1.1
    assert run.public.hand[0].rank == "K"
    run.public.hand[0].enhancement = "Bonus"
    played = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert played.public.jokers[0].x_mult == 1.1 + 0.1
    assert played.discard_pile[0].enhancement is None
    assert played.public.score == 18
    assert played.public.glass_cards_destroyed == 1


@pytest.mark.parametrize("key", ["j_campfire", "j_madness"])
def test_hanged_man_leaves_multiplier_growth_for_sale_or_blind_start(key):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker
    from games.balatro.env.transition import HeadlessRunState, ShopTransitionEngine

    growth = ("x_mult", 1.25) if key == "j_campfire" else None
    run = _glass_removal_with_generated_joker(key, 0, growth=growth)
    expected = 1.25 if key == "j_campfire" else 1.5
    assert run.public.jokers[0].x_mult == expected
    run.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(run, (0,))
    shop = resolve_supported_ordinary_round(cleared, cleared.require_blind_progression_state()).run
    assert shop.public.jokers[0].x_mult == expected
    if key == "j_campfire":
        owned = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
            run=shop, center_key="j_joker", rarity=1, base_cost=2, edition=None, resamples=0,
        ))
        result = ShopTransitionEngine().step(owned, EnvAction.from_alias("SELL_JOKER", {"joker_index": 1}))
        assert result.public.money == shop.public.money + 1
    else:
        select = ShopTransitionEngine().step(shop, EnvAction.from_alias("END_SHOP"))
        result = select_blind_exact(activate_selected_blind_progression(select))
    restored = HeadlessRunState.restore(result.serialize())
    assert [joker.center for joker in restored.public.jokers] == [key]
    assert restored.public.jokers[0].x_mult == (1.5 if key == "j_campfire" else 2.0)


@pytest.mark.parametrize("key,seed,index,field,selected,following", [
    ("j_castle", 0, 0, "suit", "Diamonds", "Spades"),
    ("j_mail", 2, 4, "rank", "7", "8"),
])
def test_hanged_man_preserves_discard_target_until_next_round(key, seed, index, field, selected, following):
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.env.transition import HeadlessRunState

    castle = key == "j_castle"
    growth = ("chips", 6) if castle else None
    run = _glass_removal_with_generated_joker(key, seed, growth=growth)
    assert getattr(run.public.jokers[0], field) == selected
    assert getattr(run.public.hand[index], field) == selected
    assert getattr(run.public.hand[1], field) != selected
    miss = apply_supported_tactical_discard(run, (1,))
    hit = HeadlessRunState.restore(apply_supported_tactical_discard(run, (index,)).serialize())
    for result in (miss, hit):
        assert result.public.discards_remaining == 3
        assert result.rng_snapshot() == run.rng_snapshot()
        assert getattr(result.public.jokers[0], field) == selected
    assert miss.public.money == 4
    assert hit.public.money == (4 if castle else 9)
    if castle:
        assert (miss.public.jokers[0].chips, hit.public.jokers[0].chips) == (6, 9)

    hit.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(hit, (0,))
    expected = cleared.copy().rng
    expected.pseudorandom_element_index(3, "anc1")
    for node in ("cas1", "mail1", "idol1"):
        expected.pseudorandom_element_index(51, node)
    expected.shuffle_in_place(list(range(51)), "cashout1", sort_key=int)
    result = resolve_supported_ordinary_round(cleared, cleared.require_blind_progression_state())
    shop = HeadlessRunState.restore(result.run.serialize())
    assert shop.rng.nodes == expected.nodes
    assert getattr(shop.public.jokers[0], field) == following
    assert (shop.castle_suit if castle else shop.mail_rebate_rank) == following
    if castle:
        assert shop.public.jokers[0].chips == 9


@pytest.mark.parametrize("key", ["j_dna", "j_midas_mask"])
def test_hanged_man_leaves_the_first_face_play_for_its_joker(key):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.transition import HeadlessRunState

    run = _glass_removal_with_generated_joker(key, 0)
    assert run.public.hand[0].rank == "K"
    played = HeadlessRunState.restore(apply_supported_ordinary_play(run, (0,)).serialize())
    assert played.removed_original_cards == (("A", "Hearts"),)
    assert played.public.score == 15
    assert played.public.glass_cards_destroyed == 1
    king = played.discard_pile[0]
    order = played.require_playing_card_order()
    if key == "j_dna":
        assert len(order) == 52
        assert order[-1] == king and order[-1] is not king
        assert any(c is order[-1] for c in played.public.hand)
    else:
        assert len(order) == 51
        assert king.enhancement == "Gold"


def test_hanged_man_does_not_trigger_faceless_or_eight_ball():
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.env.transition import HeadlessRunState

    faces = _glass_removal_with_generated_joker("j_faceless", 9)
    assert [c.rank for c in faces.public.hand[:3]] == ["K", "Q", "Q"]
    assert apply_supported_tactical_discard(faces, (0, 1)).public.money == 4
    assert apply_supported_tactical_discard(faces, (0, 1, 2)).public.money == 9

    eight = _glass_removal_with_generated_joker("j_8_ball", 5)
    assert eight.public.hand[2].rank == "8"
    played = HeadlessRunState.restore(apply_supported_ordinary_play(eight, (2,)).serialize())
    assert [c.center_key for c in played.public.consumables] == ["c_wheel_of_fortune"]
    assert set(played.rng.nodes) - set(eight.rng.nodes) == {"8ball", "Tarot8ba1"}


@pytest.mark.parametrize("key,seed", [("j_diet_cola", 0), ("j_hallucination", 4), ("j_flash", 0)])
def test_hanged_man_keeps_sale_and_pack_jokers_for_their_own_events(key, seed):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round
    from games.balatro.env.pack import open_paid_buffoon_pack_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.ppo_training_profile import PPO_TRAINING_PROFILE
    from games.balatro.env.shop_inventory_generation import generate_progression_normal_shop_inventory
    from games.balatro.env.transition import ShopTransitionEngine

    run = _glass_removal_with_generated_joker(key, seed, growth=("mult", 6) if key == "j_flash" else None)
    run.public.hand_levels["HIGH_CARD"] = 1000
    cleared = apply_supported_ordinary_play(run, (0,))
    ended = resolve_supported_ordinary_round(cleared, cleared.require_blind_progression_state()).run
    shop = generate_progression_normal_shop_inventory(
        ended, first_buffoon_variant=PPO_TRAINING_PROFILE.first_shop_buffoon_variant,
        banned_booster_keys=PPO_TRAINING_PROFILE.banned_center_keys,
    ).run
    assert not shop.tags and not shop.public.consumables
    if key == "j_flash":
        from games.balatro.env.transition import HeadlessRunState

        rerolled = ShopTransitionEngine().step(shop, EnvAction.from_alias("REROLL_SHOP"))
        assert shop.public.jokers[0].mult == 6
        assert HeadlessRunState.restore(rerolled.serialize()).public.jokers[0].mult == 8
        return
    if key == "j_diet_cola":
        sold = ShopTransitionEngine().step(shop, EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
        assert sold.public.money == shop.public.money + 3
        assert sold.tags == ["tag_double"]
    else:
        opened = open_paid_buffoon_pack_exact(shop, 0)
        assert [c.center_key for c in opened.public.consumables] == ["c_high_priestess"]
        assert "halu1" in opened.rng.nodes and "halu1" not in shop.rng.nodes
    cost = 6 if key == "j_diet_cola" else 4
    offered = _shatter_glass_with_scorer(seed, "offer", key, 2 if key == "j_diet_cola" else 1, cost, None, cost)
    assert not offered.tags and not offered.public.consumables


def _shatter_glass_with_scorer(seed, source, key, rarity, cost, edition, price, *, target_index=0):
    from games.balatro.env.action_encoding import action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    if source == "hand":
        run = start_supported_nonboss_blind(run)
    else:
        run.draw_pile = run.require_playing_card_order()
        run = draw_retained_spectral_pack_hand(run)
        run.public.phase = "TAROT_PACK"
        run.pack_return_phase = "BLIND_SELECT"
        run.pack_choices = ["c_hanged_man" if source == "offer" else "c_lovers", "c_tower", "c_devil", "c_star"]
        run.pack_choices_remaining = 1
    if source != "offer":
        run = generate_forced_held_consumables(run, "c_hanged_man")
    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem(key, rarity, cost, edition, price, True)
    )
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)
    target = run.public.hand[target_index]
    target.enhancement = "Glass"
    before = serialize_headless_run_state(run)
    if source == "hand":
        projected = public_observation_state(run.public)
        expose_held_tarot_to_tactical_policy(run, projected)
        assert (target_index,) in projected.consumables[0].target_groups
        result = use_held_targeted_tarot_exact(run, 0, (target_index,))
    else:
        engine = PackTransitionEngine()
        if source == "offer":
            action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target_index})
        else:
            action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": target_index})
        assert legal_action_mask(engine.legal_actions(run)).values[action_index(action)]
        if edition is None:
            for field, value in (
                ("mult", 5), ("mult", 4.0), ("debuffed", True),
                ("center", "j_jolly" if key != "j_jolly" else "j_sly"),
                ("edition", "Foil" if key != "j_joker" else "Unknown"),
            ):
                blocked = run.copy()
                setattr(blocked.public.jokers[0], field, value)
                assert action not in engine.legal_actions(blocked)
        result = engine.step(run, action)
        assert result.pack_choices_remaining == int(source == "inventory")
    assert serialize_headless_run_state(run) == before
    restored = restore_headless_run_state(serialize_headless_run_state(result))
    assert restored.public.glass_cards_destroyed == 1
    assert restored.removed_original_cards == ((target.rank, target.suit),)
    assert restored.consumable_usage_counts == {"c_hanged_man": 1}
    assert restored.rng_snapshot() == run.rng_snapshot()
    survivor, = restored.public.jokers
    assert type(survivor) is type(joker)
    assert vars(survivor) == {**vars(joker), "debuffed": False}
    assert restored.require_joker_order_state().physical_order[0] is survivor
    if source == "hand":
        return restored
    if source == "inventory":
        restored = engine.step(restored, EnvAction.from_alias("SKIP_PACK"))
    dealt = start_supported_nonboss_blind(restored)
    assert len(dealt.require_playing_card_order()) == 51
    assert dealt.public.glass_cards_destroyed == 1
    assert not any(c.enhancement == "Glass" for c in dealt.require_playing_card_order())
    return dealt


@pytest.mark.parametrize("count,glass_count", [(1, 0), (2, 0), (1, 1), (2, 1), (2, 2)])
def test_arcana_hanged_man_removes_only_the_selected_physical_cards(count, glass_count):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(15)
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_hanged_man", "c_tower", "c_lovers", "c_devil"]
    run.pack_choices_remaining = 1
    source = run.public.hand[0]
    append_playing_card_copy(run, source)
    copy = run.public.hand[-1]
    assert copy is not source and (copy.rank, copy.suit) == (source.rank, source.suit)
    engine = PackTransitionEngine()
    params = {"option_index": 0, "target_index": 0}
    if count == 2:
        params["second_target_index"] = 1
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", params)

    run.public.glass_cards_destroyed = 2
    if glass_count:
        for card in run.public.hand[:glass_count]:
            card.enhancement = "Glass"
    else:
        source.enhancement = "Stone"
    before = serialize_headless_run_state(run)
    if glass_count:
        from games.balatro.jokers.glass_joker import GlassJoker

        blocked = run.copy()
        blocked.public.jokers.append(GlassJoker())
        assert pick not in engine.legal_actions(blocked)
        with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
            engine.step(blocked, pick)
        assert blocked.public.glass_cards_destroyed == 2 and len(blocked.public.hand) == 9
    assert pick in engine.legal_actions(run)
    removed_faces = [(card.rank, card.suit) for card in run.public.hand[:count]]
    expected_faces = [(card.rank, card.suit) for card in run.require_playing_card_order()]
    for face in removed_faces:
        expected_faces.remove(face)
    result = engine.step(run, pick)

    assert serialize_headless_run_state(run) == before
    result = restore_headless_run_state(serialize_headless_run_state(result))
    assert result.public.glass_cards_destroyed == 2 + glass_count
    assert result.public.phase == "BLIND_SELECT"
    assert len(run.require_playing_card_order()) == 53
    assert len(result.require_playing_card_order()) == len(result.draw_pile) == 53 - count
    assert [(card.rank, card.suit) for card in result.require_playing_card_order()] == expected_faces
    retained = result.require_playing_card_order()[-1]
    assert (retained.rank, retained.suit, retained.enhancement) == (copy.rank, copy.suit, copy.enhancement)
    assert any(card is retained for card in result.draw_pile)
    assert not any(card.is_stone for card in result.public.owned_deck)
    assert result.consumable_usage_counts == {"c_hanged_man": 1}
    assert result.rng_snapshot() == run.rng_snapshot()

    run.pack_return_phase = "SHOP"
    run.pack_choices.append("c_hermit")
    paid = engine.step(run, pick)
    assert paid.public.glass_cards_destroyed == 2 + glass_count
    assert paid.public.phase == "SHOP" and paid.public.shop_active
    assert paid.removed_original_cards == tuple(sorted(removed_faces))
    assert [(card.rank, card.suit) for card in paid.require_playing_card_order()] == expected_faces
    assert paid.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize(
    ("prior_enhancement", "edition", "seal", "score", "payout"),
    [
        (None, None, None, 55, 0),
        ("Bonus", None, None, 55, 0),
        ("Mult", None, None, 55, 0),
        ("Gold", None, None, 55, 0),
        ("Stone", None, None, 55, 0),
        ("Gold", "Foil", "Red", 205, 0),
        (None, "Polychrome", "Gold", 82, 3),
    ],
)
def test_arcana_tower_converts_card_and_preserves_modifiers_through_play(
    prior_enhancement, edition, seal, score, payout,
):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.deal import deal_supported_round_start
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset("TESTSEED")
    run.draw_pile = list(run.require_playing_card_order())
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_tower", "c_lovers", "c_moon", "c_devil"]
    run.pack_choices_remaining = 1
    target = next(i for i, card in enumerate(run.public.hand) if (card.rank, card.suit) == ("9", "Spades"))
    source = run.public.hand[target]
    source.enhancement = prior_enhancement
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target})
    engine = PackTransitionEngine()
    source.edition = "Negative"
    assert action not in engine.legal_actions(run)
    source.edition = edition
    source.seal = seal
    assert action in engine.legal_actions(run)

    picked = engine.step(run, action)

    assert picked.public.phase == "BLIND_SELECT"
    assert picked.consumable_usage_counts == {"c_tower": 1}
    assert picked.rng_snapshot() == run.rng_snapshot()
    assert source.enhancement == prior_enhancement
    picked = restore_headless_run_state(serialize_headless_run_state(picked))
    picked.draw_pile.clear()
    picked.public.phase = "DRAW_TO_HAND"
    picked.public.blind.tag_key = None
    picked.public.hands_remaining = 4
    dealt = deal_supported_round_start(picked)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)
    public = public_observation_state(dealt.public).hand[index]
    assert (public.rank, public.suit) == ("?", "?")
    assert (public.edition, public.seal) == (edition, seal)

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == score
    assert result.public.money == dealt.public.money + payout
    (stone,) = result.public.discard_pile
    assert (stone.edition, stone.seal) == (edition, seal)
    assert stone.is_stone and (stone.rank, stone.suit) == ("9", "Spades")
    assert any(owned is stone for owned in result.public.owned_deck)


@pytest.mark.parametrize("use_lovers", [False, True])
def test_arcana_tower_snapshot_preserves_stone_during_second_pick(use_lovers):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset("TESTSEED")
    run.draw_pile = list(run.require_playing_card_order())
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_tower", "c_lovers", "c_moon", "c_devil", "c_star"]
    run.pack_choices_remaining = 2
    original = run.public.hand[0]
    engine = PackTransitionEngine()
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0})

    picked = engine.step(run, action)
    snapshot = serialize_headless_run_state(picked)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    assert restored.public.phase == "TAROT_PACK"
    assert restored.pack_choices == run.pack_choices[1:]
    assert restored.pack_choices_remaining == 1
    stone = restored.public.hand[0]
    assert stone.is_stone and (stone.rank, stone.suit) == (original.rank, original.suit)
    assert any(card is stone for card in restored.require_playing_card_order())

    if use_lovers:
        finish = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0})
        expected_enhancement = "Wild"
        expected_usage = {"c_tower": 1, "c_lovers": 1}
    else:
        finish = EnvAction.from_alias("SKIP_PACK", {})
        expected_enhancement = "Stone"
        expected_usage = {"c_tower": 1}
    closed = engine.step(restored, finish)
    assert closed.public.phase == "BLIND_SELECT"
    assert closed.consumable_usage_counts == expected_usage
    assert closed.rng_snapshot() == restored.rng_snapshot()
    (retained,) = [card for card in closed.draw_pile if card.enhancement == expected_enhancement]
    assert (retained.rank, retained.suit) == (original.rank, original.suit)
    assert stone.is_stone
    assert any(card is retained for card in closed.public.owned_deck)

    snapshot["private"]["pack_choices"][0] = "c_pluto"
    with pytest.raises(HeadlessTransitionError, match="exact blind-choice offer state"):
        restore_headless_run_state(snapshot)

    picked.pack_choices[0] = "c_pluto"
    with pytest.raises(HeadlessTransitionError, match="exact blind-choice offer state"):
        serialize_headless_run_state(picked)


@pytest.mark.parametrize(("seed", "suit", "shatters"), [(4, "Diamonds", True), (6, "Spades", False)])
def test_arcana_justice_original_six_preserves_removal_authority(seed, suit, shatters):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.deal import deal_supported_round_start
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(seed)
    order = run.require_playing_card_order()
    six = next(card for card in order if (card.rank, card.suit) == ("6", suit))
    run.draw_pile = [card for card in order if card is not six] + [six]
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_justice", "c_lovers", "c_moon", "c_devil"]
    run.pack_choices_remaining = 1
    engine = PackTransitionEngine()
    target = next(i for i, card in enumerate(run.public.hand) if card.rank == "6")
    other = next(i for i, card in enumerate(run.public.hand) if card.rank != "6")
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": other}) in engine.legal_actions(run)
    picked = engine.step(
        run, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target})
    )
    picked.draw_pile.clear()
    picked.public.phase = "DRAW_TO_HAND"
    picked.public.blind.tag_key = None
    picked.public.hands_remaining = 4
    picked.public.blind.requirement = 20
    dealt = deal_supported_round_start(picked)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_glass)
    expected_rng = dealt.copy()
    assert (expected_rng.rng.random("glass") < 0.25) is shatters

    played = apply_supported_ordinary_play(dealt, (index,))

    assert played.public.score == 22
    assert played.rng_snapshot() == expected_rng.rng_snapshot()
    assert played.removed_original_cards == ((("6", suit),) if shatters else ())
    snapshot = serialize_headless_run_state(played)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    assert len(restored.require_playing_card_order()) == 52 - int(shatters)
    assert any(card.rank == "6" and card.suit == suit for card in restored.public.owned_deck) is not shatters
    cashed_out = cash_out_baseline_ordinary_blind(restored)
    assert cashed_out.public.phase == "SHOP"
    assert len(cashed_out.draw_pile) == 52 - int(shatters)
    assert cashed_out.removed_original_cards == played.removed_original_cards
    assert any(card.rank == "6" and card.suit == suit for card in cashed_out.draw_pile) is not shatters

def test_arcana_justice_shatters_original_rank_without_removing_its_copy():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.deal import deal_supported_round_start
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(73)
    identity = ("9", "Spades")
    original = next(card for card in run.require_playing_card_order() if (card.rank, card.suit) == identity)
    append_playing_card_copy(run, original)
    order = run.require_playing_card_order()
    run.public.hand.clear()
    run.public.deck = list(order)
    run.draw_pile = [card for card in order if card is not original] + [original]
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_justice", "c_lovers", "c_moon", "c_devil"]
    run.pack_choices_remaining = 1
    duplicate = run.require_playing_card_order()[-1]
    target = next(i for i, card in enumerate(run.public.hand) if card is not duplicate and (card.rank, card.suit) == identity)
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": target})
    picked = PackTransitionEngine().step(run, action)
    picked.draw_pile.clear()
    picked.public.phase = "DRAW_TO_HAND"
    picked.public.blind.tag_key = None
    picked.public.hands_remaining = 4
    dealt = deal_supported_round_start(picked)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_glass)

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == 28
    assert result.removed_original_cards == (identity,)
    snapshot = serialize_headless_run_state(result)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    survivors = restored.require_playing_card_order()
    (copy,) = [card for card in survivors if (card.rank, card.suit) == identity]
    assert copy is survivors[-1] and not copy.is_glass
    assert any(card is copy for card in restored.public.owned_deck)
    snapshot["private"]["removed_base_six_suits"] = {"$tuple": ["Spades"]}
    with pytest.raises(HeadlessTransitionError, match="invalid original-card removal history"):
        restore_headless_run_state(snapshot)

@pytest.mark.parametrize(("seed", "held", "edition", "price", "node"), [
    (0, True, None, 2, "0x1.1580c74ba27f9p-3"),
    (2, True, "Holographic", 5, "0x1.ea6d7dfb5730bp-1"),
    (3, False, "Foil", 4, "0x1.ddf6fab0fb63dp-1"),
    (70, False, "Polychrome", 7, "0x1.764e647493378p-1"),
])
def test_wheel_uses_exact_roll_order_and_reprices_base_joker(seed, held, edition, price, node):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.consumable_use import ConsumableTransitionEngine
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    key = "c_wheel_of_fortune"
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True)
    )
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)
    if held:
        run.public.phase = "SHOP"
        run.public.shop_active = True
        run.public.consumables = [GeneratedShopConsumableItem("Tarot", key, 3, 3, True)]
        engine = ConsumableTransitionEngine()
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
        unsupported = run.copy()
        unsupported.public.jokers[0].center = "j_jolly"
        assert action not in engine.legal_actions(unsupported)
        assert unsupported.rng_snapshot() == run.rng_snapshot()
        result = engine.step(run, action)
    else:
        run.draw_pile = list(run.require_playing_card_order())
        run = draw_retained_spectral_pack_hand(run)
        run.public.phase = "TAROT_PACK"
        run.pack_return_phase = "BLIND_SELECT"
        run.pack_choices = [key, "c_lovers", "c_moon", "c_devil"]
        run.pack_choices_remaining = 1
        result = PackTransitionEngine().step(run, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}))

    (owned,) = result.public.jokers
    assert (owned.edition, owned.cost, owned.sell_cost) == (edition, price, price // 2)
    assert result.public.joker_slots == 5
    assert result.public.consumables == []
    assert result.consumable_usage_counts == {key: 1}
    assert result.rng_snapshot()["nodes"]["wheel_of_fortune"] == node
    assert "wheel_of_fortune" not in run.rng.nodes
