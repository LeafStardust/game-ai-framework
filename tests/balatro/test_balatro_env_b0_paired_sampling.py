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
