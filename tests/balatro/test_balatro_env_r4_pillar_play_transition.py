import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import start_supported_pillar
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.serialization import serialize_headless_run_state
from games.balatro.env.tactical_transition import apply_supported_tactical_discard
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.juggler import JugglerJoker
from games.balatro.scoring import BalatroScorer
from games.balatro.state import BalatroState


def _pillar_run(*, seed="R4-PILLAR", requirement=99_999, mark_all=False, juggler=False, marked_card=None):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 3
    state.round = 6
    state.blind = Blind(BlindType.BOSS, requirement=requirement, reward=5)
    state.boss_name = "The Pillar"
    if juggler:
        joker = JugglerJoker()
        joker.center = "j_juggler"
        state.jokers = [joker]
        state.hand_size = 9
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed=seed)
    for card in run.require_playing_card_order():
        card.played_this_ante_observed = True
        card.played_this_ante = mark_all or (card.rank, card.suit) == marked_card
    return start_supported_pillar(run)


def test_env_r4_pillar_play_and_discard_maintain_juggler_capacity():
    run = _pillar_run(juggler=True)
    assert len(run.public.hand) == 9

    played = apply_supported_ordinary_play(run, (0,))
    discarded = apply_supported_tactical_discard(run, (0,))

    assert len(played.public.hand) == played.public.hand_size == 9
    assert len(discarded.public.hand) == discarded.public.hand_size == 9


def test_env_r4_pillar_play_scores_hand_base_but_not_debuffed_card_chips():
    run = _pillar_run(mark_all=True)
    rng_before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == 5
    assert result.public.hands_remaining == 3
    assert result.public.phase == "SELECTING_HAND"
    assert result.public.discard_pile[-1].debuffed is True
    assert result.public.discard_pile[-1].played_this_ante is True
    assert result.rng_snapshot() == rng_before
    assert run.public.score == 0
    assert run.public.hands_remaining == 4


def test_env_r4_pillar_dna_copy_and_subsequent_play_keep_original_debuff_authority():
    run = _pillar_run()
    dna = DNAJoker()
    dna.center = "j_dna"
    run.public.jokers = [dna]
    first = apply_supported_ordinary_play(run, (0,))
    copied = first.public.hand[-1]
    assert copied.played_this_ante and not copied.debuffed
    assert copied is first.require_playing_card_order()[-1]

    later = apply_supported_ordinary_play(first, (len(first.public.hand) - 1,))

    assert len(later.public.owned_deck) == 53
    assert later.public.discard_pile[-1].played_this_ante
    assert not later.public.discard_pile[-1].debuffed


def test_env_r4_pillar_accepts_newly_played_clean_history_only_after_discard_movement():
    run = _pillar_run(seed="R4-PILLAR-NEW")
    first = run.public.hand[0]
    first_score = 5 + BalatroScorer.RANK_CHIPS[first.rank]

    after_first = apply_supported_ordinary_play(run, (0,))
    assert after_first.public.discard_pile[-1].played_this_ante is True
    assert after_first.public.discard_pile[-1].debuffed is False

    second = after_first.public.hand[0]
    result = apply_supported_ordinary_play(after_first, (0,))

    assert result.public.score == (
        first_score + 5 + BalatroScorer.RANK_CHIPS[second.rank]
    )
    assert result.public.hands_remaining == 2


@pytest.mark.parametrize(
    "history, debuffed, message",
    [
        (False, True, "debuff outside owned Ante history"),
        (True, False, "incomplete active history debuffs"),
    ],
)
def test_env_r4_pillar_rejects_inconsistent_active_debuff_state_atomically(
    history,
    debuffed,
    message,
):
    run = _pillar_run(seed=f"R4-PILLAR-BAD-{history}-{debuffed}")
    run.public.hand[0].played_this_ante = history
    run.public.hand[0].debuffed = debuffed
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match=message):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


@pytest.mark.parametrize(("played_before", "expected_score"), [(False, 55), (True, 5)])
def test_env_r4_pillar_stone_scores_when_clean_and_loses_bonus_when_played_this_ante(
    played_before, expected_score
):
    baseline = _pillar_run(seed="R4-PILLAR-STONE")
    target = baseline.public.hand[0]

    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 3
    state.round = 6
    state.blind = Blind(BlindType.BOSS, requirement=99_999, reward=5)
    state.boss_name = "The Pillar"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    run = HeadlessRunState(public=state, seed="R4-PILLAR-STONE")
    for card in run.require_playing_card_order():
        card.played_this_ante_observed = True
        card.played_this_ante = played_before and (card.rank, card.suit) == (target.rank, target.suit)
        if (card.rank, card.suit) == (target.rank, target.suit):
            card.enhancement = "Stone"
    dealt = start_supported_pillar(run)
    stone_index = next(i for i, c in enumerate(dealt.public.hand) if c.is_stone)
    assert dealt.public.hand[stone_index].debuffed is played_before

    result = apply_supported_ordinary_play(dealt, (stone_index,))

    assert result.public.score == expected_score
    assert result.public.discard_pile[-1].is_stone is True
    assert result.public.discard_pile[-1].played_this_ante is True
    assert result.public.discard_pile[-1].debuffed is played_before

@pytest.mark.parametrize(("identity", "score"), [(("6", "Spades"), 22), (("9", "Hearts"), 28)])
def test_env_r4_pillar_original_glass_shatter_preserves_survivor_debuff_history(identity, score):
    from games.balatro.env.serialization import restore_headless_run_state

    run = _pillar_run(seed=12, marked_card=("A", "Spades"))
    order = run.require_playing_card_order()
    index = next(i for i, card in enumerate(run.public.hand) if (card.rank, card.suit) == identity)
    glass = run.public.hand[index]
    glass.enhancement = "Glass"
    position = next(i for i, card in enumerate(order) if card is glass)
    predeal, created = run.pillar_debuff_snapshot

    played = apply_supported_ordinary_play(run, (index,))

    assert played.public.score == score
    assert played.removed_original_cards == (identity,)
    assert played.pillar_debuff_snapshot == (predeal[:position] + predeal[position + 1:], created)
    snapshot = serialize_headless_run_state(played)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    ace = next(card for card in restored.require_playing_card_order() if (card.rank, card.suit) == ("A", "Spades"))
    assert ace.debuffed and ace.played_this_ante
