"""Cache the three blind-choice UI draws for each Ante using observed Lua order."""

from games.balatro.env.transition import HeadlessRunState, HeadlessTransitionError
from games.balatro.env.hand_visibility import visible_targets


def validate_orbital_cache(run: HeadlessRunState) -> None:
    cache = run.orbital_choices
    if cache is None:
        return
    if type(cache) is not tuple:
        raise HeadlessTransitionError("invalid Orbital cache")
    visible = visible_targets(run)
    seen = set()
    for row in cache:
        if (
            type(row) is not tuple or len(row) != 4 or type(row[0]) is not int
            or row[0] in seen or any(type(name) is not str or name not in visible for name in row[1:])
        ):
            raise HeadlessTransitionError("invalid Orbital choices")
        seen.add(row[0])
    if cache and "orbital" not in run.rng.nodes:
        raise HeadlessTransitionError("missing Orbital stream history")


def validate_presented_orbital_choices(run: HeadlessRunState) -> None:
    """Reject a stale public target without generating or consuming any choice."""
    validate_orbital_cache(run)
    if run.orbital_choices is None or run.public.phase != "BLIND_SELECT":
        return
    selection = run.require_blind_progression_state()
    row = next((r for r in run.orbital_choices if r[0] == run.public.ante), None)
    if row is None or selection.blind_ante != run.public.ante:
        raise HeadlessTransitionError("missing Orbital target history for selected Ante")
    for blind, target in zip(("small", "big"), row[1:3], strict=True):
        expected = target if getattr(selection, f"{blind}_tag") == "tag_orbital" else None
        if getattr(selection, f"{blind}_orbital_hand") != expected:
            raise HeadlessTransitionError("Orbital target disagrees with cached choice")


def cache_blind_choices(run: HeadlessRunState) -> None:
    """Called only while building a new blind selection, never by a mask or observer."""
    if run.orbital_choices is None:
        return
    progression = run.require_blind_progression_state()
    ante = run.public.ante
    if run.public.phase != "BLIND_SELECT" or type(ante) is not int or progression.blind_ante != ante:
        raise HeadlessTransitionError("Orbital choices require the selected Ante")
    validate_orbital_cache(run)
    cached = next((row for row in run.orbital_choices if row[0] == ante), None)
    if cached is None:
        targets = visible_targets(run)
        # Vanilla builds Small, Big and Boss in this order regardless of Tag.
        cached = (ante, *(targets[run.rng.pseudorandom_element_index(len(targets), "orbital")]
                          for _ in range(3)))
        run.orbital_choices += (cached,)
    for blind, hand in zip(("small", "big"), cached[1:3], strict=True):
        if getattr(progression, f"{blind}_tag") == "tag_orbital":
            existing = getattr(progression, f"{blind}_orbital_hand")
            if existing is not None and existing != hand:
                raise HeadlessTransitionError("Orbital target disagrees with cached choice")
            setattr(progression, f"{blind}_orbital_hand", hand)
