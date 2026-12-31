from games.balatro.hand import PokerHand
from games.balatro.hand_evaluator import HandEvaluator
from games.balatro.joker import Joker, JokerContext


class SuperpositionJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "HAND_SCORED":
            return context

        rules = context.data.get("hand_rules", {})
        cards = list(context.cards or [])
        evaluator = HandEvaluator()
        contains_straight = evaluator.contains(cards, PokerHand.STRAIGHT, rules=rules)

        if contains_straight:
            scoring = context.data.get("pre_score_scoring_cards")
            if scoring is None:
                scoring = evaluator.scoring_cards(PokerHand.STRAIGHT, cards, rules=rules)
            has_ace = any(card.has_rank("A") for card in scoring)
        else:
            # The build analyzer varies the printed rank independently of a
            # supplied hand label. Runtime scoring always supplies hand rules.
            if "hand_rules" in context.data or context.poker_hand != PokerHand.STRAIGHT:
                return context
            has_ace = any(getattr(card, "rank", None) == "A" for card in cards)

        if not has_ace:
            return context

        # Category marker only; live projection resolves random identity separately.
        context.data.setdefault("created_consumables", []).append("Tarot")
        return context
