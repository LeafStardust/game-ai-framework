from dataclasses import FrozenInstanceError

import pytest

from games.balatro.env.action_encoding import (
    PUBLIC_ACTION_SCHEMA,
    PUBLIC_ACTION_VERSION,
    ActionMask,
    PublicActionEncodingError,
    action_from_index,
    action_index,
    apply_action_mask,
    legal_action_mask,
)
from games.balatro.env.actions import EnvAction
from games.balatro.env.transition import HeadlessRunState, ShopTransitionEngine
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.state import BalatroState


def test_env_o_action_schema_is_versioned_fixed_and_contract_ordered():
    assert PUBLIC_ACTION_SCHEMA.version == PUBLIC_ACTION_VERSION
    assert PUBLIC_ACTION_SCHEMA.shape == (6133,)
    assert [(slot.index, slot.alias, slot.params) for slot in PUBLIC_ACTION_SCHEMA.slots[:4]] == [
        (0, "END_SHOP", ()),
        (1, "BUY_JOKER", (("slot", 0),)),
        (2, "BUY_JOKER", (("slot", 1),)),
        (3, "BUY_JOKER", (("slot", 2),)),
    ]
    assert [slot.alias for slot in PUBLIC_ACTION_SCHEMA.slots[25:27]] == ["SKIP_BLIND", "SELECT_BLIND"]
    assert [
        action_index(EnvAction.from_alias("BUY_VOUCHER", {"slot": slot}))
        for slot in (0, 1, 2)
    ] == [4, 27, 28]
    fifth = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 4})
    assert action_index(fifth) == 29
    assert action_from_index(139).payload() == {"option_index": 4, "target_index": 21}
    assert action_from_index(140).payload() == {
        "option_index": 0, "target_index": 0, "second_target_index": 1,
    }
    assert action_from_index(1294).payload() == {
        "option_index": 4, "target_index": 20, "second_target_index": 21,
    }
    assert action_from_index(1295).payload() == {"begin_three_targets": 1, "option_index": 0}
    assert action_from_index(1321).payload() == {"select_three_target": 21}
    assert action_from_index(1322).payload() == {"consumable_index": 0, "target_index": 0}
    assert action_from_index(1387).payload() == {"consumable_index": 2, "target_index": 21}
    assert action_from_index(1388).payload() == {"consumable_index": 0, "begin_held_targets": 2}
    assert action_from_index(1415).payload() == {"select_held_target": 21}
    assert legal_action_mask((fifth,)).values == (False,) * 29 + (True,) + (False,) * (len(PUBLIC_ACTION_SCHEMA.slots) - 30)


def test_env_o_v9_policy_columns_retain_their_meaning():
    from hashlib import sha256
    import json

    # Additional inventory actions must not renumber existing policy outputs.
    columns = [
        (slot.index, slot.alias, slot.action_id, slot.params)
        for slot in PUBLIC_ACTION_SCHEMA.slots[:1416]
    ]
    encoded = json.dumps(columns, separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == "de3e162d4414b384cf5072df46db6d14ef74f19cfee0bd46abe9f528d2c32a84"


def test_env_o_v11_appends_only_held_sales_and_preserves_every_v10_policy_column():
    from hashlib import sha256
    import json

    columns = [
        (slot.index, slot.alias, slot.action_id, slot.params)
        for slot in PUBLIC_ACTION_SCHEMA.slots[:5916]
    ]
    encoded = json.dumps(columns, separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == "634e2269c61f059bb8e216759dd24e72db54c6c6c241a647459217d4bb421bd8"
    assert [slot.action() for slot in PUBLIC_ACTION_SCHEMA.slots[5916:6099]] == [
        EnvAction.from_alias("SELL_CONSUMABLE", {"consumable_index": index}) for index in range(183)
    ]


def test_boss_reroll_appends_to_v11():
    import json
    from hashlib import sha256

    columns = [(s.index, s.alias, s.action_id, s.params) for s in PUBLIC_ACTION_SCHEMA.slots[:6099]]
    assert sha256(json.dumps(columns, separators=(",", ":")).encode()).hexdigest() == (
        "9526631b9332464260b659417244361b92b10ac1415ed3866ad543af1bb050e7"
    )
    assert action_from_index(6099) == EnvAction.from_alias("REROLL_BOSS")


def test_buy_card_appends_to_v12():
    import json
    from hashlib import sha256

    columns = [(s.index, s.alias, s.action_id, s.params) for s in PUBLIC_ACTION_SCHEMA.slots[:6100]]
    assert sha256(json.dumps(columns, separators=(",", ":")).encode()).hexdigest() == (
        "4e18b1b7214577edbc9c89014f7b808f8cc6e56775dd1885ab2347333d5f117a"
    )
    for slot in range(4):
        assert action_from_index(6100 + slot) == EnvAction.from_alias("BUY_CARD", {"slot": slot})


def test_more_voucher_offers_append_after_v13():
    import json
    from hashlib import sha256

    columns = [(s.index, s.alias, s.action_id, s.params) for s in PUBLIC_ACTION_SCHEMA.slots[:6104]]
    assert sha256(json.dumps(columns, separators=(",", ":")).encode()).hexdigest() == (
        "d1db6866b939c3512a6683cc8074dca3a8a8a0c05dbc5bf3c2719568053b911f"
    )
    for slot in range(3, 32):
        assert action_from_index(6104 + slot - 3) == EnvAction.from_alias("BUY_VOUCHER", {"slot": slot})


def test_env_o_action_indices_round_trip_parameterized_slots():
    for slot in PUBLIC_ACTION_SCHEMA.slots:
        assert action_index(slot.action()) == slot.index
        assert action_from_index(slot.index) == slot.action()


def test_env_o_legality_mask_uses_only_exact_actions_and_is_immutable():
    actions = (
        EnvAction.from_alias("BUY_JOKER", {"slot": 2}),
        EnvAction.from_alias("REROLL_SHOP"),
        EnvAction.from_alias("SELL_JOKER", {"joker_index": 4}),
    )
    mask = legal_action_mask(actions)
    assert mask.schema_version == PUBLIC_ACTION_VERSION
    assert mask.shape == PUBLIC_ACTION_SCHEMA.shape
    assert {index for index, value in enumerate(mask.values) if value} == {
        action_index(action) for action in actions
    }
    with pytest.raises(FrozenInstanceError):
        mask.values = ()


def test_env_o_masked_probabilities_make_illegal_mass_exactly_zero():
    legal = EnvAction.from_alias("SELECT_BLIND")
    mask = legal_action_mask((legal,))
    result = apply_action_mask([1.0] * len(mask.values), mask)
    assert result[action_index(legal)] == 1.0
    assert all(value == 0.0 for index, value in enumerate(result) if index != action_index(legal))
    assert sum(result) == 1.0


def test_env_o_mask_consumes_canonical_shop_legality_without_reimplementing_it():
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.phase = "SHOP"
    state.shop_active = True
    state.money = 2
    joker = FlatMultJoker()
    joker.price = 2
    joker.edition = None
    state.shop_jokers = [joker]
    run = HeadlessRunState(public=state, seed="ACTION-SCHEMA")
    actions = ShopTransitionEngine().legal_actions(run)
    mask = legal_action_mask(actions)
    assert {PUBLIC_ACTION_SCHEMA.slots[index].alias for index, value in enumerate(mask.values) if value} == {
        "BUY_JOKER", "END_SHOP"
    }


def test_env_o_terminal_empty_mask_returns_all_zero_without_rescue_action():
    mask = legal_action_mask(())
    assert apply_action_mask([1.0] * len(mask.values), mask) == (0.0,) * len(mask.values)


@pytest.mark.parametrize(
    "action",
    [
        EnvAction.from_alias("BUY_JOKER", {"slot": 3}),
        EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 5}),
        EnvAction.from_alias("END_SHOP", {"slot": 0}),
    ],
)
def test_env_o_out_of_schema_parameters_fail_closed(action):
    with pytest.raises(PublicActionEncodingError, match="outside the versioned schema"):
        action_index(action)


def test_env_o_duplicate_actions_and_zero_legal_mass_fail_closed():
    action = EnvAction.from_alias("END_SHOP")
    with pytest.raises(PublicActionEncodingError, match="duplicate legal action"):
        legal_action_mask((action, action))
    mask = legal_action_mask((action,))
    with pytest.raises(PublicActionEncodingError, match="zero probability mass"):
        apply_action_mask([0.0] * len(mask.values), mask)


def test_env_o_probability_shape_and_values_fail_closed():
    mask = legal_action_mask(())
    with pytest.raises(PublicActionEncodingError, match="shape"):
        apply_action_mask([], mask)
    bad = [1.0] * len(mask.values)
    bad[0] = float("nan")
    with pytest.raises(PublicActionEncodingError, match="finite and nonnegative"):
        apply_action_mask(bad, mask)
    with pytest.raises(PublicActionEncodingError, match="version mismatch"):
        apply_action_mask([1.0] * len(mask.values), ActionMask("old", mask.values))


def test_env_o_targeted_pack_choices_append_after_existing_actions():
    first = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": 0})
    last = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1, "target_index": 21})
    assert (action_index(first), action_index(last)) == (30, 73)
    assert action_from_index(73) == last
    final = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 4, "target_index": 21})
    assert action_index(final) == 139
    invalid = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0, "target_index": False})
    with pytest.raises(PublicActionEncodingError, match="outside the versioned schema"):
        action_index(invalid)


@pytest.mark.parametrize("index", [3, 4, 182])
def test_extended_held_slots_have_independent_direct_and_targeted_actions(index):
    actions = tuple(
        EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": index, **extra})
        for extra in ({}, {"target_index": 0}, {"target_index": 21},
                      {"begin_held_targets": 2}, {"begin_held_targets": 3})
    )
    start = 1416 + 25 * (index - 3)
    expected = [start + n for n in (0, 1, 22, 23, 24)]
    assert [action_index(action) for action in actions] == expected
    assert tuple(action_from_index(i) for i in expected) == actions
    mask = legal_action_mask(actions)
    assert [i for i, bit in enumerate(mask.values) if bit] == expected
    with pytest.raises(PublicActionEncodingError):
        action_index(EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 183}))
