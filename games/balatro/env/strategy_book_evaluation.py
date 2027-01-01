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
class StrategyEpisode:
    seed: str
    status: str
    antes_cleared: int
    blinds_cleared: int
    first_composition: tuple[str, ...]
    first_composition_ante: int | None
    joker_purchases: tuple[str, ...]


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
    blinds = antes = 0
    for before, action, after in zip(episode.frames[:-1], episode.actions, episode.frames[1:], strict=True):
        if action.alias == "BUY_JOKER":
            slot = action.payload()["slot"]
            purchases.append(before.state.shop_jokers[slot].center_key)
        if action.alias != "SELECT_BLIND":
            continue
        if before.state.phase != "BLIND_SELECT" or before.state.blind is None:
            raise ValueError("selection needs an observed blind")
        if not composition:
            _, build = evaluate_bond_structure(_symbolic_policy_state(before))
            composition = tuple(sorted(build.bond_ids))
            if composition:
                first_ante = before.state.ante
        if after.status is RunStatus.LOSS:
            continue
        boss = before.state.blind.type is BlindType.BOSS
        if after.status is RunStatus.ANTE_8_WIN:
            if not boss or before.state.ante != 8:
                raise ValueError("victory requires the final Boss")
        elif after.state.phase != "SHOP":
            raise ValueError("selected blind did not settle")
        blinds += 1
        antes += int(boss)
    return StrategyEpisode(
        episode.game_seed, episode.status.value, antes, blinds, composition, first_ante, tuple(purchases),
    )


def summarize(episodes: tuple[StrategyEpisode, ...]) -> dict:
    if not episodes or len({e.seed for e in episodes}) != len(episodes):
        raise ValueError("provide at least one episode and unique seeds")
    groups = defaultdict(list)
    for episode in episodes:
        groups[episode.first_composition].append(episode)

    def metrics(rows):
        return {
            "runs": len(rows),
            "average_antes_cleared": mean(row.antes_cleared for row in rows),
            "average_blinds_cleared": mean(row.blinds_cleared for row in rows),
            "joker_purchases": sum(len(row.joker_purchases) for row in rows),
        }

    return {
        "baseline": SYMBOLIC_HEADLESS_BASELINE_VERSION,
        "overall": metrics(episodes),
        "by_first_composition": [
            {"bonds": bonds, **metrics(rows)} for bonds, rows in sorted(groups.items())
        ],
        "episodes": [asdict(row) for row in episodes],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", default=[str(i) for i in range(8)])
    args = parser.parse_args(argv)
    if len(set(args.seeds)) != len(args.seeds) or any(not s.strip() for s in args.seeds):
        parser.error("seeds must be unique and nonempty")
    rows = []
    for seed in args.seeds:
        evidence = execute_baseline_episode(
            SYMBOLIC_HEADLESS_BASELINE_VERSION, game_seed=seed, policy_seed=None,
        )
        row = describe_episode(evidence)
        rows.append(row)
        print(
            f"{len(rows)}/{len(args.seeds)} seed {seed} cleared {row.antes_cleared} Antes",
            file=sys.stderr, flush=True,
        )
    print(json.dumps(summarize(tuple(rows)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
