from types import SimpleNamespace

import pytest

from games.balatro.actions import DISCARD_CARDS, PLAY_CARDS, BalatroAction
from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.deal import deal_supported_round_start
from games.balatro.env.tactical_transition import (
    apply_planned_tactical_step,
    apply_supported_tactical_discard,
)
from games.balatro.env.shop_items import (
    GeneratedShopJokerItem,
    materialize_generated_shop_joker_for_acquisition,
)
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.spectral_inventory import GeneratedHeldSpectral
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.jokers.midas_mask import MidasMaskJoker
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.splash import SplashJoker
from games.balatro.jokers.supernova import SupernovaJoker
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.state import BalatroState


def _dealt_run(*, seed="R4-DISCARD"):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.discards_remaining = 3
    state.discards_used = 0
    run = HeadlessRunState(public=state, seed=seed)
    return deal_supported_round_start(run)


def _ordinary_play_run(*, seed="R4-PLAY-BRIDGE", requirement=9999):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.discards_remaining = 3
    state.discards_used = 0
    state.blind = Blind(BlindType.SMALL, requirement)
    run = HeadlessRunState(public=state, seed=seed)
    return deal_supported_round_start(run)


def _card_signature(card):
    return (
        card.rank,
        card.suit,
        card.enhancement,
        card.edition,
        card.seal,
        card.permanent_bonus,
    )


def _state_signature(run):
    return (
        tuple(_card_signature(card) for card in run.public.hand),
        tuple(_card_signature(card) for card in run.public.deck),
        tuple(_card_signature(card) for card in run.public.discard_pile),
        tuple(_card_signature(card) for card in run.draw_pile),
        tuple(_card_signature(card) for card in run.discard_pile),
        run.public.discards_remaining,
        run.public.discards_used,
        run.public.score,
        run.public.hands_remaining,
        run.public.phase,
        tuple(sorted(run.public.hand_play_counts.items())),
        tuple(sorted(run.public.round_hand_play_counts.items())),
        run.rng_snapshot(),
    )


def test_env_r4_baseline_discard_moves_in_visible_order_updates_counters_and_refills():
    run = _dealt_run()
    selected = [_card_signature(run.public.hand[index]) for index in (1, 3)]
    rng_before = run.rng_snapshot()

    result = apply_supported_tactical_discard(run, (3, 1))

    assert [_card_signature(card) for card in result.public.discard_pile[-2:]] == selected
    assert [_card_signature(card) for card in result.discard_pile[-2:]] == selected
    assert len(result.public.hand) == result.public.hand_size == 8
    assert len(result.public.deck) == 42
    assert len(result.draw_pile) == 42
    assert result.public.discards_remaining == 2
    assert result.public.discards_used == 1
    assert result.public.phase == "SELECTING_HAND"
    assert result.rng_snapshot() == rng_before

    assert len(run.public.hand) == 8
    assert len(run.public.deck) == 44
    assert run.public.discard_pile == []
    assert run.discard_pile == []
    assert run.public.discards_remaining == 3
    assert run.public.discards_used == 0


def test_env_r4_baseline_discard_is_replay_deterministic_for_same_seed():
    left = apply_supported_tactical_discard(_dealt_run(seed="REPLAY"), (0, 2, 4))
    right = apply_supported_tactical_discard(_dealt_run(seed="REPLAY"), (4, 0, 2))

    assert _state_signature(left) == _state_signature(right)


@pytest.mark.parametrize(
    "indices, message",
    [
        ((), "1 to 5"),
        ((0, 0), "distinct"),
        ((-1,), "outside"),
        ((8,), "outside"),
        ((True,), "exact integers"),
    ],
)
def test_env_r4_baseline_discard_rejects_invalid_visible_indices(indices, message):
    run = _dealt_run()
    before = _state_signature(run)

    with pytest.raises(HeadlessTransitionError, match=message):
        apply_supported_tactical_discard(run, indices)

    assert _state_signature(run) == before


def test_env_r4_baseline_discard_fails_closed_without_purple_seal_authority():
    run = _dealt_run()
    run.public.hand[0].seal = "Purple"
    before = _state_signature(run)

    with pytest.raises(HeadlessTransitionError, match="Tarot/Planet generation pool"):
        apply_supported_tactical_discard(run, (0,))

    assert _state_signature(run) == before


def test_env_r4_baseline_discard_fails_closed_on_boss_or_joker_callbacks():
    boss_run = _dealt_run()
    boss_run.public.boss_name = "The Water"
    with pytest.raises(HeadlessTransitionError, match="boss discard callbacks"):
        apply_supported_tactical_discard(boss_run, (0,))

    joker_run = _dealt_run()
    joker_run.public.jokers = [object()]
    with pytest.raises(HeadlessTransitionError, match="Joker discard callbacks"):
        apply_supported_tactical_discard(joker_run, (0,))


def test_env_r4_baseline_discard_admits_exact_materialized_droll_noop_callback():
    run = _dealt_run(seed="R4-DROLL-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_droll", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "DrollJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_even_steven_noop_callback():
    run = _dealt_run(seed="R4-EVEN-STEVEN-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_even_steven", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "EvenStevenJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_devious_noop_callback():
    run = _dealt_run(seed="R4-DEVIOUS-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_devious", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "DeviousJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_gluttonous_noop_callback():
    run = _dealt_run(seed="R4-GLUTTONOUS-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_gluttenous_joker", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "GluttonousJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_scholar_noop_callback():
    run = _dealt_run(seed="R4-SCHOLAR-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_scholar", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "ScholarJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_blue_joker_noop_callback():
    run = _dealt_run(seed="R4-BLUE-JOKER-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_blue_joker", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert len(result.public.deck) == len(run.public.deck) - 1
    assert type(result.public.jokers[0]).__name__ == "BlueJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_jolly_noop_callback():
    run = _dealt_run(seed="R4-JOLLY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_jolly", 1, 3, None, 3, False)
        )
    ]
    before = _card_signature(run.public.hand[0])

    result = apply_supported_tactical_discard(run, (0,))

    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "JollyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_sly_noop_callback():
    run = _dealt_run(seed="R4-SLY-DISCARD")
    run.public.jokers = [materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_sly", 1, 3, None, 3, False)
    )]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "SlyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_wily_noop_callback():
    run = _dealt_run(seed="R4-WILY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_wily", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "WilyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_abstract_noop_callback():
    run = _dealt_run(seed="R4-ABSTRACT-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_abstract", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "AbstractJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_photograph_noop_callback():
    run = _dealt_run(seed="R4-PHOTOGRAPH-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_photograph", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "PhotographJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_half_noop_callback():
    run = _dealt_run(seed="R4-HALF-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_half", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "HalfJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_mystic_summit_noop_callback():
    run = _dealt_run(seed="R4-MYSTIC-SUMMIT-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_mystic_summit", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "MysticSummitJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_banner_noop_callback():
    run = _dealt_run(seed="R4-BANNER-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_banner", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "BannerJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_scary_face_noop_callback():
    run = _dealt_run(seed="R4-SCARY-FACE-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_scary_face", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "ScaryFaceJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_walkie_talkie_noop_callback():
    run = _dealt_run(seed="R4-WALKIE-TALKIE-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_walkie_talkie", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "WalkieTalkieJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_smiley_face_noop_callback():
    run = _dealt_run(seed="R4-SMILEY-FACE-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_smiley", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "SmileyFaceJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_raised_fist_noop_callback():
    run = _dealt_run(seed="R4-RAISED-FIST-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_raised_fist", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "RaisedFistJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_clever_joker_noop_callback():
    run = _dealt_run(seed="R4-CLEVER-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_clever", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "CleverJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_mad_joker_noop_callback():
    run = _dealt_run(seed="R4-MAD-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_mad", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "MadJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_zany_joker_noop_callback():
    run = _dealt_run(seed="R4-ZANY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_zany", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "ZanyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_crafty_joker_noop_callback():
    run = _dealt_run(seed="R4-CRAFTY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_crafty", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "CraftyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_crazy_joker_noop_callback():
    run = _dealt_run(seed="R4-CRAZY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_crazy", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "CrazyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_greedy_joker_noop_callback():
    run = _dealt_run(seed="R4-GREEDY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_greedy_joker", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "GreedyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_lusty_joker_noop_callback():
    run = _dealt_run(seed="R4-LUSTY-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_lusty_joker", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "LustyJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_wrathful_joker_noop_callback():
    run = _dealt_run(seed="R4-WRATHFUL-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_wrathful_joker", 1, 5, None, 5, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "WrathfulJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_fibonacci_noop_callback():
    run = _dealt_run(seed="R4-FIBONACCI-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_fibonacci", 2, 8, None, 8, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "FibonacciJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_juggler_noop_callback():
    run = _dealt_run(seed="R4-JUGGLER-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_juggler", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "JugglerJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_drunkard_noop_callback():
    run = _dealt_run(seed="R4-DRUNKARD-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_drunkard", 1, 4, None, 4, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "DrunkardJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_golden_noop_callback():
    run = _dealt_run(seed="R4-GOLDEN-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_golden", 1, 6, None, 6, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "GoldenJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_bull_noop_callback():
    run = _dealt_run(seed="R4-BULL-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_bull", 2, 6, None, 6, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "BullJoker"


def test_env_r4_baseline_discard_admits_exact_materialized_rocket_noop_callback():
    run = _dealt_run(seed="R4-ROCKET-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_rocket", 2, 6, None, 6, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "RocketJoker"


def test_env_r4_generated_mime_retriggers_raised_fist_during_play():
    run = _ordinary_play_run(seed=9)
    unmodified = apply_supported_ordinary_play(run, (0,))
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_raised_fist", 1, 5, None, 5, False)
        )
    ]
    once = apply_supported_ordinary_play(run, (0,))
    run.public.jokers.append(
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_mime", 2, 5, None, 5, False)
        )
    )

    twice = apply_supported_ordinary_play(run, (0,))

    fist_contribution = once.public.score - unmodified.public.score
    assert fist_contribution > 0
    assert twice.public.score - once.public.score == fist_contribution
    assert twice.rng_snapshot() == once.rng_snapshot()


def test_env_r4_exact_held_spectral_is_inert_during_play():
    run = _ordinary_play_run()
    baseline = apply_supported_ordinary_play(run, (0,))
    spectral = GeneratedHeldSpectral("c_cryptid", 4)
    run.public.consumables = [spectral]

    result = apply_supported_ordinary_play(run, (0,))

    assert result.public.consumables == [spectral]
    assert result.public.score == baseline.public.score
    assert result.rng_snapshot() == baseline.rng_snapshot()


def test_env_r4_cloud9_is_inert_during_player_discard():
    run = _dealt_run(seed="CLOUD9-DISCARD")
    baseline = apply_supported_tactical_discard(run, (0,))
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_cloud_9", 2, 7, None, 7, False)
        )
    ]

    result = apply_supported_tactical_discard(run, (0,))

    assert result.public.discard_pile == baseline.public.discard_pile
    assert result.public.hand == baseline.public.hand
    assert result.public.money == baseline.public.money
    assert result.rng_snapshot() == baseline.rng_snapshot()


@pytest.mark.parametrize("initial_chips", [0, True, -3, 2])
def test_env_r4_castle_discard_growth_requires_exact_state(initial_chips):
    run = _dealt_run(seed="CASTLE-DISCARD")
    run.castle_suit = run.public.hand[0].suit
    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_castle", 2, 6, None, 6, False),
        castle_suit=run.castle_suit,
    )
    joker.chips = initial_chips
    run.public.jokers = [joker]

    if type(initial_chips) is int and initial_chips == 0:
        result = apply_supported_tactical_discard(run, (0,))
        assert result.public.jokers[0].chips == 3
    else:
        with pytest.raises(HeadlessTransitionError, match="Joker discard callbacks"):
            apply_supported_tactical_discard(run, (0,))
    assert joker.chips is initial_chips


def test_env_r4_baseline_discard_admits_exact_materialized_vampire_noop_callback():
    run = _dealt_run(seed="R4-VAMPIRE-DISCARD")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_vampire", 2, 7, None, 7, False)
        )
    ]
    before = _card_signature(run.public.hand[0])
    result = apply_supported_tactical_discard(run, (0,))
    assert _card_signature(result.public.discard_pile[-1]) == before
    assert result.public.discards_remaining == 2
    assert type(result.public.jokers[0]).__name__ == "VampireJoker"


def test_env_r4_baseline_discard_requires_authoritative_private_draw_zone():
    run = _dealt_run()
    run.draw_pile.pop()

    with pytest.raises(HeadlessTransitionError, match="private/public draw zones"):
        apply_supported_tactical_discard(run, (0,))


class _DiscardDecisionEngine:
    def __init__(self, indices):
        self.indices = tuple(indices)
        self.observation = None

    def decide(self, state):
        self.observation = state
        return SimpleNamespace(
            action=BalatroAction(
                DISCARD_CARDS,
                cards=[state.hand[index] for index in self.indices],
            )
        )


class _PlayDecisionEngine:
    def __init__(self):
        self.observation = None

    def decide(self, state):
        self.observation = state
        return SimpleNamespace(action=BalatroAction(PLAY_CARDS, cards=[state.hand[0]]))


def test_env_r4_decision_engine_bridge_executes_discard_by_public_visible_positions():
    run = _dealt_run(seed="BRIDGE")
    selected = [_card_signature(run.public.hand[index]) for index in (0, 2)]
    decision_engine = _DiscardDecisionEngine((2, 0))

    result = apply_planned_tactical_step(run, decision_engine)

    assert [_card_signature(card) for card in result.public.discard_pile[-2:]] == selected
    assert result.public.discards_remaining == 2
    assert decision_engine.observation is not run.public


def test_env_r4_decision_engine_bridge_masks_face_down_identity_before_selection():
    run = _dealt_run(seed="MASK")
    hidden_signature = _card_signature(run.public.hand[0])
    run.public.hand[0].face_down = True
    decision_engine = _DiscardDecisionEngine((0,))

    result = apply_planned_tactical_step(run, decision_engine)

    observed = decision_engine.observation.hand[0]
    assert observed.face_down is True
    assert observed.rank == "?"
    assert observed.suit == "?"
    assert observed.live_id is None
    assert _card_signature(result.public.discard_pile[-1]) == hidden_signature


def test_env_r4_decision_engine_bridge_executes_supported_ordinary_play():
    run = _ordinary_play_run(seed="PLAY-OPEN")
    selected = _card_signature(run.public.hand[0])
    decision_engine = _PlayDecisionEngine()

    result = apply_planned_tactical_step(run, decision_engine)

    assert result.public.phase == "SELECTING_HAND"
    assert result.public.score > 0
    assert result.public.hands_remaining == 3
    assert _card_signature(result.public.discard_pile[-1]) == selected
    assert decision_engine.observation is not run.public


def test_env_r4_decision_engine_bridge_executes_materialized_vampire_play():
    run = _ordinary_play_run(seed="PLAY-VAMPIRE")
    run.public.jokers = [
        materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_vampire", 2, 7, None, 7, False)
        )
    ]

    result = apply_planned_tactical_step(run, _PlayDecisionEngine())

    assert result.public.score > 0
    assert type(result.public.jokers[0]).__name__ == "VampireJoker"
    assert result.public.jokers[0].x_mult == 1.0


@pytest.mark.parametrize("x_mult", (True, float("nan"), float("inf"), 0.9, 1.05))
def test_env_r4_vampire_tactical_state_fails_closed(x_mult):
    run = _ordinary_play_run(seed="PLAY-VAMPIRE-MALFORMED")
    vampire = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_vampire", 2, 7, None, 7, False)
    )
    vampire.x_mult = x_mult
    run.public.jokers = [vampire]

    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_planned_tactical_step(run, _PlayDecisionEngine())


@pytest.mark.parametrize("dna_before_vampire", [True, False])
def test_env_r4_dna_copies_once_at_its_joker_position(dna_before_vampire):
    run = _ordinary_play_run(seed=9)
    dna = DNAJoker()
    dna.center = "j_dna"
    midas = MidasMaskJoker()
    midas.center = "j_midas_mask"
    vampire = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_vampire", 2, 7, None, 7, False)
    )
    run.public.jokers = [midas, dna, vampire] if dna_before_vampire else [midas, vampire, dna]
    assert run.public.hand[1].rank == "K"

    result = apply_supported_ordinary_play(run, (1,))

    source = result.discard_pile[-1]
    copied = result.require_playing_card_order()[-1]
    assert result.public.hand[-1] is copied and copied is not source
    assert copied.rank == source.rank == "K"
    assert source.enhancement is None
    assert copied.enhancement == ("Gold" if dna_before_vampire else None)
    assert len(result.draw_pile) == len(run.draw_pile)
    assert len(result.public.owned_deck) == 53
    assert len(run.public.owned_deck) == 52
    assert result.rng_snapshot() == run.rng_snapshot()

    later = apply_supported_ordinary_play(result, (0,))
    assert len(later.public.owned_deck) == 53
    assert len(later.draw_pile) == len(result.draw_pile) - 1


def test_env_r4_dna_does_not_copy_multi_card_first_hand():
    run = _ordinary_play_run(seed=9)
    dna = DNAJoker()
    dna.center = "j_dna"
    run.public.jokers = [dna]

    result = apply_supported_ordinary_play(run, (0, 1))

    assert len(result.public.owned_deck) == 52
    assert len(result.draw_pile) == len(run.draw_pile) - 2


def test_env_r4_dna_does_not_admit_multiple_copy_callbacks():
    run = _ordinary_play_run(seed=9)
    run.public.jokers = [DNAJoker(), DNAJoker()]
    for joker in run.public.jokers:
        joker.center = "j_dna"

    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_supported_ordinary_play(run, (0,))


@pytest.mark.parametrize("midas_first", [True, False])
def test_env_r4_midas_and_vampire_preserve_card_identity_and_before_score_order(midas_first):
    run = _ordinary_play_run(seed=9)
    midas = MidasMaskJoker()
    midas.center = "j_midas_mask"
    vampire = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_vampire", 2, 7, None, 7, False)
    )
    run.public.jokers = [midas, vampire] if midas_first else [vampire, midas]
    indices = (0, 1, 2, 4, 5)
    assert [run.public.hand[i].rank for i in indices] == ["A", "K", "Q", "J", "10"]

    result = apply_supported_ordinary_play(run, indices)

    assert result.public.last_played_hand == "STRAIGHT_FLUSH"
    actual_vampire = next(joker for joker in result.public.jokers if joker.center == "j_vampire")
    assert actual_vampire.x_mult == pytest.approx(1.3 if midas_first else 1)
    gold_ranks = [card.rank for card in result.discard_pile if card.enhancement == "Gold"]
    assert gold_ranks == ([] if midas_first else ["K", "Q", "J"])
    assert {id(card) for card in result.discard_pile} <= {
        id(card) for card in result.public.owned_deck
    }
    assert vampire.x_mult == 1
    assert all(card.enhancement is None for card in run.public.owned_deck)
    assert apply_supported_ordinary_play(result, (0,)).public.score > result.public.score


def test_env_r4_decision_engine_bridge_keeps_unsupported_play_effects_fail_closed():
    run = _ordinary_play_run(seed="PLAY-CLOSED")
    run.public.jokers = [object()]
    before = _state_signature(run)

    with pytest.raises(HeadlessTransitionError, match="Joker callbacks"):
        apply_planned_tactical_step(run, _PlayDecisionEngine())

    assert _state_signature(run) == before


def test_env_r4_decision_engine_bridge_rejects_selected_card_not_from_observation():
    run = _dealt_run(seed="FOREIGN")

    class ForeignDecisionEngine:
        def decide(self, state):
            foreign = state.hand[0].__class__("A", "Spades")
            return SimpleNamespace(action=BalatroAction(DISCARD_CARDS, cards=[foreign]))

    with pytest.raises(HeadlessTransitionError, match="outside its public observation"):
        apply_planned_tactical_step(run, ForeignDecisionEngine())


def test_env_r4_decision_engine_bridge_rejects_legacy_plan_only_shape():
    run = _dealt_run(seed="PLAN-ONLY")

    class PlanOnly:
        def plan(self, state):
            return SimpleNamespace(
                action=BalatroAction(DISCARD_CARDS, cards=[state.hand[0]])
            )

    with pytest.raises(TypeError, match=r"provide decide\(state\)"):
        apply_planned_tactical_step(run, PlanOnly())


def test_env_r4_splash_scores_a_pair_kicker_without_changing_hand_history():
    run = _ordinary_play_run()
    indices = (0, 3, 4)
    assert [run.public.hand[index].rank for index in indices] == ["K", "8", "8"]
    baseline = apply_supported_ordinary_play(run, indices)
    joker = SplashJoker()
    joker.center = "j_splash"
    run.public.jokers = [joker]

    result = apply_supported_ordinary_play(run, indices)

    assert baseline.public.score == 52
    assert result.public.score == 72
    assert result.public.last_played_hand == baseline.public.last_played_hand == "PAIR"
    assert result.public.hand_play_counts == baseline.public.hand_play_counts
    assert result.public.round_hand_play_counts == baseline.public.round_hand_play_counts
    assert [_card_signature(card) for card in result.discard_pile] == [
        _card_signature(card) for card in baseline.discard_pile
    ]
    assert result.rng_snapshot() == baseline.rng_snapshot()


def test_env_r4_supernova_reads_the_committed_run_count_once():
    run = _ordinary_play_run()
    run.public.hand_play_counts.update(PAIR=3, HIGH_CARD=8)
    joker = SupernovaJoker()
    joker.center = "j_supernova"
    run.public.jokers = [joker]

    result = apply_supported_ordinary_play(run, (0, 3, 4))

    assert result.public.last_played_hand == "PAIR"
    assert result.public.score == 156
    assert result.public.hand_play_counts["PAIR"] == 4
    assert result.public.round_hand_play_counts["PAIR"] == 1
    assert result.public.hand_play_counts["HIGH_CARD"] == 8
    assert run.public.hand_play_counts["PAIR"] == 3


def test_env_r4_green_grows_on_play_and_loses_once_per_discard_with_zero_floor():
    run = _ordinary_play_run()
    joker = GreenJoker()
    joker.center = "j_green_joker"
    run.public.jokers = [joker]

    at_floor = apply_supported_tactical_discard(run, (1, 2))
    assert at_floor.public.jokers[0].mult == 0

    assert run.public.hand[0].rank == "K"
    first = apply_supported_ordinary_play(run, (0,))
    assert first.public.score == 30
    assert first.public.jokers[0].mult == 1

    discarded = apply_supported_tactical_discard(first, (0, 1, 2))
    assert discarded.public.jokers[0].mult == 0
    assert first.public.jokers[0].mult == 1
    assert run.public.jokers[0].mult == 0
