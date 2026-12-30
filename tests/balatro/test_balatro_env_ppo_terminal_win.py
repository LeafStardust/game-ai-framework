import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_progression import BlindProgressionState
from games.balatro.env.boss_selection import BossSelectionState
from games.balatro.env.terminal_win import require_ante_8_win_boundary
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _win_boundary():
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "ROUND_EVAL"
    state.ante = 8
    state.blind = Blind(BlindType.BOSS, requirement=100_000, reward=8)
    state.boss_name = "Verdant Leaf"
    state.score = 100_000
    selection = BossSelectionState()
    selection.usage_counts["bl_final_leaf"] = 1
    return HeadlessRunState(
        public=state,
        seed="PPO-WIN",
        blind_progression_state=BlindProgressionState(
            small_status="Defeated",
            big_status="Defeated",
            boss_status="Current",
            blind_on_deck="Boss",
            blind_ante=8,
            boss_name="Verdant Leaf",
        ),
        boss_selection_state=selection,
    )


def test_env_ppo_terminal_win_accepts_exact_current_ante_8_showdown():
    require_ante_8_win_boundary(_win_boundary())


@pytest.mark.parametrize(
    "mutation, message",
    [
        (lambda run: setattr(run.public, "ante", 7), "showdown boundary"),
        (lambda run: setattr(run.public, "score", 99_999), "target to be met"),
        (
            lambda run: setattr(run.public.blind, "requirement", -1),
            "target to be met",
        ),
        (
            lambda run: setattr(run.blind_progression_state, "boss_status", "Defeated"),
            "showdown boundary",
        ),
        (
            lambda run: setattr(run.blind_progression_state, "boss_name", "Amber Acorn"),
            "showdown boundary",
        ),
    ],
)
def test_env_ppo_terminal_win_rejects_inexact_boundaries(mutation, message):
    run = _win_boundary()
    mutation(run)

    with pytest.raises(HeadlessTransitionError, match=message):
        require_ante_8_win_boundary(run)


def test_mr_bones_showdown_evidence_retains_actual_score_and_requires_a_save():
    from dataclasses import replace
    from types import SimpleNamespace

    from games.balatro.env.episode_backend import PPOHeadlessBackend
    from games.balatro.env.evaluation_diagnostics import (
        EvaluationDiagnosticsError, derive_terminal_episode_metrics,
    )
    from games.balatro.env.ppo_contract import PPORolloutBoundary
    from games.balatro.env.ppo_promotion import (
        FIXED_EVIDENCE_KIND, PPO_CANDIDATE_DIAGNOSTICS_SCHEMA,
        PPOCandidateEpisodeDiagnostics, PPOPromotionError,
    )
    from games.balatro.env.state import RunStatus

    backend = PPOHeadlessBackend(SimpleNamespace(decide=lambda state: None))
    initial = backend.reset(0)
    run = _win_boundary()
    run.public.blind_score = 100_000
    run.public.score = 25_000
    run.public.hands_remaining = 0
    with pytest.raises(HeadlessTransitionError):
        require_ante_8_win_boundary(run)
    run.saved_by_mr_bones = True
    terminal = backend._boundary_frame(run, 1)
    assert terminal.status is RunStatus.ANTE_8_WIN
    assert "saved_by_mr_bones" not in PPORolloutBoundary.from_frame(initial).as_dict()
    boundary = PPORolloutBoundary.from_frame(terminal)
    assert boundary.as_dict()["saved_by_mr_bones"] is True
    assert boundary.score == 25_000 and boundary.blind_requirement == 100_000
    metrics = derive_terminal_episode_metrics(
        status=terminal.status, action_count=1, frames=(initial, terminal),
    )
    assert metrics.ante_8_cleared and metrics.terminal_requirement_progress == 0.25
    diagnostics = PPOCandidateEpisodeDiagnostics(
        PPO_CANDIDATE_DIAGNOSTICS_SCHEMA, "a" * 64, FIXED_EVIDENCE_KIND, "b" * 64,
        0, "PPO-WIN", terminal.status, metrics, saved_by_mr_bones=True,
    )
    assert diagnostics.as_dict()["saved_by_mr_bones"] is True
    with pytest.raises(PPOPromotionError):
        replace(diagnostics, saved_by_mr_bones=False)
    with pytest.raises(EvaluationDiagnosticsError):
        derive_terminal_episode_metrics(
            status=terminal.status, action_count=1, frames=(initial, replace(terminal, info={})),
        )
