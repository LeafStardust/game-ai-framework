from games.balatro.events import BalatroEventType
from games.balatro.hand_rules import card_is_face
from games.balatro.joker import Joker, JokerContext


class RideTheBusJoker(Joker):
    mechanics = frozenset({"no_face_play_scaling"})

    def __init__(self):
        self.mult = 0

    def apply(
        self,
        context: JokerContext
    ) -> JokerContext:

        if context.event is None:
            return context

        if context.event.type != BalatroEventType.HAND_SCORED:
            return context

        scoring_cards = context.data.get("scoring_cards", context.cards)
        has_face_card = any(
            card_is_face(card, context.data.get("hand_rules"))
            for card in scoring_cards
        )

        if has_face_card:
            self.mult = 0
        else:
            self.mult += 1

        if context.score is not None:
            context.score.mult += self.mult

        return context
