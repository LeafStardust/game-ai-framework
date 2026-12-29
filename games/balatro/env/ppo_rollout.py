"""Complete-episode PPO rollout collection through the public environment API."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy

from games.balatro.env.action_encoding import ActionMask, legal_action_mask
from games.balatro.env.environment import BalatroHeadlessEnvironment
from games.balatro.env.observation_encoding import (
    BLIND_TYPES,
    PUBLIC_OBSERVATION_SCHEMA,
    EncodedPublicObservation,
)
from games.balatro.env.ppo_contract import (
    PPOContractError,
    PPOPolicyOutput,
    PPORolloutEpisode,
    PPOTrainingRun,
    ppo_training_contract_for_run,
    require_current_rollout_contract,
    select_ppo_action,
)
from games.balatro.env.state import RunStatus


PPOPolicy = Callable[[EncodedPublicObservation, ActionMask], PPOPolicyOutput]

_BLIND_TYPE_INDEX = PUBLIC_OBSERVATION_SCHEMA.feature_names.index("state.blind.type")
_BOSS_BLIND_VALUE = BLIND_TYPES.index("BOSS") + 1


def count_ante_clears(episode: PPORolloutEpisode) -> int:
    """Count defeated Ante bosses, including wins and revisited Ante numbers."""
    return sum(
        decision.action.alias == "SELECT_BLIND"
        and before.observation is not None
        and before.observation.values[_BLIND_TYPE_INDEX] == _BOSS_BLIND_VALUE
        and (after.phase == "SHOP" or after.status is RunStatus.ANTE_8_WIN)
        for decision, before, after in zip(
            episode.decisions, episode.boundaries, episode.boundaries[1:]
        )
    )


def collect_complete_ppo_episode(
    environment: BalatroHeadlessEnvironment,
    training_run: PPOTrainingRun,
    *,
    episode_index: int,
    policy: PPOPolicy,
) -> PPORolloutEpisode:
    """Collect one reset-to-terminal episode without a fallback or truncation."""
    if not isinstance(environment, BalatroHeadlessEnvironment):
        raise TypeError("environment must be BalatroHeadlessEnvironment")
    if not isinstance(training_run, PPOTrainingRun):
        raise TypeError("training_run must be PPOTrainingRun")
    if not callable(policy):
        raise TypeError("policy must be callable")

    require_current_rollout_contract(training_run)
    environment.reset(seed=training_run.game_seed(episode_index))
    return _episode_from_initial_frame(environment, training_run, episode_index=episode_index, policy=policy)


def _episode_from_initial_frame(
    environment: BalatroHeadlessEnvironment,
    training_run: PPOTrainingRun,
    *,
    episode_index: int,
    policy: PPOPolicy,
) -> PPORolloutEpisode:
    """Follow a fresh or restored starting frame through the canonical rollout."""
    contract = ppo_training_contract_for_run(training_run)
    frame = environment.frame
    if frame.info.get("reward_contract") != contract.reward_contract:
        raise PPOContractError("PPO rollout reset reward contract mismatch")
    if frame.state.round_reset_discards_observed and frame.state.round_reset_discards != contract.initial_discards:
        raise PPOContractError("PPO rollout reset discard allowance mismatch")
    frames = [deepcopy(environment.frame)]
    decisions = []
    rewards = []

    for decision_index in range(contract.maximum_episode_actions):
        frame = environment.frame
        if frame.status.terminal:
            break
        observation = frame.encoded_observation()
        legal_actions = environment.legal_actions()
        mask = legal_action_mask(legal_actions)
        output = policy(observation, mask)
        if not isinstance(output, PPOPolicyOutput):
            raise PPOContractError("PPO policy must return PPOPolicyOutput")
        decision = select_ppo_action(
            training_run,
            episode_index=episode_index,
            decision_index=decision_index,
            observation=observation,
            legal_actions=legal_actions,
            policy_output=output,
        )
        _, reward, terminated, truncated, info = environment.step(decision.action)
        if info.get("reward_contract") != contract.reward_contract:
            raise PPOContractError("PPO rollout step reward contract mismatch")
        decisions.append(decision)
        rewards.append(reward)
        frames.append(deepcopy(environment.frame))
        if truncated:
            raise PPOContractError("truncated PPO rollouts are incomplete")
        if terminated:
            break
    else:
        raise PPOContractError("PPO rollout exceeded the frozen episode action cap")

    if not environment.frame.status.terminal:
        raise PPOContractError("PPO rollout did not reach a terminal boundary")
    return PPORolloutEpisode.completed(
        training_run,
        episode_index=episode_index,
        frames=frames,
        decisions=decisions,
        rewards=rewards,
    )
