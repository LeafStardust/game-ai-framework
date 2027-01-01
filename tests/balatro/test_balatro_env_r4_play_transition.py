from itertools import combinations

import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.card import BalatroCard
from games.balatro.env.blind_start import start_supported_static_suit_debuff_boss
from games.balatro.env.deal import deal_supported_round_start, retain_original_suit_nominals
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.public_observation import public_observation_state
from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_items import (
    GeneratedShopJokerItem,
    materialize_generated_shop_joker_for_acquisition,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.hand import PokerHand
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.jokers.flash_card import FlashCardJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.walkie_talkie import WalkieTalkieJoker
from games.balatro.scoring import BalatroScorer
from games.balatro.state import BalatroState
from games.balatro.consumable import PlanetCard
from games.balatro.tarots import Fool


def _play_run(
    *, seed="R4-PLAY", requirement=9999, hands_remaining=4,
    enhancement=None, edition=None, seal=None,
):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.blind = Blind(BlindType.SMALL, requirement)
    state.hands_remaining = hands_remaining
    for card in state.deck:
        card.enhancement = enhancement
        card.edition = edition
        card.seal = seal
    run = HeadlessRunState(public=state, seed=seed)
    return deal_supported_round_start(run)


def _card_signature(card):
    return (card.rank, card.suit)


@pytest.mark.parametrize(("enhancement", "extra_chips", "extra_mult"), [
    ("Bonus", 30, 0),
    ("Mult", 0, 4),
])
@pytest.mark.parametrize("seal", [None, "Red"])
def test_env_r4_deals_and_scores_enhanced_high_card(enhancement, extra_chips, extra_mult, seal):
    run = _play_run(enhancement=enhancement, seal=seal)
    selected = run.public.hand[0]
    assert selected.enhancement == enhancement
    result = apply_supported_ordinary_play(run, (0,))
    triggers = 2 if seal == "Red" else 1
    chips = 5 + triggers * (BalatroScorer.RANK_CHIPS[selected.rank] + extra_chips)
    assert result.public.score == chips * (1 + triggers * extra_mult)
    assert result.public.discard_pile[-1].enhancement == enhancement


@pytest.mark.parametrize(("edition", "extra_chips", "extra_mult"), [
    ("Foil", 50, 0), ("Holographic", 0, 10),
])
def test_env_r4_deals_and_scores_playing_card_editions(edition, extra_chips, extra_mult):
    run = _play_run(enhancement="Bonus", edition=edition)
    selected = run.public.hand[0]
    chips = BalatroScorer.RANK_CHIPS[selected.rank] + 30 + extra_chips
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == (5 + chips) * (1 + extra_mult)
    assert result.public.discard_pile[-1].edition == edition

    # Check the edition on both scoring triggers.
    selected.seal = "Red"
    repeated = BalatroScorer().score(PokerHand.HIGH_CARD, cards=[selected], include_card_chips=True)
    assert (repeated.chips, repeated.mult) == (5 + 2 * chips, 1 + 2 * extra_mult)


def test_env_r4_polychrome_mult_resolves_before_joker_addition_and_on_each_trigger():
    run = _play_run(enhancement="Mult", edition="Polychrome")
    joker = FlatMultJoker()
    joker.center = "j_joker"
    run.public.jokers = [joker]
    selected = run.public.hand[0]
    rank_chips = BalatroScorer.RANK_CHIPS[selected.rank]

    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == int((5 + rank_chips) * 11.5)
    assert result.public.discard_pile[-1].edition == "Polychrome"

    selected.seal = "Red"
    repeated = BalatroScorer().score(PokerHand.HIGH_CARD, cards=[selected], include_card_chips=True)
    assert (repeated.chips, repeated.mult) == (5 + 2 * rank_chips, 17.25)


def test_env_r4_steel_resolves_in_held_card_order_before_redraw():
    run = _play_run(seed="R4-RAISED-FIST", enhancement="Steel")
    joker = RaisedFistJoker()
    joker.center = "j_raised_fist"
    run.public.jokers = [joker]
    selected, *held = run.public.hand
    lowest = RaisedFistJoker.lowest_held_target(held)
    index = next(i for i, card in enumerate(held) if card is lowest)
    rank_chips = BalatroScorer.RANK_CHIPS[lowest.rank]
    expected_mult = 1.5 ** len(held) + 2 * rank_chips * 1.5 ** (len(held) - index - 1)

    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == int((5 + BalatroScorer.RANK_CHIPS[selected.rank]) * expected_mult)
    assert len(result.public.hand) == 8
    assert all(card.enhancement == "Steel" for card in result.public.hand)
    assert result.public.discard_pile[-1].enhancement == "Steel"


def test_env_r4_red_seal_repeats_played_edition_and_held_steel_before_redraw():
    run = _play_run(requirement=999_999, enhancement="Steel", edition="Foil", seal="Red")
    selected = run.public.hand[0]
    rank_chips = BalatroScorer.RANK_CHIPS[selected.rank]
    active_held = len(run.public.hand) - 1
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == int((5 + 2 * (rank_chips + 50)) * 1.5 ** (2 * active_held))
    assert len(result.public.hand) == 8
    assert all(card.seal == "Red" for card in result.public.hand)
    assert result.public.discard_pile[-1].seal == "Red"


def test_env_r4_mime_repeats_red_steel_and_raised_fist_in_held_card_order():
    from games.balatro.jokers.mime import MimeJoker

    run = _play_run(seed="STEEL-MIME", requirement=999_999)
    selected, *held = run.public.hand
    lowest = RaisedFistJoker.lowest_held_target(held)
    lowest.enhancement = "Steel"
    lowest.seal = "Red"
    mime = MimeJoker()
    mime.center = "j_mime"
    fist = RaisedFistJoker()
    fist.center = "j_raised_fist"
    run.public.jokers = [mime, fist]
    added_mult = 2 * BalatroScorer.RANK_CHIPS[lowest.rank]
    expected_mult = 1.0
    for _ in range(3):
        expected_mult = 1.5 * expected_mult + added_mult

    result = apply_supported_ordinary_play(run, (0,))

    chips = 5 + BalatroScorer.RANK_CHIPS[selected.rank]
    assert result.public.score == int(chips * expected_mult)
    assert result.rng_snapshot() == run.rng_snapshot()


def test_env_r4_gold_seal_buffers_money_for_bull_before_interest():
    run = _play_run(requirement=1, seal="Gold")
    run.public.money = 4
    run.public.shop_discount_percent_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 4
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 3
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_bull", 2, 6, None, 6, False),
        )
    ]
    rank_chips = BalatroScorer.RANK_CHIPS[run.public.hand[0].rank]
    baseline = run.copy()
    for card in baseline.public.hand:
        card.seal = None

    result = apply_supported_ordinary_play(run, (0,))
    ordinary = apply_supported_ordinary_play(baseline, (0,))
    assert result.public.money == 7
    assert run.public.money == ordinary.public.money == 4
    assert ordinary.public.score == 5 + rank_chips + 8
    assert result.public.score == 5 + rank_chips + 14
    assert cash_out_baseline_ordinary_blind(result).public.money == (
        cash_out_baseline_ordinary_blind(ordinary).public.money + 4
    )


def test_env_r4_gold_seal_pays_once_per_scoring_trigger_only():
    run = _play_run(seal="Gold")
    selected, *held = run.public.hand
    result = BalatroScorer().score(
        PokerHand.HIGH_CARD, state=run.public, cards=[selected, held[-1]],
        include_card_chips=True, joker_data={"retrigger_played_cards": 1},
    )
    assert result.scored_card_dollars == 6


def test_env_r4_wild_flush_uses_base_suit_when_debuffed():
    wild = BalatroCard("Q", "Clubs", enhancement="Wild")
    hearts = [BalatroCard(rank, "Hearts") for rank in ("2", "5", "8", "K")]
    evaluator = HandEvaluator()
    assert evaluator.evaluate([*hearts, wild]) is PokerHand.FLUSH
    wild.debuffed = True
    assert evaluator.evaluate([*hearts, wild]) is PokerHand.HIGH_CARD
    clubs = [BalatroCard(card.rank, "Clubs") for card in hearts]
    assert evaluator.evaluate([*clubs, wild]) is PokerHand.FLUSH


def test_env_r4_wild_scores_both_suit_jokers():
    run = _play_run(enhancement="Wild")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem(center, 1, 5, None, 5, False),
        )
        for center in ("j_lusty_joker", "j_greedy_joker")
    ]
    rank_chips = BalatroScorer.RANK_CHIPS[run.public.hand[0].rank]
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == (5 + rank_chips) * 7


def test_env_r4_single_stone_scores_at_its_played_position_without_a_rank():
    stone = BalatroCard("K", "Clubs", enhancement="Stone", edition="Polychrome")
    king = BalatroCard("K", "Hearts", enhancement="Mult")
    evaluator = HandEvaluator()
    scorer = BalatroScorer()
    cards = [stone, king]
    assert evaluator.evaluate(cards) is PokerHand.HIGH_CARD
    assert evaluator.scoring_cards(PokerHand.HIGH_CARD, cards)[0] is stone
    forward = scorer.score(PokerHand.HIGH_CARD, cards=cards, include_card_chips=True)
    reverse = scorer.score(PokerHand.HIGH_CARD, cards=cards[::-1], include_card_chips=True)
    assert (forward.chips, forward.mult) == (65, 5.5)
    assert (reverse.chips, reverse.mult) == (65, 7.5)
    stone.debuffed = True
    debuffed = scorer.score(PokerHand.HIGH_CARD, cards=cards, include_card_chips=True)
    assert (debuffed.chips, debuffed.mult) == (15, 5)


@pytest.mark.parametrize(
    ("additional_stone", "flat_mult"), [(False, False), (False, True), (True, False)]
)
def test_env_r4_ordinary_stone_play_scores_and_keeps_identity(additional_stone, flat_mult):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    stone_identities = {("K", "Hearts")}
    if additional_stone:
        stone_identities.add(("9", "Clubs"))
    for card in order:
        if _card_signature(card) in stone_identities:
            card.enhancement = "Stone"
    if flat_mult:
        joker = FlatMultJoker()
        joker.center = "j_joker"
        run.public.jokers = [joker]
    dealt = deal_supported_round_start(run)
    index = next(
        i for i, card in enumerate(dealt.public.hand)
        if _card_signature(card) == ("K", "Hearts")
    )

    indices = (index,)
    if additional_stone:
        second_index = next(
            i for i, card in enumerate(dealt.public.hand)
            if _card_signature(card) == ("9", "Clubs")
        )
        indices = (second_index, index)

    result = apply_supported_ordinary_play(dealt, indices)

    assert result.public.last_played_hand == PokerHand.HIGH_CARD.value
    expected_chips = 105 if additional_stone else 55
    assert result.public.score == expected_chips * (5 if flat_mult else 1)
    assert [_card_signature(card) for card in result.discard_pile] == [
        _card_signature(dealt.public.hand[i]) for i in indices
    ]
    for stone, public_card in zip(result.discard_pile, result.public.discard_pile, strict=True):
        assert stone.is_stone
        assert public_card is stone
        assert any(card is stone for card in result.require_playing_card_order())
    assert result.rng_snapshot() == dealt.rng_snapshot()


@pytest.mark.parametrize(
    ("edition", "seal", "score", "payout"),
    [
        ("Foil", None, 105, 0),
        ("Holographic", None, 605, 0),
        ("Polychrome", None, 82, 0),
        (None, "Gold", 55, 3),
        (None, "Red", 105, 0),
    ],
)
def test_env_r4_stone_play_applies_visible_edition_or_scoring_seal(edition, seal, score, payout):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    stone = next(card for card in run.require_playing_card_order() if _card_signature(card) == ("K", "Hearts"))
    stone.enhancement = "Stone"
    stone.edition = edition
    stone.seal = seal
    dealt = deal_supported_round_start(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == score
    assert result.public.money == dealt.public.money + payout
    (played,) = result.discard_pile
    assert (played.enhancement, played.edition, played.seal) == ("Stone", edition, seal)
    assert any(card is played for card in result.require_playing_card_order())
    assert result.rng_snapshot() == dealt.rng_snapshot()


def test_env_r4_multiple_stones_do_not_pair_with_an_ordinary_matching_rank():
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    stones = {("9", "Clubs"), ("K", "Hearts")}
    for card in run.require_playing_card_order():
        if _card_signature(card) in stones:
            card.enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    selection = stones | {("9", "Spades")}
    indices = tuple(
        index for index, card in enumerate(dealt.public.hand)
        if _card_signature(card) in selection
    )
    assert len(indices) == 3

    result = apply_supported_ordinary_play(dealt, indices)

    assert result.public.last_played_hand == PokerHand.HIGH_CARD.value
    assert result.public.score == 114
    assert sum(card.is_stone for card in result.public.discard_pile) == 2
    assert result.rng_snapshot() == dealt.rng_snapshot()


def test_env_r4_raised_fist_ignores_the_held_stone_with_lower_base_rank():
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    joker = RaisedFistJoker()
    joker.center = "j_raised_fist"
    run.public.jokers = [joker]
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    stone = next(card for card in order if _card_signature(card) == ("4", "Clubs"))
    stone.enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    assert _card_signature(dealt.public.hand[0]) == ("A", "Hearts")
    assert dealt.public.hand[-1].is_stone

    result = apply_supported_ordinary_play(dealt, (0,))

    # High Card plus Ace yields 16 chips. Raised Fist reads the held Five for +10 Mult.
    assert result.public.score == 176
    assert result.public.hand[-1].is_stone
    assert result.rng_snapshot() == dealt.rng_snapshot()


@pytest.mark.parametrize(("splash", "score"), [(False, 66), (True, 71)])
def test_env_r4_splash_scores_the_kicker_and_keeps_stone_bonus_once(splash, score):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    stone_identity = ("K", "Hearts")
    stone = next(card for card in order if _card_signature(card) == stone_identity)
    stone.enhancement = "Stone"
    if splash:
        joker = SplashJoker()
        joker.center = "j_splash"
        run.public.jokers = [joker]
    dealt = deal_supported_round_start(run)
    selected = {("A", "Hearts"), ("5", "Clubs"), stone_identity}
    indices = tuple(
        index for index, card in enumerate(dealt.public.hand)
        if _card_signature(card) in selected
    )
    assert len(indices) == 3

    result = apply_supported_ordinary_play(dealt, indices)

    assert result.public.last_played_hand == PokerHand.HIGH_CARD.value
    assert result.public.score == score


@pytest.mark.parametrize(
    ("joker_type", "center", "face_score"),
    [(PhotographJoker, "j_photograph", 130), (ScaryFaceJoker, "j_scary_face", 95)],
)
def test_env_r4_face_scoring_jokers_exclude_stone_base_rank(joker_type, center, face_score):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    joker = joker_type()
    joker.center = center
    run.public.jokers = [joker]
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    stone = next(card for card in order if _card_signature(card) == ("K", "Hearts"))
    stone.enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    stone_index = next(index for index, card in enumerate(dealt.public.hand) if card.is_stone)
    queen_index = next(index for index, card in enumerate(dealt.public.hand) if card.rank == "Q")

    stone_only = apply_supported_ordinary_play(dealt, (stone_index,))
    with_queen = apply_supported_ordinary_play(dealt, (queen_index, stone_index))

    assert stone_only.public.score == 55
    assert with_queen.public.score == face_score


@pytest.mark.parametrize(
    ("joker_type", "center", "identity", "ordinary_score"),
    [
        (EvenStevenJoker, "j_even_steven", ("4", "Clubs"), 45),
        (FibonacciJoker, "j_fibonacci", ("5", "Clubs"), 90),
        (OddToddJoker, "j_odd_todd", ("9", "Clubs"), 45),
        (ScholarJoker, "j_scholar", ("A", "Hearts"), 180),
        (GluttonousJoker, "j_gluttenous_joker", ("5", "Clubs"), 40),
        (GreedyJoker, "j_greedy_joker", ("Q", "Diamonds"), 60),
        (LustyJoker, "j_lusty_joker", ("A", "Hearts"), 64),
        (WrathfulJoker, "j_wrathful_joker", ("9", "Spades"), 56),
    ],
)
def test_env_r4_rank_and_suit_scoring_jokers_exclude_stone_base_identity(
    joker_type, center, identity, ordinary_score,
):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    joker = joker_type()
    joker.center = center
    run.public.jokers = [joker]
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    card = next(card for card in order if _card_signature(card) == identity)
    ordinary = deal_supported_round_start(run)
    card.enhancement = "Stone"
    stone = deal_supported_round_start(run)

    def play_target(dealt):
        index = next(
            index for index, card in enumerate(dealt.public.hand)
            if _card_signature(card) == identity
        )
        return apply_supported_ordinary_play(dealt, (index,))

    assert play_target(ordinary).public.score == ordinary_score
    assert play_target(stone).public.score == 55


@pytest.mark.parametrize("restore_before_cash_out", [False, True])
def test_env_r4_stone_survives_a_blind_clear_and_cash_out(restore_before_cash_out):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    run.public.blind.requirement = 55
    order = run.require_playing_card_order()
    stone = next(card for card in order if _card_signature(card) == ("K", "Hearts"))
    stone.enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)

    cleared = apply_supported_ordinary_play(dealt, (index,))
    if restore_before_cash_out:
        snapshot = serialize_headless_run_state(cleared)
        cleared = restore_headless_run_state(snapshot)
        assert serialize_headless_run_state(cleared) == snapshot
        assert cleared.discard_pile[-1] is cleared.public.discard_pile[-1]
        assert any(card is cleared.discard_pile[-1] for card in cleared.public.owned_deck)
    settled = cash_out_baseline_ordinary_blind(cleared)

    assert cleared.public.phase == "ROUND_EVAL"
    assert cleared.public.score == 55
    assert cleared.public.discard_pile[-1].is_stone
    (returned,) = [card for card in settled.public.deck if card.is_stone]
    assert _card_signature(returned) == ("K", "Hearts")
    assert any(card is returned for card in settled.require_playing_card_order())
    assert any(card is returned for card in settled.public.owned_deck)
    assert not settled.public.discard_pile
    assert len(settled.public.deck) == 52


@pytest.mark.parametrize(
    ("boss_name", "identity"),
    [
        ("The Club", ("5", "Clubs")),
        ("The Goad", ("9", "Spades")),
        ("The Head", ("K", "Hearts")),
        ("The Window", ("Q", "Diamonds")),
    ],
)
def test_env_r4_static_suit_boss_debuffs_base_suit_but_not_stone(boss_name, identity):
    run = pristine_red_white_reset("TESTSEED")
    run.public.blind = Blind(BlindType.BOSS, 99_999)
    run.public.boss_name = boss_name
    stone = next(card for card in run.require_playing_card_order() if _card_signature(card) == identity)
    stone.enhancement = "Stone"

    dealt = start_supported_static_suit_debuff_boss(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)
    assert not dealt.public.hand[index].debuffed
    assert all(
        card.debuffed == (card.suit == identity[1] and not card.is_stone)
        for card in dealt.require_playing_card_order()
    )

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == 55
    assert result.public.discard_pile[-1].is_stone


def _dealt_glass_run(seed, *, boss=False):
    run = pristine_red_white_reset(seed)
    glass = BalatroCard("2", "Hearts", enhancement="Glass", seal="Red")
    run.playing_card_order.append(glass)
    run.public.owned_deck.append(glass)
    from games.balatro.env.round_zones import emplace_standard_card

    emplace_standard_card(run, glass)
    assert run.draw_pile[0] is glass
    if boss:
        run.public.blind = Blind(BlindType.BOSS, 99_999)
        run.public.boss_name = "The Head"
        return start_supported_static_suit_debuff_boss(run)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    return deal_supported_round_start(run)


@pytest.mark.parametrize(("seed", "breaks"), [(5, True), (9, False)])
def test_env_r4_scored_glass_retriggers_but_rolls_breakage_once(seed, breaks):
    run = _dealt_glass_run(seed)
    index = next(i for i, card in enumerate(run.public.hand) if card.is_glass)
    expected_rng = run.copy()
    assert (expected_rng.rng.random("glass") < 0.25) is breaks
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == 36
    assert result.rng_snapshot() == expected_rng.rng_snapshot()
    assert len(result.require_playing_card_order()) == 53 - int(breaks)
    assert len(result.public.owned_deck) == 53 - int(breaks)
    assert len(run.public.owned_deck) == 53
    assert any(card.is_glass for card in result.public.discard_pile) is not breaks
    assert not any(card.is_glass for card in result.public.deck)


def test_env_r4_two_original_glass_shatters_keep_survivors_in_creation_order():
    from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state

    run = pristine_red_white_reset(23)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.blind.requirement = 200
    run.public.hands_remaining = 4
    dealt = deal_supported_round_start(run)
    indices = tuple(i for i, card in enumerate(dealt.public.hand) if card.rank == "8")
    assert len(indices) == 2
    for index in indices:
        dealt.public.hand[index].enhancement = "Glass"
    removed = (("8", "Clubs"), ("8", "Hearts"))
    survivors = [
        _card_signature(card) for card in dealt.require_playing_card_order()
        if _card_signature(card) not in removed
    ]
    expected_rng = dealt.copy()
    assert all(expected_rng.rng.random("glass") < 0.25 for _ in indices)

    result = apply_supported_ordinary_play(dealt, indices)

    assert result.public.score == 208
    assert result.removed_original_cards == removed
    assert result.rng_snapshot() == expected_rng.rng_snapshot()
    restored = restore_headless_run_state(serialize_headless_run_state(result))
    assert [_card_signature(card) for card in restored.require_playing_card_order()] == survivors
    cashed_out = cash_out_baseline_ordinary_blind(restored)
    assert [_card_signature(card) for card in cashed_out.require_playing_card_order()] == survivors
    assert {_card_signature(card) for card in cashed_out.draw_pile} == set(survivors)


def test_env_r4_sixth_sense_and_glass_shatter_remove_the_original_once():
    from games.balatro.jokers.sixth_sense import SixthSenseJoker

    run = pristine_red_white_reset(4)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    run.public.shop_inflation_observed = True
    joker = SixthSenseJoker()
    joker.center = "j_sixth_sense"
    run.public.jokers = [joker]
    dealt = deal_supported_round_start(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.rank == "6")
    dealt.public.hand[index].enhancement = "Glass"
    expected = dealt.copy()
    assert expected.rng.random("glass") < 0.25

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == 22
    assert result.removed_original_cards == (("6", "Diamonds"),)
    assert len(result.require_playing_card_order()) == 51
    assert not result.discard_pile
    assert [card.center_key for card in result.public.consumables] == ["c_trance"]
    assert result.rng_snapshot()["nodes"]["glass"] == expected.rng_snapshot()["nodes"]["glass"]


def test_env_r4_original_glass_and_dna_copy_shatter_without_losing_identity():
    run = pristine_red_white_reset(23)
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    dna = DNAJoker()
    dna.center = "j_dna"
    run.public.jokers = [dna]
    dealt = deal_supported_round_start(run)
    identity = ("8", "Hearts")
    index = next(i for i, card in enumerate(dealt.public.hand) if _card_signature(card) == identity)
    dealt.public.hand[index].enhancement = "Glass"
    dealt.public.hand[index].seal = "Gold"
    expected_rng = dealt.copy()
    assert all(expected_rng.rng.random("glass") < 0.25 for _ in range(2))

    first = apply_supported_ordinary_play(dealt, (index,))
    copied = first.require_playing_card_order()[-1]
    assert first.removed_original_cards == (identity,)
    assert len(first.public.owned_deck) == 52
    assert _card_signature(copied) == identity and copied.is_glass and copied.seal == "Gold"
    copied_index = next(i for i, card in enumerate(first.public.hand) if card is copied)

    second = apply_supported_ordinary_play(first, (copied_index,))

    assert second.public.score == 52
    assert first.public.money == dealt.public.money + 3
    assert second.public.money == first.public.money + 3
    assert len(second.public.owned_deck) == 51
    assert second.removed_original_cards == (identity,)
    assert all(_card_signature(card) != identity for card in second.require_playing_card_order())
    assert second.rng_snapshot() == expected_rng.rng_snapshot()


def test_env_r4_non_scoring_glass_preserves_card_and_break_stream():
    run = _dealt_glass_run(5)
    glass = next(i for i, card in enumerate(run.public.hand) if card.is_glass)
    higher = next(i for i, card in enumerate(run.public.hand) if card.rank == "A")
    result = apply_supported_ordinary_play(run, (higher, glass))
    assert result.public.score == 16
    assert result.rng_snapshot() == run.rng_snapshot()
    assert len(result.public.owned_deck) == 53


def test_env_r4_debuffed_glass_does_not_score_or_roll_breakage():
    run = _dealt_glass_run(5, boss=True)
    index = next(i for i, card in enumerate(run.public.hand) if card.is_glass)
    assert run.public.hand[index].debuffed
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == 5
    assert result.rng_snapshot() == run.rng_snapshot()
    assert any(card.is_glass for card in result.public.discard_pile)


@pytest.mark.parametrize("include_bull", [False, True])
def test_env_r4_lucky_retriggers_use_both_seeded_streams_before_edition(include_bull):
    from games.balatro.jokers.bull import BullJoker

    run = _play_run(seed=6, enhancement="Lucky", edition="Polychrome", seal="Red")
    if include_bull:
        bull = BullJoker()
        bull.center = "j_bull"
        run.public.jokers = [bull]
    selected = run.public.hand[0]
    expected = run.copy()
    for triggers in ((False, False), (True, True)):
        assert (
            expected.rng.random("lucky_mult") < 0.2,
            expected.rng.random("lucky_money") < 1 / 15,
        ) == triggers

    result = apply_supported_ordinary_play(run, (0,))

    chips = 5 + 2 * BalatroScorer.RANK_CHIPS[selected.rank]
    if include_bull:
        chips += 2 * (run.public.money + 20)
    assert result.public.score == int(chips * 32.25)
    assert result.public.money == run.public.money + 20
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert "lucky_mult" not in run.rng.nodes


def test_env_r4_flash_card_scores_stored_mult_without_changing_it():
    run = _play_run()
    joker = FlashCardJoker()
    joker.center = "j_flash"
    joker.mult = 4
    run.public.jokers = [joker]
    chips = 5 + BalatroScorer.RANK_CHIPS[run.public.hand[0].rank]

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == chips * 5
    assert result.public.jokers[0].mult == 4


def test_env_r4_ordinary_play_classifies_and_scores_shortcut_straight():
    evaluator = HandEvaluator()
    for attempt in range(100):
        run = _play_run(seed=f"R4-SHORTCUT-{attempt}")
        for indices in combinations(range(len(run.public.hand)), 5):
            cards = [run.public.hand[index] for index in indices]
            if (
                evaluator.evaluate(cards) is PokerHand.HIGH_CARD
                and evaluator.evaluate(cards, {"shortcut": True}) is PokerHand.STRAIGHT
            ):
                break
        else:
            continue
        break
    else:
        pytest.fail("No gapped Straight in deterministic deal corpus")

    joker = ShortcutJoker()
    joker.center = "j_shortcut"
    run.public.jokers = [joker]
    result = apply_supported_ordinary_play(run, indices)

    assert result.public.score == (
        30 + sum(BalatroScorer.RANK_CHIPS[card.rank] for card in cards)
    ) * 4
    assert result.public.hand_play_counts["STRAIGHT"] == 1
    assert result.public.round_hand_play_counts["STRAIGHT"] == 1
    assert result.public.hand_play_counts["HIGH_CARD"] == 0
    assert result.public.last_played_hand == "STRAIGHT"


def test_env_r4_ordinary_play_high_card_updates_score_history_zones_and_redraws():
    run = _play_run()
    selected = run.public.hand[0]
    selected_signature = _card_signature(selected)
    expected_score = 5 + BalatroScorer.RANK_CHIPS[selected.rank]
    rng_before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == expected_score
    assert result.public.hands_remaining == 3
    assert result.public.hand_play_counts["HIGH_CARD"] == 1
    assert result.public.round_hand_play_counts["HIGH_CARD"] == 1
    assert result.public.last_played_hand == "HIGH_CARD"
    assert "HIGH_CARD" in result.public.visible_poker_hands
    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == result.public.hand_size == 8
    assert len(result.public.deck) == 43
    assert len(result.draw_pile) == 43
    assert result.played_pile == []
    assert _card_signature(result.public.discard_pile[-1]) == selected_signature
    assert _card_signature(result.discard_pile[-1]) == selected_signature
    assert result.public.discard_pile[-1].played_this_ante is True
    assert result.public.discard_pile[-1].played_this_ante_observed is True
    assert result.rng_snapshot() == rng_before

    assert run.public.score == 0
    assert run.public.hands_remaining == 4
    assert run.public.hand_play_counts["HIGH_CARD"] == 0
    assert run.public.round_hand_play_counts["HIGH_CARD"] == 0
    assert run.public.discard_pile == []
    assert run.discard_pile == []
    assert selected.played_this_ante is False
    assert selected.played_this_ante_observed is False


def test_env_r4_ordinary_play_recognizes_and_scores_pair_exactly():
    run = None
    indices = None
    for attempt in range(100):
        candidate = _play_run(seed=f"R4-PAIR-{attempt}")
        by_rank = {}
        for index, card in enumerate(candidate.public.hand):
            by_rank.setdefault(card.rank, []).append(index)
        pair = next((values[:2] for values in by_rank.values() if len(values) >= 2), None)
        if pair is not None:
            run = candidate
            indices = tuple(pair)
            break

    assert run is not None and indices is not None
    cards = [run.public.hand[index] for index in indices]
    expected_score = (
        10 + sum(BalatroScorer.RANK_CHIPS[card.rank] for card in cards)
    ) * 2

    result = apply_supported_ordinary_play(run, reversed(indices))

    assert result.public.score == expected_score
    assert result.public.hand_play_counts["PAIR"] == 1
    assert result.public.round_hand_play_counts["PAIR"] == 1
    assert result.public.last_played_hand == "PAIR"
    assert "PAIR" in result.public.visible_poker_hands


def test_env_r4_ordinary_play_flips_authoritative_stale_draw_facing_on_entry():
    run = _play_run(seed="R4-STALE-DRAW-FACING")
    stale = run.draw_pile[-1]
    stale.face_down = True
    stale.facing_observed = True
    before = serialize_headless_run_state(run)

    result = apply_supported_ordinary_play(run, (0,))

    drawn = next(
        card
        for card in result.public.hand
        if card.rank == stale.rank and card.suit == stale.suit
    )
    assert drawn.face_down is False
    assert drawn.facing_observed is True
    assert serialize_headless_run_state(run) == before


def test_env_r4_ordinary_play_rejects_unobserved_stale_draw_facing_atomically():
    run = _play_run(seed="R4-STALE-DRAW-UNOBSERVED")
    run.draw_pile[-1].face_down = True
    run.draw_pile[-1].facing_observed = False
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="face-down card effects"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before


def test_env_r4_ordinary_play_clear_stops_at_pre_cashout_round_eval_without_redraw():
    run = _play_run(requirement=1)
    selected_signature = _card_signature(run.public.hand[0])
    rng_before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.phase == "ROUND_EVAL"
    assert result.public.score >= result.public.blind.requirement
    assert result.public.hands_remaining == 3
    assert len(result.public.hand) == 7
    assert len(result.public.deck) == 44
    assert len(result.draw_pile) == 44
    assert _card_signature(result.public.discard_pile[-1]) == selected_signature
    assert result.played_pile == []
    assert result.rng_snapshot() == rng_before


def test_env_r4_selecting_blind_does_not_activate_its_skip_tag():
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.round = 0
    state.blind = Blind(BlindType.SMALL, 300, reward=3, tag_key="tag_double")
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 4
    run = HeadlessRunState(public=state, seed="R4-SKIP-TAG")

    from games.balatro.env.select_blind import select_blind_exact

    selected = select_blind_exact(run)

    assert selected.public.blind.tag_key is None
    assert run.public.blind.tag_key == "tag_double"


def test_env_r4_ordinary_play_final_hand_failure_enters_game_over_without_redraw():
    run = _play_run(requirement=9999, hands_remaining=1)
    selected_signature = _card_signature(run.public.hand[0])

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.phase == "GAME_OVER"
    assert result.public.score < result.public.blind.requirement
    assert result.public.hands_remaining == 0
    assert len(result.public.hand) == 7
    assert len(result.public.deck) == 44
    assert _card_signature(result.public.discard_pile[-1]) == selected_signature
    assert result.played_pile == []


@pytest.mark.parametrize(
    "field, value",
    [
        ("enhancement", "Unknown"),
        ("edition", "Negative"),
        ("seal", "Unknown"),
        ("permanent_bonus", 1),
        ("debuffed", True),
        ("forced_selection", True),
        ("face_down", True),
    ],
)
def test_env_r4_ordinary_play_fails_closed_on_unowned_card_effects(field, value):
    run = _play_run()
    setattr(run.public.hand[0], field, value)

    with pytest.raises(
        HeadlessTransitionError,
        match="modified/debuffed/forced/face-down card effects",
    ):
        apply_supported_ordinary_play(run, (0,))


def test_env_r4_ordinary_play_fails_closed_on_joker_tag_consumable_and_voucher_callbacks():
    joker_run = _play_run(seed="R4-JOKER")
    joker_run.public.jokers = [object()]
    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(joker_run, (0,))

    tag_run = _play_run(seed="R4-TAG")
    tag_run.tags.append("tag_juggle")
    with pytest.raises(HeadlessTransitionError, match="Tag callbacks"):
        apply_supported_ordinary_play(tag_run, (0,))

    consumable_run = _play_run(seed="R4-CONSUMABLE")
    consumable_run.public.consumables = [object()]
    with pytest.raises(HeadlessTransitionError, match="held consumable"):
        apply_supported_ordinary_play(consumable_run, (0,))

    voucher_run = _play_run(seed="R4-VOUCHER")
    voucher_run.public.vouchers = ["v_observatory"]
    with pytest.raises(HeadlessTransitionError, match="Voucher action-time"):
        apply_supported_ordinary_play(voucher_run, (0,))


def test_env_r4_ordinary_play_scores_exact_materialized_droll():
    baseline = None
    run = None
    indices = None
    for attempt in range(500):
        candidate = _play_run(seed=f"R4-DROLL-{attempt}")
        by_suit = {}
        for index, card in enumerate(candidate.public.hand):
            by_suit.setdefault(card.suit, []).append(index)
        flush = next(
            (positions[:5] for positions in by_suit.values() if len(positions) >= 5),
            None,
        )
        if flush is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-DROLL-{attempt}")
            indices = tuple(flush)
            break

    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_droll", 1, 4, None, 4, False)
        )
    ]
    selected_chips = 35 + sum(
        BalatroScorer.RANK_CHIPS[run.public.hand[index].rank] for index in indices
    )

    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)

    assert result.public.last_played_hand == "FLUSH"
    assert result.public.score - baseline_result.public.score == selected_chips * 10
    assert type(result.public.jokers[0]).__name__ == "DrollJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_odd_todd():
    baseline = _play_run(seed="R4-ODD-TODD")
    run = _play_run(seed="R4-ODD-TODD")
    odd_index = next(
        index
        for index, card in enumerate(run.public.hand)
        if card.rank in {"A", "3", "5", "7", "9"}
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_odd_todd", 1, 4, None, 4, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (odd_index,))
    result = apply_supported_ordinary_play(run, (odd_index,))

    assert result.public.score - baseline_result.public.score == 31
    assert type(result.public.jokers[0]).__name__ == "OddToddJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_even_steven():
    baseline = _play_run(seed="R4-EVEN-STEVEN")
    run = _play_run(seed="R4-EVEN-STEVEN")
    even_index = next(
        index
        for index, card in enumerate(run.public.hand)
        if card.rank in {"2", "4", "6", "8", "10"}
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_even_steven", 1, 4, None, 4, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (even_index,))
    result = apply_supported_ordinary_play(run, (even_index,))

    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 4
    )
    assert type(result.public.jokers[0]).__name__ == "EvenStevenJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_devious():
    baseline = None
    run = None
    indices = None
    for attempt in range(500):
        candidate = _play_run(seed=f"R4-DEVIOUS-{attempt}")
        straight = next(
            (
                positions
                for positions in combinations(range(len(candidate.public.hand)), 5)
                if HandEvaluator().contains(
                    [candidate.public.hand[index] for index in positions],
                    PokerHand.STRAIGHT,
                )
            ),
            None,
        )
        if straight is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-DEVIOUS-{attempt}")
            indices = tuple(straight)
            break

    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_devious", 1, 4, None, 4, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)

    assert result.public.last_played_hand == "STRAIGHT"
    assert result.public.score - baseline_result.public.score == 400
    assert type(result.public.jokers[0]).__name__ == "DeviousJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_gluttonous():
    baseline = _play_run(seed="R4-GLUTTONOUS")
    run = _play_run(seed="R4-GLUTTONOUS")
    club_index = next(
        index for index, card in enumerate(run.public.hand) if card.suit == "Clubs"
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_gluttenous_joker", 1, 5, None, 5, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (club_index,))
    result = apply_supported_ordinary_play(run, (club_index,))

    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 3
    )
    assert type(result.public.jokers[0]).__name__ == "GluttonousJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_scholar():
    baseline = None
    run = None
    ace_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-SCHOLAR-{attempt}")
        candidate_ace = next(
            (
                index
                for index, card in enumerate(candidate.public.hand)
                if card.rank == "A"
            ),
            None,
        )
        if candidate_ace is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-SCHOLAR-{attempt}")
            ace_index = candidate_ace
            break

    assert baseline is not None and run is not None and ace_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_scholar", 1, 4, None, 4, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (ace_index,))
    result = apply_supported_ordinary_play(run, (ace_index,))

    assert result.public.score - baseline_result.public.score == 164
    assert type(result.public.jokers[0]).__name__ == "ScholarJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_blue_joker():
    baseline = _play_run(seed="R4-BLUE-JOKER")
    run = _play_run(seed="R4-BLUE-JOKER")
    remaining_draw_cards = len(run.public.deck)
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_blue_joker", 1, 5, None, 5, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score - baseline_result.public.score == (
        remaining_draw_cards * 2
    )
    assert type(result.public.jokers[0]).__name__ == "BlueJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_jolly():
    baseline = None
    run = None
    pair_indices = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-JOLLY-{attempt}")
        pair = next(
            (
                positions
                for positions in combinations(range(len(candidate.public.hand)), 2)
                if candidate.public.hand[positions[0]].rank
                == candidate.public.hand[positions[1]].rank
            ),
            None,
        )
        if pair is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-JOLLY-{attempt}")
            pair_indices = tuple(pair)
            break

    assert baseline is not None and run is not None and pair_indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_jolly", 1, 3, None, 3, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, pair_indices)
    result = apply_supported_ordinary_play(run, pair_indices)

    assert result.public.last_played_hand == "PAIR"
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 4
    )
    assert type(result.public.jokers[0]).__name__ == "JollyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_sly():
    baseline = None
    run = None
    pair_indices = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-SLY-{attempt}")
        pair = next((positions for positions in combinations(range(len(candidate.public.hand)), 2)
                     if candidate.public.hand[positions[0]].rank
                     == candidate.public.hand[positions[1]].rank), None)
        if pair is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-SLY-{attempt}")
            pair_indices = tuple(pair)
            break
    assert baseline is not None and run is not None and pair_indices is not None
    run.public.jokers = [materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_sly", 1, 3, None, 3, False)
    )]
    baseline_result = apply_supported_ordinary_play(baseline, pair_indices)
    result = apply_supported_ordinary_play(run, pair_indices)
    assert result.public.last_played_hand == "PAIR"
    assert result.public.score - baseline_result.public.score == 100
    assert type(result.public.jokers[0]).__name__ == "SlyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_wily():
    baseline = None
    run = None
    triple_indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-WILY-{attempt}")
        triple = next(
            (
                positions
                for positions in combinations(range(len(candidate.public.hand)), 3)
                if len({candidate.public.hand[index].rank for index in positions}) == 1
            ),
            None,
        )
        if triple is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-WILY-{attempt}")
            triple_indices = tuple(triple)
            break
    assert baseline is not None and run is not None and triple_indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_wily", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, triple_indices)
    result = apply_supported_ordinary_play(run, triple_indices)
    assert result.public.last_played_hand == "THREE_OF_A_KIND"
    assert result.public.score - baseline_result.public.score == 300
    assert type(result.public.jokers[0]).__name__ == "WilyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_abstract():
    baseline = _play_run(seed="R4-ABSTRACT")
    run = _play_run(seed="R4-ABSTRACT")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_abstract", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 3
    )
    assert type(result.public.jokers[0]).__name__ == "AbstractJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_photograph():
    baseline = None
    run = None
    face_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-PHOTOGRAPH-{attempt}")
        index = next(
            (
                card_index
                for card_index, card in enumerate(candidate.public.hand)
                if card.rank in {"J", "Q", "K"}
            ),
            None,
        )
        if index is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-PHOTOGRAPH-{attempt}")
            face_index = index
            break
    assert baseline is not None and run is not None and face_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_photograph", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (face_index,))
    result = apply_supported_ordinary_play(run, (face_index,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score == baseline_result.public.score * 2
    assert type(result.public.jokers[0]).__name__ == "PhotographJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_half():
    baseline = _play_run(seed="R4-HALF")
    run = _play_run(seed="R4-HALF")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_half", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 20
    )
    assert type(result.public.jokers[0]).__name__ == "HalfJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_mystic_summit():
    baseline = _play_run(seed="R4-MYSTIC-SUMMIT")
    run = _play_run(seed="R4-MYSTIC-SUMMIT")
    baseline.public.discards_remaining = 0
    run.public.discards_remaining = 0
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_mystic_summit", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 15
    )
    assert type(result.public.jokers[0]).__name__ == "MysticSummitJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_banner():
    baseline = _play_run(seed="R4-BANNER")
    run = _play_run(seed="R4-BANNER")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_banner", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score - baseline_result.public.score == 90
    assert type(result.public.jokers[0]).__name__ == "BannerJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_scary_face():
    baseline = _play_run(seed="R4-SCARY-FACE")
    run = _play_run(seed="R4-SCARY-FACE")
    face_index = next(
        index
        for index, card in enumerate(run.public.hand)
        if card.rank in {"J", "Q", "K"}
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_scary_face", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (face_index,))
    result = apply_supported_ordinary_play(run, (face_index,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score - baseline_result.public.score == 30
    assert type(result.public.jokers[0]).__name__ == "ScaryFaceJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_walkie_talkie():
    baseline = _play_run(seed="R4-WALKIE-TALKIE")
    run = _play_run(seed="R4-WALKIE-TALKIE")
    rank_index = next(
        index
        for index, card in enumerate(run.public.hand)
        if card.rank in {"4", "10"}
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_walkie_talkie", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (rank_index,))
    result = apply_supported_ordinary_play(run, (rank_index,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score == (baseline_result.public.score + 10) * 5
    assert type(result.public.jokers[0]).__name__ == "WalkieTalkieJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_smiley_face():
    baseline = _play_run(seed="R4-SMILEY-FACE")
    run = _play_run(seed="R4-SMILEY-FACE")
    face_index = next(
        index
        for index, card in enumerate(run.public.hand)
        if card.rank in {"J", "Q", "K"}
    )
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_smiley", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (face_index,))
    result = apply_supported_ordinary_play(run, (face_index,))
    assert result.public.last_played_hand == "HIGH_CARD"
    assert result.public.score == baseline_result.public.score * 6
    assert type(result.public.jokers[0]).__name__ == "SmileyFaceJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_raised_fist():
    baseline = _play_run(seed="R4-RAISED-FIST")
    run = _play_run(seed="R4-RAISED-FIST")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_raised_fist", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    held = run.public.hand[1:]
    rank_values = {str(value): value for value in range(2, 11)}
    rank_values.update({"J": 10, "Q": 10, "K": 10, "A": 11})
    raised_mult = min(rank_values[card.rank] for card in held) * 2
    result = apply_supported_ordinary_play(run, (0,))
    assert result.public.score == baseline_result.public.score * (1 + raised_mult)
    assert type(result.public.jokers[0]).__name__ == "RaisedFistJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_clever_joker():
    baseline = None
    run = None
    indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-CLEVER-{attempt}")
        by_rank = {}
        for index, card in enumerate(candidate.public.hand):
            by_rank.setdefault(card.rank, []).append(index)
        pairs = [positions[:2] for positions in by_rank.values() if len(positions) >= 2]
        if len(pairs) >= 2:
            baseline = candidate
            run = _play_run(seed=f"R4-CLEVER-{attempt}")
            indices = tuple(pairs[0] + pairs[1])
            break
    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_clever", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)
    assert result.public.last_played_hand == "TWO_PAIR"
    assert result.public.score - baseline_result.public.score == 160
    assert type(result.public.jokers[0]).__name__ == "CleverJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_mad_joker():
    baseline = None
    run = None
    indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-MAD-{attempt}")
        by_rank = {}
        for index, card in enumerate(candidate.public.hand):
            by_rank.setdefault(card.rank, []).append(index)
        pairs = [positions[:2] for positions in by_rank.values() if len(positions) >= 2]
        if len(pairs) >= 2:
            baseline = candidate
            run = _play_run(seed=f"R4-MAD-{attempt}")
            indices = tuple(pairs[0] + pairs[1])
            break
    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_mad", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)
    assert result.public.last_played_hand == "TWO_PAIR"
    assert result.public.score == baseline_result.public.score * 6
    assert type(result.public.jokers[0]).__name__ == "MadJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_zany_joker():
    baseline = None
    run = None
    indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-ZANY-{attempt}")
        by_rank = {}
        for index, card in enumerate(candidate.public.hand):
            by_rank.setdefault(card.rank, []).append(index)
        triples = [positions[:3] for positions in by_rank.values() if len(positions) >= 3]
        if triples:
            baseline = candidate
            run = _play_run(seed=f"R4-ZANY-{attempt}")
            indices = tuple(triples[0])
            break
    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_zany", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)
    assert result.public.last_played_hand == "THREE_OF_A_KIND"
    assert result.public.score == baseline_result.public.score * 5
    assert type(result.public.jokers[0]).__name__ == "ZanyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_crafty_joker():
    baseline = None
    run = None
    indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-CRAFTY-{attempt}")
        by_suit = {}
        for index, card in enumerate(candidate.public.hand):
            by_suit.setdefault(card.suit, []).append(index)
        flushes = [positions[:5] for positions in by_suit.values() if len(positions) >= 5]
        if flushes:
            baseline = candidate
            run = _play_run(seed=f"R4-CRAFTY-{attempt}")
            indices = tuple(flushes[0])
            break
    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_crafty", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)
    assert result.public.last_played_hand == "FLUSH"
    assert result.public.score - baseline_result.public.score == 320
    assert type(result.public.jokers[0]).__name__ == "CraftyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_crazy_joker():
    baseline = None
    run = None
    indices = None
    for attempt in range(200):
        candidate = _play_run(seed=f"R4-CRAZY-{attempt}")
        straights = [
            positions
            for positions in combinations(range(len(candidate.public.hand)), 5)
            if HandEvaluator().contains(
                [candidate.public.hand[index] for index in positions],
                PokerHand.STRAIGHT,
            )
        ]
        if straights:
            baseline = candidate
            run = _play_run(seed=f"R4-CRAZY-{attempt}")
            indices = tuple(straights[0])
            break
    assert baseline is not None and run is not None and indices is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_crazy", 1, 4, None, 4, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, indices)
    result = apply_supported_ordinary_play(run, indices)
    assert result.public.last_played_hand == "STRAIGHT"
    assert result.public.score == baseline_result.public.score * 4
    assert type(result.public.jokers[0]).__name__ == "CrazyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_greedy_joker():
    baseline = None
    run = None
    diamond_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-GREEDY-{attempt}")
        index = next(
            (
                card_index
                for card_index, card in enumerate(candidate.public.hand)
                if card.suit == "Diamonds"
            ),
            None,
        )
        if index is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-GREEDY-{attempt}")
            diamond_index = index
            break
    assert baseline is not None and run is not None and diamond_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_greedy_joker", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (diamond_index,))
    result = apply_supported_ordinary_play(run, (diamond_index,))
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 3
    )
    assert type(result.public.jokers[0]).__name__ == "GreedyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_lusty_joker():
    baseline = None
    run = None
    heart_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-LUSTY-{attempt}")
        index = next(
            (
                index
                for index, card in enumerate(candidate.public.hand)
                if card.suit == "Hearts"
            ),
            None,
        )
        if index is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-LUSTY-{attempt}")
            heart_index = index
            break
    assert baseline is not None and run is not None and heart_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_lusty_joker", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (heart_index,))
    result = apply_supported_ordinary_play(run, (heart_index,))
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 3
    )
    assert type(result.public.jokers[0]).__name__ == "LustyJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_wrathful_joker():
    baseline = None
    run = None
    spade_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-WRATHFUL-{attempt}")
        index = next(
            (
                index
                for index, card in enumerate(candidate.public.hand)
                if card.suit == "Spades"
            ),
            None,
        )
        if index is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-WRATHFUL-{attempt}")
            spade_index = index
            break
    assert baseline is not None and run is not None and spade_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_wrathful_joker", 1, 5, None, 5, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (spade_index,))
    result = apply_supported_ordinary_play(run, (spade_index,))
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 3
    )
    assert type(result.public.jokers[0]).__name__ == "WrathfulJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_fibonacci():
    baseline = None
    run = None
    fibonacci_index = None
    for attempt in range(52):
        candidate = _play_run(seed=f"R4-FIBONACCI-{attempt}")
        index = next(
            (
                index
                for index, card in enumerate(candidate.public.hand)
                if card.rank in {"A", "2", "3", "5", "8"}
            ),
            None,
        )
        if index is not None:
            baseline = candidate
            run = _play_run(seed=f"R4-FIBONACCI-{attempt}")
            fibonacci_index = index
            break
    assert baseline is not None and run is not None and fibonacci_index is not None
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_fibonacci", 2, 8, None, 8, False)
        )
    ]
    baseline_result = apply_supported_ordinary_play(baseline, (fibonacci_index,))
    result = apply_supported_ordinary_play(run, (fibonacci_index,))
    assert result.public.score - baseline_result.public.score == (
        baseline_result.public.score * 8
    )
    assert type(result.public.jokers[0]).__name__ == "FibonacciJoker"


def test_env_r4_ordinary_play_admits_exact_materialized_juggler_noop_callback():
    baseline = _play_run(seed="R4-JUGGLER-PLAY")
    run = _play_run(seed="R4-JUGGLER-PLAY")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_juggler", 1, 4, None, 4, False)
        )
    ]
    with pytest.raises(HeadlessTransitionError, match="exact Red Deck Voucher hand size"):
        apply_supported_ordinary_play(run, (0,))
    run.public.hand_size += 1

    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == baseline_result.public.score
    assert result.public.hand_size == baseline_result.public.hand_size + 1
    assert type(result.public.jokers[0]).__name__ == "JugglerJoker"


def test_env_r4_ordinary_play_admits_exact_materialized_drunkard_noop_callback():
    baseline = _play_run(seed="R4-DRUNKARD-PLAY")
    run = _play_run(seed="R4-DRUNKARD-PLAY")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_drunkard", 1, 4, None, 4, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == baseline_result.public.score
    assert result.public.discards_remaining == baseline_result.public.discards_remaining
    assert type(result.public.jokers[0]).__name__ == "DrunkardJoker"


def test_env_r4_ordinary_play_admits_exact_materialized_golden_noop_callback():
    baseline = _play_run(seed="R4-GOLDEN-PLAY")
    run = _play_run(seed="R4-GOLDEN-PLAY")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_golden", 1, 6, None, 6, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score == baseline_result.public.score
    assert result.public.money == baseline_result.public.money
    assert type(result.public.jokers[0]).__name__ == "GoldenJoker"


def test_env_r4_ordinary_play_scores_exact_materialized_bull_from_money():
    baseline = _play_run(seed="R4-BULL-PLAY")
    run = _play_run(seed="R4-BULL-PLAY")
    run.public.money = 7
    baseline.public.money = 7
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_bull", 2, 6, None, 6, False)
        )
    ]

    baseline_result = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.score - baseline_result.public.score == 14
    assert result.public.money == baseline_result.public.money == 7
    assert type(result.public.jokers[0]).__name__ == "BullJoker"


@pytest.mark.parametrize(
    "held_item",
    [PlanetCard("Mercury", "PAIR", 15, 1), Fool()],
)
def test_env_r4_ordinary_play_admits_profile_consumables_as_play_time_no_ops(
    held_item,
):
    baseline = _play_run(seed="R4-HELD-NO-OP")
    held = _play_run(seed="R4-HELD-NO-OP")
    held.public.consumables = [held_item]

    expected = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(held, (0,))

    assert result.public.score == expected.public.score
    assert result.public.hand == expected.public.hand
    assert len(result.public.consumables) == 1
    assert type(result.public.consumables[0]) is type(held_item)
    assert result.public.consumables[0].name == held_item.name


@pytest.mark.parametrize(
    "held_item",
    [
        GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3, False),
        GeneratedShopConsumableItem("Planet", "c_mercury", 3, 2, True),
    ],
)
def test_env_r4_ordinary_play_admits_generated_consumable_descriptors_as_play_time_no_ops(
    held_item,
):
    baseline = _play_run(seed="R4-GENERATED-HELD-NO-OP")
    held = _play_run(seed="R4-GENERATED-HELD-NO-OP")
    held.public.consumables = [held_item]

    expected = apply_supported_ordinary_play(baseline, (0,))
    result = apply_supported_ordinary_play(held, (0,))

    assert result.public.score == expected.public.score
    assert result.public.hand == expected.public.hand
    assert result.public.consumables == [held_item]


@pytest.mark.parametrize(
    "held_item",
    [
        GeneratedShopConsumableItem("Spectral", "c_aura", 4, 4),
        GeneratedShopConsumableItem("Tarot", "c_mercury", 3, 3),
        GeneratedShopConsumableItem("Planet", "c_unknown", 3, 3),
        GeneratedShopConsumableItem("Tarot", "c_fool", True, 3),
        GeneratedShopConsumableItem("Tarot", "c_fool", 3, -1),
        GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3, "yes"),
    ],
)
def test_env_r4_ordinary_play_rejects_unowned_or_malformed_generated_consumables(
    held_item,
):
    run = _play_run(seed="R4-GENERATED-HELD-REJECT")
    run.public.consumables = [held_item]

    with pytest.raises(HeadlessTransitionError, match="held consumable"):
        apply_supported_ordinary_play(run, (0,))


def test_env_r4_ordinary_play_admits_applied_voucher_and_rejects_observatory():
    supported = _play_run(seed="R4-VOUCHER-NO-OP")
    supported.public.vouchers = ["v_seed_money"]
    supported.public.vouchers_observed = True
    result = apply_supported_ordinary_play(supported, (0,))
    assert result.public.vouchers == ["v_seed_money"]

    unobserved = _play_run(seed="R4-VOUCHER-UNOBSERVED")
    unobserved.public.vouchers = ["v_seed_money"]
    with pytest.raises(HeadlessTransitionError, match="Voucher hand size"):
        apply_supported_ordinary_play(unobserved, (0,))

    observatory = _play_run(seed="R4-OBSERVATORY")
    observatory.public.vouchers = ["v_observatory"]
    observatory.public.consumables = [PlanetCard("Mercury", "PAIR", 15, 1)]
    with pytest.raises(HeadlessTransitionError, match="Voucher action-time"):
        apply_supported_ordinary_play(observatory, (0,))


def test_env_r4_ordinary_play_rejects_invalid_selection_and_stale_private_zone():
    run = _play_run()
    with pytest.raises(HeadlessTransitionError, match="distinct"):
        apply_supported_ordinary_play(run, (0, 0))

    stale = _play_run(seed="R4-STALE")
    stale.draw_pile.pop()
    with pytest.raises(HeadlessTransitionError, match="private/public draw zones"):
        apply_supported_ordinary_play(stale, (0,))


@pytest.mark.parametrize(
    ("joker_type", "center", "identity", "ordinary_score"),
    [
        (WalkieTalkieJoker, "j_walkie_talkie", ("4", "Clubs"), 95),
        (SmileyFaceJoker, "j_smiley", ("K", "Hearts"), 90),
    ],
)
def test_env_r4_walkie_talkie_and_smiley_face_exclude_stone_base_rank(
    joker_type, center, identity, ordinary_score,
):
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    joker = joker_type()
    joker.center = center
    run.public.jokers = [joker]
    order = run.require_playing_card_order()
    retain_original_suit_nominals(order, run.removed_original_cards)
    target = next(card for card in order if _card_signature(card) == identity)
    ordinary = deal_supported_round_start(run)
    target.enhancement = "Stone"
    stone = deal_supported_round_start(run)

    def play_target(dealt):
        index = next(
            i for i, card in enumerate(dealt.public.hand)
            if _card_signature(card) == identity
        )
        return apply_supported_ordinary_play(dealt, (index,))

    assert play_target(ordinary).public.score == ordinary_score
    assert play_target(stone).public.score == 55


def test_env_r4_midas_mask_and_sixth_sense_skip_stone_base_identity():
    # Midas Mask ignores Stone with face base rank (no Gold conversion).
    run_midas = pristine_red_white_reset("TESTSEED")
    run_midas.public.phase = "DRAW_TO_HAND"
    run_midas.public.blind.tag_key = None
    run_midas.public.hands_remaining = 4
    midas = MidasMaskJoker()
    midas.center = "j_midas_mask"
    run_midas.public.jokers = [midas]
    order = run_midas.require_playing_card_order()
    next(card for card in order if _card_signature(card) == ("K", "Hearts")).enhancement = "Stone"
    dealt_midas = deal_supported_round_start(run_midas)
    king_idx = next(i for i, c in enumerate(dealt_midas.public.hand) if c.is_stone)
    after_midas = apply_supported_ordinary_play(dealt_midas, (king_idx,))
    assert after_midas.public.score == 55
    assert after_midas.public.discard_pile[-1].enhancement == "Stone"

    # Sixth Sense ignores Stone with base rank 6 on first hand (no destroy, no Spectral).
    six_identity = None
    sixth_seed = None
    for attempt in range(50):
        candidate_seed = f"R4-SIXTH-STONE-{attempt}"
        probe = pristine_red_white_reset(candidate_seed)
        probe.public.phase = "DRAW_TO_HAND"
        probe.public.blind.tag_key = None
        probe_dealt = deal_supported_round_start(probe)
        six_card = next((c for c in probe_dealt.public.hand if c.rank == "6"), None)
        if six_card is not None:
            six_identity = _card_signature(six_card)
            sixth_seed = candidate_seed
            break
    assert six_identity is not None and sixth_seed is not None

    run_sixth = pristine_red_white_reset(sixth_seed)
    run_sixth.public.phase = "DRAW_TO_HAND"
    run_sixth.public.blind.tag_key = None
    run_sixth.public.hands_remaining = 4
    sixth = SixthSenseJoker()
    sixth.center = "j_sixth_sense"
    run_sixth.public.jokers = [sixth]
    order_sixth = run_sixth.require_playing_card_order()
    next(card for card in order_sixth if _card_signature(card) == six_identity).enhancement = "Stone"
    dealt_sixth = deal_supported_round_start(run_sixth)
    six_idx = next(i for i, c in enumerate(dealt_sixth.public.hand) if c.is_stone)
    after_sixth = apply_supported_ordinary_play(dealt_sixth, (six_idx,))
    assert after_sixth.public.score == 55
    assert len(after_sixth.require_playing_card_order()) == 52
    assert after_sixth.public.consumables == []
    assert after_sixth.public.discard_pile[-1].is_stone


def test_env_r4_vampire_consumes_stone_and_keeps_it_in_scoring_cards():
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    vampire = VampireJoker()
    vampire.center = "j_vampire"
    run.public.jokers = [vampire]
    order = run.require_playing_card_order()
    next(card for card in order if _card_signature(card) == ("4", "Clubs")).enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    ace_idx = next(i for i, c in enumerate(dealt.public.hand) if _card_signature(c) == ("A", "Hearts"))
    stone_idx = next(i for i, c in enumerate(dealt.public.hand) if c.is_stone)

    public_stone = public_observation_state(dealt.public).hand[stone_idx]
    assert _card_signature(public_stone) == ("?", "?")
    assert public_stone.is_stone

    result = apply_supported_ordinary_play(dealt, (ace_idx, stone_idx))

    # Vampire consumes Stone before scoring while keeping the card in scoring_hand:
    # High Card (5) + Ace (11) + ex-Stone 4 (4) = 20 chips, * 1.1 = 22.
    assert result.public.score == 22
    assert result.public.jokers[0].x_mult == pytest.approx(1.1)
    assert all(card.enhancement is None for card in result.public.discard_pile)
    revealed = public_observation_state(result.public).discard_pile[-1]
    assert _card_signature(revealed) == ("4", "Clubs")


def test_env_r4_stone_scores_with_blue_and_half_and_can_be_copied_by_dna():
    run = pristine_red_white_reset("TESTSEED")
    run.public.phase = "DRAW_TO_HAND"
    run.public.blind.tag_key = None
    run.public.hands_remaining = 4
    blue = BlueJoker()
    blue.center = "j_blue_joker"
    half = HalfJoker()
    half.center = "j_half"
    run.public.jokers = [blue, half]
    order = run.require_playing_card_order()
    next(card for card in order if _card_signature(card) == ("K", "Hearts")).enhancement = "Stone"
    dealt = deal_supported_round_start(run)
    stone_idx = next(i for i, c in enumerate(dealt.public.hand) if c.is_stone)

    result = apply_supported_ordinary_play(dealt, (stone_idx,))
    # High Card (5) + Stone (50) + Blue (44 * 2 = 88) = 143 chips; Mult 1 + Half (20) = 21 -> 3003.
    assert result.public.score == 3003

    dna_run = pristine_red_white_reset("TESTSEED")
    dna_run.public.phase = "DRAW_TO_HAND"
    dna_run.public.blind.tag_key = None
    dna_run.public.hands_remaining = 4
    dna = DNAJoker()
    dna.center = "j_dna"
    dna_run.public.jokers = [dna]
    next(card for card in dna_run.require_playing_card_order() if _card_signature(card) == ("K", "Hearts")).enhancement = "Stone"
    dealt_dna = deal_supported_round_start(dna_run)
    dna_stone_idx = next(i for i, c in enumerate(dealt_dna.public.hand) if c.is_stone)
    copied_run = apply_supported_ordinary_play(dealt_dna, (dna_stone_idx,))

    original = copied_run.discard_pile[-1]
    copied = copied_run.require_playing_card_order()[-1]
    assert original.is_stone and copied.is_stone
    assert _card_signature(original) == _card_signature(copied) == ("K", "Hearts")
    assert original is not copied
    assert any(card is copied for card in copied_run.public.hand)
    assert any(card is copied for card in copied_run.public.owned_deck)
    assert copied_run.public.score == 55
