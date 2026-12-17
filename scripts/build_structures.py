"""Draw the repeat units of data/repeat_units.yaml as SVG files for the site.

Usage:
  python scripts/build_structures.py [--check]

Needs RDKit (`pip install rdkit`), which the validator and the page generator do not need. The
drawings are written to docs/assets/structures/<unit id>.svg and are kept in version control, so
the site builds without RDKit. Run this script again after changing data/repeat_units.yaml.

Every SMILES is parsed, must have exactly two attachment points (*), and its formula and molar
mass are recomputed and compared with the values in the table. With --check nothing is written:
the script only reports whether the table and the drawings on disk are up to date.
"""
from __future__ import annotations

import re
import sys

from common import DOCS, ROOT, load_repo

try:
    from rdkit import Chem
    from rdkit.Chem import Descriptors
    from rdkit.Chem.Draw import rdMolDraw2D
    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
except ImportError:
    sys.exit("RDKit is not installed. Run: pip install rdkit")

OUT = DOCS / "assets" / "structures"
WIDTH, HEIGHT = 260, 170


def draw(mol) -> str:
    width = min(620, WIDTH + 14 * max(0, mol.GetNumHeavyAtoms() - 10))     # long units get a wider canvas
    drawer = rdMolDraw2D.MolDraw2DSVG(width, HEIGHT)
    options = drawer.drawOptions()
    options.dummiesAreAttachments = True      # the * ends are drawn as wavy bond ends
    options.padding = 0.12
    options.bondLineWidth = 1.6
    rdMolDraw2D.PrepareAndDrawMolecule(drawer, mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def main() -> None:
    check_only = "--check" in sys.argv
    units = load_repo().repeat_units
    problems, written = [], 0
    if not check_only:
        OUT.mkdir(parents=True, exist_ok=True)
    for uid, unit in units.items():
        mol = Chem.MolFromSmiles(unit["smiles"])
        if mol is None:
            problems.append(f"{uid}: the SMILES cannot be parsed")
            continue
        if sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() == 0) != 2:
            problems.append(f"{uid}: needs exactly two attachment points (*)")
        formula = re.sub(r"\*\d*", "", CalcMolFormula(mol, separateIsotopes=True, abbreviateHIsotopes=True))
        if formula != unit["formula"]:
            problems.append(f"{uid}: formula in the table is {unit['formula']}, the SMILES gives {formula}")
        mass = round(Descriptors.MolWt(mol), 2)
        if abs(mass - unit["molar_mass_g_mol"]) > 0.02:
            problems.append(f"{uid}: molar mass in the table is {unit['molar_mass_g_mol']}, the SMILES gives {mass}")
        svg, target = draw(mol), OUT / f"{uid}.svg"
        if check_only:
            if not target.exists():
                problems.append(f"{uid}: no drawing on disk")
        elif not target.exists() or target.read_text(encoding="utf-8") != svg:
            target.write_text(svg, encoding="utf-8")
            written += 1
    if not check_only:
        for stale in sorted(OUT.glob("*.svg")):
            if stale.stem not in units:
                stale.unlink()
                print(f"removed {stale.relative_to(ROOT)}")
    for problem in problems:
        print("ERROR", problem)
    print(f"{len(units)} repeat units, {written} drawings written, {len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
