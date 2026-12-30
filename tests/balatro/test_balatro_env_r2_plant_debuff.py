import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import prepare_supported_plant_start, start_supported_plant
from games.balatro.env.boss_debuffs import clear_plant_face_debuff
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.abstract_joker import AbstractJoker
from games.balatro.jokers.banner import BannerJoker
from games.balatro.jokers.blue_joker import BlueJoker
from games.balatro.jokers.half_joker import HalfJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.even_steven import EvenStevenJoker
from games.balatro.jokers.fibonacci import FibonacciJoker
from games.balatro.jokers.gluttonous_joker import GluttonousJoker
from games.balatro.jokers.greedy_joker import GreedyJoker
from games.balatro.jokers.lusty_joker import LustyJoker
from games.balatro.jokers.odd_todd import OddToddJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.jokers.wrathful_joker import WrathfulJoker
from games.balatro.jokers.pareidolia import PareidoliaJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.photograph import PhotographJoker
from games.balatro.jokers.scary_face import ScaryFaceJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.state import BalatroState


def _run(*, pareidolia: bool = False, seed: str = "PLANT") -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 4
    state.round = 8
    state.blind = Blind(BlindType.BOSS, 20000)
    state.boss_name = "The Plant"
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    if pareidolia:
        state.jokers = [PareidoliaJoker()]
    return HeadlessRunState(public=state, seed=seed)


def _identity(card):
    return card.rank, card.suit


def test_env_r2_plant_predeal_debuffs_natural_twelve_face_cards_without_pareidolia():
    result = prepare_supported_plant_start(_run())

    cards = result.require_playing_card_order()
    assert result.public.phase == "DRAW_TO_HAND"
    assert result.public.round == 9
    assert sum(card.debuffed for card in cards) == 12
    assert all(card.debuffed is (card.rank in {"J", "Q", "K"}) for card in cards)


def test_env_r2_plant_pareidolia_makes_all_fifty_two_cards_face_for_boss_check():
    result = prepare_supported_plant_start(_run(pareidolia=True))

    cards = result.require_playing_card_order()
    assert len(cards) == 52
    assert all(card.debuffed for card in cards)


def test_env_r2_plant_full_start_preserves_face_debuffs_through_shuffle_and_deal():
    result = start_supported_plant(_run(seed="PLANT-DEAL"))

    assert result.public.phase == "SELECTING_HAND"
    assert len(result.public.hand) == 8
    assert len(result.draw_pile) == 44
    assert result.public.owned_deck is not None
    assert sum(card.debuffed for card in result.public.owned_deck) == 12
    for card in result.public.hand + result.draw_pile:
        assert card.debuffed is (card.rank in {"J", "Q", "K"})


def test_env_r2_plant_pareidolia_does_not_change_shuffle_or_draw_identity():
    natural = start_supported_plant(_run(seed="SAME-PLANT"))
    all_face = start_supported_plant(_run(pareidolia=True, seed="SAME-PLANT"))

    assert [_identity(card) for card in all_face.public.hand] == [
        _identity(card) for card in natural.public.hand
    ]
    assert [_identity(card) for card in all_face.draw_pile] == [
        _identity(card) for card in natural.draw_pile
    ]
    assert all_face.rng_snapshot() == natural.rng_snapshot()
    assert sum(card.debuffed for card in natural.require_playing_card_order()) == 12
    assert sum(card.debuffed for card in all_face.require_playing_card_order()) == 52


@pytest.mark.parametrize("pareidolia", [False, True])
def test_env_r2_plant_cleanup_clears_exact_owned_debuff_pattern_without_zone_or_rng_change(
    pareidolia,
):
    active = start_supported_plant(_run(pareidolia=pareidolia))
    before_hand = [_identity(card) for card in active.public.hand]
    before_draw = [_identity(card) for card in active.draw_pile]
    before_rng = active.rng_snapshot()

    result = clear_plant_face_debuff(active)

    assert all(not card.debuffed for card in result.require_playing_card_order())
    assert [_identity(card) for card in result.public.hand] == before_hand
    assert [_identity(card) for card in result.draw_pile] == before_draw
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize("pareidolia", [False, True])
def test_env_r2_plant_applies_effective_face_debuff_to_stone(pareidolia):
    run = _run(pareidolia=pareidolia)
    order = run.require_playing_card_order()
    king = next(card for card in order if _identity(card) == ("K", "Hearts"))
    king.enhancement = "Stone"

    active = start_supported_plant(run)

    (stone,) = [card for card in active.require_playing_card_order() if card.is_stone]
    assert _identity(stone) == ("K", "Hearts")
    assert stone.debuffed is pareidolia
    assert sum(card.debuffed for card in active.require_playing_card_order()) == (
        52 if pareidolia else 11
    )
    cleared = clear_plant_face_debuff(active)
    assert not any(card.debuffed for card in cleared.require_playing_card_order())
    assert sum(card.is_stone for card in cleared.require_playing_card_order()) == 1
    assert cleared.rng_snapshot() == active.rng_snapshot()


@pytest.mark.parametrize(
    ("joker_type", "center", "score"),
    [
        (None, None, 55),
        (FlatMultJoker, "j_joker", 275),
        (AbstractJoker, "j_abstract", 220),
        (BannerJoker, "j_banner", 145),
        (BlueJoker, "j_blue_joker", 143),
        (HalfJoker, "j_half", 1155),
    ],
)
def test_env_r4_plant_scores_a_stone_and_rejects_an_inexact_debuff(joker_type, center, score):
    baseline = start_supported_plant(_run())
    target = _identity(baseline.public.hand[0])
    run = _run()
    stone = next(card for card in run.require_playing_card_order() if _identity(card) == target)
    stone.enhancement = "Stone"
    if joker_type is not None:
        joker = joker_type()
        joker.center = center
        run.public.jokers = [joker]
    dealt = start_supported_plant(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == score
    assert result.public.discard_pile[-1].is_stone
    dealt.public.hand[index].debuffed = True
    with pytest.raises(HeadlessTransitionError, match="unowned card debuff"):
        apply_supported_ordinary_play(dealt, (index,))


@pytest.mark.parametrize(
    ("joker_type", "center", "identity", "base_score"),
    [
        (EvenStevenJoker, "j_even_steven", ("8", "Clubs"), 65),
        (FibonacciJoker, "j_fibonacci", ("8", "Clubs"), 117),
        (GluttonousJoker, "j_gluttenous_joker", ("8", "Clubs"), 52),
        (GreedyJoker, "j_greedy_joker", ("7", "Diamonds"), 48),
        (LustyJoker, "j_lusty_joker", ("4", "Hearts"), 36),
        (OddToddJoker, "j_odd_todd", ("7", "Clubs"), 43),
        (ScholarJoker, "j_scholar", ("A", "Spades"), 180),
        (WrathfulJoker, "j_wrathful_joker", ("A", "Spades"), 64),
    ],
)
def test_env_r4_plant_rank_and_suit_jokers_ignore_stone_identity(
    joker_type, center, identity, base_score,
):
    run = _run()
    joker = joker_type()
    joker.center = center
    run.public.jokers = [joker]
    ordinary = start_supported_plant(run)
    card = next(card for card in run.require_playing_card_order() if _identity(card) == identity)
    card.enhancement = "Stone"
    stone = start_supported_plant(run)

    def score_target(dealt):
        index = next(i for i, card in enumerate(dealt.public.hand) if _identity(card) == identity)
        return apply_supported_ordinary_play(dealt, (index,)).public.score

    assert score_target(ordinary) == base_score
    assert score_target(stone) == 55


def test_env_r4_plant_raised_fist_ignores_the_held_stone():
    run = _run()
    joker = RaisedFistJoker()
    joker.center = "j_raised_fist"
    run.public.jokers = [joker]
    ordinary = start_supported_plant(run)
    lowest = next(card for card in run.require_playing_card_order() if _identity(card) == ("3", "Clubs"))
    lowest.enhancement = "Stone"
    modified = start_supported_plant(run)

    def play_ace(dealt):
        index = next(i for i, card in enumerate(dealt.public.hand) if _identity(card) == ("A", "Spades"))
        return apply_supported_ordinary_play(dealt, (index,))

    assert play_ace(ordinary).public.score == 112
    assert play_ace(modified).public.score == 144


@pytest.mark.parametrize(
    ("face_joker", "center"),
    [
        (None, None),
        (PhotographJoker, "j_photograph"),
        (ScaryFaceJoker, "j_scary_face"),
        (SmileyFaceJoker, "j_smiley"),
    ],
)
def test_env_r4_plant_splash_scores_stone_and_skips_a_debuffed_face(face_joker, center):
    run = _run()
    baseline = start_supported_plant(run)
    target = _identity(next(card for card in baseline.public.hand if not card.debuffed))
    stone = next(card for card in run.require_playing_card_order() if _identity(card) == target)
    stone.enhancement = "Stone"
    joker = SplashJoker()
    joker.center = "j_splash"
    run.public.jokers = [joker]
    if face_joker is not None:
        other = face_joker()
        other.center = center
        run.public.jokers.append(other)
    dealt = start_supported_plant(run)
    stone_index = next(i for i, card in enumerate(dealt.public.hand) if card.is_stone)
    face_index = next(i for i, card in enumerate(dealt.public.hand) if card.debuffed)

    result = apply_supported_ordinary_play(dealt, (face_index, stone_index))

    assert result.public.score == 55
    assert sum(card.is_stone for card in result.public.discard_pile) == 1
    assert sum(card.debuffed for card in result.public.discard_pile) == 1


def test_env_r2_plant_start_isolates_input_cards_and_rng():
    run = _run(pareidolia=True)
    before_rng = run.rng_snapshot()

    result = start_supported_plant(run)

    assert all(not card.debuffed for card in run.require_playing_card_order())
    assert run.public.phase == "BLIND_SELECT"
    assert run.public.round == 8
    assert run.rng_snapshot() == before_rng
    assert all(card.debuffed for card in result.require_playing_card_order())
    assert result.rng_snapshot() != before_rng


def test_env_r2_plant_rejects_preexisting_unknown_debuff_and_permanent_mutation():
    run = _run()
    run.public.deck[0].debuffed = True
    before_rng = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="clean pre-blind"):
        start_supported_plant(run)
    assert run.rng_snapshot() == before_rng

    run = _run()
    run.public.deck[0].permanent_bonus = 1
    before_rng = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="modified playing cards"):
        start_supported_plant(run)
    assert run.rng_snapshot() == before_rng


def test_env_r2_plant_preserves_hiker_chips_on_a_debuffed_face():
    run = _run()
    face = next(card for card in run.public.deck if card.rank == "J")
    face.permanent_bonus = 5
    active = start_supported_plant(run)
    dealt = next(card for card in active.require_playing_card_order() if _identity(card) == _identity(face))
    assert dealt.debuffed and dealt.permanent_bonus == 5


def test_env_r2_plant_admits_original_glass_and_disables_its_shatter():
    run = _run()
    original = next(card for card in run.require_playing_card_order() if (card.rank, card.suit) == ("J", "Diamonds"))
    original.enhancement = "Glass"
    dealt = start_supported_plant(run)
    index = next(i for i, card in enumerate(dealt.public.hand) if card.is_glass)
    assert dealt.public.hand[index].debuffed

    result = apply_supported_ordinary_play(dealt, (index,))

    assert result.public.score == 5
    assert result.discard_pile[-1].is_glass
    assert result.removed_original_cards == ()
    assert result.rng_snapshot() == dealt.rng_snapshot()


def test_env_r2_plant_cleanup_rejects_unowned_debuff_pattern():
    active = start_supported_plant(_run())
    nonface = next(card for card in active.require_playing_card_order() if card.rank == "A")
    nonface.debuffed = True

    with pytest.raises(HeadlessTransitionError, match="unowned card debuff"):
        clear_plant_face_debuff(active)


def test_env_r2_plant_gate_rejects_other_boss():
    run = _run()
    run.public.boss_name = "The Pillar"

    with pytest.raises(HeadlessTransitionError, match="requires The Plant"):
        prepare_supported_plant_start(run)
