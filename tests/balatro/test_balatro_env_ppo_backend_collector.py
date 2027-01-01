from types import SimpleNamespace

import pytest

from games.balatro.actions import PLAY_CARDS, BalatroAction
from games.balatro.blinds.blind import BlindType
from games.balatro.env.action_encoding import action_index
from games.balatro.env.action_encoding import legal_action_mask
from games.balatro.env.actions import EnvAction
from games.balatro.env.environment import BalatroHeadlessEnvironment
from games.balatro.env.episode_backend import (
    PPO_HEADLESS_BACKEND_SCHEMA,
    PPOHeadlessBackend,
    pristine_red_white_reset,
    sparse_terminal_reward,
)
from games.balatro.env.ppo_contract import (
    PPO_POLICY_OUTPUT_SCHEMA,
    PPO_PROGRESS_REWARD_CONTRACT,
    PPO_PROGRESS_ROLLOUT_EPISODE_SCHEMA,
    PPO_PROGRESS_TRAINING_CONTRACT,
    PPO_REWARD_CONTRACT,
    PPO_TRAINING_CONTRACT,
    PPOContractError,
    PPOPolicyOutput,
    PPORolloutBoundary,
    PPOTrainingRun,
)
from games.balatro.env.ppo_rollout import collect_complete_ppo_episode
from games.balatro.env.state import RunStatus, TurnOwner
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.hand import PokerHand
from games.balatro.jokers.abstract_joker import AbstractJoker
from games.balatro.jokers.banner import BannerJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.bull import BullJoker
from games.balatro.jokers.clever_joker import CleverJoker
from games.balatro.jokers.crazy_joker import CrazyJoker
from games.balatro.jokers.crafty_joker import CraftyJoker
from games.balatro.jokers.devious_joker import DeviousJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.droll_joker import DrollJoker
from games.balatro.jokers.drunkard import DrunkardJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.golden_joker import GoldenJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.jolly_joker import JollyJoker
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.mad_joker import MadJoker
from games.balatro.jokers.mystic_summit import MysticSummitJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.sly_joker import SlyJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.walkie_talkie import WalkieTalkieJoker
from games.balatro.jokers.wily_joker import WilyJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.zany_joker import ZanyJoker
from games.balatro.scoring import BalatroScorer


class _OneCardTacticalPolicy:
    def decide(self, state):
        return SimpleNamespace(
            action=BalatroAction(PLAY_CARDS, cards=[state.hand[0]])
        )


class _InvalidTacticalPolicy:
    def decide(self, state):
        return SimpleNamespace(action=object())


class _FiveCardTacticalPolicy:
    def decide(self, state):
        return SimpleNamespace(
            action=BalatroAction(PLAY_CARDS, cards=list(state.hand[:5]))
        )


class _RecordingOneCardTacticalPolicy:
    def __init__(self):
        self.hands = []

    def decide(self, state):
        self.hands.append(
            tuple((card.face_down, card.rank, card.suit) for card in state.hand)
        )
        return SimpleNamespace(
            action=BalatroAction(PLAY_CARDS, cards=[state.hand[0]])
        )


def _environment(policy=None):
    return BalatroHeadlessEnvironment(
        PPOHeadlessBackend(policy or _OneCardTacticalPolicy())
    )


def _ppo_output():
    probabilities = [0.0] * PPO_TRAINING_CONTRACT.action_size
    probabilities[action_index(EnvAction.from_alias("SELECT_BLIND"))] = 1.0
    return PPOPolicyOutput(
        schema_version=PPO_POLICY_OUTPUT_SCHEMA,
        observation_version=PPO_TRAINING_CONTRACT.observation_version,
        action_version=PPO_TRAINING_CONTRACT.action_version,
        probabilities=tuple(probabilities),
        value_estimate=0.0,
    )


def test_env_ppo_backend_reset_is_exact_pristine_red_white_boundary():
    run = pristine_red_white_reset("BACKEND1")

    assert run.public.deck_name == "RED"
    assert run.public.stake_name == "WHITE"
    assert run.public.phase == "BLIND_SELECT"
    assert (run.public.ante, run.public.round, run.public.money) == (1, 0, 4)
    assert run.public.owned_deck == run.public.deck
    assert run.public.owned_deck is not run.public.deck
    assert run.blind_progression_state.small_status == "Select"
    assert run.blind_progression_state.blind_on_deck == "Small"
    assert run.public.blind.requirement == 300
    assert run.public.blind.reward == 3
    assert run.public.vouchers_observed is True
    assert run.public.vouchers == []
    assert run.public.shop_discount_percent_observed is True
    assert run.public.shop_discount_percent == 0
    assert all(
        card.played_this_ante_observed
        for card in run.require_playing_card_order()
    )
    assert not any(
        card.played_this_ante
        for card in run.require_playing_card_order()
    )
    assert run.public.joker_generation_pool_observed is True
    assert run.public.consumable_generation_pool_observed is True
    assert run.public.voucher_generation_pool_observed is True
    assert run.generated_center_discovered("j_joker") is True


@pytest.mark.parametrize("allowance", [3, 4])
def test_env_ppo_red_deck_fresh_reset_and_saved_allowances_survive_rounds(allowance):
    from games.balatro.env.blind_start import start_supported_nonboss_blind
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard
    from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError

    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    backend.reset(0)
    state = backend.run.public
    assert (state.round_reset_hands, state.round_reset_discards) == (4, 4)
    assert (state.hands_remaining, state.discards_remaining) == (4, 4)
    # Model the persistent field in a historical backend snapshot. The
    # current round's remaining resources have their own saved values.
    state.round_reset_discards = allowance
    state.discards_remaining = allowance
    saved = backend.serialize()
    restored = PPOHeadlessBackend(_OneCardTacticalPolicy())
    restored.restore(saved)
    assert restored.serialize() == saved
    run = start_supported_nonboss_blind(restored.run)
    assert (run.public.hands_remaining, run.public.discards_remaining) == (4, allowance)
    for used in range(1, allowance + 1):
        run = apply_supported_tactical_discard(run, (0,))
        run = HeadlessRunState.restore(run.serialize())
        assert (run.public.discards_used, run.public.discards_remaining) == (used, allowance - used)
        assert run.public.round_reset_discards == allowance
    with pytest.raises(HeadlessTransitionError, match="remaining discard"):
        apply_supported_tactical_discard(run, (0,))

    restored.run.public.hand_levels["HIGH_CARD"] = 1000
    restored.step(EnvAction.from_alias("SELECT_BLIND"))
    restored.step(EnvAction.from_alias("END_SHOP"))
    second = start_supported_nonboss_blind(restored.run)
    assert (second.public.hands_remaining, second.public.discards_remaining) == (4, allowance)
    restored.reset(0)
    assert restored.run.public.round_reset_discards == 4
    assert restored.run.public.discards_remaining == 4


def test_env_ppo_backend_composes_select_and_tactical_owners_to_exact_loss():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed="BACKEND2")

    assert environment.frame.status is RunStatus.RUNNING
    assert environment.frame.owner is TurnOwner.AGENT
    assert environment.frame.state.blind.tag_key == "tag_coupon"
    assert environment.frame.info["upcoming_big_tag"] == "tag_double"
    assert environment.legal_actions() == (
        EnvAction.from_alias("SKIP_BLIND"), EnvAction.from_alias("SELECT_BLIND"),
    )

    _, reward, terminated, truncated, info = environment.step(
        EnvAction.from_alias("SELECT_BLIND")
    )

    assert (reward, terminated, truncated) == (-1.0, True, False)
    assert environment.frame.status is RunStatus.LOSS
    assert environment.frame.owner is TurnOwner.TERMINAL
    assert environment.frame.state.phase == "GAME_OVER"
    assert environment.frame.state.hands_remaining == 0
    assert environment.frame.state.score < environment.frame.state.blind.requirement
    assert backend.run.blind_progression_state.small_status == "Current"
    assert info == {
        "backend_schema": PPO_HEADLESS_BACKEND_SCHEMA,
        "reward_contract": PPO_REWARD_CONTRACT,
        "game_seed": "BACKEND2",
        "tactical_actions": 4,
    }
    assert environment.legal_actions() == ()


def test_env_ppo_backend_replay_and_snapshot_restore_are_deterministic():
    first = _environment()
    second = _environment()
    for environment in (first, second):
        environment.reset(seed="REPLAY")
        environment.step(EnvAction.from_alias("SELECT_BLIND"))

    assert first.serialize() == second.serialize()
    restored = _environment()
    observation, info = restored.restore(first.serialize())
    assert observation.phase == "GAME_OVER"
    assert restored.frame.status is RunStatus.LOSS
    assert info["tactical_actions"] == 4


def test_env_ppo_backend_invalid_tactical_or_snapshot_state_fails_closed():
    invalid = _environment(_InvalidTacticalPolicy())
    invalid.reset(seed="INVALID")
    before = invalid.serialize()

    with pytest.raises(HeadlessTransitionError, match="did not return BalatroAction"):
        invalid.step(EnvAction.from_alias("SELECT_BLIND"))
    assert invalid.serialize() == before

    with pytest.raises(HeadlessTransitionError, match="schema mismatch"):
        invalid.restore({**before, "schema": "old"})


@pytest.mark.parametrize("buy", [False, True])
def test_round_voucher_is_reserved_once_until_boss_defeat(buy):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed="CLEAR")
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    initial = backend.run.rng_snapshot()["nodes"]["Voucher"]
    assert backend.run.round_voucher == ("v_directors_cut",)
    for index in range(4):
        env.step(EnvAction.from_alias("SELECT_BLIND"))
        run = backend.run
        expected = ("v_wasteful",) if index >= 2 else (
            () if buy and index == 1 else ("v_directors_cut",)
        )
        assert run.round_voucher == expected
        assert tuple(item.center_key for item in run.public.shop_vouchers) == expected
        node = run.rng_snapshot()["nodes"]["Voucher"]
        if index < 2:
            assert node == initial
        elif index == 2:
            assert node != initial
            after_boss = node
        else:
            assert node == after_boss
        if index == 0 and buy:
            env.step(EnvAction.from_alias("BUY_VOUCHER", {"slot": 0}))
            assert backend.run.round_voucher == ()
        restored = type(run).restore(backend.run.serialize())
        assert restored.round_voucher == backend.run.round_voucher
        assert restored.rng_snapshot() == backend.run.rng_snapshot()
        env.step(EnvAction.from_alias("END_SHOP"))


def test_env_ppo_backend_clear_cashout_exposes_exact_generated_first_shop():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed="CLEAR")
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    _, reward, terminated, truncated, _ = environment.step(
        EnvAction.from_alias("SELECT_BLIND")
    )

    assert (reward, terminated, truncated) == (0.0, False, False)
    assert environment.frame.status is RunStatus.RUNNING
    assert environment.frame.owner is TurnOwner.AGENT
    assert environment.frame.state.phase == "SHOP"
    observation = environment.frame.encoded_observation()
    assert observation.shape == (PPO_TRAINING_CONTRACT.observation_size,)
    assert len(backend.run.public.shop_jokers) + len(
        backend.run.public.shop_consumables
    ) == 2
    assert len(backend.run.public.shop_vouchers) == 1
    assert len(backend.run.public.shop_boosters) == 2
    assert tuple(
        item.center_key
        for items in (
            backend.run.public.shop_jokers,
            backend.run.public.shop_consumables,
            backend.run.public.shop_vouchers,
            backend.run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_droll",
        "c_tower",
        "v_directors_cut",
        "p_buffoon_normal_1",
        "p_celestial_normal_4",
    )
    assert all(
        item.discovered is False
        for items in (
            backend.run.public.shop_jokers,
            backend.run.public.shop_consumables,
            backend.run.public.shop_vouchers,
            backend.run.public.shop_boosters,
        )
        for item in items
    )

    actions = environment.legal_actions()
    assert EnvAction.from_alias("END_SHOP") in actions
    assert EnvAction.from_alias("REROLL_SHOP") in actions
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) in actions
    assert EnvAction.from_alias("OPEN_PACK", {"slot": 0}) in actions
    assert EnvAction.from_alias("BUY_VOUCHER", {"slot": 0}) in actions
    assert legal_action_mask(actions).values[action_index(EnvAction.from_alias("END_SHOP"))]

    snapshot = environment.serialize()
    restored = _environment()
    restored.restore(snapshot)
    assert restored.frame.encoded_observation().values == observation.values
    assert restored.serialize() == snapshot
    assert restored.legal_actions() == actions


def test_env_ppo_backend_acquires_generated_droll_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed="CLEAR")
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money

    assert (
        backend.run.public.shop_jokers[0].center_key,
        backend.run.public.shop_jokers[0].base_cost,
        backend.run.public.shop_jokers[0].price,
        backend.run.public.shop_jokers[0].discovered,
    ) == ("j_droll", 4, 4, False)
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is DrollJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_droll") is True
    assert "j_droll" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_odd_todd_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=91)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_gros_michel", 5, 5, False),
        ("j_odd_todd", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is OddToddJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_odd_todd") is True
    assert "j_odd_todd" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_even_steven_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=40)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_gros_michel", 5, 5, False),
        ("j_even_steven", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is EvenStevenJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_even_steven") is True
    assert "j_even_steven" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_devious_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=44)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_rocket", 6, 6, False),
        ("j_devious", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is DeviousJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_devious") is True
    assert "j_devious" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_gluttonous_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=9)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_gluttenous_joker", 5, 5, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is GluttonousJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_gluttenous_joker") is True
    assert "j_gluttenous_joker" in (
        backend.run.tag_profile_state.discovered_center_keys
    )
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_scholar_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=27)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_droll", 4, 4, False),
        ("j_scholar", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is ScholarJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_scholar") is True
    assert "j_scholar" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_blue_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=28)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_clever", 4, 4, False),
        ("j_blue_joker", 5, 5, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is BlueJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_blue_joker") is True
    assert "j_blue_joker" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_jolly_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=23)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_jolly", 3, 3, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)

    assert backend.run.public.money == before_money - 3
    assert type(backend.run.public.jokers[0]) is JollyJoker
    assert backend.run.public.jokers[0].sell_cost == 1
    assert backend.run.generated_center_discovered("j_jolly") is True
    assert "j_jolly" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_sly_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=29)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_madness", 7, 7, False),
        ("j_sly", 3, 3, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 3
    assert type(backend.run.public.jokers[0]) is SlyJoker
    assert backend.run.public.jokers[0].sell_cost == 1
    assert backend.run.generated_center_discovered("j_sly") is True
    assert "j_sly" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_wily_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=17)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_erosion", 6, 6, False),
        ("j_wily", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is WilyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_wily") is True
    assert "j_wily" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_abstract_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=311)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_abstract", 4, 4, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is AbstractJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_abstract") is True
    assert "j_abstract" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_photograph_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=61)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_photograph", 5, 5, False),
        ("j_trading", 6, 6, False),
    )
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is PhotographJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_photograph") is True
    assert "j_photograph" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_half_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=12)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_half", 5, 5, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is HalfJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_half") is True
    assert "j_half" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_mystic_summit_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=11)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_mystic_summit", 5, 5, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is MysticSummitJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_mystic_summit") is True
    assert "j_mystic_summit" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_banner_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=31)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_8_ball", 5, 5, False),
        ("j_banner", 5, 5, False),
    )
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) in environment.legal_actions()
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is BannerJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_banner") is True
    assert "j_banner" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_scary_face_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=13)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_faceless", 4, 4, False),
        ("j_scary_face", 4, 4, False),
    )
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) in (
        environment.legal_actions()
    )
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is ScaryFaceJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_scary_face") is True
    assert "j_scary_face" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_walkie_talkie_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=77)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_walkie_talkie", 4, 4, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is WalkieTalkieJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_walkie_talkie") is True
    assert "j_walkie_talkie" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_smiley_face_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=57)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_smiley", 4, 4, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is SmileyFaceJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_smiley") is True
    assert "j_smiley" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_raised_fist_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=15)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_raised_fist", 5, 5, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is RaisedFistJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_raised_fist") is True
    assert "j_raised_fist" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_clever_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=19)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_drunkard", 4, 4, False),
        ("j_clever", 4, 4, False),
    )
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) in (
        environment.legal_actions()
    )
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is CleverJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_clever") is True
    assert "j_clever" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_mad_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=96)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_mad", 4, 4, False),)
    assert buy in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is MadJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_mad") is True
    assert "j_mad" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_zany_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=78)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_zany", 4, 4, False),
        ("j_ride_the_bus", 6, 6, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in (
        environment.legal_actions()
    )
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is ZanyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_zany") is True
    assert "j_zany" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_crafty_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=5)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_crafty", 4, 4, False),
        ("j_todo_list", 4, 4, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) not in (
        environment.legal_actions()
    )
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is CraftyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_crafty") is True
    assert "j_crafty" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_crazy_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=164)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_crazy", 4, 4, False),
        ("j_runner", 5, 5, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in (
        environment.legal_actions()
    )
    environment.step(buy)
    assert backend.run.public.money == before_money - 4
    assert type(backend.run.public.jokers[0]) is CrazyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_crazy") is True
    assert "j_crazy" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 2


def test_env_ppo_backend_acquires_generated_greedy_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=147)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_greedy_joker", 5, 5, False),
        ("j_baron", 8, 8, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is GreedyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_greedy_joker") is True
    assert "j_greedy_joker" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_lusty_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=285)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_lusty_joker", 5, 5, False),
        ("j_gros_michel", 5, 5, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is LustyJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_lusty_joker") is True
    assert "j_lusty_joker" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_wrathful_joker_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=129)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_wrathful_joker", 5, 5, False),
        ("j_baron", 8, 8, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in environment.legal_actions()
    environment.step(buy)
    assert backend.run.public.money == before_money - 5
    assert type(backend.run.public.jokers[0]) is WrathfulJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_wrathful_joker") is True
    assert "j_wrathful_joker" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 3


def test_env_ppo_backend_acquires_generated_fibonacci_and_discovers_its_center():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=122)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_fibonacci", 2, 8, 8, False),
        ("j_delayed_grat", 1, 4, 4, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in (
        environment.legal_actions()
    )
    environment.step(buy)
    assert backend.run.public.money == before_money - 8
    assert type(backend.run.public.jokers[0]) is FibonacciJoker
    assert backend.run.public.jokers[0].sell_cost == 4
    assert backend.run.generated_center_discovered("j_fibonacci") is True
    assert "j_fibonacci" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    environment.step(sell)
    assert backend.run.public.money == before_money - 4


def test_env_ppo_backend_acquires_generated_juggler_and_applies_exact_inverse():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=4)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    before_hand_size = backend.run.public.hand_size
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_juggler", 1, 4, 4, False),
        ("j_to_the_moon", 2, 5, 5, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in (
        environment.legal_actions()
    )

    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert backend.run.public.hand_size == before_hand_size + 1
    assert type(backend.run.public.jokers[0]) is JugglerJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_juggler") is True
    assert "j_juggler" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 2
    assert backend.run.public.hand_size == before_hand_size


def test_env_ppo_backend_acquires_generated_drunkard_and_applies_exact_inverse():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=135)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})
    before_money = backend.run.public.money
    before_reset_discards = backend.run.public.round_reset_discards
    before_remaining_discards = backend.run.public.discards_remaining
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_todo_list", 1, 4, 4, False),
        ("j_drunkard", 1, 4, 4, False),
    )
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 0}) not in (
        environment.legal_actions()
    )
    assert buy in environment.legal_actions()

    environment.step(buy)

    assert backend.run.public.money == before_money - 4
    assert backend.run.public.round_reset_discards == before_reset_discards + 1
    assert backend.run.public.discards_remaining == before_remaining_discards
    assert type(backend.run.public.jokers[0]) is DrunkardJoker
    assert backend.run.public.jokers[0].sell_cost == 2
    assert backend.run.generated_center_discovered("j_drunkard") is True
    assert "j_drunkard" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 2
    assert backend.run.public.round_reset_discards == before_reset_discards
    assert backend.run.public.discards_remaining == before_remaining_discards


def test_env_ppo_backend_acquires_generated_golden_and_admits_superposition():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=191)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_golden", 1, 6, 6, False),
        ("j_superposition", 1, 4, 4, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in (
        environment.legal_actions()
    )

    environment.step(buy)

    assert backend.run.public.money == before_money - 6
    assert type(backend.run.public.jokers[0]) is GoldenJoker
    assert backend.run.public.jokers[0].sell_cost == 3
    assert backend.run.generated_center_discovered("j_golden") is True
    assert "j_golden" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 3
    assert backend.run.public.jokers == []


def test_env_ppo_backend_offers_bull_and_spare_trousers_then_buys_bull():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=63)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_bull", 2, 6, 6, False),
        ("j_trousers", 2, 6, 6, False),
    )
    assert buy in environment.legal_actions()
    assert EnvAction.from_alias("BUY_JOKER", {"slot": 1}) in environment.legal_actions()

    environment.step(buy)

    assert backend.run.public.money == before_money - 6
    assert type(backend.run.public.jokers[0]) is BullJoker
    assert backend.run.public.jokers[0].sell_cost == 3
    assert backend.run.generated_center_discovered("j_bull") is True
    assert "j_bull" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 3
    assert backend.run.public.jokers == []


def test_env_ppo_backend_acquires_generated_rocket_from_natural_shop():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=44)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_rocket", 2, 6, 6, False),
        ("j_devious", 1, 4, 4, False),
    )
    assert buy in environment.legal_actions()

    environment.step(buy)

    assert backend.run.public.money == before_money - 6
    rocket = backend.run.public.jokers[0]
    assert type(rocket) is RocketJoker
    assert (rocket.dollars, rocket.increase, rocket.sell_cost) == (1, 2, 3)
    assert backend.run.generated_center_discovered("j_rocket") is True
    assert "j_rocket" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 3
    assert backend.run.public.jokers == []


def test_env_ppo_backend_acquires_generated_vampire_from_natural_shop():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=69)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    before_money = backend.run.public.money
    assert tuple(
        (item.center_key, item.rarity, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (
        ("j_vampire", 2, 7, 7, False),
        ("j_rocket", 2, 6, 6, False),
    )
    assert buy in environment.legal_actions()

    environment.step(buy)

    assert backend.run.public.money == before_money - 7
    vampire = backend.run.public.jokers[0]
    assert type(vampire) is VampireJoker
    assert (vampire.x_mult, vampire.sell_cost) == (1.0, 3)
    assert backend.run.generated_center_discovered("j_vampire") is True
    assert "j_vampire" in backend.run.tag_profile_state.discovered_center_keys
    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()

    environment.step(sell)

    assert backend.run.public.money == before_money - 4
    assert backend.run.public.jokers == []


def test_env_ppo_backend_exposes_and_executes_exact_paid_shop_reroll():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed="PPO-REROLL-BRIDGE")
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    action = EnvAction.from_alias("REROLL_SHOP")
    before_money = backend.run.public.money
    before_cost = backend.run.reroll_cost
    before_main = tuple(backend.run.public.shop_jokers) + tuple(
        backend.run.public.shop_consumables
    )
    before_boosters = tuple(backend.run.public.shop_boosters)
    before_vouchers = tuple(backend.run.public.shop_vouchers)

    assert action in environment.legal_actions()
    _, reward, terminated, truncated, _ = environment.step(action)

    assert (reward, terminated, truncated) == (0.0, False, False)
    assert backend.run.public.money == before_money - before_cost
    assert backend.run.reroll_cost == before_cost + 1
    assert tuple(backend.run.public.shop_jokers) + tuple(
        backend.run.public.shop_consumables
    ) != before_main
    assert tuple(backend.run.public.shop_boosters) == before_boosters
    assert tuple(backend.run.public.shop_vouchers) == before_vouchers
    assert environment.frame.state.phase == "SHOP"
    assert backend.run.public.money < backend.run.reroll_cost
    assert action not in environment.legal_actions()


def test_env_ppo_backend_exposes_exact_generated_base_joker_buy_and_sale():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=225)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})

    assert tuple(
        (item.center_key, item.base_cost, item.price, item.discovered)
        for item in backend.run.public.shop_jokers
    ) == (("j_joker", 2, 2, True),)
    assert buy in environment.legal_actions()
    assert legal_action_mask(environment.legal_actions()).values[
        action_index(buy)
    ] is True
    before_money = backend.run.public.money
    before_mult = BalatroScorer().score(
        PokerHand.HIGH_CARD,
        state=backend.run.public,
    ).mult

    _, reward, terminated, truncated, _ = environment.step(buy)

    assert (reward, terminated, truncated) == (0.0, False, False)
    assert backend.run.public.money == before_money - 2
    assert backend.run.public.shop_jokers == []
    assert len(backend.run.public.jokers) == 1
    joker = backend.run.public.jokers[0]
    assert type(joker) is FlatMultJoker
    assert (joker.mult, joker.cost, joker.sell_cost) == (4, 2, 1)
    assert BalatroScorer().score(
        PokerHand.HIGH_CARD,
        state=backend.run.public,
    ).mult == before_mult + 4

    sell = EnvAction.from_alias("SELL_JOKER", {"joker_index": 0})
    assert sell in environment.legal_actions()
    assert legal_action_mask(environment.legal_actions()).values[
        action_index(sell)
    ] is True
    environment.step(sell)
    assert backend.run.public.money == before_money - 1
    assert backend.run.public.jokers == []


def test_env_ppo_backend_replays_first_shop_big_blind_and_later_shop_exactly():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=0)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    environment.step(EnvAction.from_alias("SELECT_BLIND"))

    first_shop_snapshot = environment.serialize()
    assert tuple(
        item.center_key
        for items in (
            backend.run.public.shop_jokers,
            backend.run.public.shop_consumables,
            backend.run.public.shop_vouchers,
            backend.run.public.shop_boosters,
        )
        for item in items
    ) == (
        "c_jupiter",
        "c_heirophant",
        "v_wasteful",
        "p_buffoon_normal_1",
        "p_standard_normal_3",
    )
    first_boundary = PPORolloutBoundary.from_frame(environment.frame)
    assert first_boundary.blind_requirement is None

    replay_backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    replay = BalatroHeadlessEnvironment(replay_backend)
    replay.restore(first_shop_snapshot)
    for current, current_backend in (
        (environment, backend),
        (replay, replay_backend),
    ):
        current.step(EnvAction.from_alias("END_SHOP"))
        run = current_backend.run
        assert current.frame.state.phase == "BLIND_SELECT"
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 450
        assert current.frame.state.blind.reward == 4
        assert run.blind_progression_state.small_status == "Defeated"
        assert run.blind_progression_state.big_status == "Select"
        assert run.blind_progression_state.blind_on_deck == "Big"
        assert current.frame.state.blind.tag_key == "tag_d_six"
        assert current.legal_actions() == (
            EnvAction.from_alias("SKIP_BLIND"), EnvAction.from_alias("SELECT_BLIND"),
        )
        current.step(EnvAction.from_alias("SELECT_BLIND"))

    assert replay.serialize() == environment.serialize()
    assert replay.frame.encoded_observation().values == (
        environment.frame.encoded_observation().values
    )
    run = backend.run
    assert (run.public.phase, run.public.round, run.public.money) == ("SHOP", 2, 19)
    assert run.blind_progression_state.big_status == "Defeated"
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_ice_cream",
        "j_faceless",
        "v_wasteful",
        "p_buffoon_normal_2",
        "p_celestial_mega_1",
    )
    assert all(
        item.discovered is False
        for items in (
            run.public.shop_jokers,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    )
    actions = environment.legal_actions()
    assert actions == (
        EnvAction.from_alias("BUY_JOKER", {"slot": 0}),
        EnvAction.from_alias("BUY_JOKER", {"slot": 1}),
        EnvAction.from_alias("BUY_VOUCHER", {"slot": 0}),
        EnvAction.from_alias("OPEN_PACK", {"slot": 0}),
        EnvAction.from_alias("OPEN_PACK", {"slot": 1}),
        EnvAction.from_alias("REROLL_SHOP"),
        EnvAction.from_alias("END_SHOP"),
    )
    mask = legal_action_mask(actions)
    assert sum(mask.values) == 7
    assert all(mask.values[action_index(action)] for action in actions)
    later_boundary = PPORolloutBoundary.from_frame(environment.frame)
    assert later_boundary.blind_requirement is None

    for current, current_backend in (
        (environment, backend),
        (replay, replay_backend),
    ):
        current.step(EnvAction.from_alias("END_SHOP"))
        run = current_backend.run
        assert current.frame.state.phase == "BLIND_SELECT"
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 600
        assert current.frame.state.blind.reward == 5
        assert current.frame.state.boss_name == "The Psychic"
        assert run.blind_progression_state.boss_status == "Select"
        assert run.blind_progression_state.blind_on_deck == "Boss"
        assert run.boss_selection_state.usage_counts["bl_psychic"] == 1
        assert current.legal_actions() == (EnvAction.from_alias("SELECT_BLIND"),)

    assert replay.serialize() == environment.serialize()
    boss_boundary = PPORolloutBoundary.from_frame(environment.frame)
    assert boss_boundary.blind_requirement == 600.0
    _, reward, terminated, truncated, _ = environment.step(
        EnvAction.from_alias("SELECT_BLIND")
    )
    assert (reward, terminated, truncated) == (-1.0, True, False)
    assert environment.frame.state.score == 0
    assert environment.frame.state.hands_remaining == 0


def test_env_ppo_sparse_terminal_reward_contract_is_exact():
    assert sparse_terminal_reward(RunStatus.RUNNING) == 0.0
    assert sparse_terminal_reward(RunStatus.LOSS) == -1.0
    assert sparse_terminal_reward(RunStatus.ANTE_8_WIN) == 1.0
    with pytest.raises(TypeError):
        sparse_terminal_reward("LOSS")


@pytest.mark.parametrize(("round_number", "count"), [(1, 2), (3, 1)])
def test_env_ppo_blue_seals_create_and_use_last_hand_planets_after_cashout(round_number, count):
    backend = PPOHeadlessBackend(_FiveCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=24)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    backend.run.public.shop_inflation_observed = True
    for _ in range(round_number - 1):
        env.step(EnvAction.from_alias("SELECT_BLIND"))
        env.step(EnvAction.from_alias("END_SHOP"))
    for card in backend.run.require_playing_card_order():
        card.seal = "Blue"
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    planets = env.frame.state.consumables
    assert len({id(card) for card in planets}) == count
    assert [card.center_key for card in planets] == ["c_pluto"] * count
    assert backend.run.generated_center_discovered("c_pluto") is True
    assert "c_pluto" not in {
        record["key"] for record in env.frame.state.consumable_generation_pools["Planet"]
    }
    assert not any(key.startswith("Planetblusl") for key in backend.run.rng.nodes)
    snapshot = env.serialize()
    env.restore(snapshot)
    assert env.serialize() == snapshot
    planets = backend.run.public.consumables
    assert len({id(card) for card in planets}) == count
    assert [card.center_key for card in planets] == ["c_pluto"] * count
    for expected in range(1001, 1001 + count):
        env.step(EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0}))
        assert env.frame.state.hand_levels["HIGH_CARD"] == expected
        env.frame.encoded_observation()
        if env.frame.state.consumables:
            assert "c_pluto" not in {
                record["key"] for record in env.frame.state.consumable_generation_pools["Planet"]
            }
    assert "c_pluto" in {
        record["key"] for record in env.frame.state.consumable_generation_pools["Planet"]
    }


@pytest.mark.parametrize(("debuffed", "slots", "expected"), [
    (False, 2, 2), (True, 2, 1), (False, 1, 1), (False, 0, 0),
])
def test_env_ppo_blue_seal_mime_retriggers_respect_capacity(debuffed, slots, expected):
    from games.balatro.env.round_end import apply_round_end_blue_seals
    from games.balatro.jokers.mime import MimeJoker

    run = pristine_red_white_reset(24)
    run.public.shop_inflation_observed = True
    run.public.last_played_hand = "PAIR"
    run.public.consumable_slots = slots
    cards = run.public.deck[:2]
    for card in cards:
        card.seal = "Blue"
    cards[1].debuffed = True
    run.public.hand = cards
    mime = MimeJoker()
    mime.debuffed = debuffed
    run.public.jokers = [mime]

    result = apply_round_end_blue_seals(run)
    assert [planet.center_key for planet in result.public.consumables] == ["c_mercury"] * expected
    assert run.public.consumables == []
    assert result.rng_snapshot() == run.rng_snapshot()


def test_env_ppo_blue_seal_requires_known_last_hand_only_with_room():
    from games.balatro.env.round_end import apply_round_end_blue_seals

    run = pristine_red_white_reset(24)
    run.public.shop_inflation_observed = True
    card = run.public.owned_deck[0]
    card.seal = "Blue"
    run.public.hand = [card]
    rng_before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="exact last played hand"):
        apply_round_end_blue_seals(run)

    run.public.consumable_slots = 0
    assert apply_round_end_blue_seals(run) is run
    assert run.public.consumables == []
    assert run.rng_snapshot() == rng_before


@pytest.mark.parametrize(
    ("seed", "tag", "slot", "edition", "price", "rank", "score"),
    [
        (143, None, 1, "Foil", 4, "A", 330),
        (225, "tag_holo", 0, "Holographic", 5, "K", 225),
        (225, "tag_polychrome", 0, "Polychrome", 7, "K", 112),
        (225, "tag_negative", 0, "Negative", 7, "K", 75),
    ],
)
def test_env_ppo_edited_base_joker_shop_scoring_and_sale(seed, tag, slot, edition, price, rank, score):
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.select_blind import select_blind_exact

    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=seed)
    backend.run.public.hand_levels["HIGH_CARD"] = 100
    if tag is not None:
        backend.run.tags = [tag]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    offer = backend.run.public.shop_jokers[slot]
    paid = 0 if tag is not None else price
    assert (offer.center_key, offer.edition, offer.base_cost, offer.price) == ("j_joker", edition, 2, paid)
    assert offer.coupon_original_price == (price if tag is not None else None)
    cash = backend.run.public.money

    env.step(EnvAction.from_alias("BUY_JOKER", {"slot": slot}))
    joker = backend.run.public.jokers[0]
    assert (joker.edition, joker.cost, joker.sell_cost) == (edition, price, price // 2)
    assert backend.run.public.money == cash - paid
    assert backend.run.public.joker_slots == 5 + int(edition == "Negative")
    snapshot = env.serialize()
    env.restore(snapshot)
    assert env.serialize() == snapshot
    assert backend.run.public.joker_slots == 5 + int(edition == "Negative")
    assert backend.run.public.jokers[0].edition == edition
    env.step(EnvAction.from_alias("END_SHOP"))
    backend.run.public.hand_levels["HIGH_CARD"] = 1
    dealt = select_blind_exact(activate_selected_blind_progression(backend.run))
    assert dealt.public.hand[0].rank == rank
    played = apply_supported_ordinary_play(dealt, (0,))
    assert played.public.score == score

    backend.run.public.hand_levels["HIGH_CARD"] = 100
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert env.frame.state.phase == "SHOP"
    assert backend.run.public.jokers[0].edition == edition
    cash = backend.run.public.money
    env.step(EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
    assert backend.run.public.money == cash + price // 2
    assert backend.run.public.jokers == []
    assert backend.run.public.joker_slots == 5
    assert "j_joker" in {record["key"] for record in backend.run.public.joker_generation_pools["1"]}


def test_env_ppo_buffoon_tag_acquires_holographic_base_joker_without_charging_shop_price():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=458)
    run = backend.run
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.shop_inflation_observed = True
    run.public.blind.tag_key = progression.small_tag = "tag_buffoon"
    progression.big_tag = "tag_economy"
    cash = run.public.money
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    offer = backend.run.pack_choices[2]
    assert (offer.center_key, offer.edition, offer.price) == ("j_joker", "Holographic", 5)
    env.restore(env.serialize())

    env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 2}))
    env.step(EnvAction.from_alias("SKIP_PACK"))

    (joker,) = backend.run.public.jokers
    assert (joker.edition, joker.sell_cost) == ("Holographic", 2)
    assert backend.run.public.money == cash
    assert backend.run.public.joker_slots == 5
    backend.run.public.hand_levels["HIGH_CARD"] = 100
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    cash = backend.run.public.money
    env.step(EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
    assert backend.run.public.jokers == []
    assert backend.run.public.money == cash + 2


def test_env_ppo_backend_resolves_supported_boss_into_exact_next_ante_shop():
    backend = PPOHeadlessBackend(_FiveCardTacticalPolicy())
    environment = BalatroHeadlessEnvironment(backend)
    environment.reset(seed=24)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000

    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    environment.step(EnvAction.from_alias("END_SHOP"))
    environment.step(EnvAction.from_alias("SELECT_BLIND"))
    environment.step(EnvAction.from_alias("END_SHOP"))
    environment.step(EnvAction.from_alias("SELECT_BLIND"))

    run = backend.run
    assert (run.public.phase, run.public.ante, run.public.round) == ("SHOP", 2, 3)
    assert run.blind_progression_state.blind_on_deck == "Small"
    assert run.blind_progression_state.small_status == "Upcoming"
    assert run.blind_progression_state.boss_status == "Upcoming"
    assert run.blind_progression_state.small_tag == "tag_skip"
    assert run.blind_progression_state.big_tag == "tag_voucher"
    assert run.blind_progression_state.boss_name == "The Psychic"
    assert run.boss_selection_state.usage_counts["bl_hook"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 2
    assert run.tag_profile_state.discovered_center_keys == frozenset({"j_joker"})
    assert run.public.money == 24
    assert len(run.public.shop_vouchers) == 1
    assert len(run.public.shop_boosters) == 2
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_mad",
        "c_pluto",
        "v_tarot_merchant",
        "p_standard_normal_1",
        "p_arcana_jumbo_1",
    )

    snapshot = environment.serialize()
    restored = BalatroHeadlessEnvironment(PPOHeadlessBackend(_FiveCardTacticalPolicy()))
    restored.restore(snapshot)
    assert restored.serialize() == snapshot
    assert restored.frame.encoded_observation() == environment.frame.encoded_observation()

    expected_actions = (
        EnvAction.from_alias("BUY_JOKER", {"slot": 0}),
        EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0}),
        EnvAction.from_alias("BUY_VOUCHER", {"slot": 0}),
        EnvAction.from_alias("REROLL_SHOP"),
        EnvAction.from_alias("END_SHOP"),
    )
    assert environment.legal_actions() == expected_actions
    assert restored.legal_actions() == expected_actions

    incomplete_backend = PPOHeadlessBackend(_FiveCardTacticalPolicy())
    incomplete = BalatroHeadlessEnvironment(incomplete_backend)
    incomplete.restore(snapshot)
    incomplete_backend.run.blind_progression_state.small_tag = None
    assert EnvAction.from_alias("END_SHOP") not in incomplete.legal_actions()
    before = incomplete.serialize()
    with pytest.raises(ValueError, match="illegal action"):
        incomplete.step(EnvAction.from_alias("END_SHOP"))
    assert incomplete.serialize() == before

    for current in (environment, restored):
        current.step(EnvAction.from_alias("END_SHOP"))
        state = current.frame.state
        assert state.phase == "BLIND_SELECT"
        assert state.ante == 2
        assert state.blind.type is BlindType.SMALL
        assert state.blind.requirement == 800
        assert state.blind.reward == 3
        assert state.blind.tag_key == "tag_skip"
        assert state.boss_name is None
        assert current.legal_actions() == (
            EnvAction.from_alias("SKIP_BLIND"),
            EnvAction.from_alias("SELECT_BLIND"),
        )
        for hand_name in state.hand_levels:
            state.hand_levels[hand_name] = 1000

    assert restored.serialize() == environment.serialize()
    assert restored.frame.encoded_observation() == environment.frame.encoded_observation()

    for current in (environment, restored):
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 1200
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 1600
        assert current.frame.state.boss_name == "The Psychic"

    assert restored.serialize() == environment.serialize()
    psychic_snapshot = environment.serialize()

    one_card = _environment(_OneCardTacticalPolicy())
    one_card.restore(psychic_snapshot)
    _, reward, terminated, truncated, _ = one_card.step(
        EnvAction.from_alias("SELECT_BLIND")
    )
    assert (reward, terminated, truncated) == (-1.0, True, False)
    assert one_card.frame.state.score == 0
    assert one_card.frame.state.hands_remaining == 0

    for current in (environment, restored):
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 3
        assert current.frame.state.round == 6
        assert current.frame.state.money == 59
        assert current.frame.status is RunStatus.RUNNING

    assert restored.serialize() == environment.serialize()
    assert restored.frame.encoded_observation() == environment.frame.encoded_observation()
    run = backend.run
    assert run.blind_progression_state.small_tag == "tag_standard"
    assert run.blind_progression_state.big_tag == "tag_top_up"
    assert run.blind_progression_state.boss_name == "The Pillar"
    assert run.boss_selection_state.usage_counts["bl_psychic"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 3
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_space",
        "j_banner",
        "v_wasteful",
        "p_arcana_normal_3",
        "p_buffoon_normal_2",
    )
    assert not any(
        card.played_this_ante
        for card in run.require_playing_card_order()
    )

    for current in (environment, restored):
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 2000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 3000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 4000
        assert current.frame.state.boss_name == "The Pillar"

    assert restored.serialize() == environment.serialize()
    assert sum(
        card.played_this_ante
        for card in backend.run.require_playing_card_order()
    ) == 9
    assert all(
        card.played_this_ante_observed
        for card in backend.run.require_playing_card_order()
    )
    pillar_snapshot = environment.serialize()
    pillar_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    pillar_restored.restore(pillar_snapshot)
    assert pillar_restored.serialize() == pillar_snapshot
    assert pillar_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    for current in (environment, restored, pillar_restored):
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 4
        assert current.frame.state.round == 9
        assert current.frame.state.money == 95
        assert current.frame.status is RunStatus.RUNNING

    assert restored.serialize() == environment.serialize()
    assert pillar_restored.serialize() == environment.serialize()
    assert restored.frame.encoded_observation() == environment.frame.encoded_observation()
    run = backend.run
    assert run.blind_progression_state.small_tag == "tag_investment"
    assert run.blind_progression_state.big_tag == "tag_orbital"
    assert run.blind_progression_state.boss_name == "The Arm"
    assert run.boss_selection_state.usage_counts["bl_pillar"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 4
    assert not any(card.debuffed for card in run.require_playing_card_order())
    assert not any(
        card.played_this_ante
        for card in run.require_playing_card_order()
    )
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_vagabond",
        "j_8_ball",
        "v_grabber",
        "p_buffoon_normal_1",
        "p_arcana_normal_1",
    )

    for current in (environment, restored, pillar_restored):
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 5000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 7500
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 10_000
        assert current.frame.state.boss_name == "The Arm"

    assert restored.serialize() == environment.serialize()
    assert pillar_restored.serialize() == environment.serialize()
    assert sum(
        card.played_this_ante
        for card in backend.run.require_playing_card_order()
    ) == 10
    arm_snapshot = environment.serialize()
    arm_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    arm_restored.restore(arm_snapshot)
    assert arm_restored.serialize() == arm_snapshot
    assert arm_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    for current in (environment, restored, pillar_restored, arm_restored):
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 5
        assert current.frame.state.round == 12
        assert current.frame.state.money == 131
        assert current.frame.state.hand_levels["PAIR"] == 999
        assert current.frame.status is RunStatus.RUNNING

    assert restored.serialize() == environment.serialize()
    assert pillar_restored.serialize() == environment.serialize()
    assert arm_restored.serialize() == environment.serialize()
    run = backend.run
    assert all(
        level == (999 if hand_name == "PAIR" else 1000)
        for hand_name, level in run.public.hand_levels.items()
    )
    assert run.blind_progression_state.small_tag == "tag_garbage"
    assert run.blind_progression_state.big_tag == "tag_investment"
    assert run.blind_progression_state.boss_name == "The Fish"
    assert run.boss_selection_state.usage_counts["bl_arm"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 5
    assert not any(
        card.played_this_ante
        for card in run.require_playing_card_order()
    )
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_gros_michel",
        "c_strength",
        "v_paint_brush",
        "p_arcana_normal_1",
        "p_arcana_normal_3",
    )

    five_card_paths = (environment, restored, pillar_restored, arm_restored)
    for current in five_card_paths:
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 11_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 16_500
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 22_000
        assert current.frame.state.boss_name == "The Fish"

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    fish_snapshot = environment.serialize()
    fish_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    fish_restored.restore(fish_snapshot)
    assert fish_restored.serialize() == fish_snapshot
    assert fish_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    recording_policy = _RecordingOneCardTacticalPolicy()
    hidden_loss = BalatroHeadlessEnvironment(PPOHeadlessBackend(recording_policy))
    hidden_loss.restore(fish_snapshot)
    hidden_loss._backend.run.public.hand_levels["HIGH_CARD"] = 1
    _, reward, terminated, truncated, _ = hidden_loss.step(
        EnvAction.from_alias("SELECT_BLIND")
    )
    assert (reward, terminated, truncated) == (-1.0, True, False)
    assert hidden_loss.frame.state.score == 60
    assert hidden_loss.frame.state.hands_remaining == 0
    assert len(recording_policy.hands) == 4
    assert not any(face_down for face_down, _, _ in recording_policy.hands[0])
    assert all(
        any(face_down for face_down, _, _ in hand)
        for hand in recording_policy.hands[1:]
    )
    assert all(
        rank == suit == "?"
        for hand in recording_policy.hands[1:]
        for face_down, rank, suit in hand
        if face_down
    )

    five_card_paths = (*five_card_paths, fish_restored)
    for current in five_card_paths:
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 6
        assert current.frame.state.round == 15
        assert current.frame.state.money == 167
        assert current.frame.status is RunStatus.RUNNING

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    run = backend.run
    assert run.blind_progression_state.small_tag == "tag_standard"
    assert run.blind_progression_state.big_tag == "tag_boss"
    assert run.blind_progression_state.boss_name == "The Mouth"
    assert run.boss_selection_state.usage_counts["bl_fish"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 6
    assert not any(card.face_down for card in run.require_playing_card_order())
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_raised_fist",
        "j_credit_card",
        "v_magic_trick",
        "p_standard_normal_1",
        "p_buffoon_normal_2",
    )

    for current in five_card_paths:
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 20_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 30_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 40_000
        assert current.frame.state.boss_name == "The Mouth"
        assert current.frame.state.boss_blind_only_hand is None
        assert current.frame.state.boss_blind_state_observed is False

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    mouth_snapshot = environment.serialize()
    mouth_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    mouth_restored.restore(mouth_snapshot)
    assert mouth_restored.serialize() == mouth_snapshot
    assert mouth_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    five_card_paths = (*five_card_paths, mouth_restored)
    for current in five_card_paths:
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 7
        assert current.frame.state.round == 18
        assert current.frame.state.money == 203
        assert current.frame.state.boss_blind_only_hand is None
        assert current.frame.state.boss_blind_state_observed is False
        assert current.frame.status is RunStatus.RUNNING

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    run = backend.run
    assert run.blind_progression_state.small_tag == "tag_meteor"
    assert run.blind_progression_state.big_tag == "tag_handy"
    assert run.blind_progression_state.boss_name == "The Needle"
    assert run.boss_selection_state.usage_counts["bl_mouth"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 7
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_burglar",
        "c_jupiter",
        "v_blank",
        "p_celestial_normal_4",
        "p_celestial_normal_3",
    )

    for current in five_card_paths:
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 35_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 52_500
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 70_000
        assert current.frame.state.boss_name == "The Needle"
        assert current._backend.run.boss_hands_sub is None
        assert current.frame.state.hands_remaining == 4

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    needle_snapshot = environment.serialize()
    needle_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    needle_restored.restore(needle_snapshot)
    assert needle_restored.serialize() == needle_snapshot
    assert needle_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    needle_loss = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    needle_loss.restore(needle_snapshot)
    for hand_name in needle_loss.frame.state.hand_levels:
        needle_loss._backend.run.public.hand_levels[hand_name] = 1
    _, reward, terminated, truncated, _ = needle_loss.step(
        EnvAction.from_alias("SELECT_BLIND")
    )
    assert (reward, terminated, truncated) == (-1.0, True, False)
    assert needle_loss.frame.state.hands_remaining == 0
    assert needle_loss._backend.run.boss_hands_sub == 3

    five_card_paths = (*five_card_paths, needle_restored)
    for current in five_card_paths:
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.ante == 8
        assert current.frame.state.round == 21
        assert current.frame.state.money == 236
        assert current._backend.run.boss_hands_sub is None
        assert current.frame.status is RunStatus.RUNNING

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    run = backend.run
    assert run.blind_progression_state.small_tag == "tag_investment"
    assert run.blind_progression_state.big_tag == "tag_voucher"
    assert run.blind_progression_state.boss_name == "Verdant Leaf"
    assert run.boss_selection_state.usage_counts["bl_needle"] == 1
    assert sum(run.boss_selection_state.usage_counts.values()) == 8
    assert tuple(
        item.center_key
        for items in (
            run.public.shop_jokers,
            run.public.shop_consumables,
            run.public.shop_vouchers,
            run.public.shop_boosters,
        )
        for item in items
    ) == (
        "j_droll",
        "j_scary_face",
        "v_crystal_ball",
        "p_arcana_jumbo_2",
        "p_standard_normal_4",
    )

    for current in five_card_paths:
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.SMALL
        assert current.frame.state.blind.requirement == 50_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.money == 247
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BIG
        assert current.frame.state.blind.requirement == 75_000
        current.step(EnvAction.from_alias("SELECT_BLIND"))
        assert current.frame.state.phase == "SHOP"
        assert current.frame.state.money == 259
        current.step(EnvAction.from_alias("END_SHOP"))
        assert current.frame.state.blind.type is BlindType.BOSS
        assert current.frame.state.blind.requirement == 100_000
        assert current.frame.state.boss_name == "Verdant Leaf"

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    verdant_snapshot = environment.serialize()
    verdant_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    verdant_restored.restore(verdant_snapshot)
    assert verdant_restored.serialize() == verdant_snapshot
    assert verdant_restored.frame.encoded_observation() == (
        environment.frame.encoded_observation()
    )

    five_card_paths = (*five_card_paths, verdant_restored)
    for current in five_card_paths:
        _, reward, terminated, truncated, _ = current.step(
            EnvAction.from_alias("SELECT_BLIND")
        )
        assert (reward, terminated, truncated) == (1.0, True, False)
        assert current.frame.status is RunStatus.ANTE_8_WIN
        assert current.frame.owner is TurnOwner.TERMINAL
        assert current.frame.state.phase == "ROUND_EVAL"
        assert current.frame.state.ante == 8
        assert current.frame.state.round == 24
        assert current.frame.state.money == 259
        assert current.frame.state.score == 9_995_000
        assert current.legal_actions() == ()
        assert current._backend.run.blind_progression_state.boss_status == "Current"
        assert all(
            card.debuffed
            for card in current._backend.run.require_playing_card_order()
        )

    assert all(current.serialize() == environment.serialize() for current in five_card_paths)
    terminal_snapshot = environment.serialize()
    terminal_restored = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(_FiveCardTacticalPolicy())
    )
    terminal_restored.restore(terminal_snapshot)
    assert terminal_restored.serialize() == terminal_snapshot
    assert terminal_restored.frame.status is RunStatus.ANTE_8_WIN
    assert terminal_restored.frame.owner is TurnOwner.TERMINAL
    assert terminal_restored.legal_actions() == ()


def test_env_ppo_collector_records_complete_deterministic_terminal_episode():
    training_run = PPOTrainingRun.from_seed("COLLECT")
    calls = []

    def policy(observation, mask):
        calls.append((observation, mask))
        return _ppo_output()

    episode = collect_complete_ppo_episode(
        _environment(),
        training_run,
        episode_index=0,
        policy=policy,
    )

    assert len(calls) == 1
    assert episode.game_seed == training_run.game_seed(0)
    assert episode.action_count == 1
    assert episode.rewards == (-1.0,)
    assert episode.status is RunStatus.LOSS
    assert episode.boundaries[0].phase == "BLIND_SELECT"
    assert episode.boundaries[-1].phase == "GAME_OVER"
    assert episode.boundaries[-1].observation is None
    assert episode.decisions[0].action == EnvAction.from_alias("SELECT_BLIND")


def test_env_ppo_collector_rejects_noncontract_policy_output():
    with pytest.raises(PPOContractError, match="must return PPOPolicyOutput"):
        collect_complete_ppo_episode(
            _environment(),
            PPOTrainingRun.from_seed("BAD-POLICY"),
            episode_index=0,
            policy=lambda observation, mask: (1.0,) * len(mask.values),
        )


def test_env_ppo_collector_binds_progress_reward_contract_and_rollout_schema():
    training_run = PPOTrainingRun.from_seed(
        "PROGRESS-COLLECT", contract=PPO_PROGRESS_TRAINING_CONTRACT
    )
    environment = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(
            _OneCardTacticalPolicy(),
            reward_contract=PPO_PROGRESS_REWARD_CONTRACT,
        )
    )

    episode = collect_complete_ppo_episode(
        environment,
        training_run,
        episode_index=0,
        policy=lambda observation, mask: _ppo_output(),
    )

    assert episode.schema_version == PPO_PROGRESS_ROLLOUT_EPISODE_SCHEMA
    assert episode.training_run.contract_sha256 == PPO_PROGRESS_TRAINING_CONTRACT.sha256
    assert episode.rewards == (-1.0,)
    assert episode.status is RunStatus.LOSS
    payload = episode.as_dict()
    assert payload["schema_version"] == PPO_PROGRESS_ROLLOUT_EPISODE_SCHEMA
    assert (
        payload["training_run"]["contract_sha256"]
        == PPO_PROGRESS_TRAINING_CONTRACT.sha256
    )


@pytest.mark.parametrize(
    ("training_contract", "backend_reward_contract"),
    [
        (PPO_TRAINING_CONTRACT, PPO_PROGRESS_REWARD_CONTRACT),
        (PPO_PROGRESS_TRAINING_CONTRACT, PPO_REWARD_CONTRACT),
    ],
)
def test_env_ppo_collector_fails_closed_on_reward_contract_mismatch(
    training_contract, backend_reward_contract
):
    training_run = PPOTrainingRun.from_seed(
        "REWARD-MISMATCH", contract=training_contract
    )
    environment = BalatroHeadlessEnvironment(
        PPOHeadlessBackend(
            _OneCardTacticalPolicy(), reward_contract=backend_reward_contract
        )
    )

    with pytest.raises(PPOContractError, match="reset reward contract mismatch"):
        collect_complete_ppo_episode(
            environment,
            training_run,
            episode_index=0,
            policy=lambda observation, mask: _ppo_output(),
        )


@pytest.mark.parametrize("investments", [0, 2])
def test_env_ppo_pending_tags_carry_through_play_shops_and_boss_cashout(investments):
    baseline_backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    pending_backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    baseline = BalatroHeadlessEnvironment(baseline_backend)
    pending = BalatroHeadlessEnvironment(pending_backend)
    for environment, backend in ((baseline, baseline_backend), (pending, pending_backend)):
        environment.reset(seed=1)
        backend.run.public.hand_levels["HIGH_CARD"] = 1000
    pending_backend.run.tags = ["tag_double", "tag_double"]
    pending_backend.run.tags.extend(["tag_investment"] * investments)

    for alias in (
        "SELECT_BLIND", "REROLL_SHOP", "END_SHOP", "SELECT_BLIND", "END_SHOP",
        "SELECT_BLIND", "END_SHOP", "SELECT_BLIND",
    ):
        action = EnvAction.from_alias(alias)
        assert pending.legal_actions() == baseline.legal_actions()
        assert action in baseline.legal_actions()
        prior_ante = pending.frame.state.ante
        baseline.step(action)
        pending.step(action)

        snapshot = pending_backend.run.serialize()
        before_boss_cashout = pending.frame.state.ante == 1
        pending_investments = investments if before_boss_cashout else 0
        assert pending_backend.run.tags == (
            ["tag_double", "tag_double"] + ["tag_investment"] * pending_investments
        )
        assert pending.frame.info.get("pending_investment_tags", 0) == pending_investments
        assert baseline.frame.encoded_observation().values[3337] == 0.0
        assert pending.frame.encoded_observation().values[3337] == 2.0
        assert pending.frame.encoded_observation().values[3338] == float(pending_investments)
        restored = PPOHeadlessBackend(_OneCardTacticalPolicy()).restore(pending.serialize())
        assert restored.encoded_observation() == pending.frame.encoded_observation()
        snapshot["private"]["tags"] = []
        if before_boss_cashout or not investments:
            assert snapshot == baseline_backend.run.serialize()
        elif prior_ante == 1:
            assert pending.frame.state.money == baseline.frame.state.money + 25 * investments

    assert pending.frame.state.ante == 2
    assert pending.frame.state.phase == "SHOP"


def test_env_ppo_d6_double_activates_once_per_shop_and_restores_price():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.blind.tag_key = "tag_d_six"
    progression = run.require_blind_progression_state()
    progression.small_tag = "tag_d_six"
    progression.big_tag = "tag_economy"
    run.tags = ["tag_double"]
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.run.tags == ["tag_d_six", "tag_d_six"]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == ["tag_d_six"]
    assert env.frame.info["reroll_cost"] == 0

    env.restore(env.serialize())
    cash = env.frame.state.money
    env.step(EnvAction.from_alias("REROLL_SHOP"))
    assert env.frame.state.money == cash
    assert env.frame.info["reroll_cost"] == 1
    env.step(EnvAction.from_alias("REROLL_SHOP"))
    assert env.frame.state.money == cash - 1
    assert env.frame.info["reroll_cost"] == 2
    assert backend.run.tags == ["tag_d_six"]

    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == []
    assert env.frame.info["reroll_cost"] == 0
    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.d6_reroll_count is None
    assert backend.run.reroll_cost == backend.run.base_reroll_cost == 5


@pytest.mark.parametrize("copies", [0, 1, 2])
def test_mixed_shop_tags_expire_independently_and_investment_only_pays_at_boss(copies):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    backend.run.tags = ["tag_investment", "tag_coupon", "tag_d_six"] * copies
    for shop, ordinary_cash in enumerate((10, 19, 30, 41)):
        env.step(EnvAction.from_alias("SELECT_BLIND"))
        env.restore(env.serialize())
        state = env.frame.state
        assert state.phase == "SHOP"
        assert state.money == ordinary_cash + (25 * copies if shop >= 2 else 0)
        assert env.frame.info["reroll_cost"] == (0 if shop < copies else 5)
        assert len(state.shop_boosters) == 2
        assert all((offer.price == 0) == (shop < copies) for offer in state.shop_boosters)
        remaining = ["tag_investment"] * copies if shop < 2 else []
        if shop + 1 < copies:
            remaining.extend(["tag_coupon", "tag_d_six"])
        assert backend.run.tags == remaining
        env.step(EnvAction.from_alias("END_SHOP"))


def test_env_ppo_coupon_prices_survive_restore_and_follow_each_offer():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.blind.tag_key = "tag_coupon"
    progression = run.require_blind_progression_state()
    progression.small_tag = "tag_coupon"
    progression.big_tag = "tag_economy"
    run.tags = ["tag_double"]
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.run.tags == ["tag_coupon", "tag_coupon"]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == ["tag_coupon"]
    state = env.frame.state
    assert state.shop_jokers or state.shop_consumables
    assert all(item.price == 0 for item in (
        state.shop_jokers + state.shop_consumables + state.shop_boosters
    ))
    assert all(item.price > 0 for item in state.shop_vouchers)

    env.restore(env.serialize())
    original_boosters = tuple(env.frame.state.shop_boosters)
    env.step(EnvAction.from_alias("REROLL_SHOP"))
    state = env.frame.state
    assert all(item.price > 0 for item in state.shop_jokers + state.shop_consumables)
    assert tuple(state.shop_boosters) == original_boosters
    cash = state.money
    env.step(EnvAction.from_alias("OPEN_PACK", {"slot": 0}))
    assert env.frame.state.money == cash
    env.step(EnvAction.from_alias("SKIP_PACK"))
    assert backend.run.tags == ["tag_coupon"]
    env.step(EnvAction.from_alias("END_SHOP"))
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == []
    assert all(item.price == 0 for item in env.frame.state.shop_boosters)


@pytest.mark.parametrize("tag,rarity,stream", [
    ("tag_uncommon", 2, "uta"),
    ("tag_rare", 3, "rta"),
])
def test_env_ppo_double_rarity_tag_replaces_main_slots_and_preserves_coupon_price(
    tag, rarity, stream,
):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.blind.tag_key = tag
    progression = run.require_blind_progression_state()
    progression.small_tag = tag
    progression.big_tag = "tag_economy"
    run.tags = ["tag_coupon", "tag_double"]
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.run.tags == ["tag_coupon", tag, tag]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    state = env.frame.state
    assert backend.run.tags == []
    assert len(state.shop_jokers) == 2
    assert len({item.center_key for item in state.shop_jokers}) == 2
    assert not state.shop_consumables
    assert all(item.rarity == rarity and item.price == 0 for item in state.shop_jokers)
    assert all(item.coupon_original_price > 0 for item in state.shop_jokers)
    nodes = backend.run.rng.nodes
    assert {f"Joker{rarity}{stream}1", f"edi{stream}1", "etperpoll1"} <= nodes.keys()
    assert "cdt1" not in nodes
    assert f"rarity1{stream}" not in nodes

    env.restore(env.serialize())
    env.step(EnvAction.from_alias("REROLL_SHOP"))
    assert "cdt1" in backend.run.rng.nodes
    state = env.frame.state
    assert all(item.price > 0 for item in state.shop_jokers + state.shop_consumables)


def test_env_ppo_rarity_tags_keep_order_and_preserve_unused_copy_for_reroll():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.joker_generation_pools["2"] = []
    run.tags = ["tag_uncommon", "tag_rare", "tag_uncommon"]

    env.step(EnvAction.from_alias("SELECT_BLIND"))
    fallback, rare = env.frame.state.shop_jokers
    assert (fallback.center_key, fallback.rarity, fallback.base_cost, fallback.price) == (
        "j_joker", 1, 2, 0,
    )
    assert rare.rarity == 3 and rare.price == 0
    assert backend.run.tags == ["tag_uncommon"]

    env.step(EnvAction.from_alias("REROLL_SHOP"))
    fallback = env.frame.state.shop_jokers[0]
    assert (fallback.center_key, fallback.rarity, fallback.price) == ("j_joker", 1, 0)
    assert backend.run.tags == []
    assert "cdt1" in backend.run.rng.nodes


@pytest.mark.parametrize("tag,edition,surcharge", [
    ("tag_foil", "Foil", 2),
    ("tag_holo", "Holographic", 3),
    ("tag_polychrome", "Polychrome", 5),
    ("tag_negative", "Negative", 5),
])
@pytest.mark.parametrize(("rarity_tag", "rarity", "centers"), [
    ("tag_uncommon", 2, ("j_hologram", "j_castle")),
    ("tag_rare", 3, ("j_dna", "j_obelisk")),
])
def test_env_ppo_double_edition_tag_modifies_forced_shop_jokers(
    tag, edition, surcharge, rarity_tag, rarity, centers,
):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.blind.tag_key = tag
    progression = run.require_blind_progression_state()
    progression.small_tag = tag
    progression.big_tag = "tag_economy"
    run.tags = [rarity_tag, rarity_tag, "tag_double"]

    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.run.tags == [rarity_tag, rarity_tag, tag, tag]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == []
    assert len(env.frame.state.shop_jokers) == 2
    for slot, item in enumerate(env.frame.state.shop_jokers):
        assert (item.rarity, item.edition, item.price) == (rarity, edition, 0)
        assert item.coupon_original_price == item.base_cost + surcharge
        assert EnvAction.from_alias("BUY_JOKER", {"slot": slot}) in env.legal_actions()

    offers = tuple(env.frame.state.shop_jokers)
    assert tuple(item.center_key for item in offers) == centers
    cash = backend.run.public.money
    for count, offer in enumerate(offers, 1):
        env.step(EnvAction.from_alias("BUY_JOKER", {"slot": 0}))
        env.restore(env.serialize())
        state = backend.run.public
        joker = state.jokers[-1]
        assert state.money == cash and backend.run.tags == []
        assert (joker.center, joker.edition, joker.cost) == (
            offer.center_key, edition, offer.base_cost + surcharge,
        )
        assert state.joker_slots == 5 + count * (edition == "Negative")

    if rarity == 2:
        from games.balatro.env.dna_copy import append_permanent_playing_card
        from dataclasses import replace

        copy = backend.run.copy()
        append_permanent_playing_card(copy, replace(copy.require_playing_card_order()[0], live_id=None))
        assert copy.public.jokers[0].x_mult == 1.25
        assert backend.run.public.jokers[0].x_mult == 1.0
        assert copy.public.jokers[1].suit == copy.castle_suit

    for count, offer in enumerate(offers, 1):
        env.step(EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
        cash += (offer.base_cost + surcharge) // 2
        assert backend.run.public.money == cash
        assert backend.run.public.joker_slots == 5 + (2 - count) * (edition == "Negative")
    assert not backend.run.public.jokers


@pytest.mark.parametrize("reverse", [False, True])
def test_empty_forced_pools_fall_back_without_reordering_edition_tags(reverse):
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_main_generation import generate_base_main_shop
    from games.balatro.env.transition import ShopTransitionEngine

    run = pristine_red_white_reset(1)
    run.public.phase = "SHOP"
    run.public.shop_active = run.public.shop_inflation_observed = True
    run.public.joker_generation_pools["2"] = []
    run.public.joker_generation_pools["3"] = []
    run.tags = ["tag_foil", "tag_rare", "tag_negative", "tag_uncommon", "tag_holo"]
    before = run.serialize()
    shop = generate_base_main_shop(run).run
    assert run.serialize() == before
    assert shop.tags == ["tag_holo"]
    assert [(item.center_key, item.rarity, item.edition, item.price, item.coupon_original_price)
            for item in shop.public.shop_jokers] == [
        ("j_joker", 1, "Foil", 0, 4), ("j_joker", 1, "Negative", 0, 7),
    ]
    assert {"Joker3rta1", "Joker2uta1"} <= shop.rng.nodes.keys()
    for slot in (int(reverse), 0):
        shop = ShopTransitionEngine().step(shop, EnvAction.from_alias("BUY_JOKER", {"slot": slot}))
    assert shop.public.money == run.public.money
    assert shop.public.joker_slots == 6
    assert [joker.edition for joker in shop.public.jokers] == (
        ["Negative", "Foil"] if reverse else ["Foil", "Negative"]
    )
    assert shop.tags == ["tag_holo"]


def test_env_ppo_edition_tags_wait_for_unedited_jokers_and_keep_order_on_reroll():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=14)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    backend.run.tags = ["tag_holo", "tag_foil"]
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.tags == ["tag_holo", "tag_foil"]
    assert len(env.frame.state.shop_consumables) == 1
    (natural,) = env.frame.state.shop_jokers
    assert (natural.center_key, natural.edition, natural.price) == ("j_space", "Foil", 7)

    env.restore(env.serialize())
    env.step(EnvAction.from_alias("REROLL_SHOP"))
    assert backend.run.tags == []
    assert [
        (item.center_key, item.edition, item.price)
        for item in env.frame.state.shop_jokers
    ] == [("j_credit_card", "Holographic", 0), ("j_gift", "Foil", 0)]


def test_env_ppo_buffoon_tag_resolves_double_pack_after_two_picks():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.blind.tag_key = progression.small_tag = "tag_buffoon"
    progression.big_tag = "tag_economy"
    run.tags = ["tag_double", "tag_juggle"]
    run.public.shop_inflation_observed = True
    cash = run.public.money

    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert env.frame.state.phase == "BUFFOON_PACK"
    assert backend.run.tags == ["tag_juggle", "tag_buffoon"]
    assert backend.run.generated_center_discovered("p_buffoon_mega_1")
    assert env.frame.pack_choices_remaining == 2
    assert [item.center_key for item in env.frame.pack_choices] == [
        "j_blue_joker", "j_sixth_sense", "j_lusty_joker", "j_ceremonial",
    ]
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 3}) not in env.legal_actions()
    assert env.frame.state.money == cash
    env.restore(env.serialize())

    first = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    env.step(first)
    assert env.frame.pack_choices_remaining == 1
    assert [item.center_key for item in env.frame.pack_choices] == [
        "j_sixth_sense", "j_lusty_joker", "j_ceremonial",
    ]
    assert backend.run.tags == ["tag_juggle", "tag_buffoon"]
    env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1}))
    assert env.frame.pack_choices_remaining == 2
    assert backend.run.tags == ["tag_juggle"]
    assert len(env.frame.pack_choices) == 4
    assert [joker.center for joker in env.frame.state.jokers] == ["j_blue_joker", "j_lusty_joker"]

    env.step(EnvAction.from_alias("SKIP_PACK"))
    assert env.frame.state.phase == "BLIND_SELECT"
    assert env.frame.state.blind.type is BlindType.BIG
    assert env.frame.state.money == cash
    assert backend.run.tags == ["tag_juggle"]


def test_env_ppo_standard_tag_retains_two_picks_and_queues_its_double():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=3)
    run = backend.run
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.blind.tag_key = progression.small_tag = "tag_standard"
    progression.big_tag = "tag_economy"
    run.tags = ["tag_double"]
    run.public.shop_inflation_observed = True
    cash = run.public.money

    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert env.frame.state.phase == "STANDARD_PACK"
    assert env.frame.pack_choices_remaining == 2
    assert len(env.frame.pack_choices) == 5
    assert backend.run.tags == ["tag_standard"]
    assert backend.run.generated_center_discovered("p_standard_mega_1")
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1}) in env.legal_actions()
    env.restore(env.serialize())

    for index, rank in ((3, "6"), (2, "7")):
        env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index}))
        state = backend.run.public
        added = state.owned_deck[-1]
        assert backend.run.draw_pile[0] is backend.run.require_playing_card_order()[-1] is added
        assert sum(card is added for card in state.deck) == 1
        assert {id(c) for c in state.deck} == {id(c) for c in backend.run.draw_pile}
        assert added.rank == rank
        assert added.played_this_ante_observed and not added.played_this_ante
        env.restore(env.serialize())

    assert env.frame.pack_choices_remaining == 2
    assert len(env.frame.pack_choices) == 5
    assert backend.run.tags == []
    env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 4}))
    assert env.frame.pack_choices_remaining == 1
    env.step(EnvAction.from_alias("SKIP_PACK"))
    assert env.frame.state.phase == "BLIND_SELECT"
    assert env.frame.state.blind.type is BlindType.BIG
    assert env.frame.state.money == cash
    assert len(backend.run.require_playing_card_order()) == 55


@pytest.mark.parametrize(("seed", "slot", "enhancement", "edition", "seal"), [
    (36, 1, "Bonus", None, None), (6, 3, "Mult", None, None),
    (4, 4, None, "Foil", None), (9, 4, None, "Holographic", None),
    ("POLY-11", 3, None, "Polychrome", None),
    (3, 0, "Steel", None, None), (12, 1, None, None, "Red"),
    (4, 2, None, None, "Gold"),
    (14, 0, None, None, "Blue"),
    (1, 4, None, None, "Purple"),
    (14, 4, "Wild", None, None),
    (1, 0, "Glass", None, "Red"),
    (5, 3, "Lucky", None, None),
    (3, 4, "Stone", None, None),
    (3, 1, "Stone", "Foil", "Gold"),
])
def test_env_ppo_standard_tag_picks_supported_modifiers(seed, slot, enhancement, edition, seal):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=seed)
    run = backend.run
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.blind.tag_key = progression.small_tag = "tag_standard"
    progression.big_tag = "tag_economy"
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert env.frame.pack_choices[slot].enhancement == enhancement
    assert env.frame.pack_choices[slot].edition == edition
    assert env.frame.pack_choices[slot].seal == seal
    env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": slot}))
    env.step(EnvAction.from_alias("SKIP_PACK"))
    env.restore(env.serialize())
    assert backend.run.require_playing_card_order()[-1].enhancement == enhancement
    assert backend.run.require_playing_card_order()[-1].edition == edition
    assert backend.run.require_playing_card_order()[-1].seal == seal
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert backend.run.require_playing_card_order()[-1].enhancement == enhancement
    assert backend.run.require_playing_card_order()[-1].edition == edition
    assert backend.run.require_playing_card_order()[-1].seal == seal


def _acquire_standard_tag_stone(seed, index, edition, seal):
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.select_blind import select_blind_exact

    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=seed)
    run = backend.run
    run.public.shop_inflation_observed = True
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.blind.tag_key = progression.small_tag = "tag_standard"
    progression.big_tag = "tag_economy"
    env.step(EnvAction.from_alias("SKIP_BLIND"))

    offer = backend.run.pack_choices[index]
    assert offer.is_stone and offer.edition == edition and offer.seal == seal
    assert env.frame.pack_choices[index].rank == env.frame.pack_choices[index].suit == "?"
    assert env.frame.pack_choices[index].edition == edition
    assert env.frame.pack_choices[index].seal == seal
    env.step(EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": index}))
    env.step(EnvAction.from_alias("SKIP_PACK"))
    assert "j_stone" in {record["key"] for record in env.frame.observation().joker_generation_pools["2"]}
    env.restore(env.serialize())
    assert "j_stone" in {record["key"] for record in env.frame.observation().joker_generation_pools["2"]}
    assert env.frame.state.joker_generation_pools["1"] is not backend.run.public.joker_generation_pools["1"]
    dealt = select_blind_exact(activate_selected_blind_progression(backend.run))
    stone = dealt.require_playing_card_order()[-1]
    assert stone.is_stone and stone.edition == edition and stone.seal == seal
    assert (stone.rank, stone.suit) == (offer.rank, offer.suit)
    return dealt, next(i for i, card in enumerate(dealt.public.hand) if card is stone)


@pytest.mark.parametrize(
    ("seed", "index", "edition", "seal", "score", "payout"),
    [
        (37, 2, None, None, 55, 0),
        (336, 3, "Foil", None, 105, 0),
        (871, 3, "Holographic", None, 605, 0),
        (3299, 3, "Polychrome", None, 82, 0),
        (161, 0, None, "Gold", 55, 3),
        (251, 1, None, "Red", 105, 0),
        (1489, 3, "Foil", "Red", 205, 0),
    ],
)
def test_env_ppo_standard_tag_acquires_stone_and_scores_it_next_blind(seed, index, edition, seal, score, payout):
    from games.balatro.env.play_transition import apply_supported_ordinary_play

    dealt, visible_index = _acquire_standard_tag_stone(seed, index, edition, seal)
    result = apply_supported_ordinary_play(dealt, (visible_index,))

    assert result.public.score == score
    assert result.public.money == dealt.public.money + payout
    assert result.public.discard_pile[-1] is result.require_playing_card_order()[-1]


def test_env_ppo_standard_tag_acquires_purple_stone_and_discards_it():
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    dealt, index = _acquire_standard_tag_stone(43, 4, None, "Purple")
    expected = generate_held_tarot(dealt, key_append="8ba")
    result = apply_supported_tactical_discard(dealt, (index,))

    assert len(result.public.consumables) == 1
    assert result.public.consumables == expected.public.consumables
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert result.discard_pile[-1] is result.require_playing_card_order()[-1]


def test_env_ppo_standard_tag_acquires_blue_stone_and_holds_it_at_round_end():
    from games.balatro.env.play_transition import apply_supported_ordinary_play
    from games.balatro.env.round_end import apply_round_end_blue_seals

    dealt, index = _acquire_standard_tag_stone(1115, 0, None, "Blue")
    dealt.public.hand_levels["HIGH_CARD"] = 1000
    other_index = 1 if index == 0 else 0
    cleared = apply_supported_ordinary_play(dealt, (other_index,))
    assert cleared.public.phase == "ROUND_EVAL"
    assert any(card is cleared.require_playing_card_order()[-1] for card in cleared.public.hand)

    result = apply_round_end_blue_seals(cleared)

    assert [card.center_key for card in result.public.consumables] == ["c_pluto"]
    assert result.rng_snapshot() == cleared.rng_snapshot()


@pytest.mark.parametrize("slots", [0, 1, 2])
def test_env_ppo_purple_discard_uses_eight_ball_stream_with_capacity(slots):
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(24)
    run.public.shop_inflation_observed = True
    run = select_blind_exact(activate_selected_blind_progression(run))
    run.public.consumable_slots = slots
    for card in run.public.hand[:3]:
        card.seal = "Purple"
    run.public.hand[1].debuffed = True

    expected = run
    for _ in range(slots):
        expected = generate_held_tarot(expected, key_append="8ba")
    result = apply_supported_tactical_discard(run, (2, 1, 0))

    assert result.public.consumables == expected.public.consumables
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert len(result.public.consumables) == slots
    assert len(result.public.hand) == 8
    assert run.public.consumables == []


def test_env_ppo_stone_purple_seal_generates_tarot_on_discard():
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.shop_consumable_generation_state import generate_held_tarot
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(24)
    run.public.shop_inflation_observed = True
    dealt = select_blind_exact(activate_selected_blind_progression(run))
    stone = dealt.public.hand[0]
    stone.enhancement = "Stone"
    stone.seal = "Purple"
    expected = generate_held_tarot(dealt, key_append="8ba")

    result = apply_supported_tactical_discard(dealt, (0,))

    assert result.public.consumables == expected.public.consumables
    assert len(result.public.consumables) == 1
    assert result.rng_snapshot() == expected.rng_snapshot()
    (discarded,) = result.discard_pile
    assert discarded.is_stone and discarded.seal == "Purple"
    assert any(card is discarded for card in result.require_playing_card_order())


def test_env_ppo_purple_glass_discard_resamples_a_duplicate_without_a_shatter_roll():
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.consumable_centers import VANILLA_TAROT_CENTER_ORDER
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(11)
    run.public.shop_inflation_observed = True
    dealt = select_blind_exact(activate_selected_blind_progression(run))
    for card in dealt.public.hand[:2]:
        card.enhancement = "Glass"
        card.seal = "Purple"
    unfiltered = dealt.copy()
    for _ in range(2):
        index = unfiltered.rng.pseudorandom_element_index(len(VANILLA_TAROT_CENTER_ORDER), "Tarot8ba1")
        assert VANILLA_TAROT_CENTER_ORDER[index] == "c_justice"

    result = apply_supported_tactical_discard(dealt, (0, 1))

    assert [card.center_key for card in result.public.consumables] == ["c_justice", "c_strength"]
    assert set(result.rng.nodes) - set(dealt.rng.nodes) == {"Tarot8ba1", "Tarot8ba1_resample2"}
    assert len(result.discard_pile) == 2 and all(card.is_glass for card in result.discard_pile)
    assert len(result.public.owned_deck) == 52
    assert result.removed_original_cards == ()

    snapshot = serialize_headless_run_state(result)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    assert restored.public.consumables == result.public.consumables
    assert restored.public.consumable_generation_pools == result.public.consumable_generation_pools
    snapshot["public"]["consumables"][0]["fields"]["center_key"] = "c_pluto"
    with pytest.raises(HeadlessTransitionError, match="invalid held consumable snapshot metadata"):
        restore_headless_run_state(snapshot)
    snapshot["public"]["consumables"][0]["fields"]["center_key"] = "c_magician"
    with pytest.raises(HeadlessTransitionError, match="disagrees with discovery authority"):
        restore_headless_run_state(snapshot)
    snapshot["public"]["consumables"][0]["fields"]["center_key"] = "c_justice"
    snapshot["public"]["consumable_slots"] = 1
    with pytest.raises(HeadlessTransitionError, match="invalid held consumable snapshot capacity"):
        restore_headless_run_state(snapshot)


def test_env_ppo_purple_seal_tarot_can_be_used_after_snapshot_restore():
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.consumable_use import ConsumableTransitionEngine
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
    from games.balatro.env.tactical_transition import apply_supported_tactical_discard

    run = pristine_red_white_reset(27)
    run.public.shop_inflation_observed = True
    dealt = select_blind_exact(activate_selected_blind_progression(run))
    dealt.public.hand[0].seal = "Purple"
    discarded = apply_supported_tactical_discard(dealt, (0,))
    assert [item.center_key for item in discarded.public.consumables] == ["c_hermit"]
    assert "c_hermit" not in {record["key"] for record in discarded.public.consumable_generation_pools["Tarot"]}
    restored = restore_headless_run_state(serialize_headless_run_state(discarded))
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    engine = ConsumableTransitionEngine()

    used = engine.step(restored, action)

    assert used.public.money == 8
    assert used.public.consumables == []
    assert used.consumable_usage_counts == {"c_hermit": 1}
    assert "c_hermit" in {record["key"] for record in used.public.consumable_generation_pools["Tarot"]}
    assert used.rng_snapshot() == discarded.rng_snapshot()
    assert serialize_headless_run_state(used) == serialize_headless_run_state(engine.step(discarded, action))


def test_env_ppo_held_stone_blue_seal_generates_last_hand_planet():
    from games.balatro.env.round_end import apply_round_end_blue_seals

    run = pristine_red_white_reset(24)
    run.public.shop_inflation_observed = True
    run.public.last_played_hand = "PAIR"
    stone = run.require_playing_card_order()[0]
    stone.enhancement = "Stone"
    stone.seal = "Blue"
    run.public.hand = [stone]

    result = apply_round_end_blue_seals(run)

    assert [card.center_key for card in result.public.consumables] == ["c_mercury"]
    assert result.rng_snapshot() == run.rng_snapshot()
    (held,) = result.public.hand
    assert held.is_stone and held.seal == "Blue"


def test_env_ppo_hook_forced_discards_create_purple_seal_tarots():
    backend = PPOHeadlessBackend(_FiveCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=24)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    for _ in range(2):
        env.step(EnvAction.from_alias("SELECT_BLIND"))
        env.step(EnvAction.from_alias("END_SHOP"))
    assert env.frame.state.boss_name == "The Hook"
    for card in backend.run.require_playing_card_order():
        card.seal = "Purple"
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert len(env.frame.state.consumables) == 2
    assert all(item.card_type == "Tarot" for item in env.frame.state.consumables)
    assert "Tarot8ba1" in backend.run.rng.nodes
    # Three rounds with no voluntary discards. The Hook does not spend any.
    assert backend.run.unused_discards == 12


@pytest.mark.parametrize(("key", "payout"), [("tag_handy", 1), ("tag_garbage", 4)])
def test_counter_tag_pays_from_actual_completed_blind_and_restores(key, payout):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=24)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    backend.run.blind_progression_state.big_tag = key
    env.step(EnvAction.from_alias("SELECT_BLIND"))
    assert (backend.run.hands_played, backend.run.unused_discards) == (1, 4)
    env.step(EnvAction.from_alias("END_SHOP"))
    env.restore(env.serialize())
    assert env.frame.offered_tag_payout == payout
    cash = env.frame.state.money
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert env.frame.state.money == cash + payout
    assert env.frame.offered_tag_payout is None
    assert (backend.run.hands_played, backend.run.unused_discards) == (1, 4)


def test_opening_choices_and_pending_tag_counts_are_policy_visible():
    from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA, TAG_KEYS

    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    before = backend.run.rng_snapshot()
    assert env.frame.state.blind.tag_key == "tag_juggle"
    values = dict(zip(PUBLIC_OBSERVATION_SCHEMA.feature_names, env.frame.encoded_observation().values, strict=True))
    assert values["tags.upcoming_big"] == TAG_KEYS.index("tag_double") + 1
    env.restore(env.serialize())
    env.step(EnvAction.from_alias("SKIP_BLIND"))
    assert env.frame.state.blind.tag_key == "tag_double"
    values = dict(zip(PUBLIC_OBSERVATION_SCHEMA.feature_names, env.frame.encoded_observation().values, strict=True))
    assert values["tags.upcoming_big"] == 0 and values["tags.pending.tag_juggle"] == 1
    assert backend.run.rng_snapshot() == before


def test_env_ppo_double_voucher_tag_publishes_and_restores_extra_slots():
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    env = BalatroHeadlessEnvironment(backend)
    env.reset(seed=1)
    run = backend.run
    run.public.hand_levels["HIGH_CARD"] = 1000
    run.public.blind.tag_key = "tag_voucher"
    progression = run.require_blind_progression_state()
    progression.small_tag = "tag_voucher"
    progression.big_tag = "tag_economy"
    run.tags = ["tag_double", "tag_double"]
    skip = EnvAction.from_alias("SKIP_BLIND")
    assert skip in env.legal_actions()
    env.step(skip)
    assert backend.run.tags == ["tag_voucher"] * 3
    env.step(EnvAction.from_alias("SELECT_BLIND"))

    keys = [item.center_key for item in env.frame.state.shop_vouchers]
    assert len(keys) == len(set(keys)) == 4
    assert backend.run.tags == []
    encoded = env.frame.encoded_observation()
    env.restore(env.serialize())
    assert env.frame.encoded_observation() == encoded
    for slot in (1, 2):
        assert encoded.values[3341 + 8 * (slot - 1)] == 1.0
    from games.balatro.env.observation_encoding import PUBLIC_OBSERVATION_SCHEMA
    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    assert encoded.values[names.index("shop.vouchers.3.present")] == 1
    extra = next(
        action for action in env.legal_actions()
        if action.alias == "BUY_VOUCHER" and action.payload()["slot"] > 0
    )
    key = keys[extra.payload()["slot"]]
    env.step(extra)
    assert key in env.frame.state.vouchers
    assert key not in [item.center_key for item in env.frame.state.shop_vouchers]


@pytest.mark.parametrize("skip", [False, True])
def test_seed_two_pillar_history_and_shop_progression_across_restored_choices(skip):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    backend.reset(seed=2)
    backend.run.public.hand_levels["HIGH_CARD"] = 1000

    def step(alias):
        restored = PPOHeadlessBackend(_OneCardTacticalPolicy())
        restored.restore(backend.serialize())
        assert restored.legal_actions() == backend.legal_actions()
        action = EnvAction.from_alias(alias)
        assert action in restored.legal_actions()
        actual = backend.step(action)
        replay = restored.step(action)
        assert actual.reward == replay.reward
        assert backend.serialize() == restored.serialize()
        assert actual.frame.encoded_observation() == replay.frame.encoded_observation()
        return actual.frame.state

    for number, cash in enumerate((10, 19), 1):
        if skip:
            choice = step("SKIP_BLIND")
            assert choice.money == 4 and choice.round == 0
            assert not any(c.played_this_ante for c in backend.run.require_playing_card_order())
        else:
            shop = step("SELECT_BLIND")
            assert (shop.phase, shop.round, shop.money) == ("SHOP", number, cash)
            choice = step("END_SHOP")
            assert any(c.played_this_ante for c in backend.run.require_playing_card_order())
        assert choice.phase == "BLIND_SELECT" and choice.ante == 1
    assert choice.boss_name == "The Pillar"
    assert backend.run.tags == (["tag_d_six", "tag_investment"] if skip else [])
    before = backend.serialize()
    with pytest.raises(HeadlessTransitionError, match="illegal backend action"):
        backend.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.serialize() == before
    shop = step("SELECT_BLIND")
    assert (shop.phase, shop.ante, shop.round) == ("SHOP", 2, 1 if skip else 3)
    assert shop.money == (37 if skip else 30)
    assert not backend.run.tags
    assert not any(c.played_this_ante or c.debuffed for c in backend.run.require_playing_card_order())
    small = step("END_SHOP")
    assert small.phase == "BLIND_SELECT" and small.ante == 2 and small.boss_name is None


@pytest.mark.parametrize("big", [False, True])
@pytest.mark.parametrize("ante", [1, 2])
@pytest.mark.parametrize("key,phase", [
    ("tag_charm", "TAROT_PACK"), ("tag_meteor", "PLANET_PACK"),
    ("tag_buffoon", "BUFFOON_PACK"), ("tag_standard", "STANDARD_PACK"),
    ("tag_ethereal", "SPECTRAL_PACK"),
])
def test_tag_pack_preserves_exact_choice_and_private_deck(ante, big, key, phase):
    backend = PPOHeadlessBackend(_OneCardTacticalPolicy())
    backend.reset(seed=25 if ante == 1 else 2)
    action = EnvAction.from_alias
    backend.run.public.hand_levels["HIGH_CARD"] = 1000
    if ante == 2:
        for alias in ("SKIP_BLIND", "SKIP_BLIND", "SELECT_BLIND", "END_SHOP"):
            backend.step(action(alias))
    if big:
        backend.step(action("SELECT_BLIND"))
        backend.step(action("END_SHOP"))
    run = backend.run
    progress = run.require_blind_progression_state()
    run.public.blind.tag_key = key
    if big:
        progress.big_tag = key
    else:
        progress.small_tag, progress.big_tag = key, "tag_voucher"
    assert run.public.shop_inflation_observed and run.public.shop_inflation == 0
    assert len(run.draw_pile) == 52
    tail = {(c.rank, c.suit) for c in run.draw_pile[-8:]}
    if ante == 1 and not big:
        assert tail == {("8", "Hearts"), ("A", "Hearts"), ("7", "Hearts"), ("8", "Diamonds"),
                        ("Q", "Hearts"), ("Q", "Clubs"), ("4", "Diamonds"), ("6", "Hearts")}
    if key in ("tag_charm", "tag_meteor") or (key == "tag_ethereal" and ante == 1):
        before = backend.serialize()
        assert action("SKIP_BLIND") not in backend.legal_actions()
        assert backend.serialize() == before
        if key == "tag_ethereal":
            return
        run.tag_pack_variants = ((key, 2),)
    backend.restore(backend.serialize())
    opened = backend.step(action("SKIP_BLIND")).frame
    assert opened.state.phase == phase
    from games.balatro.env.action_encoding import action_from_index

    legal = backend.legal_actions()
    mask = legal_action_mask(legal)
    assert {action_from_index(i) for i, allowed in enumerate(mask.values) if allowed} == set(legal)
    assert action("SKIP_PACK") in legal
    assert action("SKIP_BLIND") not in legal and action("SELECT_BLIND") not in legal
    private = backend.run.copy()
    private.draw_pile.reverse()
    other = PPOHeadlessBackend(_OneCardTacticalPolicy())
    snapshot = backend.serialize()
    snapshot["run"] = private.serialize()
    assert other.restore(snapshot).encoded_observation() == opened.encoded_observation()
    assert other.legal_actions() == legal
    if phase in ("TAROT_PACK", "SPECTRAL_PACK"):
        assert {(c.rank, c.suit) for c in opened.state.hand} == tail
    restored = PPOHeadlessBackend(_OneCardTacticalPolicy())
    assert restored.restore(backend.serialize()).encoded_observation() == opened.encoded_observation()
    assert restored.legal_actions() == backend.legal_actions()
    for path in (backend, restored):
        choice = path.step(action("SKIP_PACK")).frame.state
        assert choice.phase == "BLIND_SELECT" and choice.ante == ante
        assert choice.money == run.public.money
        assert choice.boss_name == (progress.boss_name if big else None)
        assert not choice.hand and len(path.run.draw_pile) == 52
        assert path.run.skips == run.skips + 1
        assert action("SELECT_BLIND") in path.legal_actions()
    assert restored.serialize() == backend.serialize()
