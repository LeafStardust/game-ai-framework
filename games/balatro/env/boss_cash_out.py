"""Boss payout/teardown primitive used while closing the exact R2.9 cash-out path.

This module reaches an ungenerated SHOP after exact owned Boss teardown and
baseline payout, but it is **not** the complete vanilla Boss ``cash_out`` action
boundary. Source ``end_round`` has already advanced Ante before ``ROUND_EVAL``;
then Boss ``cash_out`` regenerates blind tags and calls ``reset_blinds()``, which
selects the next Boss, before the shop is later left.

Those progression/RNG owners are composed separately. Do not treat this helper
alone as training-visible exact Boss cash-out.
"""

from __future__ import annotations

from games.balatro.blinds.blind import BlindType
from games.balatro.env.boss_defeat import defeat_supported_boss
from games.balatro.env.card_history import clear_played_this_ante_for_new_ante
from games.balatro.env.round_end import (
    _held_gold_dollars,
    apply_round_end_blue_seals,
    apply_round_end_egg_growth,
    apply_round_end_gros_michel_extinction,
    _ROUND_END_DOLLAR_JOKER_TYPES,
    _ROUND_END_INERT_JOKER_TYPES,
    _round_end_joker_dollars,
    _round_end_interest_dollars,
)
from games.balatro.env.round_zones import repopulate_round_end_deck
from games.balatro.events import BalatroEvent, BalatroEventType
from games.balatro.joker import JokerContext
from games.balatro.jokers.campfire import CampfireJoker
from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.voucher_capabilities import (
    boss_cash_out_vouchers_are_exact,
    expected_interest_cap_for_vouchers,
)


def _require_exact_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise HeadlessTransitionError(f"{name} must be an exact integer")
    return value


def cash_out_supported_boss(run: HeadlessRunState) -> HeadlessRunState:
    """Apply the exact owned Boss teardown + baseline payout subset.

    Owned work inside this helper is:

    1. capture the active Boss reward/target before Blind reset;
    2. run exact normal ``Blind:defeat`` cleanup;
    3. clear permanent played-this-Ante history at the Boss round-end boundary;
    4. compute reward, unused-hand dollars, supported Joker dollar rows, and
       interest from *pre-payout* money;
    5. repopulate permanent playing cards into the round-end deck;
    6. enter an active but ungenerated SHOP.

    Important source-order exclusions:

    * Boss Ante advancement belongs to ``end_round`` and must already have been
      applied by the progression owner before complete source composition;
    * Boss ``cash_out`` then regenerates Small/Big tag choices and invokes
      ``reset_blinds()``, including exact next-Boss selection;
    * shop-generation and pricing modifiers remain separate owners; only
      explicitly audited persisted no-ops and exact interest-cap payout may
      cross this helper.

    Therefore this function is an internal exact subset, not a standalone
    training-visible Boss cash-out action.
    """
    if not isinstance(run, HeadlessRunState):
        raise TypeError("run must be HeadlessRunState")

    state = run.public
    if state.phase != "ROUND_EVAL":
        raise HeadlessTransitionError("Boss cash-out requires ROUND_EVAL phase")
    if state.blind is None or getattr(state.blind, "type", None) is not BlindType.BOSS:
        raise HeadlessTransitionError("Boss cash-out requires active Boss Blind")
    if not state.boss_name:
        raise HeadlessTransitionError("Boss cash-out requires authoritative boss name")

    score = _require_exact_int("score", state.score)
    requirement = _require_exact_int(
        "blind requirement", getattr(state.blind, "requirement", None)
    )
    reward = _require_exact_int("blind reward", getattr(state.blind, "reward", None))
    hands_remaining = _require_exact_int("hands_remaining", state.hands_remaining)

    if requirement < 0 or reward < 0 or hands_remaining < 0:
        raise HeadlessTransitionError("Boss cash-out requires nonnegative reward/resource state")
    money = _require_exact_int("money", state.money)
    if score < requirement:
        raise HeadlessTransitionError("cannot cash out an uncleared Boss Blind")

    supported_joker_types = (
        *_ROUND_END_INERT_JOKER_TYPES,
        *_ROUND_END_DOLLAR_JOKER_TYPES,
    )
    unsupported_jokers = [
        type(joker).__name__
        for joker in state.jokers
        if type(joker) not in supported_joker_types
    ]
    if unsupported_jokers:
        raise HeadlessTransitionError(
            "Boss cash-out does not yet own end-of-round Joker effects: "
            + ", ".join(unsupported_jokers)
        )
    if not boss_cash_out_vouchers_are_exact(
        state,
        base_reroll_cost=run.base_reroll_cost,
        reroll_cost=run.reroll_cost,
        d6_reroll_count=run.d6_reroll_count,
        boss_hand_size_sub=run.boss_hand_size_sub,
        ouija_uses=run.ouija_uses,
        blind_ante=(
            None
            if run.blind_progression_state is None
            else run.blind_progression_state.blind_ante
        ),
    ):
        raise HeadlessTransitionError(
            "Boss cash-out does not yet own Voucher economy modifiers"
        )
    if not run.pending_tags_are_exact():
        raise HeadlessTransitionError(
            "Boss cash-out does not yet own tag cash-out effects"
        )
    if state.shop_active or any(
        (
            state.shop_jokers,
            state.shop_consumables,
            state.shop_boosters,
            state.shop_vouchers,
        )
    ):
        raise HeadlessTransitionError("Boss cash-out requires an ungenerated shop boundary")

    # Compute payout inputs against the pre-defeat public economy state. The Boss
    # reset must not erase the reward row before it is captured. Voucher history
    # and the persisted cap were validated together above, so interest uses the
    # exact Seed Money/Money Tree cap rather than the baseline default.
    interest_cap = expected_interest_cap_for_vouchers(state)
    if interest_cap is None:
        raise HeadlessTransitionError(
            "Boss cash-out does not own Voucher interest-cap semantics"
        )
    money += _held_gold_dollars(run)
    round_end_run = apply_round_end_blue_seals(run.copy())
    apply_round_end_egg_growth(round_end_run)
    round_end_run = apply_round_end_gros_michel_extinction(round_end_run)
    for joker in round_end_run.public.jokers:
        if type(joker) is CampfireJoker:
            joker.apply(JokerContext(
                state=round_end_run.public,
                event=BalatroEvent(BalatroEventType.BOSS_BLIND_DEFEATED),
            ))
    joker_dollars = _round_end_joker_dollars(round_end_run)

    defeated = defeat_supported_boss(round_end_run)
    # The defeat transition restores Crimson Heart's disabled passive interest.
    interest = _round_end_interest_dollars(defeated, money, interest_cap)
    investment_dollars = 25 * defeated.tags.count("tag_investment")
    defeated.tags = [tag for tag in defeated.tags if tag != "tag_investment"]
    payout = reward + hands_remaining + joker_dollars + interest + investment_dollars
    history_reset = clear_played_this_ante_for_new_ante(defeated)
    next_run = repopulate_round_end_deck(history_reset)
    next_state = next_run.public
    next_state.money = money + payout
    next_state.phase = "SHOP"
    next_state.shop_active = True
    # As above, this exact Boss-cash-out subset rejects unowned Voucher/tag
    # modifiers. Interest-cap payout is already consumed above; supported
    # persisted no-ops cross unchanged. The shop therefore starts with
    # authoritative vanilla pricing inputs of zero inflation and zero discount.
    next_state.shop_inflation_observed = True
    next_state.shop_inflation = 0
    next_state.shop_discount_percent_observed = True
    next_state.shop_discount_percent = 0
    # Entering the new shop resets the paid reroll cost to its persistent base.
    # Reroll Surplus/Glut are redemption-time mutations only; cash-out validates
    # their persisted base and does not apply either Voucher a second time.
    next_run.reroll_cost = next_run.base_reroll_cost
    next_run.d6_reroll_count = None
    next_state.shop_jokers.clear()
    next_state.shop_consumables.clear()
    next_state.shop_boosters.clear()
    next_state.shop_vouchers.clear()
    return next_run
