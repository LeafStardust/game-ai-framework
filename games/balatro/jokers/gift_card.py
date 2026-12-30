from games.balatro.joker import Joker, JokerContext


class GiftCardJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        if context.trigger != "ROUND_ENDED":
            return context

        # The headless inventory includes immutable consumables. Report the
        # increment once so its owner can reprice and replace them in order.
        amount = 1
        context.data["gift_bonus"] = context.data.get("gift_bonus", 0) + amount
        for card in context.data.get("owned_cards", []):
            card.sell_value = getattr(card, "sell_value", 0) + amount

        return context