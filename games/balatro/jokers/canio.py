from games.balatro.hand_rules import card_is_face
from games.balatro.joker import Joker, JokerContext


class CanioJoker(Joker):

    def __init__(self):
        self.x_mult = 1.0

    def on_faces_destroyed(self, count: int) -> None:
        self.x_mult += count

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        destroyed_cards = context.data.get("destroyed_cards", [])
        rules = context.data.get("hand_rules", {})
        faces_destroyed = sum(
            not getattr(card, "debuffed", False) and card_is_face(card, rules)
            for card in destroyed_cards
        )

        self.on_faces_destroyed(faces_destroyed)

        context.score.x_mult *= self.x_mult

        return context
