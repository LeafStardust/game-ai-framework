from games.balatro.deck_rules import starting_deck_size_for_name
from games.balatro.joker import Joker, JokerContext
from games.balatro.mechanics import DECK_THIN_PAYOFF


class ErosionJoker(Joker):

    mechanics = frozenset({DECK_THIN_PAYOFF})

    @staticmethod
    def missing_card_count(state) -> int | None:
        owned_deck = getattr(state, "owned_deck", None)
        target_size = starting_deck_size_for_name(getattr(state, "deck_name", None))
        if owned_deck is None or target_size is None:
            return None
        return max(target_size - len(owned_deck), 0)

    def apply(self, context: JokerContext) -> JokerContext:
        if context.score is None:
            return context
        missing = self.missing_card_count(context.state)
        if missing is not None:
            context.score.mult += missing * 4
        return context
