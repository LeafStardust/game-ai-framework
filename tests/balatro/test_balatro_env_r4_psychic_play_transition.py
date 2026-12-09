from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.deal import deal_supported_round_start, retain_original_suit_nominals
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.transition import HeadlessRunState
from games.balatro.hand import PokerHand
from games.balatro.state import BalatroState


def _psychic_run(*, seed: str, requirement: int = 9999, stone: bool = False) -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.blind = Blind(BlindType.BOSS, requirement, reward=5)
    state.boss_name = "The Psychic"
    state.hands_remaining = 4
    run = HeadlessRunState(public=state, seed=seed)
    if stone:
        order = run.require_playing_card_order()
        state.owned_deck = list(order)
        retain_original_suit_nominals(order, run.removed_base_six_suits)
        king = next(card for card in order if (card.rank, card.suit) == ("K", "Hearts"))
        king.enhancement = "Stone"
    return deal_supported_round_start(run)


def test_env_r4_psychic_under_five_card_play_is_legal_and_scores_zero():
    run = _psychic_run(seed="R4-PSYCHIC-ZERO")
    before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == 0
    assert result.public.hands_remaining == 3
    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == result.public.hand_size == 8
    assert len(result.public.discard_pile) == 1
    assert result.rng_snapshot() == before
    assert run.public.score == 0
    assert run.public.hands_remaining == 4
    assert run.public.discard_pile == []


def test_env_r4_psychic_exact_five_card_play_scores_normally_and_can_clear():
    run = _psychic_run(seed="R4-PSYCHIC-CLEAR", requirement=1)

    result = apply_supported_ordinary_play(run, range(5))

    assert result.public.score >= result.public.blind.requirement
    assert result.public.hands_remaining == 3
    assert result.public.phase == "ROUND_EVAL"
    assert len(result.public.hand) == 3
    assert len(result.public.discard_pile) == 5
    assert result.played_pile == []


def test_env_r4_cumulative_tag_counters_count_zero_chip_play_and_successful_round():
    run = _psychic_run(seed="R4-PSYCHIC-TAG-COUNTERS", requirement=1)
    run.hands_played = 4
    run.unused_discards = 5
    run.public.discards_remaining = 2

    zero = apply_supported_ordinary_play(run, (0,))
    assert (zero.hands_played, zero.unused_discards) == (5, 5)
    cleared = apply_supported_ordinary_play(zero, range(5))
    assert cleared.public.phase == "ROUND_EVAL"
    assert (cleared.hands_played, cleared.unused_discards) == (6, 7)
    assert (run.hands_played, run.unused_discards) == (4, 5)

def test_env_r4_psychic_counts_stone_toward_five_card_play():
    run = _psychic_run(seed="TESTSEED", stone=True)
    stone_index = next(index for index, card in enumerate(run.public.hand) if card.is_stone)

    ordinary_cards = {("A", "Hearts"), ("Q", "Diamonds"), ("9", "Spades"), ("5", "Clubs")}
    ordinary_indices = tuple(
        index for index, card in enumerate(run.public.hand)
        if (card.rank, card.suit) in ordinary_cards
    )
    assert len(ordinary_indices) == 4

    four_cards = apply_supported_ordinary_play(run, (*ordinary_indices[:3], stone_index))
    five_cards = apply_supported_ordinary_play(run, (*ordinary_indices, stone_index))

    assert four_cards.public.score == 0
    assert five_cards.public.last_played_hand == PokerHand.HIGH_CARD.value
    assert five_cards.public.score == 66
    assert all(result.public.discard_pile[-1].is_stone for result in (four_cards, five_cards))
