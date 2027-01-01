"""Seeded legal Boss draws with isolated round fixtures, independent of policy strength."""

import pytest

from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.boss_selection import BOSS_METADATA_BY_KEY, BossSelectionState, select_normal_boss
from games.balatro.env.blind_progression import activate_selected_blind_progression, project_retained_boss_choice
from games.balatro.env.select_blind import select_blind_exact
from games.balatro.env.boss_disable import disable_supported_boss
from games.balatro.env.play_transition import apply_supported_ordinary_play as play
from games.balatro.env.boss_round_resolution import resolve_supported_boss_round
from games.balatro.env.tactical_transition import apply_supported_tactical_discard as discard
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError


@pytest.mark.parametrize("name,score,pile,size,hidden", [
    ("The Hook", 55, 3, 8, 0),
    ("The Mark", 55, 1, 8, 0),
    ("The Wheel", 55, 1, 8, 1),
    ("The Pillar", 5, 1, 8, 0),
    ("The Manacle", 55, 1, 7, 0),
    ("Verdant Leaf", 5, 1, 8, 0),
    ("The Plant", 55, 1, 8, 0),
])
def test_stone_boss_deal_play_redraw_and_disable(name, score, pile, size, hidden):
    run = _choice(name)
    for card in run.require_playing_card_order():
        card.enhancement = "Stone"
        card.played_this_ante = name == "The Pillar"
    active = select_blind_exact(activate_selected_blind_progression(run))
    before = active.serialize()
    played = play(active, (0,))
    assert played.public.score == score
    assert len(played.public.discard_pile) == pile
    assert played.public.discards_remaining == active.public.discards_remaining
    assert play(HeadlessRunState.restore(before), (0,)).serialize() == played.serialize()
    for result in (played, discard(active, (0,))):
        assert len(result.public.hand) == size
        assert sum(c.face_down for c in result.public.hand) == hidden
    disabled = disable_supported_boss(active)
    assert len(disabled.public.hand) == 8
    assert not any(c.debuffed for c in disabled.public.hand)
    assert active.serialize() == before


# Use a fresh usage table at the test Ante, with the reset draw already consumed.
BOSSES = {
    "The Hook": (0, 7),
    "The Mouth": (1, 7),
    "The Eye": (2, 7),
    "The Goad": (3, 7),
    "The Water": (4, 7),
    "The Plant": (5, 7),
    "The Psychic": (6, 7),
    "The Wheel": (7, 7),
    "The Flint": (13, 7),
    "The Window": (14, 7),
    "The Head": (18, 7),
    "The Club": (25, 7),
    "The Needle": (26, 7),
    "The Manacle": (27, 7),
    "The Mark": (29, 7),
    "The House": (34, 7),
    "The Arm": (36, 7),
    "The Wall": (38, 7),
    "The Tooth": (40, 7),
    "The Fish": (41, 7),
    "The Ox": (42, 7),
    "The Pillar": (49, 7),
    "The Serpent": (57, 7),
    "Cerulean Bell": (0, 8),
    "Crimson Heart": (1, 8),
    "Amber Acorn": (2, 8),
    "Violet Vessel": (4, 8),
    "Verdant Leaf": (5, 8),
}


def _choice(name):
    seed, ante = BOSSES[name]
    run = pristine_red_white_reset(seed)
    run, usage, boss = select_normal_boss(run, BossSelectionState(), ante=ante)
    assert boss.boss_name == name
    run.boss_selection_state = usage
    progress = run.require_blind_progression_state()
    progress.blind_ante = run.public.ante = ante
    progress.small_status = progress.big_status = "Defeated"
    progress.boss_name = name
    progress.boss_status = "Select"
    progress.blind_on_deck = "Boss"
    project_retained_boss_choice(run)
    if name == "The Ox":
        run.public.round_most_played_hand = "HIGH_CARD"
    return run


def _start(name):
    return select_blind_exact(activate_selected_blind_progression(_choice(name)))


def _five(state):
    return tuple(sorted(range(len(state.hand)), key=lambda i: not state.hand[i].forced_selection)[:5])


@pytest.mark.parametrize("name", sorted(BOSSES))
@pytest.mark.parametrize("disable", [False, True])
def test_boss_entry_win_loss_and_restore(name, disable):
    assert set(BOSSES) == {meta.name for meta in BOSS_METADATA_BY_KEY.values()}
    active = _start(name)
    if disable:
        active = disable_supported_boss(active)
    before = active.serialize()
    run = HeadlessRunState.restore(before)
    assert run.public.blind.disabled is disable
    indices = _five(run.public)
    run.public.hands_remaining = 1
    loss = play(run, indices)
    assert loss.public.phase == "GAME_OVER"
    assert loss.public.score < loss.public.blind.requirement

    run.public.hand_levels = dict.fromkeys(run.public.hand_levels, 1000)
    cleared = play(run, indices)
    assert cleared.public.phase == "ROUND_EVAL"
    assert cleared.public.score >= cleared.public.blind.requirement
    assert active.serialize() == before
    if run.public.ante == 7:
        shop = resolve_supported_boss_round(
            cleared, cleared.require_blind_progression_state(),
            cleared.require_boss_selection_state(), cleared.require_tag_profile_state(),
        ).run
        assert shop.public.round_most_played_hand == cleared.public.last_played_hand
        assert shop.public.ante == 8 and shop.public.phase == "SHOP"
        assert not any(card.debuffed or card.forced_selection for card in shop.require_playing_card_order())
    else:
        from games.balatro.env.episode_backend import require_ante_8_win_boundary

        require_ante_8_win_boundary(cleared)


@pytest.mark.parametrize("cash", [-12, 0, 20])
@pytest.mark.parametrize("target,disabled", [("HIGH_CARD", False), ("PAIR", False), ("HIGH_CARD", True)])
def test_ox_uses_prior_ante_target_and_clears_debt_as_well_as_cash(cash, target, disabled):
    run = _start("The Ox")
    run.public.round_most_played_hand = target
    run.public.hand[0].enhancement = "Stone"
    run.public.money = cash
    if disabled:
        run = disable_supported_boss(run)
    result = play(run, (0,))
    assert result.public.money == (0 if target == "HIGH_CARD" and not disabled else cash)
    assert result.public.score == 55
    assert result.public.round_most_played_hand == target
    assert run.public.money == cash


def test_ox_unknown_tie_stays_unavailable_and_last_observed_tie_wins():
    from games.balatro.env.boss_hand import next_ox_target

    run = _start("The Ox")
    run.public.hand_play_counts["PAIR"] = 3
    assert next_ox_target(run) == "PAIR"
    run.public.hand_play_counts["FLUSH"] = 3
    assert next_ox_target(run) is None
    run.joker_hand_order = (
        "FLUSH_HOUSE", "FULL_HOUSE", "FLUSH", "PAIR", "HIGH_CARD", "STRAIGHT_FLUSH",
        "STRAIGHT", "TWO_PAIR", "FLUSH_FIVE", "FIVE_OF_A_KIND", "THREE_OF_A_KIND", "FOUR_OF_A_KIND",
    )
    assert next_ox_target(run) == "PAIR"
    run.public.round_most_played_hand = None
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError, match="most-played hand"):
        play(run, (0,))
    assert run.serialize() == before


@pytest.mark.parametrize("action", [play, discard])
@pytest.mark.parametrize("count", [1, 5])
def test_serpent_draws_three_after_action_and_resumes_capacity_after_disable(action, count):
    run = _start("The Serpent")
    run.public.hand[0].enhancement = "Stone"
    indices = tuple(range(count))
    after = action(run, indices)
    assert len(after.public.hand) == 8 - count + 3
    assert len(after.draw_pile) == 41
    disabled = action(disable_supported_boss(run), indices)
    assert len(disabled.public.hand) == 8 and len(disabled.draw_pile) == 44 - count
    assert len(run.draw_pile) == 44


@pytest.mark.parametrize("action", [play, discard])
def test_bell_requires_forced_stone_and_reselects_after_refill(action):
    run = _start("Cerulean Bell")
    state = run.public
    assert [i for i, c in enumerate(state.hand) if c.forced_selection] == [2]
    state.hand[2].enhancement = "Stone"
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError, match="forced card"):
        action(run, (0,))
    assert run.serialize() == before
    after = action(run, (2,))
    assert [i for i, c in enumerate(after.public.hand) if c.forced_selection] == [6]
    assert sum(c.forced_selection for c in after.require_playing_card_order()) == 1
    assert not any(c.forced_selection for c in disable_supported_boss(after).require_playing_card_order())
    assert action(HeadlessRunState.restore(before), (2,)).serialize() == after.serialize()


def test_verdant_sale_clears_stone_debuff_before_next_play():
    from games.balatro.env.joker_sale import sell_static_joker_during_verdant

    active = _showdown("Verdant Leaf", 1)
    before = active.serialize()
    assert active.public.hand[0].debuffed
    sold = sell_static_joker_during_verdant(HeadlessRunState.restore(before), 0)
    assert sold.public.money == active.public.money + 1
    assert not sold.public.jokers and sold.public.blind.disabled
    assert not any(c.debuffed for c in sold.require_playing_card_order())
    assert play(sold, (0,)).public.score == 55
    assert active.serialize() == before


@pytest.mark.parametrize("target", [0, "observed", -1, True, 1, "foreign"])
def test_tactical_verdant_sale_target_and_evidence(target):
    from types import SimpleNamespace
    from games.balatro.actions import SELL_JOKER, BalatroAction
    from games.balatro.env.tactical_transition import apply_planned_tactical_step_with_evidence

    active = _showdown("Verdant Leaf", 1)
    before = active.serialize()

    def decide(state):
        selected = state.jokers[0] if target == "observed" else target
        if target == "foreign":
            selected = active.public.jokers[0]
        return SimpleNamespace(action=BalatroAction(SELL_JOKER, target=selected))

    engine = SimpleNamespace(decide=decide)
    if target in (0, "observed"):
        sold, evidence = apply_planned_tactical_step_with_evidence(active, engine)
        assert evidence.action.target == 0
        assert evidence.before.hand[0].debuffed and not evidence.after.hand[0].debuffed
        assert sold.public.money == active.public.money + 1
        assert play(sold, (0,)).public.score == 55
    else:
        with pytest.raises(HeadlessTransitionError):
            apply_planned_tactical_step_with_evidence(active, engine)
    assert active.serialize() == before


def _showdown(name, count):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _choice(name)
    run.public.shop_inflation_observed = True
    for key, cost in [("j_joker", 2), ("j_jolly", 3), ("j_sly", 3)][:count]:
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, 1, cost, None, 0))
    started = select_blind_exact(activate_selected_blind_progression(run))
    started.public.hand[0].enhancement = "Stone"
    return started


@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_crimson_discard_keeps_target_play_scores_then_rotates(count):
    run = _showdown("Crimson Heart", count)
    before = [j.debuffed for j in run.public.jokers]
    assert before == [i == 0 for i in range(count)]
    assert [j.debuffed for j in discard(run, (0,)).public.jokers] == before
    after = play(run, (0,))
    assert after.public.score == 55
    assert [j.debuffed for j in after.public.jokers] == [i == min(1, count - 1) for i in range(count)]
    disabled = disable_supported_boss(run)
    assert not any(j.debuffed for j in disabled.public.jokers)
    assert play(disabled, (0,)).public.score == (275 if count else 55)


def test_amber_stone_play_and_disable_preserve_shuffled_physical_order():
    run = _showdown("Amber Acorn", 3)
    for state in (run, disable_supported_boss(run)):
        played = play(state, (0,))
        assert played.public.score == 275
        assert [joker.center for joker in played.public.jokers] == ["j_joker", "j_sly", "j_jolly"]


@pytest.mark.parametrize("indices", [(), (0, 0), (-1,), (8,), (True,), tuple(range(6))])
def test_arm_rejected_selection_preserves_level_and_rng(indices):
    run = _start("The Arm")
    run.public.hand_levels["HIGH_CARD"] = 4
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError):
        play(run, indices)
    assert run.serialize() == before
    assert play(run, (0,)).public.hand_levels["HIGH_CARD"] == 3


def test_arm_discard_and_disable_keep_prior_level_loss():
    run = _start("The Arm")
    run.public.hand_levels["HIGH_CARD"] = 4
    after = discard(play(run, (0,)), (0,))
    expected = dict(run.public.hand_levels, HIGH_CARD=3)
    assert after.public.hand_levels == expected
    disabled = disable_supported_boss(HeadlessRunState.restore(after.serialize()))
    assert disabled.public.hand_levels == expected
    assert play(disabled, (0,)).public.hand_levels == expected


def test_arm_level_loss_survives_cashout_without_retriggering_in_small_blind():
    from games.balatro.env.blind_progression import exit_shop_to_selected_blind

    run = _start("The Arm")
    run.public.hand_levels["HIGH_CARD"] = 1000
    cleared = play(run, (0,))
    expected = dict(run.public.hand_levels, HIGH_CARD=999)
    assert cleared.public.hand_levels == expected
    shop = resolve_supported_boss_round(
        cleared, cleared.require_blind_progression_state(),
        cleared.require_boss_selection_state(), cleared.require_tag_profile_state(),
    ).run
    assert shop.public.hand_levels == expected
    choice = exit_shop_to_selected_blind(HeadlessRunState.restore(shop.serialize()))
    small = select_blind_exact(activate_selected_blind_progression(choice))
    assert small.public.ante == 8 and small.public.boss_name is None
    assert play(small, (0,)).public.hand_levels == expected


@pytest.mark.parametrize("name,pair", [("The Eye", (2, 3)), ("The Mouth", (1, 2))])
def test_hand_limits_inert_on_disable_and_history_cleared_on_defeat(name, pair):
    first = play(_start(name), (0,))
    before = first.serialize()
    assert first.public.hand[pair[0]].rank == first.public.hand[pair[1]].rank
    second = play(first, pair)
    if name == "The Eye":
        assert second.public.score > first.public.score
        assert second.public.boss_blind_hands == {"HIGH_CARD", "PAIR"}
        assert play(second, (0,)).public.score == second.public.score
        blocked = (0,)
    else:
        assert second.public.score == first.public.score
        assert second.public.boss_blind_only_hand == "HIGH_CARD"
        blocked = pair
    assert first.serialize() == before

    disabled = disable_supported_boss(first)
    assert disabled.public.boss_blind_hands == first.public.boss_blind_hands
    assert disabled.public.boss_blind_only_hand == first.public.boss_blind_only_hand
    resumed = play(HeadlessRunState.restore(disabled.serialize()), blocked)
    assert resumed.public.score > first.public.score
    assert resumed.public.boss_blind_hands == first.public.boss_blind_hands
    assert resumed.public.boss_blind_only_hand == first.public.boss_blind_only_hand
    assert first.serialize() == before

    first.public.hand_levels = dict.fromkeys(first.public.hand_levels, 1000)
    cleared = play(first, pair if name == "The Eye" else (0,))
    shop = resolve_supported_boss_round(
        cleared, cleared.require_blind_progression_state(),
        cleared.require_boss_selection_state(), cleared.require_tag_profile_state(),
    ).run
    assert not shop.public.boss_blind_hands
    assert shop.public.boss_blind_only_hand is None


@pytest.mark.parametrize("name,initial,after_play,after_discard", [
    ("The House", 8, 5, 5), ("The Fish", 0, 3, 0),
    ("The Mark", 2, 1, 1), ("The Wheel", 1, 0, 0),
])
def test_facing_boss_visibility_through_actions_and_disable(name, initial, after_play, after_discard):
    from games.balatro.env.public_observation import public_tactical_observation

    start = _start(name)
    before = start.serialize()
    played = play(start, (0, 1, 2))
    discarded = discard(start, (0, 1, 2))
    assert all(not card.face_down for card in played.public.discard_pile)
    for run, count in ((start, initial), (played, after_play), (discarded, after_discard)):
        restored = HeadlessRunState.restore(run.serialize())
        observation = public_tactical_observation(restored)
        assert sum(card.face_down for card in observation.hand) == count
        for real, visible in zip(restored.public.hand, observation.hand, strict=True):
            expected = ("?", "?") if real.face_down else (real.rank, real.suit)
            assert (visible.rank, visible.suit) == expected
            if name == "The Mark":
                assert real.face_down == (real.rank in {"J", "Q", "K"})
        disabled = disable_supported_boss(restored)
        assert not disabled.wheel_flipped
        assert not any(card.face_down for card in disabled.public.hand)
        assert not any(card.face_down for card in play(disabled, (0,)).public.hand)
    assert start.serialize() == before


@pytest.mark.parametrize("name", ["The Mark", "The Plant"])
def test_pareidolia_stone_face_check_across_draws_and_disable(name):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )
    from games.balatro.env.public_observation import public_tactical_observation

    run = _choice(name)
    run.public.shop_inflation_observed = True
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, "j_pareidolia", 2, 5, None, 0))
    for card in run.require_playing_card_order():
        card.enhancement = "Stone"
    start = select_blind_exact(activate_selected_blind_progression(run))
    played = play(start, (0,))
    assert played.public.score == (55 if name == "The Mark" else 5)
    for result in (start, played, discard(start, (0,))):
        assert all(c.face_down == (name == "The Mark") for c in result.public.hand)
        assert all(c.debuffed == (name == "The Plant") for c in result.public.hand)
        if name == "The Mark":
            assert all(c.enhancement is None for c in public_tactical_observation(result).hand)
        disabled = disable_supported_boss(result)
        assert not any(c.face_down or c.debuffed for c in disabled.public.hand)
        assert play(disabled, (0,)).public.score == result.public.score + 55


@pytest.mark.parametrize("invalid", ["unobserved", "hand", "other_boss"])
def test_disabled_facing_discard_permission_is_narrow(invalid):
    name = "The Arm" if invalid == "other_boss" else "The House"
    run = disable_supported_boss(discard(_start(name), (0,)))
    card = run.public.discard_pile[0]
    if invalid == "unobserved":
        card.facing_observed = False
    elif invalid == "hand":
        run.public.hand[0].face_down = True
    else:
        card.face_down = True
    before = run.serialize()
    with pytest.raises(HeadlessTransitionError):
        play(run, (0,))
    assert run.serialize() == before


@pytest.mark.parametrize("disabled,expected", [(False, 378), (True, 525)])
def test_flint_rounding_precedes_stone_and_flat_joker(disabled, expected):
    run = _showdown("The Flint", 1)
    run.public.hand_levels["HIGH_CARD"] = 3
    if disabled:
        run = disable_supported_boss(run)
    # Level 3 High Card is 25 x 3. Flint rounds both halves up,
    # then Stone adds 50 Chips and Joker adds 4 Mult.
    assert play(run, (0,)).public.score == expected


@pytest.mark.parametrize("disabled", [False, True])
def test_hook_seeded_purple_seals_resolve_only_for_forced_discards(disabled):
    run = _start("The Hook")
    run.public.shop_inflation_observed = run.public.shop_discount_percent_observed = True
    for card in run.public.hand[1:]:
        card.seal = "Purple"
    if disabled:
        run = disable_supported_boss(run)
    before = run.serialize()
    after = play(run, (0,))
    state = after.public
    forced = [] if disabled else [("8", "Diamonds"), ("6", "Hearts")]
    assert [(c.rank, c.suit) for c in state.discard_pile] == forced + [("K", "Hearts")]
    assert [c.center_key for c in state.consumables] == ([] if disabled else ["c_devil", "c_justice"])
    assert state.discards_used == run.public.discards_used
    assert state.discards_remaining == run.public.discards_remaining
    assert len(state.hand) == 8
    assert play(HeadlessRunState.restore(before), (0,)).serialize() == after.serialize()
    assert run.serialize() == before


@pytest.mark.parametrize("name,amount", [("The Ox", 3), ("The Tooth", 0), ("The Psychic", -2)])
@pytest.mark.parametrize("disabled", [False, True])
def test_boss_debt_and_rejection_precede_scoring_seal(name, amount, disabled):
    run = _start(name)
    run.public.money = -2
    run.public.hand[0].seal = "Gold"
    run.public.hand[0].enhancement = "Stone"
    if disabled:
        run = disable_supported_boss(run)
    result = play(run, (0,))
    assert result.public.money == (1 if disabled else amount)
    assert result.public.score == (0 if name == "The Psychic" and not disabled else 55)


@pytest.mark.parametrize("name,requirement,base", [
    ("The Wall", 140000, 70000), ("Violet Vessel", 300000, 100000),
    ("The Needle", 70000, 70000),
])
@pytest.mark.parametrize("disabled", [False, True])
@pytest.mark.parametrize("short", [0, 1])
def test_boss_final_hand_exact_threshold_and_one_short(name, requirement, base, disabled, short):
    run = _start(name)
    if name == "The Needle":
        assert run.public.hands_remaining == 1
    if disabled:
        run = disable_supported_boss(run)
        assert run.public.hands_remaining == 4
    threshold = base if disabled else requirement
    assert run.public.blind.requirement == run.public.blind_score == threshold
    run.public.hands_remaining = 1
    run.public.hand[0].enhancement = "Stone"
    run.public.score = threshold - 55 - short
    after = play(run, (0,))
    assert after.public.score == threshold - short
    assert after.public.phase == ("GAME_OVER" if short else "ROUND_EVAL")


@pytest.mark.parametrize("name", ["The Water", "The Needle", "The Manacle"])
def test_resource_disable_restores_allowance_once(name):
    run = _start(name)
    if name == "The Water":
        assert run.public.discards_remaining == 0
        with pytest.raises(HeadlessTransitionError):
            discard(run, (0,))
    disabled = disable_supported_boss(run)
    assert disabled.public.discards_remaining == disabled.public.hands_remaining == 4
    assert len(disabled.public.hand) == disabled.public.hand_size == 8
    before = disabled.serialize()
    with pytest.raises(HeadlessTransitionError):
        disable_supported_boss(disabled)
    assert disabled.serialize() == before
    assert discard(disabled, (0,)).public.discards_remaining == 3


@pytest.mark.parametrize("name,suit", [
    ("The Club", "Clubs"), ("The Goad", "Spades"), ("The Head", "Hearts"),
    ("The Window", "Diamonds"), ("The Pillar", None),
])
def test_boss_debuff_follows_dna_copy_until_disable_or_next_ante(name, suit):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _choice(name)
    run.public.shop_inflation_observed = True
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, "j_dna", 3, 8, None, 0))
    for card in run.require_playing_card_order():
        if suit is None:
            card.played_this_ante = True
        elif card.suit != suit:
            card.enhancement = "Wild"
    active = select_blind_exact(activate_selected_blind_progression(run))
    if suit is not None:
        assert active.public.hand[0].suit != suit
    first = play(active, (0,))
    cards = first.require_playing_card_order()
    assert len(cards) == 53 and cards[-1] is first.public.hand[-1]
    assert cards[-1].debuffed and cards[-1].played_this_ante
    disabled = disable_supported_boss(first)
    assert not any(c.debuffed for c in disabled.require_playing_card_order())
    assert disabled.require_playing_card_order()[-1].played_this_ante
    restored = HeadlessRunState.restore(first.serialize())
    restored.public.hand_levels["HIGH_CARD"] = 1000
    cleared = play(restored, (len(restored.public.hand) - 1,))
    shop = resolve_supported_boss_round(
        cleared, cleared.require_blind_progression_state(),
        cleared.require_boss_selection_state(), cleared.require_tag_profile_state(),
    ).run
    assert shop.public.ante == 8
    assert len(shop.require_playing_card_order()) == 53
    assert not any(c.played_this_ante or c.debuffed for c in shop.require_playing_card_order())


@pytest.mark.parametrize("name,count,score,money", [
    ("The Psychic", 4, 0, 4), ("The Psychic", 5, 180, 4),
    ("The Tooth", 4, 189, 0), ("The Tooth", 5, 189, -1),
])
def test_play_count_includes_non_scoring_kickers(name, count, score, money):
    run = _start(name)
    result = play(run, tuple(range(count)))
    assert result.public.last_played_hand == "THREE_OF_A_KIND"
    assert result.public.score == score
    assert result.public.money == money
    assert result.public.hands_remaining == 3
    assert len(result.public.discard_pile) == count


def test_crimson_rotates_across_three_restored_hands_without_duplicate_debuff():
    run = _showdown("Crimson Heart", 3)
    for target, score in [(1, 55), (2, 330), (0, 605)]:
        run.public.hand[0].enhancement = "Stone"
        run = play(HeadlessRunState.restore(run.serialize()), (0,))
        assert [i for i, joker in enumerate(run.public.jokers) if joker.debuffed] == [target]
        assert run.public.score == score
    assert not any(j.debuffed for j in disable_supported_boss(run).public.jokers)


def test_plant_stone_uses_shared_joker_callbacks_without_exposing_base_faces():
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    source = _choice("The Plant")
    source.public.shop_inflation_observed = source.public.shop_discount_percent_observed = True
    source.joker_hand_order = tuple(source.public.hand_levels)
    records = {row["key"]: row for pool in source.public.joker_generation_pools.values() for row in pool}
    assert len(records) == 106
    for key, row in records.items():
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(
            source.copy(), key, row["rarity"], row["cost"], None, 0,
            "PAIR" if key == "j_todo_list" else None,
        ))
        for card in run.require_playing_card_order():
            card.enhancement = "Stone"
        active = select_blind_exact(activate_selected_blind_progression(run))
        before = active.serialize()
        if key == "j_chicot":
            assert active.public.blind.disabled
            assert play(active, (0,)).public.score == 55
        else:
            played = play(active, (0,))
            control = play(disable_supported_boss(active), (0,))
            if key == "j_vampire":
                assert played.public.jokers[0].x_mult == 1.1
            elif key == "j_pareidolia":
                assert (played.public.score, control.public.score) == (5, 55)
            else:
                assert played.public.score == control.public.score, key
                assert played.public.money == control.public.money, key
                assert played.public.hand_levels == control.public.hand_levels, key
                assert vars(played.public.jokers[0]) == vars(control.public.jokers[0]), key
                assert played.rng_snapshot() == control.rng_snapshot(), key
        assert active.serialize() == before, key


@pytest.mark.parametrize("name,index,ordinary", [
    ("The Plant", 2, 16), ("The Club", 2, 16), ("The Window", 0, 16), ("The Goad", 7, 8),
])
def test_vampire_exposes_stone_to_active_boss_before_chip_scoring(name, index, ordinary):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _choice(name)
    run.public.shop_inflation_observed = True
    run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, "j_vampire", 2, 7, None, 0))
    for card in run.require_playing_card_order():
        card.enhancement = "Stone"
    active = select_blind_exact(activate_selected_blind_progression(run))
    for state, score, debuffed in [(active, 5, True), (disable_supported_boss(active), ordinary, False)]:
        result = play(state, (index,))
        card = result.public.discard_pile[-1]
        assert card.enhancement is None and card.debuffed is debuffed
        assert result.public.jokers[0].x_mult == 1.1
        assert result.public.score == score
        assert play(HeadlessRunState.restore(result.serialize()), (0,)).public.hands_remaining == 2


def test_crimson_green_growth_decay_and_disable_follow_current_target():
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _choice("Crimson Heart")
    run.public.shop_inflation_observed = True
    for key, cost in [("j_green_joker", 4), ("j_joker", 2)]:
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, 1, cost, None, 0))
    run.public.jokers[0].mult = 2
    for card in run.require_playing_card_order():
        card.enhancement = "Stone"
    start = select_blind_exact(activate_selected_blind_progression(run))
    assert start.public.jokers[0].debuffed
    first = play(discard(start, (0,)), (0,))
    assert first.public.score == 275 and first.public.jokers[0].mult == 2
    assert first.public.jokers[1].debuffed
    discarded = discard(HeadlessRunState.restore(first.serialize()), (0,))
    assert discarded.public.jokers[0].mult == 1
    second = play(discarded, (0,))
    assert second.public.score == 440 and second.public.jokers[0].mult == 2
    assert second.public.jokers[0].debuffed
    third = play(disable_supported_boss(second), (0,))
    assert third.public.score == 880 and third.public.jokers[0].mult == 3


@pytest.mark.parametrize("short,phase,status,phase_id", [
    (0, "ROUND_EVAL", "ANTE_8_WIN", 11), (1, "GAME_OVER", "LOSS", 12),
])
def test_terminal_observation_on_exact_clear_and_one_short(short, phase, status, phase_id):
    from dataclasses import replace
    from types import SimpleNamespace
    from games.balatro.env.action_encoding import legal_action_mask
    from games.balatro.env.episode_backend import PPOHeadlessBackend
    from games.balatro.env.observation_encoding import PublicObservationEncodingError
    from games.balatro.env.state import RunStatus, TurnOwner

    run = _start("Violet Vessel")
    run.public.hand[0].enhancement = "Stone"
    run.public.score = run.public.blind.requirement - 55 - short
    run.public.hands_remaining = 1
    terminal = play(run, (0,))
    backend = PPOHeadlessBackend(SimpleNamespace(decide=lambda state: pytest.fail("terminal policy call")))
    initial = backend.reset(seed=0).encoded_observation()
    assert initial.values[2] == 2
    payload = backend.serialize()
    payload.update(run=terminal.serialize(), tactical_actions=4)
    frame = backend.restore(payload)
    assert frame.owner is TurnOwner.TERMINAL and frame.status.value == status
    assert frame.state.phase == phase
    encoded = frame.encoded_observation()
    assert encoded.values[2] == phase_id
    assert encoded.shape == initial.shape and encoded.schema_version == initial.schema_version
    assert backend.legal_actions() == ()
    assert not any(legal_action_mask(backend.legal_actions()).values)
    assert backend.restore(backend.serialize()).encoded_observation() == encoded
    wrong = RunStatus.LOSS if not short else RunStatus.ANTE_8_WIN
    with pytest.raises(PublicObservationEncodingError, match="terminal phase"):
        replace(frame, status=wrong).encoded_observation()


@pytest.mark.parametrize("name", ["The Mark", "The House", "The Wheel", "The Fish"])
def test_facing_boss_recomputes_retained_card_facing_only_on_draw(name):
    run = _start(name)
    for card in run.draw_pile:
        card.face_down = True
        card.facing_observed = True
    restored = HeadlessRunState.restore(run.serialize())
    clean = _start(name)
    for action in (play, discard):
        result = action(restored, (0,))
        expected = action(clean, (0,))
        assert result.public.hand == expected.public.hand
        assert result.rng_snapshot() == expected.rng_snapshot()
        assert all(card.face_down for card in result.draw_pile)
        assert all(card.facing_observed for card in result.draw_pile)
