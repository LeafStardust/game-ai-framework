import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_progression import BlindProgressionState, activate_selected_blind_progression
from games.balatro.env.boss_selection import BossSelectionState, select_normal_boss
from games.balatro.env.action_encoding import action_index, legal_action_mask
from games.balatro.env.actions import EnvAction
from games.balatro.env.episode_backend import PPOHeadlessBackend, pristine_red_white_reset
from games.balatro.env.ordinary_round_resolution import resolve_supported_ordinary_round
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.select_blind import select_blind_exact
from games.balatro.env.serialization import restore_headless_run_state, serialize_headless_run_state
from games.balatro.env.tag_selection import TagProfileState
from games.balatro.env.skip_blind import can_skip_blind_exact, skip_blind_exact
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.state import BalatroState


def _run(*, money: int = 17, tag: str = "tag_economy") -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "BLIND_SELECT"
    state.ante = 2
    state.money = money
    state.blind = Blind(
        BlindType.SMALL,
        requirement=800,
        reward=3,
        tag_key=tag,
    )
    progression = BlindProgressionState(
        small_status="Select",
        big_status="Upcoming",
        boss_status="Upcoming",
        blind_on_deck="Small",
        blind_ante=2,
        boss_name="The House",
        small_tag=tag,
        big_tag="tag_meteor",
    )
    return HeadlessRunState(
        public=state,
        seed="SKIP-BLIND",
        blind_progression_state=progression,
    )


@pytest.mark.parametrize(
    ("money", "expected"),
    [(17, 34), (50, 90), (-4, -4)],
)
def test_env_r3_small_economy_skip_applies_exact_transition(money, expected):
    run = _run(money=money)

    result = skip_blind_exact(run)

    assert result.public.money == expected
    assert result.skips == 1
    assert result.public.phase == "BLIND_SELECT"
    assert result.public.blind.type is BlindType.BIG
    assert result.public.blind.requirement == 1_200
    assert result.public.blind_score == 1_200
    assert result.public.blind.reward == 4
    assert result.public.blind.tag_key == "tag_meteor"
    progression = result.require_blind_progression_state()
    assert progression.small_status == "Skipped"
    assert progression.big_status == "Select"
    assert progression.blind_on_deck == "Big"
    assert result.tags == []


def test_env_r3_small_economy_skip_isolates_input_and_consumes_no_rng():
    run = _run()
    run.castle_suit = "Diamonds"
    before_rng = run.rng_snapshot()

    assert can_skip_blind_exact(run)
    result = skip_blind_exact(run)
    assert result.castle_suit == "Diamonds"

    assert run.public.money == 17
    assert run.skips == 0
    assert run.public.blind.type is BlindType.SMALL
    assert run.require_blind_progression_state().small_status == "Select"
    assert result.rng_snapshot() == before_rng
    assert run.rng_snapshot() == before_rng


def test_env_r3_ethereal_tag_requires_authoritative_pack_profile():
    run = _run(tag="tag_ethereal")

    assert not can_skip_blind_exact(run)
    with pytest.raises(HeadlessTransitionError, match="exact Tag profile state is unavailable"):
        skip_blind_exact(run)


def test_env_r3_buffoon_tag_requires_authoritative_pack_profile():
    run = _run(tag="tag_buffoon")
    assert not can_skip_blind_exact(run)
    with pytest.raises(HeadlessTransitionError, match="exact Tag profile state is unavailable"):
        skip_blind_exact(run)


def test_env_r3_skip_blind_fails_closed_for_big_boss_and_inconsistent_state():
    run = _run()
    run.public.blind = Blind(
        BlindType.BIG,
        requirement=1_200,
        reward=4,
        tag_key="tag_economy",
    )
    assert not can_skip_blind_exact(run)

    run = _run()
    run.require_blind_progression_state().small_tag = "tag_buffoon"
    assert not can_skip_blind_exact(run)

    run = _run()
    run.tags.extend(("tag_double", "tag_ethereal"))
    assert not can_skip_blind_exact(run)


@pytest.mark.parametrize(("money", "copies", "expected"), [
    (17, 1, 68),
    (17, 2, 108),
    (50, 2, 170),
    (-4, 2, -4),
])
def test_env_r3_pending_double_tags_copy_economy_at_the_updated_balance(money, copies, expected):
    run = _run(money=money)
    run.tags = ["tag_double"] * copies
    before = run.serialize()

    assert can_skip_blind_exact(run)
    result = skip_blind_exact(run)

    assert result.public.money == expected
    assert result.tags == []
    assert result.skips == 1
    assert result.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


def test_env_r3_double_acquisition_requires_retained_tag_profile():
    run = _run(tag="tag_double")
    run.tags = ["tag_double"]
    before = run.serialize()

    assert not can_skip_blind_exact(run)
    assert run.serialize() == before


@pytest.mark.parametrize("copies", [0, 2])
def test_env_r3_double_acquisition_stacks_without_copying_and_survives_restore(copies):
    run = _run(tag="tag_double")
    run.tag_profile_state = TagProfileState(frozenset())
    run.tags = ["tag_double"] * copies
    run.require_blind_progression_state().big_tag = "tag_skip"
    run.boss_selection_state = BossSelectionState()
    run.boss_selection_state.usage_counts["bl_house"] = 1
    before = run.serialize()

    assert can_skip_blind_exact(run)
    big = skip_blind_exact(run)
    assert big.public.money == 17
    assert big.tags == ["tag_double"] * (copies + 1)
    assert big.tag_profile_state.discovered_center_keys == {"tag_double"}

    restored = restore_headless_run_state(big.serialize())
    boss = skip_blind_exact(restored)
    assert boss.public.boss_name == "The House"
    assert boss.public.money == 17 + 10 * (copies + 2)
    assert boss.tags == []
    assert boss.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


@pytest.mark.parametrize(("prior_skips", "copies", "money", "expected"), [
    (0, 0, 17, 22),
    (2, 0, -4, 11),
    (2, 2, 17, 62),
])
def test_env_r3_small_skip_tag_pays_for_all_skips_including_this_one(
    prior_skips, copies, money, expected
):
    run = _run(money=money, tag="tag_skip")
    run.skips = prior_skips
    run.tags = ["tag_double"] * copies
    before = run.serialize()

    assert can_skip_blind_exact(run)
    result = skip_blind_exact(run)

    assert result.public.money == expected
    assert result.skips == prior_skips + 1
    assert result.tags == []
    assert result.public.blind.type is BlindType.BIG
    progression = result.require_blind_progression_state()
    assert (progression.small_status, progression.big_status) == ("Skipped", "Select")
    assert result.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


def test_env_r3_skip_blind_rejects_non_run_input():
    with pytest.raises(TypeError, match="HeadlessRunState"):
        can_skip_blind_exact(object())
    with pytest.raises(TypeError, match="HeadlessRunState"):
        skip_blind_exact(object())


@pytest.mark.parametrize(("tag", "payout"), [("tag_handy", 7), ("tag_garbage", 3)])
@pytest.mark.parametrize("copies", [0, 2])
def test_env_r3_counted_tags_require_history_and_pay_each_copy(tag, payout, copies):
    run = _run(tag=tag)
    legacy = restore_headless_run_state(run.serialize())
    assert not can_skip_blind_exact(legacy)

    run.hands_played = 7
    run.unused_discards = 3
    run.tags = ["tag_double"] * copies
    restored = restore_headless_run_state(run.serialize())
    assert (restored.hands_played, restored.unused_discards) == (7, 3)
    assert can_skip_blind_exact(restored)
    result = skip_blind_exact(restored)
    assert result.public.money == 17 + payout * (copies + 1)
    assert result.skips == 1
    assert result.tags == []
    assert result.rng_snapshot() == restored.rng_snapshot()


@pytest.mark.parametrize(("tag", "expected"), [
    ("tag_economy", 68),
    ("tag_skip", 47),
    ("tag_handy", 31),
    ("tag_garbage", 23),
])
def test_env_r3_big_skip_projects_retained_boss_and_pays_each_copy(tag, expected):
    run = _run()
    run.public.blind = Blind(BlindType.BIG, 1200, reward=4, tag_key=tag)
    progression = run.require_blind_progression_state()
    progression.small_status = "Defeated"
    progression.big_status = "Select"
    progression.blind_on_deck = "Big"
    progression.big_tag = tag
    run.boss_selection_state = BossSelectionState()
    assert not can_skip_blind_exact(run)
    run.boss_selection_state.usage_counts["bl_house"] = 1
    run.hands_played, run.unused_discards, run.skips = 7, 3, 2
    run.tags = ["tag_double"]
    before = run.serialize()

    assert can_skip_blind_exact(run)
    result = skip_blind_exact(run)

    assert result.public.money == expected
    assert result.public.boss_name == "The House"
    assert result.public.blind.type is BlindType.BOSS
    assert (result.public.blind.requirement, result.public.blind.reward) == (1600, 5)
    next_progression = result.require_blind_progression_state()
    assert next_progression.big_status == "Skipped"
    assert next_progression.boss_status == "Select"
    assert next_progression.blind_on_deck == "Boss"
    assert result.skips == 3
    assert result.tags == []
    assert result.boss_selection_state == run.boss_selection_state
    assert result.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


def test_env_r3_investment_copies_remain_pending_through_restore_and_other_payout():
    run = _run(tag="tag_investment")
    run.tag_profile_state = TagProfileState(frozenset())
    run.tags = ["tag_investment", "tag_double", "tag_double"]
    run.require_blind_progression_state().big_tag = "tag_economy"
    run.boss_selection_state = BossSelectionState()
    run.boss_selection_state.usage_counts["bl_house"] = 1

    assert can_skip_blind_exact(run)
    pending = skip_blind_exact(run)
    assert pending.public.money == 17
    assert pending.tags == ["tag_investment"] * 4
    assert pending.tag_profile_state.discovered_center_keys == {"tag_investment"}
    restored = restore_headless_run_state(pending.serialize())
    paid = skip_blind_exact(restored)
    assert paid.tags == pending.tags
    assert paid.public.money == 34
    assert paid.rng_snapshot() == run.rng_snapshot()


@pytest.mark.parametrize("copies", [2, 5, 8])
def test_env_r3_juggle_double_applies_to_next_deal_and_expires_at_round_end(copies):
    run = pristine_red_white_reset("JUGGLE")
    run.public.blind.tag_key = "tag_juggle"
    run.require_blind_progression_state().small_tag = "tag_juggle"
    run.require_blind_progression_state().big_tag = "tag_economy"
    run.tags = ["tag_double"] * (copies - 1)
    run.public.hand_levels["HIGH_CARD"] = 1000

    pending = skip_blind_exact(run)
    assert pending.tags == ["tag_juggle"] * copies
    assert pending.public.hand_size == 8
    restored = restore_headless_run_state(pending.serialize())
    dealt = select_blind_exact(activate_selected_blind_progression(restored))
    assert dealt.public.hand_size == len(dealt.public.hand) == 8 + copies * 3
    assert dealt.public.temporary_tag_hand_size == copies * 3
    assert dealt.tags == []
    dealt = restore_headless_run_state(dealt.serialize())
    won = apply_supported_ordinary_play(dealt, (0,))
    shop = resolve_supported_ordinary_round(
        won, won.require_blind_progression_state()
    ).run
    assert shop.public.phase == "SHOP"
    assert shop.public.hand_size == 8
    assert shop.public.temporary_tag_hand_size == 0


@pytest.mark.parametrize(("key", "phase", "family"), [
    ("tag_charm", "TAROT_PACK", "arcana"),
    ("tag_meteor", "PLANET_PACK", "celestial"),
])
def test_observed_tag_variants_open_each_physical_copy_automatically(key, phase, family):
    from games.balatro.env.pack import skip_pack_exact

    run = pristine_red_white_reset(25)
    run.public.blind.tag_key = run.blind_progression_state.small_tag = key
    run.blind_progression_state.big_tag = "tag_voucher"
    run.draw_pile = run.require_playing_card_order()
    run.tags = ["tag_double"]
    assert not can_skip_blind_exact(run)
    run.tag_pack_variants = ((key, 2), (key, 1))
    snapshot = run.serialize()
    restored = restore_headless_run_state(snapshot)
    assert can_skip_blind_exact(restored) and restored.serialize() == snapshot
    first = skip_blind_exact(restored)
    assert first.public.phase == phase and first.tag_pack_variants == ((key, 1),)
    assert first.generated_center_discovered(f"p_{family}_mega_2") is True
    second = skip_pack_exact(restore_headless_run_state(first.serialize()))
    assert second.public.phase == phase and not second.tags and not second.tag_pack_variants
    assert second.generated_center_discovered(f"p_{family}_mega_1") is True
    done = skip_pack_exact(second)
    assert done.public.phase == "BLIND_SELECT" and done.public.blind.tag_key == "tag_voucher"
    assert done.public.money == run.public.money and done.skips == 1


@pytest.mark.parametrize("bad", [
    (("tag_meteor", 2),), (("tag_charm", True),), (("tag_charm", 3),),
    (("tag_charm", 1), ("tag_charm", 2)),
])
def test_skip_rejects_unmatched_pack_variants_before_rng(bad):
    run = pristine_red_white_reset(25)
    run.public.blind.tag_key = run.blind_progression_state.small_tag = "tag_charm"
    run.blind_progression_state.big_tag = "tag_voucher"
    run.tag_pack_variants = bad
    before = run.rng_snapshot()
    assert not can_skip_blind_exact(run)
    with pytest.raises(HeadlessTransitionError, match="variant"):
        run.serialize()
    assert run.rng_snapshot() == before


def test_env_r3_juggle_masks_unrepresentable_stacks():
    run = pristine_red_white_reset("JUGGLE-LIMIT")
    run.public.blind.tag_key = "tag_juggle"
    run.require_blind_progression_state().small_tag = "tag_juggle"
    run.require_blind_progression_state().big_tag = "tag_economy"
    run.tags = ["tag_double"] * 24
    assert not can_skip_blind_exact(run)


@pytest.mark.parametrize("copies", [0, 2])
def test_env_r3_orbital_uses_only_retained_target_without_resampling(copies):
    run = _run(tag="tag_orbital")
    assert not can_skip_blind_exact(run)
    run.require_blind_progression_state().small_orbital_hand = "PAIR"
    run.tags = ["tag_double"] * copies
    restored = restore_headless_run_state(run.serialize())
    assert can_skip_blind_exact(restored)

    result = skip_blind_exact(restored)
    expected = dict(run.public.hand_levels)
    expected["PAIR"] += 3 * (copies + 1)
    assert result.public.hand_levels == expected
    assert result.skips == 1
    assert result.tags == []
    assert result.rng_snapshot() == run.rng_snapshot()
    assert restored.serialize() == run.serialize()


@pytest.mark.parametrize("big", [False, True])
@pytest.mark.parametrize("copies", [0, 2])
def test_env_r3_boss_tag_copies_reroll_sequentially_without_payment(big, copies):
    run = _run(tag="tag_boss")
    progression = run.require_blind_progression_state()
    if big:
        progression.small_status = "Defeated"
        progression.big_status = "Select"
        progression.blind_on_deck = "Big"
        progression.big_tag = "tag_boss"
        run.public.blind = Blind(BlindType.BIG, 1200, reward=4, tag_key="tag_boss")
    run.tag_profile_state = TagProfileState(frozenset())
    run.tags = ["tag_double"] * copies
    assert not can_skip_blind_exact(run)
    run.boss_selection_state = BossSelectionState()
    run.boss_selection_state.usage_counts["bl_house"] = 1

    expected, selection = run, run.boss_selection_state
    for _ in range(copies + 1):
        expected, selection, boss = select_normal_boss(expected, selection, ante=2)

    before = run.serialize()
    assert can_skip_blind_exact(run)
    result = restore_headless_run_state(skip_blind_exact(run).serialize())
    successor = result.require_blind_progression_state()
    assert successor.blind_on_deck == ("Boss" if big else "Big")
    assert successor.boss_name == boss.boss_name
    assert successor.boss_rerolled
    assert result.public.boss_name == (boss.boss_name if big else None)
    assert result.public.money == 17
    assert result.skips == 1
    assert result.tags == []
    assert result.boss_selection_state == selection
    assert sum(selection.usage_counts.values()) == 2 + copies
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert run.serialize() == before


def _top_up_run(seed):
    run = pristine_red_white_reset(seed)
    progression = run.require_blind_progression_state()
    run.public.ante = progression.blind_ante = 2
    run.public.blind.tag_key = progression.small_tag = "tag_top_up"
    progression.big_tag = "tag_top_up"
    run.public.shop_inflation_observed = True
    return run


def test_env_r3_top_up_double_fills_only_vacant_slots_on_owned_area_streams():
    run = _top_up_run(1)
    run.public.joker_slots = 3
    run.tags = ["tag_double"]
    before = run.serialize()

    assert can_skip_blind_exact(run)
    result = skip_blind_exact(run)
    centers = [joker.center for joker in result.public.jokers]
    assert centers == ["j_crafty", "j_crazy", "j_raised_fist"]
    assert result.public.money == run.public.money
    assert result.tags == []
    assert set(result.rng.nodes) - set(run.rng.nodes) >= {"Joker1top2", "editop2"}
    assert "rarity2top" not in result.rng.nodes
    assert "etperpoll2" not in result.rng.nodes
    assert not set(centers) & {record["key"] for record in result.public.joker_generation_pools["1"]}
    assert run.serialize() == before

    full = skip_blind_exact(result)
    assert [joker.center for joker in full.public.jokers] == centers
    assert full.rng_snapshot() == result.rng_snapshot()


@pytest.mark.parametrize("vacancies", [0, 1, 2])
def test_top_up_polychrome_green_joker_respects_vacancies(vacancies):
    run = _top_up_run(2)
    run.public.joker_slots = vacancies
    before = run.serialize()
    result = skip_blind_exact(run)
    assert [j.center for j in result.public.jokers] == ["j_green_joker", "j_chaos"][:vacancies]
    if vacancies:
        green = result.public.jokers[0]
        assert (green.edition, green.mult, green.sell_cost) == ("Polychrome", 0, 4)
    else:
        assert result.rng_snapshot() == run.rng_snapshot()
    assert run.serialize() == before


@pytest.mark.parametrize(("edition", "score", "slots", "sale"), [
    (None, 32, 5, 2), ("Foil", 132, 5, 3), ("Holographic", 192, 5, 3),
    ("Polychrome", 48, 5, 4), ("Negative", 32, 6, 4),
])
def test_top_up_green_growth_resolves_before_edition(edition, score, slots, sale):
    from dataclasses import replace
    from games.balatro.env.shop_joker_generation import (
        acquire_generated_owned_joker, generate_top_up_joker_descriptor,
    )

    descriptor = generate_top_up_joker_descriptor(_top_up_run(2))
    run = acquire_generated_owned_joker(replace(descriptor, edition=edition))
    run.public.blind.tag_key = run.blind_progression_state.small_tag = "tag_economy"
    deal = select_blind_exact(activate_selected_blind_progression(skip_blind_exact(run)))
    result = apply_supported_ordinary_play(deal, (0,))
    state = restore_headless_run_state(result.serialize()).public
    assert (state.score, state.jokers[0].mult, state.joker_slots, state.jokers[0].sell_cost) == (
        score, 1, slots, sale,
    )


# First card at seed 2 is the Ace of Clubs. Pin chips and Mult separately
# so an edition applied at the wrong scoring stage cannot pass by accident.
_TOP_UP_CHIPS_MULT = {
    "j_joker": (16, 5), "j_gluttenous_joker": (16, 4), "j_half": (16, 21),
    "j_banner": (136, 1), "j_misprint": (16, 14), "j_raised_fist": (16, 5),
    "j_abstract": (16, 4), "j_gros_michel": (16, 16), "j_odd_todd": (47, 1),
    "j_scholar": (36, 5), "j_supernova": (16, 2), "j_ride_the_bus": (16, 2),
    "j_ice_cream": (116, 1), "j_blue_joker": (104, 1), "j_green_joker": (16, 2),
    "j_popcorn": (16, 21), "j_shoot_the_moon": (16, 14),
    "j_hanging_chad": (38, 1), "j_cavendish": (16, 3),
}


@pytest.mark.parametrize(("edition", "extra"), [
    (None, 0), ("Foil", 2), ("Holographic", 3), ("Polychrome", 5), ("Negative", 5),
])
def test_top_up_common_pool_acquisition_play_and_sale(edition, extra):
    from dataclasses import replace
    from games.balatro.env.joker_sale import sell_joker_exact
    from games.balatro.env.joker_centers import VANILLA_JOKER_CENTERS
    from games.balatro.env.shop_generation_state import record_gros_michel_extinction
    from games.balatro.env.round_end import apply_round_end_egg_growth
    from games.balatro.env.shop_joker_generation import (
        acquire_generated_owned_joker, generate_top_up_joker_descriptor,
    )

    run = _top_up_run(2)
    run.joker_hand_order = (
        "FLUSH_HOUSE", "FULL_HOUSE", "FLUSH", "PAIR", "HIGH_CARD", "STRAIGHT_FLUSH",
        "STRAIGHT", "TWO_PAIR", "FLUSH_FIVE", "FIVE_OF_A_KIND", "THREE_OF_A_KIND", "FOUR_OF_A_KIND",
    )
    pool = run.public.joker_generation_pools["1"]
    for key, cost in (("j_hanging_chad", 4), ("j_shoot_the_moon", 5),
                      ("j_swashbuckler", 4), ("j_ticket", 5)):
        pool.append({"key": key, "rarity": 1, "cost": cost, "unlocked": True,
                     "no_pool_flag": None, "yes_pool_flag": None})
    run.require_playing_card_order()[0].enhancement = "Gold"
    after_extinction = record_gros_michel_extinction(run)
    records = {record["key"]: record["cost"] for record in pool}
    records["j_cavendish"] = 4
    assert set(records) == {c.key for c in VANILLA_JOKER_CENTERS if c.rarity == 1}
    for key, base in records.items():
        source = after_extinction if key == "j_cavendish" else run
        descriptor = generate_top_up_joker_descriptor(source)
        owned = acquire_generated_owned_joker(replace(
            descriptor, center_key=key, base_cost=base, edition=edition,
            target_hand="PAIR" if key == "j_todo_list" else None,
        ))
        owned = restore_headless_run_state(owned.serialize())
        joker, = owned.public.jokers
        assert (joker.center, joker.edition, joker.cost) == (key, edition, base + extra)
        assert owned.public.money == run.public.money
        assert owned.public.joker_slots == 5 + (edition == "Negative")
        deal = select_blind_exact(owned)
        played = apply_supported_ordinary_play(deal, (0,))
        chips, mult = _TOP_UP_CHIPS_MULT.get(key, (16, 1))
        chips += 50 if edition == "Foil" else 0
        if edition == "Holographic":
            mult += 30 if key == "j_cavendish" else 10
        score = chips * mult
        assert played.public.score == (score * 3 // 2 if edition == "Polychrome" else score), key

        owned.public.phase = "SHOP"
        owned.public.shop_active = True
        sale = max(1, (base + extra) // 2)
        if key == "j_egg":
            apply_round_end_egg_growth(owned)
            sale += 3
        sold = sell_joker_exact(owned, 0)
        assert sold.public.money == run.public.money + sale, key
        assert not sold.public.jokers and sold.public.joker_slots == 5, key


def test_top_up_seed_eight_retains_foil_misprint_after_juggler():
    run = _top_up_run(8)
    before = run.serialize()
    assert can_skip_blind_exact(run)
    result = restore_headless_run_state(skip_blind_exact(run).serialize())
    assert [(joker.center, joker.edition) for joker in result.public.jokers] == [
        ("j_juggler", None), ("j_misprint", "Foil"),
    ]
    assert "misprint" not in result.rng.nodes
    assert run.serialize() == before


def test_top_up_rechecks_capacity_after_a_negative_first_draw(monkeypatch):
    from dataclasses import replace
    from games.balatro.env import shop_joker_generation as generation

    generate = generation.generate_top_up_joker_descriptor

    def negative_first(run):
        descriptor = generate(run)
        return descriptor if run.public.jokers else replace(descriptor, edition="Negative")

    monkeypatch.setattr(generation, "generate_top_up_joker_descriptor", negative_first)
    run = _top_up_run(2)
    run.public.joker_slots = 1
    before = run.serialize()
    state = skip_blind_exact(run).public
    assert state.joker_slots == 2
    assert [joker.center for joker in state.jokers] == ["j_green_joker", "j_chaos"]
    assert run.serialize() == before


def test_top_up_unsupported_second_acquisition_leaves_no_partial_joker(monkeypatch):
    from dataclasses import replace
    from games.balatro.env import shop_joker_generation as generation

    generate = generation.generate_top_up_joker_descriptor

    def unsupported_second(run):
        descriptor = generate(run)
        return replace(descriptor, edition="Unknown") if run.public.jokers else descriptor

    monkeypatch.setattr(generation, "generate_top_up_joker_descriptor", unsupported_second)
    run = _top_up_run(2)
    before = run.serialize()
    assert not can_skip_blind_exact(run)
    with pytest.raises(HeadlessTransitionError):
        skip_blind_exact(run)
    assert run.serialize() == before


def test_top_up_rejects_invalid_capacity_without_advancing():
    run = _top_up_run(2)
    run.public.joker_slots = -1
    before = run.rng_snapshot()
    assert not can_skip_blind_exact(run)
    assert run.rng_snapshot() == before


def _ethereal_backend(seed):
    class UnusedPolicy:
        def decide(self, state):
            raise AssertionError("Ethereal is a strategic boundary")

    backend = PPOHeadlessBackend(UnusedPolicy())
    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.public.blind = Blind(BlindType.SMALL, 800, reward=3, tag_key="tag_ethereal")
    run.public.blind_score = 800
    run.blind_progression_state = _run(tag="tag_ethereal").blind_progression_state
    run, selection, boss = select_normal_boss(run, run.boss_selection_state, ante=2)
    run.boss_selection_state = selection
    run.blind_progression_state.boss_name = boss.boss_name
    run.draw_pile = list(run.require_playing_card_order())
    backend._run = run
    backend._frame = backend._boundary_frame(run, 0)
    return backend


def test_ethereal_backend_opens_observes_serializes_and_skips_pack():
    backend = _ethereal_backend("ETH-1")
    skip = EnvAction.from_alias("SKIP_BLIND")
    assert skip in backend.legal_actions()
    backend.step(skip)
    run = backend.run

    assert run.public.phase == "SPECTRAL_PACK"
    assert run.pack_choices == ["c_cryptid", "c_immolate"]
    assert len(run.public.hand) == 8
    assert run.generated_center_discovered("p_spectral_normal_1") is True
    assert backend._frame.encoded_observation().values[3443:3445] != (0.0, 0.0)
    snapshot = serialize_headless_run_state(run)
    restored = restore_headless_run_state(snapshot)
    assert serialize_headless_run_state(restored) == snapshot
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}) not in backend.legal_actions()
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1}) in backend.legal_actions()

    backend.step(EnvAction.from_alias("SKIP_PACK"))

    assert backend.run.public.phase == "BLIND_SELECT"
    assert backend.run.public.blind.type is BlindType.BIG
    assert not backend.run.public.hand and not backend.run.pack_choices
    assert len(backend.run.draw_pile) == 52
    assert not backend.run.consumable_usage_counts


def test_ethereal_backend_uses_untargeted_offer_once_and_returns_hand():
    backend = _ethereal_backend("ETH-3")
    backend.step(EnvAction.from_alias("SKIP_BLIND"))
    assert backend.run.pack_choices == ["c_wraith", "c_black_hole"]
    pick = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})
    assert pick in backend.legal_actions()

    backend.step(pick)

    assert set(backend.run.public.hand_levels.values()) == {2}
    assert backend.run.consumable_usage_counts == {"c_black_hole": 1}
    assert backend.run.public.phase == "BLIND_SELECT"
    assert not backend.run.public.hand and not backend.run.pack_choices
    assert len(backend.run.draw_pile) == 52
    assert pick not in backend.legal_actions()


@pytest.mark.parametrize(("seed", "offer", "center", "seal"), [
    (2, 0, "c_talisman", "Gold"),
    (5, 1, "c_trance", "Blue"),
    (6, 0, "c_deja_vu", "Red"),
    (11, 1, "c_medium", "Purple"),
    (19, 1, "c_aura", None),
    (29, 0, "c_cryptid", None),
])
def test_ethereal_backend_masks_and_executes_each_targeted_spectral(seed, offer, center, seal):
    backend = _ethereal_backend(seed)
    backend.step(EnvAction.from_alias("SKIP_BLIND"))
    run = backend.run
    assert run.pack_choices[offer] == center
    target = run.public.hand[2]
    origin = next(i for i, card in enumerate(run.require_playing_card_order()) if card is target)
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": offer, "target_index": 2})
    legal = backend.legal_actions()
    assert legal_action_mask(legal).values[action_index(action)]
    target_actions = [item.payload()["target_index"] for item in legal
                      if item.alias == "CHOOSE_PACK_OPTION"
                      and item.payload().get("option_index") == offer]
    assert target_actions == list(range(8))
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": offer, "target_index": 8}) not in legal

    backend.step(action)

    result = backend.run
    card = result.require_playing_card_order()[origin]
    assert any(retained is card for retained in result.draw_pile)
    assert result.public.phase == "BLIND_SELECT" and not result.public.hand
    assert not result.pack_choices and result.consumable_usage_counts == {center: 1}
    if seal is not None:
        assert card.seal == seal and target.seal is None
    elif center == "c_aura":
        assert card.edition in {"Foil", "Holographic", "Polychrome"} and target.edition is None
    else:
        assert len(result.draw_pile) == 54
        assert all((copy.rank, copy.suit) == (card.rank, card.suit)
                   for copy in result.require_playing_card_order()[-2:])


def test_ethereal_backend_masks_aura_for_edited_target():
    backend = _ethereal_backend(19)
    backend.step(EnvAction.from_alias("SKIP_BLIND"))
    backend.run.public.hand[0].edition = "Foil"
    legal = backend.legal_actions()
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1, "target_index": 0}) not in legal
    assert EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1, "target_index": 1}) in legal



def test_throwback_tracks_a_real_skip_without_mutating_the_input():
    from games.balatro.jokers.throwback import ThrowbackJoker

    run = _run()
    run.skips = 1
    joker = ThrowbackJoker()
    joker.x_mult = 1.25
    run.public.jokers = [joker]
    result = skip_blind_exact(run)
    assert result.skips == 2 and result.public.jokers[0].x_mult == 1.5
    assert run.skips == 1 and joker.x_mult == 1.25
