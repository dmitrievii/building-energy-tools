"""R2.23 A: deterministic, offline AST string-candidate inventory.

Review evidence only. Includes internal literals so identifiers are not
silently mistaken for translations. Never modifies source or catalogs.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re

SCHEMA = "R223-A-string-candidates-1"
UI_METHODS = frozenset({
    "title", "header", "subheader", "caption", "markdown", "text", "write",
    "info", "warning", "error", "success", "button", "checkbox", "radio",
    "selectbox", "multiselect", "slider", "select_slider", "number_input",
    "text_input", "text_area", "date_input", "time_input", "file_uploader",
    "download_button", "expander", "tabs", "metric", "toggle", "popover",
    "form_submit_button", "segmented_control", "pills", "link_button",
    "status", "page_link", "navigation", "set_page_config",
})
DISPLAY_KW = frozenset({
    "label", "help", "title", "text", "name", "hovertemplate", "hovertext",
    "ticktext", "legendtitle", "xaxis_title", "yaxis_title", "colorbar_title",
    "placeholder", "page_title", "label_visibility",
})
INTERNAL_KW = frozenset({
    "key", "legendgroup", "uid", "template", "color", "mode", "type",
    "orientation", "data_key", "column", "mime", "method", "engine",
    "path", "filename", "format", "schema", "id", "dtype", "axis", "symbol",
})
MACHINE = re.compile(r"^[A-Za-z0-9_./:+#\-]+$")
INTERPRETATION_FILE = re.compile(r"findings|interpretation|report_synthesis")
REPORT_FILE = re.compile(r"p6.*(?:report|export|render|catalogue|dashboard)")


def scope_paths(root: Path):
    return [root / "app.py", *sorted((root / "epw_climate_analyzer").rglob("*.py"))]


def nearest(node, parents, cls):
    while node in parents:
        node = parents[node]
        if isinstance(node, cls):
            return node
    return None


def call_name(call):
    f = call.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def call_context(node, parents):
    """Stop at a call boundary; do not label nested code as outer UI text."""
    child = node
    while child in parents:
        parent = parents[child]
        if isinstance(parent, ast.Call):
            keyword = child.arg if isinstance(child, ast.keyword) else None
            arg = next((i for i, x in enumerate(parent.args) if x is child), None)
            return call_name(parent), keyword, arg
        if isinstance(parent, (ast.stmt, ast.Lambda)):
            break
        child = parent
    return "", None, None


def is_docstring(node, parents):
    p = parents.get(node)
    if not isinstance(p, ast.Expr):
        return False
    owner = parents.get(p)
    return isinstance(owner, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and bool(owner.body) and owner.body[0] is p


def classify(node, value, rel, parents):
    method, keyword, arg = call_context(node, parents)
    if is_docstring(node, parents):
        return "documentation", method, keyword
    # Comparisons, subscript keys and mapping keys need explicit review:
    # some are human-readable English but currently control execution.
    parent = parents.get(node)
    if isinstance(parent, ast.Compare) or (
        isinstance(parent, ast.Subscript) and parent.slice is node
    ) or (isinstance(parent, ast.Dict) and any(k is node for k in parent.keys)):
        return "semantic-or-mapping-key", method, keyword
    if keyword in INTERNAL_KW or keyword == "label_visibility":
        return "internal-argument-review", method, keyword
    if method in UI_METHODS and (arg == 0 or keyword in DISPLAY_KW or keyword == "options" or (method in {"selectbox", "radio", "multiselect", "select_slider", "segmented_control", "pills"} and arg == 1)):
        return "ui-candidate", method, keyword
    if keyword in DISPLAY_KW:
        return "presentation-candidate", method, keyword
    if not isinstance(node, ast.JoinedStr) and MACHINE.fullmatch(value):
        return "identifier-or-short-label-review", method, keyword
    if INTERPRETATION_FILE.search(rel):
        return "interpretation-review", method, keyword
    if REPORT_FILE.search(rel):
        return "report-review", method, keyword
    return "unclassified-review", method, keyword


def scan_text(source: str, rel: str):
    tree = ast.parse(source, filename=rel)
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    rows = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            # One f-string candidate, including its expressions; do not count
            # its literal fragments or format-spec JoinedStr nodes separately.
            if isinstance(parents.get(node), ast.FormattedValue):
                continue
            value = ast.get_source_segment(source, node) or ast.unparse(node)
            kind = "f-string"
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if isinstance(parents.get(node), ast.JoinedStr):
                continue
            value = node.value
            kind = "literal"
        else:
            continue
        if not value.strip():
            continue
        category, method, keyword = classify(node, value, rel, parents)
        owner = nearest(node, parents, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        rows.append({
            "path": rel, "line": node.lineno, "column": node.col_offset,
            "end_line": node.end_lineno, "owner": owner.name if owner else "",
            "kind": kind, "category": category, "call": method,
            "keyword": keyword, "source": value,
        })
    return sorted(rows, key=lambda x: (x["line"], x["column"], x["kind"]))


def inventory(root: Path):
    paths = scope_paths(root)
    if not paths[0].is_file() or len(paths) < 2:
        raise ValueError("Expected Climate Analyzer app.py and package sources")
    rows = []
    for path in paths:
        rows.extend(scan_text(path.read_text(encoding="utf-8"), path.relative_to(root).as_posix()))
    return {
        "schema": SCHEMA, "source_files": len(paths), "candidate_count": len(rows),
        "category_counts": dict(sorted(Counter(r["category"] for r in rows).items())),
        "file_counts": dict(sorted(Counter(r["path"] for r in rows).items())),
        "rows": rows,
        "limitations": [
            "Review candidates, not unique translation keys or approved messages.",
            "Includes code identifiers, mapping keys, diagnostics and documentation; no automatic edits.",
            "Dynamic strings and external JS, CSS, templates, data, assets and third-party widgets need separate review.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.root.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"rows", "file_counts"}}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
