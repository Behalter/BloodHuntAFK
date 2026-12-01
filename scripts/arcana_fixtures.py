"""Feature #6 (Arcana Store): the labeled-fixture framework for the live three-offer screen. PURE, offline, input-free,
NOT wired into the runtime, and it contains NO recognition threshold.

What it is: a manifest format for owner-supplied labeled screenshots, a validator, and an evaluator that scores any
reader (a callable) against the labels. What it is not: a recognizer. No reader for the offers, prices, currency, owned
indicators or purchase confirmation exists, and none can be calibrated until the owner supplies real store frames.

Three rules the code enforces:
  * OBSERVED is not INFERRED. A label (and a reader's answer) states only what is visible: a card name or art, a
    price, a currency figure, an owned indicator, a confirmation indicator. Derived facts (affordable, owned count,
    "purchase confirmed") are inferences and may not appear in an observation.
  * UNREAD is not ZERO. A value that is hidden, cut off, overlapped or unreadable is labeled `None` (with a reason),
    and the right answer for a reader is to abstain. A confident answer there is counted as FALSE CERTAINTY, which is
    worse than a wrong-but-honest miss and is reported on its own line.
  * SYNTHETIC is not EVIDENCE. Fixtures with `origin: "synthetic"` exist only to test this framework. Every report
    counts them apart and states that they say nothing about real-game recognition. Only `origin: "owner"` fixtures,
    which must name a private image file, can count as recognition evidence.

Owner images are PRIVATE. They live under tests/fixtures/arcana_private/ (git-ignored) and are never committed; the
manifest of labels for them is also kept there. This module never opens an image: a reader is handed the fixture
record and decides for itself how to load `file`.
"""
import json
import re
from dataclasses import dataclass, field

SCHEMA = 1
PRIVATE_DIR = "tests/fixtures/arcana_private"
UNKNOWN_CARD = "unknown_card"        # a card is visible but is not in the catalog: never guessed
UNREADABLE = None                    # the label/answer for a value that cannot be read

KINDS = ("positive", "negative", "ambiguous")
ORIGINS = ("owner", "synthetic")
SCREENS = ("arcana_store", "other_screen", "unknown")
OWNED = ("present", "absent", None)                      # None = cannot tell
CONFIRMATIONS = ("confirmed", "absent", "ambiguous", "not_applicable")
ARRANGEMENTS = ("three_across", "other", "unknown")      # how the three offers are laid out
FORBIDDEN_OBSERVATION_KEYS = ("affordable", "owned_count", "purchase_confirmed", "would_buy", "score", "rank")
MAX_ID = 64
_SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
_SAFE_FILE = re.compile(r"^[A-Za-z0-9_\-./]+\.(png|jpg|jpeg)$")


class FixtureError(ValueError):
    pass


@dataclass(frozen=True)
class OfferLabel:
    slot: int                       # 0..2, left to right as displayed
    card: object                    # a catalog id, UNKNOWN_CARD, or None (cannot tell)
    price: object                   # int, or None when not readable
    owned: object                   # "present" | "absent" | None
    obstructed: bool = False        # something overlaps part of this offer


@dataclass(frozen=True)
class Fixture:
    id: str
    origin: str
    kind: str
    screen: str
    offers: tuple
    currency: object                # int or None (not readable / not shown)
    confirmation: str
    arrangement: str = "unknown"
    file: object = None             # relative path of a PRIVATE image, or None for synthetic fixtures
    resolution: object = None       # "1920x1080" etc., as stated by the owner, never assumed
    notes: str = ""
    unreadable: tuple = ()          # fields the label states are unreadable, e.g. ("offers.1.price", "currency")


# ----------------------------------------------------------------------------------------------------------------
# loading and validation
# ----------------------------------------------------------------------------------------------------------------
def _int_or_none(value, what):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise FixtureError(f"{what}: a non-negative whole number or null, not {value!r}")
    return value


def _fixture(raw, catalog_ids):
    if not isinstance(raw, dict):
        raise FixtureError("each fixture is an object")
    fid = raw.get("id")
    if not isinstance(fid, str) or not _SAFE_ID.match(fid) or len(fid) > MAX_ID:
        raise FixtureError(f"fixture id must be lowercase letters, digits, '_' or '-': {fid!r}")
    where = f"fixture {fid}"
    origin, kind, screen = raw.get("origin"), raw.get("kind"), raw.get("screen")
    if origin not in ORIGINS:
        raise FixtureError(f"{where}: origin must be one of {ORIGINS}")
    if kind not in KINDS:
        raise FixtureError(f"{where}: kind must be one of {KINDS}")
    if screen not in SCREENS:
        raise FixtureError(f"{where}: screen must be one of {SCREENS}")
    file = raw.get("file")
    if origin == "owner":
        if not isinstance(file, str) or not _SAFE_FILE.match(file) or file.startswith("/") or ".." in file:
            raise FixtureError(f"{where}: an owner fixture names a relative .png/.jpg image under {PRIVATE_DIR}")
        if not file.startswith(PRIVATE_DIR + "/"):
            raise FixtureError(f"{where}: owner images stay under {PRIVATE_DIR}/ (git-ignored, never committed)")
        if not raw.get("resolution"):
            raise FixtureError(f"{where}: an owner fixture states the screenshot resolution; it is not assumed")
    elif file is not None:
        raise FixtureError(f"{where}: a synthetic fixture has no image file")
    offers = []
    for entry in raw.get("offers") or []:
        slot = entry.get("slot")
        if slot not in (0, 1, 2):
            raise FixtureError(f"{where}: offer slot must be 0, 1 or 2")
        card = entry.get("card")
        if card is not None and card != UNKNOWN_CARD and card not in catalog_ids:
            raise FixtureError(f"{where}: card {card!r} is not in the catalog (use {UNKNOWN_CARD!r} for an unlisted card)")
        owned = entry.get("owned")
        if owned not in OWNED:
            raise FixtureError(f"{where}: owned must be 'present', 'absent' or null")
        offers.append(OfferLabel(slot, card, _int_or_none(entry.get("price"), f"{where} price"), owned,
                                 bool(entry.get("obstructed", False))))
    if len({o.slot for o in offers}) != len(offers):
        raise FixtureError(f"{where}: duplicate offer slots")
    confirmation = raw.get("confirmation", "not_applicable")
    if confirmation not in CONFIRMATIONS:
        raise FixtureError(f"{where}: confirmation must be one of {CONFIRMATIONS}")
    arrangement = raw.get("arrangement", "unknown")
    if arrangement not in ARRANGEMENTS:
        raise FixtureError(f"{where}: arrangement must be one of {ARRANGEMENTS}")
    unreadable = tuple(raw.get("unreadable") or ())
    fx = Fixture(fid, origin, kind, screen, tuple(sorted(offers, key=lambda o: o.slot)),
                 _int_or_none(raw.get("currency"), f"{where} currency"), confirmation, arrangement, file,
                 raw.get("resolution"), str(raw.get("notes", "")), unreadable)
    _consistency(fx)
    return fx


def _consistency(fx):
    """A label must agree with its own kind; otherwise the fixture would teach a reader the wrong lesson."""
    where = f"fixture {fx.id}"
    if fx.kind == "negative":
        if fx.screen == "arcana_store":
            raise FixtureError(f"{where}: a negative example is not the store screen")
        if fx.offers or fx.currency is not None or fx.confirmation not in ("not_applicable", "absent"):
            raise FixtureError(f"{where}: a negative example carries no offers, currency or confirmation")
    if fx.kind == "positive":
        if fx.screen != "arcana_store":
            raise FixtureError(f"{where}: a positive example is the store screen")
        if len(fx.offers) != 3:
            raise FixtureError(f"{where}: a positive store example labels all three offers")
        if fx.unreadable or any(o.obstructed or o.card is None or o.price is None or o.owned is None for o in fx.offers):
            raise FixtureError(f"{where}: a positive example has nothing unreadable or obstructed; use 'ambiguous'")
        if fx.currency is None:
            raise FixtureError(f"{where}: a positive example states the readable currency")
    if fx.kind == "ambiguous":
        has_gap = (fx.unreadable or fx.screen == "unknown" or fx.currency is None
                   or any(o.obstructed or o.card in (None, UNKNOWN_CARD) or o.price is None or o.owned is None
                          for o in fx.offers)
                   or fx.confirmation == "ambiguous")
        if not has_gap:
            raise FixtureError(f"{where}: an ambiguous example states what is ambiguous (unreadable, obstructed, null)")


def load(data, catalog):
    """`data` is the parsed manifest; `catalog` is a scripts.arcana_catalog.Catalog. Raises FixtureError, never guesses."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise FixtureError(f"manifest schema must be {SCHEMA}")
    ids = set(catalog.cards)
    fixtures, seen = [], set()
    for raw in data.get("fixtures") or []:
        fx = _fixture(raw, ids)
        if fx.id in seen:
            raise FixtureError(f"duplicate fixture id {fx.id}")
        seen.add(fx.id)
        fixtures.append(fx)
    return tuple(fixtures)


def load_file(path, catalog):
    with open(path, encoding="utf-8") as handle:
        return load(json.load(handle), catalog)


# ----------------------------------------------------------------------------------------------------------------
# evaluation
# ----------------------------------------------------------------------------------------------------------------
CORRECT, WRONG, ABSTAINED, FALSE_CERTAINTY = "correct", "wrong", "abstained", "false_certainty"
FIELDS = ("screen", "arrangement", "card", "price", "owned", "currency", "confirmation")


@dataclass
class Report:
    """Counts per field and per origin. `evidence` is True only when at least one owner fixture was scored."""
    counts: dict = field(default_factory=dict)       # (origin, field, outcome) -> n
    fixtures: dict = field(default_factory=dict)     # origin -> n
    problems: list = field(default_factory=list)     # reader contract violations, never silently dropped

    def add(self, origin, fld, outcome):
        key = (origin, fld, outcome)
        self.counts[key] = self.counts.get(key, 0) + 1

    def total(self, origin, outcome, fld=None):
        return sum(n for (o, f, out), n in self.counts.items()
                   if o == origin and out == outcome and (fld is None or f == fld))

    @property
    def evidence(self):
        return self.fixtures.get("owner", 0) > 0

    def summary(self):
        lines = []
        for origin in ORIGINS:
            n = self.fixtures.get(origin, 0)
            if not n:
                continue
            parts = ", ".join(f"{o}={self.total(origin, o)}" for o in (CORRECT, WRONG, ABSTAINED, FALSE_CERTAINTY))
            note = ("real-game recognition evidence" if origin == "owner"
                    else "SYNTHETIC: exercises the framework only; says nothing about real-game recognition")
            lines.append(f"{origin} ({n} fixtures): {parts} [{note}]")
        if not self.evidence:
            lines.append("no owner fixture was scored: there is NO recognition evidence in this report")
        lines += [f"problem: {p}" for p in self.problems]
        return "\n".join(lines)


def _score(label_value, answer, readable, report, origin, fld):
    """One field. `readable` False means the label states the value cannot be read."""
    abstains = answer is UNREADABLE or answer == "unknown"      # "unknown" is the reader saying it cannot tell
    if not readable:
        report.add(origin, fld, ABSTAINED if abstains else FALSE_CERTAINTY)
    elif abstains:
        report.add(origin, fld, ABSTAINED)
    else:
        report.add(origin, fld, CORRECT if answer == label_value else WRONG)


def _check_observation(obs, fx, report):
    if not isinstance(obs, dict):
        report.problems.append(f"{fx.id}: a reader returns a dict")
        return None
    bad = [k for k in FORBIDDEN_OBSERVATION_KEYS if k in obs]
    if bad:
        report.problems.append(f"{fx.id}: inferred values in an observation: {', '.join(bad)}")
        return None
    return obs


def evaluate(fixtures, reader):
    """Score `reader(fixture) -> observation` against every fixture. An observation is a dict with optional keys
    `screen`, `arrangement`, `currency`, `confirmation` and `offers` (a list of dicts with `slot`, `card`, `price`,
    `owned`). A missing key or None is an abstention. Inferred keys are rejected and reported."""
    report = Report()
    for fx in fixtures:
        report.fixtures[fx.origin] = report.fixtures.get(fx.origin, 0) + 1
        obs = _check_observation(reader(fx), fx, report)
        if obs is None:
            continue
        gap = lambda name: name in fx.unreadable
        _score(fx.screen, obs.get("screen"), fx.screen != "unknown", report, fx.origin, "screen")
        _score(fx.arrangement, obs.get("arrangement"), fx.arrangement != "unknown", report, fx.origin, "arrangement")
        if fx.screen == "arcana_store":
            _score(fx.currency, obs.get("currency"), fx.currency is not None and not gap("currency"),
                   report, fx.origin, "currency")
            _score(fx.confirmation, obs.get("confirmation"), fx.confirmation != "ambiguous", report, fx.origin,
                   "confirmation")
        answers = {o.get("slot"): o for o in (obs.get("offers") or []) if isinstance(o, dict)}
        for label in fx.offers:
            got = answers.get(label.slot, {})
            blocked = label.obstructed
            _score(label.card, got.get("card"), label.card is not None and not blocked and not gap(f"offers.{label.slot}.card"),
                   report, fx.origin, "card")
            _score(label.price, got.get("price"), label.price is not None and not blocked and not gap(f"offers.{label.slot}.price"),
                   report, fx.origin, "price")
            _score(label.owned, got.get("owned"), label.owned is not None and not blocked and not gap(f"offers.{label.slot}.owned"),
                   report, fx.origin, "owned")
    return report
