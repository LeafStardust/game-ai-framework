"""Observatory resolves once per matching Planet after the Joker area."""

import pytest

from games.balatro.env.blind_start import start_supported_nonboss_blind
from games.balatro.env.consumable_use import use_planet_exact
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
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
