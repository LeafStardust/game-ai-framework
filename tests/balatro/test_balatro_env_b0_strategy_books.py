from types import SimpleNamespace

import pytest

from games.balatro.actions import BalatroAction
from games.balatro.env import shop_items as items
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.strategy_books import BOOKS, Build, inspect_choice, track_builds
from games.balatro.shop_policy import BalatroShopPolicy


def state_with(*jokers):
    state = pristine_red_white_reset(0).public
    state.jokers = list(jokers)
    return state


def progress(state):
    return {p.key: p for p in track_builds(state)[0]}


@pytest.mark.parametrize("key,left,right", [
    ("photo_chad", items.PhotographJoker, items.HangingChadJoker),
    ("royal_replay", items.TribouletJoker, items.HangingChadJoker),
    ("royal_replay", items.TribouletJoker, items.SockAndBuskinJoker),
    ("baron_mime", items.BaronJoker, items.MimeJoker),
    ("hack_fibonacci", items.HackJoker, items.FibonacciJoker),
    ("midas_vampire", items.MidasMaskJoker, items.VampireJoker),
])
def test_books_require_both_roles_and_recompute_after_sale(key, left, right):
    state = state_with(left(), right())
    assert progress(state)[key].assembled
    state.jokers.pop()
    assert len(progress(state)[key].missing) == 1
    state.jokers.append(left())
    assert not progress(state)[key].assembled


def test_multiple_books_share_one_chad_without_using_blueprint_as_core():
    state = state_with(items.PhotographJoker(), items.TribouletJoker(), items.BlueprintJoker())
    plans, counts = track_builds(state, ("face_cards", "cash"))
    assert counts == dict(faces=12, royals=8, kings=4, shared_low_ranks=12, glass_faces=0, steel_kings=0)
    assert len(plans) == len({b.key for b in BOOKS}) == 5
    photo = next(p for p in plans if p.key == "photo_chad")
    assert photo.active_bonds == ("face_cards",)
    assert photo.missing == (("j_hanging_chad",),)
    assert photo.optional_missing == (("j_sock_and_buskin",),)
    state.jokers.append(items.HangingChadJoker())
    assert {k for k, p in progress(state).items() if p.assembled} == {"photo_chad", "royal_replay"}
    state.jokers[-1].debuffed = True
    assert progress(state)["photo_chad"].unavailable == ("j_hanging_chad",)
    assert not progress(state)["photo_chad"].assembled


def test_public_deck_evidence_ignores_draw_pile_and_unusable_cards():
    state = state_with(items.PhotographJoker(), items.HangingChadJoker())
    state.owned_deck = [c for c in state.owned_deck if c.rank == "K"]
    for c, enhancement in zip(state.owned_deck, ("Glass", "Steel", "Stone", None), strict=True):
        c.enhancement = enhancement
    state.owned_deck[-1].debuffed = True
    state.deck = [None] * 52
    _, counts = track_builds(state)
    assert counts["kings"] == counts["faces"] == 2
    assert counts["glass_faces"] == counts["steel_kings"] == 1
    state.owned_deck = []
    assert progress(state)["photo_chad"].blockers == ("no usable target",)
    state.owned_deck = None
    assert progress(state)["photo_chad"].blockers == ("deck unknown",)


def test_midas_order_cannot_be_inferred_from_amber_acorn():
    state = state_with(items.VampireJoker(), items.MidasMaskJoker())
    assert progress(state)["midas_vampire"].blockers == ("reorder required",)
    state.phase = "SELECTING_HAND"
    state.boss_name = "Amber Acorn"
    state.blind = SimpleNamespace(disabled=False)
    before = progress(state)["midas_vampire"]
    state.jokers.reverse()
    assert before == progress(state)["midas_vampire"]
    assert before.blockers == ("order hidden",)


@pytest.mark.parametrize("price,decision,expected", [(4, "BUY", True), (5, "BUY", False), (4, "HOLD", False)])
def test_experimental_preference_respects_identity_price_and_authority(monkeypatch, price, decision, expected):
    state = state_with(items.PhotographJoker(), items.TribouletJoker())
    state.phase = "SHOP"
    first, second = items.MimeJoker(), items.HangingChadJoker()
    first.price, second.price = 4, price
    state.shop_jokers = [first, second]
    actions = tuple(BalatroAction("BUY_JOKER", target=j) for j in state.shop_jokers)

    def recommend(self, state, target):
        return SimpleNamespace(decision=decision if target is second else "BUY",
                               build_transition=SimpleNamespace(action="ADD"),
                               shop_score=SimpleNamespace(total=2.0))
    monkeypatch.setattr(BalatroShopPolicy, "recommend_joker", recommend)
    control, log = inspect_choice(state, actions, actions[0])
    assert control is actions[0]
    assert log["offers"][1]["completes"] == ["photo_chad", "royal_replay"]
    trial, log = inspect_choice(state, actions, actions[0], prefer_completion=True)
    assert trial is actions[int(expected)]
    assert log["changed"] is expected
    assert len(state.jokers) == 2
    end = BalatroAction("END_SHOP")
    assert inspect_choice(state, (*actions, end), end, prefer_completion=True)[0] is end


def test_unknown_components_and_repeated_roles_fail_closed():
    for roles in [(("j_unknown",),), (("j_mime",), ("j_mime",))]:
        with pytest.raises(ValueError):
            Build("bad", "bad", roles, (), ("kings",), "kings", "invalid")


def test_real_shop_can_decline_a_visible_completion_without_hiding_it():
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider

    state = state_with(items.PhotographJoker())
    state.phase, state.shop_active, state.money = "SHOP", True, 15
    chad = items.HangingChadJoker()
    chad.price = 4
    state.shop_jokers = [chad]
    actions = [BalatroAction("BUY_JOKER", target=chad), BalatroAction("END_SHOP")]
    ordinary = _canonical_symbolic_decider(state, actions)
    selected, record = inspect_choice(state, actions, ordinary, prefer_completion=True)
    assert record["offers"][0]["completes"] == ["photo_chad"]
    assert selected is ordinary


def test_readable_trace_distinguishes_missing_optional_and_purchased():
    from dataclasses import asdict
    from games.balatro.env.strategy_book_evaluation import render_books

    state = state_with(items.PhotographJoker())
    state.phase, state.shop_active, state.money = "SHOP", True, 15
    chad = items.HangingChadJoker()
    chad.price = 4
    state.shop_jokers = [chad]
    buy = BalatroAction("BUY_JOKER", target=chad)
    _, decision = inspect_choice(state, [buy], buy)
    report = render_books({
        "books": [asdict(b) for b in BOOKS],
        "ordinary": {"episodes": [{"seed": "a", "furthest_ante_cleared": 0}],
                     "overall": {"average_furthest_ante_cleared": 0}},
        "decisions": [{"seed": "a", "ordinary": [decision]}],
    })
    assert "Missing Hanging Chad" in report and "Optional Sock and Buskin" in report
    assert "Blueprint or Brainstorm" in report and "Purchased" in report


@pytest.mark.parametrize("owned,offered,book", [
    (items.HangingChadJoker, items.PhotographJoker, "photo_chad"),
    (items.MimeJoker, items.BaronJoker, "baron_mime"),
])
def test_book_comparison_changes_an_approved_purchase_without_mocking_scores(owned, offered, book):
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider

    state = state_with(owned())
    state.phase, state.shop_active, state.money = "SHOP", True, 15
    state.shop_jokers = [items.FibonacciJoker(), offered()]
    for joker in state.shop_jokers:
        joker.price = 4
    actions = [BalatroAction("BUY_JOKER", target=item) for item in state.shop_jokers]
    actions.append(BalatroAction("END_SHOP"))
    ordinary = _canonical_symbolic_decider(state, actions)
    assert ordinary is actions[0]
    choice, record = inspect_choice(state, actions, ordinary, prefer_completion=True)
    assert choice is actions[1]
    assert record["offers"][1]["completes"] == [book]
    assert record["ordinary_slot"] == 0 and record["selected_slot"] == 1
    assert state.money == 15 and len(state.jokers) == 1


def test_outcomes_count_runs_once_and_separate_declined_offers_from_assembly():
    from games.balatro.env.strategy_book_evaluation import _book_outcomes

    books = [{"key": "pair", "required": [["left"], ["right"]]}]
    partial = {"ante": 1, "progress": {"pair": {"missing": [["left"]], "assembled": False}},
               "offers": [{"center": "left", "completes": ["pair"], "decision": "HOLD", "slot": 1}]}
    complete = {"progress": {"pair": {"missing": [], "assembled": True}}, "offers": []}
    buy = dict(partial, changed=True, selected_slot=1, offers=[
        dict(partial["offers"][0], decision="BUY", transition="ADD", score=5)])
    visits = [{"arm": [partial, partial]}, {"arm": [buy, complete, complete]}]
    episodes = [{"furthest_ante_cleared": n} for n in (2, 4)]
    stats = _book_outcomes(books, episodes, visits, "arm")
    assert stats["pair"] == dict(started=2, all_roles_seen=[], completion_offered=2, completion_approved=1,
                                 changed_buy=1, assembled=1, mean_depth_if_assembled=4)
    assert _book_outcomes(books, episodes[:1], visits[:1], "arm")["pair"]["mean_depth_if_assembled"] is None


def test_first_offers_distinguish_alternatives_and_keep_the_original_pass():
    from games.balatro.env.strategy_book_evaluation import _offer_history

    book = {"required": [["payoff"], ["support", "alternative"]]}
    first = {"ante": 1, "offers": [{"center": "alternative", "slot": 0}]}
    again = {"ante": 2, "offers": [{"center": "support", "slot": 0}], "selected_slot": 0}
    last = {"ante": 3, "offers": [{"center": "payoff", "slot": 1}], "selected_slot": 1}
    assert _offer_history(book, [first, again]) == []
    assert _offer_history(book, [first, again, last]) == [
        dict(center="alternative", ante=1, decision=1, bought=False),
        dict(center="payoff", ante=3, decision=3, bought=True),
    ]


def test_held_and_scored_kings_conflict_ends_when_one_plan_loses_its_payoff():
    state = state_with(items.TribouletJoker(), items.HangingChadJoker(),
                       items.BaronJoker(), items.MimeJoker())
    ordinary = BalatroAction("SELECT_BLIND")
    _, record = inspect_choice(state, [ordinary], ordinary)
    assert len(record["conflicts"]) == 1
    assert "cannot also be held" in record["conflicts"][0]
    state.jokers[2].debuffed = True
    _, blocked = inspect_choice(state, [ordinary], ordinary)
    assert not blocked["conflicts"] and blocked["progress"]["royal_replay"]["assembled"]
    state.jokers.pop(2)
    _, sold = inspect_choice(state, [ordinary], ordinary)
    assert not sold["conflicts"] and sold["progress"]["baron_mime"]["missing"] == (("j_baron",),)


def test_catalogue_covers_every_runtime_bond_and_reset_boundary():
    from pathlib import Path

    from games.balatro.bonds.evaluation import EVALUATORS, evaluate_bond_structure
    from games.balatro.bonds.realization import REALIZERS

    catalogue = Path(__file__).resolve().parents[2] / "docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md"
    rows = [line.split("|") for line in catalogue.read_text(encoding="utf-8").splitlines()
            if line.startswith("| `") and ("| R0 |" in line or "| Locked |" in line)]
    documented = {row[1].strip().strip("`"): row[3].strip() for row in rows}
    developments, composition = evaluate_bond_structure(pristine_red_white_reset(0).public)
    assert len(rows) == len(documented) == 46
    assert set(documented) == set(REALIZERS) == set(EVALUATORS)
    assert documented == {bond.bond_id: "Locked" if not bond.unlocked else bond.rank.name
                          for bond in developments}
    assert composition.bond_ids == ()


def test_baron_mime_reserves_one_legal_play_without_widening_or_changing_control():
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_books import prefer_held_kings

    state = state_with(items.ZanyJoker(), items.MimeJoker(), items.WalkieTalkieJoker(), items.BaronJoker())
    state.phase = "SELECTING_HAND"
    state.score, state.blind.requirement = 2511, 4000
    state.hands_remaining, state.discards_remaining = 1, 0
    cards = [("K", "Hearts"), ("K", "Diamonds"), ("J", "Clubs"), ("10", "Spades"),
             ("10", "Clubs"), ("9", "Spades"), ("6", "Clubs"), ("6", "Diamonds")]
    state.hand = [next(c for c in state.owned_deck if (c.rank, c.suit) == key) for key in cards]
    for card in state.hand:
        card.facing_observed = True
    planner = make_ppo_tactical_decision_engine().planner
    control = planner._candidate_actions(state, allow_discards=False)
    assert len(control) == 6
    assert max(planner.evaluator.project_play(state, a).hand_score for a in control) == 800
    planner = make_ppo_tactical_decision_engine().planner
    planner.root_play_preference = prefer_held_kings
    trial = planner._candidate_actions(state, allow_discards=False)
    assert len(trial) == 6
    assert [a.cards for a in trial[:-1]] == [a.cards for a in control[:-1]]
    assert [c.rank for c in trial[-1].cards] == ["10", "10", "6", "6"]
    assert planner.evaluator.project_play(state, trial[-1]).hand_score == 3645
    state.jokers[1].debuffed = True
    assert prefer_held_kings(state, trial) is None
    state.jokers[1].debuffed = False
    state.hand[0].facing_observed = False
    assert prefer_held_kings(state, trial) is None


def test_held_king_comparison_is_independent_of_shop_experiment(monkeypatch):
    from games.balatro.env import strategy_book_evaluation as reports

    calls = []

    def episode(seed, *, prefer_completion, held_kings=False):
        calls.append((seed, prefer_completion, held_kings))
        return SimpleNamespace(furthest_ante_cleared=2 + int(held_kings)), []

    monkeypatch.setattr(reports, "_book_episode", episode)
    monkeypatch.setattr(reports, "summarize", lambda rows: {"episodes": [vars(e) for e in rows]})
    report = reports.evaluate_books(["fixture"], held_kings=True)
    assert calls == [("fixture", False, False), ("fixture", False, True)]
    assert report["held_kings"]["baseline"] == "book-held-kings-v1"
    assert report["decisions"][0]["depth_delta"] == 1
    assert "completion" not in report and "changes" not in report["decisions"][0]
    with pytest.raises(ValueError, match="one intervention"):
        reports.evaluate_books(["fixture"], compare=True, held_kings=True)


def test_controlled_deal_uses_owned_order_and_resets_without_mutating_normal_deals():
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_book_evaluation import _controlled_environment

    centers = ("j_baron", "j_mime")
    env = _controlled_environment(make_ppo_tactical_decision_engine(), centers)
    for _ in range(2):
        env.reset(seed="1704")
        assert tuple(j.center for j in env.frame.state.jokers) == centers
        assert env.frame.state.money == pristine_red_white_reset("1704").public.money
        assert not pristine_red_white_reset("1704").public.jokers


def test_controlled_pairs_count_only_matched_blinds_and_keep_depth_separate():
    from games.balatro.env.strategy_book_evaluation import _paired_result, controlled_books

    def result(clear, name="The Water"):
        return dict(episode=dict(seed="s", furthest_ante_cleared=int(clear), blinds=[
            dict(ante=1, blind="BOSS", boss_name=name, cleared=clear)]), plays=[])

    win, loss = result(True), result(False)
    assert _paired_result(loss, win)["extra_clears"] == 1
    assert _paired_result(win, loss)["lost_clears"] == 1
    different = _paired_result(loss, result(True, "The Hook"))
    assert different["extra_clears"] == 0 and different["depth_delta"] == 1
    with pytest.raises(ValueError, match="unique"):
        controlled_books(["s", "s"])
    loss["episode"]["seed"] = "other"
    with pytest.raises(ValueError, match="different deal"):
        _paired_result(win, loss)


def test_pivot_reserves_compatible_faces_then_alternatives_and_respects_debuffs():
    from games.balatro.env.strategy_books import face_plan_uses, prefer_face_pivot

    state = state_with(items.BaronJoker(), items.MimeJoker(), items.PhotographJoker(), items.HangingChadJoker())
    king, queen, low = [next(c for c in state.owned_deck if c.rank == rank) for rank in ("K", "Q", "2")]
    state.hand = [king, queen, low]
    for c in state.hand:
        c.facing_observed = True
    spent, both, held = [BalatroAction("PLAY_CARDS", cards=[c]) for c in state.hand]
    assert face_plan_uses(state, spent) == ("photo_chad",)
    assert face_plan_uses(state, both) == ("baron_mime", "photo_chad")
    assert face_plan_uses(state, held) == ("baron_mime",)
    assert prefer_face_pivot(state, [spent, held, both]) is both
    assert prefer_face_pivot(state, [spent, held]) is held
    assert prefer_face_pivot(state, [held, spent]) is spent
    queen.debuffed = True
    assert face_plan_uses(state, both) == ("baron_mime",)
    state.jokers[3].debuffed = True
    assert prefer_face_pivot(state, [spent, held]) is held
    king.facing_observed = False
    assert prefer_face_pivot(state, [spent, held]) is None


def test_face_plan_ignores_non_scoring_face_and_neutral_turns_do_not_invent_switches():
    from games.balatro.env.strategy_book_evaluation import _switches
    from games.balatro.env.strategy_books import face_plan_uses

    state = state_with(items.PhotographJoker(), items.HangingChadJoker())
    state.hand = [next(c for c in state.owned_deck if c.rank == "Q")]
    state.hand.extend([c for c in state.owned_deck if c.rank == "2"][:2])
    for c in state.hand:
        c.facing_observed = True
    assert face_plan_uses(state, BalatroAction("PLAY_CARDS", cards=state.hand)) == ()
    targets = [("baron_mime",), (), ("baron_mime", "photo_chad"), ("baron_mime",), ("photo_chad",)]
    assert _switches([dict(targets=row) for row in targets]) == 1


def test_controlled_pivot_records_reference_switches_and_first_changed_play(monkeypatch):
    from games.balatro.env import strategy_book_evaluation as reports
    from games.balatro.env.strategy_books import prefer_face_pivot, prefer_held_kings

    calls = []

    def episode(seed, centers, preference):
        calls.append((centers, preference))
        pivot = preference is prefer_face_pivot
        return dict(episode=dict(seed=seed, blinds=[], furthest_ante_cleared=2),
                    plays=[{"cards": [1]}, {"cards": [2 if pivot else 1]}], switches=int(pivot))

    monkeypatch.setattr(reports, "_controlled_episode", episode)
    result = reports.controlled_books(["fixture"], pivot=True)
    assert calls[0][0] == calls[1][0] == ("j_baron", "j_mime", "j_photograph", "j_hanging_chad")
    assert [p for _, p in calls] == [prefer_held_kings, prefer_face_pivot]
    assert result["pairs"][0]["first_different_play"] == 2
    assert "| fixture | 2 | 2 | 2 | 0 | 1 |" in reports.render_controlled(result)


@pytest.mark.parametrize("left,right", [
    ("baron_mime", "hack_fibonacci"),
    ("baron_mime", "midas_vampire"),
    ("hack_fibonacci", "midas_vampire"),
])
def test_ordinary_profile_supports_both_core_sets_in_four_slots(left, right):
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_book_evaluation import _controlled_environment

    profile = pristine_red_white_reset(1712).public
    pool = {row["key"] for rows in profile.joker_generation_pools.values() for row in rows
            if row["unlocked"] and row["rarity"] in (1, 2, 3)}
    available = {book.key for book in BOOKS if all(pool.intersection(g) for g in book.required)}
    assert available == {"baron_mime", "hack_fibonacci", "midas_vampire"}
    centers = tuple(group[0] for book in BOOKS if book.key in (left, right) for group in book.required)
    assert len(centers) == 4 < profile.joker_slots
    env = _controlled_environment(make_ppo_tactical_decision_engine(), centers)
    env.reset(seed="1712")
    assert {p.key for p in track_builds(env.frame.state)[0] if p.assembled} == {left, right}


def test_preowned_chad_does_not_unlock_it_in_shop():
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_book_evaluation import _controlled_environment

    env = _controlled_environment(make_ppo_tactical_decision_engine(), ("j_photograph", "j_hanging_chad"))
    env.reset(seed="1707")
    assert progress(env.frame.state)["photo_chad"].assembled
    assert all(row["key"] != "j_hanging_chad" or not row["unlocked"]
               for pool in env.frame.state.joker_generation_pools.values() for row in pool)


@pytest.mark.parametrize("n", [1, 3, 4])
def test_replacement_draw_counts_projected_hand_slots(n):
    from copy import deepcopy
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine

    state = state_with(items.BaronJoker(), items.MimeJoker(), items.PhotographJoker(), items.HangingChadJoker())
    state.phase = "SELECTING_HAND"
    state.hands_remaining, state.discards_remaining = 2, 0
    state.blind.requirement = 7500
    state.hand = [next(c for c in state.owned_deck if c.rank == rank)
                  for rank in ("Q", "9", "7", "6", "5")]
    state.hand.extend([c for c in state.owned_deck if c.rank == "2"][:3])
    for card in state.hand:
        card.facing_observed = True
    state.deck = [c for c in state.owned_deck if c.rank in ("K", "A")]
    engine = make_ppo_tactical_decision_engine()
    engine.planner.projected_hand_slots = True
    planner = engine._adaptive_planner(engine._search_schedule(state)[0])
    cards = {1: state.hand[:1], 3: state.hand[-3:], 4: state.hand[-3:] + state.hand[:1]}[n]
    action = BalatroAction("PLAY_CARDS", cards=cards)
    calls = []
    distribution = planner.draw_outcomes.distribution

    def record(composition, draws):
        calls.append((composition.total_cards, draws))
        return distribution(composition, draws)

    planner.draw_outcomes.distribution = record
    planner._estimate_action(state, action, 2)
    assert calls == [(8, n)]
    assert len(state.hand) == len(state.deck) == 8
    projected = deepcopy(state.hand)
    retained = planner._retained_cards(state.hand, projected, cards)
    assert [id(c) for c in retained] == [id(c) for i, c in enumerate(projected)
                                         if all(state.hand[i] is not selected for selected in cards)]


def test_replacement_preserves_copied_duplicates_and_appended_cards():
    from copy import deepcopy
    from games.balatro.live.hand_action_planner import D1LiveBlindClearPlanner

    planner = D1LiveBlindClearPlanner(projected_hand_slots=True)
    first = state_with().owned_deck[0]
    second = deepcopy(first)
    projected = [deepcopy(first) for _ in range(3)]
    kept = planner._retained_cards([first, second], projected, [second])
    assert kept[0] is projected[0] and kept[1] is projected[2]
    with pytest.raises(ValueError, match="ambiguous"):
        planner._retained_cards([first, second], projected, [deepcopy(first)])
    with pytest.raises(ValueError, match="lost original"):
        planner._retained_cards([first, second], projected[:1], [first])
    first.live_id, second.live_id = 0, 1
    with pytest.raises(ValueError, match="reordered"):
        planner._retained_cards([first, second], [second, first], [first])


def test_adaptive_preference_and_redraw_are_separate_from_v1(monkeypatch):
    from games.balatro.env import strategy_book_evaluation as reports
    from games.balatro.env.strategy_books import prefer_face_pivot

    calls = []

    def episode(seed, centers, preference, *, redraw=False, adaptive=False):
        calls.append((preference, redraw, adaptive))
        return dict(episode=dict(seed=seed, blinds=[], furthest_ante_cleared=0), plays=[])

    monkeypatch.setattr(reports, "_controlled_episode", episode)
    assert reports.controlled_books(["a"], redraw=True)["mode"] == "controlled-redraw-v2"
    result = reports.controlled_books(["a"], adaptive=True)
    assert result["reference"] == "controlled-redraw-v2"
    assert result["mode"] == "controlled-adaptive-v3"
    assert calls == [(prefer_face_pivot, False, False), (prefer_face_pivot, True, False),
                     (prefer_face_pivot, True, False), (prefer_face_pivot, True, True)]
    with pytest.raises(ValueError, match="one intervention"):
        reports.controlled_books(["a"], pivot=True, adaptive=True)


def test_adaptive_planner_inherits_only_enabled_strategy_features():
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_books import prefer_face_pivot

    state = state_with(items.BaronJoker(), items.MimeJoker())
    state.phase = "SELECTING_HAND"
    state.hands_remaining, state.discards_remaining = 2, 0
    state.hand = state.owned_deck[:8]
    engine = make_ppo_tactical_decision_engine()
    config = engine._search_schedule(state)[0]
    engine.planner.root_play_preference = prefer_face_pivot
    frozen = engine._adaptive_planner(config)
    assert not frozen.projected_hand_slots and frozen.root_play_preference is None
    engine.planner.projected_hand_slots = True
    corrected = engine._adaptive_planner(config)
    assert corrected.projected_hand_slots and corrected.root_play_preference is None
    engine.adaptive_play_preference = prefer_face_pivot
    adaptive = engine._adaptive_planner(config)
    assert adaptive.projected_hand_slots and adaptive.root_play_preference is prefer_face_pivot


def test_copied_discard_hand_replaces_only_the_selected_slots(monkeypatch):
    from copy import deepcopy
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine

    state = state_with()
    state.phase = "SELECTING_HAND"
    state.hands_remaining, state.discards_remaining = 2, 1
    state.hand, state.deck = state.owned_deck[:8], state.owned_deck[8:11]
    state.blind.requirement = 7500
    engine = make_ppo_tactical_decision_engine()
    engine.planner.projected_hand_slots = True
    planner = engine._adaptive_planner(engine._search_schedule(state)[0])
    monkeypatch.setattr(planner.discard_joker_projector, "project", lambda s, cards: deepcopy(s))
    calls = []
    distribution = planner.draw_outcomes.distribution

    def record(composition, draws):
        calls.append(draws)
        return distribution(composition, draws)

    monkeypatch.setattr(planner.draw_outcomes, "distribution", record)
    planner._estimate_action(state, BalatroAction("DISCARD_CARDS", cards=state.hand[1:4]), 2)
    assert calls == [3]
    assert len(state.hand) == 8 and state.discards_remaining == 1


def test_natural_redraw_changes_only_hand_mapping(monkeypatch):
    from games.balatro.env import strategy_book_evaluation as reports

    calls = []

    def episode(seed, centers, preference, **options):
        calls.append((seed, centers, preference, options))
        return dict(episode=dict(seed=seed, blinds=[], furthest_ante_cleared=0), plays=[], switches=0)

    monkeypatch.setattr(reports, "_controlled_episode", episode)
    result = reports.controlled_books(["sample"], natural=True)
    assert calls == [("sample", (), None, {}), ("sample", (), None, {"redraw": True})]
    assert result["reference"] == reports.SYMBOLIC_HEADLESS_BASELINE_VERSION
    assert result["mode"] == "natural-redraw-v2"
    assert "ordinary acquisition" in reports.render_controlled(result)
    with pytest.raises(ValueError, match="one intervention"):
        reports.controlled_books(["sample"], natural=True, adaptive=True)
