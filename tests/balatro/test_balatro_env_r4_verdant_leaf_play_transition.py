import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import start_supported_verdant_leaf
from games.balatro.env.boss_defeat import defeat_supported_boss
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.serialization import (
    restore_headless_run_state,
    serialize_headless_run_state,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _verdant_run(*, requirement=1):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 8
    state.round = 20
    state.blind = Blind(BlindType.BOSS, requirement=requirement, reward=8)
    state.boss_name = "Verdant Leaf"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    return start_supported_verdant_leaf(
        HeadlessRunState(public=state, seed="R4-VERDANT")
    )


def test_env_r4_verdant_scores_without_debuffed_card_chips_and_cleans_on_defeat():
    run = _verdant_run()
    snapshot = serialize_headless_run_state(run)
    restored = restore_headless_run_state(snapshot)

    result = apply_supported_ordinary_play(restored, (0,))
    defeated = defeat_supported_boss(result)

    assert all(card.debuffed for card in restored.require_playing_card_order())
    assert result.public.phase == "ROUND_EVAL"
    assert result.public.score == 5
    assert all(card.debuffed for card in result.require_playing_card_order())
    assert not any(card.debuffed for card in defeated.require_playing_card_order())
    assert serialize_headless_run_state(run) == snapshot


def test_env_r4_verdant_rejects_incomplete_all_card_debuff_atomically():
    run = _verdant_run(requirement=99_999)
    run.public.hand[0].debuffed = False
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="all-card debuff state"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


def test_env_r4_verdant_debuffs_stone_and_clears_on_defeat():
    baseline = _verdant_run()
    target = baseline.public.hand[0]
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 8
    state.round = 20
    state.blind = Blind(BlindType.BOSS, requirement=1, reward=8)
    state.boss_name = "Verdant Leaf"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed="R4-VERDANT")
    for card in run.require_playing_card_order():
        if (card.rank, card.suit) == (target.rank, target.suit):
            card.enhancement = "Stone"
    dealt = start_supported_verdant_leaf(run)
    stone_index = next(i for i, c in enumerate(dealt.public.hand) if c.is_stone)
    assert dealt.public.hand[stone_index].debuffed is True

    result = apply_supported_ordinary_play(dealt, (stone_index,))
    defeated = defeat_supported_boss(result)

    assert result.public.phase == "ROUND_EVAL"
    assert result.public.score == 5
    assert result.public.discard_pile[-1].is_stone is True
    assert result.public.discard_pile[-1].debuffed is True
    assert not any(card.debuffed for card in defeated.require_playing_card_order())
    assert any(card.is_stone for card in defeated.require_playing_card_order())


def _verdant_with_tarot(center):
    from games.balatro.env.blind_progression import BlindProgressionState
    from games.balatro.env.boss_selection import BOSS_KEY_BY_NAME
    from games.balatro.env.episode_backend import pristine_red_white_reset
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables

    run = pristine_red_white_reset(0)
    state = run.public
    state.ante = 8
    state.round = 20
    state.blind = Blind(BlindType.BOSS, requirement=100_000, reward=8)
    state.boss_name = "Verdant Leaf"
    state.blind_score = state.blind.requirement
    run.blind_progression_state = BlindProgressionState(
        small_status="Defeated", big_status="Defeated", boss_status="Current",
        blind_on_deck="Boss", blind_ante=8, boss_name=state.boss_name,
    )
    run.boss_selection_state.usage_counts[BOSS_KEY_BY_NAME[state.boss_name]] += 1
    state.shop_inflation_observed = state.shop_discount_percent_observed = True
    return start_supported_verdant_leaf(generate_forced_held_consumables(run, center))


@pytest.mark.parametrize("center,indices,face", [
    ("c_lovers", (0,), ("Q", "Hearts", "Wild")),
    ("c_tower", (0,), ("Q", "Hearts", "Stone")),
    ("c_empress", (0, 1), ("Q", "Hearts", "Mult")),
    ("c_strength", (0, 1), ("K", "Hearts", None)),
    ("c_world", (0, 1, 2), ("Q", "Spades", None)),
    ("c_death", (0, 3), ("9", "Hearts", None)),
    ("c_hanged_man", (0, 1), ("J", "Diamonds", None)),
])
def test_env_r4_verdant_held_tarot_keeps_all_survivors_debuffed(center, indices, face):
    from types import SimpleNamespace

    from games.balatro.actions import USE_CONSUMABLE, BalatroAction
    from games.balatro.env.tactical_transition import apply_planned_tactical_step_with_evidence

    run = _verdant_with_tarot(center)
    before = run.serialize()

    def decide(state):
        held = state.consumables[0]
        assert indices in held.target_groups
        assert not held.get_unscored_target_cards(state)
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=held, cards=[state.hand[i] for i in indices],
        ))

    result, evidence = apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))
    assert evidence.selected_hand_indices == indices
    assert all(c.debuffed for c in evidence.after.hand)
    restored = HeadlessRunState.restore(result.serialize())
    target = restored.public.hand[0]
    assert (target.rank, target.suit, target.enhancement) == face
    assert len(restored.require_playing_card_order()) == (50 if center == "c_hanged_man" else 52)
    assert all(c.debuffed for c in restored.require_playing_card_order())
    assert restored.consumable_usage_counts == {center: 1}
    assert restored.rng_snapshot() == run.rng_snapshot()
    played = apply_supported_ordinary_play(restored, (0,))
    assert played.public.score == 5
    assert all(c.debuffed for c in played.require_playing_card_order())
    restored.public.score = restored.public.blind.requirement - 1
    cleared = apply_supported_ordinary_play(restored, (0,))
    assert cleared.public.phase == "ROUND_EVAL"
    assert all(c.debuffed for c in cleared.require_playing_card_order())
    defeated = defeat_supported_boss(cleared)
    assert not any(c.debuffed for c in defeated.require_playing_card_order())
    assert run.serialize() == before


@pytest.mark.parametrize("problem", ["disabled", "debuff", "facing", "joker", "order"])
def test_env_r4_verdant_held_tarot_rejects_unsupported_context(problem):
    from games.balatro.env.consumable_use import expose_held_tarot_to_tactical_policy, use_held_targeted_tarot_exact
    from games.balatro.env.public_observation import public_observation_state
    from games.balatro.jokers.banner import BannerJoker

    run = _verdant_with_tarot("c_lovers")
    if problem == "disabled":
        run.public.blind.disabled = True
    elif problem == "debuff":
        run.draw_pile[0].debuffed = False
    elif problem == "facing":
        run.public.hand[0].facing_observed = False
    elif problem == "joker":
        run.public.jokers.append(BannerJoker())
    else:
        run.playing_card_order = None
    view = public_observation_state(run.public)
    original = view.consumables[0]
    expose_held_tarot_to_tactical_policy(run, view)
    if problem == "facing":
        assert (0,) not in getattr(view.consumables[0], "target_groups", ())
    else:
        assert view.consumables[0] is original
    with pytest.raises(HeadlessTransitionError):
        use_held_targeted_tarot_exact(run, 0, (0,))
    assert not run.consumable_usage_counts
    assert run.public.hand[0].enhancement is None
