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

        if not context.data.get("bus_advanced"):
            self.advance(context.data.get("scoring_cards", context.cards), context.data.get("hand_rules"))
        if context.score is not None:
            context.score.mult += self.mult
        return context

    def advance(self, scoring_cards, rules):
        # Only the physical Joker changes its counter, before copies score.
        faces = any(
            not getattr(card, "debuffed", False) and card_is_face(card, rules)
            for card in scoring_cards
        )
        self.mult = 0 if faces else self.mult + 1
