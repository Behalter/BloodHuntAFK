"""Shared isolation guard for the Arcana modules (Feature #6).

Until the observation-only milestone nothing Arcana was allowed anywhere near the runtime. The approved v1.5 observation stage wires
exactly ONE module, the passive observer (`scripts/arcana_observer.py`), its default-off setting and its reference-digit file. Every
other Arcana module (accounting, ledger, controller, transactions, catalog, ranking, contract check, assessments, tools) must stay
out of the runtime, so these guards now name the single allowed exception instead of forbidding the word.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_MODULE = "arcana_observer"
ALLOWED_SETTING = "WAVE_ARCANA_OBSERVE"
ALLOWED_DATA_FILE = "arcana_templates.npz"


def runtime_text():
    return (ROOT / "bloodhunt" / "wave_runtime.py").read_text(encoding="utf-8")


def arcana_imports(text):
    """Every imported module name (and imported-from name) that mentions arcana."""
    found = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names if "arcana" in a.name.lower()}
        elif isinstance(node, ast.ImportFrom):
            if "arcana" in (node.module or "").lower():
                found.add(node.module)
            found |= {f"{node.module}.{a.name}" for a in node.names if "arcana" in a.name.lower()}
    return found


def assert_runtime_wires_only_the_observer(case):
    text = runtime_text()
    modules = {m.split(".")[1] if m.startswith("scripts.") else m for m in arcana_imports(text)}
    case.assertEqual(modules - {ALLOWED_MODULE}, set(), "the runtime imports an Arcana module other than the observer")
    # no other Arcana module may be named anywhere in the runtime source, not even in a string
    others = set(re.findall(r"arcana_[a-z_]+", text.lower())) - {
        "arcana_observer", "arcana_trace", "arcana_digits", "arcana_observe"}
    case.assertEqual(others, set(), "the runtime names an Arcana module or object other than the observer")
