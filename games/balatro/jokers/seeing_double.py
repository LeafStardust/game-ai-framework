from games.balatro.hand_rules import card_matches_suit
from games.balatro.joker import Joker, JokerContext


class SeeingDoubleJoker(Joker):

    SUIT_ORDER = ("Clubs", "Diamonds", "Spades", "Hearts")

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context

        rules = context.data.get("hand_rules", {})
        scoring_cards = list(context.data.get("scoring_cards", context.cards))

        # A natural black card can fill two suits under Smeared. A Wild
        # claims exactly one missing suit, after all natural assignments.
        suits = {
            suit for card in scoring_cards if getattr(card, "enhancement", None) != "Wild"
            for suit in self.SUIT_ORDER if card_matches_suit(card, suit, rules)
        }
        for card in scoring_cards:
            if getattr(card, "enhancement", None) == "Wild":
                for suit in self.SUIT_ORDER:
                    if suit not in suits and card_matches_suit(card, suit, rules):
                        suits.add(suit)
                        break
        if "Clubs" in suits and len(suits) > 1:
            context.score.x_mult *= 2
        return context
