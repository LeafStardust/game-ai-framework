from __future__ import annotations

from copy import deepcopy
from itertools import combinations

from games.balatro.actions import (
    BalatroAction,
    DISCARD_CARDS,
    PLAY_CARDS,
    USE_CONSUMABLE,
)
from games.balatro.blinds.blind import BlindType
from games.balatro.boss_trigger import boss_blind_disabled_by_owned_jokers
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.live.blind_clear_planner import (
    LiveBlindPlanValue,
    _ActionEstimate,
)
from games.balatro.live.boss_blind_integration import boss_play_action_is_legal
from games.balatro.live.consumable_timing import LiveConsumableTimingPolicy
from games.balatro.live.draw_model import PublicDeckComposition
from games.balatro.live.hand_decision import has_masked_cards, visible_play_candidates
from games.balatro.live.hand_action_planner_core import (
    D1LiveBlindClearPlanner as _CoreD1LiveBlindClearPlanner,
)


def _cerulean_future_forced_branches(state):
    """Return exact equiprobable next forced-card states, or ``None`` if inactive."""
    if state is None:
        return None
    if str(getattr(state, "boss_name", "") or "") != "Cerulean Bell":
        return None
    if boss_blind_disabled_by_owned_jokers(state):
        return None

    hand = list(getattr(state, "hand", ()) or ())
    if not hand:
        return None

    # Authoritative checkpoints already contain the Bell's observed forced card.
    # Branch only newly drawn hypothetical hands that have not received their next
    # random forced selection yet.
    if any(bool(getattr(card, "forced_selection", False)) for card in hand):
        return None

    probability = 1.0 / len(hand)
    branches = []
    for selected_index in range(len(hand)):
        branch = deepcopy(state)
        for index, card in enumerate(branch.hand):
            card.forced_selection = index == selected_index
        branches.append((probability, branch))
    return tuple(branches)


class D1LiveBlindClearPlanner(_CoreD1LiveBlindClearPlanner):
    """D1 planner with deterministic consumables and passive Joker hand rules.

    The core Play/Discard search stays intact. This integration layer additionally
    keeps passive public hand rules (for example Four Fingers, Shortcut and Splash)
    consistent across root ranking and bounded recursive child generation, then may
    add one deterministic held-consumable clear candidate at the authoritative root.

    Exact boss legality is applied to every generated Play/Discard candidate before
    value arbitration. Cerulean Bell's future random forced-card selection is also
    projected here as an equiprobable public-mechanics branch.

    Real execution still performs only the selected first semantic action and then
    re-observes/replans. Boss-blind consumable integration remains deliberately
    excluded until the generalized boss-mechanics item is completed.
    """

    def __init__(
        self,
        *args,
        consumable_timing_policy: LiveConsumableTimingPolicy | None = None,
        projected_hand_slots: bool = False,
        recovery_cycles: bool = False,
        straight_reserve: bool = False,
        pair_flush: bool = False,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.projected_hand_slots = projected_hand_slots
        self.recovery_cycles = recovery_cycles
        self.straight_reserve = straight_reserve
        self.pair_flush = pair_flush
        self.consumable_timing_policy = (
            consumable_timing_policy
            or LiveConsumableTimingPolicy(
                hand_evaluator=self.evaluator,
                defer_blind_clear_to_d1=False,
            )
        )
        self._integrated_consumable_estimates: dict[int, _ActionEstimate] = {}
        self._active_hand_rules: dict = {}

    def reset_search_stats(self) -> None:
        super().reset_search_stats()
        self._integrated_consumable_estimates.clear()

    def _best_value(self, state, depth: int):
        branches = _cerulean_future_forced_branches(state)
        if not branches:
            return super()._best_value(state, depth)

        total = self._zero_value()
        exact = True
        for probability, branch_state in branches:
            value, branch_exact = super()._best_value(branch_state, depth)
            total = total.plus(value.weighted(probability))
            exact = exact and branch_exact
        return total, exact

    def _candidate_actions(
        self,
        state,
        *,
        allow_discards: bool,
        play_width: int | None = None,
        discard_width: int | None = None,
    ):
        previous_rules = self._active_hand_rules
        self._active_hand_rules = hand_rules_for_state(state)
        try:
            root_beam = self.nodes_evaluated == 0
            actions = super()._candidate_actions(
                state,
                allow_discards=allow_discards,
                play_width=play_width,
                discard_width=discard_width,
            )
            # Boss legality is a candidate-generation invariant, not a late
            # correction. This applies the shared exact predicate uniformly to
            # both PLAY and DISCARD roots/children (notably Cerulean Bell forced
            # selection) before any D1 value or strategy arbitration occurs.
            actions = [
                action
                for action in actions
                if boss_play_action_is_legal(state, action)
            ]
            if not root_beam:
                return actions
            if self.straight_reserve and any(a.name == DISCARD_CARDS for a in actions):
                actions = self._include_straight_reserve(state, actions)
            if self.pair_flush and any(a.name == DISCARD_CARDS for a in actions):
                seen = {self._action_identity(a) for a in actions if a.name == DISCARD_CARDS}
                for candidate in self.pair_flush_discards(state):
                    if self._action_identity(candidate) not in seen:
                        actions.append(candidate)
            if self.recovery_cycles:
                actions = self._include_recovery_cycles(state, actions)

            blind = getattr(state, "blind", None)
            if getattr(blind, "type", None) == BlindType.BOSS:
                return actions

            for recommendation in (
                self.consumable_timing_policy.blind_clear_recommendations(state)
            ):
                # The Sun retains its separately validated multi-target escape path.
                # This integration covers the remaining deterministic B6/D5/D6 uses.
                if str(getattr(recommendation.consumable, "name", "")) == "The Sun":
                    continue

                action = recommendation.to_action()
                if action is None:
                    continue
                estimate = self._estimate_from_recommendation(
                    state,
                    action,
                    recommendation,
                )
                if estimate is None:
                    continue

                self._integrated_consumable_estimates[id(action)] = estimate
                return [*actions, action]

            return actions
        finally:
            self._active_hand_rules = previous_rules

    def pair_flush_discards(self, state):
        """Keep a pair and four matching suits with a live public flush out."""
        if (state.discards_remaining != 2 or len(state.hand) <= 5
                or has_masked_cards(state.hand) or has_masked_cards(state.deck)):
            return []
        rules = hand_rules_for_state(state)
        if rules.get("flush_size", 5) != 5:
            return []
        evaluator = self.evaluator.hand_evaluator
        pile = PublicDeckComposition.from_state(state)
        options = []
        for suit in ("Hearts", "Diamonds", "Clubs", "Spades"):
            suited = [c for c in state.hand if evaluator._matches_suit(c, suit, rules)]
            if len(suited) != 4 or not any(
                evaluator._matches_suit(sig, suit, rules) for sig, _ in pile.items()
            ):
                continue
            ranks = {c.rank for c in suited}
            if len(ranks) != 4:
                continue
            suited_ids = {id(c) for c in suited}
            for extra in state.hand:
                if id(extra) in suited_ids or extra.rank not in ranks or extra.enhancement == "Stone":
                    continue
                removed = [c for c in state.hand if id(c) not in suited_ids and c is not extra]
                if len(removed) <= self.action_generator.MAX_SELECTED_CARDS:
                    options.append(tuple(id(c) for c in removed))
        if not options:
            return []
        return [a for a in self.action_generator.generate_discard_actions(state)
                if tuple(id(c) for c in a.cards) in options and boss_play_action_is_legal(state, a)]

    def _include_straight_reserve(self, state, actions):
        """Keep an open-ended four-card straight option with two discards left."""
        rules = self._active_hand_rules
        if (state.discards_remaining != 2 or has_masked_cards(state.hand)
                or has_masked_cards(state.deck) or rules.get("shortcut")
                or rules.get("straight_size", 5) != 5):
            return actions
        ranks = self.evaluator.hand_evaluator.RANK_ORDER
        remaining = PublicDeckComposition.from_state(state)
        available = {ranks.get(sig.rank) for sig, _ in remaining.items()
                     if sig.enhancement != "Stone"}
        # An Ace completes 2-3-4-5 at the low end as well as 10-J-Q-K high.
        if ranks["A"] in available:
            available.add(1)
        seen = {self._action_identity(a) for a in actions if a.name == DISCARD_CARDS}
        options = []
        for action in self.action_generator.generate_discard_actions(state):
            if len(state.hand) - len(action.cards) != 4:
                continue
            kept = self._kept_cards(state.hand, action.cards)
            values = {ranks.get(c.rank) for c in kept if c.enhancement != "Stone"}
            if len(values) != 4 or None in values or max(values) - min(values) != 3:
                continue
            if min(values) - 1 not in available or max(values) + 1 not in available:
                continue
            if boss_play_action_is_legal(state, action):
                options.append(action)
        if not options:
            return actions
        best = min(options, key=lambda a: sum(self._cycle_cost(c) for c in a.cards))
        return actions if self._action_identity(best) in seen else [*actions, best]

    def _include_recovery_cycles(self, state, actions):
        """Admit one low-cost same-core play per missing replacement count."""
        if (state.hands_remaining != 2 or state.discards_remaining != 0
                or has_masked_cards(state.hand) or has_masked_cards(state.deck)):
            return actions
        plays = [a for a in actions if a.name == PLAY_CARDS]
        if not plays:
            return actions
        top = plays[0]
        hand = self._search_hand(top.cards)
        core = self._scoring_core(hand, top.cards)
        sizes = {len(a.cards) for a in plays if self._search_hand(a.cards) == hand
                 and self._scoring_core(hand, a.cards) == core}
        missing = set(range(len(core), self.action_generator.MAX_SELECTED_CARDS + 1)) - sizes
        if not missing:
            return actions
        variants = {}
        for candidate in visible_play_candidates(self.action_generator, state):
            if len(candidate.cards) not in missing or not boss_play_action_is_legal(state, candidate):
                continue
            if (self._search_hand(candidate.cards) != hand
                    or self._scoring_core(hand, candidate.cards) != core):
                continue
            cost = sum(self._cycle_cost(c) for c in candidate.cards if id(c) not in core)
            size = len(candidate.cards)
            if size not in variants or cost < variants[size][0]:
                variants[size] = cost, candidate
        return [*actions, *(variants[n][1] for n in sorted(variants))]

    def _child_play_candidates(self, state, play_limit: int):
        """Augment the bounded core child set with passive-rule made hands."""
        base = super()._child_play_candidates(state, play_limit)
        rules = dict(self._active_hand_rules or hand_rules_for_state(state))
        if not rules:
            return base

        hand = list(getattr(state, "hand", ()))
        if not hand:
            return base

        max_cards = min(self.action_generator.MAX_SELECTED_CARDS, len(hand))
        candidates = {self._action_identity(action): action for action in base}

        def add(cards) -> None:
            cards = list(cards)[:max_cards]
            if not cards:
                return
            action = BalatroAction(PLAY_CARDS, cards=cards)
            if not boss_play_action_is_legal(state, action):
                return
            candidates.setdefault(self._action_identity(action), action)

        straight = self._best_straight_cards(hand)
        add(straight)

        flush_cards = self.evaluator.hand_evaluator._flush_cards(hand, rules)
        flush_required = max(1, int(rules.get("flush_size", 5) or 5))
        flush_subset = self._best_flush_subset(
            flush_cards,
            flush_required,
            prefer=straight,
        )
        add(flush_subset)

        # A longer legal flush can still be useful as a cycling variant.
        if len(flush_cards) > flush_required:
            add(
                sorted(
                    flush_cards,
                    key=self._card_play_candidate_value,
                    reverse=True,
                )[:max_cards]
            )

        # Four Fingers permits the straight and flush components of a Straight
        # Flush to come from different four-card subsets of one <=5-card play.
        if straight and flush_subset:
            selected_ids = {id(card) for card in straight}
            selected_ids.update(id(card) for card in flush_subset)
            union = [card for card in hand if id(card) in selected_ids]
            if len(union) <= max_cards:
                add(union)

        # Also retain an ordinary same-suit/same-colour straight-flush candidate.
        if flush_cards:
            add(self._best_straight_cards(flush_cards))

        projection_limit = min(
            self._MAX_CHILD_PROJECTED_PLAYS,
            max(3, max(1, play_limit) * 3),
        )
        return sorted(
            candidates.values(),
            key=self._direct_child_play_priority,
            reverse=True,
        )[:projection_limit]

    def _direct_child_play_priority(self, action):
        # Root shortlist construction happens before the first search node is
        # consumed. Its passive-rule-aware hand evaluation is not free, especially
        # with enlarged hands, so it must obey the same wall-clock budget as the
        # later Joker-aware projections and recursive nodes.
        self._check_wall_clock_budget()
        hand = self._search_hand(action.cards)
        scoring = self.evaluator.scorer.scoring_cards(
            hand,
            action.cards,
            rules=self._active_hand_rules,
        )
        self._check_wall_clock_budget()
        visible_chips = sum(self._card_play_candidate_value(card) for card in scoring)
        return (
            self._HAND_STRENGTH.get(hand.value, -1),
            visible_chips,
            len(scoring),
            -len(action.cards),
        )

    def _best_straight_cards(self, cards):
        """Return one best visible straight under the active passive rules."""
        cards = list(cards or [])
        rules = self._active_hand_rules
        required = max(1, int(rules.get("straight_size", 5) or 5))
        if len(cards) < required:
            return []

        max_step = 2 if rules.get("shortcut") else 1
        best_by_rank: dict[str, object] = {}
        for card in cards:
            rank = str(getattr(card, "rank", ""))
            if rank not in self.evaluator.hand_evaluator.RANK_ORDER:
                continue
            current = best_by_rank.get(rank)
            if (
                current is None
                or self._card_play_candidate_value(card)
                > self._card_play_candidate_value(current)
            ):
                best_by_rank[rank] = card

        if len(best_by_rank) < required:
            return []

        best_combo = None
        best_key = None
        rank_order = self.evaluator.hand_evaluator.RANK_ORDER
        for ranks in combinations(best_by_rank, required):
            values = sorted(rank_order[rank] for rank in ranks)
            value_orders = [values]
            if "A" in ranks:
                value_orders.append(
                    sorted(1 if value == rank_order["A"] else value for value in values)
                )

            if not any(
                all(
                    1 <= current - previous <= max_step
                    for previous, current in zip(ordered, ordered[1:])
                )
                for ordered in value_orders
            ):
                continue

            combo = [best_by_rank[rank] for rank in ranks]
            key = (
                sum(self._card_play_candidate_value(card) for card in combo),
                sum(rank_order[str(card.rank)] for card in combo),
            )
            if best_key is None or key > best_key:
                best_key = key
                best_combo = combo

        if not best_combo:
            return []
        selected_ids = {id(card) for card in best_combo}
        return [card for card in cards if id(card) in selected_ids]

    def _diverse_play_beam(self, state, plays, limit: int):
        if limit <= 0 or not plays:
            return []

        ranked = sorted(
            plays,
            key=lambda action: self._play_priority(state, action),
            reverse=True,
        )
        top = ranked[0]
        chosen = [top]
        chosen_keys = {self._action_identity(top)}
        if len(chosen) >= limit:
            return chosen

        top_hand = self._search_hand(top.cards)
        top_core = self._scoring_core(top_hand, top.cards)
        max_cards = min(
            self.action_generator.MAX_SELECTED_CARDS,
            len(getattr(state, "hand", [])),
        )

        for amount in range(len(top.cards) + 1, max_cards + 1):
            variants = []
            for action in plays:
                if len(action.cards) != amount:
                    continue
                hand = self._search_hand(action.cards)
                if hand != top_hand:
                    continue
                if self._scoring_core(hand, action.cards) != top_core:
                    continue
                variants.append(action)

            if not variants:
                continue
            best = max(
                variants,
                key=lambda action: self._cycling_variant_priority(state, action),
            )
            key = self._action_identity(best)
            if key in chosen_keys:
                continue
            chosen.append(best)
            chosen_keys.add(key)
            if len(chosen) >= limit:
                return chosen

        for action in ranked:
            key = self._action_identity(action)
            if key in chosen_keys:
                continue
            chosen.append(action)
            chosen_keys.add(key)
            if len(chosen) >= limit:
                break
        return chosen

    def _cycling_variant_priority(self, state, action):
        kept = self._kept_cards(state.hand, action.cards)
        retained_structure = self.evaluator._retained_structure_value(kept)
        hand = self._search_hand(action.cards)
        scoring_ids = set(self._scoring_core(hand, action.cards))
        cycled = [card for card in action.cards if id(card) not in scoring_ids]
        cycle_cost = sum(self._cycle_cost(card) for card in cycled)
        return (
            retained_structure,
            -cycle_cost,
            self._play_priority(state, action),
        )

    def _scoring_core(self, hand, cards) -> tuple[int, ...]:
        scoring = self.evaluator.scorer.scoring_cards(
            hand,
            cards,
            rules=self._active_hand_rules,
        )
        return tuple(sorted(id(card) for card in scoring))

    def _search_hand(self, cards):
        return self.evaluator.hand_evaluator.evaluate(
            list(cards or []),
            rules=self._active_hand_rules,
        )

    def _best_flush_subset(self, cards, required: int, *, prefer=()):
        cards = list(cards or [])
        if len(cards) < required:
            return []

        preferred_ids = {id(card) for card in prefer}
        ranked = sorted(
            cards,
            key=lambda card: (
                id(card) in preferred_ids,
                self._card_play_candidate_value(card),
            ),
            reverse=True,
        )
        selected_ids = {id(card) for card in ranked[:required]}
        return [card for card in cards if id(card) in selected_ids]

    def _estimate_play(self, state, action: BalatroAction, depth: int) -> _ActionEstimate:
        """Project branch-specific held cards before public redraw outcomes."""
        projection = self.evaluator.project_play(state, action)
        total_value = self._zero_value()
        exact = projection.joker_projection_complete
        hands_after = max(0, int(getattr(state, "hands_remaining", 0)) - 1)
        target = self._target(state)
        projected_state = projection.state_after_scoring
        if projected_state is None:
            projected_state = deepcopy(state)

        if depth <= 1:
            for score_outcome in projection.outcomes:
                score_after = int(getattr(state, "score", 0)) + score_outcome.score
                outcome_state = self._score_outcome_state(
                    score_outcome,
                    projected_state,
                )
                value = self._terminal_play_outcome_value(
                    outcome_state,
                    score_after=score_after,
                    hands_after=hands_after,
                    clear=(target > 0 and score_after >= target),
                )
                total_value = total_value.plus(
                    value.weighted(score_outcome.probability)
                )
            return _ActionEstimate(action, total_value, exact)

        for score_outcome in projection.outcomes:
            outcome_state = self._score_outcome_state(
                score_outcome,
                projected_state,
            )
            score_after = int(getattr(state, "score", 0)) + score_outcome.score
            if target > 0 and score_after >= target:
                branch_state = deepcopy(outcome_state)
                branch_state.score = score_after
                branch_state.hands_remaining = hands_after
                total_value = total_value.plus(
                    self._terminal_value(branch_state, clear=True).weighted(
                        score_outcome.probability
                    )
                )
                continue

            if hands_after <= 0:
                branch_state = deepcopy(outcome_state)
                branch_state.score = score_after
                branch_state.hands_remaining = 0
                total_value = total_value.plus(
                    self._terminal_value(branch_state, clear=False).weighted(
                        score_outcome.probability
                    )
                )
                continue

            before = state.hand
            if self.projected_hand_slots and score_outcome.forced_discard_slots:
                removed = score_outcome.forced_discard_slots
                before = [card for i, card in enumerate(before) if i not in removed]
                if len(before) + len(removed) != len(state.hand):
                    raise ValueError("invalid forced discard positions")
            retained_cards = self._retained_cards(before, outcome_state.hand, action.cards)
            retained_state = deepcopy(outcome_state)
            retained_state.score = score_after
            retained_state.hands_remaining = hands_after
            retained_state.hand = list(retained_cards)
            draw_count = self._post_action_draw_count(
                outcome_state,
                retained_cards,
            )

            if draw_count <= 0:
                guaranteed_value = self._guaranteed_next_play_value(retained_state)
                if guaranteed_value is not None:
                    total_value = total_value.plus(
                        guaranteed_value.weighted(score_outcome.probability)
                    )
                    continue
                value, child_exact = self._best_value(retained_state, depth - 1)
                exact = exact and child_exact
                total_value = total_value.plus(
                    value.weighted(score_outcome.probability)
                )
                continue

            composition = PublicDeckComposition.from_state(outcome_state)
            draw_distribution = self.draw_outcomes.distribution(
                composition,
                draw_count,
            )
            exact = exact and draw_distribution.exact
            for draw_outcome in draw_distribution.outcomes:
                next_state = deepcopy(outcome_state)
                next_state.score = score_after
                next_state.hands_remaining = hands_after
                next_state.hand = list(retained_cards) + [
                    self.draw_outcomes.card_from_signature(signature)
                    for signature in draw_outcome.cards
                ]
                next_state.deck = self.draw_outcomes.remaining_cards(
                    composition,
                    draw_outcome,
                )
                value, child_exact = self._best_value(next_state, depth - 1)
                exact = exact and child_exact
                probability = score_outcome.probability * draw_outcome.probability
                total_value = total_value.plus(value.weighted(probability))

        return _ActionEstimate(action, total_value, exact)

    def _estimate_discard(
        self,
        state,
        action: BalatroAction,
        depth: int,
    ) -> _ActionEstimate:
        if int(getattr(state, "discards_remaining", 0)) <= 0:
            return _ActionEstimate(
                action,
                LiveBlindPlanValue(-1.0, 0.0, 0.0, 0.0, 0.0),
                True,
            )

        discard_state = self.discard_joker_projector.project(state, action.cards)
        discards_after = max(0, int(state.discards_remaining) - 1)
        kept = self._retained_cards(state.hand, discard_state.hand, action.cards)
        if depth <= 1:
            next_state = deepcopy(discard_state)
            next_state.discards_remaining = discards_after
            next_state.hand = list(kept)
            return _ActionEstimate(
                action,
                self._terminal_value(next_state, clear=False),
                True,
            )

        draw_count = self._post_action_draw_count(discard_state, kept)
        if draw_count <= 0:
            next_state = deepcopy(discard_state)
            next_state.discards_remaining = discards_after
            next_state.hand = list(kept)
            value, child_exact = self._best_value(next_state, depth - 1)
            return _ActionEstimate(action, value, child_exact)

        composition = PublicDeckComposition.from_state(discard_state)
        draw_distribution = self.draw_outcomes.distribution(
            composition,
            draw_count,
        )
        total_value = self._zero_value()
        exact = draw_distribution.exact

        for draw_outcome in draw_distribution.outcomes:
            next_state = deepcopy(discard_state)
            next_state.discards_remaining = discards_after
            next_state.hand = list(kept) + [
                self.draw_outcomes.card_from_signature(signature)
                for signature in draw_outcome.cards
            ]
            next_state.deck = self.draw_outcomes.remaining_cards(
                composition,
                draw_outcome,
            )
            value, child_exact = self._best_value(next_state, depth - 1)
            exact = exact and child_exact
            total_value = total_value.plus(
                value.weighted(draw_outcome.probability)
            )

        return _ActionEstimate(action, total_value, exact)

    def _post_action_draw_count(self, state, retained_cards) -> int:
        """Return the public draw rule after one Play/Discard transition."""
        if (
            str(getattr(state, "boss_name", "") or "") == "The Serpent"
            and not boss_blind_disabled_by_owned_jokers(state)
        ):
            return 3

        hand_size = max(0, int(getattr(state, "hand_size", 0) or 0))
        return max(0, hand_size - len(list(retained_cards or [])))

    def _retained_cards(self, before, projected, selected):
        """Retain projected effects while resolving selections on the original hand."""
        if not self.projected_hand_slots:
            # Historical v7 and book v1 rely on the original identity-based path.
            return self._remove_selected_cards(projected, selected)
        # Projection clones the hand in place order. New cards (e.g. DNA)
        # follow that prefix. Resolve the selection before crossing the copy.
        if len(projected) < len(before):
            raise ValueError("projected hand lost original slots")
        keys = [self._projection_card_identity(c) for c in before]
        chosen = {self._projection_card_identity(c) for c in selected}
        if len(set(keys)) != len(keys) or len(chosen) != len(selected) or not chosen.issubset(keys):
            raise ValueError("ambiguous projected hand selection")
        for original, copy in zip(before, projected):
            if getattr(original, "live_id", None) != getattr(copy, "live_id", None):
                raise ValueError("projected hand reordered live cards")
        return [c for i, c in enumerate(projected) if i >= len(keys) or keys[i] not in chosen]

    @classmethod
    def _remove_selected_cards(cls, source, selected) -> list:
        remaining = list(source or [])
        for card in list(selected or []):
            identity = cls._projection_card_identity(card)
            for index, candidate in enumerate(remaining):
                if cls._projection_card_identity(candidate) == identity:
                    del remaining[index]
                    break
        return remaining

    @staticmethod
    def _projection_card_identity(card):
        live_id = getattr(card, "live_id", None)
        if live_id is not None:
            return ("live", live_id)
        return ("object", id(card))

    def _estimate_action(self, state, action: BalatroAction, depth: int):
        if action.name != USE_CONSUMABLE:
            return super()._estimate_action(state, action, depth)

        estimate = self._integrated_consumable_estimates.get(id(action))
        if estimate is None:
            estimate = self._matching_integrated_estimate(state, action)
        if estimate is not None:
            self._consume_node()
            return estimate

        return super()._estimate_action(state, action, depth)

    def _matching_integrated_estimate(
        self,
        state,
        action: BalatroAction,
    ) -> _ActionEstimate | None:
        """Rebuild a cached estimate for confirmation/root-action evaluation."""
        for recommendation in self.consumable_timing_policy.blind_clear_recommendations(
            state
        ):
            if str(getattr(recommendation.consumable, "name", "")) == "The Sun":
                continue
            candidate = recommendation.to_action()
            if candidate is None:
                continue
            if candidate.target is not action.target:
                continue
            if self._selected_identity(candidate) != self._selected_identity(action):
                continue
            return self._estimate_from_recommendation(state, action, recommendation)
        return None

    @staticmethod
    def _selected_identity(action: BalatroAction) -> tuple[int, ...]:
        return tuple(sorted(id(card) for card in action.cards))

    @staticmethod
    def _estimate_from_recommendation(
        state,
        action: BalatroAction,
        recommendation,
    ) -> _ActionEstimate | None:
        after = recommendation.after_projection
        before = recommendation.before_projection
        if (
            before is None
            or after is None
            or not before.joker_projection_complete
            or not after.joker_projection_complete
            or before.clears_blind
            or not after.clears_blind
        ):
            return None

        return _ActionEstimate(
            action=action,
            value=LiveBlindPlanValue(
                clear_probability=1.0,
                expected_progress=1.0,
                expected_score=float(after.expected_projected_total),
                expected_hands_remaining=float(
                    max(0, int(getattr(state, "hands_remaining", 0)) - 1)
                ),
                expected_discards_remaining=float(
                    getattr(state, "discards_remaining", 0)
                ),
            ),
            exact=True,
        )
