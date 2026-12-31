from games.balatro.live.protocol import LiveBalatroSnapshot
from games.balatro.live.translator import DefaultBalatroStateTranslator
from games.balatro.state import BalatroState


def test_joker_generation_state_is_native_to_state_and_translator():
    snapshot = LiveBalatroSnapshot(
        sequence=1,
        phase="SHOP",
        state_complete=True,
        payload={
            "joker_generation_pool_observed": True,
            "joker_generation_pools": {
                "COMMON": [
                    {
                        "center": "j_joker",
                        "label": "Joker",
                        "ability_name": "Joker",
                        "ability_set": "JOKER",
                        "rarity": "COMMON",
                    }
                ]
            },
            "joker_generation_edition_rate": 2.5,
            "visible_poker_hands": ["High Card", "Pair"],
        },
    )

    state = DefaultBalatroStateTranslator().translate(snapshot)

    assert state.joker_generation_pool_observed is True
    assert state.joker_generation_pools["COMMON"][0]["center"] == "j_joker"
    assert state.joker_generation_edition_rate == 2.5
    assert state.visible_poker_hands == ("High Card", "Pair")

    copied = state.copy()
    assert copied.joker_generation_pool_observed is True
    assert copied.joker_generation_pools == state.joker_generation_pools
    assert copied.joker_generation_pools is not state.joker_generation_pools
    assert copied.joker_generation_pools["COMMON"] is not state.joker_generation_pools["COMMON"]
    assert copied.joker_generation_edition_rate == 2.5
    assert copied.visible_poker_hands == ("High Card", "Pair")

    assert not hasattr(DefaultBalatroStateTranslator, "_joker_generation_pool_live_state_installed")


def test_default_state_owns_joker_generation_fields_without_installer():
    state = BalatroState()

    assert state.joker_generation_pool_observed is False
    assert state.joker_generation_pools == {}
    assert state.joker_generation_edition_rate == 1.0
    assert state.visible_poker_hands == ()



def test_visible_hand_order_preserves_hash_order_and_checks_visibility(monkeypatch):
    import pytest
    from types import SimpleNamespace
    from games.balatro.live.joker_generation_pool_state import _ordered_hand_table
    from games.balatro.live.runtime import luajit_strict_tables as tables
    from games.balatro.live.runtime.luajit_memory import LuaValue

    names = (
        "Pair", "Three of a Kind", "Flush House", "Straight Flush", "High Card",
        "Full House", "Flush Five", "Flush", "Two Pair", "Four of a Kind",
        "Five of a Kind", "Straight",
    )
    nodes = [(LuaValue("string", name, 0), LuaValue("table", i, 0)) for i, name in enumerate(names, 3)]
    flags = {i: LuaValue("boolean", i not in (5, 9, 13), 0) for i in range(3, 15)}
    decoder = SimpleNamespace(array_items_strict=lambda address: ())
    root = {"GAME": LuaValue("table", 1, 0)}
    monkeypatch.setattr(tables, "hash_items_strict", lambda decoder, address: nodes)
    monkeypatch.setattr(tables, "string_fields_strict", lambda decoder, address: (
        {"hands": LuaValue("table", 2, 0)} if address == 1 else {"visible": flags[address]}
    ))
    rows = _ordered_hand_table(decoder, root)
    assert tuple(name for name, _ in rows) == names
    assert tuple(name for name, visible in rows if visible) == tuple(names[i] for i in (0, 1, 3, 4, 5, 7, 8, 9, 11))
    flags[5] = LuaValue("boolean", True, 0)
    assert _ordered_hand_table(decoder, root)[2] == ("Flush House", True)
    last = nodes.pop()
    with pytest.raises(ValueError, match="incomplete"):
        _ordered_hand_table(decoder, root)
    nodes.append(nodes[0])
    with pytest.raises(ValueError, match="repeated"):
        _ordered_hand_table(decoder, root)
    nodes[-1] = last
    flags[3] = LuaValue("integer", 1, 0)
    with pytest.raises(ValueError, match="visibility"):
        _ordered_hand_table(decoder, root)


def test_live_hand_order_rejects_changes_between_reads(monkeypatch):
    import pytest
    from games.balatro.live import joker_generation_pool_state as pool

    observer = pool.JokerGenerationPoolLiveMemoryObserver()
    monkeypatch.setattr(observer, "_root", lambda: (None, 0, {}))
    monkeypatch.setattr(pool.live_memory_observer, "_phase_name", lambda *_: "SHOP")
    first = (("Pair", True), ("Flush Five", False), ("Flush House", False))
    samples = iter([first, (first[0], first[2], first[1])])
    monkeypatch.setattr(pool, "_ordered_hand_table", lambda *_: next(samples))
    with pytest.raises(ValueError, match="changed"):
        observer.capture_hand_order()
