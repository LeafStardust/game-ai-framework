from types import SimpleNamespace

import pytest

from games.balatro.env.actions import EnvAction
from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA
from games.balatro.env.ppo_rollout import count_ante_clears
from games.balatro.env.state import RunStatus


@pytest.mark.parametrize(
    "alias, blind_type, phase, status, expected",
    [
        ("SELECT_BLIND", 3, "SHOP", RunStatus.RUNNING, 1),
        ("SELECT_BLIND", 3, "ROUND_EVAL", RunStatus.ANTE_8_WIN, 1),
        ("SELECT_BLIND", 3, "GAME_OVER", RunStatus.LOSS, 0),
        ("SELECT_BLIND", 2, "SHOP", RunStatus.RUNNING, 0),
        ("SKIP_BLIND", 3, "SHOP", RunStatus.RUNNING, 0),
    ],
)
def test_ante_clear_counts_completed_boss_actions(
    alias, blind_type, phase, status, expected,
):
    values = [0.0] * len(PUBLIC_OBSERVATION_SCHEMA.feature_names)
    values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index("state.blind.type")] = blind_type
    before = SimpleNamespace(observation=SimpleNamespace(values=values), ante=1)
    after = SimpleNamespace(phase=phase, status=status, ante=1)
    episode = SimpleNamespace(
        decisions=(SimpleNamespace(action=EnvAction.from_alias(alias)),),
        boundaries=(before, after),
    )

    assert count_ante_clears(episode) == expected
