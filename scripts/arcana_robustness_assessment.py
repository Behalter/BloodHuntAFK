"""Feature #6 (Arcana Store): OFFLINE robustness evaluation of the prototype readers on the owner's recordings.

It investigates the failures reported by scripts/arcana_recognition_assessment.py (wrong high-scoring reads in transitions, partly drawn
names, the stale zero of a reopened shop, ambiguous digits during cross-fades, unknown cards, the card-and-position combinations with
no evidence) and keeps INSUFFICIENT EVIDENCE apart from an actual FAILURE of a reader. Strictly offline and non-actuating: it reads
private recordings and prints a report. It is not imported by the runtime or the purchase controller, it makes no purchase or
eligibility decision, and it sets NO threshold, gate or timing rule: where it compares scores it compares them with what settled frames
produced, and it says so.

Reference and evaluation material are kept apart exactly as in the assessment (P1: the Common Arcana overview as the reference; P2: the
opening frames of the other recording; digits: one named sample each, that visit excluded for that digit). Results are given by
recording, visit and offer set. The frames of a visit are near-duplicates and are never counted as independent encounters.

Usage (from the repository root):
    python -m scripts.arcana_robustness_assessment <recording_truth.json> <images_root> <recordings_dir>
"""
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

from scripts import arcana_offline_readers as rd
from scripts import arcana_recognition_assessment as ra

SETTLED = "settled (opening, hover, after a set change)"
CATEGORIES = [
    SETTLED,
    "early animation, chosen card (border and lightning over the name)",
    "early animation, other cards",
    "late animation, chosen card (white-out)",
    "late animation, other cards (fading out)",
    "dark panel (cards gone)",
    "next set fading in (ghost cards, shard patterns)",
]
OFFSET_BINS = [(-0.10, 0.0), (0.0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9)]
CONTRAST_BINS = [(0, 15), (15, 30), (30, 45), (45, 60), (60, 255)]
POSITIONS = ("left", "middle", "right")


# ------------------------------------------------------------------------------------------------ pure helpers (unit tested)
def category(phase, role):
    """Where in the shop's sequence a read happened (phase and whether the card is the chosen one)."""
    if phase in ("opening", "stable"):
        return SETTLED
    if phase == "animation_early":
        return CATEGORIES[1] if role == "chosen" else CATEGORIES[2]
    if phase == "animation_late":
        return CATEGORIES[3] if role == "chosen" else CATEGORIES[4]
    if phase in ("dark", "closing"):
        return CATEGORIES[5]
    return CATEGORIES[6]


def band_stats(band):
    """(contrast, bright share) of a name band: the standard deviation of its gray values and the share of pixels at or above 235."""
    return float(band.std()), float((band >= 235).mean())


def describe(values):
    """(n, min, median, max) of a list, or None when empty. A description, not a threshold."""
    if not values:
        return None
    v = sorted(values)
    return len(v), v[0], v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2, v[-1]


def fmt(d, digits=3):
    if d is None:
        return "-"
    n, lo, mid, hi = d
    return f"{lo:.{digits}f} / {mid:.{digits}f} / {hi:.{digits}f}"


def offset_bin(offset, bins=OFFSET_BINS):
    for lo, hi in bins:
        if lo <= offset < hi:
            return (lo, hi)
    return None


def table(header, rows):
    return ra.table(header, rows)


# ------------------------------------------------------------------------------------------------ the read tables
def build_name_reads(prep):
    """One dict per card position per frame per protocol (title present, labeled visit)."""
    reads = []
    recs, visits = prep["recs"], prep["visits"]
    for key, rl in recs.items():
        other = [k for k in recs if k != key][0]
        for r in rl:
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            if v["set"] is None:
                continue
            phase, cur, chosen = ra.classify_time(r["t"], v)
            since = ra.seconds_since_selection(r["t"], v)
            for slot in range(3):
                role = None
                if phase in ("animation_early", "animation_late", "dark", "closing"):
                    role = "chosen" if slot == chosen else "other"
                std, white = band_stats(r["bands"][slot])
                for proto, refs in (("P1", prep["p1"]), ("P2", prep["p2"][other])):
                    best, score, margin = rd.best_and_margin(rd.name_scores(r["bands"][slot], refs))
                    truth_card = cur[slot]
                    reads.append({"rec": key, "visit": r["visit"], "t": r["t"], "offset": since, "phase": phase, "role": role,
                                  "category": category(phase, role), "slot": slot, "truth": truth_card, "set": tuple(cur), "proto": proto,
                                  "best": best, "score": score, "margin": margin, "known": truth_card in refs, "std": std, "white": white})
    return reads


def build_digit_reads(prep):
    out = []
    recs, visits = prep["recs"], prep["visits"]
    for key, rl in recs.items():
        for r in rl:
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            digit, state = ra.digit_truth(r["t"], v)
            sc = rd.balance_scores_from_window(r["window"], prep["digit_refs"])
            best, score, margin = rd.best_and_margin(sc)
            out.append({"rec": key, "visit": r["visit"], "t": r["t"], "since_open": r["t"] - v["open"][0], "since_sel": ra.seconds_since_selection(r["t"], v),
                        "truth": digit, "state": state, "best": best, "score": score, "margin": margin})
    return out


# ------------------------------------------------------------------------------------------------ analyses (each returns report lines)
def taxonomy(reads, proto):
    rows = []
    for cat in CATEGORIES:
        rs = [x for x in reads if x["proto"] == proto and x["category"] == cat and x["known"]]
        if not rs:
            continue
        right = [x for x in rs if x["best"] == x["truth"]]
        wrong = [x for x in rs if x["best"] != x["truth"]]
        conf = Counter((x["truth"], x["best"]) for x in wrong).most_common(2)
        rows.append([cat, str(len(rs)), str(len(right)), str(len(wrong)), fmt(describe([x["score"] for x in wrong])) if wrong else "-",
                     fmt(describe([x["std"] for x in right]), 1), fmt(describe([x["std"] for x in wrong]), 1) if wrong else "-",
                     "; ".join(f"{a} read as {b} ({n})" for (a, b), n in conf) or "-"])
    return table(["where in the sequence", "reads", "right", "wrong", "wrong reads' score min / median / max",
                  "right reads' contrast min / median / max", "wrong reads' contrast min / median / max", "most frequent wrong reads"], rows)


def settled_reference(reads, proto):
    """What settled frames produced for known cards: lowest and median right score and the lowest right margin."""
    rs = [x for x in reads if x["proto"] == proto and x["category"] == SETTLED and x["known"] and x["best"] == x["truth"]]
    if not rs:
        return None
    scores = sorted(x["score"] for x in rs)
    return {"min_score": scores[0], "median_score": scores[len(scores) // 2], "min_margin": min(x["margin"] for x in rs), "n": len(rs)}


def confidence_overlap(reads, proto):
    """How many wrong reads outside settled frames would look at least as good as settled right reads (by score or by margin)."""
    ref = settled_reference(reads, proto)
    rows, worst = [], []
    for cat in CATEGORIES[1:]:
        wrong = [x for x in reads if x["proto"] == proto and x["category"] == cat and x["known"] and x["best"] != x["truth"]]
        if not wrong:
            continue
        rows.append([cat, str(len(wrong)), str(sum(1 for x in wrong if x["score"] >= ref["min_score"])),
                     str(sum(1 for x in wrong if x["score"] >= ref["median_score"])), str(sum(1 for x in wrong if x["margin"] >= ref["min_margin"])),
                     f"{max(x['score'] for x in wrong):.3f}", f"{max(x['margin'] for x in wrong):.3f}"])
        worst += wrong
    worst.sort(key=lambda x: -x["score"])
    return ref, table(["category", "wrong reads", "score at or above the lowest settled right score", "score at or above the settled median",
                       "margin at or above the lowest settled right margin", "highest wrong score", "highest wrong margin"], rows), worst[:6]


def joint_overlap(reads, proto):
    """Wrong reads outside settled frames that match or exceed the settled minima on score, on contrast and on margin, singly and together.
    A description of this one sample (the minima come from the same footage); it is not a rule and nothing here validates one."""
    settled = [x for x in reads if x["proto"] == proto and x["category"] == SETTLED and x["known"] and x["best"] == x["truth"]]
    s_min, c_min, m_min = min(x["score"] for x in settled), min(x["std"] for x in settled), min(x["margin"] for x in settled)
    wrong = [x for x in reads if x["proto"] == proto and x["category"] != SETTLED and x["known"] and x["best"] != x["truth"]]
    def n(cond):
        return str(sum(1 for x in wrong if cond(x)))
    row = [str(len(wrong)), n(lambda x: x["score"] >= s_min), n(lambda x: x["std"] >= c_min), n(lambda x: x["margin"] >= m_min),
           n(lambda x: x["score"] >= s_min and x["std"] >= c_min), n(lambda x: x["score"] >= s_min and x["margin"] >= m_min),
           n(lambda x: x["std"] >= c_min and x["margin"] >= m_min), n(lambda x: x["score"] >= s_min and x["std"] >= c_min and x["margin"] >= m_min)]
    return (s_min, c_min, m_min), table(["wrong reads outside settled frames", "score >= lowest settled", "contrast >= lowest settled", "margin >= lowest settled",
                                          "score and contrast", "score and margin", "contrast and margin", "all three"], [row])


def contrast_table(reads, proto):
    rows = []
    for lo, hi in CONTRAST_BINS:
        rs = [x for x in reads if x["proto"] == proto and x["known"] and lo <= x["std"] < hi]
        if not rs:
            continue
        wrong = [x for x in rs if x["best"] != x["truth"]]
        rows.append([f"{lo} to {hi}", str(len(rs)), str(len(wrong)), f"{len(wrong) / len(rs):.0%}", fmt(describe([x["score"] for x in wrong])) if wrong else "-"])
    return table(["name-band contrast (std of gray), tabulation bins", "reads", "wrong", "wrong share", "wrong reads' score min / median / max"], rows)


def time_profile(reads, proto):
    rows = []
    for lo, hi in OFFSET_BINS:
        cells = [f"{lo:+.1f} to {hi:+.1f} s"]
        for role in ("chosen", "other"):
            rs = [x for x in reads if x["proto"] == proto and x["known"] and x["role"] == role and x["offset"] is not None and lo <= x["offset"] < hi]
            cells.append(f"{sum(1 for x in rs if x['best'] == x['truth'])}/{len(rs)}" if rs else "-")
            cells.append(f"{np.mean([x['score'] for x in rs]):.2f}" if rs else "-")
        nf = [x for x in reads if x["proto"] == proto and x["known"] and x["category"] == CATEGORIES[6] and x["offset"] is not None and lo <= x["offset"] < hi]
        cells.append(f"{sum(1 for x in nf if x['best'] == x['truth'])}/{len(nf)}" if nf else "-")
        rows.append(cells)
    return table(["offset from the selection's first frame", "chosen: right/reads", "chosen: mean score", "other: right/reads", "other: mean score",
                  "next set fading in: right/reads"], rows)


def stale_timeline(prep, truth):
    """Per visit: what the digit reader showed in the first moments after the opening, and when it first showed the real balance for good."""
    digits = build_digit_reads(prep)
    rows = []
    for key, rec in truth["recordings"].items():
        for v in rec["visits"]:
            rs = [x for x in digits if x["rec"] == key and x["visit"] == v["id"]]
            if not rs:
                continue
            first_sel = v["selections"][0]["t0"] - ra.PRE if v["selections"] else v["open"][1]
            window = [x for x in rs if x["t"] >= v["open"][0] and x["t"] < first_sel]
            seq = []
            for x in window:
                if not seq or seq[-1][0] != x["best"]:
                    seq.append((x["best"], x["since_open"]))
            prior = "start of the match" if (key, v["id"]) in (("A", "A1"), ("B", "B1")) else "a visit that ended at zero"
            if v["balance"] is None:
                rows.append([f"{key} {v['id']}", "unlabeled", prior, " then ".join(f"{d} from {t:.2f}" for d, t in seq[:4]), "-", "no truth"])
                continue
            real = str(v["balance"])
            settled = None
            for i, x in enumerate(window):
                if all(y["best"] == real for y in window[i:]):
                    settled = x["since_open"]
                    break
            stale = [x for x in window if x["best"] != real]
            rows.append([f"{key} {v['id']}", str(v["balance"]), prior, " then ".join(f"{d} from {t:.2f}" for d, t in seq[:4]),
                         f"{max(x['since_open'] for x in stale):.2f}" if stale else "none", f"{settled:.2f}" if settled is not None else "-"])
    return table(["visit", "real balance", "what preceded it", "digit the reader showed (from seconds after the opening)", "last second a wrong digit was read",
                  "reads the real digit for good from (s)"], rows)


def crossfade_tables(prep):
    digits = build_digit_reads(prep)
    after_sel = [x for x in digits if x["state"] == "changing" and x["since_sel"] is not None and ra.DIGIT_CHANGE[0] <= x["since_sel"] < ra.DIGIT_CHANGE[1]]
    rows = []
    for lo in np.arange(0.10, 0.35, 0.05):
        rs = [x for x in after_sel if lo <= x["since_sel"] < lo + 0.05]
        if not rs:
            continue
        new = sum(1 for x in rs if x["truth"] is not None and x["best"] == str(x["truth"] - 1))
        old = sum(1 for x in rs if x["truth"] is not None and x["best"] == str(x["truth"]))
        rows.append([f"+{lo:.2f} to +{lo + 0.05:.2f} s", str(len(rs)), str(old), str(new), str(len(rs) - old - new), fmt(describe([x["margin"] for x in rs]))])
    t1 = table(["after a selection (offset from its first frame)", "reads", "old value", "new value", "neither", "margin min / median / max"], rows)
    reopen = [x for x in digits if x["state"] in ("stale", "changing") and x["since_open"] < ra.STALE_FADE_END and x["since_sel"] is None]
    rows = []
    for lo in np.arange(0.0, 0.30, 0.05):
        rs = [x for x in reopen if lo <= x["since_open"] < lo + 0.05]
        if not rs:
            continue
        zero = sum(1 for x in rs if x["best"] == "0")
        rows.append([f"{lo:.2f} to {lo + 0.05:.2f} s", str(len(rs)), str(zero), str(len(rs) - zero), fmt(describe([x["margin"] for x in rs]))])
    t2 = table(["after a reopen (seconds from the opening, visits that open stale)", "reads", "read as 0", "read as another digit", "margin min / median / max"], rows)
    return t1, t2


def unknown_table(reads):
    rows = []
    groups = defaultdict(list)
    for x in reads:
        if x["proto"] == "P2" and not x["known"]:
            groups[(x["rec"], x["truth"])].append(x)
    for (rec, card), rs in sorted(groups.items()):
        settled = [x for x in rs if x["category"] == SETTLED]
        trans = [x for x in rs if x["category"] != SETTLED]
        winners = Counter(x["best"] for x in settled).most_common(2)
        rows.append([f"{rec} frames, reference from the other recording", card, str(len(settled)), f"{max(x['score'] for x in settled):.3f}" if settled else "-",
                     "; ".join(f"{b} ({n})" for b, n in winners) or "-", str(len(trans)), f"{max(x['score'] for x in trans):.3f}" if trans else "-"])
    return table(["evaluated frames", "card the reference did not contain", "settled reads", "highest settled score", "reference it was read as (count)",
                  "transitional reads", "highest transitional score"], rows)


def position_tables(reads):
    stable = [x for x in reads if x["proto"] == "P1" and x["category"] == SETTLED]
    combos = defaultdict(list)
    for x in stable:
        combos[(x["truth"], x["slot"])].append(x)
    cards = sorted({x["truth"] for x in stable})
    rows, missing = [], 0
    for card in cards:
        cells = [card]
        for p in range(3):
            rs = combos.get((card, p))
            if rs:
                cells.append(f"{sum(1 for x in rs if x['best'] == card)}/{len(rs)} reads, {len({x['visit'] for x in rs})} visit(s), lowest {min(x['score'] for x in rs):.2f}")
            else:
                cells.append("no evidence")
                missing += 1
        rows.append(cells)
    grid = table(["card", "left", "middle", "right"], rows)
    eff = []
    for card in cards:
        means = {p: float(np.mean([x["score"] for x in combos[(card, p)]])) for p in range(3) if combos.get((card, p))}
        if len(means) >= 2:
            eff.append([card, ", ".join(f"{POSITIONS[p]} {m:.3f}" for p, m in sorted(means.items())), f"{max(means.values()) - min(means.values()):.3f}"])
    return grid, missing, table(["card (seen at two or more positions)", "mean settled score by position", "largest difference between positions"], eff)


def by_visit_table(reads, proto="P1"):
    rows = []
    keys = sorted({(x["rec"], x["visit"]) for x in reads})
    for rec, vid in keys:
        rs = [x for x in reads if x["rec"] == rec and x["visit"] == vid and x["proto"] == proto and x["known"]]
        sets = sorted({"/".join(c[:2] for c in x["set"]) for x in rs})
        st = [x for x in rs if x["category"] == SETTLED]
        tr = [x for x in rs if x["category"] != SETTLED]
        rows.append([f"{rec} {vid}", "; ".join(sets), f"{sum(1 for x in st if x['best'] == x['truth'])}/{len(st)}",
                     f"{sum(1 for x in tr if x['best'] == x['truth'])}/{len(tr)}" if tr else "-"])
    return table(["recording and visit", "offer set(s), card initials in position order", "settled reads right/total", "transitional reads right/total"], rows)


# ------------------------------------------------------------------------------------------------ the report
def report(prep, truth):
    reads = build_name_reads(prep)
    out = []
    ref, over_table, worst = confidence_overlap(reads, "P1")
    out.append("## 1. Failure taxonomy (card names, P1: the overview as the reference, known cards)\n")
    out.append(taxonomy(reads, "P1"))
    out.append("\n## 2. Observations whose apparent confidence is misleading (P1)\n")
    out.append(f"Settled frames produced {ref['n']} right reads with a lowest score of {ref['min_score']:.3f}, a median of {ref['median_score']:.3f} and a lowest margin "
               f"of {ref['min_margin']:.3f}. Wrong reads outside settled frames compared with those figures (a comparison, not a threshold):\n")
    out.append(over_table)
    out.append("\nThe wrong reads with the highest scores:\n")
    out.append(table(["recording", "visit", "container time (s)", "offset from selection (s)", "role", "truth", "read as", "score", "margin", "contrast"],
                     [[x["rec"], x["visit"], f"{x['t']:.3f}", "-" if x["offset"] is None else f"{x['offset']:+.2f}", x["role"] or "-", x["truth"], x["best"],
                       f"{x['score']:.3f}", f"{x['margin']:.3f}", f"{x['std']:.1f}"] for x in worst]))
    (s_min, c_min, m_min), joint = joint_overlap(reads, "P1")
    out.append(f"\nAgainst the three settled minima together (score {s_min:.3f}, contrast {c_min:.1f}, margin {m_min:.3f}); these minima come from the same footage, so this describes the sample and is not a rule:\n")
    out.append(joint)
    out.append("\n## 3. Name-band contrast against errors (P1, known cards)\n")
    out.append(contrast_table(reads, "P1"))
    out.append("\n## 4. Profile over the selection sequence (P1; descriptive, one session; not a timing rule)\n")
    out.append(time_profile(reads, "P1"))
    out.append("\n## 5. Cross-recording reader and unknown cards (P2)\n")
    out.append(taxonomy(reads, "P2"))
    ref2 = settled_reference(reads, "P2")
    out.append(f"\nSettled known cards under P2: {ref2['n']} right reads, lowest score {ref2['min_score']:.3f}.\n")
    out.append(unknown_table(reads))
    out.append("\n## 6. Card-and-position coverage and position effect (P1, settled reads)\n")
    grid, missing, eff = position_tables(reads)
    out.append(grid)
    out.append(f"\nCombinations with no evidence: {missing} of {11 * 3}.\n")
    out.append(eff)
    out.append("\n## 7. Stale zero on a reopened shop\n")
    out.append(stale_timeline(prep, truth))
    t1, t2 = crossfade_tables(prep)
    out.append("\n## 8. Ambiguity of the balance digit during cross-fades\n")
    out.append(t1)
    out.append("\n")
    out.append(t2)
    out.append("\n## 9. Results by recording, visit and offer set (P1)\n")
    out.append(by_visit_table(reads))
    return "\n".join(out)


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    truth_path, images_root, recordings_dir = argv
    with open(truth_path, encoding="utf-8") as handle:
        truth = json.load(handle)
    prep = ra.prepare(truth, images_root, recordings_dir)
    print("\n".join(prep["lines"]))
    print(report(prep, truth))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
