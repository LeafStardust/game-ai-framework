from __future__ import annotations

from time import perf_counter

from games.balatro.actions import (
    BalatroAction,
    DISCARD_CARDS,
    PLAY_CARDS,
    USE_CONSUMABLE,
)
from games.balatro.blinds.blind import BlindType
from games.balatro.live.blind_clear_planner import (
    LiveBlindClearPlanner,
    PlannerSearchBudgetExceeded,
    _ActionEstimate,
)
from games.balatro.live.boss_blind_integration import (
    BossAwareLiveHandDecisionEvaluator,
    boss_play_action_is_legal,
)
from games.balatro.live.consumable_escape import SunConsumableEscapePlanner
from games.balatro.live.hand_decision import has_masked_cards, visible_play_candidates


def _open_consumable_slots(state) -> int:
    return max(
        0,
        int(getattr(state, "consumable_slots", 0) or 0)
        - len(getattr(state, "consumables", ()) or ()),
    )


def _eligible_purple_cards(state, cards) -> tuple:
    if _open_consumable_slots(state) <= 0:
        return ()
    return tuple(
        card
        for card in tuple(cards or ())
        if not bool(getattr(card, "debuffed", False))
        and str(getattr(card, "seal", "") or "").upper() == "PURPLE"
    )


def _purple_generation_count(state, action) -> int:
    room = _open_consumable_slots(state)
    if room <= 0:
        return 0
    return min(room, len(_eligible_purple_cards(state, getattr(action, "cards", ()))))


class D1LiveBlindClearPlanner(LiveBlindClearPlanner):
    """D1-specific expectimax beam that preserves redraw-size diversity.

    The generic live planner ranks candidates by immediate scoring/retained
    structure and then truncates. That is useful as a broad default, but D1 needs
    to compare strategically distinct ways of spending a hand or discard.

    For Play, keep the best immediate play and reserve larger variants that use
    the same scoring core while cycling extra non-scoring cards. For Discard,
    reserve the best candidate for each redraw size before filling remaining beam
    slots by the generic priority. Beam widths therefore stay bounded while D1
    sees materially different actions instead of near-duplicates.

    A literal guaranteed immediate blind clear is terminal for D1. Root admission
    detects that case from deterministic public scoring without launching full Joker
    projection before node accounting. Joker-aware clear probability remains
    authoritative once admitted candidates enter the actual bounded search.

    Root Play candidates preserve broad visible coverage through a cheap structural
    pre-beam. Recursive hypothetical states construct an even smaller deterministic
    public-state-only candidate set directly from the visible hand. Hidden draw order
    is never used.

    Validated boss-blind mechanics are supplied through the shared boss integration
    layer. Root and recursive Play candidates therefore obey the same legality
    rules, while score projection can dispatch to a boss-specific evaluator without
    changing the D1 search algorithm itself.

    The already-validated deterministic The Sun escape path is admitted at the
    root only when it proves an exact guaranteed clear. The action itself spends no
    hand/discard; execution therefore uses the consumable and then re-observes so D1
    can choose the first real Play/Discard from the transformed checkpoint. Boss
    blinds are excluded here because the standalone Sun escape scorer is deliberately
    boss-agnostic; boss-aware consumable planning must not claim exactness by accident.
    """

    _HAND_STRENGTH = {
        "HIGH_CARD": 0,
        "PAIR": 1,
        "TWO_PAIR": 2,
        "THREE_OF_A_KIND": 3,
        "STRAIGHT": 4,
        "FLUSH": 5,
        "FULL_HOUSE": 6,
        "FOUR_OF_A_KIND": 7,
        "STRAIGHT_FLUSH": 8,
    }
    _MAX_CHILD_PROJECTED_PLAYS = 6
    _MAX_ROOT_PROJECTED_PLAYS = 24
    _SUN_ROOT_PROOF_SECONDS = 0.75

    def __init__(self, *args, root_play_preference=None, final_singles=False, **kwargs):
        self.final_singles = final_singles
        self.root_play_preference = root_play_preference
        if kwargs.get("evaluator") is None:
            kwargs["evaluator"] = BossAwareLiveHandDecisionEvaluator()
        super().__init__(*args, **kwargs)
        self._play_projection_cache: dict[tuple[int, ...], object] = {}
        self._consumable_estimate_cache: dict[int, _ActionEstimate] = {}
        self.play_projections_evaluated = 0

    def reset_search_stats(self) -> None:
        super().reset_search_stats()
        self._play_projection_cache.clear()
        self._consumable_estimate_cache.clear()
        self.play_projections_evaluated = 0

    def _check_wall_clock_budget(self) -> None:
        if self.deadline is not None and perf_counter() >= self.deadline:
            raise PlannerSearchBudgetExceeded(
                "live blind planner search exceeded wall-clock budget"
            )

    def _play_projection(self, state, action):
        key = self._action_identity(action)
        cached = self._play_projection_cache.get(key)
        if cached is not None:
            return cached

        self._check_wall_clock_budget()
        projection = self.evaluator.project_play(state, action)
        # A single projection can itself be expensive. Re-check immediately on
        # return so no additional planner work occurs after the shared deadline.
        self._check_wall_clock_budget()
        self._play_projection_cache[key] = projection
        self.play_projections_evaluated += 1
        return projection

    def _play_priority(self, state, action):
        projection = self._play_projection(state, action)
        selected_gold = sum(1 for card in action.cards if self._active_gold(card))
        return (
            projection.clear_probability,
            projection.expected_hand_score,
            projection.hand_score,
            -len(action.cards),
            -selected_gold,
        )

    def _estimate_action(self, state, action: BalatroAction, depth: int):
        if action.name != USE_CONSUMABLE:
            return super()._estimate_action(state, action, depth)

        self._consume_node()
        estimate = self._consumable_estimate_cache.get(id(action))
        if estimate is None:
            raise ValueError("D1 consumable candidate is missing its validated estimate")
        return estimate

    def _include_final_singles(self, state, plays, limit):
        """Keep visible single-card scoring options on the last available play."""
        if (not self.final_singles or limit <= 0 or state.hands_remaining != 1
                or state.discards_remaining != 0 or has_masked_cards(state.hand)):
            return plays
        result = list(plays)
        seen = {id(a.cards[0]) for a in result if len(a.cards) == 1}
        for card in state.hand:
            if id(card) in seen:
                continue
            action = BalatroAction(PLAY_CARDS, cards=[card])
            if boss_play_action_is_legal(state, action):
                result.append(action)
        return result

    def _candidate_actions(
        self,
        state,
        *,
        allow_discards: bool,
        play_width: int | None = None,
        discard_width: int | None = None,
    ):
        play_limit = self.play_width if play_width is None else int(play_width)
        discard_limit = (
            self.discard_width if discard_width is None else int(discard_width)
        )

        previous_cache = self._play_projection_cache
        self._play_projection_cache = {}
        try:
            root_beam = self.nodes_evaluated == 0
            if root_beam:
                plays = self._root_play_candidates(state, play_limit)
                # Root admission must stay outside expensive Joker-aware projection.
                # Literal public scoring can safely identify a subset of guaranteed
                # clears; all other candidates are merely shortlisted here and get
                # authoritative projection only after a planner node is consumed.
                root_records = [
                    (self._root_play_priority(state, action), action)
                    for action in plays
                ]
                root_records.sort(key=lambda item: item[0], reverse=True)
                literal_clears = [
                    action for key, action in root_records if float(key[0]) >= 1.0
                ]
                if literal_clears:
                    return self._include_final_singles(state, literal_clears[:max(0, play_limit)], play_limit)
                ranked_plays = [
                    action for _, action in root_records[: max(0, play_limit)]
                ]
                # A plan may reserve only the last slot, from legal root plays.
                if self.root_play_preference is not None and 1 < play_limit < len(root_records):
                    ordered = tuple(action for _, action in root_records)
                    preferred = self.root_play_preference(state, ordered)
                    if preferred is not None:
                        if not any(preferred is a for a in ordered):
                            raise ValueError("root preference returned a noncandidate")
                        if not any(preferred is a for a in ranked_plays):
                            ranked_plays[-1] = preferred
                ranked_plays = self._include_final_singles(state, ranked_plays, play_limit)
            else:
                plays = self._child_play_candidates(state, play_limit)
                plays = self._include_final_singles(state, plays, play_limit)
                guaranteed_clears = [
                    action
                    for action in plays
                    if self._play_projection(state, action).clears_blind
                ]
                if guaranteed_clears:
                    return sorted(
                        guaranteed_clears,
                        key=lambda action: self._play_priority(state, action),
                        reverse=True,
                    )[: max(0, play_limit)]
                ranked_plays = self._diverse_play_beam(
                    state,
                    plays,
                    play_limit,
                )

            consumable_action = (
                self._guaranteed_sun_action(state) if root_beam else None
            )

            if (
                not allow_discards
                or discard_limit <= 0
                or int(getattr(state, "discards_remaining", 0)) <= 0
            ):
                if consumable_action is not None:
                    return ranked_plays + [consumable_action]
                return ranked_plays

            if root_beam:
                discards = self.action_generator.generate_discard_actions(state)
                ranked_discards = self._projection_free_discard_reserve(
                    state,
                    discards,
                    limit=discard_limit,
                )
            else:
                discards = self._child_discard_candidates(state)
                ranked_discards = self._diverse_discard_beam(
                    state,
                    discards,
                    discard_limit,
                )
            result = ranked_plays + ranked_discards
            if consumable_action is not None:
                result.append(consumable_action)
            return result
        finally:
            self._play_projection_cache = previous_cache

    def _root_play_candidates(self, state, play_limit: int):
        """Cheaply pre-beam exhaustive visible root plays before full projection."""
        plays = [
            action
            for action in visible_play_candidates(self.action_generator, state)
            if boss_play_action_is_legal(state, action)
        ]
        if has_masked_cards(state.hand):
            # Filter before pre-ranking. Child hand construction assumes known
            # ranks and could otherwise reintroduce a fictitious matching set.
            if not plays:
                raise ValueError("no visible Play is available for score projection")
            return plays
        if len(plays) <= self._MAX_ROOT_PROJECTED_PLAYS:
            return plays

        ranked = sorted(
            plays,
            key=self._direct_child_play_priority,
            reverse=True,
        )
        chosen: dict[tuple[int, ...], BalatroAction] = {}

        def add(action) -> None:
            if action is not None:
                chosen.setdefault(self._action_identity(action), action)

        top_count = min(
            self._MAX_ROOT_PROJECTED_PLAYS,
            max(12, max(1, play_limit) * 3),
        )
        for action in ranked[:top_count]:
            add(action)

        max_cards = min(
            self.action_generator.MAX_SELECTED_CARDS,
            len(getattr(state, "hand", [])),
        )
        for amount in range(1, max_cards + 1):
            same_size = [action for action in plays if len(action.cards) == amount]
            if same_size:
                add(max(same_size, key=self._direct_child_play_priority))

        for action in self._child_play_candidates(state, max(play_limit, 1)):
            add(action)

        return sorted(
            chosen.values(),
            key=self._direct_child_play_priority,
            reverse=True,
        )[: self._MAX_ROOT_PROJECTED_PLAYS]

    def _guaranteed_sun_action(self, state) -> BalatroAction | None:
        blind = getattr(state, "blind", None)
        if getattr(blind, "type", None) == BlindType.BOSS:
            return None

        consumables = list(getattr(state, "consumables", ()))
        if not any(getattr(item, "name", None) == "The Sun" for item in consumables):
            return None

        # The Sun is an optional exact-clear candidate, not the root search itself.
        # Give its proof a bounded slice of the shared wall-clock budget so a hard
        # target cannot consume the entire deadline before D1 admits its first
        # ordinary Play/Discard node.
        sun_deadline = None
        if self.deadline is not None:
            sun_deadline = min(self.deadline, perf_counter() + self._SUN_ROOT_PROOF_SECONDS)

        try:
            recommendation = SunConsumableEscapePlanner(
                horizon=self.horizon,
                play_width=max(1, self.play_width),
                discard_width=max(0, self.discard_width),
                child_play_width=max(1, self.child_play_width),
                child_discard_width=max(0, self.child_discard_width),
                max_nodes=(self.max_nodes if self.max_nodes is not None else 10000),
                deadline=sun_deadline,
            ).plan(state)
        except RuntimeError:
            return None

        if not recommendation.guaranteed_clear:
            return None

        action = BalatroAction(
            USE_CONSUMABLE,
            cards=[state.hand[index] for index in recommendation.target_indices],
            target=consumables[recommendation.consumable_index],
        )
        self._consumable_estimate_cache[id(action)] = _ActionEstimate(
            action=action,
            value=recommendation.plan.value,
            exact=True,
        )
        return action

    def _child_play_candidates(self, state, play_limit: int):
        """Construct a bounded strategic child Play set without subset scans."""
        hand = list(getattr(state, "hand", ()))
        if not hand:
            return []

        max_cards = min(self.action_generator.MAX_SELECTED_CARDS, len(hand))
        candidates: dict[tuple[int, ...], BalatroAction] = {}

        def add(cards) -> None:
            cards = list(cards)[:max_cards]
            if not cards:
                return
            action = BalatroAction(PLAY_CARDS, cards=cards)
            if not boss_play_action_is_legal(state, action):
                return
            candidates.setdefault(self._action_identity(action), action)

        high_cards = sorted(hand, key=self._card_play_candidate_value, reverse=True)
        for amount in range(1, max_cards + 1):
            add(high_cards[:amount])

        by_rank: dict[str, list] = {}
        by_suit: dict[str, list] = {}
        for card in hand:
            by_rank.setdefault(str(getattr(card, "rank", "")), []).append(card)
            by_suit.setdefault(str(getattr(card, "suit", "")), []).append(card)

        rank_groups = sorted(
            by_rank.values(),
            key=lambda cards: (
                len(cards),
                sum(self._card_play_candidate_value(c) for c in cards),
            ),
            reverse=True,
        )
        for cards in rank_groups:
            if len(cards) >= 2:
                add(sorted(cards, key=self._card_play_candidate_value, reverse=True)[:4])

        pairs = [cards for cards in rank_groups if len(cards) >= 2]
        triples = [cards for cards in rank_groups if len(cards) >= 3]
        if len(pairs) >= 2:
            add(pairs[0][:2] + pairs[1][:2])
        if triples:
            pair = next((cards for cards in pairs if cards is not triples[0]), None)
            if pair is not None:
                add(triples[0][:3] + pair[:2])

        for cards in by_suit.values():
            if len(cards) >= 5:
                add(sorted(cards, key=self._card_play_candidate_value, reverse=True)[:5])

        add(self._best_straight_cards(hand))
        for cards in by_suit.values():
            add(self._best_straight_cards(cards))

        projection_limit = min(
            self._MAX_CHILD_PROJECTED_PLAYS,
            max(3, max(1, play_limit) * 3),
        )
        ranked = sorted(
            candidates.values(),
            key=self._direct_child_play_priority,
            reverse=True,
        )
        return ranked[:projection_limit]

    def _child_discard_candidates(self, state):
        """Construct bounded redraw-size candidates and preserve Purple-Seal triggers."""
        hand = list(getattr(state, "hand", ()))
        if not hand:
            return []
        max_cards = min(self.action_generator.MAX_SELECTED_CARDS, len(hand))
        low_cards = sorted(hand, key=self._card_visible_value)
        candidates = [
            BalatroAction(DISCARD_CARDS, cards=low_cards[:amount])
            for amount in range(1, max_cards + 1)
        ]

        purple_cards = _eligible_purple_cards(state, hand)
        if not purple_cards:
            return candidates

        seen = {self._action_identity(action) for action in candidates}
        for card in purple_cards:
            action = BalatroAction(DISCARD_CARDS, cards=[card])
            key = self._action_identity(action)
            if key in seen:
                continue
            candidates.append(action)
            seen.add(key)
        return candidates

    def _direct_child_play_priority(self, action):
        hand = self.evaluator.hand_evaluator.evaluate(action.cards)
        scoring = self.evaluator.scorer.scoring_cards(hand, action.cards)
        visible_chips = sum(self._card_play_candidate_value(card) for card in scoring)
        return (
            self._HAND_STRENGTH.get(hand.value, -1),
            visible_chips,
            len(scoring),
            -len(action.cards),
        )

    def _best_straight_cards(self, cards):
        best_by_value = {}
        for card in cards:
            value = self.evaluator.RANK_ORDER.get(str(getattr(card, "rank", "")))
            if value is None:
                continue
            current = best_by_value.get(value)
            if (
                current is None
                or self._card_play_candidate_value(card)
                > self._card_play_candidate_value(current)
            ):
                best_by_value[value] = card

        sequences = ([14, 5, 4, 3, 2],) + tuple(
            list(range(high, high - 5, -1)) for high in range(14, 5, -1)
        )
        for sequence in sequences:
            if all(value in best_by_value for value in sequence):
                return [best_by_value[value] for value in sequence]
        return []

    def _card_visible_value(self, card) -> float:
        value = float(self.evaluator.scorer.card_chip_value(card))
        if getattr(card, "enhancement", None):
            value += 30.0
        if getattr(card, "edition", None):
            value += 25.0
        if getattr(card, "seal", None):
            value += 20.0
        return value

    def _card_play_candidate_value(self, card) -> float:
        value = self._card_visible_value(card)
        enhancement = str(getattr(card, "enhancement", "") or "")
        seal = str(getattr(card, "seal", "") or "")
        if enhancement in {"Steel", "Gold"}:
            value -= 80.0
        if seal == "Blue":
            value -= 45.0
        elif seal == "Purple":
            value -= 30.0
        return value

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

        top_hand = self.evaluator.hand_evaluator.evaluate(top.cards)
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
                hand = self.evaluator.hand_evaluator.evaluate(action.cards)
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

    def _diverse_discard_beam(self, state, discards, limit: int):
        if limit <= 0 or not discards:
            return []

        ranked = sorted(
            discards,
            key=lambda action: self._discard_priority(state, action),
            reverse=True,
        )
        max_cards = min(
            self.action_generator.MAX_SELECTED_CARDS,
            len(getattr(state, "hand", [])),
        )

        per_size = []
        for amount in range(1, max_cards + 1):
            same_size = [action for action in discards if len(action.cards) == amount]
            if not same_size:
                continue
            per_size.append(
                max(
                    same_size,
                    key=lambda action: self._discard_priority(state, action),
                )
            )
        per_size.sort(
            key=lambda action: self._discard_priority(state, action),
            reverse=True,
        )
        chosen = per_size[:limit]
        chosen_keys = {self._action_identity(action) for action in chosen}

        if (
            limit >= 2
            and _open_consumable_slots(state) > 0
            and not any(_purple_generation_count(state, action) > 0 for action in chosen)
        ):
            purple = [
                action
                for action in discards
                if _purple_generation_count(state, action) > 0
            ]
            if purple:
                candidate = max(
                    purple,
                    key=lambda action: (
                        _purple_generation_count(state, action),
                        self._discard_priority(state, action),
                        -len(getattr(action, "cards", ()) or ()),
                    ),
                )
                key = self._action_identity(candidate)
                if key not in chosen_keys:
                    if len(chosen) < limit:
                        chosen.append(candidate)
                    elif chosen:
                        removed = chosen[-1]
                        chosen_keys.discard(self._action_identity(removed))
                        chosen[-1] = candidate
                    chosen_keys.add(key)

        if len(chosen) >= limit:
            return chosen[:limit]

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
        hand = self.evaluator.hand_evaluator.evaluate(action.cards)
        scoring_ids = set(self._scoring_core(hand, action.cards))
        cycled = [card for card in action.cards if id(card) not in scoring_ids]
        cycle_cost = sum(self._cycle_cost(card) for card in cycled)
        return (
            retained_structure,
            -cycle_cost,
            self._play_priority(state, action),
        )

    def _scoring_core(self, hand, cards) -> tuple[int, ...]:
        scoring = self.evaluator.scorer.scoring_cards(hand, cards)
        return tuple(sorted(id(card) for card in scoring))

    def _cycle_cost(self, card) -> float:
        cost = float(self.evaluator.scorer.card_chip_value(card))
        enhancement = getattr(card, "enhancement", None)
        edition = getattr(card, "edition", None)
        seal = getattr(card, "seal", None)
        if enhancement:
            cost += 30.0
        if enhancement in {"Steel", "Gold"}:
            cost += 30.0
        if edition:
            cost += 25.0
        if seal:
            cost += 20.0
        return cost

    @staticmethod
    def _action_identity(action) -> tuple[int, ...]:
        return tuple(sorted(id(card) for card in action.cards))
