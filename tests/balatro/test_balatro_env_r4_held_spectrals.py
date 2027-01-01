"""Held Spectrals through the same public action boundary as Play and Discard."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from games.balatro.actions import USE_CONSUMABLE, BalatroAction
from games.balatro.consumable import ConsumableContext
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral, generate_held_spectral
from games.balatro.env.tactical_transition import (
    apply_planned_tactical_step_with_evidence,
    apply_supported_tactical_discard,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


def _dealt(seed):
    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    if seed == 8:
        run.public.hand_levels["PAIR"] = 1000
    generate_held_spectral(run)
    return start_supported_nonboss_blind(run)


def _choose(state, slot=0, indices=(0,)):
    return SimpleNamespace(action=BalatroAction(
        USE_CONSUMABLE, target=state.consumables[slot], cards=[state.hand[i] for i in indices],
    ))


def _use(seed, key, rank, seal):
    run = _dealt(seed)
    assert run.public.consumables == [GeneratedHeldSpectral(key, 4)]
    run.public.last_tarot_planet = "c_fool"
    if seal == "Red":
        run.public.hand[0].seal = "Gold"
    run = HeadlessRunState.restore(run.serialize())
    before = run.serialize()

    def decide(state):
        item, = state.consumables
        assert state.hand[0].rank == rank
        assert item.category == "SPECTRAL"
        assert item.price == 4 and item.discovered
        assert item.get_target_cards(state) == [[card] for card in state.hand]
        assert item.can_use(ConsumableContext(state=state, cards=[state.hand[0]]))
        assert not item.can_use(ConsumableContext(state=state, cards=state.hand[:2]))
        preview = deepcopy(state)
        preview.consumables[0].use(ConsumableContext(state=preview, cards=[preview.hand[0]]))
        assert preview.hand[0].seal == seal
        preview.hand[0].face_down = True
        with pytest.raises(HeadlessTransitionError, match="visible Spectral targets"):
            preview.consumables[0].use(ConsumableContext(state=preview, cards=[preview.hand[0]]))
        assert state.hand[0].seal == ("Gold" if seal == "Red" else None)
        return _choose(state)

    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.serialize() == before
    assert evidence.selected_hand_indices == (0,)
    assert evidence.action.target is evidence.before.consumables[0]
    assert evidence.action.cards[0] is evidence.before.hand[0]
    assert evidence.before.hand[0].seal == ("Gold" if seal == "Red" else None)
    assert evidence.after.hand[0].seal == seal and not evidence.after.consumables
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert restored.public.money == run.public.money
    assert restored.public.last_tarot_planet == "c_fool"
    assert restored.consumable_usage_counts == {key: 1}
    assert restored.consumable_usage_totals["spectral"] == restored.consumable_usage_totals["all"] == 1
    assert not restored.public.consumables
    assert [c.seal for c in restored.public.hand] == [seal] + [None] * 7
    sealed, = [c for c in restored.require_playing_card_order() if c.seal]
    assert sealed is restored.public.hand[0]
    return restored


def test_talisman_pays_only_when_the_queen_scores():
    used = _use(2, "c_talisman", "Q", "Gold")
    scored = apply_supported_ordinary_play(used, (0,))
    kicker = apply_supported_ordinary_play(used, (0, 3, 4))
    assert scored.public.money == used.public.money + 3
    assert kicker.public.last_played_hand == "PAIR"
    assert kicker.public.money == used.public.money


def test_deja_vu_replaces_gold_and_scores_the_jack_twice():
    used = _use(32, "c_deja_vu", "J", "Red")
    scored = apply_supported_ordinary_play(used, (0,))
    assert scored.public.score == 5 + 10 * 2
    assert scored.public.money == used.public.money


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("seed,key,rank,seal,reward", [
    (8, "c_trance", "K", "Blue", "c_mercury"),
    (0, "c_medium", "A", "Purple", "c_empress"),
])
def test_held_seal_respects_capacity_at_reward_time(seed, key, rank, seal, reward, full):
    used = _use(seed, key, rank, seal)
    if full:
        used = generate_forced_held_consumables(used, "c_hermit", used.public.consumable_slots)
    if seal == "Blue":
        cleared = apply_supported_ordinary_play(used, (2, 3))
        assert cleared.public.last_played_hand == "PAIR"
        result = cash_out_baseline_ordinary_blind(cleared)
    else:
        result = apply_supported_tactical_discard(used, (0,))
    restored = HeadlessRunState.restore(result.serialize())
    expected = ["c_hermit"] * used.public.consumable_slots if full else [reward]
    assert [item.center_key for item in restored.public.consumables] == expected


@pytest.mark.parametrize("bad", ["price", "capacity", "usage", "discovery", "facing", "missing", "multiple"])
def test_held_seal_denies_unsupported_use_before_consumption(bad):
    run = _dealt(2)
    state = run.public
    if bad == "price":
        state.consumables[0] = GeneratedHeldSpectral("c_talisman", 3)
    elif bad == "capacity":
        state.consumable_slots = 0
    elif bad == "usage":
        run.consumable_usage_observed = False
    elif bad == "discovery":
        run.generation_discovery["c_talisman"] = False
    elif bad == "facing":
        state.hand[0].facing_observed = False
    indices = {"missing": (), "multiple": (0, 1)}.get(bad, (0,))

    def decide(view):
        groups = getattr(view.consumables[0], "target_groups", ())
        assert indices not in groups
        return _choose(view, indices=indices)

    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.rng_snapshot() == before
    assert state.consumables and not run.consumable_usage_counts
    assert all(card.seal is None for card in state.hand)


def test_held_seal_on_stone_does_not_expose_or_preview_its_base():
    run = _dealt(2)
    run.public.hand[0].enhancement = "Stone"

    def decide(view):
        item, = view.consumables
        stone = view.hand[0]
        assert stone.rank == "?"
        assert item.get_unscored_target_cards(view) == [[stone]]
        assert not item.can_use(ConsumableContext(state=view, cards=[stone]))
        return _choose(view)

    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.after.hand[0].rank == "?"
    assert evidence.after.hand[0].seal == "Gold"
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.public.hand[0].rank == "Q" and restored.public.hand[0].is_stone
    assert restored.public.hand[0].seal == "Gold"


def test_frozen_planner_uses_deja_vu_before_the_last_two_pair_to_clear():
    from games.balatro.actions import PLAY_CARDS
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine

    run = _dealt(48)
    assert run.public.consumables[0].center_key == "c_deja_vu"
    run.public.score = 160
    run.public.hands_remaining = 1
    run.public.discards_remaining = 0
    run = HeadlessRunState.restore(run.serialize())
    assert run.public.blind.requirement == 300
    assert [card.rank for card in run.public.hand[:4]] == ["A", "A", "K", "K"]
    control = run.copy()
    control.public.consumables.clear()
    lost, plain = apply_planned_tactical_step_with_evidence(control, make_ppo_tactical_decision_engine())
    assert plain.action.name == PLAY_CARDS and plain.selected_hand_indices == (0, 1, 2, 3)
    assert (lost.public.score, lost.public.phase) == (284, "GAME_OVER")

    planner = make_ppo_tactical_decision_engine()
    used, use = apply_planned_tactical_step_with_evidence(run, planner)
    assert use.action.name == USE_CONSUMABLE
    target, = use.selected_hand_indices
    assert target in (2, 3) and used.public.hand[target].seal == "Red"
    assert used.public.hands_remaining == 1 and used.public.score == 160
    assert used.rng_snapshot() == run.rng_snapshot()
    restored = HeadlessRunState.restore(used.serialize())
    cleared, play = apply_planned_tactical_step_with_evidence(restored, planner)
    assert play.action.name == PLAY_CARDS and play.selected_hand_indices == plain.selected_hand_indices
    assert (cleared.public.score, cleared.public.phase) == (304, "ROUND_EVAL")


@pytest.mark.parametrize("seed,edition,score", [
    (22, "Polychrome", 56), (54, "Holographic", 525), (69, "Foil", 127),
])
def test_active_aura_is_commit_only_then_repeats_on_red_seal(seed, edition, score):
    run = _dealt(seed)
    assert run.public.consumables[0].center_key == "c_aura"
    run.public.hand[0].seal = "Red"
    run.public.hand[1].edition = "Foil"
    before = run.serialize()

    def decide(view):
        item, = view.consumables
        assert item.name == "Aura" and not item.get_target_cards(view)
        assert item.get_unscored_target_cards(view) == [[c] for i, c in enumerate(view.hand) if i != 1]
        context = ConsumableContext(state=view, cards=view.hand[:1])
        assert not item.can_use(context)
        with pytest.raises(HeadlessTransitionError):
            item.use(context)
        return _choose(view)

    expected = run.copy()
    expected.rng.random("aura")
    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.serialize() == before and used.rng_snapshot() == expected.rng_snapshot()
    assert evidence.before.hand[0].edition is None and evidence.after.hand[0].edition == edition
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.public.hand[0].seal == "Red" and restored.public.hand[1].edition == "Foil"
    assert not restored.public.consumables and restored.consumable_usage_counts == {"c_aura": 1}
    assert apply_supported_ordinary_play(restored, (0,)).public.score == score


@pytest.mark.parametrize("bad", ["edited", "hidden", "multiple"])
def test_active_aura_illegal_target_never_draws_or_spends(bad):
    run = _dealt(22)
    if bad == "edited":
        run.public.hand[0].edition = "Polychrome"
    if bad == "hidden":
        run.public.hand[0].face_down = True
    before = run.rng_snapshot()
    indices = (0, 1) if bad == "multiple" else (0,)

    def decide(view):
        assert indices not in getattr(view.consumables[0], "unscored_groups", ())
        return _choose(view, indices=indices)

    with pytest.raises(HeadlessTransitionError):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.rng_snapshot() == before
    assert run.public.consumables and not run.consumable_usage_counts


@pytest.mark.parametrize("enhancement", ["Bonus", "Stone"])
def test_active_cryptid_copies_two_physical_cards_and_refills_only_below_capacity(enhancement):
    run = _dealt(3)
    assert run.public.consumables[0].center_key == "c_cryptid"
    source = run.public.hand[0]
    source.enhancement, source.seal, source.edition = enhancement, "Red", "Foil"
    before = run.serialize()

    def decide(view):
        item, = view.consumables
        assert not item.get_target_cards(view)
        assert item.get_unscored_target_cards(view) == [[c] for c in view.hand]
        return _choose(view)

    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.serialize() == before and evidence.selected_hand_indices == (0,)
    restored = HeadlessRunState.restore(used.serialize())
    state = restored.public
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert restored.consumable_usage_counts == {"c_cryptid": 1} and not state.consumables
    assert len(state.hand) == 10 and len(state.owned_deck) == 54
    assert len({id(c) for c in state.owned_deck}) == 54
    assert state.hand[0] == state.hand[8] == state.hand[9] == source
    for i in (-1, -2):
        assert state.hand[i] is restored.require_playing_card_order()[i] is state.owned_deck[i]
    played = apply_supported_ordinary_play(restored, (8,))
    assert len(played.public.hand) == 9 and len(played.draw_pile) == len(restored.draw_pile)
    discarded = apply_supported_tactical_discard(restored, (0, 8, 9))
    assert len(discarded.public.hand) == 8 and len(discarded.draw_pile) == len(restored.draw_pile) - 1
    assert len(HeadlessRunState.restore(discarded.serialize()).public.owned_deck) == 54


@pytest.mark.parametrize("bad", ["hidden", "history", "pillar", "hologram", "size"])
def test_active_cryptid_rejects_inexact_targets_without_partial_copies(bad):
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.jokers.hologram import HologramJoker

    run = _dealt(3)
    if bad == "history":
        run.public.hand[0].played_this_ante_observed = False
    elif bad == "hidden":
        run.public.hand[0].face_down = True
    elif bad == "pillar":
        run.pillar_debuff_snapshot = ((False,) * 52, ())
    elif bad == "hologram":
        run.public.jokers.append(HologramJoker())
    else:
        for _ in range(13):
            append_playing_card_copy(run, run.public.hand[0])
    before = len(run.public.owned_deck), run.rng_snapshot()

    def decide(view):
        assert (0,) not in getattr(view.consumables[0], "unscored_groups", ())
        return _choose(view)

    with pytest.raises(HeadlessTransitionError):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert (len(run.public.owned_deck), run.rng_snapshot()) == before
    assert run.public.consumables and not run.consumable_usage_counts


@pytest.mark.parametrize("seed,key,removed,created", [
    (41, "c_familiar", (("10", "Hearts"),), [
        ("K", "Spades", "Wild"), ("Q", "Clubs", "Mult"), ("K", "Spades", "Steel"),
    ]),
    (23, "c_grim", (("8", "Clubs"),), [("A", "Clubs", "Steel"), ("A", "Hearts", "Mult")]),
    (11, "c_incantation", (("2", "Spades"),), [
        ("6", "Diamonds", "Wild"), ("4", "Clubs", "Steel"),
        ("8", "Diamonds", "Steel"), ("9", "Hearts", "Wild"),
    ]),
    (7, "c_immolate", (
        ("3", "Hearts"), ("7", "Diamonds"), ("8", "Spades"), ("9", "Clubs"), ("9", "Hearts"),
    ), []),
])
def test_active_held_destruction_preserves_order_and_next_play(seed, key, removed, created):
    run = _dealt(seed)
    assert run.public.consumables[0].center_key == key
    before = run.serialize()

    def decide(view):
        item, = view.consumables
        assert not item.get_target_cards(view)
        assert item.get_unscored_target_cards(view) == [[]]
        with pytest.raises(HeadlessTransitionError):
            item.use(ConsumableContext(state=view))
        return _choose(view, indices=())

    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.serialize() == before and not evidence.selected_hand_indices
    assert not evidence.after.consumables
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.removed_original_cards == removed
    assert restored.public.money == run.public.money + (20 if not created else 0)
    assert restored.consumable_usage_counts == {key: 1}
    order = restored.require_playing_card_order()
    assert len(order) == 52 + len(created) - len(removed)
    assert [(c.rank, c.suit, c.enhancement) for c in order[52 - len(removed):]] == created
    assert len(restored.public.hand) == 8 - len(removed) + len(created)
    replay, _ = apply_planned_tactical_step_with_evidence(
        HeadlessRunState.restore(before), SimpleNamespace(decide=decide),
    )
    assert replay.serialize() == restored.serialize()
    played = apply_supported_ordinary_play(restored, (0,))
    assert played.public.hands_remaining == run.public.hands_remaining - 1
    assert len(played.public.hand) == max(8, len(restored.public.hand) - 1)


@pytest.mark.parametrize("seed,reason", [(7, "empty"), (23, "hologram"), (11, "capacity")])
def test_active_held_destruction_fails_closed_before_selecting_a_victim(seed, reason):
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.consumable_use import ConsumableTransitionEngine
    from games.balatro.jokers.hologram import HologramJoker

    run = _dealt(seed)
    if reason == "empty":
        run.discard_pile.extend(run.public.hand[5:])
        del run.public.hand[5:]
    elif reason == "hologram":
        run.public.jokers.append(HologramJoker())
    else:
        for _ in range(27):
            append_playing_card_copy(run, run.public.hand[0])
            run.discard_pile.append(run.public.hand.pop())
    before = run.rng_snapshot()
    assert not ConsumableTransitionEngine().legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=lambda v: _choose(v, indices=())))
    assert run.rng_snapshot() == before and run.public.consumables
    assert not run.removed_original_cards


@pytest.mark.parametrize("seed,key,field,value,changed,capacity", [
    (4, "c_sigil", "suit", "Spades", 6, 8),
    (6, "c_ouija", "rank", "7", 8, 7),
])
def test_active_conversion_retains_stone_and_refills_to_current_capacity(seed, key, field, value, changed, capacity):
    run = _dealt(seed)
    assert run.public.consumables[0].center_key == key
    source = run.public.hand[0]
    source.enhancement, source.edition, source.seal = "Stone", "Foil", "Gold"
    before = run.serialize()

    def decide(view):
        item, = view.consumables
        assert item.get_unscored_target_cards(view) == [[]] and not item.get_target_cards(view)
        return _choose(view, indices=())

    used, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.before.hand[0].rank == evidence.after.hand[0].rank == "?"
    assert run.serialize() == before and not used.public.consumables
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.consumable_usage_counts == {key: 1}
    assert len(restored.original_card_changes) == changed
    assert restored.public.hand_size == capacity and len(restored.public.hand) == 8
    assert all(getattr(c, field) == value for c in restored.public.hand)
    stone = restored.public.hand[0]
    assert stone.is_stone and stone.edition == "Foil" and stone.seal == "Gold"
    assert len(apply_supported_ordinary_play(restored, (1, 2)).public.hand) == capacity
    assert len(apply_supported_tactical_discard(restored, (1, 2)).public.hand) == capacity


def test_ouija_capacity_combines_vouchers_and_ectoplasm_without_trusting_missing_history():
    from games.balatro.env.voucher_capabilities import expected_red_deck_tactical_hand_size

    run = _dealt(6)
    used, _ = apply_planned_tactical_step_with_evidence(
        run, SimpleNamespace(decide=lambda v: _choose(v, indices=())),
    )
    state = used.public
    state.vouchers = ["v_paint_brush", "v_palette"]
    state.ectoplasm_hand_size_penalty = 3
    assert expected_red_deck_tactical_hand_size(state, ouija_uses=used.ouija_uses) == 8 + 2 - 3 - 1
    assert expected_red_deck_tactical_hand_size(state, ouija_uses=True) is None
    used.consumable_usage_observed = False
    with pytest.raises(HeadlessTransitionError, match="Ouija"):
        apply_supported_ordinary_play(used, (0,))


def _held_joker_spectral(seed, zone, *, second=False):
    from games.balatro.env.round_zones import draw_retained_spectral_pack_hand
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    if zone.endswith("_PACK"):
        run.public.ante = 2
    generate_held_spectral(run)
    keys = [("j_joker", 2)]
    if second:
        keys.append(("j_even_steven", 4))
    for key, cost in keys:
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, 1, cost, None, 0))
    if zone == "SELECTING_HAND":
        return start_supported_nonboss_blind(run)
    if zone == "SHOP":
        run.public.shop_active = True
    else:
        run.draw_pile = list(run.require_playing_card_order())
        run = draw_retained_spectral_pack_hand(run)
        run.pack_choices = ["c_aura", "c_grim"] if zone == "SPECTRAL_PACK" else [
            "c_lovers", "c_devil", "c_tower", "c_sun",
        ]
        run.pack_return_phase = "BLIND_SELECT"
        run.pack_choices_remaining = 1
    run.public.phase = zone
    return run


@pytest.mark.parametrize("zone", ["SHOP", "SELECTING_HAND", "TAROT_PACK", "SPECTRAL_PACK"])
@pytest.mark.parametrize("key,seed,pack_seed,stream,edition", [
    ("c_hex", 26, 13, "hex", "Polychrome"),
    ("c_ectoplasm", 38, 6, "ectoplasm", "Negative"),
    ("c_ankh", 1, 22, "ankh_choice", None),
])
def test_held_joker_spectral_spends_inventory_and_keeps_zone(zone, key, seed, pack_seed, stream, edition):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import ShopTransitionEngine

    run = _held_joker_spectral(pack_seed if zone.endswith("_PACK") else seed, zone)
    assert run.public.consumables[0].center_key == key
    before = run.serialize()
    expected = run.copy()
    expected.rng.pseudorandom_element_index(1, stream)
    if zone == "SELECTING_HAND":
        def decide(view):
            item, = view.consumables
            assert item.get_unscored_target_cards(view) == [[]] and not item.get_target_cards(view)
            return _choose(view, indices=())

        used, _ = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    else:
        engine = ShopTransitionEngine() if zone == "SHOP" else PackTransitionEngine()
        action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
        assert action in engine.legal_actions(run)
        used = engine.step(run, action)
    assert run.serialize() == before and used.rng_snapshot() == expected.rng_snapshot()
    restored = HeadlessRunState.restore(used.serialize())
    state = restored.public
    assert not state.consumables and restored.consumable_usage_counts == {key: 1}
    assert state.phase == zone and restored.pack_choices == run.pack_choices
    assert restored.pack_choices_remaining == run.pack_choices_remaining
    assert (state.joker_slots, state.hand_size) == ((6, 7) if key == "c_ectoplasm" else (5, 8))
    assert state.ectoplasm_hand_size_penalty == (2 if key == "c_ectoplasm" else 1)
    assert len(state.jokers) == (2 if key == "c_ankh" else 1)
    assert len({id(j) for j in state.jokers}) == len(state.jokers)
    for joker in state.jokers:
        assert joker.edition == edition and joker.center == "j_joker"
        assert (joker.cost, joker.sell_cost) == ((7, 3) if edition else (2, 1))
    if zone == "SELECTING_HAND":
        assert apply_supported_ordinary_play(restored, (0,)).public.score > 0


def test_held_ankh_preserves_chosen_original_and_restores_removed_center():
    from games.balatro.env.consumable_use import use_supported_consumable_exact

    run = _held_joker_spectral(1, "SHOP", second=True)
    used = HeadlessRunState.restore(use_supported_consumable_exact(run, 0).serialize())
    assert [j.center for j in used.public.jokers] == ["j_joker", "j_joker"]
    assert used.require_joker_order_state().creation_order == used.public.jokers
    assert "j_even_steven" in {row["key"] for row in used.public.joker_generation_pools["1"]}


@pytest.mark.parametrize(("seed", "edition", "hand", "slots"), [
    (26, "Polychrome", 8, 5), (38, "Negative", 7, 6),
])
def test_held_edition_accepts_even_steven_in_exact_pool(seed, edition, hand, slots):
    from games.balatro.env.consumable_use import ConsumableTransitionEngine, use_supported_consumable_exact

    run = _held_joker_spectral(seed, "SHOP", second=True)
    before = run.serialize()
    assert ConsumableTransitionEngine().legal_actions(run)
    used = use_supported_consumable_exact(run, 0)
    state = type(run).restore(used.serialize()).public
    assert [joker.center for joker in state.jokers] == (
        ["j_even_steven"] if seed == 26 else ["j_joker", "j_even_steven"]
    )
    assert (state.jokers[-1].edition, state.jokers[-1].sell_cost) == (edition, 4)
    assert (state.hand_size, state.joker_slots) == (hand, slots)
    assert not state.consumables and run.serialize() == before


@pytest.mark.parametrize("seed", [26, 38])
def test_held_random_edition_rejects_every_unsupported_pool_before_drawing(seed, monkeypatch):
    from games.balatro.env.consumable_use import ConsumableTransitionEngine, use_supported_consumable_exact

    run = _held_joker_spectral(seed, "SHOP", second=True)
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker

    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, "j_fibonacci", 2, 8, None, 0))
    before = run.serialize()

    def reject(*args, **kwargs):
        pytest.fail("cannot sample the target to decide if this action is safe")

    monkeypatch.setattr(type(run.rng), "pseudorandom_element_index", reject)
    assert not ConsumableTransitionEngine().legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="edition"):
        use_supported_consumable_exact(run, 0)
    assert run.serialize() == before


@pytest.mark.parametrize("stream,seeds", [
    ("sea", (41, 23, 11, 2, 22, 9, 4, 6, 38, 7, 1, 32, 26, 8, 0, 3)),
    ("sixth", (1, 12, 24, 3, 18, 43, 6, 0, 2, 28, 33, 17, 48, 4, 15, 21)),
])
def test_regular_held_spectral_sources_cover_exact_inventory_and_restore(stream, seeds):
    from games.balatro.env.consumable_centers import REGULAR_SPECTRAL_CENTER_KEYS
    from games.balatro.env.consumable_use import HELD_HAND_SPECTRALS, HELD_TARGETED_SPECTRALS

    centers = (
        "c_familiar", "c_grim", "c_incantation", "c_talisman", "c_aura", "c_wraith",
        "c_sigil", "c_ouija", "c_ectoplasm", "c_immolate", "c_ankh", "c_deja_vu",
        "c_hex", "c_trance", "c_medium", "c_cryptid",
    )
    assert set(centers) == REGULAR_SPECTRAL_CENTER_KEYS
    assert set(HELD_HAND_SPECTRALS).isdisjoint(HELD_TARGETED_SPECTRALS)
    assert set(centers) == set(HELD_HAND_SPECTRALS) | set(HELD_TARGETED_SPECTRALS)
    for seed, center in zip(seeds, centers, strict=True):
        run = pristine_red_white_reset(seed)
        run.public.shop_inflation_observed = True
        generate_held_spectral(run, key_append=stream)
        restored = HeadlessRunState.restore(run.serialize())
        assert restored.public.consumables == [GeneratedHeldSpectral(center, 4)]
        assert restored.generated_center_discovered(center)
        assert restored.rng_snapshot() == run.rng_snapshot()
    for special in ("c_black_hole", "c_soul"):
        with pytest.raises(HeadlessTransitionError, match="regular center"):
            GeneratedHeldSpectral(special, 4)


def test_held_wraith_in_shop_requires_valid_price_and_discovery():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.transition import ShopTransitionEngine

    run = pristine_red_white_reset(62)
    run.public.shop_inflation_observed = True
    generate_held_spectral(run)
    assert run.public.consumables == [GeneratedHeldSpectral("c_wraith", 4)]
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    run.public.phase = "SHOP"
    run.public.shop_active = True
    engine = ShopTransitionEngine()
    assert action in engine.legal_actions(run)
    for bad in ("price", "discovery"):
        invalid = run.copy()
        if bad == "price":
            invalid.public.consumables[0] = GeneratedHeldSpectral("c_wraith", 3)
        else:
            invalid.generation_discovery["c_wraith"] = False
        before = invalid.rng_snapshot()
        assert action not in engine.legal_actions(invalid)
        assert invalid.rng_snapshot() == before and invalid.public.consumables
    restored = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert not restored.public.consumables and restored.public.money == 0
    assert [joker.center for joker in restored.public.jokers] == ["j_dna"]


@pytest.mark.parametrize("phase", ["SELECTING_HAND", "TAROT_PACK", "SPECTRAL_PACK"])
def test_held_wraith_uses_public_action_and_preserves_the_current_hand_and_choices(phase, monkeypatch):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.consumable_use import ConsumableTransitionEngine
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.rng import BalatroRNG

    active = phase == "SELECTING_HAND"
    run = _dealt(62) if active else _held_joker_spectral(3, phase)
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    before = run.serialize()
    engine = ConsumableTransitionEngine() if active else PackTransitionEngine()
    with monkeypatch.context() as guard:
        def forbidden(*args, **kwargs):
            pytest.fail("held Wraith legality must not sample its reward")
        guard.setattr(BalatroRNG, "pseudoseed", forbidden)
        assert action in ConsumableTransitionEngine().legal_actions(run)

    if active:
        def decide(view):
            item, = view.consumables
            assert item.get_unscored_target_cards(view) == [[]] and not item.get_target_cards(view)
            return _choose(view, indices=())
        result, _ = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    else:
        assert action in engine.legal_actions(run)
        result = engine.step(run, action)
    assert run.serialize() == before
    restored = HeadlessRunState.restore(result.serialize())
    state = restored.public
    assert state.jokers[-1].center == ("j_dna" if active else "j_campfire")
    assert not state.consumables and state.money == 0
    assert restored.consumable_usage_counts == {"c_wraith": 1}
    assert state.phase == phase and restored.pack_choices == run.pack_choices
    assert restored.pack_choices_remaining == run.pack_choices_remaining
    assert [card.rank for card in state.hand] == [card.rank for card in run.public.hand]
    assert set(restored.rng.nodes) - set(run.rng.nodes) == {
        f"Joker3wra{state.ante}", "Joker3wra" + str(state.ante) + "_resample2", f"ediwra{state.ante}",
    }
    if active:
        played = apply_supported_ordinary_play(restored, (0,))
        assert len(played.public.owned_deck) == 53


@pytest.mark.parametrize("bad", ["full", "ancient", "boss", "price"])
def test_held_wraith_rejects_any_inexact_outcome_before_drawing(bad, monkeypatch):
    from games.balatro.blinds.blind import BlindType
    from games.balatro.env.consumable_use import ConsumableTransitionEngine, use_supported_consumable_exact
    from games.balatro.env.rng import BalatroRNG

    run = _dealt(62)  # Draws DNA. Even the unselected Ancient must be supported.
    if bad == "full":
        run.public.joker_slots = 0
    elif bad == "ancient":
        run.ancient_suit = None
    elif bad == "boss":
        run.public.blind.type = BlindType.BOSS
    else:
        run.public.consumables[0] = GeneratedHeldSpectral("c_wraith", 3)
    before = run.rng_snapshot()
    monkeypatch.setattr(BalatroRNG, "pseudoseed", lambda *args: pytest.fail("private reward sampled"))
    assert not ConsumableTransitionEngine().legal_actions(run)
    with pytest.raises(HeadlessTransitionError):
        use_supported_consumable_exact(run, 0)
    assert run.rng_snapshot() == before and run.public.consumables and not run.public.jokers


def _short_immolate_hand(size, draws):
    run = _dealt(7)
    spent = run.public.hand[size:] + run.draw_pile[draws:]
    run.public.hand = run.public.hand[:size]
    run.draw_pile = run.draw_pile[:draws]
    retained = {id(c) for c in run.draw_pile}
    run.public.deck = [c for c in run.public.deck if id(c) in retained]
    run.discard_pile.extend(spent)
    run.public.discard_pile.extend(spent)
    return run


@pytest.mark.parametrize("size", [2, 3, 4, 5])
@pytest.mark.parametrize("draws", [0, 2, 44])
def test_immolate_empty_hand_refill_or_exhaustion(size, draws):
    from games.balatro.env.episode_backend import PPOHeadlessBackend
    from games.balatro.env.state import RunStatus

    run = _short_immolate_hand(size, draws)
    before = run.serialize()
    policy = SimpleNamespace(decide=lambda view: _choose(view, indices=()))
    used, evidence = apply_planned_tactical_step_with_evidence(run, policy)
    state = used.public
    assert state.phase == ("SELECTING_HAND" if draws else "GAME_OVER")
    assert state.money == run.public.money + 20
    assert state.hands_remaining == state.discards_remaining == 4
    assert not state.consumables and used.consumable_usage_counts == {"c_immolate": 1}
    assert len(used.require_playing_card_order()) == 52 - size
    assert len(evidence.after.hand) == min(draws, 8)
    assert {(c.rank, c.suit) for c in state.hand} == {
        (c.rank, c.suit) for c in run.draw_pile[-8:]
    }
    assert len(used.draw_pile) == max(0, draws - 8)
    replay, _ = apply_planned_tactical_step_with_evidence(HeadlessRunState.restore(before), policy)
    assert replay.serialize() == used.serialize()
    assert run.serialize() == before
    if not draws:
        backend = PPOHeadlessBackend(policy)
        backend.reset(seed=7)
        snapshot = backend.serialize()
        snapshot.update(run=used.serialize(), tactical_actions=1)
        assert backend.restore(snapshot).status is RunStatus.LOSS
        assert not backend.legal_actions()


@pytest.mark.parametrize("action", ["play", "discard"])
def test_last_card_with_unused_hands_ends_round_unless_cleared(action):
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _short_immolate_hand(2, 0)
    run.public.consumables.clear()
    step = apply_supported_ordinary_play if action == "play" else apply_supported_tactical_discard
    result = step(run, (0, 1))
    assert result.public.phase == "GAME_OVER"
    assert result.public.hands_remaining == (3 if action == "play" else 4)
    assert not result.public.hand and not result.draw_pile
    if action == "play":
        run.public.hand_levels = dict.fromkeys(run.public.hand_levels, 1000)
        assert step(run, (0, 1)).public.phase == "ROUND_EVAL"


@pytest.mark.parametrize("key,rarity,cost,growth", [
    ("j_glass", 2, 6, 1.0), ("j_caino", 4, 20, 2.0), ("j_mr_bones", 2, 5, None),
])
def test_empty_immolate_destruction_callbacks_and_round_save(key, rarity, cost, growth):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _short_immolate_hand(5, 0)
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, rarity, cost, None, 0))
    run.public.score = 75
    assert [c.rank for c in run.public.hand] == ["K", "9", "9", "8", "8"]
    for card in run.public.hand:
        card.enhancement = "Glass"
    used, _ = apply_planned_tactical_step_with_evidence(
        run, SimpleNamespace(decide=lambda view: _choose(view, indices=())),
    )
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.public.hands_remaining == 4
    assert restored.public.glass_cards_destroyed == 5
    if growth is None:
        assert restored.public.phase == "ROUND_EVAL" and restored.has_valid_round_save()
        assert not restored.public.jokers
    else:
        assert restored.public.phase == "GAME_OVER"
        assert restored.public.jokers[0].x_mult == growth
