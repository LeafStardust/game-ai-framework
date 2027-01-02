"""Evaluate the strategy books on complete symbolic Red/White episodes, without training."""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
import json
from statistics import mean
import sys

from games.balatro.blinds.blind import BlindType
from games.balatro.bonds.evaluation import evaluate_bond_structure
from games.balatro.env.evaluation_diagnostics import derive_terminal_episode_metrics
from games.balatro.env.ppo_promotion_evaluation import BaselineEpisodeEvidence, execute_baseline_episode
from games.balatro.env.state import RunStatus
from games.balatro.env.symbolic_baseline import SYMBOLIC_HEADLESS_BASELINE_VERSION, _symbolic_policy_state


@dataclass(frozen=True)
class BlindStrategy:
    ante: int
    blind: str
    bonds: tuple[str, ...]
    cleared: bool
    boss_name: str | None = None


@dataclass(frozen=True)
class StrategyEpisode:
    seed: str
    status: str
    antes_cleared: int
    blinds_cleared: int
    first_composition: tuple[str, ...]
    first_composition_ante: int | None
    joker_purchases: tuple[str, ...]
    furthest_ante_cleared: int
    blinds: tuple[BlindStrategy, ...]


def describe_episode(episode: BaselineEpisodeEvidence) -> StrategyEpisode:
    """Attribute once, just before the first blind played with an eligible composition."""
    if episode.baseline_version != SYMBOLIC_HEADLESS_BASELINE_VERSION:
        raise ValueError("expected the current symbolic baseline")
    if len(episode.actions) != episode.action_count:
        raise ValueError("strategy evidence needs every action")
    derive_terminal_episode_metrics(
        frames=episode.frames, status=episode.status, action_count=episode.action_count,
    )
    composition = ()
    first_ante = None
    purchases = []
    trace = []
    blinds = antes = 0
    for before, action, after in zip(episode.frames[:-1], episode.actions, episode.frames[1:], strict=True):
        if action.alias == "BUY_JOKER":
            slot = action.payload()["slot"]
            purchases.append(before.state.shop_jokers[slot].center_key)
        if action.alias != "SELECT_BLIND":
            continue
        if before.state.phase != "BLIND_SELECT" or before.state.blind is None:
            raise ValueError("selection needs an observed blind")
        _, build = evaluate_bond_structure(_symbolic_policy_state(before))
        active = tuple(sorted(build.bond_ids))
        if active and not composition:
            composition = active
            first_ante = before.state.ante
        boss = before.state.blind.type is BlindType.BOSS
        trace.append(BlindStrategy(
            before.state.ante, before.state.blind.type.name, active,
            after.status is not RunStatus.LOSS, before.state.boss_name if boss else None,
        ))
        if after.status is RunStatus.LOSS:
            continue
        if after.status is RunStatus.ANTE_8_WIN:
            if not boss or before.state.ante != 8:
                raise ValueError("victory requires the final Boss")
        elif after.state.phase != "SHOP":
            raise ValueError("selected blind did not settle")
        blinds += 1
        antes += int(boss)
    # Ante vouchers can repeat a Boss number. A loss never sets depth.
    depth = max((b.ante for b in trace if b.cleared and b.blind == BlindType.BOSS.name), default=0)
    return StrategyEpisode(
        episode.game_seed, episode.status.value, antes, blinds, composition, first_ante, tuple(purchases), depth, tuple(trace),
    )


def summarize(episodes: tuple[StrategyEpisode, ...]) -> dict:
    if not episodes or len({e.seed for e in episodes}) != len(episodes):
        raise ValueError("provide at least one episode and unique seeds")
    groups = defaultdict(list)
    for episode in episodes:
        groups[episode.first_composition].append(episode)

    # Denominators here are blind attempts, not episodes. A build can
    # disappear or return, and an early loss never reaches that Ante's Boss.
    attempts = defaultdict(list)
    for episode in episodes:
        for blind in episode.blinds:
            attempts[blind.bonds].append(blind)

    def metrics(rows):
        return {
            "runs": len(rows),
            "average_antes_cleared": mean(row.antes_cleared for row in rows),
            "average_furthest_ante_cleared": mean(row.furthest_ante_cleared for row in rows),
            "average_blinds_cleared": mean(row.blinds_cleared for row in rows),
            "joker_purchases": sum(len(row.joker_purchases) for row in rows),
        }

    return {
        "baseline": SYMBOLIC_HEADLESS_BASELINE_VERSION,
        "overall": metrics(episodes),
        "by_first_composition": [
            {"bonds": bonds, **metrics(rows)} for bonds, rows in sorted(groups.items())
        ],
        "by_active_composition": [
            {
                "bonds": bonds,
                "blinds_attempted": len(rows),
                "blinds_cleared": sum(row.cleared for row in rows),
                "bosses_attempted": sum(row.blind == BlindType.BOSS.name for row in rows),
                "antes_cleared": sum(row.cleared and row.blind == BlindType.BOSS.name for row in rows),
            }
            for bonds, rows in sorted(attempts.items())
        ],
        "episodes": [asdict(row) for row in episodes],
    }


class _IneligibleShop(Exception):
    '''Stop screening before spending time on an unpaired episode.'''


def _first_offer(state, actions):
    from games.balatro.shop_policy import BalatroShopPolicy

    buys = [a for a in actions if a.name == "BUY_JOKER"]
    if len(buys) != 1:
        raise _IneligibleShop("candidate_count")
    action = buys[0]
    policy = BalatroShopPolicy()
    advice = policy.recommend_joker(state, action.target)
    if advice.build_transition.action != "ADD":
        raise _IneligibleShop("build")
    score = advice.shop_score
    if advice.decision != "HOLD" or score is None or not score.total <= policy.hold_bias:
        raise _IneligibleShop("economics")
    slot, = (i for i, joker in enumerate(state.shop_jokers) if joker is action.target)
    return action, dict(slot=slot, joker=type(action.target).__name__, price=action.target.price,
                        money=state.money, score=score.total, hold=policy.hold_bias)


def compare_first_shop(seed: str) -> dict:
    '''Screen without looking at outcomes. Intervene once on an identical public offer.'''
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider

    offer = None

    def run(replay):
        seen = False

        def decide(state, actions):
            nonlocal seen, offer
            if seen or state.phase != "SHOP":
                return _canonical_symbolic_decider(state, actions)
            seen = True
            action, observed = _first_offer(state, actions)
            ordinary = _canonical_symbolic_decider(state, actions)
            observed["ordinary_action"] = ordinary.name
            if replay:
                if observed != offer:
                    raise ValueError("first shop changed during replay")
                return action
            offer = observed
            return ordinary

        episode = execute_baseline_episode(
            SYMBOLIC_HEADLESS_BASELINE_VERSION, game_seed=seed, policy_seed=None,
            symbolic_decider=decide,
        )
        if not seen:
            raise _IneligibleShop("no_shop")
        return describe_episode(episode)

    try:
        ordinary = run(False)
    except _IneligibleShop as reason:
        return {"seed": seed, "excluded": str(reason)}
    try:
        purchase = run(True)
    except _IneligibleShop as exc:
        raise ValueError("first shop lost eligibility during replay") from exc
    return {"seed": seed, "offer": offer, "ordinary": asdict(ordinary),
            "purchase": asdict(purchase),
            "depth_delta": purchase.furthest_ante_cleared - ordinary.furthest_ante_cleared,
            "delta": purchase.antes_cleared - ordinary.antes_cleared}


def summarize_pairs(rows):
    pairs = [r for r in rows if "excluded" not in r]
    return {
        "baseline": SYMBOLIC_HEADLESS_BASELINE_VERSION,
        "screened": len(rows),
        "paired": len(pairs),
        "average_antes_cleared": {
            arm: mean(r[arm]["antes_cleared"] for r in pairs) if pairs else None
            for arm in ("ordinary", "purchase")
        },
        "average_furthest_ante_cleared": {
            arm: mean(r[arm]["furthest_ante_cleared"] for r in pairs) if pairs else None
            for arm in ("ordinary", "purchase")
        },
        "results": rows,
    }


def _controlled_environment(engine, centers):
    from games.balatro.env.environment import BalatroHeadlessEnvironment
    from games.balatro.env.episode_backend import PPOHeadlessBackend
    from games.balatro.env.shop_items import GeneratedShopJokerItem
    from games.balatro.env.transition import ShopTransitionEngine

    class ControlledBackend(PPOHeadlessBackend):
        def _initial_run(self, seed):
            run = super()._initial_run(seed)
            # Pre-owned fixtures do not expand the profile's shop unlocks.
            # The acquisition owner validates every center, rarity and base cost.
            fixtures = {row["key"]: (row["rarity"], row["cost"])
                        for rows in run.public.joker_generation_pools.values() for row in rows
                        if row["unlocked"] and not row["yes_pool_flag"] and not row["no_pool_flag"]}
            # The controlled face comparison explicitly grants this locked Joker.
            fixtures["j_hanging_chad"] = (1, 4)
            for key in centers:
                rarity, cost = fixtures[key]
                ShopTransitionEngine.acquire_generated_joker(
                    run, GeneratedShopJokerItem(key, rarity, cost, None, cost, False)
                )
            return run

    backend = ControlledBackend if centers else PPOHeadlessBackend
    return BalatroHeadlessEnvironment(backend(engine))


def _controlled_episode(seed, centers, preference, *, redraw=False, adaptive=False, paired=False,
                        singles=False, recovery=False, trace_draws=False, cycles=False, straight=False, pair_flush=False):
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine

    engine = make_ppo_tactical_decision_engine()
    engine.planner.root_play_preference = preference
    engine.planner.projected_hand_slots = redraw
    engine.paired_confirmation = paired
    engine.planner.final_singles = singles
    engine.draw_recovery = recovery
    engine.planner.recovery_cycles = cycles
    engine.planner.straight_reserve = straight
    engine.planner.pair_flush = pair_flush
    if adaptive:
        engine.adaptive_play_preference = preference
    from games.balatro.env.strategy_books import face_plan_uses

    plays = []
    draw_actions = []

    class RecordedEngine:
        def decide(self, state):
            decision = engine.decide(state)
            action = decision.action
            if action.name in ("PLAY_CARDS", "DISCARD_CARDS"):
                positions = {id(c): i for i, c in enumerate(state.hand)}
                if trace_draws:
                    draw_actions.append(dict(
                        ante=state.ante, round=state.round, action=action.name,
                        cards=[positions[id(c)] for c in action.cards],
                    ))
            if action.name == "PLAY_CARDS":
                plays.append(dict(ante=state.ante, round=state.round,
                                  targets=face_plan_uses(state, action),
                                  cards=[positions[id(c)] for c in action.cards],
                                  ranks=[c.rank if c.facing_observed else None for c in action.cards]))
            return decision

    evidence = execute_baseline_episode(
        SYMBOLIC_HEADLESS_BASELINE_VERSION, game_seed=seed, policy_seed=None,
        environment_factory=lambda _: _controlled_environment(RecordedEngine(), centers),
    )
    result = dict(episode=asdict(describe_episode(evidence)), plays=plays, switches=_switches(plays))
    if trace_draws:
        result["draw_actions"] = draw_actions
    if paired:
        result["paired_comparisons"] = engine.paired_comparisons
    return result


def _switches(plays):
    """Count changes between exclusive targets. Shared or neutral plays cast no vote."""
    single = [p["targets"][0] for p in plays if len(p["targets"]) == 1]
    return sum(a != b for a, b in zip(single, single[1:]))


def _paired_result(control, trial):
    left, right = control["episode"], trial["episode"]
    if left["seed"] != right["seed"]:
        raise ValueError("different deal seeds")
    # Compare common blind boundaries only. Subsequent depth is a separate outcome.
    extra = lost = 0
    for a, b in zip(left["blinds"], right["blinds"]):
        if (a["ante"], a["blind"], a["boss_name"]) != (b["ante"], b["blind"], b["boss_name"]):
            break
        extra += int(b["cleared"] and not a["cleared"])
        lost += int(a["cleared"] and not b["cleared"])
    from itertools import zip_longest

    first = next((i for i, (a, b) in enumerate(zip_longest(control["plays"], trial["plays"]), 1)
                  if a != b), None)
    if "draw_actions" in control or "draw_actions" in trial:
        # A changed discard can alter the next hand before any play diverges.
        draws = zip_longest(control["draw_actions"], trial["draw_actions"])
        first_draw = next((dict(index=i, ordinary=a, trial=b)
                           for i, (a, b) in enumerate(draws, 1) if a != b), None)
        detail = {"first_different_draw_action": first_draw}
    else:
        detail = {}
    return dict(seed=left["seed"], ordinary=control, trial=trial, extra_clears=extra, lost_clears=lost,
                **detail,
                first_different_play=first,
                depth_delta=right["furthest_ante_cleared"] - left["furthest_ante_cleared"])


def controlled_books(seeds, *, pivot=False, redraw=False, adaptive=False, natural=False,
                     paired=False, singles=False, recovery=False, cycles=False, straight=False, pair_flush=False):
    from games.balatro.env.strategy_books import prefer_face_pivot, prefer_held_kings

    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("controlled deals require unique seeds")
    if sum((pivot, redraw, adaptive, natural, paired, singles, recovery, cycles, straight, pair_flush)) > 1:
        raise ValueError("compare one intervention at a time")
    centers = ("j_baron", "j_mime")
    if pivot or redraw or adaptive:
        centers += ("j_photograph", "j_hanging_chad")
    reference, candidate = None, prefer_held_kings
    baseline, mode = SYMBOLIC_HEADLESS_BASELINE_VERSION, "controlled-held-kings-v1"
    control_options, trial_options = {}, {}
    if natural or paired or singles or recovery or cycles or straight or pair_flush:
        centers = ()
        candidate = None
        # Each experiment inherits all earlier changes and adds one switch.
        mode = baseline
        for requested, label, option in (
            (natural, "natural-redraw-v2", "redraw"),
            (paired, "natural-paired-v3", "paired"),
            (singles, "natural-final-singles-v4", "singles"),
            (recovery or straight or pair_flush, "natural-draw-recovery-v5", "recovery"),
            (cycles, "natural-cycle-width-v6", "cycles"),
        ):
            baseline, mode = mode, label
            control_options = trial_options.copy()
            trial_options[option] = True
            if requested:
                break
        if straight or pair_flush:
            baseline = mode
            mode = "natural-straight-reserve-v1" if straight else "natural-pair-flush-v1"
            control_options = trial_options.copy()
            trial_options["straight" if straight else "pair_flush"] = True
        if recovery or cycles or straight or pair_flush:
            control_options["trace_draws"] = trial_options["trace_draws"] = True
    elif pivot:
        reference, candidate = prefer_held_kings, prefer_face_pivot
        baseline, mode = "book-held-kings-v1", "controlled-face-pivot-v1"
    elif redraw or adaptive:
        reference = candidate = prefer_face_pivot
        baseline, mode = "controlled-face-pivot-v1", "controlled-redraw-v2"
        trial_options = {"redraw": True}
        if adaptive:
            baseline, mode = mode, "controlled-adaptive-v3"
            control_options = {"redraw": True}
            trial_options["adaptive"] = True
    pairs = []
    for seed in seeds:
        pairs.append(_paired_result(_controlled_episode(seed, centers, reference, **control_options),
                                    _controlled_episode(seed, centers, candidate, **trial_options)))
        print(f"{len(pairs)}/{len(seeds)} controlled seed {seed}", file=sys.stderr, flush=True)
    return dict(mode=mode, reference=baseline,
                starting_jokers=centers,
                extra_clears=sum(p["extra_clears"] for p in pairs),
                lost_clears=sum(p["lost_clears"] for p in pairs),
                mean_depth={a: mean(p[a]["episode"]["furthest_ante_cleared"] for p in pairs)
                            for a in ("ordinary", "trial")}, pairs=pairs)


def _describe_draw_action(action):
    if action is None:
        return "episode ended"
    verb = {"PLAY_CARDS": "play", "DISCARD_CARDS": "discard"}[action["action"]]
    slots = ", ".join(str(i + 1) for i in action["cards"])
    return f"Ante {action['ante']} round {action['round']} {verb} [{slots}]"


def render_controlled(report):
    """Summarize outcomes without attributing depth to a single play."""
    lines = [
        "# Controlled strategy comparison", "",
        f"Reference {report['reference']}. Trial {report['mode']}.",
        "Starting Jokers " + (", ".join(k[2:].replace("_", " ").title()
                                         for k in report["starting_jokers"]) or "none") + ".",
        ("Both sides start with these Jokers. This comparison excludes acquisition difficulty."
         if report["starting_jokers"] else "Both sides start empty and use ordinary acquisition."), "",
        "| Seed | Reference depth | Trial depth | First different play | Reference switches | Trial switches |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for pair in report["pairs"]:
        left, right = pair["ordinary"], pair["trial"]
        lines.append(f"| {pair['seed']} | {left['episode']['furthest_ante_cleared']} "
                     f"| {right['episode']['furthest_ante_cleared']} | {pair['first_different_play'] or '-'} "
                     f"| {left['switches']} | {right['switches']} |")
    if report["mode"] in {"natural-draw-recovery-v5", "natural-cycle-width-v6", "natural-straight-reserve-v1", "natural-pair-flush-v1"}:
        lines.extend(["", "First changed play or discard (one-based hand positions)", ""])
        for pair in report["pairs"]:
            changed = pair["first_different_draw_action"]
            if changed is None:
                lines.append(f"- {pair['seed']} unchanged")
                continue
            lines.append(f"- {pair['seed']} decision {changed['index']}, "
                         f"{_describe_draw_action(changed['ordinary'])} vs "
                         f"{_describe_draw_action(changed['trial'])}")
    if report["mode"] == "natural-paired-v3":
        counts = [pair["trial"]["paired_comparisons"] for pair in report["pairs"]]
        lines.append(f"\nCompleted {sum(counts)} paired comparisons across "
                     f"{sum(n > 0 for n in counts)} of {len(counts)} deals.")
    depths = report["mean_depth"]
    lines.extend(["", f"Mean deepest Ante cleared {depths['ordinary']:.3f} vs {depths['trial']:.3f}.",
                  f"Extra matched blind clears {report['extra_clears']}. Lost clears {report['lost_clears']}.",
                  "Switches count changes between held Kings and a scoring face first. "
                  "Shared and neutral plays do not count."])
    return "\n".join(lines)


def _held_king_environment(stream_index):
    from games.balatro.env.environment import BalatroHeadlessEnvironment
    from games.balatro.env.episode_backend import PPOHeadlessBackend
    from games.balatro.env.ppo_campaign import make_ppo_tactical_decision_engine
    from games.balatro.env.strategy_books import prefer_held_kings

    if stream_index != 0:
        raise ValueError("book comparison uses one stream")
    engine = make_ppo_tactical_decision_engine()
    engine.planner.root_play_preference = prefer_held_kings
    return BalatroHeadlessEnvironment(PPOHeadlessBackend(engine))


def _book_episode(seed, *, prefer_completion, held_kings=False):
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider
    from games.balatro.env.strategy_books import inspect_choice

    decisions = []

    def decide(state, actions):
        ordinary = _canonical_symbolic_decider(state, actions)
        if state.phase not in {"BLIND_SELECT", "SHOP"}:
            return ordinary
        chosen, record = inspect_choice(state, actions, ordinary, prefer_completion=prefer_completion)
        decisions.append(record)
        return chosen

    evidence = execute_baseline_episode(
        SYMBOLIC_HEADLESS_BASELINE_VERSION, game_seed=seed, policy_seed=None, symbolic_decider=decide,
        **({"environment_factory": _held_king_environment} if held_kings else {}),
    )
    return describe_episode(evidence), decisions


def _offer_history(book, log):
    """Retrospective first sightings only. Purchases could have changed later shops."""
    seen = {}
    for index, decision in enumerate(log, 1):
        for offer in decision["offers"]:
            for role, options in enumerate(book["required"]):
                if offer["center"] in options and role not in seen:
                    seen[role] = dict(center=offer["center"], ante=decision["ante"], decision=index,
                                      bought=decision.get("selected_slot") == offer["slot"])
    return list(seen.values()) if len(seen) == len(book["required"]) else []


def _book_outcomes(books, episodes, traces, arm):
    """Count each run once per milestone. Shared pieces can advance several plans."""
    from games.balatro.env.strategy_books import approved_completion

    outcomes = {}
    for book in books:
        key = book["key"]
        started, offered, approved, assembled, switched = [], [], [], [], []
        sightings = []
        for episode, trace in zip(episodes, traces, strict=True):
            log = trace[arm]
            depth = episode["furthest_ante_cleared"]
            history = _offer_history(book, log)
            if history:
                sightings.append(dict(seed=trace["seed"], first_offers=history))
            states = [d["progress"][key] for d in log]
            if any(len(p["missing"]) < len(book["required"]) for p in states):
                started.append(depth)
            if any(p["assembled"] for p in states):
                assembled.append(depth)
            finishes = [(d, o) for d in log for o in d["offers"] if key in o["completes"]]
            if finishes:
                offered.append(depth)
            if any(approved_completion(o) for _, o in finishes):
                approved.append(depth)
            if any(d.get("changed") and d["selected_slot"] == o["slot"] for d, o in finishes):
                switched.append(depth)
        outcomes[key] = dict(started=len(started), all_roles_seen=sightings,
                             completion_offered=len(offered),
                             completion_approved=len(approved), changed_buy=len(switched),
                             assembled=len(assembled), mean_depth_if_assembled=mean(assembled) if assembled else None)
    return outcomes


def evaluate_books(seeds, *, compare=False, held_kings=False):
    """Keep the control and the experimental decisions and outcomes separate."""
    from games.balatro.env.strategy_books import BOOKS

    if compare and held_kings:
        raise ValueError("compare one intervention at a time")
    experiment = "held_kings" if held_kings else "completion"
    controls, trials, traces = [], [], []
    for seed in seeds:
        control, log = _book_episode(seed, prefer_completion=False)
        controls.append(control)
        trace = {"seed": seed, "ordinary": log}
        if compare or held_kings:
            trial, decisions = _book_episode(seed, prefer_completion=compare, held_kings=held_kings)
            trials.append(trial)
            trace[experiment] = decisions
            if compare:
                trace["changes"] = sum(d.get("changed", False) for d in decisions)
            trace["depth_delta"] = trial.furthest_ante_cleared - control.furthest_ante_cleared
        traces.append(trace)
        print(f"{len(controls)}/{len(seeds)} seed {seed}", file=sys.stderr, flush=True)
    result = {"books": [asdict(book) for book in BOOKS], "ordinary": summarize(tuple(controls)),
              "decisions": traces}
    if compare or held_kings:
        trial_report = summarize(tuple(trials))
        trial_report["baseline"] = "book-held-kings-v1" if held_kings else "book-completion-v1"
        result[experiment] = trial_report
    arms = ("ordinary", experiment) if compare or held_kings else ("ordinary",)
    for arm in arms:
        rows = result[arm]
        rows["book_outcomes"] = _book_outcomes(result["books"], rows["episodes"], traces, arm)
    return result


def render_books(result):
    """Show changes, retaining every decision in the JSON report."""
    books = {b["key"]: b for b in result["books"]}

    def name(key):
        return key.removeprefix("j_").replace("_", " ").title().replace(" And ", " and ")

    def roles(groups):
        return ", ".join(" or ".join(map(name, group)) for group in groups) or "none"

    lines = ["# Strategy books", ""]
    for arm in ("ordinary", "completion", "held_kings"):
        if arm not in result:
            continue
        rows = result[arm]
        lines.append(f"## {arm.replace('_', ' ').title()} play")
        lines.append(f"Mean deepest Ante cleared {rows['overall']['average_furthest_ante_cleared']:.2f}")
        if "book_outcomes" in rows:
            lines.extend(["", "Runs per build. A run can appear in several rows. "
                          "Offers and approvals refer to the last missing piece.", "",
                          "| Build | Started | Offered | Approved | Changed buy | Assembled | Mean clear when assembled |",
                          "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
            for key, stats in rows["book_outcomes"].items():
                depth = stats["mean_depth_if_assembled"]
                label = "n/a" if depth is None else f"{depth:.2f}"
                lines.append(f"| {books[key]['name']} | {stats['started']} | {stats['completion_offered']} "
                             f"| {stats['completion_approved']} | {stats['changed_buy']} "
                             f"| {stats['assembled']} | {label} |")
            for key, stats in rows["book_outcomes"].items():
                for sighting in stats["all_roles_seen"]:
                    sequence = ", ".join(
                        f"{name(o['center'])} at Ante {o['ante']} (decision {o['decision']}, "
                        f"{'bought' if o['bought'] else 'passed'})" for o in sighting["first_offers"])
                    lines.append(f"\nSeed {sighting['seed']} saw all roles for {books[key]['name']}. "
                                 f"First offers only, with no guarantee both were attainable. {sequence}.")
        for episode, trace in zip(rows["episodes"], result["decisions"], strict=True):
            lines.append(f"\n### Seed {episode['seed']} / deepest clear {episode['furthest_ante_cleared']}")
            previous = {}
            conflicts = []
            for i, decision in enumerate(trace[arm], 1):
                updates = []
                for key, p in decision["progress"].items():
                    if previous.get(key) == p:
                        continue
                    book = books[key]
                    count = len(book["required"])
                    status = "assembled" if p["assembled"] else f"{count-len(p['missing'])}/{count} core"
                    owned = ", ".join(map(name, p["owned"])) or "none"
                    targets = p["target_cards"] if p["target_cards"] is not None else "unknown"
                    updates.append(f"- **{book['name']}** ({status}) - owned {owned}. "
                                   f"Missing {roles(p['missing'])}. Optional {roles(p['optional_missing'])}. "
                                   f"Usable {book['target'].replace('_', ' ')} {targets}.")
                    if previous.get(key, {}).get("assembled") and not p["assembled"]:
                        updates.append("  - No longer assembled.")
                    if p["blockers"]:
                        updates.append("  - Blocked by " + ", ".join(p["blockers"]))
                    if p["assembled"]:
                        updates.append("  - " + book["instruction"])
                if conflicts != decision.get("conflicts", []):
                    conflicts = decision["conflicts"]
                    updates.extend("- Trade-off. " + warning for warning in conflicts)
                previous = decision["progress"]
                for offer in decision["offers"]:
                    affected = offer["advances"] + offer["upgrades"]
                    if not affected:
                        continue
                    selected = decision.get("selected_slot") == offer["slot"]
                    plans = ", ".join(books[k]["name"] for k in affected)
                    updates.append(f"- {name(offer['center'])} at ${offer['price']} supports {plans}. "
                                   f"{'Purchased' if selected else 'Passed'}.")
                if updates:
                    lines.append(f"\n**Decision {i} / Ante {decision['ante']} / {decision['phase']}**")
                    lines.extend(updates)
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", default=[str(i) for i in range(8)])
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--books", action="store_true", help="Trace all predefined builds")
    modes.add_argument("--compare-pair-flush", action="store_true", help="Compare pair and flush draw retention")
    modes.add_argument("--compare-straight-reserve", action="store_true", help="Compare open-ended straight discards")
    modes.add_argument("--compare-cycle-width", action="store_true", help="Compare additional same-core play sizes")
    modes.add_argument("--compare-draw-recovery", action="store_true", help="Compare replacement draws during pace recovery")
    modes.add_argument("--compare-final-singles", action="store_true", help="Compare single-card last plays")
    modes.add_argument("--compare-sampling", action="store_true", help="Compare equal-budget confirmation on natural deals")
    modes.add_argument("--compare-redraw", action="store_true", help="Compare replacement draws from normal resets")
    modes.add_argument("--controlled-redraw", action="store_true", help="Compare copied-hand replacement draws")
    modes.add_argument("--controlled-adaptive", action="store_true", help="Compare adaptive face preference")
    modes.add_argument("--controlled-pivots", action="store_true", help="Compare held and played face plans")
    modes.add_argument("--controlled-books", action="store_true", help="Matched deals starting with Baron and Mime")
    modes.add_argument("--compare-held-kings", action="store_true", help="Reserve a Baron + Mime play candidate")
    modes.add_argument("--compare-books", action="store_true", help="Pair ordinary play with build completion")
    modes.add_argument("--compare-first-shop", action="store_true",
                        help="Pair eligible first-shop purchases with ordinary play")
    parser.add_argument("--markdown", action="store_true", help="Readable build progress instead of JSON")
    args = parser.parse_args(argv)
    controlled = (args.controlled_books or args.controlled_pivots or args.controlled_redraw
                  or args.controlled_adaptive or args.compare_redraw or args.compare_sampling or args.compare_final_singles
                  or args.compare_draw_recovery or args.compare_cycle_width or args.compare_straight_reserve
                  or args.compare_pair_flush)
    if args.markdown and not (args.books or args.compare_books or args.compare_held_kings
                              or controlled):
        parser.error("--markdown requires a book report")
    if len(set(args.seeds)) != len(args.seeds) or any(not s.strip() for s in args.seeds):
        parser.error("seeds must be unique and nonempty")
    if args.books or args.compare_books or args.compare_held_kings:
        report = evaluate_books(args.seeds, compare=args.compare_books, held_kings=args.compare_held_kings)
        print(render_books(report) if args.markdown else json.dumps(report, indent=2))
        return 0
    if controlled:
        report = controlled_books(args.seeds, pivot=args.controlled_pivots,
                                  redraw=args.controlled_redraw, adaptive=args.controlled_adaptive,
                                  natural=args.compare_redraw, paired=args.compare_sampling,
                                  singles=args.compare_final_singles, recovery=args.compare_draw_recovery,
                                  cycles=args.compare_cycle_width, straight=args.compare_straight_reserve,
                                  pair_flush=args.compare_pair_flush)
        print(render_controlled(report) if args.markdown else json.dumps(report, indent=2))
        return 0
    if args.compare_first_shop:
        pairs = []
        for seed in args.seeds:
            row = compare_first_shop(seed)
            pairs.append(row)
            print(f"{len(pairs)}/{len(args.seeds)} seed {seed} {row.get('excluded', 'paired')}",
                  file=sys.stderr, flush=True)
        print(json.dumps(summarize_pairs(pairs), indent=2))
        return 0
    rows = []
    for seed in args.seeds:
        evidence = execute_baseline_episode(
            SYMBOLIC_HEADLESS_BASELINE_VERSION, game_seed=seed, policy_seed=None,
        )
        row = describe_episode(evidence)
        rows.append(row)
        print(
            f"{len(rows)}/{len(args.seeds)} seed {seed} beat {row.antes_cleared} Bosses, deepest clear {row.furthest_ante_cleared}",
            file=sys.stderr, flush=True,
        )
    print(json.dumps(summarize(tuple(rows)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
