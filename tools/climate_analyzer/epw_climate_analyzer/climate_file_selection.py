"""Canonical Climate.OneBuilding file selection, independent of row index and locale.

The immutable catalogue file ID is authoritative. Only a user widget callback
may change a valid selection. Option changes reconcile the ID against the
currently admitted catalogue, and stale widget generations cannot commit.
No DataFrame, URL payload, or archive is retained in session selection state.
"""
from hashlib import sha256
import json
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

import pandas as pd

from .i18n.locale import get_locale


def file_options(catalog, *, include_station=False):
    """Return ID -> (position, URL, unique label); preserve catalogue order."""
    options = {}
    labels = set()
    for pos, (_, row) in enumerate(catalog.iterrows()):
        identity = str(row["station_id"]).strip()
        url = str(row["download_url"]).strip()
        if not identity or not url or identity in ("<NA>", "nan") or url in ("<NA>", "nan"):
            raise ValueError("Climate file identity or download URL is missing.")
        if identity in options:
            if options[identity][1] != url:
                raise ValueError("Ambiguous climate file ID: " + identity)
            continue
        dataset = str(row.get("dataset", "")).strip()
        archive = PurePosixPath(unquote(urlsplit(url).path)).name
        # The catalog's stable ID is typically the archive stem. Include the
        # complete ID even if the dataset labels or time periods are identical.
        details = f"{dataset} · " if dataset and dataset not in ("nan", "<NA>") else ""
        if include_station:
            details = f"{row.get('name', '')} — {row.get('country', '')} · " + details
        if archive and PurePosixPath(archive).stem != identity:
            details += archive + " · "
        label = details + "ID: " + identity
        if label in labels:
            raise ValueError("Ambiguous climate file label.")
        labels.add(label)
        options[identity] = (pos, url, label)
    return options


def clear_file_selection(state, key):
    state.pop(key, None)
    state.pop(key + "_view_token", None)


def commit_file_selection(state, key, view_key, token, allowed):
    """Reject callbacks from a previous catalogue or locale registration."""
    if state.get(key + "_view_token") != token:
        return False
    value = state.get(view_key)
    if value not in allowed:
        return False
    state[key] = value
    return True


def select_climate_file(area, state, label, catalog, *, key, include_station=False):
    """Render one selector and return the exact admitted catalog row or None."""
    if catalog.empty:
        clear_file_selection(state, key)
        return None
    options = file_options(catalog, include_station=include_station)
    choices = tuple(options)
    if not choices:
        clear_file_selection(state, key)
        return None
    current = state.get(key)
    if current not in options:
        current = choices[0]
    locale = get_locale(state)
    token = sha256(json.dumps([locale, [(i, options[i][1], options[i][2]) for i in choices]],
                              ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    view_key = f"{key}_{token[:20]}__i18n_{locale}"
    state[key + "_view_token"] = token
    state[key] = current
    if state.get(view_key) != current:
        state[view_key] = current
    labels = {identity: options[identity][2] for identity in choices}
    area.selectbox(label, list(choices), index=choices.index(current), key=view_key,
                   format_func=labels.__getitem__, on_change=commit_file_selection,
                   args=(state, key, view_key, token, frozenset(choices)))
    # Never use the native widget's returned position/default as authority.
    return catalog.iloc[options[current][0]]
