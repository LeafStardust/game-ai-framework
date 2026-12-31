from dataclasses import FrozenInstanceError, replace
from hashlib import sha256

import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.card import BalatroCard
from games.balatro.env.consumable_centers import (
    VANILLA_PLANET_CENTER_ORDER,
    VANILLA_SPECTRAL_CENTER_ORDER,
    VANILLA_TAROT_CENTER_ORDER,
)
from games.balatro.env.observation_encoding import (
    PUBLIC_OBSERVATION_SCHEMA,
    PUBLIC_OBSERVATION_VERSION,
    BOSS_NAMES,
    JOKER_CENTER_KEYS,
    PublicObservationEncodingError,
    VOUCHER_KEYS,
    encode_public_observation,
)
from games.balatro.env.public_observation import public_observation_state
from games.balatro.env.actions import EnvAction
from games.balatro.env.state import EnvStateFrame, RunStatus, TurnOwner
from games.balatro.env.shop_items import GeneratedShopJokerItem
from games.balatro.env.shop_consumable_items import GeneratedShopConsumableItem
from games.balatro.env.shop_voucher_items import GeneratedShopVoucherItem
from games.balatro.env.transition import HeadlessRunState, ShopTransitionEngine
from games.balatro.env.voucher_capabilities import SHOP_BASE_GENERATION_VOUCHER_KEYS
from games.balatro.env.voucher_centers import VANILLA_VOUCHER_CENTER_KEYS
from games.balatro.env.boss_selection import VANILLA_BOSS_NAMES
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.castle import CastleJoker
from games.balatro.jokers.cloud_9 import Cloud9Joker
from games.balatro.jokers.rocket import RocketJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.spectrals import create_spectral
from games.balatro.state import BalatroState


def _frame() -> EnvStateFrame:
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.owned_deck = state.deck.copy()
    state.phase = "SELECTING_HAND"
    state.money = 7
    state.blind = Blind(BlindType.SMALL, 300, reward=3)
    state.hand = [BalatroCard("A", "Spades", live_id=901, facing_observed=True)]
    state.jokers = [FlatMultJoker()]
    return EnvStateFrame(state, RunStatus.RUNNING, TurnOwner.TACTICAL_POLICY)


def test_shop_playing_card_observation_keeps_price_coupon_and_modifiers():
    from games.balatro.env.shop_playing_card_items import GeneratedShopPlayingCardItem

    frame = _frame()
    frame.state.phase = "SHOP"
    frame.state.shop_playing_cards = [
        GeneratedShopPlayingCardItem("A", "Diamonds", "Bonus", "Foil", 3),
        GeneratedShopPlayingCardItem("9", "Diamonds", "Stone", None, 0, 1),
    ]
    encoded = encode_public_observation(frame)
    assert _at(encoded, "shop.playing_cards.0.price") == 3
    assert _at(encoded, "shop.playing_cards.0.edition") > 0
    assert _at(encoded, "shop.playing_cards.1.coupon") == 1
    assert _at(encoded, "shop.playing_cards.1.enhancement") > 0
    assert _at(encoded, "shop.playing_cards.2.present") == 0


def _at(encoded, name):
    return encoded.values[PUBLIC_OBSERVATION_SCHEMA.feature_names.index(name)]


def test_env_o_schema_is_versioned_fixed_and_ordered():
    encoded = _frame().encoded_observation()
    assert PUBLIC_OBSERVATION_SCHEMA.version == PUBLIC_OBSERVATION_VERSION
    assert encoded.schema_version == PUBLIC_OBSERVATION_VERSION
    assert encoded.shape == PUBLIC_OBSERVATION_SCHEMA.shape
    assert encoded.shape == (6442,)
    assert PUBLIC_OBSERVATION_SCHEMA.feature_names[:5] == (
        "frame.status", "frame.owner", "state.phase", "state.money", "state.ante"
    )
    assert _at(encoded, "state.money") == 7.0
    assert _at(encoded, "state.blind.requirement") == 300.0
    assert _at(encoded, "hand.0.rank") == 13.0
    assert _at(encoded, "jokers.0.present") == 1.0


def test_boss_offer_preserves_all_v21_feature_positions():
    from hashlib import sha256

    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    assert sha256("\n".join(names[:5277]).encode()).hexdigest() == (
        "133f2dc178c0c26c6b591392569f385874ac7776cb14f67eacf9625b1bdc9fda"
    )
    assert sha256("\n".join(names[:5279]).encode()).hexdigest() == (
        "f6c44564544da13c13b322535b966771241b61abbda514059f1188100e6b0dd8"
    )
    assert sha256("\n".join(names[:5343]).encode()).hexdigest() == (
        "30a3482c1c86d72a061c64f3ce1c0549662d88027c686b6711000fb664aa5fee"
    )
    assert names[5277:5279] == ("blind.offered_boss", "blind.boss_rerolled")


def test_large_spectral_preserves_all_v20_feature_positions():
    from hashlib import sha256

    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    assert sha256("\n".join(names[:5275]).encode()).hexdigest() == (
        "a1ca6337a27f29ae7d5ef494ccfb08998956e17815a6d28c8870e4f07db42434"
    )
    assert names[5275:5277] == ("pack.spectrals.2.center", "pack.spectrals.3.center")
    assert _frame().encoded_observation().values[5275:5277] == (0, 0)


def test_to_do_offer_targets_append_to_v19_in_shop_and_buffoon_order():
    from hashlib import sha256
    from games.balatro.env.observation_encoding import HAND_KEYS, PublicObservationEncodingError

    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    assert sha256("\n".join(names[:5268]).encode()).hexdigest() == (
        "6875ce10da4edfbfd6259b2f2dce4f247fba421738f75834d393820abe354c7e"
    )
    frame = _frame()
    state = frame.state
    state.visible_poker_hands = ("PAIR", "FLUSH")
    state.phase = "BUFFOON_PACK"
    empty = GeneratedShopJokerItem("j_joker", 1, 2, None, 2)
    todo = GeneratedShopJokerItem("j_todo_list", 1, 4, None, 4, target_hand="PAIR")
    state.shop_jokers = [empty, todo, empty]
    choices = (empty, empty, empty, replace(todo, target_hand="FLUSH"))
    frame = replace(frame, pack_choices=choices, pack_choices_remaining=2)
    encoded = frame.encoded_observation()
    assert encoded.values[5268:5275] == (0, HAND_KEYS.index("PAIR") + 1, 0, 0, 0, 0, HAND_KEYS.index("FLUSH") + 1)
    state.shop_jokers[1] = replace(todo, target_hand=None)
    assert frame.encoded_observation().values[5269] == 0
    for bad in (replace(todo, target_hand="FLUSH_FIVE"), replace(empty, target_hand="PAIR")):
        state.shop_jokers[1] = bad
        with pytest.raises(PublicObservationEncodingError, match="offer target"):
            frame.encoded_observation()


def test_env_o_mega_buffoon_choices_append_to_v10_prefix():
    frame = _frame()
    frame.state.phase = "BUFFOON_PACK"
    options = tuple(
        GeneratedShopJokerItem(key, 1, 4, None, 4)
        for key in ("j_joker", "j_jolly", "j_zany", "j_mad")
    )
    two = replace(frame, pack_choices=options[:2], pack_choices_remaining=2)
    four = replace(two, pack_choices=options)

    short = two.encoded_observation()
    full = four.encoded_observation()
    assert full.values[:3357] == short.values[:3357]
    assert short.values[3357:3373] == (0.0,) * 16
    for slot, item in enumerate(options):
        assert _at(full, f"pack.jokers.{slot}.present") == 1.0
        assert _at(full, f"pack.jokers.{slot}.center") == JOKER_CENTER_KEYS.index(item.center_key) + 1


def test_env_o_standard_pack_exposes_five_ordered_cards_in_new_suffix():
    frame = _frame()
    frame.state.phase = "STANDARD_PACK"
    cards = (
        BalatroCard("A", "Spades"), BalatroCard("3", "Clubs"), BalatroCard("J", "Hearts"),
        BalatroCard("7", "Diamonds"),
        BalatroCard("2", "Hearts", enhancement="Glass", edition="Foil", seal="Red"),
    )
    full = replace(frame, pack_choices=cards, pack_choices_remaining=2)
    four = replace(full, pack_choices=cards[:4])
    encoded = full.encoded_observation()
    assert encoded.values[:3373] == four.encoded_observation().values[:3373]
    assert [_at(encoded, f"pack.cards.{slot}.rank") for slot in range(5)] == [13, 2, 10, 6, 1]
    for field in ("suit", "enhancement", "edition", "seal"):
        assert _at(encoded, f"pack.cards.4.{field}") > 0
    assert _at(encoded, "pack.choices_remaining") == 2
    assert _at(encoded, "pack.jokers.0.present") == 0
    with pytest.raises(PublicObservationEncodingError, match="exceeds schema capacity 5"):
        replace(full, pack_choices=(*cards, cards[0])).encoded_observation()
    hidden = replace(cards[0], face_down=True)
    with pytest.raises(PublicObservationEncodingError, match="face-up playing cards"):
        replace(full, pack_choices=(hidden, *cards[1:])).encoded_observation()


def test_env_o_standard_pack_masks_stone_base_identity_without_hiding_modifiers():
    frame = _frame()
    frame.state.phase = "STANDARD_PACK"
    stone = BalatroCard("6", "Spades", enhancement="Stone", edition="Foil", seal="Gold")
    other_stone = replace(stone, rank="A", suit="Hearts")
    visible_card = BalatroCard("J", "Clubs")
    first = replace(frame, pack_choices=(stone, visible_card), pack_choices_remaining=1)
    second = replace(frame, pack_choices=(other_stone, visible_card), pack_choices_remaining=1)

    public_stone = first.pack_choices[0]
    assert (public_stone.rank, public_stone.suit) == ("?", "?")
    assert (stone.rank, stone.suit) == ("6", "Spades")
    assert first.pack_choices[1] == visible_card
    encoded = first.encoded_observation()
    assert encoded == second.encoded_observation()
    for field in ("rank", "suit"):
        assert _at(encoded, f"pack.cards.0.{field}") == 0
    for field in ("present", "enhancement", "edition", "seal"):
        assert _at(encoded, f"pack.cards.0.{field}") > 0
    assert _at(encoded, "pack.cards.0.face_down") == 0


def test_env_o_owned_stone_hides_base_identity_in_every_public_zone():
    frame = _frame()
    stone = BalatroCard(
        "6", "Spades", enhancement="Stone", edition="Foil", seal="Gold",
        live_id=91, original_suit_nominal=0.004,
    )
    frame.state.hand = [stone]
    frame.state.deck = [stone]
    frame.state.owned_deck = [stone]
    frame.state.discard_pile = [stone]

    observation = frame.observation()

    for zone in (observation.hand, observation.deck, observation.owned_deck, observation.discard_pile):
        (public_card,) = zone
        assert (public_card.rank, public_card.suit) == ("?", "?")
        assert public_card.live_id is None and public_card.original_suit_nominal is None
        assert (public_card.enhancement, public_card.edition, public_card.seal) == ("Stone", "Foil", "Gold")
    assert (stone.rank, stone.suit, stone.live_id) == ("6", "Spades", 91)
    encoded = frame.encoded_observation()
    assert _at(encoded, "hand.0.rank") == _at(encoded, "hand.0.suit") == 0
    assert _at(encoded, "hand.0.enhancement") > 0

    ordinary = BalatroCard("K", "Hearts")
    red_stone = replace(stone, rank="K", suit="Hearts", seal="Red")
    frame.state.deck = [stone, ordinary, red_stone]
    public_order = frame.observation().deck
    frame.state.deck = [
        replace(red_stone, rank="2", suit="Clubs"),
        ordinary,
        replace(stone, rank="A", suit="Diamonds"),
    ]
    assert frame.observation().deck == public_order


def test_env_o_facedown_discard_hides_the_stone_enhancement():
    frame = _frame()
    hidden = BalatroCard("6", "Spades", enhancement="Stone", edition="Foil", face_down=True)
    frame.state.discard_pile = [hidden]

    (public_card,) = frame.observation().discard_pile

    assert (public_card.rank, public_card.suit) == ("?", "?")
    assert public_card.face_down and public_card.enhancement is None and public_card.edition is None
    assert hidden.is_stone
    encoded = frame.encoded_observation()
    assert _at(encoded, "discard.0.present") == 1
    assert _at(encoded, "discard.0.enhancement") == 0


def test_env_o_tag_features_preserve_the_legacy_prefix():
    frame = _frame()
    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    legacy_digest = sha256("\n".join(name for name in names[:3337] if not name.startswith("pack.")).encode()).hexdigest()
    assert legacy_digest == "b170f7f6703953f6f20e72143ec0bd849b6549729c63393244c0deb3ab55601c"
    assert names[3337] == "tags.pending_double_count"

    baseline = frame.encoded_observation()
    pending = replace(frame, pending_double_tags=2).encoded_observation()
    assert pending.values[:3337] == baseline.values[:3337]
    assert pending.values[3338:] == baseline.values[3338:]
    assert (baseline.values[3337], pending.values[3337]) == (0.0, 2.0)


@pytest.mark.parametrize("invalid", [-1, True, 1.0])
def test_env_o_rejects_inexact_pending_double_tag_count(invalid):
    with pytest.raises(ValueError, match="nonnegative integer count"):
        replace(_frame(), pending_double_tags=invalid)


def test_env_o_tag_payout_distinguishes_unknown_from_observed_zero():
    frame = _frame()
    frame.state.phase = "BLIND_SELECT"
    unknown = replace(frame, pending_investment_tags=2).encoded_observation()
    zero = replace(frame, pending_investment_tags=2, offered_tag_payout=0).encoded_observation()
    positive = replace(frame, offered_tag_payout=15).encoded_observation()
    assert unknown.values[3338:3341] == (2.0, 0.0, 0.0)
    assert zero.values[3338:3341] == (2.0, 1.0, 0.0)
    assert positive.values[3338:3341] == (0.0, 1.0, 15.0)


@pytest.mark.parametrize(("attribute", "prefix"), [
    ("owned_deck", "owned_deck"), ("discard_pile", "discard"),
])
def test_env_o_v6_accepts_exact_bounded_deck_and_rejects_overflow(attribute, prefix):
    frame = _frame()
    legacy = encode_public_observation(frame)
    assert legacy.values[2480:3320] == (0.0,) * 840

    cards = [BalatroCard("2", "Clubs") for _ in range(81)] + [BalatroCard("A", "Spades")]
    setattr(frame.state, attribute, cards)
    encoded = encode_public_observation(frame)
    assert _at(encoded, f"{prefix}.52.present") == 1.0
    assert _at(encoded, f"{prefix}.81.present") == 1.0
    assert _at(encoded, f"{prefix}.81.rank") == 13.0
    cards.reverse()
    assert encode_public_observation(frame) == encoded

    cards.append(BalatroCard("2", "Clubs"))
    with pytest.raises(PublicObservationEncodingError, match="exceeds schema capacity 82"):
        encode_public_observation(frame)


def test_env_o_v6_encodes_held_spectral_identity_in_existing_slots():
    frame = _frame()
    spectral = create_spectral("Cryptid")
    spectral.center_key = "c_cryptid"
    frame.state.consumables = [spectral]

    encoded = encode_public_observation(frame)

    assert encoded.shape == (6442,)
    assert encoded.schema_version == "balatro-red-white-public-observation-v24"
    assert _at(encoded, "consumables.0.category") == 3.0
    assert _at(encoded, "consumables.0.center") == 35 + VANILLA_SPECTRAL_CENTER_ORDER.index("c_cryptid")


@pytest.mark.parametrize("center", [None, "c_fool", "c_unknown"])
def test_env_o_v5_rejects_spectral_without_exact_center(center):
    frame = _frame()
    spectral = create_spectral("Cryptid")
    spectral.center_key = center
    frame.state.consumables = [spectral]

    with pytest.raises(PublicObservationEncodingError, match=r"consumables\[0\]\.center"):
        encode_public_observation(frame)


@pytest.mark.parametrize(("kind", "center", "category_id", "center_id"), [
    ("Tarot", "c_fool", 1.0, 1.0),
    ("Planet", "c_mercury", 2.0, 23.0),
])
def test_env_o_v5_preserves_legacy_held_center_codes(kind, center, category_id, center_id):
    frame = _frame()
    frame.state.consumables = [GeneratedShopConsumableItem(kind, center, 3, 3)]

    encoded = encode_public_observation(frame)

    assert _at(encoded, "consumables.0.category") == category_id
    assert _at(encoded, "consumables.0.center") == center_id


def test_env_o_v4_encodes_exact_rocket_cashout_state():
    frame = _frame()
    rocket = RocketJoker()
    rocket.dollars = 7
    frame.state.jokers = [rocket]

    encoded = encode_public_observation(frame)

    assert _at(encoded, "jokers.0.dollars.present") == 1.0
    assert _at(encoded, "jokers.0.dollars") == 7.0
    assert _at(encoded, "jokers.0.increase.present") == 1.0
    assert _at(encoded, "jokers.0.increase") == 2.0


def test_env_o_v4_encodes_cloud9_identity():
    frame = _frame()
    cloud9 = Cloud9Joker()
    cloud9.center = "j_cloud_9"
    frame.state.jokers = [cloud9]

    encoded = encode_public_observation(frame)

    assert _at(encoded, "jokers.0.center") == JOKER_CENTER_KEYS.index("j_cloud_9") + 1


def test_env_o_v4_encodes_castle_suit_and_chip_state():
    frame = _frame()
    castle = CastleJoker("Clubs")
    castle.chips = 12
    frame.state.jokers = [castle]

    encoded = encode_public_observation(frame)

    assert _at(encoded, "jokers.0.suit") == 3.0
    assert _at(encoded, "jokers.0.chip_mod") == 3.0
    assert _at(encoded, "jokers.0.chips") == 12.0


def test_env_o_v4_encodes_exact_vampire_growth_state():
    frame = _frame()
    vampire = VampireJoker()
    vampire.x_mult = 1.7
    frame.state.jokers = [vampire]

    encoded = encode_public_observation(frame)

    assert _at(encoded, "jokers.0.x_mult.present") == 1.0
    assert _at(encoded, "jokers.0.x_mult") == 1.7


def test_env_o_v2_separates_all_voucher_identities_from_mechanics_support():
    assert VOUCHER_KEYS == VANILLA_VOUCHER_CENTER_KEYS
    assert len(VOUCHER_KEYS) == 32
    assert "v_blank" in VOUCHER_KEYS
    assert "v_blank" in SHOP_BASE_GENERATION_VOUCHER_KEYS
    assert "v_magic_trick" in SHOP_BASE_GENERATION_VOUCHER_KEYS

    frame = _frame()
    frame.state.phase = "SHOP"
    frame.state.shop_active = True
    frame.state.money = 20
    frame.state.shop_vouchers = [GeneratedShopVoucherItem("v_blank", 10, 10)]
    encoded = encode_public_observation(frame)
    assert _at(encoded, "shop.vouchers.0.center") > 0.0

    run = HeadlessRunState(public=frame.state, seed="UNSUPPORTED-VOUCHER")
    assert ShopTransitionEngine().legal_actions(run) == (
        # A visible Blank cannot supply missing profile usage.
        EnvAction.from_alias("REROLL_SHOP"),
        EnvAction.from_alias("END_SHOP"),
    )


def test_env_o_v3_represents_all_boss_identities_independently_of_support():
    assert BOSS_NAMES == VANILLA_BOSS_NAMES
    assert len(BOSS_NAMES) == 28
    frame = _frame()
    frame.state.blind = Blind(BlindType.BOSS, 600, reward=5)
    frame.state.boss_name = "The Hook"
    assert _at(encode_public_observation(frame), "state.boss_name") > 0.0


def test_env_o_voucher_pool_features_encode_eligibility_not_catalogue_presence():
    frame = _frame()
    frame.state.voucher_generation_pool_observed = True
    frame.state.voucher_generation_pool = [
        {
            "key": key,
            "cost": 10,
            "unlocked": key == "v_overstock_norm",
            "requires": [] if key == "v_overstock_norm" else ["v_overstock_norm"],
            "no_pool_flag": None,
            "yes_pool_flag": None,
            "eligible": key == "v_overstock_norm",
        }
        for key in VANILLA_VOUCHER_CENTER_KEYS
    ]
    encoded = encode_public_observation(frame)
    assert _at(encoded, "pool.voucher.v_overstock_norm") == 1.0
    assert _at(encoded, "pool.voucher.v_overstock_plus") == 0.0
    assert _at(encoded, "pool.voucher.v_blank") == 0.0

    frame.state.voucher_generation_pool[0]["eligible"] = None
    with pytest.raises(PublicObservationEncodingError, match="invalid eligibility"):
        encode_public_observation(frame)


def test_env_o_encoded_output_and_schema_are_immutable():
    encoded = _frame().encoded_observation()
    with pytest.raises(FrozenInstanceError):
        encoded.values = ()
    with pytest.raises(TypeError):
        encoded.values[0] = 99
    with pytest.raises(FrozenInstanceError):
        PUBLIC_OBSERVATION_SCHEMA.version = "changed"


def test_env_o_hidden_identity_draw_order_rng_and_live_ids_do_not_leak():
    first = _frame()
    first.state.hand = [BalatroCard("A", "Spades", live_id=1, face_down=True, forced_selection=True)]
    second = _frame()
    second.state.hand = [BalatroCard("2", "Hearts", live_id=999, face_down=True, forced_selection=True)]
    first.state.jokers[0].live_id = 40
    second.state.jokers[0].live_id = 9000
    first.state.deck = list(reversed(first.state.deck))
    second.state.deck = second.state.deck[7:] + second.state.deck[:7]
    assert encode_public_observation(first) == encode_public_observation(second)
    hidden = encode_public_observation(first)
    assert _at(hidden, "hand.0.rank") == 1.0
    assert _at(hidden, "hand.0.suit") == 1.0
    assert _at(hidden, "hand.0.forced_selection") == 1.0


def test_env_o_owned_deck_order_is_canonical_but_composition_remains_visible():
    first = _frame()
    second = _frame()
    second.state.owned_deck = list(reversed(second.state.owned_deck))
    assert encode_public_observation(first) == encode_public_observation(second)
    second.state.owned_deck[0] = BalatroCard("A", "Spades", enhancement="Bonus")
    assert encode_public_observation(first) != encode_public_observation(second)


def test_env_o_canonical_deck_views_hide_transient_facing_assignment():
    first = _frame()
    second = _frame()
    for frame in (first, second):
        frame.state.owned_deck[0].facing_observed = True
        frame.state.owned_deck[1].facing_observed = True

    first.state.owned_deck[0].face_down = True
    second.state.owned_deck[1].face_down = True
    first.state.deck = first.state.owned_deck.copy()
    second.state.deck = second.state.owned_deck.copy()

    first_public = public_observation_state(first.state)
    second_public = public_observation_state(second.state)

    assert encode_public_observation(first) == encode_public_observation(second)
    assert all(not card.face_down for card in first_public.owned_deck)
    assert all(not card.face_down for card in first_public.deck)
    assert first_public.owned_deck[0].rank == first.state.owned_deck[0].rank
    assert first_public.owned_deck[0] is not first.state.owned_deck[0]
    assert first.state.owned_deck[0].face_down is True
    assert second.state.owned_deck[1].face_down is True


def test_env_o_shop_and_generation_authority_have_stable_values():
    frame = _frame()
    state = frame.state
    state.phase = "SHOP"
    state.shop_active = True
    state.shop_jokers = [GeneratedShopJokerItem("j_joker", 1, 2, None, 2)]
    state.shop_vouchers = [GeneratedShopVoucherItem("v_seed_money", 10, 10)]
    state.vouchers_observed = True
    state.vouchers = ["v_crystal_ball"]
    state.joker_generation_pool_observed = True
    state.joker_generation_pools = {
        "1": [{"key": "j_joker"}], "2": [], "3": [], "4": []
    }
    encoded = encode_public_observation(frame)
    assert _at(encoded, "shop.jokers.0.center") > 0
    assert _at(encoded, "shop.vouchers.0.price") == 10.0
    assert _at(encoded, "vouchers.owned.v_crystal_ball") == 1.0
    assert _at(encoded, "pool.joker.j_joker") == 1.0
    assert _at(encoded, "pool.joker.j_abstract") == 0.0


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda state: setattr(state, "owned_deck", None), "owned_deck authority"),
        (lambda state: state.hand.extend([BalatroCard("A", "Spades")] * 23), "capacity 22"),
        (lambda state: state.jokers.append(object()), "Joker identity"),
        (lambda state: state.vouchers.append("v_unsupported"), "owned Vouchers"),
        (lambda state: setattr(state, "phase", "SECRET_PHASE"), "versioned schema"),
    ],
)
def test_env_o_unsupported_or_missing_authority_fails_closed(mutation, message):
    frame = _frame()
    mutation(frame.state)
    with pytest.raises(PublicObservationEncodingError, match=message):
        encode_public_observation(frame)


def test_env_o_source_state_is_not_mutated_and_face_up_live_id_is_ignored():
    frame = _frame()
    before_id = frame.state.hand[0].live_id
    baseline = encode_public_observation(frame)
    frame.state.hand[0].live_id = 123456
    assert encode_public_observation(frame) == baseline
    assert before_id == 901


@pytest.mark.parametrize("offers", [("c_wraith", "c_soul"), ("c_black_hole", "c_cryptid")])
def test_env_o_v13_exposes_ordered_spectral_offers_and_temporary_hand(offers):
    frame = _frame()
    baseline = encode_public_observation(frame)
    assert baseline.values[3443:3445] == (0.0, 0.0)
    frame.state.phase = "SPECTRAL_PACK"
    frame.state.hand.append(BalatroCard("2", "Hearts", facing_observed=True))
    frame = replace(frame, pack_choices=offers, pack_choices_remaining=1)

    encoded = encode_public_observation(frame)

    assert encoded.values[3443:3445] == tuple(
        float(VANILLA_SPECTRAL_CENTER_ORDER.index(center) + 1) for center in offers
    )
    assert _at(encoded, "hand.0.rank") == 13.0
    assert _at(encoded, "hand.1.rank") == 1.0
    assert _at(encoded, "pack.choices_remaining") == 1.0
    assert _at(encoded, "pack.jokers.0.present") == 0.0
    assert _at(encoded, "pack.cards.0.present") == 0.0


@pytest.mark.parametrize(("offers", "picks"), [
    (("c_soul",), 1),
    (("c_soul", "c_black_hole"), 2),
    (("c_soul", "c_fool"), 1),
    (("c_soul", "c_soul"), 1),
])
def test_env_o_v13_rejects_inexact_normal_spectral_pack(offers, picks):
    frame = _frame()
    frame.state.phase = "SPECTRAL_PACK"
    frame = replace(frame, pack_choices=offers, pack_choices_remaining=picks)
    with pytest.raises(PublicObservationEncodingError, match=r"Spectral Pack|pack.spectrals"):
        encode_public_observation(frame)


def test_env_o_v14_exposes_celestial_offer_order_and_remaining_picks():
    frame = _frame()
    assert frame.encoded_observation().values[3445:3450] == (0.0,) * 5
    frame.state.phase = "PLANET_PACK"
    offers = ("c_venus", "c_saturn", "c_mercury", "c_black_hole", "c_jupiter")
    full = replace(frame, pack_choices=offers, pack_choices_remaining=2)
    partial = replace(full, pack_choices=offers[:1] + offers[2:], pack_choices_remaining=1)
    values = tuple(float((*VANILLA_PLANET_CENTER_ORDER, "c_black_hole").index(key) + 1) for key in offers)

    first = full.encoded_observation()
    second = partial.encoded_observation()

    assert first.values[3445:3450] == values
    assert second.values[3445:3450] == values[:1] + values[2:] + (0.0,)
    assert _at(first, "pack.choices_remaining") == 2.0
    assert _at(second, "pack.choices_remaining") == 1.0
    assert _at(first, "pack.jokers.0.present") == 0.0
    assert _at(first, "pack.spectrals.0.center") == 0.0


@pytest.mark.parametrize(("offers", "picks"), [
    (("c_mercury",) * 4, 2),
    (("c_mercury",) * 4 + ("c_soul",), 2),
    ((), 0),
])
def test_env_o_v14_rejects_invalid_mega_celestial_observation(offers, picks):
    frame = _frame()
    frame.state.phase = "PLANET_PACK"
    frame = replace(frame, pack_choices=offers, pack_choices_remaining=picks)
    with pytest.raises(PublicObservationEncodingError, match=r"Mega Celestial Pack|pack.planets"):
        frame.encoded_observation()


def test_env_o_v15_exposes_arcana_tarot_soul_and_omen_globe_in_pick_order():
    frame = _frame()
    baseline = frame.encoded_observation()
    assert tuple(_at(baseline, f"pack.arcana.{i}.center") for i in range(5)) == (0.0,) * 5
    frame.state.phase = "TAROT_PACK"
    offers = ("c_lovers", "c_ankh", "c_moon", "c_soul", "c_black_hole")
    full = replace(frame, pack_choices=offers, pack_choices_remaining=2)
    partial = replace(full, pack_choices=offers[:1] + offers[2:], pack_choices_remaining=1)
    centers = (*VANILLA_TAROT_CENTER_ORDER, *VANILLA_SPECTRAL_CENTER_ORDER)
    expected = tuple(float(centers.index(key) + 1) for key in offers)

    first = full.encoded_observation()
    second = partial.encoded_observation()

    assert tuple(_at(first, f"pack.arcana.{i}.center") for i in range(5)) == expected
    assert tuple(_at(second, f"pack.arcana.{i}.center") for i in range(5)) == expected[:1] + expected[2:] + (0.0,)
    assert _at(first, "pack.choices_remaining") == 2.0
    assert _at(second, "pack.choices_remaining") == 1.0
    assert _at(first, "pack.planets.0.center") == 0.0
    assert _at(first, "pack.spectrals.0.center") == 0.0


@pytest.mark.parametrize(("offers", "picks"), [
    (("c_lovers",) * 4, 2),
    (("c_lovers",) * 4 + ("c_mercury",), 2),
])
def test_env_o_v15_rejects_invalid_mega_arcana_observation(offers, picks):
    frame = _frame()
    frame.state.phase = "TAROT_PACK"
    frame = replace(frame, pack_choices=offers, pack_choices_remaining=picks)
    with pytest.raises(PublicObservationEncodingError, match=r"Arcana Pack|pack.arcana"):
        frame.encoded_observation()


@pytest.mark.parametrize("count", [3, 5])
def test_env_o_v15_exposes_normal_and_jumbo_arcana_with_one_pick(count):
    frame = _frame()
    frame.state.phase = "TAROT_PACK"
    offers = ("c_lovers", "c_ankh", "c_moon", "c_soul", "c_black_hole")[:count]
    frame = replace(frame, pack_choices=offers, pack_choices_remaining=1)
    centers = (*VANILLA_TAROT_CENTER_ORDER, *VANILLA_SPECTRAL_CENTER_ORDER)

    observation = frame.encoded_observation()
    assert tuple(_at(observation, f"pack.arcana.{i}.center") for i in range(5)) == (
        tuple(float(centers.index(key) + 1) for key in offers) + (0.0,) * (5 - count)
    )
    assert _at(observation, "pack.choices_remaining") == 1.0


def test_v19_preserves_v18_columns_and_exposes_each_added_consumable():
    from hashlib import sha256

    names = PUBLIC_OBSERVATION_SCHEMA.feature_names
    assert sha256("\n".join(names[:3465]).encode()).hexdigest() == (
        "9702445bdf53c7d8c98854a5821db45ecbf201a02dfc18f8788393d53ceaae5f"
    )
    frame = _frame()
    state = frame.state
    state.consumables = [GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3) for _ in range(3)]
    before = encode_public_observation(frame)
    state.consumables.extend(GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3) for _ in range(180))
    encoded = encode_public_observation(frame)
    assert encoded.values[:3465] == before.values[:3465]
    for i in (3, 4, 182):
        assert _at(encoded, f"consumables.{i}.present") == 1
        assert _at(encoded, f"consumables.{i}.center") == _at(before, "consumables.0.center")
        assert _at(encoded, f"consumables.{i}.sell_cost") == 1
    state.consumables.append(GeneratedShopConsumableItem("Tarot", "c_fool", 3, 3))
    with pytest.raises(PublicObservationEncodingError, match="schema capacity 183"):
        encode_public_observation(frame)
