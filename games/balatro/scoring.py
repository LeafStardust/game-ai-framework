import random

from copy import copy
from dataclasses import dataclass

from games.balatro.hand import PokerHand
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.hand_rules import hand_rules_for_state
from games.balatro.joker import JokerContext
from games.balatro.jokers.green_joker import GreenJoker
from games.balatro.jokers.ice_cream import IceCreamJoker
from games.balatro.jokers.lucky_cat import LuckyCatJoker
from games.balatro.jokers.mime import MimeJoker
from games.balatro.jokers.raised_fist import RaisedFistJoker
from games.balatro.jokers.vampire import VampireJoker
from games.balatro.jokers.wee_joker import WeeJoker
from games.balatro.jokers.runner import RunnerJoker
from games.balatro.events import BalatroEvent, BalatroEventType


def apply_after_hand_jokers(state):
    """Decay each physical Ice Cream once after all scoring copies resolve."""
    for joker in getattr(state, "jokers", ()) or ():
        if type(joker) is IceCreamJoker and not getattr(joker, "debuffed", False):
            joker.apply(JokerContext(state=state, trigger="AFTER_HAND"))


def apply_before_score_jokers(
    scorer, hand, state, cards, active_jokers, *, hand_rules,
    first_hand=None, append_dna_copy=None, on_enhancement_removed=None,
):
    """Apply ordered HAND_PLAYED callbacks on the caller's branch-owned cards."""
    if not active_jokers:
        return {}
    all_scoring_cards = scorer.scoring_cards(hand, cards, rules=hand_rules)
    context = JokerContext(
        state=state,
        poker_hand=hand,
        cards=list(cards or []),
        trigger="HAND_PLAYED",
        data={
            "pre_score_scoring_cards": all_scoring_cards,
            "scoring_cards": [
                card for card in all_scoring_cards
                if not scorer.is_card_debuffed(card)
            ],
            "final_hand": int(getattr(state, "hands_remaining", 0) or 0) <= 1,
            "hand_rules": hand_rules,
        },
    )
    if first_hand is not None:
        context.data["first_hand"] = first_hand
    if any(type(joker) is VampireJoker for joker in active_jokers):
        # Keep the classified ranks and suits while scoring the changed cards.
        context.data["classified_cards"] = [copy(card) for card in context.cards]
    if any(type(joker) is RunnerJoker for joker in active_jokers):
        # Vanilla resolves poker-hand components before Joker callbacks can mutate cards.
        context.data["contains_straight"] = HandEvaluator().contains(
            context.cards, PokerHand.STRAIGHT, hand_rules
        )
    for joker in active_jokers:
        context = joker.apply(context)
        if on_enhancement_removed is not None and type(joker) is VampireJoker:
            changed = [card for card in all_scoring_cards if id(card) in context.data["vampired_cards"]]
            if changed:
                on_enhancement_removed(changed)
        if append_dna_copy is not None:
            for source in context.data.pop("dna_copy_sources", ()):
                append_dna_copy(source)
    return context.data


@dataclass
class HandScore:

    chips: int
    mult: int
    x_mult: float = 1.0
    scored_card_dollars: int = 0

    @property
    def total(self) -> int:
        return int(
            self.chips
            * self.mult
            * self.x_mult
        )


def has_observatory(state) -> bool:
    for voucher in getattr(state, "vouchers", ()) or ():
        identifiers = (
            voucher if isinstance(voucher, str) else "",
            getattr(voucher, "name", ""),
            getattr(voucher, "label", ""),
            getattr(voucher, "key", ""),
            type(voucher).__name__,
        )
        if any(str(value).lower() in {"v_observatory", "observatory", "observatoryvoucher"} for value in identifiers):
            return True
    return False


def _score_held_planets(score: HandScore, hand: PokerHand, state) -> HandScore:
    # state_events.lua 877-905 evaluates the consumable area after all Jokers.
    # card.lua 2295-2299 grants a single multiplier per matching Planet.
    if has_observatory(state):
        for planet in getattr(state, "consumables", ()) or ():
            if (
                getattr(planet, "category", "") == "PLANET"
                and str(getattr(planet, "hand_type", "")).upper().replace(" ", "_") == hand.value
                and not getattr(planet, "debuffed", False)
            ):
                score.x_mult *= 1.5
    return score


class BalatroScorer:

    SCORES = {
        PokerHand.HIGH_CARD: HandScore(5, 1),
        PokerHand.PAIR: HandScore(10, 2),
        PokerHand.TWO_PAIR: HandScore(20, 2),
        PokerHand.THREE_OF_A_KIND: HandScore(30, 3),
        PokerHand.STRAIGHT: HandScore(30, 4),
        PokerHand.FLUSH: HandScore(35, 4),
        PokerHand.FULL_HOUSE: HandScore(40, 4),
        PokerHand.FOUR_OF_A_KIND: HandScore(60, 7),
        PokerHand.STRAIGHT_FLUSH: HandScore(100, 8),
        PokerHand.FIVE_OF_A_KIND: HandScore(120, 12),
        PokerHand.FLUSH_HOUSE: HandScore(140, 14),
        PokerHand.FLUSH_FIVE: HandScore(160, 16),
    }

    RANK_CHIPS = {
        "2": 2,
        "3": 3,
        "4": 4,
        "5": 5,
        "6": 6,
        "7": 7,
        "8": 8,
        "9": 9,
        "10": 10,
        "J": 10,
        "Q": 10,
        "K": 10,
        "A": 11,
    }

    ON_SCORED_JOKER_CLASS_NAMES = frozenset(
        {
            "AncientJoker",
            "ArrowheadJoker",
            "BusinessCardJoker",
            "BloodstoneJoker",
            "EvenStevenJoker",
            "FibonacciJoker",
            "GluttonousJoker",
            "GreedyJoker",
            "LustyJoker",
            "OddToddJoker",
            "OnyxAgateJoker",
            "PhotographJoker",
            "ScaryFaceJoker",
            "ScholarJoker",
            "SmileyFaceJoker",
            "TheIdolJoker",
            "TribouletJoker",
            "WalkieTalkieJoker",
            "WeeJoker",
            "WrathfulJoker",
        }
    )

    ALSO_INDEPENDENT_JOKER_CLASS_NAMES = frozenset(
        {
            "WeeJoker",
        }
    )

    ON_HELD_JOKER_CLASS_NAMES = frozenset(
        {
            "BaronJoker",
            "ReservedParkingJoker",
            "RaisedFistJoker",
            "ShootTheMoonJoker",
        }
    )

    def is_card_debuffed(self, card) -> bool:
        """Return whether Balatro currently disables this card's effects.

        Live observation exposes the public per-card ``debuff`` flag. Debuffed
        cards retain rank/suit for poker-hand classification, but their chips,
        enhancement/edition effects and held-card effects do not contribute.
        """
        return bool(getattr(card, "debuffed", False))

    @staticmethod
    def _played_card_trigger_count(
        card, extra_retriggers: int = 0, by_card: dict[int, int] | None = None,
    ) -> int:
        """Return how many times one scored card resolves its scoring effects."""
        # Live projections can also attach this same count to a card.
        extra = by_card.get(id(card), 0) if by_card is not None else getattr(
            card, "_projection_extra_retriggers", 0
        )
        branch_retriggers = max(0, int(extra or 0))
        return (
            1
            + max(0, int(extra_retriggers))
            + branch_retriggers
            + (1 if getattr(card, "seal", None) == "Red" else 0)
        )

    @staticmethod
    def _held_card_trigger_count(card, extra_retriggers: int = 0) -> int:
        """Return held-in-hand activations for one public card."""
        return (
            1
            + max(0, int(extra_retriggers))
            + (1 if getattr(card, "seal", None) == "Red" else 0)
        )

    @staticmethod
    def _fold_x_mult(score: HandScore) -> None:
        """Commit XMult before a later additive Mult activation can resolve."""
        factor = float(score.x_mult)
        if factor != 1.0:
            score.mult *= factor
            score.x_mult = 1.0

    def _apply_card_modifiers(
        self,
        score: HandScore,
        cards,
        *,
        resolve_random_effects: bool = True,
        extra_retriggers: int = 0,
    ) -> None:

        for card in cards:

            if self.is_card_debuffed(card):
                continue

            for _ in range(
                self._played_card_trigger_count(card, extra_retriggers)
            ):
                self._apply_single_card_modifier(
                    score,
                    card,
                    resolve_random_effects=resolve_random_effects,
                )

    def _apply_single_card_modifier(
        self,
        score: HandScore,
        card,
        *,
        resolve_random_effects: bool = True,
    ) -> None:

        if card.enhancement == "Bonus":
            score.chips += 30

        elif card.enhancement == "Mult":
            score.mult += 4

        elif card.enhancement == "Glass":
            score.x_mult *= 2
            self._fold_x_mult(score)

        elif card.enhancement == "Stone":
            score.chips += 50

        elif (
            resolve_random_effects
            and card.enhancement == "Lucky"
            and random.random() < 0.2
        ):
            score.mult += 20

        if card.edition == "Foil":
            score.chips += 50

        elif card.edition == "Holographic":
            score.mult += 10

        elif card.edition == "Polychrome":
            score.x_mult *= 1.5
            self._fold_x_mult(score)

    @staticmethod
    def _apply_joker_pre_effect_edition(
        score: HandScore,
        joker,
    ) -> None:
        """Resolve Foil/Holographic before one Joker's independent effect."""
        edition = str(getattr(joker, "edition", "") or "").upper()
        if edition == "FOIL":
            score.chips += 50
        elif edition in {"HOLO", "HOLOGRAPHIC"}:
            score.mult += 10

    @staticmethod
    def _apply_joker_polychrome(
        score: HandScore,
        joker,
    ) -> None:
        """Resolve Polychrome after independent and on-other-Joker effects."""
        edition = str(getattr(joker, "edition", "") or "").upper()
        if edition == "POLYCHROME":
            score.x_mult *= 1.5

    def _apply_baseball_card_triggers(
        self,
        context: JokerContext,
        baseball_cards,
        other_joker,
    ) -> JokerContext:
        if not baseball_cards:
            return context

        other_context = JokerContext(
            state=context.state,
            score=context.score,
            poker_hand=context.poker_hand,
            cards=context.cards,
            held_cards=context.held_cards,
            trigger="OTHER_JOKER",
            event=context.event,
            data={**context.data, "other_joker": other_joker},
        )
        for baseball_card in baseball_cards:
            other_context = baseball_card.apply(other_context)
            self._fold_x_mult(other_context.score)
        context.score = other_context.score
        return context

    def _apply_scoring_card_phase(
        self,
        score: HandScore,
        hand: PokerHand,
        state,
        played_cards,
        scoring_cards,
        *,
        extra_retriggers: int = 0,
        resolve_random_effects: bool = True,
        context_data: dict | None = None,
    ) -> None:
        """Resolve scoring cards left-to-right, including on-scored Jokers."""
        active_scoring_cards = [
            card
            for card in scoring_cards
            if not self.is_card_debuffed(card)
        ]
        on_scored_jokers = []
        if state is not None:
            on_scored_jokers = [
                joker
                for joker in getattr(state, "jokers", [])
                # Only physical Cats accumulate growth. Copy proxies apply
                # the resulting multiplier during the independent Joker phase.
                if type(joker) is LuckyCatJoker and not getattr(joker, "debuffed", False)
                or (
                    type(joker).__name__ in self.ON_SCORED_JOKER_CLASS_NAMES
                    # A copied Wee Joker pays its source's Chips without growing it.
                    and (type(joker).__name__ != "WeeJoker" or type(joker) is WeeJoker)
                )
                or (
                    type(joker).__name__ in ("RoughGemJoker", "GoldenTicketJoker")
                    and (context_data or {}).get("defer_scored_dollars")
                )
                or (
                    type(joker).__name__ == "EightBallJoker"
                    and (context_data or {}).get("reserve_eight_ball_tarot") is not None
                )
            ]

        by_card = (context_data or {}).get("retrigger_by_card_id")
        normal = (context_data or {}).get("normal_probability", 1)
        lucky_roll = (context_data or {}).get("lucky_roll")
        if not on_scored_jokers:
            for card in active_scoring_cards:
                for _ in range(
                    self._played_card_trigger_count(card, extra_retriggers, by_card)
                ):
                    self._apply_scored_card_trigger(
                        score,
                        card,
                        resolve_random_effects=resolve_random_effects,
                        lucky_roll=lucky_roll,
                        normal=normal,
                    )
            return

        first_scoring_face_card = next(
            (
                card
                for card in active_scoring_cards
                if str(getattr(card, "rank", "")) in {"J", "Q", "K"}
            ),
            None,
        )

        for card in active_scoring_cards:
            trigger_count = self._played_card_trigger_count(card, extra_retriggers, by_card)
            for _ in range(trigger_count):
                lucky_triggered = self._apply_scored_card_trigger(
                    score,
                    card,
                    resolve_random_effects=resolve_random_effects,
                    lucky_roll=lucky_roll,
                    normal=normal,
                )

                card_data = dict(context_data or {})
                card_data.update(
                    {
                        "scoring_cards": [card],
                        "current_scoring_card": card,
                        "lucky_triggered": lucky_triggered,
                        "first_scoring_face_card": first_scoring_face_card,
                        "resolve_random_effects": resolve_random_effects,
                    }
                )
                context = JokerContext(
                    state=state,
                    score=score,
                    poker_hand=hand,
                    cards=list(played_cards or []),
                    held_cards=[],
                    trigger="CARD_SCORED",
                    data=card_data,
                )
                for joker in on_scored_jokers:
                    context = joker.apply(context)
                    self._fold_x_mult(context.score)

    def _apply_scored_card_trigger(self, score, card, *, resolve_random_effects, lucky_roll=None, normal=1):
        score.chips += self.card_chip_value(card)
        lucky_triggered = False
        if lucky_roll is not None and card.enhancement == "Lucky":
            if lucky_roll("lucky_mult") < normal / 5:
                score.mult += 20
                lucky_triggered = True
            if lucky_roll("lucky_money") < normal / 15:
                score.scored_card_dollars += 20
                lucky_triggered = True
            resolve_random_effects = False
        if getattr(card, "seal", None) == "Gold":
            score.scored_card_dollars += 3
        self._apply_single_card_modifier(score, card, resolve_random_effects=resolve_random_effects)
        return lucky_triggered

    def _apply_held_phase(
        self,
        score: HandScore,
        cards,
        state,
        *,
        extra_retriggers: int = 0,
        joker_data: dict | None = None,
    ) -> None:
        """Resolve public held-card scoring effects in Balatro activation order."""
        held_cards = list(cards or [])
        active_cards = [
            card
            for card in held_cards
            if not self.is_card_debuffed(card)
        ]
        jokers = getattr(state, "jokers", None)
        if isinstance(jokers, (list, tuple)) and not jokers:
            # Without held-card Jokers, rank ordering and JokerContext creation
            # are irrelevant. Steel remains an intrinsic held-card effect and
            # must still honor Red Seal and projected retriggers exactly.
            for card in active_cards:
                if getattr(card, "enhancement", None) != "Steel":
                    continue
                for _ in range(
                    self._held_card_trigger_count(card, extra_retriggers)
                ):
                    score.x_mult *= 1.5
                    self._fold_x_mult(score)
            return

        held_jokers = [
            joker
            for joker in jokers
            if type(joker).__name__ in self.ON_HELD_JOKER_CLASS_NAMES
        ]
        lowest = (
            RaisedFistJoker.lowest_held_target(held_cards)
            if any(type(joker).__name__ == "RaisedFistJoker" for joker in held_jokers)
            else None
        )

        for card in active_cards:
            trigger_count = self._held_card_trigger_count(
                card,
                extra_retriggers,
            )
            for _ in range(trigger_count):
                if getattr(card, "enhancement", None) == "Steel":
                    score.x_mult *= 1.5
                    self._fold_x_mult(score)

                if not held_jokers:
                    continue

                context = JokerContext(
                    state=state,
                    score=score,
                    cards=[],
                    held_cards=active_cards,
                    trigger="HELD_CARD",
                    data={
                        **(joker_data or {}),
                        "held_card": card,
                        "lowest_held_card": lowest,
                    },
                )
                for joker in held_jokers:
                    context = joker.apply(context)
                    self._fold_x_mult(context.score)

    def score(
        self,
        hand: PokerHand,
        state=None,
        cards=None,
        *,
        include_card_chips: bool = False,
        resolve_random_effects: bool = True,
        joker_data: dict | None = None,
    ) -> HandScore:

        base_score = self.SCORES[hand]
        hand_level = 1

        if state is not None:
            hand_levels = getattr(state, "hand_levels", {})
            hand_level = hand_levels.get(
                hand.value,
                hand_levels.get(hand, 1),
            )

        score = HandScore(
            base_score.chips,
            base_score.mult,
            base_score.x_mult,
        )

        if hand_level > 1:
            from games.balatro.planets import PLANET_CARDS

            planet = next(
                (
                    planet
                    for planet in PLANET_CARDS.values()
                    if planet.hand_type == hand.value
                ),
                None,
            )
            if planet is not None:
                score.chips += planet.chips * (hand_level - 1)
                score.mult += planet.mult * (hand_level - 1)

        played_cards = list(cards or [])
        context_data = dict(joker_data or {})
        rules = context_data.get("hand_rules")
        if rules is None:
            rules = hand_rules_for_state(state)
            context_data["hand_rules"] = rules
        scoring_cards = context_data.get("pre_score_scoring_cards")
        if scoring_cards is None:
            scoring_cards = self.scoring_cards(
                hand,
                played_cards,
                rules=rules,
            )
        jokers = getattr(state, "jokers", None)
        if jokers:
            green_jokers = [
                joker for joker in jokers
                if type(joker) is GreenJoker and not getattr(joker, "debuffed", False)
            ]
            apply_before_score_jokers(
                self, hand, state, played_cards, green_jokers, hand_rules=rules
            )
        played_card_retriggers = max(
            0,
            int(context_data.get("retrigger_played_cards", 0) or 0),
        )

        if include_card_chips:
            self._apply_scoring_card_phase(
                score,
                hand,
                state,
                played_cards,
                scoring_cards,
                extra_retriggers=played_card_retriggers,
                resolve_random_effects=resolve_random_effects,
                context_data=context_data,
            )
        else:
            self._apply_card_modifiers(
                score,
                played_cards,
                resolve_random_effects=resolve_random_effects,
            )

        if state is not None:
            held_cards = getattr(state, "hand", [])
            if include_card_chips and played_cards:
                played_identity = {id(card) for card in played_cards}
                held_cards = [
                    card
                    for card in held_cards
                    if id(card) not in played_identity
                ]

            mime_jokers = [joker for joker in jokers if type(joker).__name__ == MimeJoker.__name__] if jokers else ()
            if mime_jokers:
                context = JokerContext(state=state, trigger="HAND_PLAYED", data=context_data)
                for joker in mime_jokers:
                    context = joker.apply(context)
                context_data = context.data

            self._fold_x_mult(score)
            self._apply_held_phase(
                score,
                held_cards,
                state,
                joker_data=context_data,
                extra_retriggers=max(
                    0, int(context_data.get("retrigger_held_abilities", 0) or 0)
                ),
            )

            # The remaining context exists only for owned Joker evaluation.
            # An exact empty inventory can return after card and held-card
            # scoring without rebuilding hand-history context for an empty loop.
            if isinstance(jokers, (list, tuple)) and not jokers:
                return _score_held_planets(score, hand, state)

            # Flower Pot counts printed suits on debuffed scoring cards.
            context_data["pre_score_scoring_cards"] = scoring_cards
            context_data["scoring_cards"] = [
                card
                for card in scoring_cards
                if not self.is_card_debuffed(card)
            ]
            context_data.setdefault(
                "most_played_hands",
                self.most_played_hands(state),
            )

            context = JokerContext(
                state=state,
                score=score,
                poker_hand=hand,
                cards=context_data.get("classified_cards", played_cards),
                held_cards=held_cards,
                trigger="HAND_SCORED",
                event=BalatroEvent(
                    BalatroEventType.HAND_SCORED,
                    played_cards,
                ),
                data=context_data,
            )

            baseball_cards = [
                joker
                for joker in state.jokers
                if type(joker).__name__ == "BaseballCardJoker"
                and not bool(getattr(joker, "debuffed", False))
            ]
            for joker in jokers:
                class_name = type(joker).__name__
                joker_debuffed = bool(getattr(joker, "debuffed", False))
                if not joker_debuffed:
                    self._apply_joker_pre_effect_edition(context.score, joker)
                    if (
                        not include_card_chips
                        or class_name not in self.ON_SCORED_JOKER_CLASS_NAMES
                        or class_name in self.ALSO_INDEPENDENT_JOKER_CLASS_NAMES
                    ):
                        context = joker.apply(context)
                    self._fold_x_mult(context.score)

                # A debuffed Joker is mechanically inert, but it remains an
                # owned Joker with public rarity. Baseball Card still observes
                # that Uncommon metadata through its OTHER_JOKER interaction.
                context = self._apply_baseball_card_triggers(
                    context,
                    baseball_cards,
                    joker,
                )

                if not joker_debuffed:
                    self._apply_joker_polychrome(context.score, joker)
                    self._fold_x_mult(context.score)

            score = context.score
            apply_after_hand_jokers(state)

        return _score_held_planets(score, hand, state)

    @classmethod
    def most_played_hands(cls, state) -> set[PokerHand]:
        counts = getattr(state, "hand_play_counts", {})
        by_hand = {
            hand: int(counts.get(hand.value, counts.get(hand, 0)) or 0)
            for hand in PokerHand
        }
        maximum = max(by_hand.values(), default=0)
        if maximum <= 0:
            return set()
        return {
            hand
            for hand, count in by_hand.items()
            if count == maximum
        }

    @classmethod
    def card_chip_value(cls, card) -> int:
        permanent_bonus = int(getattr(card, "permanent_bonus", 0) or 0)
        if getattr(card, "enhancement", None) == "Stone":
            return permanent_bonus
        return (
            cls.RANK_CHIPS.get(str(getattr(card, "rank", "")), 0)
            + permanent_bonus
        )

    @classmethod
    def scoring_cards(
        cls,
        hand: PokerHand,
        cards,
        rules: dict | None = None,
    ) -> list:
        """Return Joker-aware scoring-card membership for one recognized hand."""
        return HandEvaluator().scoring_cards(
            hand,
            list(cards or []),
            rules=rules,
        )
