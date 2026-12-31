import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_progression import BlindProgressionState
from games.balatro.env.boss_cash_out import cash_out_supported_boss
from games.balatro.env.deal import deal_supported_round_start
from games.balatro.env.public_observation import public_observation_state
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.jokers.to_the_moon import ToTheMoonJoker
from games.balatro.jokers.smiley_face import SmileyFaceJoker
from games.balatro.jokers.sly_joker import SlyJoker
from games.balatro.jokers.shortcut import ShortcutJoker
from games.balatro.jokers.scholar import ScholarJoker
from games.balatro.state import BalatroState


def _boss_round(name: str, *, money: int = 14, reward: int = 5) -> HeadlessRunState:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "DRAW_TO_HAND"
    state.money = money
    state.hand_size = 8
    state.boss_name = name
    state.blind_is_boss = True
    state.blind = Blind(BlindType.BOSS, requirement=100, reward=reward)
    state.blind_score = 100
    run = HeadlessRunState(public=state, seed="BOSSCASH")
    for card in run.require_playing_card_order():
        card.played_this_ante_observed = True
    return run


def _finish(run: HeadlessRunState, *, score: int = 120, hands: int = 1) -> HeadlessRunState:
    dealt = deal_supported_round_start(run)
    dealt.public.phase = "ROUND_EVAL"
    dealt.public.score = score
    dealt.public.hands_remaining = hands
    return dealt


@pytest.mark.parametrize("cash,interest", [(-12, 0), (-2, 0), (-1, 1), (19, 5), (54, 5)])
@pytest.mark.parametrize("hands", [0, 3])
def test_last_hand_cashout_counts_red_gold_before_interest_and_excludes_awards(cash, interest, hands):
    from games.balatro.jokers.golden_joker import GoldenJoker

    run = _finish(_boss_round("The Psychic", money=cash), hands=hands)
    run.public.hand[0].enhancement = "Gold"
    run.public.hand[0].seal = "Red"
    run.public.jokers = [GoldenJoker()]
    run.tags = ["tag_investment"]
    before = run.rng_snapshot()
    paid = cash_out_supported_boss(run)
    # Gold and Red give $6 before interest. Golden Joker pays $4 afterwards.
    assert paid.public.money == cash + 6 + interest + hands + 4 + 5 + 25
    assert paid.tags == []
    assert run.public.money == cash and run.rng_snapshot() == before
    assert run.tags == ["tag_investment"]
    with pytest.raises(HeadlessTransitionError):
        cash_out_supported_boss(paid)


@pytest.mark.parametrize("discount", [25, 50])
@pytest.mark.parametrize("negative", [False, True])
def test_boss_cashout_preserves_discount_edition_rate_and_antimatter(discount, negative):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _finish(_boss_round("The Psychic"))
    state = run.public
    state.vouchers_observed = True
    state.vouchers = ["v_clearance_sale", "v_hone", "v_glow_up", "v_blank", "v_antimatter"]
    if discount == 50:
        state.vouchers.append("v_liquidation")
    state.shop_discount_percent_observed = True
    state.shop_discount_percent = discount
    state.joker_generation_edition_rate = 4.0
    state.joker_slots = 6 + int(negative)
    if negative:
        state.jokers = [materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem("j_joker", 1, 2, "Negative", 5 if discount == 25 else 3, True)
        )]
    shop = cash_out_supported_boss(run).public
    assert shop.vouchers == state.vouchers
    assert (shop.shop_discount_percent, shop.joker_generation_edition_rate) == (discount, 4.0)
    assert shop.joker_slots == 6 + int(negative)


@pytest.mark.parametrize("vouchers,discount,rate,slots", [
    ([], 25, 1.0, 5),
    (["v_clearance_sale"], 0, 1.0, 5),
    (["v_liquidation"], 50, 1.0, 5),
    (["v_hone", "v_glow_up"], 0, 2.0, 5),
    (["v_glow_up"], 0, 4.0, 5),
    (["v_antimatter"], 0, 1.0, 6),
    (["v_blank", "v_antimatter"], 0, 1.0, 5),
])
def test_boss_cashout_rejects_missing_predecessors_and_stale_values(vouchers, discount, rate, slots):
    run = _finish(_boss_round("The Psychic"))
    state = run.public
    state.vouchers_observed = True
    state.vouchers = vouchers
    state.shop_discount_percent_observed = True
    state.shop_discount_percent = discount
    state.joker_generation_edition_rate = rate
    state.joker_slots = slots
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError):
        cash_out_supported_boss(run)
    assert run.rng_snapshot() == before and state.phase == "ROUND_EVAL"


def test_env_r2_boss_cashout_consumes_investment_without_raising_interest():
    run = _finish(_boss_round("The Psychic", money=4), hands=1)
    run.tags = ["tag_investment", "tag_double", "tag_investment"]
    result = cash_out_supported_boss(run)
    assert result.public.money == 60
    assert result.tags == ["tag_double"]
    assert run.tags == ["tag_investment", "tag_double", "tag_investment"]


def _card_signature(card):
    return (
        card.live_id,
        card.rank,
        card.suit,
        card.enhancement,
        card.edition,
        card.seal,
        card.permanent_bonus,
        card.debuffed,
        card.forced_selection,
    )


@pytest.mark.parametrize("joker_type", [SmileyFaceJoker, SlyJoker])
def test_env_r2_boss_cashout_preserves_wasteful_with_scoring_joker(joker_type):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = ["v_wasteful"]
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 4
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 5
    run.public.jokers = [joker_type()]

    result = cash_out_supported_boss(run)

    assert result.public.money == 22
    assert result.public.round_reset_discards == 5
    assert type(result.public.jokers[0]) is joker_type

    run.public.round_reset_discards = 4
    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)


def test_env_r2_simple_boss_cashout_pays_and_enters_ungenerated_shop():
    run = _finish(_boss_round("The Psychic", money=14, reward=5), hands=1)
    run.require_playing_card_order()[0].played_this_ante = True

    result = cash_out_supported_boss(run)

    # $14 + $5 Boss reward + $1 unused hand + $2 pre-payout interest.
    assert result.public.money == 22
    assert result.public.phase == "SHOP"
    assert result.public.shop_active is True
    assert result.public.shop_jokers == []
    assert result.public.shop_consumables == []
    assert result.public.shop_boosters == []
    assert result.public.shop_vouchers == []
    # Ante progression is owned by leaving the shop, not cash-out.
    assert result.public.ante == 1
    assert not any(card.played_this_ante for card in result.require_playing_card_order())
    assert run.require_playing_card_order()[0].played_this_ante is True


def test_env_r2_boss_cashout_resets_campfire_mult():
    run = _finish(_boss_round("The Psychic"))
    joker = CampfireJoker()
    joker.x_mult = 1.5
    run.public.jokers = [joker]

    result = cash_out_supported_boss(run)

    assert result.public.jokers[0].x_mult == 1.0
    assert run.public.jokers[0].x_mult == 1.5


@pytest.mark.parametrize(("debuffed", "payout"), [(False, 3), (True, 0)])
def test_env_r2_boss_cashout_applies_cloud9_nonstone_count_and_debuff(debuffed, payout):
    from games.balatro.jokers.cloud_9 import Cloud9Joker

    run = _finish(_boss_round("The Psychic"))
    nines = [card for card in run.public.owned_deck if card.rank == "9"]
    nines[0].enhancement = "Stone"
    nines[1].debuffed = True
    joker = Cloud9Joker()
    joker.debuffed = debuffed
    run.public.jokers = [joker]

    result = cash_out_supported_boss(run)

    assert result.public.money == 22 + payout
    assert run.public.money == 14


def test_env_r2_boss_cashout_held_gold_contributes_to_interest_before_boss_defeat():
    from games.balatro.jokers.mime import MimeJoker

    run = _finish(_boss_round("The Psychic", money=4))
    run.public.hand[0].enhancement = "Gold"
    mime = MimeJoker()
    mime.debuffed = True
    run.public.jokers = [mime]

    result = cash_out_supported_boss(run)

    assert result.public.money == 14
    assert run.public.money == 4


def test_env_r2_boss_cashout_upgrades_rocket_before_payout_and_persists():
    from games.balatro.jokers.rocket import RocketJoker

    run = _finish(_boss_round("The Psychic", money=14, reward=5), hands=1)
    run.public.jokers = [RocketJoker()]

    result = cash_out_supported_boss(run)

    assert run.public.money == 14
    assert run.public.jokers[0].dollars == 1
    assert result.public.money == 25
    assert result.public.jokers[0].dollars == 3
    assert result.public.jokers[0].increase == 2
    assert result.public.jokers[0] is not run.public.jokers[0]


def test_env_r2_boss_cashout_preserves_exact_crystal_ball_noop():
    run = _finish(_boss_round("The Psychic", money=14, reward=5), hands=1)
    run.public.vouchers = ["v_crystal_ball"]
    run.public.vouchers_observed = True
    run.public.consumable_slots = 3
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 22
    assert result.public.phase == "SHOP"
    assert result.public.vouchers == ["v_crystal_ball"]
    assert result.public.vouchers_observed is True
    assert result.public.consumable_slots == 3
    assert result.public.shop_discount_percent == 0
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    "vouchers",
    [
        ["v_overstock_norm"],
        ["v_overstock_norm", "v_overstock_plus"],
    ],
)
def test_env_r2_boss_cashout_preserves_exact_overstock_noop(vouchers):
    run = _finish(_boss_round("The Pillar", money=2, reward=5), hands=2)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 9
    assert result.public.phase == "SHOP"
    assert result.public.vouchers == vouchers
    assert result.public.vouchers_observed is True
    assert result.public.shop_jokers == []
    assert result.public.shop_consumables == []
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "tarot_rate", "planet_rate"),
    [
        (["v_tarot_merchant"], 9.6, 4.0),
        (["v_tarot_merchant", "v_tarot_tycoon"], 32.0, 4.0),
        (["v_planet_merchant"], 4.0, 9.6),
        (["v_planet_merchant", "v_planet_tycoon"], 4.0, 32.0),
    ],
)
def test_env_r2_boss_cashout_preserves_exact_shop_type_rate_noop(
    vouchers,
    tarot_rate,
    planet_rate,
):
    run = _finish(_boss_round("The Pillar", money=3, reward=5), hands=1)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.tarot_rate = tarot_rate
    run.public.planet_rate = planet_rate
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 9
    assert result.public.vouchers == vouchers
    assert result.public.tarot_rate == tarot_rate
    assert result.public.planet_rate == planet_rate
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "base_reroll_cost"),
    [
        (["v_reroll_surplus"], 3),
        (["v_reroll_surplus", "v_reroll_glut"], 1),
    ],
)
def test_env_r2_boss_cashout_preserves_exact_reroll_voucher_noop(
    vouchers,
    base_reroll_cost,
):
    run = _finish(_boss_round("The Psychic", money=5, reward=5), hands=1)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.base_reroll_cost = base_reroll_cost
    run.reroll_cost = base_reroll_cost + 2
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 12
    assert result.public.vouchers == vouchers
    assert result.base_reroll_cost == base_reroll_cost
    assert result.reroll_cost == base_reroll_cost
    assert result.rng_snapshot() == before_rng
    assert run.reroll_cost == base_reroll_cost + 2


@pytest.mark.parametrize(
    ("vouchers", "hand_size"),
    [
        (["v_paint_brush"], 9),
        (["v_paint_brush", "v_palette"], 10),
    ],
)
@pytest.mark.parametrize("with_scholar", [False, True])
def test_env_r2_boss_cashout_preserves_exact_hand_size_voucher_noop(
    vouchers,
    hand_size,
    with_scholar,
):
    run = _finish(_boss_round("The Psychic", money=4, reward=5), hands=1)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.hand_size = hand_size
    if with_scholar:
        run.public.jokers = [ScholarJoker()]
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 10
    assert result.public.vouchers == vouchers
    assert result.public.hand_size == hand_size
    assert result.rng_snapshot() == before_rng
    if with_scholar:
        assert type(result.public.jokers[0]) is ScholarJoker


def test_env_r2_manacle_cashout_validates_paint_brush_active_reduction():
    run = _boss_round("The Manacle", money=4, reward=5)
    run.public.vouchers = ["v_paint_brush"]
    run.public.vouchers_observed = True
    run.public.hand_size = 8
    run.boss_hand_size_sub = 1
    run = _finish(run, hands=1)

    result = cash_out_supported_boss(run)

    assert result.public.hand_size == 9
    assert result.boss_hand_size_sub is None
    assert result.public.vouchers == ["v_paint_brush"]


@pytest.mark.parametrize(
    ("vouchers", "reset_hands", "reset_discards"),
    [
        (["v_hieroglyph"], 3, 4),
        (["v_hieroglyph", "v_petroglyph"], 3, 3),
        (["v_hieroglyph", "v_wasteful"], 3, 5),
        (["v_hieroglyph", "v_wasteful", "v_recyclomancy"], 3, 6),
    ],
)
@pytest.mark.parametrize("with_shortcut", [False, True])
def test_env_r2_boss_cashout_preserves_exact_ante_voucher_noop(
    vouchers,
    reset_hands,
    reset_discards,
    with_shortcut,
):
    run = _finish(_boss_round("The Psychic", money=6, reward=5), hands=1)
    run.public.ante = 0
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = reset_hands
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = reset_discards
    run.blind_progression_state = BlindProgressionState(blind_ante=-1)
    if with_shortcut:
        run.public.jokers = [ShortcutJoker()]
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 13
    assert result.public.ante == 0
    assert result.public.vouchers == vouchers
    assert result.public.round_reset_hands == reset_hands
    assert result.public.round_reset_discards == reset_discards
    assert result.rng_snapshot() == before_rng
    if with_shortcut:
        assert type(result.public.jokers[0]) is ShortcutJoker


@pytest.mark.parametrize(
    ("vouchers", "reset_hands", "reset_discards"),
    [
        (["v_grabber"], 5, 4),
        (["v_grabber", "v_nacho_tong"], 6, 4),
        (["v_wasteful"], 4, 5),
        (["v_wasteful", "v_recyclomancy"], 4, 6),
    ],
)
def test_env_r2_boss_cashout_preserves_exact_round_resource_voucher_noop(
    vouchers,
    reset_hands,
    reset_discards,
):
    run = _finish(_boss_round("The Psychic", money=6, reward=5), hands=1)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = reset_hands
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = reset_discards
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 13
    assert result.public.vouchers == vouchers
    assert result.public.round_reset_hands == reset_hands
    assert result.public.round_reset_discards == reset_discards
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "interest_cap", "expected_money"),
    [
        (["v_seed_money"], 50, 115),
        (["v_seed_money", "v_money_tree"], 100, 125),
    ],
)
def test_env_r2_boss_cashout_applies_exact_interest_cap_voucher_payout(
    vouchers,
    interest_cap,
    expected_money,
):
    run = _finish(_boss_round("The Psychic", money=100, reward=5), hands=0)
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.interest_cap_observed = True
    run.public.interest_cap = interest_cap
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == expected_money
    assert result.public.vouchers == vouchers
    assert result.public.interest_cap_observed is True
    assert result.public.interest_cap == interest_cap
    assert result.rng_snapshot() == before_rng


def test_env_r2_boss_cashout_composes_seed_money_with_round_resource_voucher():
    run = _finish(_boss_round("The Psychic", money=50, reward=5), hands=1)
    run.public.vouchers = ["v_seed_money", "v_wasteful"]
    run.public.vouchers_observed = True
    run.public.interest_cap_observed = True
    run.public.interest_cap = 50
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 4
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 5

    result = cash_out_supported_boss(run)

    assert result.public.money == 66
    assert result.public.vouchers == ["v_seed_money", "v_wasteful"]
    assert result.public.round_reset_discards == 5


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("round_reset_hands", 5),
        ("round_reset_discards", 3),
        ("round_reset_hands_observed", False),
        ("round_reset_discards_observed", False),
    ],
)
def test_env_r2_boss_cashout_rejects_stale_wasteful_resources_atomically(
    field,
    value,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = ["v_wasteful"]
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 4
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 5
    setattr(run.public, field, value)
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "consumable_slots", "edition_rate"),
    [
        (["v_hone"], 2, 2.0),
        (["v_crystal_ball", "v_hone"], 3, 2.0),
    ],
)
def test_env_r2_boss_cashout_preserves_exact_hone_noop(
    vouchers,
    consumable_slots,
    edition_rate,
):
    run = _finish(_boss_round("The Manacle", money=4, reward=5), hands=2)
    run.public.hand_size = 7
    run.boss_hand_size_sub = 1
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.consumable_slots = consumable_slots
    run.public.joker_generation_edition_rate = edition_rate
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.money == 11
    assert result.public.phase == "SHOP"
    assert result.public.vouchers == vouchers
    assert result.public.consumable_slots == consumable_slots
    assert result.public.joker_generation_edition_rate == edition_rate
    assert result.public.hand_size == 8
    assert result.boss_hand_size_sub is None
    assert result.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "observed"),
    [
        (["v_crystal_ball"], False),
        (["v_crystal_ball", "v_crystal_ball"], True),
        (["v_overstock_plus"], True),
        (["v_tarot_tycoon"], True),
        (["v_planet_tycoon"], True),
        (["v_reroll_glut"], True),
        (["v_palette"], True),
        (["v_petroglyph"], True),
        (["v_nacho_tong"], True),
        (["v_recyclomancy"], True),
        (["v_money_tree"], True),
        (["v_unknown"], True),
    ],
)
def test_env_r2_boss_cashout_rejects_inexact_voucher_state_atomically(
    vouchers,
    observed,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = vouchers
    run.public.vouchers_observed = observed
    before_money = run.public.money
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.public.money == before_money
    assert run.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("interest_cap", "observed"),
    [
        (25, True),
        (100, True),
        (50.0, True),
        (50, False),
    ],
)
def test_env_r2_boss_cashout_rejects_stale_seed_money_cap_atomically(
    interest_cap,
    observed,
):
    run = _finish(_boss_round("The Window", money=100, reward=5), hands=0)
    run.public.vouchers = ["v_seed_money"]
    run.public.vouchers_observed = True
    run.public.interest_cap = interest_cap
    run.public.interest_cap_observed = observed
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.public.money == 100
    assert run.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("vouchers", "consumable_slots", "edition_rate"),
    [
        (["v_crystal_ball"], 2, 1.0),
        (["v_hone"], 2, 1.0),
        (["v_hone"], 2, 4.0),
        (["v_crystal_ball", "v_hone"], 3, 1.0),
    ],
)
def test_env_r2_boss_cashout_rejects_inexact_persisted_voucher_effects(
    vouchers,
    consumable_slots,
    edition_rate,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.consumable_slots = consumable_slots
    run.public.joker_generation_edition_rate = edition_rate

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)


@pytest.mark.parametrize(
    ("vouchers", "tarot_rate", "planet_rate"),
    [
        (["v_tarot_merchant"], 4.0, 4.0),
        (["v_tarot_merchant"], 32.0, 4.0),
        (["v_tarot_merchant", "v_tarot_tycoon"], 9.6, 4.0),
        (["v_planet_merchant"], 4.0, 4.0),
        (["v_planet_merchant"], 4.0, 32.0),
        (["v_planet_merchant", "v_planet_tycoon"], 4.0, 9.6),
    ],
)
def test_env_r2_boss_cashout_rejects_inexact_shop_type_rate_state(
    vouchers,
    tarot_rate,
    planet_rate,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = vouchers
    run.public.vouchers_observed = True
    run.public.tarot_rate = tarot_rate
    run.public.planet_rate = planet_rate

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)


@pytest.mark.parametrize(
    ("base_reroll_cost", "reroll_cost"),
    [
        (5, 5),
        (1, 3),
        (3, 2),
        (3.0, 3),
        (3, 3.0),
    ],
)
def test_env_r2_boss_cashout_rejects_inexact_reroll_voucher_costs_atomically(
    base_reroll_cost,
    reroll_cost,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = ["v_reroll_surplus"]
    run.public.vouchers_observed = True
    run.base_reroll_cost = base_reroll_cost
    run.reroll_cost = reroll_cost
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.base_reroll_cost == base_reroll_cost
    assert run.reroll_cost == reroll_cost
    assert run.rng_snapshot() == before_rng


@pytest.mark.parametrize("hand_size", [8, 10])
def test_env_r2_boss_cashout_rejects_inexact_paint_brush_hand_size_atomically(
    hand_size,
):
    run = _finish(_boss_round("The Goad"))
    run.public.vouchers = ["v_paint_brush"]
    run.public.vouchers_observed = True
    run.public.hand_size = hand_size
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.public.hand_size == hand_size
    assert run.rng_snapshot() == before_rng


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("round_reset_hands", 4),
        ("round_reset_discards", 2),
        ("round_reset_hands_observed", False),
        ("round_reset_discards_observed", False),
    ],
)
def test_env_r2_boss_cashout_rejects_inexact_hieroglyph_resources_atomically(
    field,
    value,
):
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = ["v_hieroglyph"]
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 3
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 4
    run.blind_progression_state = BlindProgressionState(
        blind_ante=run.public.ante - 1
    )
    setattr(run.public, field, value)
    before_rng = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.rng_snapshot() == before_rng


def test_env_r2_boss_cashout_rejects_stale_hieroglyph_private_ante():
    run = _finish(_boss_round("The Psychic"))
    run.public.vouchers = ["v_hieroglyph"]
    run.public.vouchers_observed = True
    run.public.round_reset_hands_observed = True
    run.public.round_reset_hands = 3
    run.public.round_reset_discards_observed = True
    run.public.round_reset_discards = 4
    run.blind_progression_state = BlindProgressionState(
        blind_ante=run.public.ante + 1
    )

    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(run)


def test_env_r2_boss_cashout_rejects_unknown_ante_history_atomically():
    run = _finish(_boss_round("The Psychic"))
    run.require_playing_card_order()[-1].played_this_ante_observed = False

    with pytest.raises(HeadlessTransitionError, match="authoritative permanent-card history"):
        cash_out_supported_boss(run)

    assert run.public.phase == "ROUND_EVAL"
    assert run.public.money == 14


def test_env_r2_manacle_boss_cashout_restores_persistent_hand_size_without_draw():
    run = _boss_round("The Manacle", money=9, reward=5)
    run.public.hand_size = 7
    run.boss_hand_size_sub = 1
    run = _finish(run, hands=0)
    assert len(run.public.hand) == 7

    result = cash_out_supported_boss(run)

    assert result.public.hand_size == 8
    assert result.boss_hand_size_sub is None
    assert result.public.hand == []
    assert len(result.draw_pile) == 52
    # $9 + $5 reward + $1 interest.
    assert result.public.money == 15


def test_env_r2_static_suit_boss_cashout_clears_debuffs_before_repopulation():
    run = _boss_round("The Goad", money=4, reward=5)
    for card in run.public.deck:
        card.debuffed = card.suit == "Spades"
    run = _finish(run, hands=0)
    assert sum(card.debuffed for card in run.require_playing_card_order()) == 13

    result = cash_out_supported_boss(run)

    assert all(not card.debuffed for card in result.require_playing_card_order())
    assert result.public.money == 9
    assert len(result.draw_pile) == 52


def test_env_r2_boss_cashout_preserves_pre_payout_interest_with_supported_joker_dollars():
    from games.balatro.jokers.golden_joker import GoldenJoker

    run = _finish(_boss_round("The Eye", money=24, reward=5), hands=0)
    run.public.jokers.append(GoldenJoker())
    run.public.boss_blind_state_observed = True
    run.public.boss_blind_hands = {"PAIR"}

    result = cash_out_supported_boss(run)

    # $24 + $5 Boss + $4 Golden + $4 interest. Golden does not raise interest.
    assert result.public.money == 37
    assert result.public.boss_blind_state_observed is False
    assert result.public.boss_blind_hands == set()


def test_env_r2_amber_acorn_cashout_preserves_shuffled_order_and_reveals_it_in_shop():
    run = _boss_round("Amber Acorn", money=14, reward=5)
    # Model the already-randomized physical order at ROUND_EVAL. Normal defeat
    # flips Jokers face-up but does not restore creation order or draw RNG again.
    first = FlatMultJoker(1)
    second = FlatMultJoker(2)
    third = FlatMultJoker(3)
    run.public.jokers = [third, first, second]
    run.joker_order_state = None
    run = HeadlessRunState(
        public=run.public,
        seed=run.seed,
        rng_state=run.rng_snapshot(),
        playing_card_order=run.playing_card_order,
    )
    run = _finish(run, hands=0)
    before_rng = run.rng_snapshot()
    before_order = [joker.mult for joker in run.public.jokers]

    result = cash_out_supported_boss(run)
    visible = public_observation_state(result.public)

    assert [joker.mult for joker in result.public.jokers] == before_order
    assert [joker.mult for joker in visible.jokers] == before_order
    assert result.rng_snapshot() == before_rng
    assert result.public.phase == "SHOP"
    assert result.public.money == 21


def test_env_r2_verdant_leaf_cashout_clears_all_card_debuffs_without_disable_event():
    run = _boss_round("Verdant Leaf", money=14, reward=5)
    for card in run.require_playing_card_order():
        card.debuffed = True
    run = _finish(run, hands=0)
    assert all(card.debuffed for card in run.require_playing_card_order())

    result = cash_out_supported_boss(run)

    assert all(not card.debuffed for card in result.require_playing_card_order())
    assert result.public.blind.disabled is False
    assert result.public.phase == "SHOP"
    assert len(result.draw_pile) == 52
    # $14 + $5 reward + $2 pre-payout interest.
    assert result.public.money == 21
    assert all(card.debuffed for card in run.require_playing_card_order())


def test_env_r2_crimson_heart_cashout_clears_joker_debuff_without_extra_rng():
    run = _finish(_boss_round("Crimson Heart", money=14, reward=5), hands=0)
    joker = FlatMultJoker(3)
    joker.debuffed = True
    run.public.jokers = [joker]
    setattr(run.public.blind, "prepped", False)
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result.public.jokers[0].debuffed is False
    assert getattr(result.public.blind, "prepped", False) is True
    assert result.public.blind.disabled is False
    assert result.public.phase == "SHOP"
    assert result.public.money == 21
    assert result.rng_snapshot() == before_rng
    assert run.public.jokers[0].debuffed is True
    assert getattr(run.public.blind, "prepped", False) is False


@pytest.mark.parametrize("boss_name", ["The House", "The Wheel", "The Mark", "The Fish"])
def test_env_r2_facing_state_boss_cashout_repopulates_exactly_without_extra_rng(boss_name):
    run = _finish(_boss_round(boss_name, money=14, reward=5), hands=0)
    before_rng = run.rng_snapshot()
    permanent_cards = sorted(_card_signature(card) for card in run.require_playing_card_order())

    result = cash_out_supported_boss(run)

    assert result.public.phase == "SHOP"
    assert result.public.money == 21
    assert result.public.hand == []
    assert len(result.draw_pile) == 52
    assert sorted(_card_signature(card) for card in result.draw_pile) == permanent_cards
    assert result.rng_snapshot() == before_rng
    assert run.public.phase == "ROUND_EVAL"


def test_env_r2_boss_cashout_isolates_input_and_rejects_unsupported_cleanup():
    run = _finish(_boss_round("The Psychic"))
    before_money = run.public.money
    before_hand = list(run.public.hand)
    before_rng = run.rng_snapshot()

    result = cash_out_supported_boss(run)

    assert result is not run
    assert run.public.money == before_money
    assert run.public.phase == "ROUND_EVAL"
    assert run.public.hand == before_hand
    assert run.rng_snapshot() == before_rng
    assert result.rng_snapshot() == before_rng

    unsupported = _finish(_boss_round("Unsupported Boss"))
    with pytest.raises(HeadlessTransitionError, match="not exactly owned"):
        cash_out_supported_boss(unsupported)


def test_env_r2_boss_cashout_rejects_uncleared_or_nonboss_boundary():
    run = _finish(_boss_round("The Psychic"), score=99)
    with pytest.raises(HeadlessTransitionError, match="uncleared"):
        cash_out_supported_boss(run)

    run = _finish(_boss_round("The Psychic"))
    run.public.blind.type = BlindType.BIG
    with pytest.raises(HeadlessTransitionError, match="Boss Blind"):
        cash_out_supported_boss(run)


def test_env_r2_boss_moon_interest_resumes_after_crimson_heart_defeat():
    run = _finish(_boss_round("Crimson Heart"), hands=0)
    joker = ToTheMoonJoker()
    joker.debuffed = True
    run.public.jokers = [joker]
    setattr(run.public.blind, "prepped", False)

    result = cash_out_supported_boss(run)

    assert result.public.money == 23
    assert result.public.jokers[0].debuffed is False
    assert joker.debuffed is True


def test_env_r2_boss_moon_cashout_carries_unpaid_debt_without_interest():
    run = _finish(_boss_round("The Psychic", money=-10), hands=1)
    run.public.jokers = [ToTheMoonJoker()]

    assert cash_out_supported_boss(run).public.money == -4

@pytest.mark.parametrize(("debuffed", "expected"), [(False, 8), (True, 5)])
def test_env_r2_boss_egg_growth_uses_pre_defeat_debuff(debuffed, expected):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _finish(_boss_round("Crimson Heart"), hands=0)
    egg = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_egg", 1, 4, None, 4, True)
    )
    egg.sell_value = 3
    egg.sell_cost = 5
    egg.debuffed = debuffed
    run.public.jokers = [egg]
    setattr(run.public.blind, "prepped", False)

    result = cash_out_supported_boss(run)

    assert result.public.jokers[0].sell_cost == expected
    assert result.public.jokers[0].debuffed is False
    assert egg.sell_cost == 5


@pytest.mark.parametrize("debuffed", [True, False])
def test_env_r2_boss_gift_card_uses_pre_defeat_debuff(debuffed):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _finish(_boss_round("Crimson Heart"), hands=0)
    gift = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_gift", 2, 6, None, 6, True)
    )
    gift.debuffed = debuffed
    run.public.jokers = [gift]
    run.public.blind.prepped = False
    result = cash_out_supported_boss(run)
    assert result.public.jokers[0].sell_cost == (3 if debuffed else 4)
    assert result.public.jokers[0].debuffed is False and gift.sell_cost == 3


@pytest.mark.parametrize("debuffed", [False, True])
def test_hit_the_road_reset_precedes_crimson_heart_release(debuffed):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _finish(_boss_round("Crimson Heart"), hands=0)
    road = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_hit_the_road", 3, 8, None, 8, True)
    )
    road.x_mult = 2.5
    road.debuffed = debuffed
    run.public.jokers = [road]
    run.public.blind.prepped = False
    result = cash_out_supported_boss(run)
    assert result.public.jokers[0].x_mult == (2.5 if debuffed else 1.0)
    assert not result.public.jokers[0].debuffed and road.x_mult == 2.5


@pytest.mark.parametrize(("center", "expected"), [("j_merry_andy", 8), ("j_drunkard", 6)])
def test_wasteful_and_discard_joker_preserve_exact_red_reset(center, expected):
    from games.balatro.jokers.merry_andy import MerryAndyJoker
    from games.balatro.jokers.drunkard import DrunkardJoker

    run = _boss_round("The Psychic")
    state = run.public
    state.vouchers = ["v_wasteful"]
    state.vouchers_observed = True
    state.round_reset_hands_observed = state.round_reset_discards_observed = True
    state.round_reset_hands = 4
    state.round_reset_discards = expected
    joker = MerryAndyJoker() if center == "j_merry_andy" else DrunkardJoker()
    joker.center = center
    state.jokers = [joker]
    state.hand_size = 7 if center == "j_merry_andy" else 8
    won = _finish(run)
    assert cash_out_supported_boss(won).public.round_reset_discards == expected
    won.public.round_reset_discards -= 1
    with pytest.raises(HeadlessTransitionError, match="Voucher economy modifiers"):
        cash_out_supported_boss(won)
    assert won.public.round_reset_discards == expected - 1


def test_historical_initial_discard_allowance_survives_adjustment_without_touching_counters():
    from games.balatro.env.episode_backend import pristine_red_white_reset

    current = pristine_red_white_reset(0).serialize()
    assert "initial_discard_allowance" not in current["private"]
    current["public"]["round_reset_discards"] = current["public"]["discards_remaining"] = 3
    restored = HeadlessRunState.restore(current)
    assert restored.initial_discard_allowance == 3
    assert "initial_discard_allowance" not in current["private"]
    assert restored.serialize() == current
    restored.public.round_reset_discards += 1
    restored.public.vouchers = ["v_wasteful"]
    adjusted = HeadlessRunState.restore(restored.serialize())
    assert adjusted.initial_discard_allowance == 3
    assert (adjusted.public.round_reset_discards, adjusted.public.discards_remaining) == (4, 3)
    bad = adjusted.serialize()
    bad["private"]["initial_discard_allowance"] = True
    with pytest.raises(HeadlessTransitionError):
        HeadlessRunState.restore(bad)


def test_later_snapshot_does_not_guess_discard_baseline_from_remaining_counters():
    from games.balatro.env.episode_backend import pristine_red_white_reset

    later = pristine_red_white_reset(0).serialize()
    later["public"]["round"] = 2
    later["public"]["round_reset_discards"] = later["public"]["discards_remaining"] = 3
    restored = HeadlessRunState.restore(later)
    assert restored.initial_discard_allowance is None
    assert restored.public.round_reset_discards == restored.public.discards_remaining == 3
