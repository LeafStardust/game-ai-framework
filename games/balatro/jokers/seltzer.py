from games.balatro.joker import Joker, JokerContext


class SeltzerJoker(Joker):

    def __init__(self):
        # The public observation and live adapter retain this field name.
        # Vanilla consumes it per hand, including a Boss-rejected hand.
        self.rounds_remaining = 10

    def apply(self, context: JokerContext) -> JokerContext:
        if self.rounds_remaining <= 0 or getattr(self, "debuffed", False):
            return context

        if context.trigger == "HAND_PLAYED":
            context.data["retrigger_played_cards"] = (
                context.data.get("retrigger_played_cards", 0) + 1
            )

        if context.trigger == "AFTER_HAND":
            self.rounds_remaining -= 1

        return context