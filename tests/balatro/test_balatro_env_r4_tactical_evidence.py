from types import SimpleNamespace

import pytest

from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS, USE_CONSUMABLE, BalatroAction
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.deal import deal_supported_round_start
from games.balatro.env.shop_items import REBUILDABLE_JOKER_CENTERS
from games.balatro.env.tactical_evidence import PublicTacticalTransitionEvidence
from games.balatro.env.tactical_transition import apply_planned_tactical_step_with_evidence
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _dealt_run(*, seed="R4-EVIDENCE", play=False):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.discards_remaining = 3
    state.discards_used = 0
    if play:
        state.blind = Blind(BlindType.SMALL, 9999)
    run = HeadlessRunState(public=state, seed=seed)
    return deal_supported_round_start(run)


class _CountingDecisionEngine:
    def __init__(self, action_name, indices):
        self.action_name = action_name
        self.indices = tuple(indices)
        self.calls = 0
        self.observation = None

    def decide(self, state):
        self.calls += 1
        self.observation = state
        return SimpleNamespace(
            action=BalatroAction(
                self.action_name,
                cards=[state.hand[index] for index in self.indices],
            )
        )


def _card_signature(card):
    return (
        card.rank,
        card.suit,
        card.enhancement,
        card.edition,
        card.seal,
        card.permanent_bonus,
        card.face_down,
    )


@pytest.mark.parametrize(("center", "enhancement", "count"), [
    ("c_lovers", "Wild", 1), ("c_chariot", "Steel", 1), ("c_devil", "Gold", 1),
    ("c_justice", "Glass", 1), ("c_tower", "Stone", 1),
    ("c_empress", "Mult", 2), ("c_heirophant", "Bonus", 2), ("c_magician", "Lucky", 2),
])
@pytest.mark.parametrize("repeat", [False, True])
def test_env_r4_tactical_held_tarot_consumes_once_and_records_public_target(center, enhancement, count, repeat):
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset("HELD-LOVERS")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    item = GeneratedShopConsumableItem("Tarot", center, 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)
    source = run.public.hand[0]
    prior_enhancement = "Steel" if enhancement == "Stone" else "Stone"
    source.enhancement, source.edition, source.seal = prior_enhancement, "Foil", "Gold"
    targets = run.public.hand[:count]
    positions = {id(card): i for i, card in enumerate(run.require_playing_card_order())}

    def plan(state):
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, cards=list(reversed(state.hand[:count])), target=state.consumables[0],
        ))

    engine = SimpleNamespace(decide=plan)
    targets[-1].face_down = True
    with pytest.raises(HeadlessTransitionError, match="visible hand target"):
        apply_planned_tactical_step_with_evidence(run, engine)
    assert run.public.consumables == [item] and not run.consumable_usage_counts
    targets[-1].face_down = False
    if repeat:
        source.enhancement = enhancement
        assert not source.played_this_ante

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    converted = result.public.hand[0]
    order = result.require_playing_card_order()
    for original, card in zip(targets, result.public.hand[:count], strict=True):
        assert card is order[positions[id(original)]]
        assert (card.rank, card.suit, card.enhancement) == (original.rank, original.suit, enhancement)
    assert (converted.rank, converted.suit) == (source.rank, source.suit)
    assert (converted.enhancement, converted.edition, converted.seal) == (enhancement, "Foil", "Gold")
    assert result.public.phase == "SELECTING_HAND" and not result.public.consumables
    assert result.consumable_usage_counts == {center: 1}
    assert result.public.last_tarot_planet == center
    assert any(record["key"] == center for record in result.public.consumable_generation_pools["Tarot"])
    assert result.rng_snapshot() == run.rng_snapshot()
    assert evidence.action.target is evidence.before.consumables[0]
    assert evidence.selected_hand_indices == tuple(range(count))
    assert evidence.action.cards[0] is evidence.before.hand[0]
    assert evidence.after.hand[0].enhancement == enhancement


@pytest.mark.parametrize(("center", "count", "suit"), [
    ("c_strength", 2, None), ("c_star", 3, "Diamonds"), ("c_moon", 3, "Clubs"),
    ("c_sun", 3, "Hearts"), ("c_world", 3, "Spades"),
])
def test_env_r4_held_base_conversion_preserves_original_deck_authority(center, count, suit):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    item = GeneratedShopConsumableItem("Tarot", center, 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)
    original_index, original = next((i, card) for i, card in enumerate(run.public.hand) if card.suit != suit)
    original.enhancement, original.edition, original.seal = "Bonus", "Foil", "Red"
    changed = use_held_targeted_tarot_exact(run, 0, (original_index,))
    assert changed.original_card_changes == (
        ((original.rank, original.suit), (changed.public.hand[original_index].rank, suit or original.suit)),
    )
    assert run.public.consumables == [item] and not run.consumable_usage_counts

    first_copy = len(run.public.hand)
    for _ in range(count):
        append_playing_card_copy(run, original)
    indices = tuple(range(first_copy, first_copy + count))
    result = use_held_targeted_tarot_exact(run, 0, indices)
    ranks = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
    expected_rank = original.rank if suit else ranks[(ranks.index(original.rank) + 1) % len(ranks)]
    assert (result.public.hand[original_index].rank, result.public.hand[original_index].suit) == (original.rank, original.suit)
    for card, owned in zip(result.public.hand[first_copy:], result.require_playing_card_order()[-count:], strict=True):
        assert card is owned
        assert (card.rank, card.suit) == (expected_rank, suit or original.suit)
        assert (card.enhancement, card.edition, card.seal) == ("Bonus", "Foil", "Red")
    assert result.consumable_usage_counts == {center: 1} and not result.public.consumables
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("boss", ["The Plant", "The Pillar"])
def test_env_r4_held_strength_tracks_originals_through_removal_and_boss_deal(boss):
    from games.balatro.env.blind_start import (
        start_supported_nonboss_blind, start_supported_pillar, start_supported_plant,
    )
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.blind = Blind(BlindType.BIG, 1, reward=4)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_strength")
    targets = tuple(i for i, card in enumerate(run.public.hand) if card.rank in {"A", "10"})
    order = run.require_playing_card_order()
    ace_position = next(i for i, card in enumerate(order) if (card.rank, card.suit) == ("A", "Hearts"))
    ten_position = next(i for i, card in enumerate(order) if (card.rank, card.suit) == ("10", "Spades"))
    raised = use_held_targeted_tarot_exact(run, 0, targets)
    assert raised.original_card_changes == (
        (("10", "Spades"), ("J", "Spades")),
        (("A", "Hearts"), ("2", "Hearts")),
    )
    assert raised.rng_snapshot() == run.rng_snapshot()
    snapshot = serialize_headless_run_state(raised)
    replay = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(replay) == snapshot
    altered = replay.copy()
    altered.original_card_changes = ((("10", "Spades"), ("Q", "Spades")),)
    with pytest.raises(HeadlessTransitionError, match="original card changes"):
        serialize_headless_run_state(altered)
    altered = replay.copy()
    altered.require_playing_card_order()[ace_position].original_suit_nominal = None
    with pytest.raises(HeadlessTransitionError, match="exact original-suit nominal"):
        serialize_headless_run_state(altered)

    replay = generate_forced_held_consumables(replay, "c_hanged_man")
    ace = replay.require_playing_card_order()[ace_position]
    index = next(i for i, card in enumerate(replay.public.hand) if card is ace)
    removed = use_held_targeted_tarot_exact(replay, 0, (index,))
    assert removed.removed_original_cards == (("A", "Hearts"),)
    assert removed.original_card_changes == ((("10", "Spades"), ("J", "Spades")),)
    assert sum((card.rank, card.suit) == ("2", "Hearts") for card in removed.require_playing_card_order()) == 1
    ten_position -= int(ace_position < ten_position)
    jack = removed.require_playing_card_order()[ten_position]
    index = next(i for i, card in enumerate(removed.public.hand) if card is jack)
    cleared = apply_supported_ordinary_play(removed, (index,))
    shop = cash_out_baseline_ordinary_blind(cleared)
    shop.public.phase = "BLIND_SELECT"
    shop.public.shop_active = False
    shop.public.ante = 2
    shop.public.boss_name = boss
    shop.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    start = start_supported_plant if boss == "The Plant" else start_supported_pillar
    dealt = start(shop)
    assert dealt.original_card_changes == removed.original_card_changes
    assert dealt.removed_original_cards == removed.removed_original_cards
    cards = dealt.require_playing_card_order()
    assert (cards[ten_position].rank, cards[ten_position].suit, cards[ten_position].debuffed) == ("J", "Spades", True)
    other_jack = next(card for i, card in enumerate(cards) if i != ten_position and (card.rank, card.suit) == ("J", "Spades"))
    assert other_jack.debuffed is (boss == "The Plant")


def test_env_r4_held_sun_changes_three_original_suits_through_redraw_and_boss_deal():
    from games.balatro.env.blind_start import start_supported_nonboss_blind, start_supported_static_suit_debuff_boss
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(0)
    run.public.blind = Blind(BlindType.BIG, 1, reward=4)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_sun")
    order = run.require_playing_card_order()
    positions = tuple(next(i for i, card in enumerate(order) if card is run.public.hand[index]) for index in (1, 2, 3))
    converted = use_held_targeted_tarot_exact(run, 0, (1, 2, 3))
    expected = ((("10", "Spades"), ("10", "Hearts")),
                (("K", "Diamonds"), ("K", "Hearts")),
                (("Q", "Spades"), ("Q", "Hearts")))
    assert converted.original_card_changes == expected
    assert converted.rng_snapshot() == run.rng_snapshot()
    snapshot = serialize_headless_run_state(converted)
    replay = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(replay) == snapshot
    assert [replay.require_playing_card_order()[i].original_suit_nominal for i in positions] == [0.001, 0.004, 0.004]
    discarded = apply_supported_tactical_discard(replay, (0,))
    cleared = apply_supported_ordinary_play(discarded, (0,))
    shop = cash_out_baseline_ordinary_blind(cleared)
    shop.public.phase = "BLIND_SELECT"
    shop.public.shop_active = False
    shop.public.ante = 2
    shop.public.boss_name = "The Head"
    shop.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    dealt = start_supported_static_suit_debuff_boss(shop)
    assert dealt.original_card_changes == expected
    assert len(dealt.require_playing_card_order()) == 52
    for position in positions:
        card = dealt.require_playing_card_order()[position]
        assert card.suit == "Hearts" and card.debuffed


def test_env_r4_held_death_original_removal_preserves_both_donor_identities():
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_death")
    original = run.public.hand[0]
    donor_original = run.public.hand[1]
    original_identity = (original.rank, original.suit)
    donor_identity = (donor_original.rank, donor_original.suit)
    donor_original.enhancement = "Steel"
    position = len(run.public.hand)
    append_playing_card_copy(run, donor_original)

    converted = use_held_targeted_tarot_exact(run, 0, (0, position))
    assert converted.original_card_changes == ((original_identity, donor_identity),)
    assert len({id(card) for card in (converted.public.hand[0], converted.public.hand[1], converted.public.hand[-1])}) == 3
    assert all(converted.public.hand[index].enhancement == "Steel" for index in (0, 1, position))
    restored = restore_headless_run_state(serialize_headless_run_state(converted))
    restored = generate_forced_held_consumables(restored, "c_hanged_man")
    result = use_held_targeted_tarot_exact(restored, 0, (0,))
    assert result.original_card_changes == ()
    assert result.removed_original_cards == (original_identity,)
    assert sum((card.rank, card.suit) == donor_identity for card in result.require_playing_card_order()) == 2
    assert result.public.hand[0] is not result.public.hand[-1]
    assert (result.public.hand[0].rank, result.public.hand[0].suit) == donor_identity
    assert result.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(result, (0,)).public.score > 0


def test_env_r4_held_death_changes_left_copy_and_preserves_donor():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    item = GeneratedShopConsumableItem("Tarot", "c_death", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)
    left = run.public.hand[0]
    donor_index, right = next((i, card) for i, card in enumerate(run.public.hand) if card.suit != left.suit)
    right.enhancement, right.edition, right.seal = "Steel", "Foil", "Red"
    first_copy = len(run.public.hand)
    append_playing_card_copy(run, left)
    donor = append_playing_card_copy(run, right)
    pair = (first_copy, first_copy + 1)
    original_converted = use_held_targeted_tarot_exact(run, 0, (0, donor_index))
    assert original_converted.original_card_changes == (((left.rank, left.suit), (right.rank, right.suit)),)
    donor.played_this_ante = True
    with pytest.raises(HeadlessTransitionError, match="authoritative unplayed target history"):
        use_held_targeted_tarot_exact(run, 0, pair)
    donor.played_this_ante = False
    assert run.public.consumables == [item] and not run.consumable_usage_counts

    def plan(state):
        held = state.consumables[0]
        groups = held.get_target_cards(state)
        public_positions = {id(card): index for index, card in enumerate(state.hand)}
        assert (0, donor_index) in {tuple(public_positions[id(card)] for card in group) for group in groups}
        assert pair in {tuple(public_positions[id(card)] for card in group) for group in groups}
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=held, cards=[state.hand[index] for index in pair],
        ))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=plan))
    assert evidence.selected_hand_indices == pair
    converted, retained = result.public.hand[-2:]
    order = result.require_playing_card_order()
    assert converted is order[-2] and retained is order[-1]
    assert _card_signature(converted) == _card_signature(retained) == _card_signature(donor)
    assert converted.original_suit_nominal != retained.original_suit_nominal
    assert result.consumable_usage_counts == {"c_death": 1} and not result.public.consumables
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("glass_count", [0, 1, 2])
def test_env_r4_held_hanged_man_removes_selected_copies_without_touching_originals(glass_count):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.jokers.glass_joker import GlassJoker
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    item = GeneratedShopConsumableItem("Tarot", "c_hanged_man", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)
    source = run.public.hand[0]
    first = len(run.public.hand)
    other = append_playing_card_copy(run, source)
    glass = append_playing_card_copy(run, source)
    survivor = append_playing_card_copy(run, source)
    survivor.seal = "Purple"
    with pytest.raises(HeadlessTransitionError, match="distinct targets"):
        use_held_targeted_tarot_exact(run, 0, (first, first))
    run.public.glass_cards_destroyed = 3
    if glass_count:
        glass.enhancement = "Glass"
        if glass_count == 2:
            other.enhancement = "Glass"
        blocked = run.copy()
        blocked.public.jokers.append(GlassJoker())
        with pytest.raises(HeadlessTransitionError, match="destruction callbacks are not owned"):
            use_held_targeted_tarot_exact(blocked, 0, (first, first + 1))
        assert len(blocked.require_playing_card_order()) == 55
        assert blocked.public.glass_cards_destroyed == 3 and blocked.public.consumables == [item]

    result = use_held_targeted_tarot_exact(run, 0, (first, first + 1))
    assert len(run.require_playing_card_order()) == 55 and run.public.consumables == [item]
    assert run.public.glass_cards_destroyed == 3
    result = restore_headless_run_state(serialize_headless_run_state(result))
    assert result.public.glass_cards_destroyed == 3 + glass_count
    assert not result.removed_original_cards
    order = result.require_playing_card_order()
    assert len(order) == 53 and len(result.public.hand) == first + 1
    assert (result.public.hand[0].rank, result.public.hand[0].suit) == (source.rank, source.suit)
    assert result.public.hand[-1] is order[-1]
    assert (order[-1].rank, order[-1].suit, order[-1].seal) == (survivor.rank, survivor.suit, "Purple")
    assert result.consumable_usage_counts == {"c_hanged_man": 1} and not result.public.consumables
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("next_boss", [None, "The Goad"])
def test_env_r4_held_hanged_man_tracks_removed_original_through_the_next_deal(next_boss):
    from games.balatro.env.blind_start import (
        start_supported_nonboss_blind,
        start_supported_static_suit_debuff_boss,
    )
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(0)
    run.public.blind = Blind(BlindType.SMALL, 1, reward=3)
    run.public.blind_score = 1
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = start_supported_nonboss_blind(run)
    run = generate_forced_held_consumables(run, "c_hanged_man")
    destroyed = next(i for i, card in enumerate(run.public.hand) if card.suit != "Hearts")
    original = run.public.hand[destroyed]
    identity = (original.rank, original.suit)
    append_playing_card_copy(run, original)
    expected_order = [
        (card.rank, card.suit) for card in run.require_playing_card_order() if card is not original
    ]

    result = use_held_targeted_tarot_exact(run, 0, (destroyed,))
    assert result.removed_original_cards == (identity,)
    order = result.require_playing_card_order()
    assert [(card.rank, card.suit) for card in order] == expected_order
    assert result.public.hand[-1] is order[-1]
    assert result.rng_snapshot() == run.rng_snapshot()
    assert run.removed_original_cards == ()
    assert not result.public.consumables
    result = restore_headless_run_state(serialize_headless_run_state(result))
    result = generate_forced_held_consumables(result, "c_sun")
    original_target = next(
        i for i, card in enumerate(result.public.hand[:-1]) if card.suit != "Hearts"
    )
    original_card = result.public.hand[original_target]
    original_identity = (original_card.rank, original_card.suit)
    original_position = expected_order.index(original_identity)
    result = use_held_targeted_tarot_exact(result, 0, (original_target, len(result.public.hand) - 1))
    expected_order[original_position] = (original_identity[0], "Hearts")
    expected_order[-1] = (identity[0], "Hearts")
    assert result.removed_original_cards == (identity,)
    assert result.original_card_changes == ((original_identity, (original_identity[0], "Hearts")),)

    after_discard = apply_supported_tactical_discard(result, (0,))
    retained_copy = after_discard.require_playing_card_order()[-1]
    copy_index = next(
        index for index, card in enumerate(after_discard.public.hand) if card is retained_copy
    )
    played = apply_supported_ordinary_play(after_discard, (copy_index,))
    assert played.public.phase == "ROUND_EVAL"
    assert played.public.score >= 1
    shop = cash_out_baseline_ordinary_blind(played)
    shop.public.phase = "BLIND_SELECT"
    shop.public.shop_active = False
    if next_boss is None:
        shop.public.blind = Blind(BlindType.BIG, 450, reward=4)
        next_blind = start_supported_nonboss_blind(shop)
    else:
        shop.public.ante = 2
        shop.public.boss_name = next_boss
        shop.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
        next_blind = start_supported_static_suit_debuff_boss(shop)
        assert all(
            card.debuffed == (card.suit == "Spades")
            for card in next_blind.require_playing_card_order()
        )
    assert next_blind.removed_original_cards == (identity,)
    assert [(card.rank, card.suit) for card in next_blind.require_playing_card_order()] == expected_order
    assert len(next_blind.public.hand) == 8


@pytest.mark.parametrize(("boss", "ante", "requirement", "resource"), [
    ("The Wall", 2, 3200, None), ("Violet Vessel", 8, 300000, None),
    ("The Water", 2, 1600, "discards_remaining"), ("The Manacle", 2, 1600, "hand_size"),
    ("The Needle", 2, 1600, "boss_hands_sub"),
    ("The Flint", 2, 1600, "hands_remaining"), ("The Tooth", 2, 1600, "hands_remaining"),
    ("The Psychic", 2, 1600, "hands_remaining"),
    ("The Eye", 2, 1600, "hands_remaining"), ("The Mouth", 2, 1600, "hands_remaining"),
    ("The Arm", 2, 1600, "hands_remaining"), ("The Hook", 2, 1600, "hands_remaining"),
])
def test_env_r4_held_lovers_preserves_exact_boss_state(boss, ante, requirement, resource):
    from games.balatro.env.blind_start import start_supported_resource_boss
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    resource_boss = resource is not None and resource != "hands_remaining"
    run.public.phase = "BLIND_SELECT" if resource_boss else "DRAW_TO_HAND"
    run.public.ante = ante
    run.public.boss_name = boss
    run.public.blind = Blind(BlindType.BOSS, requirement, reward=5)
    run.public.blind_score = requirement
    run = start_supported_resource_boss(run) if resource_boss else deal_supported_round_start(run)
    if boss == "The Eye":
        run.public.boss_blind_state_observed = True
        run.public.boss_blind_hands = {"HIGH_CARD"}
    if boss == "The Mouth":
        run.public.boss_blind_state_observed = True
        run.public.boss_blind_only_hand = "PAIR"
    if boss == "The Arm":
        run.public.hand_levels["HIGH_CARD"] = 2
    item = GeneratedShopConsumableItem("Tarot", "c_lovers", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)

    def plan(state):
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, cards=[state.hand[0]], target=state.consumables[0]))

    engine = SimpleNamespace(decide=plan)
    field = resource or "blind_score"
    owner = run if field == "boss_hands_sub" else run.public
    retained = getattr(owner, field)
    setattr(owner, field, 0 if field == "hands_remaining" else retained + 1)
    with pytest.raises(HeadlessTransitionError, match="requires.*exact|hands_remaining must be"):
        apply_planned_tactical_step_with_evidence(run, engine)
    assert run.public.consumables == [item] and not run.consumable_usage_counts
    setattr(owner, field, retained)

    converted, _ = apply_planned_tactical_step_with_evidence(run, engine)
    assert converted.public.hand[0].enhancement == "Wild"
    assert converted.public.blind.requirement == converted.public.blind_score == requirement
    assert getattr(converted if field == "boss_hands_sub" else converted.public, field) == retained
    assert converted.public.hands_remaining == run.public.hands_remaining
    assert converted.public.boss_blind_hands == run.public.boss_blind_hands
    assert converted.public.boss_blind_only_hand == run.public.boss_blind_only_hand
    assert converted.public.hand_levels == run.public.hand_levels
    assert converted.rng_snapshot() == run.rng_snapshot()
    played = apply_supported_ordinary_play(converted, (0,))
    assert played.public.blind.requirement == requirement
    assert (played.public.score > 0) == (boss not in {"The Psychic", "The Eye", "The Mouth"})
    if boss == "The Tooth":
        assert played.public.money == converted.public.money - 1
    if boss == "The Arm":
        assert played.public.hand_levels["HIGH_CARD"] == 1
    if boss == "The Hook":
        control = apply_supported_ordinary_play(run, (0,))
        assert len(played.public.discard_pile) == 3
        assert [(card.rank, card.suit) for card in played.public.discard_pile] == [
            (card.rank, card.suit) for card in control.public.discard_pile
        ]
        assert played.rng_snapshot() == control.rng_snapshot() != run.rng_snapshot()


def test_env_r4_mark_held_seal_only_exposes_face_up_targets_and_preserves_tarot():
    from games.balatro.env.spectral_inventory import generate_held_spectral

    run = _held_tarot_facing_boss_run("The Mark", "c_lovers", seed=14)
    generate_held_spectral(run)
    assert run.public.consumables[1].center_key == "c_talisman"
    run = HeadlessRunState.restore(run.serialize())
    hidden = next(i for i, card in enumerate(run.public.hand) if card.face_down)
    visible = next(i for i, card in enumerate(run.public.hand) if not card.face_down)

    def choose(view, index):
        item = view.consumables[1]
        assert view.hand[hidden].rank == "?"
        assert item.target_groups == tuple((i,) for i, card in enumerate(view.hand) if not card.face_down)
        assert not item.get_unscored_target_cards(view)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=item, cards=[view.hand[index]]))

    before = run.serialize()
    with pytest.raises(HeadlessTransitionError, match="visible"):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=lambda v: choose(v, hidden)))
    used, evidence = apply_planned_tactical_step_with_evidence(
        run, SimpleNamespace(decide=lambda v: choose(v, visible)),
    )
    assert run.serialize() == before
    assert evidence.after.hand[hidden].rank == "?"
    assert evidence.after.hand[visible].seal == "Gold"
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert [item.center_key for item in restored.public.consumables] == ["c_lovers"]
    assert restored.public.hand[hidden].seal is None


def _held_tarot_facing_boss_run(boss, center, *, opening=False, seed=0):
    from games.balatro.env.blind_progression import BlindProgressionState
    from games.balatro.env.boss_selection import BOSS_KEY_BY_NAME
    from games.balatro.env.boss_facing import (
        start_supported_deterministic_facing_boss,
        start_supported_fish,
        start_supported_wheel,
    )
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.boss_name = boss
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.blind_score = 1600
    run.public.shop_inflation = 0
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent = 0
    run.public.shop_discount_percent_observed = True
    run.blind_progression_state = BlindProgressionState(
        small_status="Defeated", big_status="Defeated", boss_status="Current",
        blind_on_deck="Boss", blind_ante=2, boss_name=boss,
    )
    run.boss_selection_state.usage_counts[BOSS_KEY_BY_NAME[boss]] += 1
    start = {
        "The Mark": start_supported_deterministic_facing_boss,
        "The House": start_supported_deterministic_facing_boss,
        "The Fish": start_supported_fish,
        "The Wheel": start_supported_wheel,
    }[boss]
    run = start(run)
    if not opening and boss != "The Mark":
        run = apply_supported_ordinary_play(run, (0,))
    return generate_forced_held_consumables(run, center)


@pytest.mark.parametrize("center,count", [("c_empress", 2), ("c_death", 2), ("c_sun", 3)])
def test_env_r4_mixed_tarot_groups_stay_out_of_private_simulation(monkeypatch, center, count):
    from itertools import combinations

    from games.balatro.env import consumable_use
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.serialization import serialize_headless_run_state

    run = _held_tarot_facing_boss_run("The Mark", center)
    observation = public_observation_state(run.public)
    visible = [i for i, card in enumerate(observation.hand) if not card.face_down]
    hidden = next(i for i, card in enumerate(observation.hand) if card.face_down)
    mixed = tuple(sorted([hidden, *visible[:count - 1]]))
    before = serialize_headless_run_state(run)
    execute = consumable_use.use_held_targeted_tarot_exact
    if center in {"c_empress", "c_sun"}:
        converted = execute(run, 0, mixed)
        if center == "c_empress":
            assert all(converted.public.hand[i].enhancement == "Mult" for i in mixed)
        else:
            assert all(converted.public.hand[i].suit == "Hearts" for i in mixed)
        assert converted.public.hand[hidden].face_down
    else:
        converted = execute(run, 0, mixed)
        left, right = (converted.public.hand[i] for i in mixed)
        assert (left.rank, left.suit) == (right.rank, right.suit)
        assert converted.public.hand[hidden].face_down

    def check_visible_targets(source, index, indices):
        assert all(i in visible for i in indices)
        return execute(source, index, indices)

    monkeypatch.setattr(consumable_use, "use_held_targeted_tarot_exact", check_visible_targets)
    consumable_use.expose_held_tarot_to_tactical_policy(run, observation)
    groups = observation.consumables[0].target_groups
    assert {group for group in groups if len(group) == count} == set(combinations(visible, count))
    assert serialize_headless_run_state(run) == before


def test_env_r4_house_tracks_unplayed_membership_across_reveal_discard_and_disable():
    from games.balatro.env.boss_disable import disable_supported_boss
    from games.balatro.env.round_lifecycle import apply_round_resource_baseline
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    def check(source, draws, unplayed):
        payload = source.serialize()
        run = HeadlessRunState.restore(payload)
        assert run.serialize() == payload
        assert run.rng_snapshot() == source.rng_snapshot()
        members = run.require_unplayed_cards()
        assert len(run.public.owned_deck) == 52
        assert len(run.draw_pile) == draws
        assert len(members) == unplayed
        assert {id(c) for c in members} == {id(c) for c in run.draw_pile + run.wheel_flipped}
        view = public_tactical_observation(run)
        assert len(view.unplayed_cards) == unplayed and len(view.deck) == draws
        assert not hasattr(view, "wheel_flipped")
        return run

    run = check(_held_tarot_facing_boss_run("The House", "c_lovers"), 43, 50)
    assert run.public.hand[0].rank == "10"
    assert any(c is run.public.hand[0] for c in run.wheel_flipped)

    discarded = check(apply_supported_tactical_discard(run, (0,)), 42, 49)
    ten = discarded.public.discard_pile[-1]
    assert ten.face_down and ten is discarded.discard_pile[-1]
    assert any(c is ten for c in discarded.wheel_flipped)

    played = check(apply_supported_ordinary_play(run, (0,)), 42, 48)
    revealed = played.public.discard_pile[-1]
    assert revealed.rank == "10" and not revealed.face_down
    assert all(c is not revealed for c in played.require_unplayed_cards())

    disabled = check(disable_supported_boss(discarded), 42, 42)
    assert disabled.public.discard_pile[-1].face_down
    assert not any(c.face_down for c in disabled.public.hand)
    assert disabled.wheel_flipped == []
    disabled.wheel_flipped.append(disabled.discard_pile[-1])
    with pytest.raises(HeadlessTransitionError, match="disabled Boss"):
        disabled.serialize()
    assert apply_round_resource_baseline(discarded).wheel_flipped == []
    assert len(discarded.wheel_flipped) == 7


@pytest.mark.parametrize("boss,opening,after_play,after_discard", [
    ("The House", 52, 50, 51),
    ("The Mark", 45, 43, 44),
    ("The Wheel", 46, 45, 45),
    ("The Fish", 44, 44, 43),
])
def test_env_r4_unplayed_membership_follows_boss_draw_events(boss, opening, after_play, after_discard):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _held_tarot_facing_boss_run(boss, "c_lovers", opening=True)
    for source, expected in (
        (run, opening),
        (apply_supported_ordinary_play(run, (0,)), after_play),
        (apply_supported_tactical_discard(run, (0,)), after_discard),
    ):
        restored = HeadlessRunState.restore(source.serialize())
        assert len(restored.require_unplayed_cards()) == expected
        assert restored.rng_snapshot() == source.rng_snapshot()
        hidden = [c for c in restored.public.hand + restored.discard_pile if c.face_down]
        assert {id(c) for c in restored.wheel_flipped} == {id(c) for c in hidden}


def test_env_r4_house_unplayed_flags_survive_cashout_until_the_next_blind():
    from games.balatro.env.blind_progression import exit_shop_to_selected_blind
    from games.balatro.env.boss_round_resolution import resolve_supported_boss_round
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _held_tarot_facing_boss_run("The House", "c_lovers")
    discarded = apply_supported_tactical_discard(run, (0,))
    discarded.public.score = 1599
    assert discarded.public.hand[7].rank == "2" and not discarded.public.hand[7].face_down
    cleared = apply_supported_ordinary_play(discarded, (7,))
    assert cleared.public.phase == "ROUND_EVAL"
    flags = cleared.serialize()["private_zones"]["wheel_flipped"]
    assert len(flags) == 7
    shop = resolve_supported_boss_round(
        cleared,
        cleared.require_blind_progression_state(),
        cleared.require_boss_selection_state(),
        cleared.require_tag_profile_state(),
    ).run
    assert shop.public.phase == "SHOP"
    restored = HeadlessRunState.restore(shop.serialize())
    assert len(restored.draw_pile) == 52
    assert restored.serialize()["private_zones"]["wheel_flipped"] == flags
    assert {id(card) for card in restored.wheel_flipped} <= {id(card) for card in restored.draw_pile}
    select = exit_shop_to_selected_blind(restored)
    assert select.public.blind.type is BlindType.SMALL
    assert select.serialize()["private_zones"]["wheel_flipped"] == flags

    assert len(select.draw_pile) == len(select.public.deck) == 52
    assert select.serialize()["private_zones"]["draw_pile"] == restored.serialize()["private_zones"]["draw_pile"]
    assert {id(card) for card in select.wheel_flipped} <= {id(card) for card in select.draw_pile}
    next_blind = select_blind_exact(HeadlessRunState.restore(select.serialize()))
    assert next_blind.wheel_flipped == []
    assert len(next_blind.require_unplayed_cards()) == len(next_blind.draw_pile) == 44
    assert len(select.wheel_flipped) == 7


def test_env_r4_house_unplayed_history_is_independent_of_facing_and_private():
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.state import EnvStateFrame
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    marked = _held_tarot_facing_boss_run("The House", "c_lovers")
    # Synthetic history only. A card can be back-facing without still
    # counting as unplayed. No hidden Tarot is enabled or executed here.
    payload = marked.serialize()
    payload["private_zones"]["wheel_flipped"].remove(payload["public"]["hand"][0])
    unmarked = HeadlessRunState.restore(payload)
    assert marked.public.hand[0].face_down and unmarked.public.hand[0].face_down

    for step, counts in (
        (None, (50, 49)),
        (apply_supported_tactical_discard, (49, 48)),
        (apply_supported_ordinary_play, (48, 48)),
    ):
        branches = (marked, unmarked)
        if step:
            branches = tuple(HeadlessRunState.restore(step(r, (0,)).serialize()) for r in branches)
        assert tuple(len(r.require_unplayed_cards()) for r in branches) == counts
        assert branches[0].rng_snapshot() == branches[1].rng_snapshot()
        frames = [EnvStateFrame(state=r.public) for r in branches]
        assert frames[0].encoded_observation() == frames[1].encoded_observation()
        offers = []
        for r, frame in zip(branches, frames, strict=True):
            view = frame.observation()
            expose_held_tarot_to_tactical_policy(r, view)
            offers.append(view.consumables[0].target_groups)
        assert offers[0] == offers[1]


def test_env_r4_house_legacy_snapshot_keeps_unplayed_membership_unknown():
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.boss_disable import disable_supported_boss
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    payload = _held_tarot_facing_boss_run("The House", "c_lovers").serialize()
    payload["schema"] = "balatro-headless-run-state-v4"
    del payload["private_zones"]["wheel_flipped"]
    legacy = HeadlessRunState.restore(payload)
    for result in (legacy, apply_supported_ordinary_play(legacy, (0,)), apply_supported_tactical_discard(legacy, (0,))):
        restored = HeadlessRunState.restore(result.serialize())
        assert public_tactical_observation(restored).unplayed_cards is None
        restored.public.unplayed_cards = tuple(restored.draw_pile)
        assert public_tactical_observation(restored).unplayed_cards is None
        with pytest.raises(HeadlessTransitionError, match="derived Remaining"):
            restored.serialize()
        with pytest.raises(HeadlessTransitionError, match="membership history"):
            restored.require_unplayed_cards()
    assert disable_supported_boss(legacy).wheel_flipped == []


@pytest.mark.parametrize("bad", ["missing", "duplicate", "outside", "visible", "draw_pile"])
def test_env_r4_house_snapshot_rejects_invalid_unplayed_markers(bad):
    data = _held_tarot_facing_boss_run("The House", "c_lovers").serialize()
    zones = data["private_zones"]
    flags = zones["wheel_flipped"]
    if bad == "missing":
        del zones["wheel_flipped"]
    elif bad == "duplicate":
        flags.append(flags[0])
    elif bad == "outside":
        flags.append(len(data["cards"]))
    elif bad == "visible":
        flags.append(data["public"]["hand"][7])
    else:
        flags.append(zones["draw_pile"][0])
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(data)


def test_env_r4_house_lovers_masks_retained_structure_and_clear_candidates():
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.public_observation import public_observation_state

    run = _held_tarot_facing_boss_run("The House", "c_lovers")
    view = public_observation_state(run.public)
    view.blind.requirement = view.blind_score = 200
    evaluator = make_ppo_tactical_decision_engine().planner.evaluator
    assert evaluator._retained_structure_value(view.hand[:3]) == 0
    assert evaluator._retained_structure_value(view.hand) == evaluator._retained_structure_value(view.hand[7:])
    assert evaluator._context(view).best_play_score == 7
    assert not evaluator._has_guaranteed_clearing_play(view)
    with pytest.raises(ValueError, match="masked"):
        evaluator.project_play(view, BalatroAction(PLAY_CARDS, cards=[view.hand[0]]))


def _facing_planner(path_aware):
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.live.path_aware_hand_action_engine import PathAwareLiveHandActionDecisionEngine

    if path_aware:
        return PathAwareLiveHandActionDecisionEngine(max_search_seconds=None, max_horizon=2)
    return make_ppo_tactical_decision_engine()


@pytest.mark.parametrize("path_aware", [False, True], ids=["training", "path-aware"])
def test_env_r4_concealed_discard_blocks_draw_search_until_revealed(monkeypatch, path_aware):
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _dealt_run(seed="R4-EVIDENCE-MASK")
    run.public.hand[0].face_down = True
    run = apply_supported_tactical_discard(run, (0,))
    assert run.public.discard_pile[-1].face_down
    assert all(not card.face_down for card in run.public.hand)
    engine = _facing_planner(path_aware)
    scheduled = []

    def record_schedule(state):
        scheduled.append(state)
        return ()

    monkeypatch.setattr(engine, "_search_schedule", record_schedule)
    engine.decide(public_observation_state(run.public))
    assert not scheduled
    run.public.discard_pile[-1].face_down = False
    visible = public_observation_state(run.public)
    engine.decide(visible)
    assert scheduled == [visible]


@pytest.mark.parametrize("path_aware", [False, True], ids=["training", "path-aware"])
def test_env_r4_house_lovers_planner_never_projects_masked_plays_or_draws(monkeypatch, path_aware):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.live.draw_outcomes import PublicDrawOutcomeModel

    run = _held_tarot_facing_boss_run("The House", "c_lovers")
    observation = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, observation)
    engine = _facing_planner(path_aware)

    def reject_draw(*args, **kwargs):
        pytest.fail("masked draw slots cannot be sampled as identical cards")

    monkeypatch.setattr(PublicDrawOutcomeModel, "distribution", reject_draw)
    decision = engine.decide(observation)
    plays = [plan for plan in decision.plans if plan.action.name == PLAY_CARDS]
    assert len(plays) == 1
    assert plays[0].action.cards == [observation.hand[7]]
    assert decision.best_play_immediate_score == 7
    assert not decision.clear_path_candidates

    # A visible Stone has no public base rank but still scores as Stone.
    run.public.hand[7].enhancement = "Stone"
    stone_view = public_observation_state(run.public)
    assert stone_view.hand[7].rank == "?"
    expose_held_tarot_to_tactical_policy(run, stone_view)
    offer = stone_view.consumables[0]
    assert offer.get_unscored_target_cards(stone_view) == [[stone_view.hand[7]]]
    monkeypatch.setattr(type(offer.effect), "use", lambda *_: pytest.fail("planner previewed a Stone base"))
    stone_decision = engine.decide(stone_view)
    assert stone_decision.best_play_immediate_score == 55
    assert all(plan.action.name != USE_CONSUMABLE for plan in stone_decision.plans)


@pytest.mark.parametrize("path_aware", [False, True], ids=["training", "path-aware"])
@pytest.mark.parametrize("discards,expected", [(3, DISCARD_CARDS), (0, PLAY_CARDS)])
def test_env_r4_house_lovers_opening_decision_has_no_score_projection(monkeypatch, discards, expected, path_aware):
    from games.balatro.env.public_observation import public_observation_state

    run = _held_tarot_facing_boss_run("The House", "c_lovers", opening=True)
    run.public.discards_remaining = discards
    engine = _facing_planner(path_aware)

    def reject_projection(*args, **kwargs):
        pytest.fail("a fully concealed hand has no known score")

    monkeypatch.setattr(engine.planner, "_estimate_action", reject_projection)
    decision = engine.decide(public_observation_state(run.public))
    assert not decision.selected_plan.exact
    assert decision.selected_immediate_score is None
    assert not decision.clear_path_candidates

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    assert evidence.action.name == expected
    assert all(card.face_down for card in evidence.before.hand)
    assert len(evidence.action.cards) == 5
    assert all(card is evidence.before.hand[i] for i, card in enumerate(evidence.action.cards))
    assert sum(card.face_down for card in evidence.after.hand) == 3
    assert result.public.consumables == run.public.consumables
    assert result.public.discards_remaining == discards - (expected == DISCARD_CARDS)
    assert result.public.hands_remaining == run.public.hands_remaining - (expected == PLAY_CARDS)


def _exchange_house_ten_and_undrawn_nine(original):
    from games.balatro.env.deal import _public_card_sort_key

    alternate = original.copy()
    state = alternate.public
    ten = state.hand[0]
    assert (ten.rank, ten.suit) == ("10", "Clubs")
    index = next(i for i, card in enumerate(alternate.draw_pile) if (card.rank, card.suit) == ("9", "Clubs"))
    nine = alternate.draw_pile[index]
    state.hand[0], alternate.draw_pile[index] = nine, ten
    alternate.wheel_flipped = [nine if card is ten else card for card in alternate.wheel_flipped]
    nine.face_down, ten.face_down = ten.face_down, nine.face_down
    nine.facing_observed, ten.facing_observed = ten.facing_observed, nine.facing_observed
    state.deck = sorted(alternate.draw_pile, key=_public_card_sort_key)
    return alternate


@pytest.mark.parametrize("modifier,allowed", [
    (dict(enhancement="Stone", edition="Foil", seal="Red"), True),
    (dict(permanent_bonus=1), False),
    (dict(debuffed=True), False),
    (dict(forced_selection=True), False),
])
def test_env_r4_house_lovers_checks_the_collection_independently_of_hidden_placement(
    modifier, allowed, monkeypatch,
):
    from games.balatro.env import consumable_use
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.state import EnvStateFrame

    original = _held_tarot_facing_boss_run("The House", "c_lovers")
    for field, value in modifier.items():
        setattr(original.public.hand[0], field, value)
    alternate = _exchange_house_ten_and_undrawn_nine(original)
    frames = [EnvStateFrame(state=run.public) for run in (original, alternate)]
    left, right = [frame.observation() for frame in frames]
    assert left.owned_deck == right.owned_deck
    assert left.deck == right.deck
    # Forced selection is visible even on the back of a card.
    same = "forced_selection" not in modifier
    assert (left.hand == right.hand) is same
    assert (frames[0].encoded_observation() == frames[1].encoded_observation()) is same
    exact = consumable_use._is_exact_tarot_target
    assert all(exact(card) for card in left.owned_deck) is allowed

    def check_visible(card, **kwargs):
        assert allowed and not card.face_down
        return exact(card, **kwargs)

    monkeypatch.setattr(consumable_use, "_is_exact_tarot_target", check_visible)
    for run in (original, alternate):
        view = public_tactical_observation(run)
        item = view.consumables[0]
        consumable_use.expose_held_tarot_to_tactical_policy(run, view)
        if allowed:
            assert view.consumables[0].target_groups == ((7,),)
            assert view.consumables[0].concealed_positions == tuple(range(7))
        else:
            assert view.consumables[0] is item


@pytest.mark.parametrize("center", [
    "c_chariot", "c_death", "c_devil", "c_empress", "c_hanged_man",
    "c_heirophant", "c_justice", "c_lovers", "c_magician", "c_moon",
    "c_star", "c_strength", "c_sun", "c_tower", "c_world",
])
def test_env_r4_house_tarot_cannot_distinguish_hidden_hand_from_draw_pile(center):
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.state import EnvStateFrame
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    def targets(source):
        view = EnvStateFrame(state=source.public).observation()
        expose_held_tarot_to_tactical_policy(source, view)
        return getattr(view.consumables[0], "target_groups", ())

    def unplayed_slots(run):
        members = {id(card) for card in run.require_unplayed_cards()}
        return [i for i, card in enumerate(run.require_playing_card_order()) if id(card) in members]

    def assert_same_view(left, right):
        frames = [EnvStateFrame(state=run.public) for run in (left, right)]
        assert unplayed_slots(left) == unplayed_slots(right)
        assert frames[0].encoded_observation() == frames[1].encoded_observation()
        a, b = [frame.observation() for frame in frames]
        assert a.hand == b.hand
        assert a.owned_deck == b.owned_deck
        assert a.deck == b.deck
        assert a.discard_pile == b.discard_pile
        assert left.rng_snapshot() == right.rng_snapshot()
        assert len(a.owned_deck) == len(left.require_playing_card_order())
        assert len(a.deck) == len(left.draw_pile)
        assert all(card.rank == card.suit == "?" for card in a.deck)

    original = _held_tarot_facing_boss_run("The House", center)
    alternate = _exchange_house_ten_and_undrawn_nine(original)

    pair = (original, alternate)
    before = [serialize_headless_run_state(source) for source in pair]
    assert_same_view(*pair)
    assert len(alternate.public.deck) == 43
    enhancements = {
        "c_lovers": "Wild", "c_magician": "Lucky", "c_empress": "Mult", "c_heirophant": "Bonus",
        "c_chariot": "Steel", "c_justice": "Glass", "c_devil": "Gold", "c_tower": "Stone",
    }
    draw_ids = tuple(map(id, alternate.draw_pile))
    nine = alternate.public.hand[0]
    for source in pair:
        selection = (0, 7) if center == "c_death" else (0,)
        legacy = source.copy()
        legacy.wheel_flipped = None
        with pytest.raises(HeadlessTransitionError, match="visible hand target"):
            use_held_targeted_tarot_exact(legacy, 0, selection)
        committed = use_held_targeted_tarot_exact(source, 0, selection)
        assert committed.consumable_usage_counts == {center: 1}
        assert len(committed.require_unplayed_cards()) == 49
        if center == "c_hanged_man":
            assert len(committed.public.hand) == 7
        else:
            assert committed.public.hand[0].face_down
            if center in enhancements:
                assert committed.public.hand[0].enhancement == enhancements[center]
            if center == "c_death":
                assert committed.public.hand[0].rank == source.public.hand[7].rank

    if center == "c_death":
        assert targets(original) == targets(alternate) == ()
        pair = tuple(apply_supported_tactical_discard(run, (6,)) for run in pair)
        assert_same_view(*pair)
        indices = (0, 7)
    else:
        indices = (7,)
    assert targets(pair[0]) == targets(pair[1]) == (indices,)
    left, right = (use_held_targeted_tarot_exact(run, 0, indices) for run in pair)
    assert_same_view(left, right)
    assert_same_view(*(restore_headless_run_state(serialize_headless_run_state(run)) for run in (left, right)))
    assert [serialize_headless_run_state(source) for source in (original, alternate)] == before
    assert tuple(map(id, alternate.draw_pile)) == draw_ids and alternate.public.hand[0] is nine


@pytest.mark.parametrize("center,targets", [("c_lovers", (7,)), ("c_empress", (0, 7))])
@pytest.mark.parametrize("change", ["swap", "unobserved"])
def test_env_r4_held_tarot_preview_rechecks_visibility_after_hand_changes(center, targets, change):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _held_tarot_facing_boss_run("The House", center)
    if len(targets) == 2:
        run = apply_supported_tactical_discard(run, (6,))
    view = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    hand = view.hand
    assert offer.can_use(ConsumableContext(view, cards=[hand[i] for i in targets]))

    if change == "swap":
        assert hand[1].face_down
        hand[1], hand[7] = hand[7], hand[1]
    else:
        hand[7].facing_observed = False

    context = ConsumableContext(view, cards=[hand[i] for i in targets])
    assert offer.get_target_cards(view) == ([[hand[0]]] if len(targets) == 2 else [])
    assert not offer.can_use(context)
    with pytest.raises(HeadlessTransitionError, match="visible Tarot targets"):
        offer.use(context)
    assert all(card.enhancement is None for card in hand)
    assert not context.data


@pytest.mark.parametrize("bonus", [0, 1])
def test_env_r4_house_lovers_never_checks_a_hidden_target_to_offer_or_commit(monkeypatch, bonus):
    from games.balatro.env import consumable_use
    from games.balatro.env.observation_encoding import encode_public_observation
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.state import EnvStateFrame

    original = _held_tarot_facing_boss_run("The House", "c_lovers")
    original.public.hand[0].permanent_bonus = bonus
    swapped = original.copy()
    hand = swapped.public.hand
    hand[0], hand[1] = hand[1], hand[0]
    eligible = consumable_use._is_exact_tarot_target
    assert [eligible(run.public.hand[0]) for run in (original, swapped)] == [not bonus, True]
    assert encode_public_observation(EnvStateFrame(state=original.public)) == encode_public_observation(
        EnvStateFrame(state=swapped.public)
    )

    def visible_only(card, **kwargs):
        assert not card.face_down
        return eligible(card, **kwargs)

    monkeypatch.setattr(consumable_use, "_is_exact_tarot_target", visible_only)
    for run in (original, swapped):
        view = public_observation_state(run.public)
        held = view.consumables[0]
        before = run.rng_snapshot()
        consumable_use.expose_held_tarot_to_tactical_policy(run, view)
        if bonus:
            assert view.consumables[0] is held
        else:
            assert view.consumables[0].target_groups == ((7,),)

        def decide(state):
            return SimpleNamespace(action=BalatroAction(
                USE_CONSUMABLE, target=state.consumables[0], cards=[state.hand[0]],
            ))

        engine = SimpleNamespace(decide=decide)
        if bonus:
            with pytest.raises(HeadlessTransitionError, match="modified/debuffed"):
                apply_planned_tactical_step_with_evidence(run, engine)
        else:
            committed, evidence = apply_planned_tactical_step_with_evidence(run, engine)
            assert committed.public.hand[0].enhancement == "Wild"
            assert evidence.after.hand[0].rank == "?"
        assert run.rng_snapshot() == before
        assert not run.consumable_usage_counts
        assert run.public.hand[0].enhancement is None


@pytest.mark.parametrize("center,enhancement", [
    ("c_lovers", "Wild"), ("c_justice", "Glass"), ("c_tower", "Stone"), ("c_devil", "Gold"),
    ("c_chariot", "Steel"), ("c_magician", "Lucky"), ("c_empress", "Mult"), ("c_heirophant", "Bonus"),
])
def test_env_r4_house_enhancement_offers_validate_without_simulating_use(monkeypatch, center, enhancement):
    from games.balatro.env import consumable_use
    from games.balatro.env.public_observation import public_observation_state

    run = _held_tarot_facing_boss_run("The House", center)
    invalid = run.copy()
    invalid.public.consumable_generation_pools = {}
    effect = consumable_use.ARCANA_TARGETED_TAROTS[center]
    apply = effect.use
    uses = []

    def track_use(self, context):
        uses.append(tuple(card.rank for card in context.cards))
        return apply(self, context)

    monkeypatch.setattr(effect, "use", track_use)
    before = run.serialize()
    with monkeypatch.context() as guard:
        guard.setattr(HeadlessRunState, "copy", lambda self: pytest.fail("offering a Tarot copied the run"))
        view = public_observation_state(run.public)
        consumable_use.expose_held_tarot_to_tactical_policy(run, view)
        assert view.consumables[0].target_groups == ((7,),)
        blocked = public_observation_state(invalid.public)
        item = blocked.consumables[0]
        consumable_use.expose_held_tarot_to_tactical_policy(invalid, blocked)
        assert blocked.consumables[0] is item
    assert not uses
    assert run.serialize() == before

    def decide(state):
        assert not uses
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=state.consumables[0], cards=[state.hand[7]],
        ))

    result, _ = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert uses == [("2",)]
    assert result.public.hand[7].enhancement == enhancement
    assert result.consumable_usage_counts == {center: 1}
    assert result.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


def test_env_r4_house_lovers_can_commit_to_stone_without_previewing_its_base():
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.state import EnvStateFrame
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    original = apply_supported_tactical_discard(_held_tarot_facing_boss_run("The House", "c_lovers"), (6,))
    for index in (0, 7):
        original.public.hand[index].enhancement = "Stone"
    swapped = original.copy()
    hand = swapped.public.hand
    hand[0], hand[7] = hand[7], hand[0]
    assert EnvStateFrame(state=original.public).encoded_observation() == EnvStateFrame(
        state=swapped.public
    ).encoded_observation()

    def decide(state):
        offer = state.consumables[0]
        assert offer.get_target_cards(state) == []
        choices = offer.get_unscored_target_cards(state)
        assert len(choices) == len(state.hand)
        options = [group for group in choices if group[0].is_stone]
        assert len(options) == 2
        for group, position in zip(options, (0, 7), strict=True):
            assert len(group) == 1 and group[0] is state.hand[position]
            assert group[0].rank == "?" and group[0].is_stone
            context = ConsumableContext(state, cards=group)
            assert not offer.can_use(context)
            with pytest.raises(HeadlessTransitionError, match="visible Tarot targets"):
                offer.use(context)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=offer, cards=options[0]))

    for run, rank in ((original, "A"), (swapped, "2")):
        source = HeadlessRunState.restore(run.serialize())
        result, evidence = apply_planned_tactical_step_with_evidence(source, SimpleNamespace(decide=decide))
        assert evidence.selected_hand_indices == (0,)
        assert evidence.before.hand[0].rank == evidence.before.hand[7].rank == "?"
        assert evidence.after.hand[0].rank == rank and evidence.after.hand[0].enhancement == "Wild"
        assert evidence.after.hand[7].rank == "?" and evidence.after.hand[7].is_stone
        assert result.consumable_usage_counts == {"c_lovers": 1}
        assert result.rng_snapshot() == run.rng_snapshot()
        assert len(result.require_unplayed_cards()) == 49
        assert HeadlessRunState.restore(result.serialize()).public.hand[0].rank == rank


@pytest.mark.parametrize("center", ["c_lovers", "c_empress"])
def test_env_r4_house_stone_commitments_stay_separate_from_visible_previews(center):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = apply_supported_tactical_discard(_held_tarot_facing_boss_run("The House", center), (6,))
    run.public.hand[0].enhancement = "Stone"
    view = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    hand = view.hand
    assert offer.get_target_cards(view) == [[hand[7]]]
    expected = [[hand[0]]]
    if center == "c_empress":
        expected.append([hand[0], hand[7]])
    assert offer.get_unscored_target_cards(view) == expected
    hand[0].facing_observed = False
    assert not offer.get_unscored_target_cards(view)
    hand[0].facing_observed = True
    hand[0], hand[1] = hand[1], hand[0]
    assert not offer.get_unscored_target_cards(view)
    assert offer.get_target_cards(view) == [[hand[7]]]


@pytest.mark.parametrize("center,enhancement", [
    ("c_lovers", "Wild"), ("c_empress", "Mult"), ("c_heirophant", "Bonus"),
    ("c_magician", "Lucky"), ("c_chariot", "Steel"), ("c_justice", "Glass"),
    ("c_devil", "Gold"),
])
def test_env_r4_plant_stone_replacement_reveals_only_the_committed_target(center, enhancement):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = _held_tarot_debuff_boss_run("The Plant", center)
    assert [card.rank for card in run.public.hand[:2]] == ["Q", "10"]
    for card in run.public.hand[:2]:
        card.enhancement = "Stone"
        card.debuffed = False
    other = run.copy()
    other.public.hand[:2] = reversed(other.public.hand[:2])
    choices = []

    def plan(state):
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, cards=[state.hand[0]], target=state.consumables[0],
        ))

    for source, rank, debuffed in ((run, "Q", True), (other, "10", False)):
        view = public_tactical_observation(source)
        expose_held_tarot_to_tactical_policy(source, view)
        offer = view.consumables[0]
        assert all((c.rank, c.suit) == ("?", "?") for c in view.hand[:2])
        assert (0,) in offer.unscored_groups and (1,) in offer.unscored_groups
        assert not any(i in (0, 1) for group in offer.target_groups for i in group)
        choices.append((offer.target_groups, offer.unscored_groups))
        result, evidence = apply_planned_tactical_step_with_evidence(source, SimpleNamespace(decide=plan))
        assert evidence.selected_hand_indices == (0,)
        assert evidence.before.hand[0].rank == "?"
        restored = HeadlessRunState.restore(result.serialize())
        assert restored.rng_snapshot() == source.rng_snapshot()
        assert restored.consumable_usage_counts == {center: 1}
        revealed, hidden = public_tactical_observation(restored).hand[:2]
        assert (revealed.rank, revealed.suit, revealed.enhancement, revealed.debuffed) == (
            rank, "Clubs", enhancement, debuffed,
        )
        assert hidden.is_stone and (hidden.rank, hidden.suit) == ("?", "?")
        played = apply_supported_ordinary_play(restored, (0,))
        if debuffed:
            assert played.public.score == 5
            assert played.rng_snapshot() == restored.rng_snapshot()
        else:
            score = {"Mult": 75, "Bonus": 45, "Lucky": 315, "Glass": 30}.get(enhancement, 15)
            assert played.public.score == score
            assert played.public.money == (24 if enhancement == "Lucky" else 4)
            expected = restored.copy().rng
            if enhancement == "Lucky":
                expected.random("lucky_mult")
                expected.random("lucky_money")
            elif enhancement == "Glass":
                expected.random("glass")
            assert played.rng.nodes == expected.nodes
    assert choices[0] == choices[1]


def test_env_r4_house_remaining_is_a_public_collection_not_a_draw_or_position_map():
    from games.balatro.env.public_observation import public_tactical_observation

    original = _held_tarot_facing_boss_run("The House", "c_lovers")
    original.public.hand[0].enhancement = "Stone"
    original.public.hand[0].edition = "Foil"
    original.public.hand[0].seal = "Blue"
    alternate = _exchange_house_ten_and_undrawn_nine(original)
    alternate.draw_pile.reverse()
    left, right = [public_tactical_observation(run) for run in (original, alternate)]
    assert left.unplayed_cards == right.unplayed_cards
    assert len(left.unplayed_cards) == 50 and len(left.deck) == 43
    assert left.hand == right.hand and left.deck == right.deck
    assert all(card.rank == "?" for card in left.deck)
    assert all(not c.facing_observed and not c.face_down and c.live_id is None for c in left.unplayed_cards)
    assert all(c.original_suit_nominal is None and not c.played_this_ante_observed for c in left.unplayed_cards)
    stone, = (c for c in left.unplayed_cards if c.is_stone)
    assert (stone.rank, stone.suit, stone.edition, stone.seal) == ("?", "?", "Foil", "Blue")
    stone.edition = None
    assert original.public.hand[0].edition == "Foil"
    payload = original.serialize()
    assert "unplayed_cards" not in payload["public"]
    payload["public"]["unplayed_cards"] = []
    with pytest.raises(HeadlessTransitionError, match="public snapshot fields"):
        HeadlessRunState.restore(payload)


@pytest.mark.parametrize("action,remaining", [(DISCARD_CARDS, 49), (PLAY_CARDS, 48)])
def test_env_r4_house_remaining_survives_decision_evidence_and_restore(action, remaining):
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The House", "c_lovers")

    def decide(view):
        assert len(view.unplayed_cards) == 50 and len(view.deck) == 43
        return SimpleNamespace(action=BalatroAction(action, cards=[view.hand[0]]))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert len(evidence.before.unplayed_cards) == 50
    assert len(evidence.after.unplayed_cards) == remaining
    assert len(evidence.after.deck) == 42
    replay = HeadlessRunState.restore(result.serialize())
    assert public_tactical_observation(replay).unplayed_cards == evidence.after.unplayed_cards
    assert evidence.before.hand[0].rank == "?"


@pytest.mark.parametrize("opening", [True, False])
def test_env_r4_house_lovers_backs_require_public_history_and_cannot_be_previewed(monkeypatch, opening):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env import consumable_use
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The House", "c_lovers", opening=opening)
    before = run.serialize()
    monkeypatch.setattr(
        consumable_use.Lovers, "use", lambda *_: pytest.fail("Lovers ran before commitment"),
    )
    view = public_tactical_observation(run)
    consumable_use.expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    groups = offer.get_unscored_target_cards(view)
    assert len(groups) == (8 if opening else 7)
    assert offer.target_groups == (() if opening else ((7,),))
    for index, group in enumerate(groups):
        assert group[0] is view.hand[index] and group[0].rank == "?"
        context = ConsumableContext(view, cards=group)
        assert not offer.can_use(context)
        with pytest.raises(HeadlessTransitionError, match="visible Tarot targets"):
            offer.use(context)
    if not opening:
        view.hand[0], view.hand[7] = view.hand[7], view.hand[0]
        assert len(offer.get_unscored_target_cards(view)) == 6
        assert not offer.get_target_cards(view)
    view.unplayed_cards = None
    assert not offer.get_unscored_target_cards(view)
    assert run.serialize() == before

    legacy = run.copy()
    legacy.wheel_flipped = None
    masked = public_tactical_observation(legacy)
    consumable_use.expose_held_tarot_to_tactical_policy(legacy, masked)
    assert not getattr(masked.consumables[0], "concealed_positions", ())
    with pytest.raises(HeadlessTransitionError, match="visible hand target"):
        consumable_use.use_held_targeted_tarot_exact(legacy, 0, (0,))


@pytest.mark.parametrize("boss,opening,hidden", [
    ("The Mark", True, (0,)), ("The Wheel", True, (1, 6)),
    ("The Wheel", False, (0, 5)), ("The Fish", True, ()), ("The Fish", False, (7,)),
])
def test_env_r4_lovers_back_commit_does_not_repeat_boss_draw_rules(boss, opening, hidden):
    from games.balatro.env.boss_disable import disable_supported_boss
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _held_tarot_facing_boss_run(boss, "c_lovers", opening=opening)
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    assert tuple(i for i, c in enumerate(view.hand) if c.face_down) == hidden
    assert offer.concealed_positions == hidden
    assert all(not c.face_down for group in offer.get_target_cards(view) for c in group)
    choices = offer.get_unscored_target_cards(view)
    assert len(choices) == len(hidden)

    def faces(source):
        return [(c.rank, c.suit, c.face_down) for c in source.public.hand]

    for index, position in enumerate(hidden):
        assert choices[index][0] is view.hand[position]

        def decide(state):
            item = state.consumables[0]
            cards = item.get_unscored_target_cards(state)[index]
            return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=item, cards=cards))

        result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
        assert evidence.selected_hand_indices == (position,)
        assert evidence.after.hand[position].rank == "?"
        assert len(evidence.after.unplayed_cards) == len(view.unplayed_cards) - 1
        replay = HeadlessRunState.restore(result.serialize())
        assert faces(replay) == faces(run)
        assert replay.rng_snapshot() == run.rng_snapshot()
        assert replay.public.hand[position].enhancement == "Wild"
        assert all(c is not replay.public.hand[position] for c in replay.require_unplayed_cards())
        for action in (apply_supported_ordinary_play, apply_supported_tactical_discard):
            control = action(run, (position,))
            after = action(replay, (position,))
            assert after.rng_snapshot() == control.rng_snapshot()
            assert faces(after) == faces(control)
            assert after.public.discard_pile[-1].enhancement == "Wild"
        disabled = disable_supported_boss(replay)
        assert not disabled.public.hand[position].face_down
        assert not disabled.wheel_flipped
        legacy = run.copy()
        legacy.wheel_flipped = None
        with pytest.raises(HeadlessTransitionError, match="visible hand target"):
            use_held_targeted_tarot_exact(legacy, 0, (position,))


@pytest.mark.parametrize("center,enhancement,maximum", [
    ("c_lovers", "Wild", 1), ("c_justice", "Glass", 1), ("c_tower", "Stone", 1),
    ("c_devil", "Gold", 1), ("c_chariot", "Steel", 1), ("c_magician", "Lucky", 2),
    ("c_empress", "Mult", 2), ("c_heirophant", "Bonus", 2),
])
def test_env_r4_house_enhancement_backs_use_exact_groups_without_trial_effects(
    monkeypatch, center, enhancement, maximum,
):
    from itertools import combinations

    from games.balatro.consumable import ConsumableContext
    from games.balatro.env import consumable_use
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The House", center)
    before = run.serialize()
    view = public_tactical_observation(run)
    with monkeypatch.context() as guard:
        guard.setattr(
            consumable_use.ARCANA_TARGETED_TAROTS[center], "use",
            lambda *_: pytest.fail("listing targets must not execute the enhancement"),
        )
        consumable_use.expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    assert offer.target_groups == ((7,),)
    positions = {id(card): i for i, card in enumerate(view.hand)}
    groups = offer.get_unscored_target_cards(view)
    expected = {(i,) for i in range(7)}
    if maximum == 2:
        expected.update(combinations(range(8), 2))
    assert len(groups) == len(expected)
    assert {tuple(positions[id(c)] for c in group) for group in groups} == expected
    for group in groups:
        context = ConsumableContext(view, cards=group)
        assert not offer.can_use(context)
        with pytest.raises(HeadlessTransitionError, match="visible Tarot targets"):
            offer.use(context)
    view.hand[0], view.hand[7] = view.hand[7], view.hand[0]
    assert all(card is not view.hand[7] and card is not view.hand[0]
               for group in offer.get_unscored_target_cards(view) for card in group)
    with pytest.raises(HeadlessTransitionError, match="distinct targets"):
        consumable_use.use_held_targeted_tarot_exact(run, 0, tuple(range(maximum + 1)))

    for indices in ([(0,), (0, 1), (0, 7)] if maximum == 2 else [(0,)]):
        def decide(state):
            item = state.consumables[0]
            choices = item.get_unscored_target_cards(state)
            selected = [state.hand[i] for i in indices]
            assert any(all(a is b for a, b in zip(g, selected, strict=True))
                       for g in choices if len(g) == len(selected))
            return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=item, cards=selected))

        result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
        replay = HeadlessRunState.restore(result.serialize())
        assert replay.consumable_usage_counts == {center: 1}
        assert replay.rng_snapshot() == run.rng_snapshot()
        assert evidence.selected_hand_indices == indices
        assert len(evidence.after.unplayed_cards) == 50 - sum(i < 7 for i in indices)
        for i, card in enumerate(replay.public.hand):
            assert card.enhancement == (enhancement if i in indices else None)
            assert card.face_down == (i < 7)
            if i < 7:
                assert evidence.after.hand[i].rank == "?" and evidence.after.hand[i].enhancement is None
        assert run.serialize() == before

    legacy = run.copy()
    legacy.wheel_flipped = None
    with pytest.raises(HeadlessTransitionError, match="visible hand target"):
        consumable_use.use_held_targeted_tarot_exact(legacy, 0, (0,))


@pytest.mark.parametrize("center,points,money", [("c_chariot", 10, 11), ("c_devil", 7, 15)])
def test_env_r4_house_concealed_enhancement_held_through_cash_out(center, points, money):
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    source = _held_tarot_facing_boss_run("The House", center)
    source.public.score = source.public.blind.requirement - 1
    result = use_held_targeted_tarot_exact(source, 0, (0,))
    assert result.public.hand[0].face_down and result.public.hand[7].rank == "2"
    cleared = apply_supported_ordinary_play(HeadlessRunState.restore(result.serialize()), (7,))
    assert cleared.public.score - source.public.score == points
    assert cleared.public.money == 4
    # The held Gold raises $4 to $7 before interest, adding $4 in total.
    assert cash_out_supported_boss(cleared).public.money == money
    assert cash_out_supported_boss(apply_supported_ordinary_play(source, (7,))).public.money == 11


@pytest.mark.parametrize("center,prior_roll,score", [
    ("c_justice", False, 30), ("c_justice", True, 30), ("c_magician", False, 315),
])
def test_env_r4_house_revealed_enhancement_draws_rng_only_at_play(center, prior_roll, score):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    source = _held_tarot_facing_boss_run("The House", center)
    if prior_roll:
        source.rng.random("glass")
    expected = source.copy()
    result = use_held_targeted_tarot_exact(source, 0, (0,))
    assert result.rng_snapshot() == expected.rng_snapshot()
    if center == "c_justice":
        assert (expected.rng.random("glass") < 0.25) is prior_roll
    else:
        assert expected.rng.random("lucky_mult") < 0.2
        assert expected.rng.random("lucky_money") < 1 / 15
    played = apply_supported_ordinary_play(HeadlessRunState.restore(result.serialize()), (0,))
    assert played.public.score - source.public.score == score
    assert played.public.money == (24 if center == "c_magician" else 4)
    assert played.public.glass_cards_destroyed == int(prior_roll)
    assert len(played.require_playing_card_order()) == 52 - int(prior_roll)
    assert played.rng_snapshot() == expected.rng_snapshot()
    assert HeadlessRunState.restore(played.serialize()).rng_snapshot() == expected.rng_snapshot()


def test_env_r4_mark_concealed_tower_keeps_stone_base_masked_through_play():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The Mark", "c_tower")
    assert run.public.hand[0].rank == "Q" and run.public.hand[0].face_down
    result = use_held_targeted_tarot_exact(run, 0, (0,))
    view = public_tactical_observation(result)
    assert view.hand[0].rank == "?" and view.hand[0].enhancement is None
    assert [c.rank for c in view.owned_deck if c.is_stone] == ["?"]
    assert not any(c.is_stone for c in view.unplayed_cards)
    played = apply_supported_ordinary_play(HeadlessRunState.restore(result.serialize()), (0,))
    assert played.public.score - run.public.score == 55
    stone = public_tactical_observation(played).discard_pile[-1]
    assert not stone.face_down and stone.is_stone and stone.rank == stone.suit == "?"
    assert played.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("change", ["Wild", "rank"])
def test_env_r4_concealed_duplicate_faces_do_not_reveal_original_suit_on_change(change):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.deal import retain_original_suit_nominals
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.state import EnvStateFrame

    center = "c_lovers" if change == "Wild" else "c_strength"
    original = _held_tarot_facing_boss_run("The House", center)
    retain_original_suit_nominals(original.require_playing_card_order(), original.removed_original_cards)
    sevens = original.public.hand[2:4]
    assert [(c.rank, c.suit, c.face_down) for c in sevens] == [("7", "Spades", True), ("7", "Hearts", True)]
    sevens[0].suit = "Hearts"
    original.record_original_card_changes()
    swapped = original.copy()
    hand = swapped.public.hand
    hand[2], hand[3] = hand[3], hand[2]

    def compare(left, right):
        a, b = map(public_tactical_observation, (left, right))
        assert a.hand == b.hand
        assert a.unplayed_cards == b.unplayed_cards
        assert a.owned_deck == b.owned_deck
        assert EnvStateFrame(state=left.public).encoded_observation() == EnvStateFrame(
            state=right.public
        ).encoded_observation()

    compare(original, swapped)
    branches = []
    for source in (original, swapped):
        result = use_held_targeted_tarot_exact(source, 0, (2,))
        assert result.public.hand[2].rank == ("7" if change == "Wild" else "8")
        branches.append(HeadlessRunState.restore(result.serialize()))
    assert [r.public.hand[2].original_suit_nominal for r in branches] == [0.004, 0.003]
    compare(*branches)


@pytest.mark.parametrize("center,suit,maximum", [
    ("c_strength", None, 2), ("c_sun", "Hearts", 3), ("c_moon", "Clubs", 3),
    ("c_star", "Diamonds", 3), ("c_world", "Spades", 3),
])
def test_env_r4_house_base_edits_offer_back_groups_without_trial_use(monkeypatch, center, suit, maximum):
    from itertools import combinations

    from games.balatro.env import consumable_use
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The House", center)
    before = run.serialize()
    view = public_tactical_observation(run)
    with monkeypatch.context() as guard:
        def no_trial(*args):
            pytest.fail("base selection executed an effect")
        guard.setattr(consumable_use.ARCANA_TARGETED_TAROTS[center], "use", no_trial)
        consumable_use.expose_held_tarot_to_tactical_policy(run, view)
    held = view.consumables[0]
    assert held.target_groups == ((7,),)
    positions = {id(card): i for i, card in enumerate(view.hand)}
    choices = held.get_unscored_target_cards(view)
    groups = {tuple(positions[id(c)] for c in group) for group in choices}
    expected = {group for size in range(1, maximum + 1) for group in combinations(range(8), size)}
    assert groups == expected - {(7,)}
    indices = (0, 7) if maximum == 2 else (0, 1, 7)

    def decide(state):
        item = state.consumables[0]
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=item, cards=[state.hand[i] for i in indices],
        ))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.selected_hand_indices == indices
    assert len(evidence.after.unplayed_cards) == 50 - (maximum - 1)
    assert result.rng_snapshot() == run.rng_snapshot()
    assert result.consumable_usage_counts == {center: 1}
    replay = HeadlessRunState.restore(result.serialize())
    for i, (old, card) in enumerate(zip(run.public.hand, replay.public.hand, strict=True)):
        assert old.face_down == card.face_down
        expected_rank = {"10": "J", "2": "3"}[old.rank] if not suit and i in indices else old.rank
        assert (card.rank, card.suit) == (expected_rank, suit if suit and i in indices else old.suit)
        if old.face_down:
            assert evidence.after.hand[i].rank == evidence.after.hand[i].suit == "?"
    assert replay.public.hand[0].original_suit_nominal == 0.002
    assert replay.public.hand[7].original_suit_nominal == 0.002
    played = apply_supported_ordinary_play(replay, (0,))
    assert played.public.score - run.public.score == 15
    assert played.public.discard_pile[-1].suit == (suit or "Clubs")
    assert played.serialize() == apply_supported_ordinary_play(result, (0,)).serialize()
    assert run.serialize() == before


def test_env_r4_fish_concealed_strength_wraps_ace_without_a_second_draw():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = apply_supported_ordinary_play(
        _held_tarot_facing_boss_run("The Fish", "c_strength", opening=True), (0, 1),
    )
    assert [(run.public.hand[i].rank, run.public.hand[i].face_down) for i in (0, 7)] == [("A", True), ("2", True)]
    result = use_held_targeted_tarot_exact(run, 0, (0, 7))
    restored = HeadlessRunState.restore(result.serialize())
    assert [(restored.public.hand[i].rank, restored.public.hand[i].face_down) for i in (0, 7)] == [
        ("2", True), ("3", True),
    ]
    assert len(restored.require_unplayed_cards()) == len(run.draw_pile)
    assert restored.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("center", ["c_strength", "c_sun"])
def test_env_r4_concealed_base_edits_require_complete_original_suits(center):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation

    run = _held_tarot_facing_boss_run("The House", center)
    run.public.hand[0].original_suit_nominal = 0.002
    view = public_tactical_observation(run)
    item = view.consumables[0]
    expose_held_tarot_to_tactical_policy(run, view)
    assert view.consumables[0] is item
    with pytest.raises(HeadlessTransitionError):
        use_held_targeted_tarot_exact(run, 0, (0,))
    assert not run.consumable_usage_counts


@pytest.mark.parametrize("indices", [(0, 1), (0, 7)])
def test_env_r4_house_death_copies_the_right_card_and_removes_only_selected_markers(indices):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = _held_tarot_facing_boss_run("The House", "c_death")
    right = run.public.hand[indices[1]]
    right.enhancement, right.edition, right.seal = "Bonus", "Foil", "Gold"
    before = run.serialize()

    def decide(state):
        item = state.consumables[0]
        assert not item.get_target_cards(state)
        assert len(item.get_unscored_target_cards(state)) == 28
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=item, cards=[state.hand[i] for i in reversed(indices)],
        ))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.selected_hand_indices == indices
    assert evidence.after.hand[0].rank == "?"
    assert len(evidence.after.unplayed_cards) == (48 if indices[1] == 1 else 49)
    replay = HeadlessRunState.restore(result.serialize())
    for i in indices:
        card = replay.public.hand[i]
        assert (card.rank, card.suit) == (right.rank, right.suit)
        assert (card.enhancement, card.edition, card.seal) == ("Bonus", "Foil", "Gold")
        assert card.face_down == run.public.hand[i].face_down
    assert replay.consumable_usage_counts == {"c_death": 1}
    played = apply_supported_ordinary_play(replay, (0,))
    assert played.public.score - replay.public.score == (93 if indices[1] == 1 else 87)
    assert run.serialize() == before and replay.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("donor,remove,score", [
    (1, (0,), 41), (1, (1,), 41), (1, (0, 1), 27),
    (7, (0,), 28), (7, (7,), 29), (7, (0, 7), 28),
])
def test_env_r4_house_hanged_man_after_death_tracks_physical_glass(donor, remove, score):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _held_tarot_facing_boss_run("The House", "c_death")
    run.public.hand[donor].enhancement = "Glass"
    identities = {0: ("10", "Clubs"), donor: ("8", "Diamonds") if donor == 1 else ("2", "Clubs")}
    copied = use_held_targeted_tarot_exact(run, 0, (0, donor))
    change = (identities[0], identities[donor])
    assert copied.original_card_changes == (change,)
    held = generate_forced_held_consumables(HeadlessRunState.restore(copied.serialize()), "c_hanged_man")
    view = public_tactical_observation(held)
    expose_held_tarot_to_tactical_policy(held, view)
    offer = view.consumables[0]
    assert offer.target_groups == ((7,),)
    assert len(offer.get_unscored_target_cards(view)) == 35
    # Death already removed the flipped backs from Remaining. Shattering
    # either physical card must not subtract that card a second time.
    assert len(view.unplayed_cards) == (48 if donor == 1 else 49)
    result = use_held_targeted_tarot_exact(held, 0, remove)
    replay = HeadlessRunState.restore(result.serialize())
    assert public_tactical_observation(replay).unplayed_cards == view.unplayed_cards
    assert replay.removed_original_cards == tuple(sorted(identities[i] for i in remove))
    assert replay.original_card_changes == (() if 0 in remove else (change,))
    assert replay.public.glass_cards_destroyed == len(remove)
    assert sum(c.is_glass for c in replay.require_playing_card_order()) == 2 - len(remove)
    assert replay.rng_snapshot() == run.rng_snapshot()
    assert replay.consumable_usage_counts == {"c_death": 1, "c_hanged_man": 1}
    played = apply_supported_ordinary_play(replay, (0,))
    discarded = apply_supported_tactical_discard(replay, (0,))
    assert played.public.score == score
    assert discarded.public.discards_remaining == 3
    assert discarded.discard_pile[-1] == replay.public.hand[0]
    assert len(played.draw_pile) == len(discarded.draw_pile) == 42 - len(remove)


@pytest.mark.parametrize("center,issue", [
    ("c_death", "played"), ("c_death", "unknown"), ("c_hanged_man", "glass"),
])
def test_env_r4_house_unavailable_history_or_callbacks_cannot_identify_a_back(center, issue):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _held_tarot_facing_boss_run("The House", center)
    if issue == "glass":
        run.public.hand[0].enhancement = "Glass"
        egg = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_egg", 1, 4, None, 4, True)
        )
        egg.sell_value = 1  # Impossible round-end growth must block every ambiguous group.
        run.require_joker_order_state().acquire(egg, run.public.jokers)
        run.public.jokers.append(egg)
    elif issue == "played":
        run.public.hand[0].played_this_ante = True
    else:
        run.public.hand[0].played_this_ante_observed = False
    for source in (run, _exchange_house_ten_and_undrawn_nine(run)):
        view = public_tactical_observation(source)
        expose_held_tarot_to_tactical_policy(source, view)
        offer = view.consumables[0]
        assert not getattr(offer, "concealed_positions", ())
        if issue == "glass":
            assert offer.target_groups == ((7,),)
        for group in ([(0,), (1,)] if issue == "glass" else [(0, 7), (1, 7)]):
            with pytest.raises(HeadlessTransitionError):
                use_held_targeted_tarot_exact(source, 0, group)
        assert not source.consumable_usage_counts


@pytest.mark.parametrize("indices", [(0,), (0, 1), (0, 7)])
@pytest.mark.parametrize("key,rarity,cost,score", [
    ("j_joker", 1, 2, 80), ("j_abstract", 1, 4, 67), ("j_banner", 1, 5, 118),
    ("j_blue_joker", 1, 5, 114), ("j_bull", 2, 6, 36),
])
def test_env_r4_house_hanged_man_shatters_concealed_glass_without_a_roll(indices, key, rarity, cost, score):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _held_tarot_facing_boss_run("The House", "c_hanged_man")
    run.public.discards_remaining = 3
    joker = materialize_generated_shop_joker_for_acquisition(GeneratedShopJokerItem(key, rarity, cost, None, cost, True))
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)
    run.public.hand[0].enhancement = "Glass"
    before = run.serialize()

    def decide(state):
        item = state.consumables[0]
        assert item.target_groups == ((7,),)
        assert len(item.get_unscored_target_cards(state)) == 35
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=item, cards=[state.hand[i] for i in indices],
        ))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.selected_hand_indices == indices
    assert evidence.before.hand[0].rank == "?"
    assert len(evidence.after.unplayed_cards) == 50 - sum(i < 7 for i in indices)
    replay = HeadlessRunState.restore(result.serialize())
    assert replay.rng_snapshot() == run.rng_snapshot()
    assert replay.public.glass_cards_destroyed == 1
    assert len(replay.public.hand) == 8 - len(indices)
    assert len(replay.require_playing_card_order()) == 52 - len(indices)
    assert len(replay.public.owned_deck) == 52 - len(indices)
    assert len(replay.draw_pile) == 43
    assert replay.consumable_usage_counts == {"c_hanged_man": 1}
    assert replay.public.jokers[0].center == key
    # Removing the eight as well leaves a seven. Only the base and
    # Abstract Jokers multiply the missing chip.
    multiplier = {"j_joker": 5, "j_abstract": 4}.get(key, 1)
    assert apply_supported_ordinary_play(replay, (0,)).public.score == score - multiplier * (1 in indices)
    assert run.serialize() == before


def _deal_hanged_man_with_joker(key):
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker
    from games.balatro.env.to_do_list_round import draw_target

    # Supply the captured table only for the Joker whose creation needs it.
    order = (
        "FLUSH_HOUSE", "FULL_HOUSE", "FLUSH", "PAIR", "HIGH_CARD", "STRAIGHT_FLUSH",
        "STRAIGHT", "TWO_PAIR", "FLUSH_FIVE", "FIVE_OF_A_KIND", "THREE_OF_A_KIND", "FOUR_OF_A_KIND",
    ) if key == "j_todo_list" else None
    start = pristine_red_white_reset(0, joker_hand_order=order)
    start.public.shop_inflation_observed = True
    assert (start.public.hand_size, start.public.round_reset_discards) == (8, 4)
    unlocked = {
        "j_glass": (2, 6), "j_acrobat": (2, 6), "j_arrowhead": (2, 7),
        "j_astronomer": (2, 8), "j_bloodstone": (2, 7), "j_bootstraps": (2, 7),
        "j_cartomancer": (2, 6), "j_certificate": (2, 6),
        "j_drivers_license": (3, 7), "j_duo": (3, 8), "j_family": (3, 8),
        "j_flower_pot": (2, 6),
        "j_hanging_chad": (1, 4),
        "j_hit_the_road": (3, 8),
        "j_swashbuckler": (1, 4), "j_throwback": (2, 6), "j_ticket": (1, 5),
        "j_troubadour": (2, 6),
        "j_wee": (3, 8),
        "j_stuntman": (3, 7),
        "j_merry_andy": (2, 7),
        "j_mr_bones": (2, 5),
        "j_onyx_agate": (2, 7),
        "j_shoot_the_moon": (1, 5),
        "j_smeared": (2, 7),
        "j_sock_and_buskin": (2, 6),
        "j_seeing_double": (2, 6),
        "j_rough_gem": (2, 7),
        "j_ring_master": (2, 5),
        "j_satellite": (2, 6),
        "j_oops": (2, 4),
        "j_tribe": (3, 8), "j_trio": (3, 8),
        "j_order": (3, 8),
        "j_matador": (2, 7),
        "j_idol": (2, 6),
        "j_invisible": (3, 8),
        "j_burnt": (3, 8),
        "j_blueprint": (3, 10), "j_brainstorm": (3, 10),
    }
    if key == "j_cavendish":
        from games.balatro.env.shop_generation_state import record_gros_michel_extinction

        start = record_gros_michel_extinction(start)
    if key in ("j_lucky_cat", "j_steel_joker", "j_stone"):
        from games.balatro.env.shop_generation_state import resolved_joker_generation_pools

        start.require_playing_card_order()[0].enhancement = {
            "j_lucky_cat": "Lucky", "j_steel_joker": "Steel", "j_stone": "Stone",
        }[key]
        start.public.joker_generation_pools = resolved_joker_generation_pools(start)
    if key == "j_ticket":
        start.require_playing_card_order()[0].enhancement = "Gold"
    if key == "j_glass":
        start.require_playing_card_order()[0].enhancement = "Glass"
    if key in unlocked:
        # Use a previously unlocked profile without changing the fresh run.
        rarity, cost = unlocked[key]
        start.public.joker_generation_pools[str(rarity)].append(
            {"key": key, "rarity": rarity, "cost": cost, "unlocked": True}
        )
    item, = (
        entry for pool in start.public.joker_generation_pools.values()
        for entry in pool if entry["key"] == key
    )
    owned = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
        run=start, center_key=key, rarity=item["rarity"], base_cost=item["cost"], edition=None, resamples=0,
        target_hand=draw_target(start) if key == "j_todo_list" else None,
    ))
    run = generate_forced_held_consumables(start_supported_nonboss_blind(owned), "c_hanged_man")
    # Marble shuffles 53 cards before drawing. Both fixtures remove an original.
    expected = ("Q", "Diamonds") if key == "j_marble" else ("A", "Hearts")
    assert (run.public.hand[0].rank, run.public.hand[0].suit) == expected
    return run


@pytest.mark.parametrize("key", sorted(REBUILDABLE_JOKER_CENTERS))
def test_env_r4_hanged_man_glass_differs_from_ordinary_removal_only_by_shatter_count(key):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    ordinary = _deal_hanged_man_with_joker(key)
    glass = ordinary.copy()
    glass.public.hand[0].enhancement = "Glass"

    def remove(run):
        view = public_tactical_observation(run)
        expose_held_tarot_to_tactical_policy(run, view)
        # Cartomancer can fill the first slot during blind selection.
        slot = len(run.public.consumables) - 1
        assert run.public.consumables[slot].center_key == "c_hanged_man"
        assert (0,) in view.consumables[slot].target_groups
        result = use_held_targeted_tarot_exact(run, slot, (0,))
        assert result.rng_snapshot() == run.rng_snapshot()
        return HeadlessRunState.restore(result.serialize())

    def compare(actual, control):
        expected = control.serialize()
        assert expected["public"]["glass_cards_destroyed"] == 0
        expected["public"]["glass_cards_destroyed"] = 1
        if key == "j_glass":
            expected["public"]["jokers"][0]["x_mult"] += 0.75
        assert actual.serialize() == expected

    shattered, removed = remove(glass), remove(ordinary)
    compare(shattered, removed)
    if key == "j_burglar":
        for run in (shattered, removed):
            assert run.public.discards_remaining == 0
            with pytest.raises(HeadlessTransitionError, match="remaining discard"):
                apply_supported_tactical_discard(run, (0,))
    else:
        compare(apply_supported_tactical_discard(shattered, (0,)), apply_supported_tactical_discard(removed, (0,)))
    if key == "j_glass":
        assert apply_supported_ordinary_play(shattered, (0,)).public.score == 26
        assert apply_supported_ordinary_play(removed, (0,)).public.score == 15
    else:
        compare(apply_supported_ordinary_play(shattered, (0,)), apply_supported_ordinary_play(removed, (0,)))


@pytest.mark.parametrize("key", [
    "j_castle", "j_mail",
])
@pytest.mark.parametrize("missing", [True, False])
def test_env_r4_hanged_man_blocks_glass_for_inconsistent_joker_round_target(key, missing):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation

    run = _deal_hanged_man_with_joker(key)
    run.public.hand[0].enhancement = "Glass"
    field = "castle_suit" if key == "j_castle" else "mail_rebate_rank"
    payload = run.serialize()
    del payload["private"][field]
    with pytest.raises(HeadlessTransitionError, match="exact round"):
        HeadlessRunState.restore(payload)
    choices = ("Clubs", "Hearts") if key == "j_castle" else ("2", "3")
    alternate = next(value for value in choices if value != getattr(run, field))
    setattr(run, field, None if missing else alternate)
    with pytest.raises(HeadlessTransitionError):
        run.serialize()
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    assert all(0 not in group for group in view.consumables[0].target_groups)
    with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
        use_held_targeted_tarot_exact(run, 0, (0,))
    assert not run.removed_original_cards
    assert not run.consumable_usage_counts


@pytest.mark.parametrize("key,slots,discards", [("j_drunkard", 8, 5), ("j_juggler", 9, 4), ("j_merry_andy", 7, 7), ("j_stuntman", 6, 4), ("j_troubadour", 10, 4), ("j_turtle_bean", 13, 4)])
def test_env_r4_hanged_man_preserves_generated_resource_joker_through_refill(key, slots, discards):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = _deal_hanged_man_with_joker(key)
    assert (len(run.public.hand), run.public.discards_remaining) == (slots, discards)
    run.public.hand[0].enhancement = "Glass"
    after = HeadlessRunState.restore(use_held_targeted_tarot_exact(run, 0, (0,)).serialize())
    assert after.removed_original_cards == (("A", "Hearts"),)
    assert len(after.public.hand) == slots - 1
    assert after.rng_snapshot() == run.rng_snapshot()
    replay = HeadlessRunState.restore(apply_supported_tactical_discard(after, (0,)).serialize())
    assert replay.public.jokers[0].center == key
    assert replay.public.round_reset_discards == discards
    assert replay.public.discards_remaining == discards - 1
    assert len(replay.public.hand) == replay.public.hand_size == slots
    assert len(replay.draw_pile) == 51 - slots - 1
    assert replay.public.glass_cards_destroyed == 1
    assert apply_supported_ordinary_play(replay, (0,)).public.score == (265 if key == "j_stuntman" else 15)


def test_env_r4_house_glass_location_does_not_change_hanged_man_choices_with_four_scorers():
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _held_tarot_facing_boss_run("The House", "c_hanged_man")
    run.public.discards_remaining = 3
    order = run.require_joker_order_state()
    for key, rarity, price in (("j_banner", 1, 5), ("j_abstract", 1, 4), ("j_blue_joker", 1, 5), ("j_bull", 2, 6)):
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem(key, rarity, price, None, price, True)
        )
        order.acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    order.set_physical_order(run.public.jokers[::-1], run.public.jokers)
    run.public.hand[0].enhancement = "Glass"
    for state, removed, shattered in ((run, "10", 1), (_exchange_house_ten_and_undrawn_nine(run), "9", 0)):
        view = public_tactical_observation(state)
        expose_held_tarot_to_tactical_policy(state, view)
        offer = view.consumables[0]
        assert offer.target_groups == ((7,),)
        assert len(offer.get_unscored_target_cards(view)) == 35
        after = use_held_targeted_tarot_exact(state, 0, (0,))
        replay = HeadlessRunState.restore(after.serialize())
        assert replay.public.glass_cards_destroyed == shattered
        assert replay.removed_original_cards == ((removed, "Clubs"),)
        assert replay.rng_snapshot() == state.rng_snapshot()
        restored = replay.require_joker_order_state()
        assert restored.creation_order == replay.public.jokers
        assert restored.physical_order == replay.public.jokers[::-1]
        # Eight high, three discards, 43 undrawn cards, $4 and four Jokers.
        assert apply_supported_ordinary_play(replay, (0,)).public.score == 15 + (13 + 90 + 86 + 8) * 13


def test_env_r4_concealed_death_and_hanged_man_respect_card_count_limits():
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    death = _held_tarot_facing_boss_run("The House", "c_death")
    with pytest.raises(HeadlessTransitionError):
        use_held_targeted_tarot_exact(death, 0, (0,))
    assert not death.consumable_usage_counts

    run = _held_tarot_facing_boss_run("The House", "c_hanged_man", opening=True)
    for _ in range(3):
        run = generate_forced_held_consumables(use_held_targeted_tarot_exact(run, 0, (0, 1)), "c_hanged_man")
    assert len(run.public.hand) == 2
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    options = view.consumables[0].get_unscored_target_cards(view)
    assert [len(group) for group in options] == [1, 1]
    with pytest.raises(HeadlessTransitionError, match="card remaining"):
        use_held_targeted_tarot_exact(run, 0, (0, 1))
    last = use_held_targeted_tarot_exact(run, 0, (0,))
    final = generate_forced_held_consumables(last, "c_hanged_man")
    final_view = public_tactical_observation(final)
    held = final_view.consumables[0]
    expose_held_tarot_to_tactical_policy(final, final_view)
    assert final_view.consumables[0] is held


@pytest.mark.parametrize("center", ["c_death", "c_hanged_man"])
def test_env_r4_house_rejects_only_groups_affected_by_known_or_possible_unsupported_cards(center):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = apply_supported_tactical_discard(_held_tarot_facing_boss_run("The House", center), (6,))
    if center == "c_death":
        run.public.hand[1].played_this_ante = True
    else:
        run.public.hand[7].enhancement = "Glass"
        egg = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_egg", 1, 4, None, 4, True)
        )
        egg.sell_value = 1  # Impossible round-end growth must block every ambiguous group.
        run.require_joker_order_state().acquire(egg, run.public.jokers)
        run.public.jokers.append(egg)
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    offer = view.consumables[0]
    if center == "c_death":
        assert offer.target_groups == ((0, 7),)
        assert not offer.get_unscored_target_cards(view)
        assert use_held_targeted_tarot_exact(run, 0, (0, 7)).public.hand[0].rank == "2"
    else:
        assert offer.target_groups == ((0,),)
        choices = offer.get_unscored_target_cards(view)
        assert len(choices) == 27
        assert all(card is not view.hand[7] for group in choices for card in group)
        assert len(use_held_targeted_tarot_exact(run, 0, (1, 2)).public.hand) == 6
        with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
            use_held_targeted_tarot_exact(run, 0, (1, 7))


def test_env_r4_house_committed_lovers_distinguishes_collection_from_hidden_positions():
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.boss_disable import disable_supported_boss
    from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.state import EnvStateFrame
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    def compare_concealed(left, right, count):
        frames = [EnvStateFrame(state=r.public) for r in (left, right)]
        views = [frame.observation() for frame in frames]
        assert views[0].hand == views[1].hand
        assert views[0].discard_pile == views[1].discard_pile
        assert left.rng_snapshot() == right.rng_snapshot()
        for branch, view, target_rank in zip((left, right), views, ("10", "8"), strict=True):
            assert [c.rank for c in view.owned_deck if c.enhancement == "Wild"] == [target_rank]
            remaining = public_tactical_observation(branch).unplayed_cards
            assert len(remaining) == count
            assert all(c.enhancement != "Wild" for c in remaining)
            assert all(c.rank == "?" for c in view.deck)
        changed = [
            name for name, a, b in zip(
                PUBLIC_OBSERVATION_SCHEMA.feature_names,
                frames[0].encoded_observation().values,
                frames[1].encoded_observation().values,
                strict=True,
            ) if a != b
        ]
        assert len(changed) == 2
        assert all(name.startswith("owned_deck.") and name.endswith(".enhancement") for name in changed)

    def choose_lovers(view):
        offer = view.consumables[0]
        assert offer.target_groups == ((7,),)
        options = offer.get_unscored_target_cards(view)
        assert len(options) == 7
        assert all(len(group) == 1 and group[0] is view.hand[i] for i, group in enumerate(options))
        context = ConsumableContext(view, cards=options[0])
        assert not offer.can_use(context)
        with pytest.raises(HeadlessTransitionError, match="visible Tarot targets"):
            offer.use(context)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=offer, cards=options[0]))

    def choose_fool(view):
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=view.consumables[0]))

    original = generate_forced_held_consumables(_held_tarot_facing_boss_run("The House", "c_lovers"), "c_fool")
    swapped = original.copy()
    hand = swapped.public.hand
    hand[0], hand[1] = hand[1], hand[0]
    branches = []
    for source in (original, swapped):
        before = source.serialize()
        run = source
        positions = [(card.rank, card.suit, card.face_down) for card in source.public.hand]
        for decision in (choose_lovers, choose_fool, choose_lovers):
            result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decision))
            assert evidence.selected_hand_indices == (() if decision is choose_fool else (0,))
            assert evidence.before.hand[0].rank == evidence.after.hand[0].rank == "?"
            assert len(evidence.after.unplayed_cards) == 49
            assert result.public.hand[0].enhancement == "Wild"
            assert [(c.rank, c.suit, c.face_down) for c in result.public.hand] == positions
            assert result.rng_snapshot() == source.rng_snapshot()
            run = HeadlessRunState.restore(result.serialize())
        assert source.serialize() == before
        assert run.consumable_usage_counts == {"c_lovers": 2, "c_fool": 1}
        assert run.public.last_tarot_planet == "c_lovers"
        assert not run.public.consumables
        branches.append(run)

    compare_concealed(*branches, 49)

    discarded = [apply_supported_tactical_discard(run, (0,)) for run in branches]
    compare_concealed(*(HeadlessRunState.restore(run.serialize()) for run in discarded), 48)
    for run, rank, score in zip(branches, ("10", "8"), (30, 28), strict=True):
        played = apply_supported_ordinary_play(run, (0,))
        revealed = EnvStateFrame(state=played.public).observation().discard_pile[-1]
        assert (revealed.rank, revealed.enhancement, played.public.score) == (rank, "Wild", score)
        assert len(played.require_unplayed_cards()) == 48
        disabled = disable_supported_boss(run)
        shown = EnvStateFrame(state=disabled.public).observation().hand[0]
        assert (shown.rank, shown.enhancement) == (rank, "Wild")
        assert len(disabled.require_unplayed_cards()) == 43


def test_env_r4_house_lovers_hides_swapped_targets_through_restore_and_play():
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.observation_encoding import encode_public_observation
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.state import EnvStateFrame

    def encode(run):
        return encode_public_observation(EnvStateFrame(state=run.public))

    def restore(run):
        return restore_headless_run_state(serialize_headless_run_state(run))

    original = _held_tarot_facing_boss_run("The House", "c_lovers")
    swapped = original.copy()
    hand = swapped.public.hand
    assert [(c.rank, c.face_down) for c in hand[:2]] == [("10", True), ("8", True)]
    hand[0], hand[1] = hand[1], hand[0]
    assert encode(original) == encode(swapped)

    converted = []
    for source, rank in ((original, "10"), (swapped, "8")):
        run = restore(source)
        assert run.public.hand[0].rank == rank
        assert encode(run) == encode(source)
        before = serialize_headless_run_state(run)
        observation = public_observation_state(run.public)
        expose_held_tarot_to_tactical_policy(run, observation)
        assert observation.consumables[0].target_groups == ((7,),)
        unknown = run.copy()
        unknown.wheel_flipped = None
        with pytest.raises(HeadlessTransitionError, match="visible hand target"):
            use_held_targeted_tarot_exact(unknown, 0, (0,))
        assert serialize_headless_run_state(run) == before

        result = use_held_targeted_tarot_exact(run, 0, (7,))
        replay = restore(result)
        assert replay.public.hand[7].enhancement == "Wild"
        assert replay.public.hand[0].rank == rank
        assert encode(replay) == encode(result)
        converted.append(replay)

    assert encode(converted[0]) == encode(converted[1])
    left, right = (apply_supported_ordinary_play(run, (7,)) for run in converted)
    assert left.public.score == right.public.score == 22
    assert left.rng_snapshot() == right.rng_snapshot()
    assert encode(left) == encode(right)


@pytest.mark.parametrize("boss", ["The Mark", "The Fish", "The Wheel", "The House"])
def test_env_r4_held_lovers_previews_only_visible_cards_in_facing_bosses(boss):
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.serialization import serialize_headless_run_state

    run = _held_tarot_facing_boss_run(boss, "c_lovers")
    facing = [card.face_down for card in run.public.hand]
    visible = [index for index, face_down in enumerate(facing) if not face_down]
    hidden = facing.index(True)
    before = serialize_headless_run_state(run)

    hidden_result = use_held_targeted_tarot_exact(run, 0, (hidden,))
    assert hidden_result.public.hand[hidden].face_down
    assert all(card is not hidden_result.public.hand[hidden] for card in hidden_result.require_unplayed_cards())
    observation = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, observation)
    assert observation.consumables[0].target_groups == tuple((index,) for index in visible)
    assert serialize_headless_run_state(run) == before

    target = visible[0]
    converted = use_held_targeted_tarot_exact(run, 0, (target,))
    assert converted.public.hand[target].enhancement == "Wild"
    assert [card.face_down for card in converted.public.hand] == facing
    assert converted.rng_snapshot() == run.rng_snapshot()
    assert converted.public.consumables == []
    played = apply_supported_ordinary_play(converted, (target,))
    assert played.public.score > converted.public.score
    control = apply_supported_ordinary_play(run, (target,))
    assert [(card.rank, card.suit, card.face_down) for card in played.public.hand] == [
        (card.rank, card.suit, card.face_down) for card in control.public.hand
    ]
    assert played.rng_snapshot() == control.rng_snapshot()
    if boss == "The Mark":
        assert all(card.face_down == (card.rank in {"J", "Q", "K"}) for card in played.public.hand)


@pytest.mark.parametrize("boss", ["The Hook", "The Mark"])
def test_env_r4_held_hanged_man_preserves_boss_continuation_after_original_removal(boss):
    from games.balatro.env.blind_start import start_supported_start_inert_boss
    from games.balatro.env.boss_facing import start_supported_deterministic_facing_boss
    from games.balatro.env.boss_play import apply_hook_press_play_discards
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.boss_name = boss
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    start = start_supported_start_inert_boss if boss == "The Hook" else start_supported_deterministic_facing_boss
    run = generate_forced_held_consumables(start(run), "c_hanged_man")
    target = next(i for i, card in enumerate(run.public.hand) if not card.face_down)
    identity = (run.public.hand[target].rank, run.public.hand[target].suit)
    if boss == "The Mark":
        hidden = next(i for i, card in enumerate(run.public.hand) if card.face_down)
        hidden_result = use_held_targeted_tarot_exact(run, 0, (hidden,))
        assert len(hidden_result.public.hand) == len(run.public.hand) - 1
        assert len(hidden_result.require_unplayed_cards()) == len(run.require_unplayed_cards()) - 1
    else:
        short = run.copy()
        short.discard_pile.extend(short.public.hand[1:])
        short.public.discard_pile.extend(short.public.hand[1:])
        del short.public.hand[1:]
        with pytest.raises(HeadlessTransitionError, match="card remaining for the tactical phase"):
            use_held_targeted_tarot_exact(short, 0, (0,))
        assert len(short.public.consumables) == 1

    result = use_held_targeted_tarot_exact(run, 0, (target,))
    assert result.removed_original_cards == (identity,)
    assert result.rng_snapshot() == run.rng_snapshot()
    assert result.public.hands_remaining == run.public.hands_remaining
    next_index = next(i for i, card in enumerate(result.public.hand) if not card.face_down)
    played = apply_supported_ordinary_play(result, (next_index,))
    assert len(played.public.hand) == played.public.hand_size
    if boss == "The Hook":
        action = BalatroAction(PLAY_CARDS, cards=[result.public.hand[next_index]])
        forced = apply_hook_press_play_discards(result, action)
        assert [_card_signature(card) for card in played.public.discard_pile[:-1]] == [
            _card_signature(card) for card in forced.public.discard_pile
        ]
        assert len(forced.public.discard_pile) == 2
        assert played.rng_snapshot() == forced.rng_snapshot()
    else:
        assert all(card.face_down == (card.rank in {"J", "Q", "K"}) for card in played.public.hand)


def _held_tarot_debuff_boss_run(boss, center, *, played=(), seed=0):
    from games.balatro.env.blind_progression import BlindProgressionState
    from games.balatro.env.boss_selection import BOSS_KEY_BY_NAME
    from games.balatro.env.blind_start import (
        start_supported_pillar, start_supported_plant, start_supported_static_suit_debuff_boss,
    )
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.boss_name = boss
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.blind_score = 1600
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run.blind_progression_state = BlindProgressionState(
        small_status="Defeated", big_status="Defeated", boss_status="Current",
        blind_on_deck="Boss", blind_ante=2, boss_name=boss,
    )
    run.boss_selection_state.usage_counts[BOSS_KEY_BY_NAME[boss]] += 1
    for card in run.require_playing_card_order():
        if (card.rank, card.suit) in played:
            card.played_this_ante = True
    start = {
        "The Plant": start_supported_plant,
        "The Pillar": start_supported_pillar,
    }.get(boss, start_supported_static_suit_debuff_boss)
    return generate_forced_held_consumables(start(run), center)


def _apply_boss_enhancement(run, target, enhancement):
    from copy import deepcopy

    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    original = run.public.hand[target]
    pillar = run.public.boss_name == "The Pillar"
    expected_debuff = original.debuffed and not pillar
    before = serialize_headless_run_state(run)

    def decide(state):
        held = state.consumables[0]
        assert (target,) in held.target_groups
        projected = deepcopy(state)
        context = ConsumableContext(state=projected, cards=[projected.hand[target]])
        assert projected.consumables[0].can_use(context)
        projected.consumables[0].use(context)
        assert projected.hand[target].enhancement == enhancement
        assert projected.hand[target].debuffed is expected_debuff
        assert not projected.hand[target].played_this_ante
        if pillar:
            assert projected.hand[-1].debuffed and projected.hand[-1].played_this_ante
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, cards=[state.hand[target]], target=held))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert serialize_headless_run_state(run) == before
    assert evidence.selected_hand_indices == (target,)
    restored = restore_headless_run_state(serialize_headless_run_state(result))
    assert not restored.public.consumables
    assert restored.consumable_usage_counts == {run.public.consumables[0].center_key: 1}
    assert restored.rng_snapshot() == run.rng_snapshot()
    for source, card in zip(run.require_playing_card_order(), restored.require_playing_card_order(), strict=True):
        assert (card.rank, card.suit) == (source.rank, source.suit)
        assert card.debuffed is (expected_debuff if source is original else source.debuffed)
        assert card.played_this_ante is (False if source is original else source.played_this_ante)
        assert card.enhancement == (enhancement if source is original else source.enhancement)
        if source is original:
            assert restored.public.hand[target] is card
            assert card.seal == original.seal
    if pillar:
        _assert_pillar_snapshot(restored, run.public.hand[-1])
    return restored


def _assert_pillar_snapshot(run, retained):
    expected = tuple(
        (card.rank, card.suit) == (retained.rank, retained.suit)
        for card in run.require_playing_card_order()
    )
    assert sum(expected) == 1
    assert run.pillar_debuff_snapshot == (expected, ())
    assert tuple(card.debuffed for card in run.require_playing_card_order()) == expected


@pytest.mark.parametrize("seed,group,identity,debuffed,baseline,converted", [
    (5, (0, 1, 4, 6, 7), ("A", "Spades"), False, ("HIGH_CARD", 16), ("FLUSH", 228)),
    (11, (0, 2, 3, 4, 6), ("J", "Spades"), True, ("HIGH_CARD", 5), ("HIGH_CARD", 5)),
    (32, (1, 2, 4, 5, 7), ("K", "Diamonds"), True, ("FLUSH", 184), ("FLUSH", 184)),
])
def test_env_r4_plant_lovers_flush_uses_only_printed_suit_when_debuffed(
    seed, group, identity, debuffed, baseline, converted,
):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = _held_tarot_debuff_boss_run("The Plant", "c_lovers", seed=seed)
    target = group[0]
    card = run.public.hand[target]
    assert (card.rank, card.suit) == identity and card.debuffed is debuffed
    assert {run.public.hand[i].suit for i in group[1:]} == ({"Hearts"} if seed == 5 else {"Diamonds"})
    restored = _apply_boss_enhancement(run, target, "Wild")
    for source, (hand, score) in ((run, baseline), (restored, converted)):
        played = apply_supported_ordinary_play(source, group)
        counts = played.public.round_hand_play_counts
        assert {name: count for name, count in counts.items() if count} == {hand: 1}
        assert played.public.score == score


@pytest.mark.parametrize("center,enhancement,score", [
    ("c_lovers", "Wild", 25), ("c_tower", "Stone", 105),
])
def test_env_r4_pillar_red_seal_queen_after_held_tarot(center, enhancement, score):
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = _held_tarot_debuff_boss_run(
        "The Pillar", center, played=(("Q", "Clubs"), ("2", "Hearts")),
    )
    queen = run.public.hand[0]
    assert queen.debuffed and queen.rank == "Q"
    queen.seal = "Red"
    run.public.score = run.public.blind.requirement - 1
    restored = _apply_boss_enhancement(run, 0, enhancement)
    cleared = apply_supported_ordinary_play(restored, (0,))
    assert cleared.public.score - run.public.score == score
    _assert_pillar_snapshot(cleared, run.public.hand[-1])
    settled = restore_headless_run_state(serialize_headless_run_state(cash_out_supported_boss(cleared)))
    assert settled.pillar_debuff_snapshot is None
    retained, = (c for c in settled.require_playing_card_order() if (c.rank, c.suit) == ("Q", "Clubs"))
    assert (retained.enhancement, retained.seal, retained.debuffed) == (enhancement, "Red", False)


@pytest.mark.parametrize("center,enhancement", [("c_chariot", "Steel"), ("c_devil", "Gold")])
@pytest.mark.parametrize("boss,target,debuffed", [
    ("The Plant", 0, True), ("The Plant", 3, False), ("The Pillar", 3, False),
])
@pytest.mark.parametrize("seal,steel_score,gold_balance", [(None, 22, 16), ("Red", 33, 20)])
def test_env_r4_boss_held_steel_and_gold_through_cash_out(
    center, enhancement, boss, target, debuffed, seal, steel_score, gold_balance,
):
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    history = (("7", "Spades"), ("2", "Hearts")) if boss == "The Pillar" else ()
    run = _held_tarot_debuff_boss_run(boss, center, played=history)
    run.public.score = run.public.blind.requirement - 1
    run.public.hand[target].seal = seal
    assert run.public.money == 4
    assert run.public.hand[target].debuffed is (debuffed or bool(history))
    assert run.public.hand[1].rank == "10"
    position = next(i for i, card in enumerate(run.require_playing_card_order()) if card is run.public.hand[target])
    restored = _apply_boss_enhancement(run, target, enhancement)
    cleared = apply_supported_ordinary_play(restored, (1,))
    assert cleared.public.phase == "ROUND_EVAL"
    assert cleared.public.score - run.public.score == (steel_score if enhancement == "Steel" and not debuffed else 15)
    assert cleared.public.money == 4
    if history:
        _assert_pillar_snapshot(cleared, run.public.hand[-1])
    settled = cash_out_supported_boss(cleared)
    # Gold takes $4 to $7, or $10 with Red Seal, before interest.
    assert settled.public.money == (gold_balance if enhancement == "Gold" and not debuffed else 12)
    retained = settled.require_playing_card_order()[position]
    assert retained.enhancement == enhancement and not retained.debuffed
    assert retained.seal == seal
    assert settled.pillar_debuff_snapshot is None
    assert not any(card.debuffed for card in settled.require_playing_card_order())


@pytest.mark.parametrize("boss,seed,target,identity,debuffed,shatters", [
    ("The Plant", 4, 0, ("Q", "Hearts"), True, False),
    ("The Plant", 4, 3, ("7", "Hearts"), False, True),
    ("The Plant", 0, 3, ("7", "Spades"), False, False),
    ("The Pillar", 4, 3, ("7", "Hearts"), False, True),
    ("The Pillar", 0, 3, ("7", "Spades"), False, False),
])
@pytest.mark.parametrize("seal,glass_score", [(None, 24), ("Red", 76)])
@pytest.mark.parametrize("clear", [False, True])
def test_env_r4_boss_justice_glass_roll_and_removal(
    boss, seed, target, identity, debuffed, shatters, seal, glass_score, clear,
):
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    retained_identity = ("4", "Diamonds") if seed == 4 else ("2", "Hearts")
    history = (identity, retained_identity) if boss == "The Pillar" else ()
    run = _held_tarot_debuff_boss_run(boss, "c_justice", seed=seed, played=history)
    run.public.glass_cards_destroyed = 2
    source = run.public.hand[target]
    source.seal = seal
    if clear:
        run.public.score = run.public.blind.requirement - 1
    assert (source.rank, source.suit) == identity and source.debuffed is (debuffed or bool(history))
    restored = _apply_boss_enhancement(run, target, "Glass")
    expected = restored.copy()
    if not debuffed:
        assert (expected.rng.random("glass") < 0.25) is shatters
    played = apply_supported_ordinary_play(restored, (target,))
    replay = restore_headless_run_state(serialize_headless_run_state(played))
    assert replay.public.score - run.public.score == (5 if debuffed else glass_score)
    assert restored.public.glass_cards_destroyed == 2
    assert replay.public.glass_cards_destroyed == 2 + int(shatters)
    assert replay.rng_snapshot() == expected.rng_snapshot()
    assert replay.removed_original_cards == ((identity,) if shatters else ())
    order = [(card.rank, card.suit) for card in run.require_playing_card_order()]
    if shatters:
        order.remove(identity)
    assert [(card.rank, card.suit) for card in replay.require_playing_card_order()] == order
    if history:
        _assert_pillar_snapshot(replay, run.public.hand[-1])
    if not clear:
        assert replay.public.phase == "SELECTING_HAND"
        assert [card.enhancement for card in replay.public.discard_pile] == ([] if shatters else ["Glass"])
    else:
        assert replay.public.phase == "ROUND_EVAL"
        settled = restore_headless_run_state(serialize_headless_run_state(cash_out_supported_boss(replay)))
        assert settled.public.glass_cards_destroyed == replay.public.glass_cards_destroyed
        assert settled.pillar_debuff_snapshot is None
        assert not any(card.debuffed for card in settled.require_playing_card_order())
        assert settled.removed_original_cards == replay.removed_original_cards
        assert [(card.rank, card.suit) for card in settled.require_playing_card_order()] == order
        if not shatters:
            retained = settled.require_playing_card_order()[order.index(identity)]
            assert (retained.enhancement, retained.seal, retained.debuffed) == ("Glass", seal, False)


@pytest.mark.parametrize("boss,seed,affected,other", [
    ("The Goad", 0, ("7", "Spades"), ("7", "Hearts")),
    ("The Window", 2, ("A", "Diamonds"), ("A", "Clubs")),
    ("The Head", 0, ("7", "Hearts"), ("7", "Spades")),
    ("The Club", 2, ("A", "Clubs"), ("A", "Diamonds")),
    ("The Pillar", 0, ("7", "Spades"), ("7", "Hearts")),
    ("The Plant", 0, ("Q", "Clubs"), ("7", "Spades")),
])
@pytest.mark.parametrize("center,enhancement,sevens,aces,pillar_pair", [
    ("c_magician", "Lucky", (252, 374), (16, 42), 528),
    ("c_empress", "Mult", (60, 102), (80, 126), 240),
    ("c_heirophant", "Bonus", (42, 94), (46, 102), 168),
])
def test_env_r4_mixed_tarot_targets_under_boss(
    boss, seed, affected, other, center, enhancement, sevens, aces, pillar_pair,
):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    retained = ("2", "Hearts")
    run = _held_tarot_debuff_boss_run(boss, center, played=(affected, retained), seed=seed)
    positions = {(card.rank, card.suit): i for i, card in enumerate(run.public.hand)}
    blocked, clear = positions[affected], positions[other]
    assert run.public.hand[blocked].debuffed and not run.public.hand[clear].debuffed
    targets = tuple(sorted((blocked, clear)))
    before = serialize_headless_run_state(run)
    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    held = projected.consumables[0]
    assert targets in held.target_groups
    context = ConsumableContext(state=projected, cards=[projected.hand[i] for i in targets])
    assert held.can_use(context)
    held.use(context)

    converted = use_held_targeted_tarot_exact(restore_headless_run_state(before), 0, targets)
    assert serialize_headless_run_state(run) == before
    assert converted.consumable_usage_counts == {center: 1} and not converted.public.consumables
    assert converted.rng_snapshot() == run.rng_snapshot()
    restored = restore_headless_run_state(serialize_headless_run_state(converted))
    for i, card in enumerate(restored.public.hand):
        expected = enhancement if i in targets else None
        debuffed = run.public.hand[i].debuffed and not (boss == "The Pillar" and i == blocked)
        for observed in (card, projected.hand[i]):
            assert observed.enhancement == expected
            assert observed.debuffed is debuffed
            assert observed.played_this_ante is (i == positions[retained])
    if boss == "The Pillar":
        assert sum(restored.pillar_debuff_snapshot[0]) == 1

    # Each branch starts from the same restored hand. Seed 0 hits both
    # Lucky effects on the first scoring card. Seed 2 misses both.
    single_score, pair_score = sevens if other[0] == "7" else aces
    lucky_roll = (seed == 0,) if enhancement == "Lucky" else ()
    if boss == "The Pillar":
        _assert_mixed_tarot_play(restored, (blocked,), single_score, lucky_roll)
        pair_score = pillar_pair
        combined_rolls = (True, False) if enhancement == "Lucky" else ()
    else:
        _assert_mixed_tarot_play(restored, (blocked,), 5, ())
        combined_rolls = lucky_roll
    if boss == "The Plant":
        # The debuffed Queen still wins High Card. The seven is a kicker.
        pair_score = 5
        combined_rolls = ()
    _assert_mixed_tarot_play(restored, (clear,), single_score, lucky_roll)
    _assert_mixed_tarot_play(restored, targets, pair_score, combined_rolls)


def _assert_mixed_tarot_play(restored, selection, expected_score, lucky_rolls):
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    expected_rng = restored.copy()
    money = restored.public.money
    for hit in lucky_rolls:
        assert (expected_rng.rng.random("lucky_mult") < 0.2) is hit
        assert (expected_rng.rng.random("lucky_money") < 1 / 15) is hit
        if hit:
            money += 20
    played = apply_supported_ordinary_play(restored, selection)
    assert played.public.score == expected_score
    assert played.public.money == money
    assert played.rng_snapshot() == expected_rng.rng_snapshot()
    replay = restore_headless_run_state(serialize_headless_run_state(played))
    assert len(replay.public.hand) == 8
    for card, index in zip(replay.public.discard_pile, selection, strict=True):
        source = restored.public.hand[index]
        assert (card.rank, card.suit) == (source.rank, source.suit)
        assert card.enhancement == source.enhancement and card.played_this_ante
        assert card.debuffed is source.debuffed


@pytest.mark.parametrize("boss,suit", [
    ("The Goad", "Spades"), ("The Window", "Diamonds"),
    ("The Head", "Hearts"), ("The Club", "Clubs"),
])
@pytest.mark.parametrize("center,enhancement,starts_debuffed,ends_debuffed,score", [
    ("c_lovers", "Wild", False, True, 5),
    ("c_tower", "Stone", True, False, 55),
    ("c_magician", "Lucky", True, True, 5),
    ("c_empress", "Mult", True, True, 5),
    ("c_justice", "Glass", True, True, 5),
    ("c_heirophant", "Bonus", True, True, 5),
])
def test_env_r4_held_tarot_refreshes_only_its_targets_under_suit_bosses(
    boss, suit, center, enhancement, starts_debuffed, ends_debuffed, score,
):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state

    run = _held_tarot_debuff_boss_run(boss, center)
    target = next(
        index for index, card in enumerate(run.public.hand)
        if (card.suit == suit) is starts_debuffed
    )
    cards = run.require_playing_card_order()
    physical_index = next(index for index, card in enumerate(cards) if card is run.public.hand[target])
    debuffs = [card.debuffed for card in cards]
    assert debuffs[physical_index] is starts_debuffed

    drifted = run.copy()
    drifted.public.hand[target].debuffed = not starts_debuffed
    with pytest.raises(HeadlessTransitionError, match="incomplete or unowned card debuffs"):
        use_held_targeted_tarot_exact(drifted, 0, (target,))
    assert len(drifted.public.consumables) == 1
    assert not drifted.consumable_usage_counts

    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    context = ConsumableContext(state=projected, cards=[projected.hand[target]])
    assert projected.consumables[0].can_use(context)
    projected.consumables[0].use(context)
    assert projected.hand[target].debuffed is ends_debuffed
    assert projected.hand[target].enhancement == enhancement

    converted = use_held_targeted_tarot_exact(run, 0, (target,))
    debuffs[physical_index] = ends_debuffed
    assert [card.debuffed for card in converted.require_playing_card_order()] == debuffs
    assert converted.public.hand[target].enhancement == enhancement
    assert converted.consumable_usage_counts == {center: 1}
    assert not converted.public.consumables
    assert converted.rng_snapshot() == run.rng_snapshot()
    played = apply_supported_ordinary_play(converted, (target,))
    assert played.public.score == score
    assert played.rng_snapshot() == converted.rng_snapshot()
    assert played.require_playing_card_order()[physical_index].enhancement == enhancement


@pytest.mark.parametrize("boss", ["The Goad", "The Window", "The Head", "The Club"])
@pytest.mark.parametrize("center,enhancement", [("c_chariot", "Steel"), ("c_devil", "Gold")])
def test_debuffed_held_tarot_enhancement_stays_inactive_through_boss_clear(boss, center, enhancement):
    from games.balatro.env.boss_cash_out import cash_out_supported_boss
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = _held_tarot_debuff_boss_run(boss, center)
    run.public.score = run.public.blind.requirement - 1
    target = next(i for i, card in enumerate(run.public.hand) if card.debuffed)
    play = next(i for i, card in enumerate(run.public.hand) if not card.debuffed)
    position = next(
        i for i, card in enumerate(run.require_playing_card_order()) if card is run.public.hand[target]
    )
    converted = use_held_targeted_tarot_exact(run, 0, (target,))
    assert converted.public.hand[target].enhancement == enhancement
    assert converted.public.hand[target].debuffed
    control = apply_supported_ordinary_play(run, (play,))
    cleared = apply_supported_ordinary_play(converted, (play,))
    assert cleared.public.phase == control.public.phase == "ROUND_EVAL"
    assert cleared.public.score == control.public.score
    settled = cash_out_supported_boss(cleared)
    assert settled.public.money == cash_out_supported_boss(control).public.money
    retained = settled.require_playing_card_order()[position]
    assert retained.enhancement == enhancement and not retained.debuffed


@pytest.mark.parametrize("boss,suit,center", [
    ("The Goad", "Spades", "c_world"), ("The Window", "Diamonds", "c_star"),
    ("The Head", "Hearts", "c_sun"), ("The Club", "Clubs", "c_moon"),
])
def test_env_r4_held_suit_conversion_refreshes_three_copies_under_suit_bosses(boss, suit, center):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    run = _held_tarot_debuff_boss_run(boss, center)
    origin = next(card for card in run.public.hand if card.suit != suit)
    origin_index = next(index for index, card in enumerate(run.public.hand) if card is origin)
    first_copy = len(run.public.hand)
    for _ in range(3):
        append_playing_card_copy(run, origin)
    changed_original = use_held_targeted_tarot_exact(run, 0, (origin_index,))
    assert changed_original.original_card_changes == (((origin.rank, origin.suit), (origin.rank, suit)),)
    assert changed_original.public.hand[origin_index].debuffed
    assert apply_supported_ordinary_play(changed_original, (origin_index,)).public.score == 5

    converted = use_held_targeted_tarot_exact(run, 0, tuple(range(first_copy, first_copy + 3)))
    assert _card_signature(converted.public.hand[origin_index]) == _card_signature(origin)
    assert not converted.public.hand[origin_index].debuffed
    assert [(card.rank, card.suit, card.debuffed) for card in converted.public.hand[-3:]] == [
        (origin.rank, suit, True)
    ] * 3
    assert converted.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(converted, (first_copy,)).public.score == 5


@pytest.mark.parametrize("boss,center,suit,seed,targets,freed,blocked,score", [
    ("The Goad", "c_sun", "Hearts", 1, (0, 1, 5), 5, 6, 10),
    ("The Head", "c_world", "Spades", 0, (0, 3, 4), 4, 7, 12),
    ("The Club", "c_star", "Diamonds", 0, (0, 2, 3), 0, 1, 15),
    ("The Window", "c_moon", "Clubs", 0, (0, 2, 3), 2, 6, 13),
])
def test_env_r4_held_suit_tarot_lifts_only_selected_original_debuffs(
    boss, center, suit, seed, targets, freed, blocked, score,
):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = _held_tarot_debuff_boss_run(boss, center, seed=seed)
    hand = run.public.hand
    assert hand[freed].debuffed and hand[blocked].debuffed
    assert apply_supported_ordinary_play(run, (freed,)).public.score == 5
    changes = tuple(sorted(
        ((hand[i].rank, hand[i].suit), (hand[i].rank, suit)) for i in targets if hand[i].suit != suit
    ))
    assert len(changes) == 2
    before = serialize_headless_run_state(run)
    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    held = projected.consumables[0]
    assert targets in held.target_groups
    context = ConsumableContext(state=projected, cards=[projected.hand[i] for i in targets])
    assert held.can_use(context)
    held.use(context)

    converted = use_held_targeted_tarot_exact(run, 0, targets)
    assert serialize_headless_run_state(run) == before
    restored = restore_headless_run_state(serialize_headless_run_state(converted))
    assert restored.original_card_changes == changes
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert restored.consumable_usage_counts == {center: 1} and not restored.public.consumables
    for i, original in enumerate(hand):
        expected = (original.rank, suit if i in targets else original.suit, original.debuffed and i not in targets)
        for card in (projected.hand[i], restored.public.hand[i]):
            assert (card.rank, card.suit, card.debuffed) == expected
    assert apply_supported_ordinary_play(restored, (freed,)).public.score == score
    assert apply_supported_ordinary_play(restored, (blocked,)).public.score == 5


@pytest.mark.parametrize("center,suit,seed,rank,original", [
    ("c_star", "Diamonds", 0, "Q", "Clubs"),
    ("c_moon", "Clubs", 1, "K", "Diamonds"),
    ("c_sun", "Hearts", 0, "Q", "Clubs"),
    ("c_world", "Spades", 0, "Q", "Clubs"),
])
@pytest.mark.parametrize("remove_original", [False, True])
def test_env_r4_plant_suit_change_then_shatter_tracks_physical_face(
    center, suit, seed, rank, original, remove_original,
):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _held_tarot_debuff_boss_run("The Plant", center, seed=seed)
    run = generate_forced_held_consumables(run, "c_hanged_man")
    for key, rarity, cost in (("j_glass", 2, 6), ("j_caino", 4, 20)):
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem(key, rarity, cost, None, cost, True)
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    face = run.public.hand[0]
    assert (face.rank, face.suit, face.debuffed) == (rank, original, True)
    face.enhancement = "Glass"
    copy_index = len(run.public.hand)
    append_playing_card_copy(run, face)
    converted = use_held_targeted_tarot_exact(run, 0, (0, copy_index))
    converted = HeadlessRunState.restore(converted.serialize())
    change = (((rank, original), (rank, suit)),)
    assert converted.original_card_changes == change
    for index in (0, copy_index):
        card = converted.public.hand[index]
        assert (card.rank, card.suit, card.enhancement, card.debuffed) == (rank, suit, "Glass", True)
    assert [j.x_mult for j in converted.public.jokers] == [1.0, 1.0]

    target = 0 if remove_original else copy_index
    removed = use_held_targeted_tarot_exact(converted, 0, (target,))
    restored = HeadlessRunState.restore(removed.serialize())
    assert restored.removed_original_cards == (((rank, original),) if remove_original else ())
    assert restored.original_card_changes == (() if remove_original else change)
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert restored.public.glass_cards_destroyed == 1
    assert [j.x_mult for j in restored.public.jokers] == [1.75, 1.0]
    survivor = copy_index - 1 if remove_original else 0
    card = restored.public.hand[survivor]
    assert (card.rank, card.suit, card.enhancement, card.debuffed) == (rank, suit, "Glass", True)
    played = apply_supported_ordinary_play(restored, (survivor,))
    assert played.public.score == 8
    assert played.public.glass_cards_destroyed == 1
    assert played.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("boss", ["The Head", "The Plant", "The Pillar"])
def test_env_r4_held_suit_conversion_preserves_original_suits_into_next_boss(boss):
    from games.balatro.env.blind_start import (
        start_supported_nonboss_blind,
        start_supported_pillar,
        start_supported_plant,
        start_supported_static_suit_debuff_boss,
    )
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.blind = Blind(BlindType.BIG, 1, reward=4)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), "c_sun")
    source = next(card for card in run.public.hand if card.rank == "Q" and card.suit == "Clubs")
    position = len(run.public.hand)
    append_playing_card_copy(run, source)
    converted = use_held_targeted_tarot_exact(run, 0, (position,))
    retained_copy = converted.require_playing_card_order()[-1]
    assert (retained_copy.rank, retained_copy.suit, retained_copy.original_suit_nominal) == ("Q", "Hearts", 0.002)
    cleared = apply_supported_ordinary_play(converted, (position,))
    shop = cash_out_baseline_ordinary_blind(cleared)
    shop.public.phase = "BLIND_SELECT"
    shop.public.shop_active = False
    shop.public.boss_name = boss
    shop.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    start = {
        "The Head": start_supported_static_suit_debuff_boss,
        "The Plant": start_supported_plant,
        "The Pillar": start_supported_pillar,
    }[boss]

    drifted = shop.copy()
    drifted.require_playing_card_order()[-1].original_suit_nominal = None
    with pytest.raises(HeadlessTransitionError, match="exact original-suit nominal"):
        start(drifted)
    drifted = shop.copy()
    drifted_original = next(
        card for card in drifted.require_playing_card_order() if (card.rank, card.suit) == ("Q", "Clubs")
    )
    drifted_original.original_suit_nominal = 0.003
    with pytest.raises(HeadlessTransitionError, match="unchanged base card"):
        start(drifted)
    started = start(shop)
    order = started.require_playing_card_order()
    original = next(card for card in order if card.rank == "Q" and card.suit == "Clubs")
    assert order[-1].original_suit_nominal == original.original_suit_nominal == 0.002
    assert order[-1].debuffed
    assert original.debuffed is (boss == "The Plant")
    assert len(started.public.hand) == 8


def test_env_r4_held_strength_and_death_keep_exact_copy_debuffs_under_suit_boss():
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = _held_tarot_debuff_boss_run("The Goad", "c_strength")
    affected = next(card for card in run.public.hand if card.debuffed)
    unaffected = next(card for card in run.public.hand if not card.debuffed)
    left, right = len(run.public.hand), len(run.public.hand) + 1
    append_playing_card_copy(run, unaffected)
    append_playing_card_copy(run, affected)

    raised = use_held_targeted_tarot_exact(run, 0, (right,))
    assert affected.rank == "7"
    assert (raised.public.hand[right].rank, raised.public.hand[right].suit) == ("8", "Spades")
    assert raised.public.hand[right].debuffed
    raised = generate_forced_held_consumables(raised, "c_death")
    copied = use_held_targeted_tarot_exact(raised, 0, (left, right))
    assert _card_signature(copied.public.hand[right]) == _card_signature(raised.public.hand[right])
    assert _card_signature(copied.public.hand[left]) == _card_signature(copied.public.hand[right])
    assert copied.public.hand[left].debuffed and copied.public.hand[right].debuffed
    assert copied.public.hand[left].original_suit_nominal != copied.public.hand[right].original_suit_nominal
    assert copied.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(copied, (left,)).public.score == 5


@pytest.mark.parametrize("destroy_original", [False, True])
@pytest.mark.parametrize("boss", ["The Goad", "The Plant"])
def test_env_r4_held_hanged_man_keeps_debuffed_physical_survivor(boss, destroy_original):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state

    run = _held_tarot_debuff_boss_run(boss, "c_hanged_man")
    survivor_index = next(index for index, card in enumerate(run.public.hand) if card.debuffed)
    destroyed_index = len(run.public.hand)
    append_playing_card_copy(run, run.public.hand[survivor_index])
    if destroy_original:
        survivor_index, destroyed_index = destroyed_index, survivor_index
    resulting_index = survivor_index - int(destroyed_index < survivor_index)
    observation = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, observation)
    survivor = observation.hand[survivor_index]
    destroyed = observation.hand[destroyed_index]
    assert survivor == destroyed and survivor is not destroyed
    context = ConsumableContext(state=observation, cards=[destroyed])
    assert observation.consumables[0].can_use(context)
    observation.consumables[0].use(context)
    assert observation.hand[resulting_index] is survivor
    assert all(card is not destroyed for card in observation.hand)

    result = use_held_targeted_tarot_exact(run, 0, (destroyed_index,))
    assert len(result.require_playing_card_order()) == 52
    assert result.removed_original_cards == (((destroyed.rank, destroyed.suit),) if destroy_original else ())
    assert result.public.hand[resulting_index].debuffed
    assert result.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(result, (resulting_index,)).public.score == 5


@pytest.mark.parametrize("boss", ["The Plant", "The Pillar", "The Club"])
@pytest.mark.parametrize("destroy_original", [False, True])
@pytest.mark.parametrize("destruction", [False, True])
def test_env_r4_hanged_man_shatters_only_selected_debuffed_glass(boss, destroy_original, destruction):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    identity = ("Q", "Clubs")
    history = (identity,) if boss == "The Pillar" else ()
    run = _held_tarot_debuff_boss_run(boss, "c_hanged_man", played=history)
    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True)
    )
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)
    if destruction:
        for key, rarity, cost in (("j_glass", 2, 6), ("j_caino", 4, 20)):
            extra = materialize_generated_shop_joker_for_acquisition(
                GeneratedShopJokerItem(key, rarity, cost, None, cost, True)
            )
            run.require_joker_order_state().acquire(extra, run.public.jokers)
            run.public.jokers.append(extra)
    queen = run.public.hand[0]
    assert (queen.rank, queen.suit) == identity and queen.debuffed
    queen.enhancement = "Glass"
    original_slot = next(i for i, c in enumerate(run.require_playing_card_order()) if c is queen)
    copy_index = len(run.public.hand)
    copied = append_playing_card_copy(run, queen)
    assert copied is not queen and copied == queen
    if boss == "The Pillar":
        predeal, created = run.pillar_debuff_snapshot
        run.pillar_debuff_snapshot = (predeal, (*created, copied.debuffed))

    before = serialize_headless_run_state(run)
    target = 0 if destroy_original else copy_index
    result = use_held_targeted_tarot_exact(run, 0, (target,))
    assert serialize_headless_run_state(run) == before
    restored = restore_headless_run_state(serialize_headless_run_state(result))
    assert restored.removed_original_cards == ((identity,) if destroy_original else ())
    assert restored.public.glass_cards_destroyed == 1
    assert restored.consumable_usage_counts == {"c_hanged_man": 1}
    assert restored.rng_snapshot() == run.rng_snapshot()
    order = restored.require_playing_card_order()
    assert len(order) == 52
    survivor = copy_index - 1 if destroy_original else 0
    card = restored.public.hand[survivor]
    assert card is order[-1 if destroy_original else original_slot]
    assert (card.rank, card.suit) == identity and card.debuffed and card.enhancement == "Glass"
    if boss == "The Pillar":
        expected = (predeal[:original_slot] + predeal[original_slot + 1:], (True,)) if destroy_original else (predeal, ())
        assert restored.pillar_debuff_snapshot == expected

    played = apply_supported_ordinary_play(restored, (survivor,))
    if destruction:
        assert [j.x_mult for j in restored.public.jokers[1:]] == [1.75, 1.0]
    assert played.public.score == (43 if destruction else 25)
    assert played.public.glass_cards_destroyed == 1
    assert played.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("active_pillar", [False, True])
@pytest.mark.parametrize("repeated", [False, True])
def test_env_r4_held_hierophant_clears_only_the_target_history_for_pillar(active_pillar, repeated):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.blind_start import start_supported_pillar
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.round_zones import repopulate_round_end_deck
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    target_identity = ("7", "Spades")
    retained_identity = ("2", "Hearts")
    for card in run.require_playing_card_order():
        card.played_this_ante = (card.rank, card.suit) in {target_identity, retained_identity}
        if repeated and (card.rank, card.suit) == target_identity:
            card.enhancement = "Bonus"

    def start_pillar(run):
        run.public.phase = "BLIND_SELECT"
        run.public.boss_name = "The Pillar"
        run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
        run.public.blind_score = 1600
        return start_supported_pillar(run)

    if active_pillar:
        run = start_pillar(run)
    else:
        run.public.phase = "DRAW_TO_HAND"
        run.public.blind.tag_key = None
        run = deal_supported_round_start(run)
    run = generate_forced_held_consumables(run, "c_heirophant")
    target = next(
        index for index, card in enumerate(run.public.hand)
        if (card.rank, card.suit) == target_identity
    )
    assert run.public.hand[target].played_this_ante
    assert run.public.hand[target].debuffed is active_pillar
    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    context = ConsumableContext(state=projected, cards=[projected.hand[target]])
    assert projected.consumables[0].can_use(context)
    projected.consumables[0].use(context)
    assert not projected.hand[target].played_this_ante and not projected.hand[target].debuffed

    converted = use_held_targeted_tarot_exact(run, 0, (target,))
    assert converted.public.hand[target].enhancement == "Bonus"
    assert converted.public.hand[target].played_this_ante_observed
    assert not converted.public.hand[target].played_this_ante
    assert converted.rng_snapshot() == run.rng_snapshot()
    if active_pillar:
        assert apply_supported_ordinary_play(converted, (target,)).public.score == 42
    else:
        converted = start_pillar(repopulate_round_end_deck(converted))

    assert {
        (card.rank, card.suit) for card in converted.require_playing_card_order() if card.debuffed
    } == {retained_identity}
    assert sum(converted.pillar_debuff_snapshot[0]) == 1


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("copy_target", [False, True])
def test_env_r4_plant_tower_rechecks_only_the_changed_card_and_masks_its_base(index, copy_target):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_tactical_observation
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = _held_tarot_debuff_boss_run("The Plant", "c_tower")
    run = generate_forced_held_consumables(run, "c_tower")
    original = run.public.hand[index]
    assert (original.rank, original.debuffed) == (("Q", True) if index == 0 else ("10", False))
    if copy_target:
        append_playing_card_copy(run, original)
        index = len(run.public.hand) - 1
    before = run.serialize()
    view = public_tactical_observation(run)
    expose_held_tarot_to_tactical_policy(run, view)
    tower = view.consumables[0]
    assert (index,) in tower.target_groups
    context = ConsumableContext(state=view, cards=[view.hand[index]])
    assert tower.can_use(context)
    tower.use(context)
    assert view.hand[index].is_stone and not view.hand[index].debuffed

    result = use_held_targeted_tarot_exact(run, 0, (index,))
    assert run.serialize() == before
    restored = HeadlessRunState.restore(result.serialize())
    assert restored.rng_snapshot() == run.rng_snapshot()
    for pos, card in enumerate(restored.public.hand):
        if pos == index:
            assert card.is_stone and not card.debuffed
            assert (card.rank, card.suit) == (original.rank, original.suit)
        else:
            assert card == run.public.hand[pos]
    public = public_tactical_observation(restored)
    stone = public.hand[index]
    assert stone.is_stone and (stone.rank, stone.suit) == ("?", "?")
    expose_held_tarot_to_tactical_policy(restored, public)
    assert (index,) in public.consumables[0].unscored_groups
    repeated = use_held_targeted_tarot_exact(restored, 0, (index,))
    assert repeated.consumable_usage_counts == {"c_tower": 2}
    assert not repeated.public.hand[index].debuffed
    assert apply_supported_ordinary_play(repeated, (index,)).public.score == 55


@pytest.mark.parametrize("center,rank,new_rank,debuffed,score", [
    ("c_strength", "10", "J", True, 5),
    ("c_death", "Q", "7", False, 12),
])
def test_env_r4_held_tarot_refreshes_face_debuffs_in_the_plant(center, rank, new_rank, debuffed, score):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.blind_start import start_supported_plant
    from games.balatro.env.consumable_use import (
        expose_held_tarot_to_tactical_policy,
        use_held_targeted_tarot_exact,
    )
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.boss_name = "The Plant"
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.blind_score = 1600
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = start_supported_plant(run)
    run = generate_forced_held_consumables(run, center)
    run = generate_forced_held_consumables(run, "c_tower")
    origin = next(card for card in run.public.hand if card.rank == rank)
    position = len(run.public.hand)
    append_playing_card_copy(run, origin)
    indices = (position,)
    if center == "c_death":
        donor = next(card for card in run.public.hand if card.rank == "7")
        append_playing_card_copy(run, donor)
        indices = (position, position + 1)
    origin_index = next(i for i, card in enumerate(run.public.hand) if card is origin)
    original_indices = (origin_index, position + 1) if center == "c_death" else (origin_index,)
    original_result = use_held_targeted_tarot_exact(run, 0, original_indices)
    original_changed = original_result.public.hand[origin_index]
    assert original_result.original_card_changes == (
        ((origin.rank, origin.suit), (original_changed.rank, original_changed.suit)),
    )
    assert (original_changed.rank, original_changed.debuffed) == (new_rank, debuffed)
    assert apply_supported_ordinary_play(original_result, (origin_index,)).public.score == score

    tower = use_held_targeted_tarot_exact(run, 1, (position,))
    assert tower.public.hand[position].is_stone and not tower.public.hand[position].debuffed
    assert apply_supported_ordinary_play(tower, (position,)).public.score == 55
    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    context = ConsumableContext(state=projected, cards=[projected.hand[index] for index in indices])
    assert projected.consumables[0].can_use(context)
    projected.consumables[0].use(context)
    assert (projected.hand[position].rank, projected.hand[position].debuffed) == (new_rank, debuffed)

    result = use_held_targeted_tarot_exact(run, 0, indices)
    assert (result.public.hand[position].rank, result.public.hand[position].debuffed) == (new_rank, debuffed)
    assert [card.debuffed for card in result.public.hand[:position]] == [
        card.debuffed for card in run.public.hand[:position]
    ]
    assert result.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(result, (position,)).public.score == score


@pytest.mark.parametrize("center,expected,score", [
    ("c_strength", ("8", "Spades", True, True), 5),
    ("c_sun", ("7", "Hearts", True, True), 5),
    ("c_death", ("2", "Hearts", False, False), 7),
])
def test_env_r4_held_tarot_base_change_preserves_exact_pillar_authority(center, expected, score):
    from games.balatro.env.blind_start import start_supported_pillar
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.boss_name = "The Pillar"
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.blind_score = 1600
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    for card in run.require_playing_card_order():
        card.played_this_ante = card.suit == "Spades"
    run = start_supported_pillar(run)
    run = generate_forced_held_consumables(run, center)
    sources = {card.rank: card for card in run.public.hand if card.rank in {"10", "2"}}
    sources["7"] = next(card for card in run.public.hand if card.debuffed)
    position = len(run.public.hand)
    if center == "c_death":
        source_ranks = ("10", "2", "7")
    else:
        source_ranks = ("7",)
    predeal, created = run.pillar_debuff_snapshot
    for rank in source_ranks:
        copy = append_playing_card_copy(run, sources[rank])
        created += (copy.debuffed,)
    run.pillar_debuff_snapshot = (predeal, created)

    indices = (position,)
    if center == "c_death":
        with pytest.raises(HeadlessTransitionError, match="authoritative unplayed target history"):
            use_held_targeted_tarot_exact(run, 0, (position, position + 2))
        indices = (position, position + 1)
    origin = sources["10"] if center == "c_death" else sources["7"]
    origin_index = next(i for i, card in enumerate(run.public.hand) if card is origin)
    original_indices = (origin_index, position + 1) if center == "c_death" else (origin_index,)
    original_result = use_held_targeted_tarot_exact(run, 0, original_indices)
    original_changed = original_result.public.hand[origin_index]
    assert (original_changed.rank, original_changed.suit, original_changed.played_this_ante, original_changed.debuffed) == expected
    assert original_result.original_card_changes == (((origin.rank, origin.suit), expected[:2]),)
    assert original_result.pillar_debuff_snapshot == run.pillar_debuff_snapshot
    assert apply_supported_ordinary_play(original_result, (origin_index,)).public.score == score
    result = use_held_targeted_tarot_exact(run, 0, indices)
    card = result.public.hand[position]
    assert (card.rank, card.suit, card.played_this_ante, card.debuffed) == expected
    assert result.pillar_debuff_snapshot == run.pillar_debuff_snapshot
    assert result.rng_snapshot() == run.rng_snapshot()
    assert [_card_signature(card) for card in result.public.hand[:position]] == [
        _card_signature(card) for card in run.public.hand[:position]
    ]
    assert apply_supported_ordinary_play(result, (position,)).public.score == score


def test_env_r4_held_hanged_man_removes_pillar_snapshot_entries_for_selected_copies():
    from games.balatro.env.blind_start import start_supported_pillar
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.dna_copy import append_playing_card_copy
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    run.public.ante = 2
    run.public.boss_name = "The Pillar"
    run.public.blind = Blind(BlindType.BOSS, 1600, reward=5)
    run.public.blind_score = 1600
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    for card in run.require_playing_card_order():
        card.played_this_ante = card.suit == "Spades"
    run = start_supported_pillar(run)
    run = generate_forced_held_consumables(run, "c_hanged_man")
    original_index = next(index for index, card in enumerate(run.public.hand) if card.debuffed)
    original = run.public.hand[original_index]
    unplayed = next(card for card in run.public.hand if not card.debuffed)
    first_copy = len(run.public.hand)
    append_playing_card_copy(run, original)
    append_playing_card_copy(run, unplayed)
    append_playing_card_copy(run, original)
    predeal, _ = run.pillar_debuff_snapshot
    run.pillar_debuff_snapshot = ((*predeal, True), (False, True))

    original_position = next(i for i, card in enumerate(run.require_playing_card_order()) if card is original)
    without_original = use_held_targeted_tarot_exact(run, 0, (original_index,))
    assert without_original.removed_original_cards == ((original.rank, original.suit),)
    assert without_original.pillar_debuff_snapshot == (
        (*predeal[:original_position], *predeal[original_position + 1:], True), (False, True),
    )
    assert without_original.public.hand[-1].debuffed
    assert apply_supported_ordinary_play(without_original, (len(without_original.public.hand) - 1,)).public.score == 5
    assert run.pillar_debuff_snapshot == ((*predeal, True), (False, True))
    assert len(run.public.consumables) == 1

    result = use_held_targeted_tarot_exact(run, 0, (first_copy, first_copy + 1))
    assert result.pillar_debuff_snapshot == (predeal, (True,))
    assert len(result.require_playing_card_order()) == 53
    assert result.public.hand[first_copy] is result.require_playing_card_order()[-1]
    assert result.public.hand[original_index] is not result.public.hand[first_copy]
    assert result.public.hand[original_index].debuffed and result.public.hand[first_copy].debuffed
    assert result.rng_snapshot() == run.rng_snapshot()
    assert apply_supported_ordinary_play(result, (first_copy,)).public.score == 5


def _active_hand_with_held_tarot(seed, center, retained):
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(seed)
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), center)
    if retained:
        run = generate_forced_held_consumables(run, retained)
    return run


@pytest.mark.parametrize("seed,center,retained,expected", [
    (2, "c_emperor", None, ["c_justice", "c_lovers"]),
    (2, "c_emperor", "c_justice", ["c_justice", "c_hermit"]),
    (24, "c_high_priestess", None, ["c_pluto", "c_uranus"]),
    (24, "c_high_priestess", "c_pluto", ["c_pluto", "c_mars"]),
])
def test_env_r4_tactical_generator_draws_only_after_commit(seed, center, retained, expected, monkeypatch):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env import consumable_use
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = _active_hand_with_held_tarot(seed, center, retained)
    snapshot = serialize_headless_run_state(run)
    original = consumable_use._apply_tarot_effect
    draws = []

    def record_effect(source, key, **kwargs):
        draws.append(key)
        return original(source, key, **kwargs)

    monkeypatch.setattr(consumable_use, "_apply_tarot_effect", record_effect)

    def decide(state):
        assert not draws
        held = state.consumables[0]
        assert held.get_target_cards(state) == [[]]
        context = ConsumableContext(state=state, target=held)
        assert held.can_use(context)
        assert not held.can_use(ConsumableContext(state=state, cards=[state.hand[0]]))
        with pytest.raises(HeadlessTransitionError, match="committed tactical action"):
            held.use(context)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=held))

    engine = SimpleNamespace(decide=decide)
    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    assert draws == [center]
    assert evidence.selected_hand_indices == ()
    assert [item.center_key for item in result.public.consumables] == expected
    assert result.public.last_tarot_planet == center
    assert result.consumable_usage_counts == {center: 1}
    assert result.consumable_usage_totals["tarot"] == 1
    assert all(result.generated_center_discovered(key) for key in expected)
    pools = result.public.consumable_generation_pools
    assert center in {record["key"] for record in pools["Tarot"]}
    assert not set(expected).intersection(record["key"] for pool in pools.values() for record in pool)
    assert result.rng_snapshot() != run.rng_snapshot()
    assert serialize_headless_run_state(run) == snapshot
    draws.clear()
    replay, _ = apply_planned_tactical_step_with_evidence(restore_headless_run_state(snapshot), engine)
    assert serialize_headless_run_state(replay) == serialize_headless_run_state(result)


@pytest.mark.parametrize("center", ["c_emperor", "c_high_priestess"])
@pytest.mark.parametrize("missing_pool", [False, True])
def test_env_r4_tactical_generator_rejects_missing_pool_or_card_targets(center, missing_pool):
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = _active_hand_with_held_tarot(2, center, None)
    run.public.consumable_generation_pool_observed = not missing_pool
    before = run.rng_snapshot()

    def decide(state):
        if missing_pool:
            assert isinstance(state.consumables[0], GeneratedShopConsumableItem)
        cards = [] if missing_pool else [state.hand[0]]
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=state.consumables[0], cards=cards))

    with pytest.raises(HeadlessTransitionError, match="generation pool|held targeted Tarot"):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert [item.center_key for item in run.public.consumables] == [center]
    assert not run.consumable_usage_counts
    assert run.rng_snapshot() == before


def _add_wheel_target(run, edition=None, price=2):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, edition, price, True),
    )
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)


@pytest.mark.parametrize("seed,edition,price,score", [
    (0, None, 2, 80),
    (2, "Holographic", 5, 225),
    (3, "Foil", 4, 325),
    (70, "Polychrome", 7, 112),
])
def test_env_r4_tactical_wheel_commits_before_edition_and_play(seed, edition, price, score):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    center = "c_wheel_of_fortune"
    run = _active_hand_with_held_tarot(seed, center, None)
    _add_wheel_target(run)

    def decide(state):
        wheel = state.consumables[0]
        assert state.jokers[0].edition is None
        assert wheel.get_target_cards(state) == [[]]
        context = ConsumableContext(state=state, target=wheel)
        assert wheel.can_use(context)
        with pytest.raises(HeadlessTransitionError, match="committed tactical action"):
            wheel.use(context)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=wheel))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.selected_hand_indices == ()
    assert not result.public.consumables and result.consumable_usage_counts == {center: 1}
    assert result.public.last_tarot_planet == center
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"wheel_of_fortune"}
    restored = restore_headless_run_state(serialize_headless_run_state(result))
    (owned,) = restored.public.jokers
    assert (owned.edition, owned.cost, owned.sell_cost) == (edition, price, price // 2)
    assert apply_supported_ordinary_play(restored, (0,)).public.score == score


@pytest.mark.parametrize("edited", [False, True])
def test_env_r4_tactical_wheel_requires_editionless_joker(edited):
    run = _active_hand_with_held_tarot(3, "c_wheel_of_fortune", None)
    if edited:
        _add_wheel_target(run, edition="Foil", price=4)
    _assert_random_tarot_blocked(run, "editionless Joker")


@pytest.mark.parametrize("center", ["c_emperor", "c_high_priestess"])
@pytest.mark.parametrize("ante", [None, False])
def test_env_r4_tactical_generator_needs_exact_ante(center, ante):
    run = _active_hand_with_held_tarot(2, center, None)
    run.public.ante = ante
    _assert_random_tarot_blocked(run, "exact integer Ante")


@pytest.mark.parametrize("center", ["c_emperor", "c_high_priestess", "c_wheel_of_fortune"])
@pytest.mark.parametrize("inflation", [None, False, -1])
def test_env_r4_tactical_random_tarot_needs_exact_inflation(center, inflation):
    run = _active_hand_with_held_tarot(0, center, None)
    if center == "c_wheel_of_fortune":
        _add_wheel_target(run)
    run.public.shop_inflation = inflation
    _assert_random_tarot_blocked(run, "pricing|price inputs")


def _assert_random_tarot_blocked(run, message):
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    def decide(state):
        assert isinstance(state.consumables[0], GeneratedShopConsumableItem)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=state.consumables[0]))

    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match=message):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert run.rng_snapshot() == before
    assert len(run.public.consumables) == 1 and not run.consumable_usage_counts


def _active_hand_with_fool(history):
    run = _active_hand_with_held_tarot(0, "c_fool", "c_hermit")
    run.public.last_tarot_planet = history
    return run


@pytest.mark.parametrize("history", ["c_empress", "c_saturn"])
def test_env_r4_tactical_fool_projects_exact_copy_from_full_inventory(history):
    from copy import deepcopy

    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = _active_hand_with_fool(history)
    snapshot = serialize_headless_run_state(run)

    def decide(state):
        held = state.consumables[0]
        assert held.name == "The Fool"
        assert held.get_target_cards(state) == [[]]
        assert not held.can_use(ConsumableContext(state=state, cards=[state.hand[0]]))
        projection = deepcopy(state)
        fool = projection.consumables[0]
        context = ConsumableContext(state=projection, target=fool)
        assert fool.can_use(context)
        fool.use(context)
        projection.remove_consumable(fool)
        retained, created = projection.consumables
        assert retained.name == "The Hermit"
        assert created.center_key == history
        assert projection.last_tarot_planet == "c_fool"
        assert not fool.can_use(context)
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=held))

    engine = SimpleNamespace(decide=decide)
    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    replay, _ = apply_planned_tactical_step_with_evidence(restore_headless_run_state(snapshot), engine)
    assert serialize_headless_run_state(replay) == serialize_headless_run_state(result)
    assert serialize_headless_run_state(run) == snapshot
    assert evidence.selected_hand_indices == ()
    assert [item.center_key for item in result.public.consumables] == ["c_hermit", history]
    assert result.public.last_tarot_planet == "c_fool"
    assert result.consumable_usage_counts == {"c_fool": 1}
    assert result.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("history", [None, "c_fool", "c_soul", "c_empress"])
def test_env_r4_tactical_fool_rejects_invalid_history_or_card_target(history):
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = _active_hand_with_fool(history)

    def decide(state):
        if history != "c_empress":
            assert isinstance(state.consumables[0], GeneratedShopConsumableItem)
        cards = [state.hand[0]] if history == "c_empress" else []
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=state.consumables[0], cards=cards))

    with pytest.raises(HeadlessTransitionError, match="The Fool|forced held consumable|held targeted Tarot"):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert [item.center_key for item in run.public.consumables] == ["c_fool", "c_hermit"]
    assert not run.consumable_usage_counts


@pytest.mark.parametrize("center,gain", [("c_hermit", 20), ("c_temperance", 1)])
def test_env_r4_held_economy_tarot_tactical_use_records_no_playing_card_targets(center, gain):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = pristine_red_white_reset(0)
    run.public.money = 30
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    if center == "c_temperance":
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True),
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    run = generate_forced_held_consumables(start_supported_nonboss_blind(run), center)

    def decide(state):
        held = state.consumables[0]
        assert held.get_target_cards(state) == [[]]
        assert held.can_use(ConsumableContext(state=state))
        return SimpleNamespace(action=BalatroAction(USE_CONSUMABLE, target=held))

    def invalid_decision(state):
        return SimpleNamespace(
            action=BalatroAction(USE_CONSUMABLE, target=state.consumables[0], cards=[state.hand[0]]),
        )

    with pytest.raises(HeadlessTransitionError, match="held targeted Tarot requires"):
        apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=invalid_decision))
    assert run.public.money == 30 and len(run.public.consumables) == 1
    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert result.public.money == 30 + gain
    assert result.public.hand == run.public.hand
    assert result.public.score == run.public.score
    assert result.public.hands_remaining == run.public.hands_remaining
    assert result.public.discards_remaining == run.public.discards_remaining
    assert result.rng_snapshot() == run.rng_snapshot()
    assert result.consumable_usage_counts == {center: 1}
    assert evidence.selected_hand_indices == ()
    assert evidence.action.target is evidence.before.consumables[0]
    assert evidence.after.money == 30 + gain and not evidence.after.consumables


@pytest.mark.parametrize("center,seed,baseline,score,slow_clock", [
    ("c_sun", 0, 52, 320, False), ("c_sun", 0, 52, 320, True),
    ("c_world", 0, 52, 336, False),
    ("c_star", 1, 28, 292, False), ("c_moon", 2, 56, 324, False),
])
def test_env_r4_production_planner_uses_suit_tarot_for_last_hand_flush(
    center, seed, baseline, score, slow_clock, monkeypatch,
):
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    if slow_clock:
        from itertools import count

        clock = count().__next__
        for module in ("blind_clear_planner", "hand_action_planner_core", "consumable_escape"):
            monkeypatch.setattr(f"games.balatro.live.{module}.perf_counter", clock)
    run = pristine_red_white_reset(seed)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    run.public.blind.requirement = 200
    run.public.hands_remaining = 1
    run.public.discards_remaining = 0
    run.public.shop_inflation_observed = True
    run.public.shop_discount_percent_observed = True
    held = generate_forced_held_consumables(run, center)
    control, decision = apply_planned_tactical_step_with_evidence(run, make_ppo_tactical_decision_engine())
    assert decision.action.name == PLAY_CARDS
    assert control.public.phase == "GAME_OVER" and control.public.score == baseline

    engine = make_ppo_tactical_decision_engine()
    converted, decision = apply_planned_tactical_step_with_evidence(held, engine)
    assert decision.action.name == USE_CONSUMABLE
    assert converted.consumable_usage_counts == {center: 1}
    assert converted.public.hands_remaining == 1 and not converted.public.consumables
    restored = restore_headless_run_state(serialize_headless_run_state(converted))
    cleared, play = apply_planned_tactical_step_with_evidence(restored, engine)
    assert play.action.name == PLAY_CARDS
    assert cleared.public.round_hand_play_counts["FLUSH"] == 1
    assert cleared.public.phase == "ROUND_EVAL" and cleared.public.score == score


def test_env_r4_production_tactical_policy_uses_held_lovers_to_enable_clear():
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run = deal_supported_round_start(run)
    run.public.blind.requirement = 200
    run.public.hands_remaining = 1
    run.public.discards_remaining = 0
    lovers = GeneratedShopConsumableItem("Tarot", "c_lovers", 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (lovers,))
    run.public.consumables.append(lovers)
    engine = make_ppo_tactical_decision_engine()

    converted, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    assert evidence.action.name == USE_CONSUMABLE
    assert converted.consumable_usage_counts == {"c_lovers": 1}
    assert run.public.consumables == [lovers]
    assert converted.public.hands_remaining == 1
    result, evidence = apply_planned_tactical_step_with_evidence(converted, engine)
    assert evidence.action.name == PLAY_CARDS
    assert result.public.phase == "ROUND_EVAL"


@pytest.mark.parametrize("center", ["c_chariot", "c_devil"])
def test_env_r4_held_enhancements_apply_to_the_following_round_settlement(center):
    from games.balatro.env.consumable_use import use_held_targeted_tarot_exact
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.shop_consumable_generation_state import suppress_visible_shop_consumables_from_generation_pool
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    run = pristine_red_white_reset(0)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.blind.requirement = 1
    run = deal_supported_round_start(run)
    item = GeneratedShopConsumableItem("Tarot", center, 3, 3)
    run = suppress_visible_shop_consumables_from_generation_pool(run, (item,))
    run.public.consumables.append(item)

    before = apply_supported_ordinary_play(run, (1,))
    transformed = use_held_targeted_tarot_exact(run, 0, (0,))
    after = apply_supported_ordinary_play(transformed, (1,))
    assert before.public.phase == after.public.phase == "ROUND_EVAL"
    if center == "c_chariot":
        assert after.public.score == int(before.public.score * 1.5)
    else:
        assert after.public.score == before.public.score
        ordinary_cash = cash_out_baseline_ordinary_blind(before).public.money
        enhanced_cash = cash_out_baseline_ordinary_blind(after).public.money
        assert enhanced_cash == ordinary_cash + 4  # $3 Gold brings $4 across the first $5 interest threshold.


def test_env_r4_tactical_evidence_reuses_single_production_decision_and_stable_indices():
    run = _dealt_run(seed="R4-EVIDENCE-DISCARD")
    engine = _CountingDecisionEngine(DISCARD_CARDS, (3, 1))
    before_hand = [_card_signature(card) for card in run.public.hand]

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)

    assert engine.calls == 1
    assert isinstance(evidence, PublicTacticalTransitionEvidence)
    assert evidence.selected_hand_indices == (1, 3)
    assert evidence.action.name == DISCARD_CARDS
    assert evidence.action.cards == [evidence.before.hand[1], evidence.before.hand[3]]
    assert [_card_signature(card) for card in evidence.before.hand] == before_hand
    assert evidence.before.discards_remaining == 3
    assert evidence.after.discards_remaining == 2
    assert evidence.after.phase == result.public.phase
    assert evidence.after is not result.public
    assert evidence.before is not run.public


def test_env_r4_tactical_evidence_masks_face_down_identity_through_discard():
    run = _dealt_run(seed="R4-EVIDENCE-MASK")
    hidden_rank = run.public.hand[0].rank
    hidden_suit = run.public.hand[0].suit
    run.public.hand[0].face_down = True
    engine = _CountingDecisionEngine(DISCARD_CARDS, (0,))

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)

    before_card = evidence.before.hand[0]
    action_card = evidence.action.cards[0]
    assert before_card.face_down is True
    assert before_card.rank == "?"
    assert before_card.suit == "?"
    assert before_card.live_id is None
    assert action_card is before_card
    assert action_card.rank == "?"
    assert action_card.suit == "?"
    # Vanilla CardArea:emplace leaves a back-facing card flipped in discard.
    retained = result.public.discard_pile[-1]
    assert retained.face_down
    assert (retained.rank, retained.suit) == (hidden_rank, hidden_suit)
    assert result.discard_pile[-1] is retained
    discarded = evidence.after.discard_pile[-1]
    assert discarded.face_down
    assert (discarded.rank, discarded.suit) == ("?", "?")
    assert discarded.live_id is None
    assert all(not card.face_down for card in result.public.hand)
    assert len(evidence.after.deck) == len(result.draw_pile) > 0
    assert all(card.rank == card.suit == "?" for card in evidence.after.deck)
    assert all(not card.facing_observed for card in evidence.after.owned_deck or ())


def test_env_r4_tactical_evidence_contains_no_private_run_or_rng_authority():
    run = _dealt_run(seed="R4-EVIDENCE-PRIVATE")
    engine = _CountingDecisionEngine(DISCARD_CARDS, (0, 2))

    _, evidence = apply_planned_tactical_step_with_evidence(run, engine)

    assert set(vars(evidence)) == {
        "before",
        "action",
        "selected_hand_indices",
        "after",
    }
    for name in (
        "draw_pile",
        "played_pile",
        "rng",
        "rng_state",
        "playing_card_order",
    ):
        assert not hasattr(evidence, name)


def test_env_r4_tactical_evidence_is_durable_after_result_card_mutation():
    run = _dealt_run(seed="R4-EVIDENCE-DURABLE")
    engine = _CountingDecisionEngine(DISCARD_CARDS, (0,))

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)
    recorded_rank = evidence.after.discard_pile[-1].rank
    recorded_suit = evidence.after.discard_pile[-1].suit

    result.public.discard_pile[-1].rank = "MUTATED"
    result.public.discard_pile[-1].suit = "MUTATED"

    assert evidence.after.discard_pile[-1].rank == recorded_rank
    assert evidence.after.discard_pile[-1].suit == recorded_suit


def test_env_r4_tactical_evidence_records_supported_play_transition():
    run = _dealt_run(seed="R4-EVIDENCE-PLAY", play=True)
    engine = _CountingDecisionEngine(PLAY_CARDS, (0,))

    result, evidence = apply_planned_tactical_step_with_evidence(run, engine)

    assert engine.calls == 1
    assert evidence.action.name == PLAY_CARDS
    assert evidence.selected_hand_indices == (0,)
    assert evidence.before.score == 0
    assert evidence.before.hands_remaining == 4
    assert evidence.after.score == result.public.score > 0
    assert evidence.after.hands_remaining == 3
    assert evidence.after.phase == "SELECTING_HAND"


@pytest.mark.parametrize("boss,center,suit", [
    ("The Club", "c_moon", "Clubs"), ("The Goad", "c_world", "Spades"),
    ("The Head", "c_sun", "Hearts"), ("The Window", "c_star", "Diamonds"),
])
@pytest.mark.parametrize("wild", [False, True])
def test_disabled_suit_boss_tarot_does_not_reapply_debuff(boss, center, suit, wild):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.env.boss_disable import disable_supported_boss
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_observation_state

    active = _held_tarot_debuff_boss_run(boss, "c_lovers" if wild else center)
    run = disable_supported_boss(active)
    target = next(i for i, card in enumerate(run.public.hand) if card.suit != suit)
    before = run.serialize()
    projected = public_observation_state(run.public)
    expose_held_tarot_to_tactical_policy(run, projected)
    context = ConsumableContext(state=projected, cards=[projected.hand[target]])
    assert projected.consumables[0].can_use(context)
    projected.consumables[0].use(context)
    after = use_held_targeted_tarot_exact(run, 0, (target,))
    for state in (after.public, projected):
        card = state.hand[target]
        assert (card.enhancement == "Wild" if wild else card.suit == suit)
        assert not card.debuffed
    assert not any(c.debuffed for c in after.require_playing_card_order())
    assert run.serialize() == before
