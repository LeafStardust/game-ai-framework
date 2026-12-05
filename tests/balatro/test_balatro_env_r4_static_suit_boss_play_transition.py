import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_start import start_supported_static_suit_debuff_boss
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.serialization import serialize_headless_run_state
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.scoring import BalatroScorer
from games.balatro.state import BalatroState


STATIC_SUIT_BOSSES = (
    ("The Goad", "Spades"),
    ("The Window", "Diamonds"),
    ("The Head", "Hearts"),
    ("The Club", "Clubs"),
)


def _static_suit_run(
    boss_name: str,
    *,
    seed: str,
    vouchers: tuple[str, ...] = (),
    enhancement: str | None = None,
    edition: str | None = None,
    seal: str | None = None,
) -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 2
    state.round = 5
    state.blind = Blind(BlindType.BOSS, requirement=99_999, reward=5)
    state.boss_name = boss_name
    state.round_reset_hands_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards_observed = True
    state.round_reset_discards = 3
    state.vouchers = list(vouchers)
    state.vouchers_observed = True
    state.hand_size = 8 + int("v_paint_brush" in vouchers) + int(
        "v_palette" in vouchers
    )
    for card in state.deck:
        card.enhancement = enhancement
        card.edition = edition
        card.seal = seal
    return start_supported_static_suit_debuff_boss(
        HeadlessRunState(public=state, seed=seed)
    )


def _run_with_debuffed_hand_card(boss_name: str) -> HeadlessRunState:
    for index in range(20):
        run = _static_suit_run(boss_name, seed=f"R4-{boss_name}-{index}")
        if any(card.debuffed for card in run.public.hand):
            return run
    raise AssertionError(f"deterministic seeds did not deal a debuffed {boss_name} card")


@pytest.mark.parametrize(("boss_name", "suit"), STATIC_SUIT_BOSSES)
def test_env_r4_static_suit_boss_play_scores_base_without_debuffed_card_chips(
    boss_name,
    suit,
):
    run = _run_with_debuffed_hand_card(boss_name)
    selected_index = next(
        index for index, card in enumerate(run.public.hand) if card.debuffed
    )
    selected = run.public.hand[selected_index]
    before_rng = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (selected_index,))

    assert selected.suit == suit
    assert result.public.score == 5
    assert result.public.hands_remaining == 3
    assert result.public.phase == "SELECTING_HAND"
    assert result.public.discard_pile[-1].debuffed is True
    assert result.rng_snapshot() == before_rng
    assert sum(card.debuffed for card in result.require_playing_card_order()) == 13


@pytest.mark.parametrize("enhancement", ["Bonus", "Mult"])
def test_env_r4_static_suit_boss_suppresses_enhancement_effects(enhancement):
    run = _static_suit_run("The Head", seed="R4-The Head-0", enhancement=enhancement)
    index = next(index for index, card in enumerate(run.public.hand) if card.debuffed)
    assert run.public.hand[index].enhancement == enhancement
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == 5
    assert result.public.discard_pile[-1].enhancement == enhancement


@pytest.mark.parametrize("edition", ["Foil", "Holographic", "Polychrome"])
def test_env_r4_static_suit_boss_suppresses_playing_card_editions(edition):
    run = _static_suit_run("The Head", seed="R4-The Head-0", edition=edition)
    index = next(index for index, card in enumerate(run.public.hand) if card.debuffed)
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == 5
    assert result.public.discard_pile[-1].edition == edition


@pytest.mark.parametrize(("seal", "triggers"), [(None, 1), ("Red", 2)])
def test_env_r4_static_suit_boss_disables_only_debuffed_held_steel(seal, triggers):
    run = _static_suit_run("The Head", seed="R4-The Head-0", enhancement="Steel", seal=seal)
    index = next(index for index, card in enumerate(run.public.hand) if card.debuffed)
    active_held = sum(not card.debuffed for card in run.public.hand)
    assert 0 < active_held < len(run.public.hand) - 1
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == int(5 * 1.5 ** (active_held * triggers))


def test_env_r4_static_suit_boss_suppresses_gold_seal_payout():
    run = _static_suit_run("The Head", seed="R4-The Head-0", seal="Gold")
    for debuffed in (True, False):
        index = next(i for i, card in enumerate(run.public.hand) if card.debuffed is debuffed)
        result = apply_supported_ordinary_play(run, (index,))
        assert result.public.money == run.public.money + (0 if debuffed else 3)


@pytest.mark.parametrize(("boss_name", "suit"), STATIC_SUIT_BOSSES)
def test_env_r4_wild_debuffed_by_each_static_suit_boss(boss_name, suit):
    run = _static_suit_run(boss_name, seed="R4-WILD-BOSS", enhancement="Wild")
    assert all(card.debuffed for card in run.require_playing_card_order())
    index = next(i for i, card in enumerate(run.public.hand) if card.suit != suit)
    assert apply_supported_ordinary_play(run, (index,)).public.score == 5


def test_env_r4_debuffed_lucky_does_not_poll_either_stream():
    run = _static_suit_run("The Head", seed="R4-The Head-0", enhancement="Lucky")
    index = next(i for i, card in enumerate(run.public.hand) if card.debuffed)
    result = apply_supported_ordinary_play(run, (index,))
    assert result.public.score == 5
    assert result.public.money == run.public.money
    assert result.rng_snapshot() == run.rng_snapshot()


def test_env_r4_static_suit_boss_clean_card_keeps_ordinary_rank_chips():
    run = _run_with_debuffed_hand_card("The Head")
    selected_index = next(
        index for index, card in enumerate(run.public.hand) if not card.debuffed
    )
    selected = run.public.hand[selected_index]

    result = apply_supported_ordinary_play(run, (selected_index,))

    assert result.public.score == 5 + BalatroScorer.RANK_CHIPS[selected.rank]


def test_env_r4_static_suit_boss_play_uses_exact_paint_brush_hand_size():
    run = _static_suit_run(
        "The Goad",
        seed="R4-GOAD-PAINT-BRUSH",
        vouchers=("v_paint_brush",),
    )
    selected_index = next(
        index for index, card in enumerate(run.public.hand) if not card.debuffed
    )

    result = apply_supported_ordinary_play(run, (selected_index,))

    assert len(run.public.hand) == run.public.hand_size == 9
    assert len(result.public.hand) == result.public.hand_size == 9
    assert result.public.vouchers == ["v_paint_brush"]


@pytest.mark.parametrize(("boss_name", "suit"), STATIC_SUIT_BOSSES)
def test_env_r4_static_suit_boss_play_rejects_inexact_debuff_state_atomically(
    boss_name,
    suit,
):
    run = _static_suit_run(boss_name, seed=f"R4-{boss_name}-BAD")
    wrong = next(card for card in run.require_playing_card_order() if card.suit != suit)
    wrong.debuffed = True
    before = serialize_headless_run_state(run)

    with pytest.raises(HeadlessTransitionError, match="incomplete or unowned"):
        apply_supported_ordinary_play(run, (0,))

    assert serialize_headless_run_state(run) == before
