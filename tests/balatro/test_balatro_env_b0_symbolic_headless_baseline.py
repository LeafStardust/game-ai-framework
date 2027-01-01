import pytest

from games.balatro.actions import BalatroAction
from games.balatro.env.actions import EnvAction
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.state import EnvStateFrame, RunStatus, TurnOwner
from games.balatro.env.symbolic_baseline import (
    SYMBOLIC_HEADLESS_BASELINE_VERSION,
    DeterministicSymbolicHeadlessBaseline,
    SymbolicHeadlessBaselineError,
)
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.shop_policy import BalatroShopPolicy
from games.balatro.state import BalatroState


def _frame(*, status=RunStatus.RUNNING, owner=TurnOwner.AGENT):
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.owned_deck = state.deck.copy()
    state.phase = "SHOP"
    state.shop_active = True
    joker = FlatMultJoker()
    joker.center = "j_joker"
    joker.price = 2
    joker.edition = None
    state.shop_jokers = [joker]
    return EnvStateFrame(state, status=status, owner=owner)


def test_env_b0_existing_shop_policy_maps_exact_end_shop_action():
    policy = BalatroShopPolicy()
    baseline = DeterministicSymbolicHeadlessBaseline(
        lambda state, actions: policy.choose_action(state, list(actions))
    )
    decision = baseline.select(_frame(), (EnvAction.from_alias("END_SHOP"),))
    assert decision.baseline_version == SYMBOLIC_HEADLESS_BASELINE_VERSION
    assert decision.action == EnvAction.from_alias("END_SHOP")


def test_env_b0_symbolic_target_maps_back_to_exact_legal_slot():
    legal = (
        EnvAction.from_alias("END_SHOP"),
        EnvAction.from_alias("BUY_JOKER", {"slot": 0}),
    )
    baseline = DeterministicSymbolicHeadlessBaseline(
        lambda state, actions: actions[1]
    )
    assert baseline.select(_frame(), legal).action == legal[1]


def test_env_b0_symbolic_policy_receives_isolated_public_state():
    frame = _frame()
    frame.state.deck[0].live_id = 101
    frame.state.owned_deck[0].live_id = 101
    frame.state.shop_jokers[0].live_id = 202
    frame.state.shop_jokers[0].area_index = 0
    original_money = frame.state.money

    def mutate_copy(state, actions):
        assert len(state.deck) == 52
        assert set(state.deck) == {None}
        assert state.owned_deck[0].live_id is None
        assert state.shop_jokers[0].live_id is None
        assert state.shop_jokers[0].area_index is None
        state.money = 999
        state.shop_jokers[0].price = 999
        return actions[0]

    decision = DeterministicSymbolicHeadlessBaseline(mutate_copy).select(
        frame, (EnvAction.from_alias("BUY_JOKER", {"slot": 0}),)
    )
    assert decision.action.alias == "BUY_JOKER"
    assert frame.state.money == original_money
    assert frame.state.shop_jokers[0].price == 2


def test_env_b0_symbolic_masker_replaces_frozen_public_items_without_mutation():
    frame = _frame()
    voucher = GeneratedShopVoucherItem(
        center_key="v_overstock_norm",
        base_cost=10,
        price=10,
        area_index=0,
        discovered=True,
    )
    frame.state.shop_vouchers = [voucher]

    def assert_masked(state, actions):
        assert state.shop_vouchers[0].area_index is None
        assert state.shop_vouchers[0] is not voucher
        return actions[0]

    decision = DeterministicSymbolicHeadlessBaseline(assert_masked).select(
        frame, (EnvAction.from_alias("END_SHOP"),)
    )

    assert decision.action == EnvAction.from_alias("END_SHOP")
    assert frame.state.shop_vouchers[0] is voucher
    assert voucher.area_index == 0


def test_env_b0_ambiguous_or_non_candidate_symbolic_output_fails_closed():
    legal = (EnvAction.from_alias("END_SHOP"),)
    baseline = DeterministicSymbolicHeadlessBaseline(
        lambda state, actions: BalatroAction("REFRESH_SHOP")
    )
    with pytest.raises(SymbolicHeadlessBaselineError, match="exactly one legal candidate"):
        baseline.select(_frame(), legal)


def test_env_b0_pack_choice_mapping_remains_fail_closed_without_public_objects():
    legal = (EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0}),)
    with pytest.raises(SymbolicHeadlessBaselineError, match="pack-choice objects"):
        DeterministicSymbolicHeadlessBaseline(lambda state, actions: actions[0]).select(
            _frame(), legal
        )


def test_env_b0_empty_nonterminal_and_nonagent_calls_fail_closed():
    baseline = DeterministicSymbolicHeadlessBaseline(lambda state, actions: actions[0])
    with pytest.raises(SymbolicHeadlessBaselineError, match="empty legal action mask"):
        baseline.select(_frame(), ())
    with pytest.raises(SymbolicHeadlessBaselineError, match="agent-owned"):
        baseline.select(_frame(owner=TurnOwner.ENVIRONMENT), ())


def test_env_b0_terminal_empty_actions_returns_none():
    baseline = DeterministicSymbolicHeadlessBaseline(lambda state, actions: actions[0])
    terminal = _frame(status=RunStatus.LOSS, owner=TurnOwner.TERMINAL)
    assert baseline.select(terminal, ()) is None


def test_env_b0_invalid_decider_fails_closed():
    with pytest.raises(TypeError, match="decider"):
        DeterministicSymbolicHeadlessBaseline(None)


def test_generated_joker_shop_recommendation_preserves_legal_slot_and_metadata():
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider
    from games.balatro.env.shop_items import GeneratedShopJokerItem

    frame = _frame()
    offer = GeneratedShopJokerItem("j_joker", 1, 2, None, 0, False, 2)
    frame.state.shop_jokers = [offer, offer]
    frame.state.money = 10
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 1})

    def choose(state, actions):
        model = state.shop_jokers[1]
        assert type(model) is FlatMultJoker and actions[1].target is model
        assert (model.center, model.price, model.cost, model.discovered) == ("j_joker", 0, 2, False)
        selected = _canonical_symbolic_decider(state, actions)
        assert selected is actions[1]
        return selected

    policy = DeterministicSymbolicHeadlessBaseline(choose)
    assert policy.select(frame, (EnvAction.from_alias("END_SHOP"), buy)).action == buy
    assert frame.state.shop_jokers == [offer, offer]


@pytest.mark.parametrize("key,rarity,cost", [
    ("j_mail", 1, 4), ("j_castle", 2, 6), ("j_idol", 2, 6),
    ("j_ancient", 3, 8), ("j_todo_list", 1, 4),
])
def test_symbolic_unobserved_round_target_is_not_guessed(key, rarity, cost):
    from games.balatro.env.shop_items import GeneratedShopJokerItem

    frame = _frame()
    frame.state.shop_jokers = [GeneratedShopJokerItem(key, rarity, cost, None, cost, True)]
    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    end = EnvAction.from_alias("END_SHOP")
    policy = DeterministicSymbolicHeadlessBaseline(lambda state, actions: actions[0])
    assert policy.select(frame, (buy, end)).action == end
    with pytest.raises(SymbolicHeadlessBaselineError, match="fully observed"):
        policy.select(frame, (buy,))


def test_symbolic_public_to_do_list_target_and_edition_survive_projection():
    from games.balatro.env.shop_items import GeneratedShopJokerItem
    from games.balatro.hand import PokerHand

    frame = _frame()
    frame.state.visible_poker_hands = ("HIGH_CARD", "PAIR")
    frame.state.shop_jokers = [
        GeneratedShopJokerItem("j_todo_list", 1, 4, "Foil", 6, True, target_hand="PAIR")
    ]

    def choose(state, actions):
        target = actions[0].target
        assert target.target_hand is PokerHand.PAIR
        assert (target.price, target.edition) == (6, "Foil")
        return actions[0]

    buy = EnvAction.from_alias("BUY_JOKER", {"slot": 0})
    assert DeterministicSymbolicHeadlessBaseline(choose).select(frame, (buy,)).action == buy


def test_symbolic_playing_card_slot_masks_private_creation_order():
    from dataclasses import replace
    from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider

    frame = _frame()
    card = GeneratedShopPlayingCardItem("A", "Hearts", None, "Foil", 3, created_after=52)
    frame.state.shop_playing_cards = [card, replace(card, created_after=53)]
    end = EnvAction.from_alias("END_SHOP")
    buy = EnvAction.from_alias("BUY_CARD", {"slot": 1})

    def inspect(state, actions):
        assert actions[1].target is state.shop_playing_cards[1]
        assert state.shop_playing_cards == [replace(card, created_after=None)] * 2
        return actions[1]

    assert DeterministicSymbolicHeadlessBaseline(inspect).select(frame, (end, buy)).action == buy
    default = DeterministicSymbolicHeadlessBaseline(_canonical_symbolic_decider)
    assert default.select(frame, (end, buy)).action == end
    assert frame.state.shop_playing_cards[1].created_after == 53
    with pytest.raises(SymbolicHeadlessBaselineError, match="legal BUY_CARD slot"):
        default.select(_frame(), (end, buy))


@pytest.mark.parametrize("case", [
    "eligible", "missing", "duplicate", "different_object", "modified",
    "joker", "observatory", "another_consumable", "later", "purchase",
])
def test_first_shop_planet_use_only_before_unopposed_exit(case, monkeypatch):
    from copy import deepcopy
    from games.balatro.actions import BalatroAction
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider
    from games.balatro.planets import PLANET_CARDS

    state = _frame().state
    state.round = 2 if case == "later" else 1
    planet = deepcopy(PLANET_CARDS["MERCURY"])
    state.consumables = [planet]
    if case == "another_consumable":
        state.consumables.append(deepcopy(planet))
    if case == "modified":
        planet.chips += 1
    if case == "joker":
        state.jokers = [state.shop_jokers[0]]
    if case == "observatory":
        state.vouchers = ["v_telescope", "v_observatory"]
    end = BalatroAction("END_SHOP")
    use = BalatroAction("USE_CONSUMABLE", target=deepcopy(planet) if case == "different_object" else planet)
    actions = [end]
    if case != "missing":
        actions.append(use)
    if case == "duplicate":
        actions.append(use)
    if case == "purchase":
        buy = BalatroAction("BUY_JOKER", target=state.shop_jokers[0])
        actions.append(buy)
        monkeypatch.setattr(BalatroShopPolicy, "choose_action", lambda *_: buy)
        assert _canonical_symbolic_decider(state, tuple(actions)) is buy
        return
    assert _canonical_symbolic_decider(state, tuple(actions)) is (use if case == "eligible" else end)


@pytest.mark.parametrize("key,expected", [
    ("c_empress", "Empress"), ("c_tower", "Tower"), ("c_chariot", "Chariot"),
    ("c_justice", "Justice"), ("c_lovers", "Lovers"), ("c_heirophant", "Hierophant"),
    ("c_magician", "Magician"), ("c_devil", "Devil"),
])
def test_symbolic_enhancement_offer_retains_public_slot_and_effect(key, expected):
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    frame = _frame()
    offer = GeneratedShopConsumableItem("Tarot", key, 3, 0, False, 3)
    frame.state.shop_consumables = [offer, offer]
    legal = tuple(EnvAction.from_alias("BUY_CONSUMABLE", {"slot": i}) for i in (0, 1))

    def inspect(state, actions):
        target = actions[1].target
        assert target is state.shop_consumables[1] and target is not actions[0].target
        assert type(target).__name__ == expected
        assert (target.price, target.coupon_original_price, target.discovered) == (0, 3, False)
        assert target.center_key == key
        policy = BalatroShopPolicy()
        value = policy.item_value_estimator.consumable_build.evaluate(target, state)
        assert any(feature.startswith("enhancement:") for feature in value.descriptor.transforms)
        score = policy.score_action(state, actions[1])
        assert score.item_utility == pytest.approx(value.intrinsic_gain + value.build_path_gain)
        assert score.price_penalty == 0
        return actions[1]

    assert DeterministicSymbolicHeadlessBaseline(inspect).select(frame, legal).action == legal[1]
    assert frame.state.shop_consumables[1] is offer


def test_symbolic_tarot_offer_rejects_modified_or_missing_slot():
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    frame = _frame()
    baseline = DeterministicSymbolicHeadlessBaseline(lambda state, actions: actions[0])
    action = EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0})
    with pytest.raises(SymbolicHeadlessBaselineError, match="legal BUY_CONSUMABLE slot"):
        baseline.select(frame, (action,))
    frame.state.shop_consumables = [GeneratedShopConsumableItem("Tarot", "c_tower", 3, 3, gift_bonus=1)]
    with pytest.raises(SymbolicHeadlessBaselineError, match="modified Tarot"):
        baseline.select(frame, (action,))


@pytest.mark.parametrize("key,money,full,expected", [
    ("c_hermit", 6, False, "END_SHOP"),
    ("c_hermit", 6, True, "USE_CONSUMABLE"),
    ("c_hermit", 25, False, "USE_CONSUMABLE"),
    ("c_temperance", 10, False, "END_SHOP"),
    ("c_temperance", 10, True, "USE_CONSUMABLE"),
])
def test_symbolic_shop_exit_delegates_legal_economy_use(key, money, full, expected):
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem

    frame = _frame()
    state = frame.state
    state.money = money
    state.jokers = [state.shop_jokers.pop()]
    del state.jokers[0].price
    state.jokers[0].sell_cost = 4
    held = GeneratedShopConsumableItem("Tarot", key, 3, 3)
    state.consumables = [held]
    state.consumable_slots = 1 if full else 2
    end = EnvAction.from_alias("END_SHOP")
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    baseline = DeterministicSymbolicHeadlessBaseline(_canonical_symbolic_decider)
    assert baseline.select(frame, (end,)).action == end
    assert baseline.select(frame, (end, use)).action.alias == expected
    assert state.consumables[0] is held and state.money == money


def test_symbolic_hermit_purchase_prices_before_use_and_respects_perkeo():
    from games.balatro.env.ppo_promotion_evaluation import _canonical_symbolic_decider
    from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
    from games.balatro.jokers.perkeo import PerkeoJoker

    frame = _frame()
    frame.state.money = 13
    item = GeneratedShopConsumableItem("Tarot", "c_hermit", 3, 3)
    frame.state.shop_consumables = [item]

    def inspect(state, actions):
        score = BalatroShopPolicy().score_action(state, actions[0])
        assert "Hermit deterministic money gain=10" in score.notes
        return actions[0]

    buy = EnvAction.from_alias("BUY_CONSUMABLE", {"slot": 0})
    assert DeterministicSymbolicHeadlessBaseline(inspect).select(frame, (buy,)).action == buy
    frame.state.consumables = [frame.state.shop_consumables.pop()]
    frame.state.jokers = [PerkeoJoker()]
    frame.state.jokers[0].center = "j_perkeo"
    end = EnvAction.from_alias("END_SHOP")
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    baseline = DeterministicSymbolicHeadlessBaseline(_canonical_symbolic_decider)
    assert baseline.select(frame, (end, use)).action == end
