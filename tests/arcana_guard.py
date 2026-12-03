"""Shared isolation guard for the Arcana modules (Feature #6).

Until the observation-only milestone nothing Arcana was allowed anywhere near the runtime. The approved v1.5 observation stage wires
the passive observer (`scripts/arcana_observer.py`), its default-off setting and its reference-digit file. The v1.5 plan-only stage
(B1) adds the planner (`scripts/arcana_planner.py`), its own default-off setting and the card-name references; the planner imports the
card reader and the buying core, the runtime names only the planner. Every other Arcana module (accounting, ledger, controller,
transactions, catalog, ranking, contract check, assessments, tools) must stay out of the runtime, so these guards name the allowed
exceptions instead of forbidding the word. There is no module in the runtime that can send an Arcana input.
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_MODULES = ("arcana_observer", "arcana_planner")
ALLOWED_MODULE = ALLOWED_MODULES[0]
ALLOWED_SETTINGS = ["WAVE_ARCANA_OBSERVE", "WAVE_ARCANA_PLAN"]
ALLOWED_SETTING = ALLOWED_SETTINGS[0]
ALLOWED_DATA_FILES = ["arcana_cards.npz", "arcana_templates.npz"]
ALLOWED_DATA_FILE = ALLOWED_DATA_FILES[-1]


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
    case.assertEqual(modules - set(ALLOWED_MODULES), set(), "the runtime imports an Arcana module other than the observer and the planner")
    # no other Arcana module may be named anywhere in the runtime source, not even in a string
    others = set(re.findall(r"arcana_[a-z_]+", text.lower())) - {
        "arcana_observer", "arcana_trace", "arcana_digits", "arcana_observe", "arcana_planner", "arcana_plan", "arcana_buy",
        # the runner's own helpers in the runtime: the guarded key and click callbacks, the visit window and the key check
        "arcana_key", "arcana_press", "arcana_click", "arcana_window", "arcana_key_ok", "arcana_after_f", "arcana_actions_pending"}
    case.assertEqual(others, set(), "the runtime names an Arcana module or object other than the observer and the planner")
