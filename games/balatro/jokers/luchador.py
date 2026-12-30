from games.balatro.blinds.blind import BlindType
from games.balatro.joker import Joker, JokerContext


class LuchadorJoker(Joker):

    def apply(self, context: JokerContext) -> JokerContext:
        blind = getattr(context.state, "blind", None)
        if (
            context.trigger == "SOLD" and context.data.get("sold_joker") is self
            and getattr(blind, "type", None) is BlindType.BOSS
            and not blind.disabled and not getattr(self, "debuffed", False)
        ):
            context.data["boss_blind_disabled"] = True

        return context