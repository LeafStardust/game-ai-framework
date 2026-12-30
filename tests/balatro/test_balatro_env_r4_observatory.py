"""Observatory resolves once per matching Planet after the Joker area."""

from types import SimpleNamespace

import pytest

from games.balatro.actions import USE_CONSUMABLE, BalatroAction
from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import use_planet_exact
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
from games.balatro.env.tactical_transition import apply_planned_tactical_step_with_evidence
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.flat_mult import FlatMultJoker


def _run(centers, *, observatory=True):
    run = pristine_red_white_reset(48)
    run.public.shop_inflation_observed = True
    run.public.vouchers = ["v_telescope"]
    if observatory:
        run.public.vouchers.append("v_observatory")
    for center in centers:
        run = generate_forced_held_consumables(run, center)
    return start_supported_nonboss_blind(run)


@pytest.mark.parametrize(("centers", "observatory", "factor"), [
    (["c_mercury"], False, 1),
    ([], True, 1),
    (["c_pluto"], True, 1),
    (["c_mercury"], True, 1.5),
    (["c_pluto", "c_mercury"], True, 1.5),
    (["c_mercury", "c_mercury"], True, 2.25),
])
@pytest.mark.parametrize("joker", [False, True])
def test_observatory_resolves_after_joker_mult_once_per_matching_planet(centers, observatory, factor, joker):
    run = HeadlessRunState.restore(_run(centers, observatory=observatory).serialize())
    if joker:
        flat = FlatMultJoker()
        flat.center = "j_joker"
        run.public.jokers = [flat]
    result = apply_supported_ordinary_play(run, (0, 1))
    assert result.public.last_played_hand == "PAIR"
    assert result.public.score == int((10 + 22) * (6 if joker else 2) * factor)
    assert [card.center_key for card in result.public.consumables] == centers
    assert not result.consumable_usage_counts
    assert result.rng_snapshot() == run.rng_snapshot()


def test_spent_mercury_levels_pair_and_stops_contributing_observatory():
    run = _run(["c_mercury", "c_mercury"])
    partial = HeadlessRunState.restore(use_planet_exact(run, 0).serialize())
    assert apply_supported_ordinary_play(partial, (0, 1)).public.score == int((25 + 22) * 3 * 1.5)
    spent = HeadlessRunState.restore(use_planet_exact(partial, 0).serialize())
    assert apply_supported_ordinary_play(spent, (0, 1)).public.score == (40 + 22) * 4


def test_observatory_requires_telescope_and_exact_held_identity():
    run = _run(["c_mercury"])
    run.public.vouchers.remove("v_telescope")
    with pytest.raises(HeadlessTransitionError, match="Voucher"):
        apply_supported_ordinary_play(run, (0, 1))
    run.public.vouchers.insert(0, "v_telescope")
    run.public.consumables[0].hand_type = "FLUSH"
    with pytest.raises(HeadlessTransitionError, match="held consumable"):
        apply_supported_ordinary_play(run, (0, 1))


def _choose_held_planet(run, *, target=False):
    def decide(state):
        return SimpleNamespace(action=BalatroAction(
            USE_CONSUMABLE, target=state.consumables[1], cards=state.hand[:1] if target else [],
        ))

    return apply_planned_tactical_step_with_evidence(run, SimpleNamespace(decide=decide))


def test_active_planet_uses_public_slot_without_spending_a_hand_or_random_draw():
    run = _run(["c_pluto", "c_mercury"], observatory=False)
    before = run.serialize()
    result, evidence = _choose_held_planet(run)
    assert run.serialize() == before
    assert evidence.selected_hand_indices == ()
    assert evidence.action.target is evidence.before.consumables[1]
    assert evidence.action.target.name == "Mercury"
    restored = HeadlessRunState.restore(result.serialize())
    assert [card.name for card in restored.public.consumables] == ["Pluto"]
    assert restored.public.hands_remaining == run.public.hands_remaining
    assert restored.public.discards_remaining == run.public.discards_remaining
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert restored.public.last_tarot_planet == "c_mercury"
    assert restored.public.hand_levels["PAIR"] == 2
    assert apply_supported_ordinary_play(restored, (0, 1)).public.score == (25 + 22) * 3


def test_active_planet_rejects_card_targets_and_mismatched_identity():
    run = _run(["c_pluto", "c_mercury"])
    with pytest.raises(HeadlessTransitionError, match="Planet"):
        _choose_held_planet(run, target=True)
    run.public.consumables[1].hand_type = "FLUSH"
    with pytest.raises(HeadlessTransitionError, match="identity"):
        _choose_held_planet(run)
    assert len(run.public.consumables) == 2 and not run.consumable_usage_counts
