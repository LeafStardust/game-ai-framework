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
    assert seen == list(range(1, 9)) and row.first_composition_ante == 1
    assert row.furthest_ante_cleared == row.antes_cleared == 8
    assert row.first_composition == ("held_retrigger", "steel")
    report = summarize((row, replace(row, seed="1", status="LOSS", antes_cleared=1, furthest_ante_cleared=1)))
    assert report["overall"]["average_antes_cleared"] == 4.5
    assert len(report["by_first_composition"]) == 1
    assert report["by_first_composition"][0]["runs"] == 2


@pytest.mark.parametrize("count,build,decision,total,reason", [
    (0, "ADD", "HOLD", 0, "candidate_count"),
    (2, "ADD", "HOLD", 0, "candidate_count"),
    (1, "HOLD", "HOLD", 0, "build"),
    (1, "ADD", "BUY", 1, "economics"),
    (1, "ADD", "HOLD", None, "economics"),
    (1, "ADD", "HOLD", 1, "economics"),
    (1, "ADD", "HOLD", 0.35, None),
])
def test_first_shop_requires_one_scored_hold(monkeypatch, count, build, decision, total, reason):
    from types import SimpleNamespace as NS
    from games.balatro.env.strategy_book_evaluation import _first_offer, _IneligibleShop
    from games.balatro.shop_policy import BalatroShopPolicy

    joker = NS(price=4)
    state = NS(shop_jokers=[NS(price=4), joker], money=7)
    buy = NS(name="BUY_JOKER", target=joker)
    advice = NS(build_transition=NS(action=build), decision=decision,
                shop_score=None if total is None else NS(total=total))
    monkeypatch.setattr(BalatroShopPolicy, "recommend_joker", lambda *_: advice)
    if reason:
        with pytest.raises(_IneligibleShop, match=reason):
            _first_offer(state, [buy] * count)
    else:
        actual, offer = _first_offer(state, [buy])
        assert actual is buy
        assert offer["slot"] == 1


@pytest.mark.parametrize("mode", ["paired", "changed", "lost", "excluded", "no_shop"])
def test_first_shop_only_changes_one_action(monkeypatch, mode):
    from types import SimpleNamespace as NS
    from games.balatro.env import strategy_book_evaluation as book, ppo_promotion_evaluation as promotion

    buy, end = NS(name="BUY_JOKER"), NS(name="END_SHOP")
    calls = []

    def offer(state, actions):
        if mode == "excluded" or (mode == "lost" and len(calls) == 2):
            raise book._IneligibleShop("build")
        return buy, {"slot": int(mode == "changed" and len(calls) == 2)}

    def execute(version, *, game_seed, policy_seed, symbolic_decider):
        calls.append(game_seed)
        if mode == "no_shop":
            return None
        shop = NS(phase="SHOP")
        choice = symbolic_decider(shop, (buy, end))
        assert choice is (end if len(calls) == 1 else buy)
        assert symbolic_decider(shop, (buy, end)) is end
        return book.StrategyEpisode(game_seed, "LOSS", len(calls), 5, (), None, (), 1, ())

    monkeypatch.setattr(book, "_first_offer", offer)
    monkeypatch.setattr(book, "execute_baseline_episode", execute)
    monkeypatch.setattr(book, "describe_episode", lambda row: row)
    monkeypatch.setattr(promotion, "_canonical_symbolic_decider", lambda *_: end)
    if mode in ("changed", "lost"):
        with pytest.raises(ValueError, match="during replay"):
            book.compare_first_shop("26")
        return
    result = book.compare_first_shop("26")
    if mode == "paired":
        assert calls == ["26", "26"]
        assert result["delta"] == 1 and result["depth_delta"] == 0
        report = book.summarize_pairs([result, {"seed": "27", "excluded": "build"}])
        assert report["average_furthest_ante_cleared"] == {"ordinary": 1, "purchase": 1}
        assert report["paired"] == 1 and report["screened"] == 2
        assert report["average_antes_cleared"] == {"ordinary": 1, "purchase": 2}
    else:
        assert calls == ["26"]
        assert result["excluded"] == ("no_shop" if mode == "no_shop" else "build")
        assert book.summarize_pairs([result])["average_antes_cleared"]["purchase"] is None


def test_active_strategy_tracks_pivots_loss_and_empty_build_without_recounting(monkeypatch):
    from types import SimpleNamespace
    from games.balatro.env import strategy_book_evaluation as book

    builds = iter([("pair",), ("steel", "held_retrigger"), (), ("pair",)])
    monkeypatch.setattr(book, "evaluate_bond_structure",
                        lambda state: ((), SimpleNamespace(bond_ids=next(builds))))
    frames = []
    actions = []
    for ante, blind in [(1, BlindType.SMALL), (1, BlindType.BIG), (1, BlindType.BOSS)]:
        frames.append(_frame("BLIND_SELECT", blind, ante))
        frames.append(_frame("SHOP", blind, 2 if blind is BlindType.BOSS else 1))
        actions.extend(["SELECT_BLIND", "END_SHOP"])
    frames.append(_frame("BLIND_SELECT", BlindType.BOSS, 2))
    frames.append(_frame("GAME_OVER", BlindType.BOSS, 2, RunStatus.LOSS))
    actions.append("SELECT_BLIND")
    row = describe_episode(_episode(frames, actions))
    assert row.first_composition == ("pair",)
    assert [b.bonds for b in row.blinds] == [
        ("pair",), ("held_retrigger", "steel"), (), ("pair",),
    ]
    assert [b.cleared for b in row.blinds] == [True, True, True, False]
    report = summarize((row,))
    assert report["overall"]["runs"] == report["overall"]["average_antes_cleared"] == 1
    groups = {g["bonds"]: g for g in report["by_active_composition"]}
    assert groups[()]["antes_cleared"] == 1
    assert groups[("pair",)] == dict(bonds=("pair",), blinds_attempted=2,
                                      blinds_cleared=1, bosses_attempted=1, antes_cleared=0)
    assert sum(g["antes_cleared"] for g in groups.values()) == row.antes_cleared


@pytest.mark.parametrize("clears,loss,depth", [
    ((), 1, 0), ((1, 2, 2, 3), 4, 3), ((1, 2, 3, 2), 3, 3),
])
def test_depth_uses_highest_defeated_boss_only(clears, loss, depth):
    frames, actions = [], []
    for ante in clears:
        frames.extend([_frame("BLIND_SELECT", BlindType.BOSS, ante),
                       _frame("SHOP", BlindType.BOSS, ante + 1)])
        actions.extend(["SELECT_BLIND", "END_SHOP"])
    frames.extend([_frame("BLIND_SELECT", BlindType.BOSS, loss),
                   _frame("GAME_OVER", BlindType.BOSS, loss, RunStatus.LOSS)])
    row = describe_episode(_episode(frames, actions + ["SELECT_BLIND"]))
    assert row.antes_cleared == len(clears)
    assert row.furthest_ante_cleared == depth
    report = summarize((row,))
    assert report["overall"]["average_furthest_ante_cleared"] == depth
    assert report["by_first_composition"][0]["average_furthest_ante_cleared"] == depth
