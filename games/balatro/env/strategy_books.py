"""Human-authored Red/White plans. Track visible pieces independently of scoring."""

from __future__ import annotations

from dataclasses import dataclass

from games.balatro.bonds.ids import BOND_ID_SET
from games.balatro.env.observation_encoding import JOKER_CENTER_KEYS, _joker_center
from games.balatro.env.public_observation import _amber_order_is_hidden
from games.balatro.hand_rules import card_is_face, hand_rules_for_state


@dataclass(frozen=True)
class Build:
    key: str
    name: str
    # One slot per role. Any one listed center satisfies that role.
    required: tuple[tuple[str, ...], ...]
    optional: tuple[tuple[str, ...], ...]
    bonds: tuple[str, ...]
    target: str
    instruction: str
    order: tuple[str, str] | None = None

    def __post_init__(self):
        groups = self.required + self.optional
        pieces = [piece for group in groups for piece in group]
        if not self.required or not all(groups) or len(set(pieces)) != len(pieces):
            raise ValueError("each build role needs distinct options")
        if not set(pieces).issubset(JOKER_CENTER_KEYS) or not set(self.bonds).issubset(BOND_ID_SET):
            raise ValueError("unknown Joker or Bond")
        if self.order and not all((piece,) in self.required for piece in self.order):
            raise ValueError("ordered components must be required")


COPY = ("j_blueprint", "j_brainstorm")
BOOKS = (
    Build("photo_chad", "Photograph + Hanging Chad",
          (("j_photograph",), ("j_hanging_chad",)), (("j_sock_and_buskin",), COPY),
          ("face_cards", "played_retrigger"), "faces",
          "Put a scoring face first. Glass can strengthen it but can break."),
    Build("royal_replay", "Triboulet + royal retriggers",
          (("j_triboulet",), ("j_sock_and_buskin", "j_hanging_chad")), (COPY,),
          ("kings", "queens", "played_retrigger"), "royals",
          "Score Kings or Queens. Chad repeats only the first scored card."),
    Build("baron_mime", "Baron + Mime",
          (("j_baron",), ("j_mime",)), (COPY, ("j_steel_joker",)),
          ("kings", "held_cards", "held_retrigger", "steel"), "kings",
          "Hold Kings. Steel Kings support both held effects."),
    Build("hack_fibonacci", "Hack + Fibonacci",
          (("j_hack",), ("j_fibonacci",)), (COPY, ("j_hanging_chad",)),
          ("low_ranks", "played_retrigger"), "shared_low_ranks",
          "Score 2, 3 or 5 to use both effects on the same card."),
    Build("midas_vampire", "Midas Mask + Vampire",
          (("j_midas_mask",), ("j_vampire",)), (("j_pareidolia",),),
          ("face_cards", "gold_cards", "enhancement_consumption"), "faces",
          "Place Midas Mask before Vampire so scoring faces supply enhancements.",
          ("j_midas_mask", "j_vampire")),
)


@dataclass(frozen=True)
class Progress:
    key: str
    owned: tuple[str, ...]
    missing: tuple[tuple[str, ...], ...]
    optional_missing: tuple[tuple[str, ...], ...]
    unavailable: tuple[str, ...]
    target_cards: int | None
    blockers: tuple[str, ...]
    active_bonds: tuple[str, ...]

    @property
    def assembled(self):
        return not self.missing and not self.blockers


def track_builds(state, active_bonds=()):
    """Read a policy-safe state. Never inspect the draw pile or infer copied effects."""
    roster = tuple((_joker_center(j, "jokers"), j) for j in state.jokers)
    owned = {key for key, _ in roster}
    usable = {key for key, j in roster if not j.debuffed}
    targets = {}
    if state.owned_deck is not None:
        rules = hand_rules_for_state(state)
        cards = [c for c in state.owned_deck if not c.debuffed]
        targets = {
            "faces": sum(card_is_face(c, rules) for c in cards),
            "royals": sum(c.has_rank("K") or c.has_rank("Q") for c in cards),
            "kings": sum(c.has_rank("K") for c in cards),
            "shared_low_ranks": sum(any(c.has_rank(r) for r in ("2", "3", "5")) for c in cards),
            "glass_faces": sum(c.is_glass and card_is_face(c, rules) for c in cards),
            "steel_kings": sum(c.is_steel and c.has_rank("K") for c in cards),
        }

    results = []
    for book in BOOKS:
        pieces = {k for group in book.required + book.optional for k in group}
        missing = tuple(group for group in book.required if owned.isdisjoint(group))
        optional = tuple(group for group in book.optional if owned.isdisjoint(group))
        blockers = []
        if not targets.get(book.target):
            blockers.append("deck unknown" if not targets else "no usable target")
        if any(not owned.isdisjoint(g) and usable.isdisjoint(g) for g in book.required):
            blockers.append("required role debuffed")
        if book.order and usable.issuperset(book.order):
            left, right = book.order
            if _amber_order_is_hidden(state):
                blockers.append("order hidden")
            elif not any(a == left and b == right and not x.debuffed and not y.debuffed
                         for i, (a, x) in enumerate(roster) for b, y in roster[i+1:]):
                blockers.append("reorder required")
        results.append(Progress(
            book.key, tuple(sorted(owned & pieces)), missing, optional,
            tuple(sorted((owned - usable) & pieces)), targets.get(book.target), tuple(blockers),
            tuple(sorted(set(active_bonds).intersection(book.bonds))),
        ))
    return tuple(results), targets


def prefer_held_kings(state, ordered):
    """Give Baron + Mime one candidate retaining every usable King."""
    from games.balatro.live.hand_decision import has_masked_cards
    from games.balatro.jokers.baron import BaronJoker
    from games.balatro.jokers.mime import MimeJoker

    if has_masked_cards(state.hand) or any(not c.facing_observed for c in state.hand):
        return None
    usable = {type(j) for j in state.jokers if not j.debuffed}
    if not {BaronJoker, MimeJoker} <= usable:
        return None
    kings = {id(c) for c in state.hand if not c.debuffed and c.has_rank("K")}
    if not kings:
        return None
    return next((a for a in ordered if all(id(c) not in kings for c in a.cards)), None)


def face_plan_uses(state, action):
    """Identify eligible targets on a public play, without estimating its score."""
    from games.balatro.hand_evaluator import HandEvaluator
    from games.balatro.jokers.baron import BaronJoker
    from games.balatro.jokers.mime import MimeJoker
    from games.balatro.jokers.photograph import PhotographJoker
    from games.balatro.jokers.hanging_chad import HangingChadJoker
    from games.balatro.live.hand_decision import has_masked_cards

    if action.name != "PLAY_CARDS" or has_masked_cards(state.hand) or any(
        not c.facing_observed for c in state.hand
    ):
        return ()
    usable = {type(j) for j in state.jokers if not j.debuffed}
    uses = []
    if {BaronJoker, MimeJoker} <= usable:
        spent = {id(c) for c in action.cards}
        if any(id(c) not in spent and not c.debuffed and c.has_rank("K") for c in state.hand):
            uses.append("baron_mime")
    if {PhotographJoker, HangingChadJoker} <= usable:
        rules = hand_rules_for_state(state)
        evaluator = HandEvaluator()
        cards = list(action.cards)
        hand = evaluator.evaluate(cards, rules=rules)
        scoring = evaluator.scoring_cards(hand, cards, rules=rules)
        if scoring and not scoring[0].debuffed and card_is_face(scoring[0], rules):
            uses.append("photo_chad")
    return tuple(uses)


def prefer_face_pivot(state, ordered):
    """Keep both targets together when possible, otherwise offer the other plan."""
    held = prefer_held_kings(state, ordered)
    face = None
    for play in ordered:
        uses = face_plan_uses(state, play)
        if "photo_chad" in uses:
            if "baron_mime" in uses and not any(c.has_rank("K") and not c.debuffed for c in play.cards):
                return play
            if face is None:
                face = play
    if face is not None and (held is None or "baron_mime" in face_plan_uses(state, ordered[0])):
        return face
    return held


def _conflicts(progress):
    """Explain competing uses of a target without choosing a hand."""
    ready = {plan.key for plan in progress if plan.assembled}
    if {"royal_replay", "baron_mime"} <= ready:
        return ["A King scored for Triboulet cannot also be held for Baron. "
                "Queens can score for Triboulet without spending a King."]
    return []


def _snapshot(progress):
    from dataclasses import asdict

    return {p.key: {**asdict(p), "assembled": p.assembled} for p in progress}


def approved_completion(offer):
    return bool(offer["completes"] and offer["decision"] == "BUY"
                and offer["transition"] == "ADD" and offer["score"] is not None)


def inspect_choice(state, actions, ordinary, *, prefer_completion=False):
    """Explain one decision. Only the experimental arm can change an approved buy."""
    from copy import copy

    from games.balatro.bonds.evaluation import evaluate_bond_structure
    from games.balatro.shop_policy import BalatroShopPolicy

    _, composition = evaluate_bond_structure(state)
    progress, targets = track_builds(state, composition.bond_ids)
    record = dict(ante=state.ante, phase=state.phase, deck=targets,
                  progress=_snapshot(progress), conflicts=_conflicts(progress), ordinary=ordinary.name, offers=[])
    selected = ordinary
    if state.phase != "SHOP":
        return selected, record

    policy = BalatroShopPolicy()
    candidates = []
    for action in actions:
        if action.name != "BUY_JOKER":
            continue
        joker = action.target
        slot, = (i for i, item in enumerate(state.shop_jokers) if item is joker)
        advice = policy.recommend_joker(state, joker)
        offer = dict(slot=slot, center=_joker_center(joker, "shop"), price=joker.price,
                     decision=advice.decision, transition=advice.build_transition.action,
                     score=advice.shop_score.total if advice.shop_score else None,
                     advances=[], upgrades=[], completes=[])
        record["offers"].append(offer)
        if action is ordinary:
            record["ordinary_slot"] = slot
        # The caller already restricted these to executable BUY_JOKER
        # actions. A planner HOLD is still useful acquisition evidence.
        if advice.build_transition.action == "REPLACE":
            continue
        # Evaluate ownership only. The environment owns acquisition, payment and RNG.
        projected = copy(state)
        projected.jokers = [*state.jokers, joker]
        future, _ = track_builds(projected)
        for before, after in zip(progress, future, strict=True):
            if len(after.missing) < len(before.missing):
                offer["advances"].append(after.key)
            if len(after.optional_missing) < len(before.optional_missing):
                offer["upgrades"].append(after.key)
            if after.assembled and not before.assembled:
                offer["completes"].append(after.key)
        if approved_completion(offer):
            candidates.append((action, offer))

    # Preserve ordinary scoring order among completions. No bonus for the number
    # of overlapping books. Never spend more or replace a held Joker.
    if (prefer_completion and ordinary.name == "BUY_JOKER"
            and not any(a is ordinary for a, _ in candidates)):
        affordable = [(a, o) for a, o in candidates if o["price"] <= ordinary.target.price]
        if affordable:
            selected, _ = max(affordable, key=lambda pair: pair[1]["score"])
    if selected.name == "BUY_JOKER":
        record["selected_slot"], = (i for i, j in enumerate(state.shop_jokers) if j is selected.target)
    record["changed"] = selected is not ordinary
    return selected, record
