from dataclasses import replace

import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.actions import EnvAction
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.ppo_promotion_evaluation import BaselineEpisodeEvidence
from games.balatro.env.state import EnvStateFrame, RunStatus, TurnOwner
from games.balatro.env.strategy_book_evaluation import describe_episode, summarize
from games.balatro.env.symbolic_baseline import SYMBOLIC_HEADLESS_BASELINE_VERSION


def _frame(phase, blind, ante, status=RunStatus.RUNNING):
    state = pristine_red_white_reset(0).public
    state.phase = phase
    state.ante = ante
    state.blind = Blind(blind, 300)
    if status.terminal:
        state.hands_remaining = 0
        state.score = 300 if status is RunStatus.ANTE_8_WIN else 200
    return EnvStateFrame(
        state, status, TurnOwner.TERMINAL if status.terminal else TurnOwner.AGENT,
        info={"game_seed": "0"},
    )


def _episode(frames, aliases):
    return BaselineEpisodeEvidence(
        SYMBOLIC_HEADLESS_BASELINE_VERSION, "0", None, frames[-1].status,
        len(aliases), tuple(frames), tuple(EnvAction.from_alias(alias) for alias in aliases),
    )


def test_strategy_counts_boss_clears_not_skips_or_peak_ante():
    frames = [
        _frame("BLIND_SELECT", BlindType.SMALL, 1),
        _frame("BLIND_SELECT", BlindType.BIG, 1),
        _frame("BLIND_SELECT", BlindType.BOSS, 1),
        _frame("SHOP", BlindType.BOSS, 2),
        _frame("BLIND_SELECT", BlindType.SMALL, 2),
        _frame("GAME_OVER", BlindType.SMALL, 2, RunStatus.LOSS),
    ]
    episode = _episode(frames, ["SKIP_BLIND", "SKIP_BLIND", "SELECT_BLIND", "END_SHOP", "SELECT_BLIND"])
    row = describe_episode(episode)
    assert row.antes_cleared == row.blinds_cleared == 1
    assert not row.first_composition and row.first_composition_ante is None
    with pytest.raises(ValueError, match="every action"):
        describe_episode(replace(episode, actions=()))
    with pytest.raises(ValueError, match="unique seeds"):
        summarize((row, row))


def test_strategy_counts_final_boss_and_groups_each_episode_once(monkeypatch):
    from types import SimpleNamespace
    from games.balatro.env import strategy_book_evaluation as book

    seen = []

    def evaluate(state):
        assert all(card is None for card in state.deck)
        seen.append(state.ante)
        return (), SimpleNamespace(bond_ids=("steel", "held_retrigger"))

    monkeypatch.setattr(book, "evaluate_bond_structure", evaluate)
    frames = []
    actions = []
    for ante in range(1, 9):
        frames.append(_frame("BLIND_SELECT", BlindType.BOSS, ante))
        actions.append("SELECT_BLIND")
        if ante < 8:
            frames.append(_frame("SHOP", BlindType.BOSS, ante + 1))
            actions.append("END_SHOP")
    frames.append(_frame("ROUND_EVAL", BlindType.BOSS, 8, RunStatus.ANTE_8_WIN))
    row = describe_episode(_episode(frames, actions))
    assert seen == [1] and row.first_composition_ante == 1
    assert row.antes_cleared == 8
    assert row.first_composition == ("held_retrigger", "steel")
    report = summarize((row, replace(row, seed="1", status="LOSS", antes_cleared=1)))
    assert report["overall"]["average_antes_cleared"] == 4.5
    assert len(report["by_first_composition"]) == 1
    assert report["by_first_composition"][0]["runs"] == 2
