from games.balatro.events import BalatroEventType
from games.balatro.joker import Joker, JokerContext


class HitTheRoadJoker(Joker):

    def __init__(self):
        self.x_mult = 1.0

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger == "ROUND_ENDED" or (
            context.event is not None and context.event.type == BalatroEventType.ROUND_ENDED
        ):
            self.x_mult = 1.0
            return context
        if context.event is not None:
            if context.event.type == BalatroEventType.CARDS_DISCARDED:
                discarded_cards = context.event.cards or []

                self.x_mult += sum(
                    not bool(getattr(card, "is_stone", False))
                    and getattr(card, "enhancement", None) != "Stone"
                    and not getattr(card, "debuffed", False)
                    and card.rank == "J"
                    for card in discarded_cards
                ) * 0.5

                return context

        if context.score is not None:
            context.score.x_mult *= self.x_mult

        return context