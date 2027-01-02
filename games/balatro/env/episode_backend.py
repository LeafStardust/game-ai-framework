"""Canonical concrete backend for deterministic Red/White PPO episodes."""

from __future__ import annotations

from typing import Any

from games.balatro.blinds.blind import create_small_blind
from games.balatro.blinds.blind import BlindType
from games.balatro.env.actions import EnvAction
from games.balatro.env.boss_selection import can_reroll_boss_exact, reroll_boss_exact
from games.balatro.env.boss_round_resolution import resolve_supported_boss_round
from games.balatro.env.card_history import initialize_pristine_played_this_ante_history
from games.balatro.env.blind_progression import (
    BlindProgressionState,
    activate_selected_blind_progression,
)
from games.balatro.env.ordinary_round_resolution import (
    resolve_supported_ordinary_round,
)
from games.balatro.env.ppo_contract import (
    PPO_PROGRESS_REWARD_CONTRACT,
    PPO_REWARD_CONTRACT,
)
from games.balatro.env.ppo_training_profile import (
    PPO_TRAINING_PROFILE,
    initialize_pristine_ppo_boss_authority,
    initialize_pristine_ppo_generation_authority,
)
from games.balatro.env.select_blind import can_select_blind_exact, select_blind_exact
from games.balatro.env.serialization import (
    restore_headless_run_state,
    serialize_headless_run_state,
)
from games.balatro.env.skip_blind import (
    can_skip_blind_exact,
    offered_orbital_hand,
    offered_tag_payout,
    skip_blind_exact,
)
from games.balatro.env.shop_inventory_generation import (
    generate_progression_normal_shop_inventory,
)
from games.balatro.env.state import BackendStep, EnvStateFrame, RunStatus, TurnOwner
from games.balatro.env.tactical_transition import MAX_TACTICAL_ACTIONS, apply_planned_tactical_step
from games.balatro.env.terminal_win import require_ante_8_win_boundary
from games.balatro.env.round_lifecycle import initialize_red_white_resources
from games.balatro.env.transition import (
    HeadlessRunState,
    HeadlessTransitionError,
    ShopTransitionEngine,
)
from games.balatro.env.pack import PACK_PHASES, PackTransitionEngine
from games.balatro.hand import PokerHand
from games.balatro.planets import SECRET_PLANET_UNLOCK_HANDS
from games.balatro.state import BalatroState


PPO_HEADLESS_BACKEND_SCHEMA = "balatro-red-white-ppo-headless-backend-v3"
_PROGRESS_POTENTIAL_ROUNDS = 24.0
_PROGRESS_REWARD_GAMMA = 0.99
_SUPPORTED_REWARD_CONTRACTS = frozenset({
    PPO_REWARD_CONTRACT,
    PPO_PROGRESS_REWARD_CONTRACT,
})


def sparse_terminal_reward(status: RunStatus) -> float:
    """Frozen PPO reward owner: zero running, -1 loss, +1 Ante-8 win."""
    if not isinstance(status, RunStatus):
        raise TypeError("reward status must be RunStatus")
    if status is RunStatus.RUNNING:
        return 0.0
    if status is RunStatus.LOSS:
        return -1.0
    if status is RunStatus.ANTE_8_WIN:
        return 1.0
    raise HeadlessTransitionError("unsupported terminal reward status")


def progress_potential(frame: EnvStateFrame) -> float:
    """Exact public round-progress potential; terminal potential is zero."""
    if not isinstance(frame, EnvStateFrame):
        raise TypeError("progress potential requires EnvStateFrame")
    if frame.status.terminal:
        return 0.0
    round_index = frame.state.round
    if (
        isinstance(round_index, bool)
        or not isinstance(round_index, int)
        or round_index < 0
    ):
        raise HeadlessTransitionError("progress potential round is invalid")
    return round_index / _PROGRESS_POTENTIAL_ROUNDS


def transition_reward(
    before: EnvStateFrame,
    after: EnvStateFrame,
    reward_contract: str,
) -> float:
    """Versioned PPO reward over one exact public strategic transition."""
    if not isinstance(before, EnvStateFrame) or not isinstance(after, EnvStateFrame):
        raise TypeError("transition reward requires EnvStateFrame boundaries")
    if reward_contract == PPO_REWARD_CONTRACT:
        return sparse_terminal_reward(after.status)
    if reward_contract == PPO_PROGRESS_REWARD_CONTRACT:
        return (
            sparse_terminal_reward(after.status)
            + _PROGRESS_REWARD_GAMMA * progress_potential(after)
            - progress_potential(before)
        )
    raise HeadlessTransitionError("unsupported PPO reward contract")


def pristine_red_white_reset(
    seed: str | int, *, joker_hand_order: tuple[str, ...] | None = None,
) -> HeadlessRunState:
    """Build the exact fresh Red Deck / White Stake first-blind boundary."""
    from games.balatro.env.ancient_round import reset_ancient_round_suit
    from games.balatro.env.castle_round import reset_castle_round_suit
    from games.balatro.env.idol_round import reset_idol_target
    from games.balatro.env.mail_rebate_round import reset_mail_rebate_rank

    if isinstance(seed, bool) or not isinstance(seed, (str, int)):
        raise TypeError("headless game seed must be a string or exact integer")
    state = BalatroState()
    state.deck_name = "RED"
    state.stake_name = "WHITE"
    state.owned_deck = state.deck.copy()
    state.phase = "BLIND_SELECT"
    state.ante = 1
    state.round = 0
    state.money = 4
    state.blind = create_small_blind(300)
    state.blind.reward = 3
    state.vouchers_observed = True
    state.shop_discount_percent_observed = True
    state.shop_discount_percent = 0
    state.shop_inflation_observed = True
    state.shop_inflation = 0
    # game.lua 2002-2013 lists visible hands strongest first on a new run.
    state.visible_poker_hands = tuple(
        hand.value for hand in reversed(PokerHand)
        if hand.value not in SECRET_PLANET_UNLOCK_HANDS.values()
    )
    initialize_red_white_resources(state)
    run = HeadlessRunState(
        public=state,
        joker_hand_order=joker_hand_order,
        seed=seed,
        hands_played=0,
        unused_discards=0,
        consumable_usage_observed=True,
        blind_progression_state=BlindProgressionState(
            small_status="Select",
            big_status="Upcoming",
            boss_status="Upcoming",
            blind_on_deck="Small",
            blind_ante=1,
        ),
    )
    run = initialize_pristine_played_this_ante_history(run)
    run = initialize_pristine_ppo_generation_authority(run)
    run = initialize_pristine_ppo_boss_authority(run)
    from games.balatro.env.shop_voucher_generation import reserve_round_voucher
    from games.balatro.env.tag_selection import select_blind_tags
    run = reserve_round_voucher(run)
    run, small, big = select_blind_tags(run, run.require_tag_profile_state(), ante=run.public.ante)
    run.blind_progression_state.small_tag = run.public.blind.tag_key = small
    run.blind_progression_state.big_tag = big
    reset_idol_target(run)
    reset_mail_rebate_rank(run)
    reset_ancient_round_suit(run)
    if joker_hand_order is not None:
        from games.balatro.env.orbital import cache_blind_choices
        run.orbital_choices = ()
        cache_blind_choices(run)
    reset_castle_round_suit(run)
    # game.lua 2383 shuffles before the first choice. The later nr shuffle
    # starts from creation order independently of this physical pack deck.
    run.draw_pile = list(run.require_playing_card_order())
    run.rng.shuffle_in_place(run.draw_pile, "shuffle")
    return run


class PPOHeadlessBackend:
    """Exact backend slice through first and later ordinary shops.

    The injected tactical owner is called through the existing production-shaped
    ``decide(state)`` bridge. If that policy clears the first ordinary Blind, this
    slice completes exact progression and cash-out and publishes source-ordered
    main cards, Voucher, and Boosters. Retained progression owns first-versus-
    later shop generation and the supported Small-shop to Big-Blind exit.
    """

    def __init__(
        self,
        tactical_decision_engine: object,
        *,
        reward_contract: str = PPO_REWARD_CONTRACT,
    ):
        if not callable(getattr(tactical_decision_engine, "decide", None)):
            raise TypeError("tactical_decision_engine must provide decide(state)")
        if reward_contract not in _SUPPORTED_REWARD_CONTRACTS:
            raise ValueError("unsupported PPO reward contract")
        self._tactical_decision_engine = tactical_decision_engine
        self._reward_contract = reward_contract
        self._run: HeadlessRunState | None = None
        self._frame: EnvStateFrame | None = None
        self._tactical_actions = 0

    @property
    def run(self) -> HeadlessRunState:
        if self._run is None:
            raise RuntimeError("backend has not been reset")
        return self._run

    def _boundary_frame(
        self,
        run: HeadlessRunState,
        tactical_actions: int,
    ) -> EnvStateFrame:
        from games.balatro.env.shop_generation_state import resolved_joker_generation_pools

        state = run.public
        if state.joker_generation_pool_observed:
            pools = resolved_joker_generation_pools(run)
            if pools is not state.joker_generation_pools:
                state = state.copy()
                state.joker_generation_pools = {
                    rarity: [dict(record) for record in pool]
                    for rarity, pool in pools.items()
                }
        if not run.pending_tags_are_exact():
            raise HeadlessTransitionError("strategy observation cannot represent unowned pending Tags")
        info = {
            "backend_schema": PPO_HEADLESS_BACKEND_SCHEMA,
            "reward_contract": self._reward_contract,
            "game_seed": str(run.seed),
            "tactical_actions": tactical_actions,
        }
        if state.phase in {"TAROT_PACK", "PLANET_PACK", "STANDARD_PACK", "SPECTRAL_PACK"}:
            info["pack_return_phase"] = run.pack_return_phase
        if state.phase == "BLIND_SELECT" and run.blind_progression_state is not None:
            info["offered_boss"] = run.blind_progression_state.boss_name
            info["boss_rerolled"] = run.blind_progression_state.boss_rerolled
            if state.blind.type is BlindType.SMALL and run.blind_progression_state.big_tag:
                info["upcoming_big_tag"] = run.blind_progression_state.big_tag
                if run.blind_progression_state.big_orbital_hand:
                    info["upcoming_big_orbital_hand"] = run.blind_progression_state.big_orbital_hand
        if run.tags:
            info["pending_tags"] = tuple(run.tags)
        pending_investments = run.tags.count("tag_investment")
        if pending_investments:
            info["pending_investment_tags"] = pending_investments
        pending_juggles = run.tags.count("tag_juggle")
        if pending_juggles:
            info["pending_juggle_tags"] = pending_juggles
        pending_d6 = run.tags.count("tag_d_six")
        if pending_d6:
            info["pending_d6_tags"] = pending_d6
        if state.phase == "SHOP":
            info["reroll_cost"] = run.current_reroll_cost
        orbital_hand = offered_orbital_hand(run)
        if orbital_hand is not None:
            info["offered_orbital_hand"] = orbital_hand
        if state.phase == "GAME_OVER":
            if (
                state.blind is None
                or not run.has_exhausted_round()
                or state.score >= state.blind.requirement
            ):
                raise HeadlessTransitionError(
                    "GAME_OVER boundary is not an exact exhausted-hand loss or card exhaustion"
                )
            return EnvStateFrame(
                state,
                status=RunStatus.LOSS,
                owner=TurnOwner.TERMINAL,
                info=info,
                pending_double_tags=run.tags.count("tag_double"),
                pending_investment_tags=pending_investments,
            )
        if run.has_valid_round_save():
            info["saved_by_mr_bones"] = True
        if state.phase == "ROUND_EVAL":
            require_ante_8_win_boundary(run)
            return EnvStateFrame(
                state,
                status=RunStatus.ANTE_8_WIN,
                owner=TurnOwner.TERMINAL,
                info=info,
                pending_double_tags=run.tags.count("tag_double"),
                pending_investment_tags=pending_investments,
            )
        if state.phase not in {"BLIND_SELECT", "SHOP", *PACK_PHASES}:
            raise HeadlessTransitionError(
                "backend exposed a non-strategic nonterminal boundary"
            )
        return EnvStateFrame(
            state,
            status=RunStatus.RUNNING,
            owner=TurnOwner.AGENT,
            info=info,
            pending_double_tags=run.tags.count("tag_double"),
            pending_investment_tags=pending_investments,
            offered_tag_payout=offered_tag_payout(run),
            pack_choices=tuple(run.pack_choices),
            pack_choices_remaining=run.pack_choices_remaining,
            arcana_target_selection=run.arcana_target_selection,
            held_arcana_target_selection=run.held_arcana_target_selection,
        )

    def _initial_run(self, seed: str | int) -> HeadlessRunState:
        return pristine_red_white_reset(seed)

    def reset(self, seed: str | int) -> EnvStateFrame:
        run = self._initial_run(seed)
        frame = self._boundary_frame(run, 0)
        self._run = run
        self._frame = frame
        self._tactical_actions = 0
        return frame

    def legal_actions(self) -> tuple[EnvAction, ...]:
        run = self.run
        if self._frame is None or self._frame.status.terminal:
            return ()
        if run.public.phase == "SHOP":
            return ShopTransitionEngine().legal_actions(run)
        if run.public.phase in PACK_PHASES:
            return PackTransitionEngine().legal_actions(run)
        actions: list[EnvAction] = []
        if can_reroll_boss_exact(run):
            actions.append(EnvAction.from_alias("REROLL_BOSS"))
        if can_skip_blind_exact(run):
            actions.append(EnvAction.from_alias("SKIP_BLIND"))
        if can_select_blind_exact(run):
            actions.append(EnvAction.from_alias("SELECT_BLIND"))
        return tuple(actions)

    def _settle_tactical_round(
        self,
        run: HeadlessRunState,
    ) -> tuple[HeadlessRunState, int]:
        next_run = run
        tactical_actions = self._tactical_actions
        while next_run.public.phase == "SELECTING_HAND":
            if tactical_actions >= MAX_TACTICAL_ACTIONS:
                raise HeadlessTransitionError(
                    "tactical settlement exceeded its exact action cap"
                )
            next_run = apply_planned_tactical_step(
                next_run,
                self._tactical_decision_engine,
            )
            tactical_actions += 1
        if next_run.public.phase == "ROUND_EVAL":
            if next_run.public.blind.type is BlindType.BOSS:
                selection = next_run.require_boss_selection_state()
                if next_run.public.ante == selection.win_ante:
                    require_ante_8_win_boundary(next_run)
                    return next_run, tactical_actions
                resolution = resolve_supported_boss_round(
                    next_run,
                    next_run.require_blind_progression_state(),
                    next_run.require_boss_selection_state(),
                    next_run.require_tag_profile_state(),
                )
            else:
                resolution = resolve_supported_ordinary_round(
                    next_run,
                    next_run.require_blind_progression_state(),
                )
            shop = resolution.run.public
            if shop.phase != "SHOP" or not shop.shop_active or any(
                (
                    shop.shop_jokers,
                    shop.shop_consumables,
                    shop.shop_boosters,
                    shop.shop_vouchers,
                )
            ):
                raise HeadlessTransitionError(
                    "ordinary cash-out did not reach an ungenerated SHOP"
                )
            generated = generate_progression_normal_shop_inventory(
                resolution.run,
                first_buffoon_variant=(
                    PPO_TRAINING_PROFILE.first_shop_buffoon_variant
                ),
                banned_booster_keys=PPO_TRAINING_PROFILE.banned_center_keys,
            )
            return generated.run, tactical_actions
        if next_run.public.phase != "GAME_OVER":
            raise HeadlessTransitionError(
                f"tactical settlement reached unsupported phase {next_run.public.phase!r}"
            )
        return next_run, tactical_actions

    def step(self, action: EnvAction) -> BackendStep:
        if action not in self.legal_actions():
            raise HeadlessTransitionError(f"illegal backend action: {action.alias}")
        run = self.run
        before = self._frame
        if before is None:
            raise RuntimeError("backend has not been reset")
        tactical_actions = self._tactical_actions
        if run.public.phase == "SHOP":
            next_run = ShopTransitionEngine().step(run, action)
        elif run.public.phase in PACK_PHASES:
            next_run = PackTransitionEngine().step(run, action)
        elif action.alias == "REROLL_BOSS":
            next_run = reroll_boss_exact(run)
        elif action.alias == "SKIP_BLIND":
            next_run = skip_blind_exact(run)
        elif action.alias == "SELECT_BLIND":
            activated = activate_selected_blind_progression(run)
            next_run, tactical_actions = self._settle_tactical_round(
                select_blind_exact(activated)
            )
        else:
            raise HeadlessTransitionError(f"unsupported backend action: {action.alias}")
        frame = self._boundary_frame(next_run, tactical_actions)
        self._run = next_run
        self._frame = frame
        self._tactical_actions = tactical_actions
        return BackendStep(
            frame=frame,
            reward=transition_reward(before, frame, self._reward_contract),
            truncated=False,
        )

    def serialize(self) -> dict[str, Any]:
        run = self.run
        if self._frame is None:
            raise RuntimeError("backend has not been reset")
        payload = {
            "schema": PPO_HEADLESS_BACKEND_SCHEMA,
            "tactical_actions": self._tactical_actions,
            "run": serialize_headless_run_state(run),
        }
        if self._reward_contract != PPO_REWARD_CONTRACT:
            payload["reward_contract"] = self._reward_contract
        return payload

    def restore(self, payload: dict[str, Any]) -> EnvStateFrame:
        fields = {
            "schema",
            "tactical_actions",
            "run",
        }
        if self._reward_contract != PPO_REWARD_CONTRACT:
            fields.add("reward_contract")
        if not isinstance(payload, dict) or set(payload) != fields:
            raise HeadlessTransitionError("backend snapshot fields are incomplete")
        if payload["schema"] != PPO_HEADLESS_BACKEND_SCHEMA:
            raise HeadlessTransitionError("backend snapshot schema mismatch")
        if (
            self._reward_contract != PPO_REWARD_CONTRACT
            and payload["reward_contract"] != self._reward_contract
        ):
            raise HeadlessTransitionError("backend snapshot reward contract mismatch")
        actions = payload["tactical_actions"]
        if isinstance(actions, bool) or not isinstance(actions, int) or actions < 0:
            raise HeadlessTransitionError("backend tactical action count is invalid")
        run = restore_headless_run_state(payload["run"])
        frame = self._boundary_frame(run, actions)
        self._run = run
        self._frame = frame
        self._tactical_actions = actions
        return frame
