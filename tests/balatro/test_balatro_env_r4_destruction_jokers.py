"""Destruction is a separate event from scoring and discarding."""

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import (
    expose_held_tarot_to_tactical_policy,
    use_held_targeted_tarot_exact,
)
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact
from games.balatro.env.observation_encoding import EDITION_ORDER, PUBLIC_OBSERVATION_SCHEMA, encode_public_observation
from games.balatro.env.state import EnvStateFrame
from games.balatro.env.joker_sale import sell_joker_exact
from games.balatro.env.pack import PackTransitionEngine
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.public_observation import public_tactical_observation
from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.shop_generation_state import (
    eligible_joker_keys_from_state,
    suppress_visible_shop_jokers_from_generation_pool,
)
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.shop_joker_generation import (
    OrdinaryShopJokerDescriptor,
    acquire_generated_owned_joker,
)
from games.balatro.env.tactical_transition import apply_supported_tactical_discard
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError, ShopTransitionEngine


def _start(seed=0):
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    return run


def _pack(run, center):
    run.draw_pile = run.require_playing_card_order()
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "TAROT_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = [center, "c_tower", "c_lovers", "c_devil"]
    run.pack_choices_remaining = 1
    return run


def _restore(run):
    return HeadlessRunState.restore(run.serialize())


def _acquire(run, key):
    rarity, price = {"j_glass": (2, 6), "j_caino": (4, 20), "j_sixth_sense": (2, 6), "j_trading": (2, 6)}[key]
    return acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, rarity, price, None, 0))


def _ready(source, *keys, seed=0):
    run = _start(seed)
    for key in keys:
        run = _acquire(run, key)
    if source == "pack":
        return _pack(run, "c_hanged_man")
    return generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_hanged_man")


def _remove(run, indices):
    if run.public.phase == "TAROT_PACK":
        params = {"option_index": 0, "target_index": indices[0]}
        if len(indices) == 2:
            params["second_target_index"] = indices[1]
        action = EnvAction.from_alias("CHOOSE_PACK_OPTION", params)
        engine = PackTransitionEngine()
        assert action in engine.legal_actions(run)
        return engine.step(run, action)
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    assert indices in view.consumables[0].target_groups
    return use_held_targeted_tarot_exact(run, 0, indices)


def test_glass_joker_requires_unlocked_pool_and_permanent_glass_then_buys_and_sells():
    run = _start()
    run.public.phase = "SHOP"
    run.public.shop_active = True
    run.public.money = 12
    run.require_playing_card_order()[0].enhancement = "Glass"
    assert "j_glass" not in eligible_joker_keys_from_state(run, 2)
    record = {"key": "j_glass", "rarity": 2, "cost": 6, "unlocked": False}
    run.public.joker_generation_pools["2"].append(record)
    assert "j_glass" not in eligible_joker_keys_from_state(run, 2)
    record["unlocked"] = True
    assert "j_glass" in eligible_joker_keys_from_state(run, 2)

    item = GeneratedShopJokerItem("j_glass", 2, 6, None, 6, False)
    run = suppress_visible_shop_jokers_from_generation_pool(run, [item])
    run.public.shop_jokers = [item]
    engine = ShopTransitionEngine()
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    assert buy in engine.legal_actions(run)
    bought = _restore(engine.step(run, buy))
    assert bought.public.money == 6
    assert bought.generated_center_discovered("j_glass") is True
    assert "j_glass" not in eligible_joker_keys_from_state(bought, 2)
    joker, = bought.public.jokers
    assert (joker.center, joker.x_mult, joker.sell_cost) == ("j_glass", 1.0, 3)
    sold = sell_joker_exact(bought, 0)
    assert sold.public.money == 9
    assert "j_glass" in eligible_joker_keys_from_state(sold, 2)
    sold.require_playing_card_order()[0].enhancement = None
    assert "j_glass" not in eligible_joker_keys_from_state(sold, 2)


@pytest.mark.parametrize(("seed", "center"), [(8, "j_caino"), (1, "j_chicot")])
def test_soul_legendary_is_restorable_but_never_an_ordinary_offer(seed, center):
    run = _pack(_start(seed), "c_soul")
    engine = PackTransitionEngine()
    choose = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    full = run.copy()
    full.public.joker_slots = 0
    assert choose not in engine.legal_actions(full)
    result = _restore(engine.step(run, choose))
    joker, = result.public.jokers
    assert (joker.center, joker.sell_cost) == (center, 10)
    if center == "j_caino":
        assert joker.x_mult == 1.0
    else:
        from games.balatro.blinds.blind import Blind, BlindType
        from games.balatro.env.blind_start import prepare_supported_resource_boss_start

        selected = result.copy()
        selected.public.blind = Blind(BlindType.BOSS, 20000)
        selected.public.boss_name = "The Needle"
        disabled = prepare_supported_resource_boss_start(selected)
        assert disabled.public.blind.disabled and disabled.public.hands_remaining == 4
        assert disabled.boss_hands_sub is None
    assert result.generated_center_discovered(center) is True
    assert center not in eligible_joker_keys_from_state(result, 4)
    assert result.public.money == run.public.money
    result.public.phase = "SHOP"
    result.public.shop_active = True
    sold = sell_joker_exact(result, 0)
    assert sold.public.money == run.public.money + 10
    assert center in eligible_joker_keys_from_state(sold, 4)
    sold.public.money = 25
    sold.public.shop_jokers = [GeneratedShopJokerItem(center, 4, 20, None, 20, True)]
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    assert buy not in ShopTransitionEngine().legal_actions(sold)
    with pytest.raises(HeadlessTransitionError, match="rarity"):
        sold.serialize()


@pytest.mark.parametrize("source", ["hand", "pack"])
@pytest.mark.parametrize("targets,glass,faces", [((0, 1), 0, 1), ((0, 1), 1, 1), ((1, 2), 2, 2)])
def test_hanged_man_counts_each_selected_identity_once(source, targets, glass, faces):
    run = _ready(source, "j_glass", "j_caino")
    assert [c.rank for c in run.public.hand[:3]] == ["A", "K", "Q"]
    for i in targets[:glass]:
        run.public.hand[i].enhancement = "Glass"
    before = run.serialize()
    after = _restore(_remove(run, targets))
    assert run.serialize() == before
    assert after.rng_snapshot() == run.rng_snapshot()
    assert after.public.glass_cards_destroyed == glass
    assert len(after.require_playing_card_order()) == 50
    mults = [1 + glass * 0.75, 1 + faces]
    assert [j.x_mult for j in after.public.jokers] == mults
    if source == "hand":
        assert [j.x_mult for j in public_tactical_observation(after).jokers] == mults
        played = _restore(apply_supported_ordinary_play(after, (0,)))
        base = 16 if targets == (1, 2) else 15
        assert played.public.score == int(base * mults[0] * mults[1])
        assert [j.x_mult for j in played.public.jokers] == mults


@pytest.mark.parametrize("key,bad", [("j_glass", 1.5), ("j_caino", 1.75)])
def test_destruction_joker_invalid_growth_cannot_mask_or_mutate_cards(key, bad):
    run = _ready("hand", key)
    run.public.hand[1].enhancement = "Glass"
    payload = run.serialize()
    for value in (bad, True, float("nan"), 0.0):
        payload["public"]["jokers"][0]["x_mult"] = value
        with pytest.raises(HeadlessTransitionError, match="growth"):
            HeadlessRunState.restore(payload)
    run.public.jokers[0].x_mult = bad
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    assert not getattr(view.consumables[0], "target_groups", ())
    with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
        use_held_targeted_tarot_exact(run, 0, (1,))
    assert not run.removed_original_cards and not run.consumable_usage_counts


@pytest.mark.parametrize("seed,slot,shattered,canio,total", [
    (0, 1, 0, 1.0, 46),  # King survives, then Ace
    (4, 0, 1, 2.0, 82),  # Jack shatters, then Jack
    (5, 2, 1, 1.0, 58),  # Ten shatters, then Ace
])
def test_play_awards_destruction_growth_after_scoring(seed, slot, shattered, canio, total):
    run = _ready("hand", "j_glass", "j_caino", seed=seed)
    run.public.hand[slot].enhancement = "Glass"
    expected = run.copy().rng
    expected.random("glass")
    result = _restore(apply_supported_ordinary_play(run, (slot,)))
    assert result.rng.nodes == expected.nodes
    assert result.public.score == 30
    assert result.public.glass_cards_destroyed == shattered
    assert [j.x_mult for j in result.public.jokers] == [1 + 0.75 * shattered, canio]
    assert apply_supported_ordinary_play(result, (0,)).public.score == total


@pytest.mark.parametrize("seed,rolled", [(4, True), (6, False)])
def test_sixth_sense_destroys_glass_six_once_even_when_glass_roll_misses(seed, rolled):
    run = _ready("hand", "j_glass", "j_sixth_sense", seed=seed)
    index = next(i for i, card in enumerate(run.public.hand) if card.rank == "6")
    run.public.hand[index].enhancement = "Glass"
    expected = run.copy().rng
    assert (expected.random("glass") < 0.25) is rolled
    result = apply_supported_ordinary_play(run, (index,))
    assert result.rng.nodes["glass"] == expected.nodes["glass"]
    assert len(result.require_playing_card_order()) == 51
    assert len(result.public.consumables) == 2
    assert result.public.score == 22
    assert result.public.glass_cards_destroyed == 1
    assert result.public.jokers[0].x_mult == 1.75


def test_discarding_a_glass_face_is_not_destruction():
    run = _ready("hand", "j_glass", "j_caino")
    run.public.hand[1].enhancement = "Glass"
    result = _restore(apply_supported_tactical_discard(run, (1,)))
    assert result.public.discards_remaining == 3
    assert result.public.glass_cards_destroyed == 0
    assert len(result.require_playing_card_order()) == 52
    assert [j.x_mult for j in result.public.jokers] == [1.0, 1.0]


@pytest.mark.parametrize("source", ["hand", "pack"])
def test_debuffed_destruction_jokers_are_inert(source):
    run = _ready(source, "j_caino", "j_glass")
    run.public.hand[1].enhancement = "Glass"
    for joker in run.public.jokers:
        joker.debuffed = True
    after = _restore(_remove(run, (1,)))
    assert after.public.glass_cards_destroyed == 1
    assert all(j.debuffed and j.x_mult == 1.0 for j in after.public.jokers)


def test_generated_trance_snapshot_requires_a_target_and_preserves_mixed_inventory():
    from copy import deepcopy

    from games.balatro.env.consumable_use import use_supported_consumable_exact
    from games.balatro.env.spectral_inventory import GeneratedHeldSpectral

    run = _ready("hand", "j_sixth_sense", seed=4)
    index = next(i for i, card in enumerate(run.public.hand) if card.rank == "6")
    played = apply_supported_ordinary_play(run, (index,))
    payload = played.serialize()
    restored = HeadlessRunState.restore(payload)
    assert restored.public.consumables[0] == run.public.consumables[0]
    assert restored.public.consumables[1] == GeneratedHeldSpectral("c_trance", 4)
    from games.balatro.env.consumable_use import use_tactical_targeted_consumable_exact

    with pytest.raises(HeadlessTransitionError, match="held Spectral effect requires a selected hand target"):
        use_supported_consumable_exact(restored, 1)
    used = _restore(use_tactical_targeted_consumable_exact(restored, 1, (0,)))
    assert used.public.consumables == restored.public.consumables[:1]
    assert used.public.hand[0].seal == "Blue"
    assert used.rng_snapshot() == restored.rng_snapshot()
    assert restored.serialize() == payload
    for update in (
        {"center_key": "c_soul"}, {"center_key": "c_black_hole"}, {"center_key": "c_fool"},
        {"price": 0}, {"price": True}, {"price": 4.0}, {"price": 5}, {"edition": "Negative"},
    ):
        invalid = deepcopy(payload)
        invalid["public"]["consumables"][1]["fields"].update(update)
        with pytest.raises(HeadlessTransitionError):
            HeadlessRunState.restore(invalid)
    invalid = deepcopy(payload)
    del invalid["public"]["consumables"][1]["fields"]["price"]
    with pytest.raises(HeadlessTransitionError, match="Spectral record"):
        HeadlessRunState.restore(invalid)
    invalid = deepcopy(payload)
    items = invalid["public"]["consumables"]
    items[0] = deepcopy(items[1])
    with pytest.raises(HeadlessTransitionError, match="Spectral inventory"):
        HeadlessRunState.restore(invalid)
    invalid = deepcopy(payload)
    invalid["public"]["consumable_slots"] = 1
    with pytest.raises(HeadlessTransitionError, match="capacity"):
        HeadlessRunState.restore(invalid)
    played.generation_discovery["c_trance"] = False
    with pytest.raises(HeadlessTransitionError, match="authority"):
        played.serialize()


@pytest.mark.parametrize("key,rarity,cost,edition", [("j_glass", 2, 6, "Foil"), ("j_caino", 4, 20, "Unknown")])
def test_destruction_joker_rejects_unsupported_edition(key, rarity, cost, edition):
    reason = "unsupported Joker edition" if edition == "Unknown" else "acquisition is not exact"
    with pytest.raises(HeadlessTransitionError, match=reason):
        acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(_start(), key, rarity, cost, edition, 0))


def test_pareidolia_canio_counts_removed_stone_and_ace_as_faces():
    run = _acquire(_start(48), "j_caino")
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, "j_pareidolia", 2, 5, None, 0))
    held = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_hanged_man")
    assert [card.rank for card in held.public.hand[:2]] == ["A", "A"]
    held.public.hand[0].enhancement = "Stone"
    view = public_tactical_observation(held)
    expose_held_tarot_to_tactical_policy(held, view)
    assert (0, 1) in view.consumables[0].unscored_groups
    assert (0, 1) not in view.consumables[0].target_groups
    result = _restore(use_held_targeted_tarot_exact(held, 0, (0, 1)))
    assert result.public.jokers[0].x_mult == 3 and len(result.public.owned_deck) == 50



@pytest.mark.parametrize("full", [False, True])
def test_trading_card_glass_face_triggers_one_shatter_and_preserves_purple_seal_order(full):
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot

    run = _ready("hand", "j_glass", "j_caino", "j_trading")
    if full:
        run = generate_forced_held_consumables(run, "c_hermit")
    source = run.public.hand[1]
    source.enhancement = "Glass"
    source.seal = "Purple"
    before = run.serialize()
    expected = run if full else generate_held_tarot(run, key_append="8ba")
    after = _restore(apply_supported_tactical_discard(run, (1,)))
    assert after.public.money == run.public.money + 3
    assert [joker.x_mult for joker in after.public.jokers[:2]] == [1.75, 2.0]
    assert after.public.glass_cards_destroyed == 1
    assert after.public.consumables == expected.public.consumables
    assert after.rng_snapshot() == expected.rng_snapshot()
    assert after.removed_original_cards == ((source.rank, source.suit),)
    assert len(after.public.owned_deck) == 51 and not after.discard_pile
    assert len(after.public.hand) == 8 and len(after.draw_pile) == len(run.draw_pile) - 1
    assert (after.public.discards_used, after.public.discards_remaining) == (1, 3)
    assert run.serialize() == before


def test_two_trading_cards_pay_twice_and_destroy_only_the_selected_copy():
    from dataclasses import replace
    from games.balatro.env.dna_copy import append_new_playing_card_to_hand

    run = _ready("hand", "j_trading", "j_trading")
    original = run.public.hand[0]
    append_new_playing_card_to_hand(run, replace(original))
    result = _restore(apply_supported_tactical_discard(run, (8,)))
    assert result.public.money == run.public.money + 6
    assert len(result.public.owned_deck) == 52 and not result.removed_original_cards
    assert not result.discard_pile and len(result.draw_pile) == len(run.draw_pile)
    assert sum((c.rank, c.suit) == (original.rank, original.suit) for c in result.public.hand) == 1


@pytest.mark.parametrize("center,seeds", [
    ("j_caino", (144, 322, 1076, 3130)),
    ("j_triboulet", (210, 139, 2781, 1732)),
    ("j_yorick", (251, 1032, 1959, 1895)),
    ("j_chicot", (268, 173, 971, 3296)),
    ("j_perkeo", (57, 64, 1110, 429)),
])
@pytest.mark.parametrize("index,edition,cost,score", [
    (0, "Foil", 22, 164),
    (1, "Holographic", 23, 384),
    (2, "Polychrome", 25, 96),
    (3, "Negative", 25, 64),
])
def test_soul_seeded_edition_lifecycle(center, seeds, index, edition, cost, score):
    run = _pack(_start(seeds[index]), "c_soul")
    engine = PackTransitionEngine()
    choose = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    full = run.copy()
    full.public.joker_slots = 0
    before = full.rng_snapshot()
    assert choose not in engine.legal_actions(full)
    assert full.rng_snapshot() == before
    result = _restore(engine.step(run, choose))
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.cost, joker.sell_cost) == (center, edition, cost, cost // 2)
    assert result.public.joker_slots == 5 + (edition == "Negative")
    assert result.generated_center_discovered(center)
    assert center not in eligible_joker_keys_from_state(result, 4)
    obs = encode_public_observation(EnvStateFrame(result.public))
    assert obs.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("jokers.0.edition")] == EDITION_ORDER.index(edition) + 1

    # Two Aces leave the five independent Legendary effects neutral.
    active = _start(48)
    active.public.jokers = result.public.jokers
    active.joker_order_state = result.joker_order_state
    active.public.joker_slots = result.public.joker_slots
    played = apply_supported_ordinary_play(start_supported_nonboss_blind(active), (0, 1))
    assert played.public.score == score

    destroyed = _restore(destroy_inventory_only_joker_exact(result, 0))
    assert destroyed.public.money == run.public.money
    result.public.phase = "SHOP"
    result.public.shop_active = True
    sold = _restore(sell_joker_exact(result, 0))
    assert sold.public.money == run.public.money + cost // 2
    for removed in (sold, destroyed):
        assert not removed.public.jokers and removed.public.joker_slots == 5
        assert center in eligible_joker_keys_from_state(removed, 4)
