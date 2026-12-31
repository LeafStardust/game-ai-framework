import pytest

from games.balatro.blinds.blind import Blind, BlindType
from games.balatro.env.blind_progression import activate_selected_blind_progression
from games.balatro.env.consumable_use import (
    can_use_planet_exact,
    use_pack_ankh_exact,
    use_pack_aura_exact,
    use_pack_black_hole_exact,
    use_pack_cryptid_exact,
    use_pack_conversion_spectral_exact,
    use_pack_creation_spectral_exact,
    use_pack_immolate_exact,
    use_pack_hex_exact,
    use_pack_ectoplasm_exact,
    use_pack_soul_exact,
    use_pack_seal_spectral_exact,
    use_pack_wraith_exact,
)
from games.balatro.env.deal import deal_supported_round_start
from games.balatro.env.episode_backend import pristine_red_white_reset
from games.balatro.env.joker_order import JokerOrderState
from games.balatro.env.shop_generation_state import suppress_visible_shop_jokers_from_generation_pool
from games.balatro.env.observation_encoding import encode_public_observation
from games.balatro.env.play_transition import apply_supported_ordinary_play
from games.balatro.env.round_zones import (
    draw_retained_spectral_pack_hand,
    return_retained_spectral_pack_hand,
)
from games.balatro.env.select_blind import select_blind_exact
from games.balatro.env.shop_repricing import reprice_exact_generated_shop
from games.balatro.env.spectral_inventory import (
    GeneratedHeldSpectral,
    generate_held_spectral,
    generate_normal_spectral_pack,
)
from games.balatro.env.state import EnvStateFrame, RunStatus, TurnOwner
from games.balatro.env.transition import HeadlessTransitionError
from games.balatro.jokers.dna import DNAJoker
from games.balatro.jokers.flat_mult import FlatMultJoker
from games.balatro.jokers.hologram import HologramJoker
from games.balatro.jokers.seance import SeanceJoker
from games.balatro.jokers.sixth_sense import SixthSenseJoker


def _run():
    run = pristine_red_white_reset(15)
    run.public.phase = "SELECTING_HAND"
    run.public.shop_inflation_observed = True
    run.consumable_usage_observed = True
    return run


def test_env_r2_seance_inventory_discovers_cards_and_suppresses_held_duplicates():
    run = _run()
    assert run.generated_center_discovered("c_incantation") is False

    generate_held_spectral(run)
    generate_held_spectral(run)

    first, second = run.public.consumables
    assert type(first) is type(second) is GeneratedHeldSpectral
    assert (first.center_key, second.center_key) == ("c_cryptid", "c_medium")
    assert "Spectralsea1_resample2" in run.rng.nodes
    for item in (first, second):
        assert item.price == 4
        assert run.generated_center_discovered(item.center_key) is True
        assert item.center_key in run.tag_profile_state.discovered_center_keys
    snapshot = run.rng_snapshot()
    generate_held_spectral(run)
    assert run.public.consumables == [first, second]
    assert run.rng_snapshot() == snapshot

    assert not can_use_planet_exact(run, 0)
    assert not can_use_planet_exact(run, 1)
    frame = EnvStateFrame(run.public, RunStatus.RUNNING, TurnOwner.TACTICAL_POLICY)
    assert encode_public_observation(frame).shape == (5279,)


def test_env_r2_seance_missing_profile_authority_fails_before_draw():
    run = _run()
    del run.generation_discovery["c_incantation"]
    snapshot = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Spectral authority"):
        generate_held_spectral(run)

    assert run.rng_snapshot() == snapshot
    assert run.public.consumables == []


def test_env_r2_held_spectral_reprices_with_canonical_discount():
    run = _run()
    generate_held_spectral(run)
    run.public.phase = "SHOP"
    run.public.shop_active = True
    original = run.public.consumables[0]

    for discount, expected in ((25, 3), (50, 2)):
        result = reprice_exact_generated_shop(run, discount_percent=discount)
        assert result.public.consumables == [GeneratedHeldSpectral(original.center_key, expected)]
        assert run.public.consumables == [original]
        assert result.rng_snapshot() == run.rng_snapshot()


_STRAIGHT_FLUSH_INDICES = (0, 1, 2, 4, 5)


def _seance_play_run(*, mouth_locked=False):
    run = pristine_red_white_reset(9)
    state = run.public
    state.phase = "DRAW_TO_HAND"
    state.shop_inflation_observed = True
    state.blind = Blind(BlindType.SMALL, requirement=99_999)
    state.blind_score = 99_999
    state.hands_remaining = 4
    state.discards_remaining = 3
    if mouth_locked:
        state.blind = Blind(BlindType.BOSS, requirement=99_999)
        state.blind_is_boss = True
        state.boss_name = "The Mouth"
        state.boss_blind_state_observed = True
        state.boss_blind_only_hand = "PAIR"
    joker = SeanceJoker()
    joker.center = "j_seance"
    state.jokers = [joker]
    return deal_supported_round_start(run)


def test_env_r4_seance_play_generates_from_scoring_callback_in_order():
    run = _seance_play_run()
    run.public.jokers.append(SeanceJoker())
    run.public.jokers[1].center = "j_seance"
    before = run.rng_snapshot()
    expected = run.copy()
    generate_held_spectral(expected)
    generate_held_spectral(expected)

    result = apply_supported_ordinary_play(run, _STRAIGHT_FLUSH_INDICES)

    assert result.public.last_played_hand == "STRAIGHT_FLUSH"
    assert result.public.score > 0
    assert len(result.public.consumables) == 2
    assert result.public.consumables == expected.public.consumables
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert run.public.consumables == []
    assert run.rng_snapshot() == before


@pytest.mark.parametrize("boundary", ["high_card", "full", "mouth"])
def test_env_r4_seance_play_consumes_no_spectral_rng_at_inert_boundaries(boundary):
    run = _seance_play_run(mouth_locked=boundary == "mouth")
    if boundary == "full":
        generate_held_spectral(run)
        generate_held_spectral(run)
    indices = (0,) if boundary == "high_card" else _STRAIGHT_FLUSH_INDICES

    result = apply_supported_ordinary_play(run, indices)

    assert result.public.last_played_hand == (
        "HIGH_CARD" if boundary == "high_card" else "STRAIGHT_FLUSH"
    )
    if boundary == "mouth":
        assert result.public.score == 0
    assert result.public.consumables == run.public.consumables
    assert result.rng_snapshot() == run.rng_snapshot()


def _sixth_sense_dealt_run():
    run = pristine_red_white_reset("RUNNER-4")
    run.public.shop_inflation_observed = True
    dealt = select_blind_exact(activate_selected_blind_progression(run))
    joker = SixthSenseJoker()
    joker.center = "j_sixth_sense"
    dealt.public.jokers = [joker]
    assert (dealt.public.hand[3].rank, dealt.public.hand[3].suit) == ("6", "Hearts")
    return dealt


@pytest.mark.parametrize(("full", "with_dna"), [(False, False), (True, False), (False, True)])
def test_env_r2_sixth_sense_scores_then_removes_six_and_respects_spectral_room(full, with_dna):
    run = _sixth_sense_dealt_run()
    if full:
        run.public.consumables = [GeneratedHeldSpectral("c_medium", 4), GeneratedHeldSpectral("c_wraith", 4)]
    if with_dna:
        dna = DNAJoker()
        dna.center = "j_dna"
        run.public.jokers.append(dna)
    before = run.rng_snapshot()

    result = apply_supported_ordinary_play(run, (3,))

    assert result.public.score == 11
    assert result.removed_original_cards == (("6", "Hearts"),)
    assert result.played_pile == result.discard_pile == []
    sixes = [
        card for card in result.require_playing_card_order()
        if (card.rank, card.suit) == ("6", "Hearts")
    ]
    assert len(result.public.owned_deck) == 51 + int(with_dna)
    assert len(sixes) == int(with_dna)
    if with_dna:
        assert any(card is sixes[0] for card in result.public.hand)
        assert result.require_playing_card_order()[-1] is sixes[0]
    if full:
        assert result.public.consumables == run.public.consumables
        assert result.rng_snapshot() == before
    else:
        assert result.public.consumables == [GeneratedHeldSpectral("c_ouija", 4)]
        assert result.generated_center_discovered("c_ouija") is True
        assert set(result.rng.nodes) - set(run.rng.nodes) == {"Spectralsixth1"}
    assert run.removed_original_cards == ()
    assert len(run.public.owned_deck) == 52


@pytest.mark.parametrize(("enhancement", "edition", "seal", "score"), [
    ("Bonus", None, None, 41), ("Mult", None, None, 55),
    (None, "Foil", None, 61), (None, "Holographic", None, 121),
    (None, "Polychrome", None, 16),
    ("Steel", None, None, 16), ("Steel", None, "Red", 38),
    ("Wild", None, None, 11),
])
def test_env_r2_dna_copies_modified_six_before_sixth_sense_removes_source(
    enhancement, edition, seal, score,
):
    run = _sixth_sense_dealt_run()
    source = run.public.hand[3]
    source.enhancement = enhancement
    source.edition = edition
    source.seal = seal
    dna = DNAJoker()
    dna.center = "j_dna"
    run.public.jokers.append(dna)

    result = apply_supported_ordinary_play(run, (3,))

    assert result.public.score == score
    assert result.removed_original_cards == (("6", "Hearts"),)
    copied = result.require_playing_card_order()[-1]
    assert (copied.rank, copied.suit, copied.enhancement) == ("6", "Hearts", enhancement)
    assert copied.edition == edition
    assert copied.seal == seal
    assert any(card is copied for card in result.public.hand)
    assert result.public.consumables == [GeneratedHeldSpectral("c_ouija", 4)]


def test_env_r2_sixth_sense_leaves_multicard_or_later_six_in_discard():
    run = _sixth_sense_dealt_run()
    multicard = apply_supported_ordinary_play(run, (0, 3))
    later = apply_supported_ordinary_play(run, (0,))
    six_index = next(
        i for i, card in enumerate(later.public.hand)
        if (card.rank, card.suit) == ("6", "Hearts")
    )
    later = apply_supported_ordinary_play(later, (six_index,))

    for result in (multicard, later):
        assert result.removed_original_cards == ()
        assert result.public.consumables == []
        assert result.rng_snapshot() == run.rng_snapshot()
        assert any((card.rank, card.suit) == ("6", "Hearts") for card in result.discard_pile)


def test_env_r2_discounted_spectral_restore_preserves_duplicate_reroll_and_price():
    from games.balatro.env.transition import HeadlessRunState

    run = _run()
    run.public.vouchers = ["v_clearance_sale"]
    run.public.shop_discount_percent = 25
    generate_held_spectral(run, key_append="sixth")
    assert run.public.consumables == [GeneratedHeldSpectral("c_medium", 3)]
    payload = run.serialize()
    resumed = HeadlessRunState.restore(payload)
    for source in (run, resumed):
        generate_held_spectral(source, key_append="sixth")
    assert resumed.serialize() == run.serialize()
    assert resumed.public.consumables[-1] == GeneratedHeldSpectral("c_wraith", 3)
    assert "Spectralsixth1_resample2" in resumed.rng.nodes
    assert HeadlessRunState.restore(resumed.serialize()).public.consumables == resumed.public.consumables

    payload["public"]["shop_discount_percent"] = 0
    with pytest.raises(HeadlessTransitionError, match="price inputs"):
        HeadlessRunState.restore(payload)


def test_env_r2_sixth_sense_spectral_domain_retries_held_center_independently():
    run = _run()

    generate_held_spectral(run, key_append="sixth")
    generate_held_spectral(run, key_append="sixth")

    assert [card.center_key for card in run.public.consumables] == ["c_medium", "c_wraith"]
    assert {key for key in run.rng.nodes if key.startswith("Spectral")} == {
        "Spectralsixth1", "Spectralsixth1_resample2",
    }


@pytest.mark.parametrize(
    ("seed", "centers", "rare_node", "resampled"),
    [
        ("ETH-1", ("c_cryptid", "c_immolate"), "0x1.b97cb00e93b58p-2", True),
        ("ETH-3", ("c_wraith", "c_black_hole"), "0x1.de9ae300cc857p-2", False),
        ("ETH-55", ("c_sigil", "c_soul"), "0x1.04a19d9c70f33p-1", False),
    ],
)
def test_normal_spectral_pack_generated_offers(seed, centers, rare_node, resampled):
    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    before = run.rng_snapshot()

    result = generate_normal_spectral_pack(run)

    assert result.centers == centers
    assert result.run.rng.nodes["soul_Spectral2"].hex() == rare_node
    assert ("Spectralspe2_resample2" in result.run.rng.nodes) is resampled
    assert run.rng_snapshot() == before
    assert result.run.public.consumables == run.public.consumables == []


def test_normal_spectral_pack_requires_authoritative_pool_before_drawing():
    run = _run()
    del run.generation_discovery["c_incantation"]
    before = run.rng_snapshot()

    with pytest.raises(HeadlessTransitionError, match="Spectral authority"):
        generate_normal_spectral_pack(run)

    assert run.rng_snapshot() == before


def _black_hole_pack():
    run = pristine_red_white_reset("ETH-3")
    run.public.ante = 2
    generated = generate_normal_spectral_pack(run)
    run = generated.run
    run.public.phase = "SPECTRAL_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices.extend(generated.centers)
    run.pack_choices_remaining = 1
    return run


def test_pack_black_hole_levels_all_hands_and_records_only_spectral_use():
    run = _black_hole_pack()
    run.public.last_tarot_planet = "c_fool"
    run.public.consumables = [GeneratedHeldSpectral("c_cryptid", 4)]
    run.public.hand_levels["PAIR"] = 6
    run.consumable_usage_counts = {"c_fool": 2, "c_black_hole": 1}
    run.consumable_usage_totals = {"tarot": 2, "planet": 0, "spectral": 1, "tarot_planet": 2, "all": 3}
    rng = run.rng_snapshot()

    result = use_pack_black_hole_exact(run, 1)

    assert len(run.public.hand_levels) == 12
    assert result.public.hand_levels == {hand: level + 1 for hand, level in run.public.hand_levels.items()}
    assert run.public.hand_levels["PAIR"] == 6
    assert result.public.consumables == run.public.consumables
    assert result.public.last_tarot_planet == "c_fool"
    assert result.consumable_usage_counts == {"c_fool": 2, "c_black_hole": 2}
    assert run.consumable_usage_counts["c_black_hole"] == 1
    assert result.consumable_usage_totals == {"tarot": 2, "planet": 0, "spectral": 2, "tarot_planet": 2, "all": 4}
    assert result.generated_center_discovered("c_black_hole") is True
    assert "c_black_hole" in result.tag_profile_state.discovered_center_keys
    assert run.generated_center_discovered("c_black_hole") is False
    assert result.rng_snapshot() == rng
    assert result.pack_choices == run.pack_choices


def test_pack_black_hole_requires_selected_offer_and_exact_history_and_levels():
    run = _black_hole_pack()
    with pytest.raises(HeadlessTransitionError, match="exact Ethereal pack offer"):
        use_pack_black_hole_exact(run, 0)

    run.consumable_usage_observed = False
    with pytest.raises(HeadlessTransitionError, match="authoritative usage and discovery"):
        use_pack_black_hole_exact(run, 1)

    run.consumable_usage_observed = True
    run.public.hand_levels.pop("FLUSH_FIVE")
    with pytest.raises(HeadlessTransitionError, match="exact levels for every poker hand"):
        use_pack_black_hole_exact(run, 1)


def _generated_pack(seed):
    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    generated = generate_normal_spectral_pack(run)
    run = generated.run
    run.public.phase = "SPECTRAL_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices.extend(generated.centers)
    run.pack_choices_remaining = 1
    return run


@pytest.mark.parametrize("money", [-7, 19])
def test_pack_wraith_uses_forced_rare_draw_and_preserves_held_inventory(money):
    run = _generated_pack(3)
    assert run.pack_choices == ["c_hex", "c_wraith"]
    run.public.money = money
    run.public.last_tarot_planet = "c_hermit"
    run.public.consumables = [GeneratedHeldSpectral("c_cryptid", 4)]
    before = run.rng_snapshot()

    result = use_pack_wraith_exact(run, 1)

    assert [joker.center for joker in result.public.jokers] == ["j_campfire"]
    assert result.public.money == 0
    assert result.public.consumables == run.public.consumables
    assert result.public.last_tarot_planet == "c_hermit"
    assert result.consumable_usage_counts == {"c_wraith": 1}
    assert result.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert result.generated_center_discovered("c_wraith") is True
    assert set(result.rng.nodes) - set(run.rng.nodes) == {
        "Joker3wra2", "Joker3wra2_resample2", "ediwra2",
    }
    assert run.public.money == money and not run.public.jokers
    assert run.rng_snapshot() == before


def test_pack_wraith_admits_obelisk_without_mutating_source():
    run = _generated_pack("ETH-3")
    before = run.rng_snapshot()
    result = use_pack_wraith_exact(run, 0)
    assert [joker.center for joker in result.public.jokers] == ["j_obelisk"]
    assert result.public.money == 0
    assert result.generated_center_discovered("j_obelisk")
    assert not run.public.jokers and run.rng_snapshot() == before


def test_pack_wraith_guards_selection_and_capacity_then_acquires_vagabond_or_negative_ancient():
    run = _generated_pack(3)
    with pytest.raises(HeadlessTransitionError, match="exact Ethereal pack offer"):
        use_pack_wraith_exact(run, 0)
    run.public.joker_slots = 0
    with pytest.raises(HeadlessTransitionError, match="vacant Joker slot"):
        use_pack_wraith_exact(run, 1)

    offer = _generated_pack("ETH-40")
    result = use_pack_wraith_exact(offer, 0)
    assert [joker.center for joker in result.public.jokers] == ["j_vagabond"]
    assert result.public.money == 0 and result.generated_center_discovered("j_vagabond")
    assert not offer.public.jokers

    offer = _generated_pack("ETH-478")
    before = offer.rng_snapshot()
    result = use_pack_wraith_exact(offer, 0)
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.suit) == ("j_ancient", "Negative", result.ancient_suit)
    assert (result.public.money, result.public.joker_slots) == (0, 6)
    assert not offer.public.jokers and offer.rng_snapshot() == before


@pytest.mark.parametrize("center,base_cost,seeds", [
    ("j_dna", 8, (1007, 4120, 98, 35756)),
    ("j_vagabond", 8, (600, 778, 15181, 6474)),
    ("j_baron", 8, (485, 1112, 14815, 2466)),
    ("j_obelisk", 8, (3459, 1277, 10188, 32106)),
    ("j_baseball", 8, (807, 186, 15825, 9578)),
    ("j_ancient", 8, (410, 3400, 134, 18073)),
    ("j_campfire", 9, (540, 299, 2069, 5385)),
    ("j_blueprint", 10, (867, 5667, 15580, 10813)),
    ("j_wee", 8, (226, 586, 3774, 10554)),
    ("j_hit_the_road", 8, (2034, 2786, 3615, 422)),
    ("j_duo", 8, (375, 840, 19635, 18978)),
    ("j_trio", 8, (143, 973, 13789, 7404)),
    ("j_family", 8, (3464, 154, 3089, 3310)),
    ("j_order", 8, (1093, 4846, 2513, 11685)),
    ("j_tribe", 8, (102, 4583, 31420, 1706)),
    ("j_stuntman", 7, (785, 212, 12933, 1523)),
    ("j_invisible", 8, (4, 754, 7665, 7804)),
    ("j_brainstorm", 10, (1209, 8217, 2723, 6433)),
    ("j_drivers_license", 7, (263, 6726, 18885, 7355)),
    ("j_burnt", 8, (550, 2215, 1557, 9870)),
])
@pytest.mark.parametrize("index,edition,surcharge", [
    (0, "Foil", 2), (1, "Holographic", 3), (2, "Polychrome", 5), (3, "Negative", 5),
])
def test_pack_wraith_rare_edition_acquisition_and_removal(center, base_cost, seeds, index, edition, surcharge):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact
    from games.balatro.env.joker_sale import sell_joker_exact
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.shop_generation_state import eligible_joker_keys_from_state
    from games.balatro.env.transition import HeadlessRunState

    run = _targeted_spectral_pack("c_hex", seeds[index])
    run.public.shop_inflation_observed = True
    if center not in eligible_joker_keys_from_state(run, 3):
        run.public.joker_generation_pools["3"].append({
            "key": center, "rarity": 3, "cost": base_cost, "unlocked": True,
            "no_pool_flag": None, "yes_pool_flag": None,
        })
    engine = PackTransitionEngine()
    choose = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    result = HeadlessRunState.restore(engine.step(run, choose).serialize())
    joker, = result.public.jokers
    price = base_cost + surcharge
    assert (joker.center, joker.edition, joker.cost, joker.sell_cost) == (center, edition, price, price // 2)
    assert result.public.money == 0 and result.public.joker_slots == 5 + (edition == "Negative")
    assert not result.pack_choices and result.consumable_usage_counts == {"c_wraith": 1}
    assert result.generated_center_discovered(center)
    assert center not in eligible_joker_keys_from_state(result, 3)
    assert result.public.hand_size == (6 if center == "j_stuntman" else 8)
    if center == "j_stuntman":
        with pytest.raises(HeadlessTransitionError, match="inverse lifecycle"):
            destroy_inventory_only_joker_exact(result, 0)
    else:
        removed = destroy_inventory_only_joker_exact(result, 0)
        assert not removed.public.jokers and removed.public.joker_slots == 5
        assert removed.public.money == 0 and center in eligible_joker_keys_from_state(removed, 3)
    result.public.phase = "SHOP"
    result.public.shop_active = True
    sold = HeadlessRunState.restore(sell_joker_exact(result, 0).serialize())
    assert not sold.public.jokers and sold.public.joker_slots == 5
    assert sold.public.money == price // 2 and sold.public.hand_size == 8
    assert center in eligible_joker_keys_from_state(sold, 3)


def test_pack_soul_acquires_triboulet_from_seeded_legendary_pool():
    run = _generated_pack("ETH-1144")
    assert run.pack_choices == ["c_soul", "c_grim"]
    run.public.money = 17
    run.public.last_tarot_planet = "c_fool"
    run.public.consumables = [GeneratedHeldSpectral("c_cryptid", 4)]
    before = run.rng_snapshot()
    assert [record["key"] for record in run.public.joker_generation_pools["4"]] == [
        "j_caino", "j_triboulet", "j_yorick", "j_chicot", "j_perkeo",
    ]

    result = use_pack_soul_exact(run, 0)

    joker, = result.public.jokers
    assert (joker.center, joker.rarity, joker.edition, joker.base_cost) == ("j_triboulet", 4, None, 20)
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"rarity2sou", "Joker4", "edisou2"}
    assert "j_triboulet" not in {r["key"] for r in result.public.joker_generation_pools["4"]}
    assert result.generated_center_discovered("j_triboulet") is True
    assert result.generated_center_discovered("c_soul") is True
    assert result.consumable_usage_counts == {"c_soul": 1}
    assert result.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert result.public.last_tarot_planet == "c_fool"
    assert result.public.money == 17
    assert result.public.consumables == run.public.consumables
    assert run.rng_snapshot() == before and not run.public.jokers


def test_pack_soul_rejects_full_slots():
    run = _generated_pack("ETH-1144")
    run.public.joker_slots = 0
    with pytest.raises(HeadlessTransitionError, match="vacant Joker slot"):
        use_pack_soul_exact(run, 0)


def test_ethereal_soul_acquires_perkeo_without_mutating_offer():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine, open_pending_tag_pack_exact
    from games.balatro.env.shop_joker_generation import generate_ordinary_shop_joker_descriptor

    run = pristine_red_white_reset("ETH-55")
    run.public.ante = 2
    run.public.shop_inflation_observed = True
    run.draw_pile = list(run.require_playing_card_order())
    run.tags.append("tag_ethereal")
    offer = open_pending_tag_pack_exact(run)
    assert offer.pack_choices == ["c_sigil", "c_soul"]
    before = offer.serialize()
    draw = generate_ordinary_shop_joker_descriptor(offer, key_append="sou", forced_rarity=4)
    assert (draw.center_key, draw.edition) == ("j_perkeo", None)

    engine = PackTransitionEngine()
    sigil = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 0})
    soul = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})
    assert engine.legal_actions(offer) == (sigil, soul, EnvAction.from_alias("SKIP_PACK"))
    result = engine.step(offer, soul)
    joker, = result.public.jokers
    assert (joker.center, joker.cost, joker.sell_cost) == ("j_perkeo", 20, 10)
    assert result.generated_center_discovered("j_perkeo")
    assert result.consumable_usage_counts["c_soul"] == 1
    assert type(result).restore(result.serialize()).serialize() == result.serialize()
    assert offer.serialize() == before


def _targeted_spectral_pack(center, seed=15, *, hand_size=8):
    run = pristine_red_white_reset(seed)
    run.public.ante = 2
    run.public.hand_size = hand_size
    run.draw_pile = list(run.require_playing_card_order())
    run = draw_retained_spectral_pack_hand(run)
    run.public.phase = "SPECTRAL_PACK"
    run.pack_return_phase = "BLIND_SELECT"
    run.pack_choices = ["c_wraith", center]
    run.pack_choices_remaining = 1
    return run


@pytest.mark.parametrize(("center", "seal", "original"), [
    ("c_talisman", "Gold", None),
    ("c_deja_vu", "Red", "Gold"),
    ("c_trance", "Blue", "Purple"),
    ("c_medium", "Purple", "Red"),
])
def test_pack_seal_spectral_updates_one_owned_card_and_survives_hand_return(center, seal, original):
    run = _targeted_spectral_pack(center)
    run.public.hand[1].seal = original
    run.public.last_tarot_planet = "c_fool"
    run.public.consumables = [GeneratedHeldSpectral("c_cryptid", 4)]
    rng = run.rng_snapshot()

    used = use_pack_seal_spectral_exact(run, 1, 1)

    card = used.public.hand[1]
    assert card.seal == seal
    assert all(other.seal is None for index, other in enumerate(used.public.hand) if index != 1)
    creation_index = next(i for i, owned in enumerate(used.require_playing_card_order()) if owned is card)
    assert any(owned is card for owned in used.public.owned_deck)
    assert run.public.hand[1].seal == original
    assert used.public.consumables == run.public.consumables
    assert used.public.last_tarot_planet == "c_fool"
    assert used.consumable_usage_counts == {center: 1}
    assert used.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert used.generated_center_discovered(center) is True
    assert used.rng_snapshot() == rng

    closed = return_retained_spectral_pack_hand(used)
    returned = closed.require_playing_card_order()[creation_index]
    assert returned.seal == seal
    assert any(card is returned for card in closed.draw_pile)
    assert any(card is returned for card in closed.public.deck)


@pytest.mark.parametrize("target", [None, True, -1, 8, (0, 1)])
def test_pack_seal_spectral_requires_one_valid_index(target):
    run = _targeted_spectral_pack("c_medium")
    with pytest.raises(HeadlessTransitionError, match="one visible hand target"):
        use_pack_seal_spectral_exact(run, 1, target)


def test_pack_seal_spectral_rejects_hidden_target_and_stale_zones():
    run = _targeted_spectral_pack("c_medium")
    run.public.hand[0].face_down = True
    with pytest.raises(HeadlessTransitionError, match="one visible hand target"):
        use_pack_seal_spectral_exact(run, 1, 0)

    run.public.hand.pop()
    with pytest.raises(HeadlessTransitionError, match="must partition the owned cards"):
        use_pack_seal_spectral_exact(run, 1, 1)


@pytest.mark.parametrize(("seed", "edition"), [(1, "Foil"), (2, "Holographic"), (359, "Polychrome")])
def test_pack_aura_applies_seeded_edition_to_one_owned_card(seed, edition):
    run = _targeted_spectral_pack("c_aura", seed)
    run.public.hand[1].seal = "Blue"
    run.public.joker_generation_edition_rate = 4
    run.public.last_tarot_planet = "c_fool"
    before = run.rng_snapshot()

    result = use_pack_aura_exact(run, 1, 1)

    target = result.public.hand[1]
    assert (target.edition, target.seal) == (edition, "Blue")
    assert any(owned is target for owned in result.public.owned_deck)
    assert any(owned is target for owned in result.require_playing_card_order())
    assert all(card.edition is None for i, card in enumerate(result.public.hand) if i != 1)
    assert result.consumable_usage_counts == {"c_aura": 1}
    assert result.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert result.public.last_tarot_planet == "c_fool"
    assert result.generated_center_discovered("c_aura") is True
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"aura"}
    assert run.public.hand[1].edition is None and run.rng_snapshot() == before

    returned = return_retained_spectral_pack_hand(result)
    assert [(card.edition, card.seal) for card in returned.draw_pile if card.edition] == [(edition, "Blue")]


def test_pack_aura_rejects_edited_or_hidden_targets_without_rng():
    run = _targeted_spectral_pack("c_aura")
    run.public.hand[0].edition = "Foil"
    run.public.hand[1].face_down = True
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="without an edition"):
        use_pack_aura_exact(run, 1, 0)
    with pytest.raises(HeadlessTransitionError, match="one visible hand target"):
        use_pack_aura_exact(run, 1, 1)
    assert run.rng_snapshot() == before and not run.consumable_usage_counts


@pytest.mark.parametrize("enhancement", ["Gold", "Stone"])
def test_pack_cryptid_appends_two_owned_copies_and_returns_them_to_deck(enhancement):
    run = _targeted_spectral_pack("c_cryptid")
    source = run.public.hand[1]
    source.enhancement, source.edition, source.seal = enhancement, "Foil", "Red"
    source.played_this_ante = True
    before = run.rng_snapshot()

    used = use_pack_cryptid_exact(run, 1, 1)

    original = used.public.hand[1]
    first, second = used.public.hand[-2:]
    assert len(used.public.hand) == len(run.public.hand) + 2
    assert first == second == original
    assert len({id(original), id(first), id(second)}) == 3
    assert used.require_playing_card_order()[-2] is first
    assert used.require_playing_card_order()[-1] is second
    assert used.public.owned_deck[-2] is first
    assert used.public.owned_deck[-1] is second
    assert len(run.public.owned_deck) == 52
    assert used.consumable_usage_counts == {"c_cryptid": 1}
    assert used.consumable_usage_totals == {"spectral": 1, "all": 1}
    assert used.rng_snapshot() == before and run.rng_snapshot() == before

    closed = return_retained_spectral_pack_hand(used)
    creation = closed.require_playing_card_order()
    assert closed.draw_pile[0] is creation[-1]
    assert closed.draw_pile[1] is creation[-2]
    assert len(closed.public.deck) == 54
    assert not closed.public.hand


def test_pack_cryptid_keeps_unsupported_sources_and_callbacks_closed():
    run = _targeted_spectral_pack("c_cryptid")
    run.public.hand[0].permanent_bonus = 1
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="source card modifiers or history"):
        use_pack_cryptid_exact(run, 1, 0)
    run.public.jokers.append(HologramJoker())
    with pytest.raises(HeadlessTransitionError, match="acquisition callbacks"):
        use_pack_cryptid_exact(run, 1, 1)
    assert run.rng_snapshot() == before and len(run.public.owned_deck) == 52


def test_pack_immolate_destroys_seeded_cards_rewards_cash_and_retains_deal_order():
    run = _targeted_spectral_pack("c_immolate")
    before = run.rng_snapshot()

    used = use_pack_immolate_exact(run, 1)

    assert [card.rank for card in used.public.hand] == ["A", "J", "7"]
    assert used.public.money == run.public.money + 20
    assert len(used.public.owned_deck) == 47
    assert len(run.public.owned_deck) == 52
    assert used.rng.nodes["immolate"].hex() == "0x1.3600c6fe61953p-1"
    assert run.rng_snapshot() == before
    assert used.consumable_usage_counts == {"c_immolate": 1}
    assert used.consumable_usage_totals == {"spectral": 1, "all": 1}

    returned = return_retained_spectral_pack_hand(used)
    returned.public.phase = "DRAW_TO_HAND"
    returned.draw_pile.clear()
    dealt = deal_supported_round_start(returned)
    assert len(dealt.public.hand) == 8
    assert len(dealt.draw_pile) == 39
    assert all(card.original_suit_nominal is not None for card in dealt.public.owned_deck)


def test_pack_immolate_removes_stone_permanently_without_changing_the_draw():
    run = _targeted_spectral_pack("c_immolate")
    baseline = use_pack_immolate_exact(run, 1)
    baseline_ids = {(card.rank, card.suit) for card in baseline.require_playing_card_order()}
    stone = next(card for card in run.public.hand if (card.rank, card.suit) not in baseline_ids)
    stone.enhancement = "Stone"
    identity = (stone.rank, stone.suit)

    used = use_pack_immolate_exact(run, 1)
    returned = return_retained_spectral_pack_hand(used)

    assert used.public.money == baseline.public.money
    assert used.rng_snapshot() == baseline.rng_snapshot()
    assert any(card is stone for card in run.public.owned_deck)
    for zone in (returned.public.owned_deck, returned.require_playing_card_order(), returned.draw_pile):
        assert len(zone) == 47
        assert all((card.rank, card.suit) != identity for card in zone)


def _held_spectral_pack(seed, arcana=False):
    run = _targeted_spectral_pack("c_grim", seed)
    run.public.shop_inflation_observed = True
    if arcana:
        run.public.phase = "TAROT_PACK"
        run.pack_choices = ["c_lovers", "c_devil", "c_tower", "c_sun"]
    generate_held_spectral(run)
    return run


@pytest.mark.parametrize("arcana", [False, True])
@pytest.mark.parametrize("seed,center,old,seal", [
    (14, "c_talisman", "Red", "Gold"),
    (56, "c_deja_vu", "Gold", "Red"),
    (21, "c_trance", "Purple", "Blue"),
    (68, "c_medium", "Blue", "Purple"),
])
def test_held_seal_replaces_one_visible_card_and_preserves_pack(seed, center, old, seal, arcana):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    run = _held_spectral_pack(seed, arcana)
    assert run.public.consumables == [GeneratedHeldSpectral(center, 4)]
    run.public.last_tarot_planet = "c_fool"
    target = run.public.hand[1]
    assert (target.rank, target.suit) == ("K", "Spades")
    target.seal = old
    target.enhancement = "Glass"
    target.edition = "Foil"
    run = HeadlessRunState.restore(run.serialize())
    engine = PackTransitionEngine()
    choices = [a for a in engine.legal_actions(run) if a.alias == "USE_CONSUMABLE"]
    assert choices == [
        EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": i})
        for i in range(8)
    ]
    before = run.serialize()
    used = HeadlessRunState.restore(engine.step(run, choices[1]).serialize())
    assert run.serialize() == before
    assert used.public.phase == run.public.phase
    assert used.pack_choices == run.pack_choices and used.pack_choices_remaining == 1
    assert used.rng_snapshot() == run.rng_snapshot()
    assert not used.public.consumables
    assert used.consumable_usage_counts == {center: 1}
    assert used.consumable_usage_totals["spectral"] == used.consumable_usage_totals["all"] == 1
    assert used.public.last_tarot_planet == "c_fool"
    assert [c.seal for c in used.public.hand] == [None, seal] + [None] * 6
    assert choices[1] not in engine.legal_actions(used)
    closed = HeadlessRunState.restore(engine.step(used, EnvAction.from_alias("SKIP_PACK")).serialize())
    king, = [c for c in closed.require_playing_card_order() if c.seal is not None]
    assert (king.rank, king.suit, king.seal, king.enhancement, king.edition) == ("K", "Spades", seal, "Glass", "Foil")


@pytest.mark.parametrize("bad", ["hidden", "unobserved", "price", "duplicate", "capacity", "usage", "discovery"])
def test_held_seal_rejects_invalid_targets_and_inventory_without_rng(bad):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine

    run = _held_spectral_pack(14)
    state = run.public
    if bad == "hidden":
        state.hand[1].face_down = True
    elif bad == "unobserved":
        state.hand[1].facing_observed = False
    elif bad == "price":
        state.consumables[0] = GeneratedHeldSpectral("c_talisman", 3)
    elif bad == "duplicate":
        state.consumables.append(state.consumables[0])
    elif bad == "capacity":
        state.consumable_slots = 0
    elif bad == "usage":
        run.consumable_usage_observed = False
    else:
        run.generation_discovery["c_talisman"] = False
    before = run.rng_snapshot()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 1})
    engine = PackTransitionEngine()
    assert action not in engine.legal_actions(run)
    with pytest.raises(HeadlessTransitionError, match="illegal pack transition"):
        engine.step(run, action)
    assert run.rng_snapshot() == before and state.consumables and state.hand[1].seal is None


@pytest.mark.parametrize("arcana", [False, True])
@pytest.mark.parametrize("seed,edition", [(0, "Holographic"), (48, "Foil"), (78, "Polychrome")])
def test_held_pack_aura_draws_only_on_commit_and_survives_pack_exit(seed, edition, arcana, monkeypatch):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    run = _held_spectral_pack(seed, arcana)
    assert run.public.consumables[0].center_key == "c_aura"
    run.public.hand[0].edition = "Foil"
    run.public.hand[1].seal = "Blue"
    run.public.hand[1].enhancement = "Glass"
    run.public.last_tarot_planet = "c_fool"
    before = run.serialize()
    expected = run.copy()
    expected.rng.random("aura")
    draws = []
    original = type(run.rng).random

    def record(rng, key, *args, **kwargs):
        if key == "aura":
            draws.append(key)
        return original(rng, key, *args, **kwargs)

    monkeypatch.setattr(type(run.rng), "random", record)
    engine = PackTransitionEngine()
    actions = [a for a in engine.legal_actions(run) if a.alias == "USE_CONSUMABLE"]
    assert actions == [
        EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": i})
        for i in range(1, 8)
    ]
    assert not draws
    result = HeadlessRunState.restore(engine.step(run, actions[0]).serialize())
    assert draws == ["aura"]
    assert result.rng_snapshot() == expected.rng_snapshot() and run.serialize() == before
    assert result.pack_choices == run.pack_choices and result.pack_choices_remaining == 1
    assert not result.public.consumables and result.consumable_usage_counts == {"c_aura": 1}
    assert result.public.last_tarot_planet == "c_fool"
    closed = HeadlessRunState.restore(engine.step(result, EnvAction.from_alias("SKIP_PACK")).serialize())
    king, = [card for card in closed.require_playing_card_order() if card.seal == "Blue"]
    assert (king.rank, king.enhancement, king.edition) == ("K", "Glass", edition)


@pytest.mark.parametrize("arcana", [False, True])
def test_held_cryptid_preserves_picks_and_returns_two_copies(arcana):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    run = _held_spectral_pack(4, arcana)
    assert run.public.consumables[0].center_key == "c_cryptid"
    card = run.public.hand[1]
    card.enhancement, card.edition, card.seal = "Glass", "Foil", "Red"
    engine = PackTransitionEngine()
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 1})
    assert use in engine.legal_actions(run)
    result = HeadlessRunState.restore(engine.step(run, use).serialize())
    assert not result.public.consumables and result.rng_snapshot() == run.rng_snapshot()
    assert result.pack_choices == run.pack_choices and result.pack_choices_remaining == 1
    assert result.public.hand[-1] == result.public.hand[-2] == card
    closed = HeadlessRunState.restore(engine.step(result, EnvAction.from_alias("SKIP_PACK")).serialize())
    assert len({id(c) for c in closed.require_playing_card_order()}) == 54
    assert len(closed.draw_pile) == 54 and len(run.public.owned_deck) == 52


@pytest.mark.parametrize("arcana", [False, True])
@pytest.mark.parametrize("seed,key,count", [
    (1, "c_familiar", 3), (2, "c_grim", 2), (8, "c_incantation", 4), (28, "c_immolate", 0),
])
def test_spending_held_destruction_in_a_pack_matches_the_offer_without_taking_a_pick(seed, key, count, arcana):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    run = _held_spectral_pack(seed, arcana)
    assert run.public.consumables[0].center_key == key
    if arcana:
        run.public.vouchers = ["v_omen_globe"]
    else:
        run.pack_choices = ["c_wraith", "c_aura"]
    control = run.copy()
    control.public.consumables.clear()
    control.pack_choices[0] = key
    use_offer = use_pack_creation_spectral_exact if count else use_pack_immolate_exact
    expected = use_offer(control, 0)
    engine = PackTransitionEngine()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    assert action in engine.legal_actions(run)
    result = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert result.pack_choices == run.pack_choices and result.pack_choices_remaining == 1
    assert not result.public.consumables and result.consumable_usage_counts == {key: 1}
    assert result.rng_snapshot() == expected.rng_snapshot()
    assert result.removed_original_cards == expected.removed_original_cards
    assert result.public.hand == expected.public.hand and result.public.money == expected.public.money
    closed = HeadlessRunState.restore(engine.step(result, EnvAction.from_alias("SKIP_PACK")).serialize())
    assert len(closed.draw_pile) == (51 + count if count else 47)


@pytest.mark.parametrize("arcana", [False, True])
@pytest.mark.parametrize("seed,key,field,value,capacity", [
    (12, "c_sigil", "suit", "Hearts", 8),
    (10, "c_ouija", "rank", "3", 7),
])
def test_held_pack_conversion_survives_pack_return_and_next_deal(seed, key, field, value, capacity, arcana):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    run = _held_spectral_pack(seed, arcana)
    assert run.public.consumables[0].center_key == key
    run.public.hand[1].enhancement = "Stone"
    engine = PackTransitionEngine()
    use = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0})
    expected = run.copy()
    expected.rng.random(key[2:])
    used = HeadlessRunState.restore(engine.step(run, use).serialize())
    assert used.rng_snapshot() == expected.rng_snapshot()
    assert not used.public.consumables and used.pack_choices == run.pack_choices
    assert used.pack_choices_remaining == 1 and used.public.hand[1].is_stone
    assert all(getattr(c, field) == value for c in used.public.hand)
    closed = HeadlessRunState.restore(engine.step(used, EnvAction.from_alias("SKIP_PACK")).serialize())
    closed.public.phase = "DRAW_TO_HAND"
    closed.draw_pile.clear()
    dealt = deal_supported_round_start(closed)
    assert len(dealt.public.hand) == capacity
    assert dealt.original_card_changes == used.original_card_changes


def test_ouija_stacks_with_previous_conversions_and_keeps_original_removal_history():
    from games.balatro.env.transition import HeadlessRunState
    from games.balatro.env.voucher_capabilities import expected_red_deck_tactical_hand_size

    run = use_pack_creation_spectral_exact(_targeted_spectral_pack("c_grim", 4), 1)
    removed = run.removed_original_cards
    assert removed == (("K", "Spades"),)
    for center in ("c_sigil", "c_ouija", "c_ouija"):
        run.pack_choices[1] = center
        run = HeadlessRunState.restore(use_pack_conversion_spectral_exact(run, 1).serialize())
        assert run.removed_original_cards == removed
        assert len(run.require_playing_card_order()) == 53
    assert run.public.hand_size == 6 and run.ouija_uses == 2
    assert expected_red_deck_tactical_hand_size(run.public, ouija_uses=run.ouija_uses) == 6
    run.public.hand_size = 1
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="positive hand capacity"):
        use_pack_conversion_spectral_exact(run, 1)
    assert run.rng_snapshot() == before


def test_held_seal_second_slot_uses_existing_mask_and_keeps_first_tarot():
    from games.balatro.env.action_encoding import action_from_index, action_index, legal_action_mask
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.consumable_use import use_held_pack_targeted_consumable_exact
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.transition import HeadlessRunState

    run = generate_forced_held_consumables(_held_spectral_pack(14), "c_hanged_man")
    run.public.consumables.reverse()
    run = HeadlessRunState.restore(run.serialize())
    engine = PackTransitionEngine()
    mask = legal_action_mask(engine.legal_actions(run))
    target = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 1, "target_index": 1})
    assert mask.values[action_index(target)]
    assert not mask.values[action_index(EnvAction.from_alias(
        "USE_CONSUMABLE", {"consumable_index": 1, "begin_held_targets": 2},
    ))]
    with pytest.raises(HeadlessTransitionError, match="exactly one target"):
        use_held_pack_targeted_consumable_exact(run, 1, 1, second_target_index=2)
    used = engine.step(run, action_from_index(action_index(target)))
    restored = HeadlessRunState.restore(used.serialize())
    assert restored.public.hand[1].seal == "Gold"
    assert [c.center_key for c in restored.public.consumables] == ["c_hanged_man"]
    assert restored.rng_snapshot() == run.rng_snapshot()
    assert not legal_action_mask(engine.legal_actions(restored)).values[action_index(target)]


def _destruction_pack(key, seed):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition

    run = _targeted_spectral_pack(key, seed)
    for center, rarity, cost in (("j_glass", 2, 6), ("j_caino", 4, 20)):
        joker = materialize_generated_shop_joker_for_acquisition(
            GeneratedShopJokerItem(center, rarity, cost, None, cost, True)
        )
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    return run


def test_held_hanged_man_in_spectral_pack_grants_glass_growth_without_spending_pick():
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.transition import HeadlessRunState

    run = _destruction_pack("c_grim", 4)
    run.public.shop_inflation_observed = True
    run = generate_forced_held_consumables(run, "c_hanged_man")
    run.public.hand[1].enhancement = "Glass"
    before = run.serialize()
    action = EnvAction.from_alias("USE_CONSUMABLE", {"consumable_index": 0, "target_index": 1})
    engine = PackTransitionEngine()
    assert action in engine.legal_actions(run)
    after = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert run.serialize() == before
    assert after.rng_snapshot() == run.rng_snapshot()
    assert after.public.phase == "SPECTRAL_PACK"
    assert after.pack_choices == run.pack_choices and after.pack_choices_remaining == 1
    assert not after.public.consumables
    assert after.removed_original_cards == (("K", "Spades"),)
    assert after.public.glass_cards_destroyed == 1
    assert [j.x_mult for j in after.public.jokers] == [1.75, 2.0]


@pytest.mark.parametrize("key,created", [
    ("c_familiar", 3), ("c_grim", 2), ("c_incantation", 4), ("c_immolate", 0),
])
@pytest.mark.parametrize("seed", [4, 15])
@pytest.mark.parametrize("arcana", [False, True])
def test_spectral_removal_counts_faces_before_delayed_glass_shatters(key, created, seed, arcana):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.transition import HeadlessRunState

    immolate = key == "c_immolate"
    run = _destruction_pack(key, seed)
    if arcana:
        run.public.phase = "TAROT_PACK"
        run.public.vouchers = ["v_omen_globe"]
        run.pack_choices = ["c_lovers", key, "c_devil", "c_tower"]
    use = use_pack_immolate_exact if immolate else use_pack_creation_spectral_exact
    control = use(run, 1)
    mixed_hand = immolate and seed == 15
    for card in (run.public.hand[:3] if mixed_hand else run.public.hand):
        card.enhancement = "Glass"
    before = run.serialize()
    used = use(run, 1)
    assert run.serialize() == before
    restored = HeadlessRunState.restore(used.serialize())

    engine = PackTransitionEngine()
    action = EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})
    assert action in engine.legal_actions(run)
    closed = HeadlessRunState.restore(engine.step(run, action).serialize())
    assert closed.public.phase == "BLIND_SELECT" and not closed.pack_choices
    assert closed.rng_snapshot() == restored.rng_snapshot()
    assert closed.removed_original_cards == restored.removed_original_cards
    assert [j.x_mult for j in closed.public.jokers] == [j.x_mult for j in restored.public.jokers]
    assert restored.rng_snapshot() == control.rng_snapshot()
    assert restored.public.money == run.public.money + (20 if immolate else 0)
    assert restored.consumable_usage_counts == {key: 1}
    expected_shatters = 2 if mixed_hand else (5 if immolate else 1)
    assert restored.public.glass_cards_destroyed == expected_shatters
    assert len(restored.require_playing_card_order()) == 52 + created - (5 if immolate else 1)
    if immolate:
        if seed == 15:
            assert [c.rank for c in restored.public.hand] == ["A", "J", "7"]
            assert [c.enhancement for c in restored.public.hand] == ["Glass", None, None]
        else:
            assert all(c.enhancement == "Glass" for c in restored.public.hand)
    else:
        rank = "K" if seed == 4 else "7"
        assert restored.removed_original_cards == ((rank, "Spades"),)
        assert [(c.rank, c.suit, c.enhancement) for c in restored.public.hand[-created:]] == [
            (c.rank, c.suit, c.enhancement) for c in control.public.hand[-created:]
        ]
        assert all(c.enhancement == "Glass" for c in restored.public.hand[:-created])
    assert len(restored.removed_original_cards) == (5 if immolate else 1)
    faces = sum(rank in ("J", "Q", "K") for rank, suit in restored.removed_original_cards)
    if seed == 15:
        assert faces == (2 if immolate else 0)
    assert [j.x_mult for j in restored.public.jokers] == [1.0, 1.0 + faces]
    returned = return_retained_spectral_pack_hand(restored)
    returned.public.phase = "DRAW_TO_HAND"
    returned.draw_pile.clear()
    dealt = deal_supported_round_start(returned)
    assert len(dealt.public.hand) == 8
    assert dealt.removed_original_cards == restored.removed_original_cards
    assert [j.x_mult for j in dealt.public.jokers] == [1.0, 1.0 + faces]


@pytest.mark.parametrize("key", ["c_familiar", "c_grim", "c_incantation", "c_immolate"])
def test_spectral_removal_rejects_partial_joker_state_before_random_selection(key):
    run = _destruction_pack(key, 4)
    run.public.jokers[0].x_mult = 1.25
    rng = run.rng_snapshot()
    use = use_pack_immolate_exact if key == "c_immolate" else use_pack_creation_spectral_exact
    with pytest.raises(HeadlessTransitionError, match="destruction callbacks"):
        use(run, 1)
    assert run.rng_snapshot() == rng and not run.removed_original_cards


@pytest.mark.parametrize("name", ["Familiar", "Grim", "Incantation", "Immolate"])
def test_spectral_projection_counts_the_face_but_not_a_delayed_shatter_for_glass_joker(name):
    from games.balatro.consumable import ConsumableContext
    from games.balatro.jokers.canio import CanioJoker
    from games.balatro.jokers.glass_joker import GlassJoker
    from games.balatro.spectrals import create_spectral

    class First:
        def choice(self, values):
            return values[0]

        def sample(self, values, count):
            return values[:count]

    state = _targeted_spectral_pack("c_grim").public
    state.jokers = [GlassJoker(), CanioJoker()]
    state.hand[0], state.hand[1] = state.hand[1], state.hand[0]
    state.hand[0].enhancement = "Glass"
    create_spectral(name).use(ConsumableContext(state=state, data={"rng": First()}))
    assert state.glass_cards_destroyed == 1
    assert [j.x_mult for j in state.jokers] == [1.0, 4.0 if name == "Immolate" else 2.0]


def test_pack_immolate_short_hand_and_callback_gate():
    run = _targeted_spectral_pack("c_immolate", hand_size=2)
    assert not use_pack_immolate_exact(run, 1).public.hand

    run = _targeted_spectral_pack("c_immolate", hand_size=1)
    with pytest.raises(HeadlessTransitionError, match="at least two"):
        use_pack_immolate_exact(run, 1)

    run = _targeted_spectral_pack("c_immolate")
    run.public.hand[1].enhancement = "Glass"
    before = run.rng_snapshot()
    assert use_pack_immolate_exact(run, 1).public.glass_cards_destroyed == 1
    assert run.rng_snapshot() == before and len(run.public.owned_deck) == 52


@pytest.mark.parametrize(("name", "expected"), [
    ("familiar", [("Q", "Diamonds", "Wild"), ("J", "Spades", "Glass"), ("J", "Hearts", "Lucky")]),
    ("grim", [("A", "Hearts", "Wild"), ("A", "Hearts", "Glass")]),
    ("incantation", [
        ("10", "Diamonds", "Wild"), ("7", "Diamonds", "Glass"),
        ("2", "Spades", "Lucky"), ("10", "Clubs", "Steel"),
    ]),
])
@pytest.mark.parametrize("destroy_stone", [False, True])
def test_creation_spectrals_follow_seeded_destruction_and_creation_order(name, expected, destroy_stone):
    center = f"c_{name}"
    run = _targeted_spectral_pack(center)
    if destroy_stone:
        victim = next(card for card in run.public.hand if (card.rank, card.suit) == ("7", "Spades"))
        victim.enhancement = "Stone"
    before = run.rng_snapshot()

    used = use_pack_creation_spectral_exact(run, 1)

    assert [card.rank for card in used.public.hand[:7]] == ["A", "K", "Q", "J", "10", "9", "8"]
    assert all((card.rank, card.suit) != ("7", "Spades") for card in used.public.owned_deck)
    assert all(not card.is_stone for card in used.require_playing_card_order())
    created = used.require_playing_card_order()[-len(expected):]
    assert [(card.rank, card.suit, card.enhancement) for card in created] == expected
    assert all(a is b for a, b in zip(created, used.public.hand[7:], strict=True))
    assert all(a is b for a, b in zip(created, used.public.owned_deck[-len(expected):], strict=True))
    assert len(used.public.owned_deck) == 51 + len(expected)
    assert set(used.rng.nodes) - set(run.rng.nodes) == {"random_destroy", f"{name}_create", "spe_card"}
    assert used.consumable_usage_counts == {center: 1}
    assert run.rng_snapshot() == before and len(run.public.owned_deck) == 52
    returned = return_retained_spectral_pack_hand(used)
    returned.public.phase = "DRAW_TO_HAND"
    returned.draw_pile.clear()
    assert len(deal_supported_round_start(returned).public.owned_deck) == 51 + len(expected)


def test_creation_spectral_shatters_glass_but_rejects_unowned_acquisition_callbacks():
    run = _targeted_spectral_pack("c_grim")
    run.public.hand[-1].enhancement = "Glass"
    before = run.rng_snapshot()
    assert use_pack_creation_spectral_exact(run, 1).public.glass_cards_destroyed == 1
    run.public.jokers.append(HologramJoker())
    with pytest.raises(HeadlessTransitionError, match="callbacks"):
        use_pack_creation_spectral_exact(run, 1)
    assert run.rng_snapshot() == before and len(run.public.owned_deck) == 52


@pytest.mark.parametrize(("key", "seed", "rank", "suit", "capacity"), [
    ("c_sigil", 1, None, "Diamonds", 8),
    ("c_ouija", 15, "4", None, 7),
])
@pytest.mark.parametrize("enhancement", ["Gold", "Stone"])
def test_pack_conversion_preserves_identity_metadata_and_next_deal(
    key, seed, rank, suit, capacity, enhancement,
):
    run = _targeted_spectral_pack(key, seed)
    run.public.hand[0].enhancement = enhancement
    run.public.hand[0].seal = "Red"
    order = run.require_playing_card_order()
    positions = [next(i for i, candidate in enumerate(order) if candidate is card) for card in run.public.hand]
    before = run.rng_snapshot()

    used = use_pack_conversion_spectral_exact(run, 1)

    assert [card.rank for card in used.public.hand] == [rank or card.rank for card in run.public.hand]
    assert [card.suit for card in used.public.hand] == [suit or card.suit for card in run.public.hand]
    assert all(card.original_suit_nominal == 0.004 for card in used.public.hand)
    assert all(used.require_playing_card_order()[i] is card for i, card in zip(positions, used.public.hand, strict=True))
    assert (used.public.hand[0].enhancement, used.public.hand[0].seal) == (enhancement, "Red")
    assert used.public.hand_size == capacity and run.public.hand_size == 8
    assert set(used.rng.nodes) - set(run.rng.nodes) == {key.removeprefix("c_")}
    assert used.consumable_usage_counts == {key: 1}
    assert run.rng_snapshot() == before

    closed = return_retained_spectral_pack_hand(used)
    closed.public.phase = "DRAW_TO_HAND"
    closed.draw_pile.clear()
    assert len(deal_supported_round_start(closed).public.hand) == capacity


def test_pack_conversion_rejects_one_card_and_unknown_enhancement_without_advancing_rng():
    run = _targeted_spectral_pack("c_ouija", hand_size=1)
    with pytest.raises(HeadlessTransitionError, match="at least two cards"):
        use_pack_conversion_spectral_exact(run, 1)

    run = _targeted_spectral_pack("c_sigil")
    run.public.hand[0].enhancement = "Unknown"
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="hand variants"):
        use_pack_conversion_spectral_exact(run, 1)
    assert run.rng_snapshot() == before


def _ectoplasm_pack():
    run = _targeted_spectral_pack("c_ectoplasm")
    run.public.shop_inflation_observed = True
    run.public.joker_slots = 4
    for edition in (None, "Foil", None):
        joker = FlatMultJoker()
        joker.edition = edition
        joker.base_cost = 2
        joker.cost = 2
        joker.sell_cost = 1
        run.require_joker_order_state().acquire(joker, run.public.jokers)
        run.public.jokers.append(joker)
    return run


def test_pack_ectoplasm_filters_edited_jokers_and_escalates_persistent_penalty():
    run = _ectoplasm_pack()
    before = run.rng_snapshot()

    first = use_pack_ectoplasm_exact(run, 1)

    assert [joker.edition for joker in first.public.jokers] == [None, "Foil", "Negative"]
    assert (first.public.jokers[2].cost, first.public.jokers[2].sell_cost) == (7, 3)
    assert (first.public.joker_slots, first.public.hand_size, first.public.ectoplasm_hand_size_penalty) == (5, 7, 2)
    assert set(first.rng.nodes) - set(run.rng.nodes) == {"ectoplasm"}
    assert first.consumable_usage_counts == {"c_ectoplasm": 1}

    second = use_pack_ectoplasm_exact(first, 1)

    assert [joker.edition for joker in second.public.jokers] == ["Negative", "Foil", "Negative"]
    assert (second.public.joker_slots, second.public.hand_size, second.public.ectoplasm_hand_size_penalty) == (6, 5, 3)
    assert second.consumable_usage_totals == {"spectral": 2, "all": 2}
    assert run.rng_snapshot() == before and run.public.hand_size == 8


@pytest.mark.parametrize(("initial_size", "penalty", "expected_size"), [(8, 1, 7), (7, 2, 5)])
def test_pack_ectoplasm_retains_permanent_hand_penalty_through_deal_and_cashout(
    initial_size, penalty, expected_size,
):
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.blind_progression import activate_selected_blind_progression
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.round_end import cash_out_baseline_ordinary_blind
    from games.balatro.env.select_blind import select_blind_exact
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition
    from games.balatro.env.transition import ShopTransitionEngine

    run = _targeted_spectral_pack("c_ectoplasm", hand_size=initial_size)
    run.public.ectoplasm_hand_size_penalty = penalty
    run.public.shop_inflation_observed = True
    run.require_blind_progression_state().blind_ante = 2
    joker = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, None, 2, True)
    )
    run.require_joker_order_state().acquire(joker, run.public.jokers)
    run.public.jokers.append(joker)
    picked = PackTransitionEngine().step(
        run, EnvAction.from_alias("CHOOSE_PACK_OPTION", {"option_index": 1})
    )
    picked.public.hand_levels["HIGH_CARD"] = 100
    selected = activate_selected_blind_progression(picked)
    incomplete = selected.copy()
    incomplete.draw_pile.pop()
    with pytest.raises(HeadlessTransitionError, match="physical/public deck composition disagrees"):
        select_blind_exact(incomplete)

    dealt = select_blind_exact(selected)
    assert len(dealt.public.hand) == dealt.public.hand_size == expected_size
    assert dealt.public.ectoplasm_hand_size_penalty == penalty + 1
    assert dealt.public.joker_slots == 6
    assert dealt.public.jokers[0].edition == "Negative"
    cleared = apply_supported_ordinary_play(dealt, (0,))
    cashed_out = cash_out_baseline_ordinary_blind(cleared)
    assert cashed_out.public.hand_size == expected_size
    assert cashed_out.public.joker_slots == 6

    sold = ShopTransitionEngine().step(cashed_out, EnvAction.from_alias("SELL_JOKER", {"joker_index": 0}))
    assert sold.public.joker_slots == 5
    assert sold.public.hand_size == expected_size
    assert sold.public.ectoplasm_hand_size_penalty == penalty + 1


def test_pack_ectoplasm_guards_slot_overflow_and_unknown_value_without_advancing_rng():
    run = _ectoplasm_pack()
    before = run.rng_snapshot()
    run.public.joker_slots = 6
    with pytest.raises(HeadlessTransitionError, match="Joker or hand capacity"):
        use_pack_ectoplasm_exact(run, 1)

    run.public.joker_slots = 4
    run.public.jokers[2].sell_cost = 4
    with pytest.raises(HeadlessTransitionError, match="variant or sell value"):
        use_pack_ectoplasm_exact(run, 1)
    assert run.rng_snapshot() == before


def _hex_pack():
    run = _targeted_spectral_pack("c_hex")
    run.public.shop_inflation_observed = True
    for center, eternal in (("j_joker", False), ("j_jolly", False), ("j_zany", True)):
        joker = FlatMultJoker()
        joker.center = center
        joker.rarity = 1
        joker.base_cost = joker.cost = 2 if center == "j_joker" else 3
        joker.sell_cost = 1
        joker.edition = None
        joker.eternal = eternal
        run.public.jokers.append(joker)
    run.joker_order_state = JokerOrderState(list(run.public.jokers), list(run.public.jokers))
    return suppress_visible_shop_jokers_from_generation_pool(run, run.public.jokers)


@pytest.mark.parametrize("key,use", [
    ("c_ectoplasm", use_pack_ectoplasm_exact),
    ("c_hex", use_pack_hex_exact),
    ("c_ankh", use_pack_ankh_exact),
])
def test_spectral_joker_target_uses_creation_order_after_reorder(key, use):
    run = _ectoplasm_pack() if key == "c_ectoplasm" else _hex_pack()
    run.pack_choices[1] = key
    jokers = run.public.jokers
    jokers.insert(0, jokers.pop())
    run.require_joker_order_state().set_physical_order(jokers, jokers)
    before = run.rng_snapshot()
    result = use(run, 1)
    if key == "c_ectoplasm":
        assert [joker.edition for joker in result.public.jokers] == ["Negative", None, "Foil"]
    elif key == "c_hex":
        assert [(joker.center, joker.edition) for joker in result.public.jokers] == [
            ("j_zany", None), ("j_jolly", "Polychrome"),
        ]
    else:
        original, copy = result.public.jokers
        assert original is not copy and original.center == copy.center == "j_zany"
    assert run.rng_snapshot() == before
    run.joker_order_state = None
    with pytest.raises(HeadlessTransitionError, match="creation order"):
        use(run, 1)
    assert run.rng_snapshot() == before


def _legendary_spectral_pack(key, center):
    from games.balatro.env.shop_joker_generation import (
        OrdinaryShopJokerDescriptor, acquire_generated_owned_joker,
    )

    run = _targeted_spectral_pack(key)
    run.public.shop_inflation_observed = True
    if key == "c_hex":
        run = acquire_generated_owned_joker(
            OrdinaryShopJokerDescriptor(run, "j_joker", 1, 2, "Negative", 0)
        )
    edition = "Negative" if key == "c_ankh" else None
    return acquire_generated_owned_joker(
        OrdinaryShopJokerDescriptor(run, center, 4, 20, edition, 0)
    )


@pytest.mark.parametrize("center", ["j_caino", "j_triboulet", "j_yorick", "j_perkeo", "j_chicot"])
def test_legendary_ectoplasm_and_hex_slot_and_removal(center):
    from games.balatro.env.joker_removal import destroy_inventory_only_joker_exact
    from games.balatro.env.transition import HeadlessRunState

    run = _legendary_spectral_pack("c_ectoplasm", center)
    result = HeadlessRunState.restore(use_pack_ectoplasm_exact(run, 1).serialize())
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.cost, joker.sell_cost) == (center, "Negative", 25, 12)
    assert (result.public.joker_slots, result.public.hand_size) == (6, 7)
    removed = destroy_inventory_only_joker_exact(result, 0)
    assert (removed.public.joker_slots, removed.public.hand_size) == (5, 7)

    run = _legendary_spectral_pack("c_hex", center)
    assert run.public.joker_slots == 6
    result = HeadlessRunState.restore(use_pack_hex_exact(run, 1).serialize())
    joker, = result.public.jokers
    assert (joker.center, joker.edition, joker.cost, joker.sell_cost) == (center, "Polychrome", 25, 12)
    assert result.public.joker_slots == 5 and result.public.money == run.public.money
    assert "j_joker" in {row["key"] for row in result.public.joker_generation_pools["1"]}


@pytest.mark.parametrize("center", ["j_triboulet", "j_yorick"])
def test_ankh_copies_legendary_state_without_a_second_negative_slot(center):
    from games.balatro.env.transition import HeadlessRunState

    run = _legendary_spectral_pack("c_ankh", center)
    if center == "j_yorick":
        run.public.jokers[0].discarded_cards = 17
    result = HeadlessRunState.restore(use_pack_ankh_exact(run, 1).serialize())
    original, duplicate = result.public.jokers
    assert original.center == duplicate.center == center and original is not duplicate
    assert (original.edition, original.cost, duplicate.edition, duplicate.cost) == ("Negative", 25, None, 20)
    assert result.public.joker_slots == 6
    if center == "j_yorick":
        assert original.discarded_cards == duplicate.discarded_cards == 17


@pytest.mark.parametrize("center", ["j_caino", "j_triboulet", "j_yorick", "j_perkeo", "j_chicot"])
def test_ankh_copies_foil_legendary_and_releases_destroyed_negative_slot(center):
    from games.balatro.env.shop_joker_generation import OrdinaryShopJokerDescriptor, acquire_generated_owned_joker
    from games.balatro.env.transition import HeadlessRunState

    run = _targeted_spectral_pack("c_ankh")
    run.public.shop_inflation_observed = True
    for key, rarity, cost, edition in [("j_joker", 1, 2, "Negative"), (center, 4, 20, "Foil")]:
        run = acquire_generated_owned_joker(OrdinaryShopJokerDescriptor(run, key, rarity, cost, edition, 0))
    if center == "j_caino":
        run.public.jokers[1].on_faces_destroyed(2)
    assert run.public.joker_slots == 6
    before = run.serialize()
    result = HeadlessRunState.restore(use_pack_ankh_exact(run, 1).serialize())
    assert run.serialize() == before
    assert result.public.joker_slots == 5
    original, duplicate = result.public.jokers
    assert original is not duplicate and original.center == duplicate.center == center
    assert original.edition == duplicate.edition == "Foil"
    assert (duplicate.cost, duplicate.sell_cost) == (22, 11)
    assert "j_joker" in {row["key"] for row in result.public.joker_generation_pools["1"]}
    if center == "j_caino":
        assert original.x_mult == duplicate.x_mult == 3


def test_pack_hex_selects_polychrome_and_restores_removed_joker_pool():
    run = _hex_pack()
    before = run.rng_snapshot()

    result = use_pack_hex_exact(run, 1)

    selected, eternal = result.public.jokers
    assert (selected.center, selected.edition, selected.cost, selected.sell_cost) == ("j_jolly", "Polychrome", 8, 4)
    assert (eternal.center, eternal.edition, eternal.eternal) == ("j_zany", None, True)
    assert result.require_joker_order_state().creation_order == result.public.jokers
    assert "j_joker" in {record["key"] for record in result.public.joker_generation_pools["1"]}
    assert result.public.money == run.public.money
    assert result.consumable_usage_counts == {"c_hex": 1}
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"hex"}
    assert run.rng_snapshot() == before and len(run.public.jokers) == 3


def test_pack_hex_fails_atomically_if_removal_variant_is_unowned():
    run = _hex_pack()
    run.public.jokers[2].eternal = False
    run.public.jokers[2].edition = "Negative"
    run.public.joker_slots += 1
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="editions remain fail-closed"):
        use_pack_hex_exact(run, 1)
    assert len(run.public.jokers) == 3
    assert run.public.jokers[0].edition is None
    assert run.rng_snapshot() == before


def test_pack_ankh_copies_seeded_joker_state_and_destroys_other_non_eternal_jokers():
    run = _hex_pack()
    run.pack_choices[1] = "c_ankh"
    run.public.jokers[1].eternal = True
    run.public.jokers[2].mult = 17
    before = run.rng_snapshot()

    result = use_pack_ankh_exact(run, 1)

    eternal, original, duplicate = result.public.jokers
    assert (eternal.center, original.center, duplicate.center) == ("j_jolly", "j_zany", "j_zany")
    assert original is not duplicate
    assert original.mult == duplicate.mult == 17
    assert original.eternal is duplicate.eternal is True
    assert result.require_joker_order_state().creation_order == result.public.jokers
    keys = {row["key"] for row in result.public.joker_generation_pools["1"]}
    assert "j_joker" in keys and "j_zany" not in keys
    assert result.public.money == run.public.money and result.public.joker_slots == run.public.joker_slots
    assert result.consumable_usage_counts == {"c_ankh": 1}
    assert set(result.rng.nodes) - set(run.rng.nodes) == {"ankh_choice"}
    assert run.rng_snapshot() == before and len(run.public.jokers) == 3


def test_pack_ankh_rejects_full_area_and_unsupported_selected_edition_atomically():
    run = _hex_pack()
    run.pack_choices[1] = "c_ankh"
    run.public.joker_slots = 3
    before = run.rng_snapshot()
    with pytest.raises(HeadlessTransitionError, match="vacant Joker slot"):
        use_pack_ankh_exact(run, 1)
    run.public.joker_slots = 5
    run.public.jokers[2].edition = "Negative"
    with pytest.raises(HeadlessTransitionError, match="copy variant"):
        use_pack_ankh_exact(run, 1)
    assert run.rng_snapshot() == before and len(run.public.jokers) == 3

@pytest.mark.parametrize(
    ("edition", "price", "copy_edition", "copy_price", "slots"),
    [("Foil", 4, "Foil", 4, 5), ("Negative", 7, None, 2, 6)],
)
def test_pack_ankh_copies_base_joker_edition_except_negative_capacity(
    edition, price, copy_edition, copy_price, slots,
):
    from games.balatro.env.shop_items import (
        GeneratedShopJokerItem,
        materialize_generated_shop_joker_for_acquisition,
    )

    run = _targeted_spectral_pack("c_ankh")
    run.public.shop_inflation_observed = True
    original = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_joker", 1, 2, edition, price, True)
    )
    run.require_joker_order_state().acquire(original, run.public.jokers)
    run.public.jokers.append(original)
    run.public.joker_slots = slots

    result = use_pack_ankh_exact(run, 1)

    kept, copied = result.public.jokers
    assert (kept.edition, kept.cost) == (edition, price)
    assert copied is not kept
    assert (copied.edition, copied.cost, copied.sell_cost) == (
        copy_edition, copy_price, max(1, copy_price // 2),
    )
    assert result.public.joker_slots == slots
    assert result.require_joker_order_state().creation_order == [kept, copied]
    assert run.public.jokers == [original]


@pytest.mark.parametrize(("center", "added"), [
    ("c_familiar", 3), ("c_grim", 2), ("c_incantation", 4), ("c_cryptid", 2),
])
def test_hologram_grows_for_each_created_card_not_net_deck_size(center, added):
    from games.balatro.env.shop_items import GeneratedShopJokerItem, materialize_generated_shop_joker_for_acquisition
    from games.balatro.env.transition import HeadlessRunState

    run = _targeted_spectral_pack(center)
    hologram = materialize_generated_shop_joker_for_acquisition(
        GeneratedShopJokerItem("j_hologram", 2, 7, None, 7, True)
    )
    from games.balatro.env.joker_order import JokerOrderState
    run.joker_order_state = JokerOrderState([hologram], [hologram])
    run.public.jokers = [hologram]
    if center == "c_cryptid":
        result = use_pack_cryptid_exact(run, 1, 0)
    else:
        result = use_pack_creation_spectral_exact(run, 1)
    restored = HeadlessRunState.restore(result.serialize())
    assert restored.public.jokers[0].x_mult == 1.0 + added * 0.25
    assert len(restored.require_playing_card_order()) == 52 + added - int(center != "c_cryptid")
    assert hologram.x_mult == 1.0


@pytest.mark.parametrize("multiple", [False, True])
def test_perkeo_fourth_slot_keeps_correct_source_across_target_selection(multiple):
    from games.balatro.env.action_encoding import action_from_index, action_index
    from games.balatro.env.actions import EnvAction
    from games.balatro.env.held_consumables import add_negative_copy
    from games.balatro.env.pack import PackTransitionEngine
    from games.balatro.env.shop_consumable_generation_state import generate_forced_held_consumables
    from games.balatro.env.transition import HeadlessRunState

    run = generate_forced_held_consumables(_held_spectral_pack(14), "c_moon")
    seal, moon = run.public.consumables
    assert seal.center_key == "c_talisman"
    for source in ((seal, moon) if multiple else (moon, seal)):
        add_negative_copy(run.public, source)
    engine = PackTransitionEngine()

    def use(state, **params):
        restored = HeadlessRunState.restore(state.serialize())
        action = EnvAction.from_alias("USE_CONSUMABLE", params)
        assert action in engine.legal_actions(restored)
        return engine.step(restored, action_from_index(action_index(action)))

    if multiple:
        used = use(run, consumable_index=3, begin_held_targets=2)
        assert used.held_arcana_target_selection == (3, 2)
        used = use(used, select_held_target=0)
        assert used.held_arcana_target_selection == (3, 2, 0)
        used = use(used, select_held_target=2)
        assert used.public.hand[0].suit == used.public.hand[2].suit == "Clubs"
    else:
        used = use(run, consumable_index=3, target_index=1)
        assert used.public.hand[1].seal == "Gold"
    final = HeadlessRunState.restore(used.serialize())
    assert final.held_arcana_target_selection is None
    assert final.public.consumable_slots == len(final.public.consumables) == 3
    assert [item.center_key for item in final.public.consumables] == [
        "c_talisman", "c_moon", "c_talisman" if multiple else "c_moon",
    ]
    assert final.rng_snapshot() == run.rng_snapshot()
