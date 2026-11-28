"""Reviewable scientific terminology; no change to physical column registry."""
from functools import lru_cache
from pathlib import Path
from .translator import freeze, tr
from .validation import load_json


@lru_cache(maxsize=1)
def scientific_glossary():
    rows = load_json(Path(__file__).with_name("scientific_glossary.json"))
    out = {}
    for row in rows:
        ident = row["id"]
        if ident in out or row["label_key"] != f"quantity.{ident}":
            raise ValueError(f"Invalid glossary entry: {ident}")
        tr(row["label_key"], locale="en")
        out[ident] = freeze(row)
    return freeze(out)


def quantity_label(ident: str, *, locale: str) -> str:
    return tr(scientific_glossary()[ident]["label_key"], locale=locale)
