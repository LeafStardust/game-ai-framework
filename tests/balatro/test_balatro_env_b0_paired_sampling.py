import pytest

from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
from games.balatro.live.draw_model import PublicDeckComposition
from games.balatro.live.draw_outcomes import PublicDrawOutcomeModel


def test_shared_draw_samples_are_nested_and_independent_of_physical_order():
    cards = pristine_red_white_reset(0).public.owned_deck
    forward = PublicDeckComposition.from_cards(cards)
    reverse = PublicDeckComposition.from_cards(list(reversed(cards)))
    for seed in range(8):
        model = PublicDrawOutcomeModel(exact_combination_limit=1, sample_count=1, seed=seed,
                                       shared_draw_order=True)
        small = model.distribution(forward, 4)
        large = model.distribution(reverse, 5)
        assert small == model.distribution(reverse, 4)
        assert not small.exact and not large.exact
        assert set(small.outcomes[0].cards) < set(large.outcomes[0].cards)


def test_shared_draws_preserve_exact_probabilities_and_card_multiplicity():
    a, b = pristine_red_white_reset(0).public.owned_deck[:2]
    deck = PublicDeckComposition.from_cards([a, a, b])
    model = PublicDrawOutcomeModel(shared_draw_order=True)
    dist = model.distribution(deck, 2)
    assert dist == PublicDrawOutcomeModel().distribution(deck, 2)
    assert dist.exact
    assert sorted(o.probability for o in dist.outcomes) == pytest.approx([1 / 3, 2 / 3])


def _two_hands():
    state = pristine_red_white_reset(0).public
    state.phase = "SELECTING_HAND"
    state.hands_remaining, state.discards_remaining = 2, 0
    state.score, state.blind.requirement = 140, 300
    faces = [("A", "Clubs"), ("A", "Diamonds"), ("K", "Spades"), ("Q", "Clubs"),
             ("7", "Diamonds"), ("5", "Hearts"), ("3", "Spades"), ("3", "Hearts")]
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == key) for key in faces]
    state.deck = [c for c in state.owned_deck if c not in state.hand]
    for card in state.hand:
        card.facing_observed = True
    return state


@pytest.mark.parametrize("paired,disagree", [(False, False), (True, False), (True, True)])
def test_confirmation_uses_original_candidates_and_separate_equal_samples(monkeypatch, paired, disagree):
    from dataclasses import replace

    state = _two_hands()
    engine = make_ppo_tactical_decision_engine()
    engine.planner.projected_hand_slots = True
    engine.paired_confirmation = paired
    # Inspect the engine handoff before the live policy applies pace rules.
    confirmations = []
    decide = engine.policy.decide

    def observe(state, plans, **kwargs):
        confirmations.append(kwargs.get("confirmed_clear_path"))
        return decide(state, plans, **kwargs)

    monkeypatch.setattr(engine.policy, "decide", observe)
    original = engine.rank_plans
    calls = []

    def rank(state, *, planner, **kwargs):
        plans = original(state, planner=planner, **kwargs)
        model = planner.draw_outcomes
        calls.append((model.seed, model.sample_count, [id(p.action) for p in plans]))
        scores = [0.95, 0.85, 0.5]
        if len(calls) > 1:
            scores = [0.8, 0.95, 0.5] if disagree else scores
            scores = [scores[calls[0][2].index(id(plan.action))] for plan in plans]
        return [replace(p, exact=False, value=replace(p.value, clear_probability=prob))
                for p, prob in zip(plans, scores, strict=True)]

    monkeypatch.setattr(engine, "rank_plans", rank)
    decision = engine.decide(state)
    assert len(calls) == 2
    assert calls[0][:2] == (0, 8)
    assert calls[1][:2] == (int(paired), 32)
    assert set(calls[1][2]) == set(calls[0][2] if paired else calls[0][2][:1])
    assert decision.search_attempts[-1].confirmation
    assert engine.paired_comparisons == int(paired)
    if disagree:
        assert confirmations == [None]
    else:
        assert id(confirmations[0].action) == calls[0][2][0]


def test_sampling_comparison_changes_only_confirmation(monkeypatch):
    from games.balatro.env import strategy_book_evaluation as reports

    calls = []

    def episode(seed, centers, preference, **options):
        calls.append((seed, centers, preference, options))
        return dict(episode=dict(seed=seed, blinds=[], furthest_ante_cleared=0), switches=0, plays=[])

    monkeypatch.setattr(reports, "_controlled_episode", episode)
    report = reports.controlled_books(["sample"], paired=True)
    assert report["mode"] == "natural-paired-v3"
    assert report["reference"] == "natural-redraw-v2"
    report["pairs"][0]["trial"]["paired_comparisons"] = 2
    assert "Completed 2 paired comparisons across 1 of 1 deals." in reports.render_controlled(report)
    assert calls == [("sample", (), None, {"redraw": True}),
                     ("sample", (), None, {"redraw": True, "paired": True})]
    with pytest.raises(ValueError, match="one intervention"):
        reports.controlled_books(["sample"], natural=True, paired=True)
    calls.clear()
    comparison = reports.controlled_books(["sample"], singles=True)
    assert comparison["reference"] == "natural-paired-v3"
    assert comparison["mode"] == "natural-final-singles-v4"
    assert calls == [("sample", (), None, {"redraw": True, "paired": True}),
                     ("sample", (), None, {"redraw": True, "paired": True, "singles": True})]

    calls.clear()
    comparison = reports.controlled_books(["sample"], recovery=True)
    assert comparison["reference"] == "natural-final-singles-v4"
    assert comparison["mode"] == "natural-draw-recovery-v5"
    assert calls[0][-1] == {"redraw": True, "paired": True, "singles": True, "trace_draws": True}
    assert calls[1][-1] == {**calls[0][-1], "recovery": True}
    calls.clear()
    comparison = reports.controlled_books(["sample"], cycles=True)
    assert comparison["reference"] == "natural-draw-recovery-v5"
    assert comparison["mode"] == "natural-cycle-width-v6"
    assert calls[0][-1]["recovery"]
    assert calls[1][-1] == {**calls[0][-1], "cycles": True}
    calls.clear()
    comparison = reports.controlled_books(["sample"], straight=True)
    assert comparison["reference"] == "natural-draw-recovery-v5"
    assert comparison["mode"] == "natural-straight-reserve-v1"
    assert calls[0][-1]["recovery"] and "cycles" not in calls[0][-1]
    assert calls[1][-1] == {**calls[0][-1], "straight": True}
    calls.clear()
    comparison = reports.controlled_books(["sample"], pair_flush=True)
    assert comparison["reference"] == "natural-draw-recovery-v5"
    assert comparison["mode"] == "natural-pair-flush-v1"
    assert calls[0][-1]["recovery"] and "straight" not in calls[0][-1]
    assert calls[1][-1] == {**calls[0][-1], "pair_flush": True}


def test_recovery_report_detects_discard_before_unchanged_play():
    from games.balatro.env import strategy_book_evaluation as reports

    discard = dict(ante=1, round=2, action="DISCARD_CARDS", cards=[1, 3])
    play = dict(ante=1, round=2, action="PLAY_CARDS", cards=[2])
    left = dict(episode=dict(seed="fixture", blinds=[], furthest_ante_cleared=0),
                plays=[play], switches=0, draw_actions=[discard, play])
    right = dict(left, draw_actions=[dict(discard, cards=[1, 2, 3]), play])
    pair = reports._paired_result(left, right)
    assert pair["first_different_play"] is None
    assert pair["first_different_draw_action"]["index"] == 1
    assert reports._paired_result(left, left)["first_different_draw_action"] is None
    ended = reports._paired_result(left, dict(left, draw_actions=[discard]))
    assert ended["first_different_draw_action"]["trial"] is None
    report = dict(reference="v4", mode="natural-draw-recovery-v5", starting_jokers=[],
                  pairs=[pair, ended], mean_depth=dict(ordinary=0, trial=0),
                  extra_clears=0, lost_clears=0)
    text = reports.render_controlled(report)
    assert "discard [2, 4] vs Ante 1 round 2 discard [2, 3, 4]" in text
    assert "play [3] vs episode ended" in text


def test_hook_removes_branch_specific_positions_before_replacement(monkeypatch):
    from itertools import combinations

    from games.balatro.actions import BalatroAction
    from games.balatro.blinds.blind import Blind, BlindType

    state = _two_hands()
    state.boss_name = "The Hook"
    state.blind = Blind(BlindType.BOSS, 10000)
    state.deck = state.deck[:5]
    planner = make_ppo_tactical_decision_engine().planner
    planner.projected_hand_slots = True
    action = BalatroAction("PLAY_CARDS", cards=[state.hand[i] for i in (1, 4, 7)])
    seen = []

    def observe(child, depth):
        assert len(child.hand) == 8 and not child.deck
        seen.append(tuple((c.rank, c.suit) for c in child.hand[:3]))
        return planner._zero_value(), True

    monkeypatch.setattr(planner, "_best_value", observe)
    planner._estimate_action(state, action, 2)
    expected = [tuple((state.hand[i].rank, state.hand[i].suit) for i in kept)
                for kept in combinations((0, 2, 3, 5, 6), 3)]
    assert sorted(seen) == sorted(expected)
    assert len(state.hand) == 8 and len(state.deck) == 5


def test_interrupted_confirmation_does_not_count_as_a_comparison(monkeypatch):
    from dataclasses import replace
    from games.balatro.live.blind_clear_planner import PlannerSearchBudgetExceeded

    state = _two_hands()
    engine = make_ppo_tactical_decision_engine()
    engine.paired_confirmation = True
    original = engine.rank_plans
    attempted = []

    def rank(state, *, planner, **kwargs):
        if kwargs.get("root_candidates"):
            attempted.append(True)
            raise PlannerSearchBudgetExceeded("test node budget")
        return [replace(p, exact=False, value=replace(p.value, clear_probability=0.9))
                for p in original(state, planner=planner)]

    monkeypatch.setattr(engine, "rank_plans", rank)
    decision = engine.decide(state)
    assert attempted and engine.paired_comparisons == 0
    assert not decision.sampled_clear_path_confirmed


def test_last_play_and_lookahead_can_both_find_a_low_diamond_clear():
    from games.balatro.env.shop_items import BullJoker, GreedyJoker

    state = _two_hands()
    state.hands_remaining = 1
    state.money, state.score, state.blind.requirement = 30, 0, 240
    state.jokers = [GreedyJoker(), BullJoker()]
    cards = [("A", "Spades"), ("10", "Spades"), ("10", "Clubs"), ("9", "Hearts"),
             ("8", "Hearts"), ("6", "Diamonds"), ("5", "Diamonds"), ("3", "Hearts")]
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == key) for key in cards]
    state.deck = [c for c in state.owned_deck if c not in state.hand]
    for card in state.hand:
        card.facing_observed = True
    engine = make_ppo_tactical_decision_engine()
    engine.planner.projected_hand_slots = True
    engine.paired_confirmation = True
    engine.planner.final_singles = True
    decision = engine.decide(state)
    assert len(decision.action.cards) == 1 and decision.action.cards[0].suit == "Diamonds"
    assert decision.selected_immediate_score >= 240
    forecast = engine._adaptive_planner(engine._search_schedule(state)[0])
    forecast.nodes_evaluated = 1
    candidates = forecast._candidate_actions(state, allow_discards=False, play_width=1)
    assert len(candidates) == 1 and forecast.evaluator.project_play(state, candidates[0]).clears_blind


def test_last_singles_respect_remaining_resources_and_boss_legality():
    from games.balatro.blinds.blind import BlindType

    state = _two_hands()
    planner = make_ppo_tactical_decision_engine().planner
    assert planner._include_final_singles(state, [], 1) == []
    planner.final_singles = True
    assert planner._include_final_singles(state, [], 1) == []
    state.hands_remaining, state.discards_remaining = 1, 1
    assert planner._include_final_singles(state, [], 1) == []
    state.discards_remaining = 0
    singles = planner._include_final_singles(state, [], 1)
    assert len(singles) == 8
    assert planner._include_final_singles(state, singles, 1) == singles
    state.blind.type = BlindType.BOSS
    state.boss_name = "The Psychic"
    # Short plays remain legal under The Psychic but score zero.
    short = planner._include_final_singles(state, [], 1)
    assert len(short) == 8
    assert all(planner.evaluator.project_play(state, a).hand_score == 0 for a in short)
    state.boss_name = "Cerulean Bell"
    state.hand[-1].forced_selection = True
    forced = planner._include_final_singles(state, [], 1)
    assert len(forced) == 1 and forced[0].cards[0] is state.hand[-1]


@pytest.mark.parametrize("discards,probability,progress,change", [
    (0, 0.3, 0.8, True),
    (0, 0.2, 0.8, False),
    (0, 0.4, 0.5, False),
    (1, 0.2, 0.8, True),
    (1, 0.1, 0.8, False),
])
def test_recovery_requires_public_draw_improvement(monkeypatch, discards, probability, progress, change):
    from dataclasses import replace
    from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS

    state = _two_hands()
    state.discards_remaining = discards
    engine = make_ppo_tactical_decision_engine()
    assert not engine.draw_recovery
    engine.planner.projected_hand_slots = True
    kind = DISCARD_CARDS if discards else PLAY_CARDS
    peers = [p for p in engine._rank_immediate_plans(state) if p.action.name == kind][:2]
    assert len(peers) == 2

    def rank(state, *, planner, root_candidates):
        assert planner.draw_outcomes._root.shared_draw_order
        assert planner.draw_outcomes.sample_count == 32
        assert root_candidates == tuple(p.action for p in peers)
        return [replace(p, value=replace(p.value, clear_probability=prob, expected_progress=score))
                for p, prob, score in [(peers[1], probability, progress), (peers[0], 0.2, 0.6)]]

    monkeypatch.setattr(engine, "rank_plans", rank)
    choice, attempt = engine._compare_recovery_draws(state, peers, engine._search_schedule(state))
    assert choice is peers[int(change)]
    assert not attempt.confirmation
    assert not attempt.budget_exceeded


@pytest.mark.parametrize("discards", [0, 1])
def test_safe_pace_owns_replacement_choice(monkeypatch, discards):
    from games.balatro.live.hand_action_policy import PACE_RECOVERY

    state = _two_hands()
    state.blind.requirement = 2000
    state.discards_remaining = discards
    engine = make_ppo_tactical_decision_engine()
    plans = engine._rank_immediate_plans(state)
    baseline = engine.policy.decide(state, plans)
    seen = []

    def compare(peers):
        assert peers[0] is baseline.selected_plan
        assert all(p.action.name == baseline.action.name for p in peers)
        if not discards:
            assert all(engine.policy.evaluator.project_play(state, p.action).expected_hand_score
                       == baseline.selected_immediate_score for p in peers)
        seen.append(peers[1])
        return peers[1], None

    decision = engine.policy.decide(state, plans, compare_draws=compare)
    assert decision.mode == PACE_RECOVERY
    assert decision.selected_plan is seen[0]
    assert decision.action is seen[0].action
    assert not decision.sampled_clear_path_confirmed
    assert not decision.clear_path_candidates


def test_cycle_width_keeps_the_pair_and_admits_missing_sizes_only():
    state = _two_hands()
    faces = [("A", "Diamonds"), ("J", "Spades"), ("J", "Diamonds"),
             ("10", "Diamonds"), ("9", "Diamonds"), ("4", "Clubs"), ("2", "Hearts")]
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == key) for key in faces]
    state.deck = [c for c in state.owned_deck if c not in state.hand]
    for c in state.hand:
        c.facing_observed = True
    state.blind.requirement = 500
    planner = make_ppo_tactical_decision_engine().planner
    assert not planner.recovery_cycles

    def choices():
        planner.reset_search_stats()
        return [tuple(state.hand.index(c) for c in action.cards)
                for action in planner._candidate_actions(state, allow_discards=True)]

    original = choices()
    assert (1, 2, 5, 6) not in original
    planner.recovery_cycles = True
    expanded = choices()
    assert expanded[:len(original)] == original
    assert expanded[len(original):] == [(1, 2, 5, 6), (1, 2, 4, 5, 6)]
    state.hands_remaining = 3
    assert choices() == original
    state.hands_remaining = 2
    state.discards_remaining = 1
    with_discards = choices()
    planner.recovery_cycles = False
    assert choices() == with_discards


def test_cycle_width_never_adds_masked_or_illegal_selections(monkeypatch):
    from games.balatro.live import hand_action_planner as planner_module

    state = _two_hands()
    planner = make_ppo_tactical_decision_engine().planner
    original = planner._candidate_actions(state, allow_discards=True)
    monkeypatch.setattr(planner_module, "boss_play_action_is_legal", lambda state, action: False)
    assert planner._include_recovery_cycles(state, original) == original
    monkeypatch.setattr(planner_module, "boss_play_action_is_legal", lambda state, action: True)
    state.deck[0].face_down = True
    state.deck[0].rank = "?"
    assert planner._include_recovery_cycles(state, original) is original


def test_budget_exhaustion_preserves_recovery_choice(monkeypatch):
    from games.balatro.live.blind_clear_planner import PlannerSearchBudgetExceeded

    state = _two_hands()
    engine = make_ppo_tactical_decision_engine()
    peers = engine._rank_immediate_plans(state)

    def interrupt(*args, **kwargs):
        raise PlannerSearchBudgetExceeded("interrupted")

    monkeypatch.setattr(engine, "rank_plans", interrupt)
    selected, attempt = engine._compare_recovery_draws(state, peers, engine._search_schedule(state))
    assert selected is peers[0]
    assert attempt.budget_exceeded and not attempt.confirmation


def _straight_hand(ranks):
    state = _two_hands()
    state.discards_remaining = 2
    suits = ("Hearts", "Spades", "Spades", "Clubs", "Diamonds", "Hearts", "Diamonds", "Diamonds")
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == (rank, suit))
                  for rank, suit in zip(ranks, suits)]
    state.deck = [c for c in state.owned_deck if c not in state.hand]
    for c in state.hand:
        c.facing_observed = True
    return state


@pytest.mark.parametrize("run,missing", [
    (["8", "7", "6", "5"], "9"),
    (["5", "4", "3", "2"], "A"),
    (["K", "Q", "J", "10"], "A"),
])
def test_open_straight_reserve_requires_both_public_ends(run, missing):
    state = _straight_hand(run + ["A", "7" if "7" not in run else "J"])
    planner = make_ppo_tactical_decision_engine().planner
    assert not planner.straight_reserve
    choices = planner._include_straight_reserve(state, [])
    assert len(choices) == 1 and choices[0].cards == state.hand[4:]
    assert planner._include_straight_reserve(state, choices) == choices
    state.deck.reverse()
    assert planner._include_straight_reserve(state, [])[0].cards == choices[0].cards
    state.deck = [c for c in state.deck if c.rank != missing]
    assert planner._include_straight_reserve(state, []) == []


def test_straight_reserve_is_legal_visible_and_scoped(monkeypatch):
    from games.balatro.live import hand_action_planner as module

    state = _straight_hand(["A", "K", "10", "8", "7", "6", "5", "2"])
    state.blind.requirement = 600
    planner = make_ppo_tactical_decision_engine().planner
    original = planner._candidate_actions(state, allow_discards=True)
    planner.straight_reserve = True
    expanded = planner._candidate_actions(state, allow_discards=True)
    assert len(expanded) == len(original) + 1
    assert [c.rank for c in expanded[-1].cards] == ["A", "K", "10", "2"]
    for count in (1, 3):
        state.discards_remaining = count
        assert planner._include_straight_reserve(state, []) == []
    state.discards_remaining = 2
    for rules in ({"shortcut": True}, {"straight_size": 4}):
        planner._active_hand_rules = rules
        assert planner._include_straight_reserve(state, []) == []
    planner._active_hand_rules = {}
    state.hand[3].enhancement = "Stone"
    assert planner._include_straight_reserve(state, []) == []
    state.hand[3].enhancement = None
    monkeypatch.setattr(module, "boss_play_action_is_legal", lambda *_: False)
    assert planner._include_straight_reserve(state, []) == []
    monkeypatch.setattr(module, "boss_play_action_is_legal", lambda *_: True)
    state.deck[0].face_down, state.deck[0].rank = True, "?"
    assert planner._include_straight_reserve(state, []) == []


def _pair_flush_hand():
    state = _two_hands()
    state.hands_remaining, state.discards_remaining = 3, 2
    state.score, state.blind.requirement = 264, 600
    faces = [("K", "Spades"), ("K", "Diamonds"), ("10", "Clubs"), ("9", "Spades"),
             ("8", "Spades"), ("8", "Diamonds"), ("7", "Hearts"), ("2", "Spades")]
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == key) for key in faces]
    state.deck = [c for c in state.owned_deck if c not in state.hand]
    for c in state.hand:
        c.facing_observed = True
    return state


def test_retaining_four_spades_admits_both_pairs_only_with_public_outs(monkeypatch):
    from games.balatro.live import hand_action_planner as module

    state = _pair_flush_hand()
    planner = make_ppo_tactical_decision_engine().planner
    assert not planner.pair_flush
    assert [[state.hand.index(c) for c in a.cards] for a in planner.pair_flush_discards(state)] == [
        [1, 2, 6], [2, 5, 6],
    ]
    state.discards_remaining = 1
    assert not planner.pair_flush_discards(state)
    state.discards_remaining = 2
    state.deck = [c for c in state.deck if c.suit != "Spades"]
    assert not planner.pair_flush_discards(state)
    state.deck[0].enhancement = "Wild"
    assert len(planner.pair_flush_discards(state)) == 2
    state.deck[0].debuffed = True
    assert not planner.pair_flush_discards(state)
    state.deck[0].debuffed = False
    state.hand[1].enhancement = "Stone"
    assert len(planner.pair_flush_discards(state)) == 1
    monkeypatch.setattr(module, "boss_play_action_is_legal", lambda *_: False)
    assert not planner.pair_flush_discards(state)


def test_pair_flush_compares_only_original_and_two_legal_pair_choices(monkeypatch):
    from dataclasses import replace

    state = _pair_flush_hand()
    engine = make_ppo_tactical_decision_engine()
    engine.planner.projected_hand_slots = True
    engine.planner.pair_flush = True
    plans = engine._rank_immediate_plans(state)
    choices = {tuple(state.hand.index(c) for c in p.action.cards): p
               for p in plans if p.action.name == "DISCARD_CARDS"}
    peers = [choices[k] for k in [(1,), (5,), (1, 2, 6), (2, 5, 6)]]

    def rank(state, *, planner, root_candidates):
        assert root_candidates == (peers[0].action, peers[2].action, peers[3].action)
        assert planner.draw_outcomes._root.shared_draw_order
        return [replace(p, value=replace(p.value, clear_probability=0, expected_progress=progress))
                for p, progress in [(peers[3], 0.8), (peers[2], 0.7), (peers[0], 0.6)]]

    monkeypatch.setattr(engine, "rank_plans", rank)
    choice, attempt = engine._compare_recovery_draws(state, peers, engine._search_schedule(state))
    assert choice is peers[3] and attempt.discard_width == 3
    engine.planner.pair_flush = False
    assert engine._compare_recovery_draws(state, peers, engine._search_schedule(state)) == (peers[0], None)
