"""Loads the CSV files in the data folder, and the small helpers that read them."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"


def read_rows(name):
    """One dict per row of a CSV file. Empty cells become None, so they are easy to test."""
    table = pd.read_csv(DATA / name)
    return table.astype(object).where(pd.notna(table), None).to_dict("records")


INGREDIENTS = read_rows("ingredients.csv")
ING = {i["id"]: i for i in INGREDIENTS}
PRODUCTS = {p["code"]: p for p in read_rows("products.csv")}
REGULATIONS = read_rows("regulations.csv")
WATCHLIST = read_rows("watchlist.csv")
OBLIGATIONS = read_rows("obligations.csv")
COUNTRIES = list(dict.fromkeys(row["country"] for row in OBLIGATIONS))

# The three phases of a formulation sheet, with their usual letters.
PHASES = {"water": ("Water phase", "A"), "oil": ("Oil phase", "B"), "extra": ("Cool-down", "C")}


def phase_of(i):
    return "extra" if i["phase"] == "Cool-down" else "oil" if i["phase"] == "Oil" else "water"


def roles_of(i):
    """The jobs an ingredient does in a formula, main job first. The "roles" column separates them with ;"""
    return [r.strip() for r in str(i["roles"] or i["cat"]).split(";") if r.strip()]


ROLE_GROUPS = {}  # main job -> ingredient ids, in the order of the file
for _i in INGREDIENTS:
    if _i["id"] != "aqua":
        ROLE_GROUPS.setdefault(roles_of(_i)[0], []).append(_i["id"])


def fmt(n):
    """A number without needless zeros: 4.50 becomes 4.5, and very small amounts keep four decimals."""
    if n is None:
        return "–"
    return f"{n:.4f}".rstrip("0").rstrip(".") if 0 < abs(n) < 0.01 else f"{n:.2f}".rstrip("0").rstrip(".")
