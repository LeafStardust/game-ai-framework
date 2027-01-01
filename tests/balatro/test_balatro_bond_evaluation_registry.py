from games.balatro.bonds.evaluation import EVALUATORS, extra_evaluators, missing_evaluators
from games.balatro.bonds.realization import FROZEN_BOND_IDS


def test_all_frozen_bonds_have_exactly_one_development_evaluator():
    assert missing_evaluators() == ()
    assert extra_evaluators() == ()
    assert len(EVALUATORS) == len(FROZEN_BOND_IDS) == 46
    assert set(EVALUATORS) == set(FROZEN_BOND_IDS)


def test_catalogue_covers_every_runtime_bond_and_reset_boundary():
    from pathlib import Path

    from games.balatro.bonds.evaluation import evaluate_bond_structure
    from games.balatro.bonds.realization import REALIZERS
    from games.balatro.env.episode_backend import pristine_red_white_reset

    catalogue = Path(__file__).resolve().parents[2] / "docs/balatro/strategy-books/BALATRO_STRATEGY_CATALOGUE.md"
    rows = [line.split("|") for line in catalogue.read_text(encoding="utf-8").splitlines()
            if line.startswith("| `") and ("| R0 |" in line or "| Locked |" in line)]
    documented = {row[1].strip().strip("`"): row[3].strip() for row in rows}
    developments, composition = evaluate_bond_structure(pristine_red_white_reset(0).public)
    assert len(rows) == len(documented) == 46
    assert set(documented) == set(REALIZERS) == set(EVALUATORS)
    assert documented == {bond.bond_id: "Locked" if not bond.unlocked else bond.rank.name
                          for bond in developments}
    assert composition.bond_ids == ()
