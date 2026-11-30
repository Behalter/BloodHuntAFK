"""Offline analysis of the two private RC2 Kingpin session folders (BUG-002).

The session CSVs are private and are NOT in this repository. Usage:
    python -I docs/research/bug002_session_csv_analysis.py <folder holding the two session folders>
Read-only; prints aggregate counts and timings only.
"""
import csv, sys, collections, statistics
from pathlib import Path

ROOT = Path(sys.argv[1])
SESS = {"S1": "wave_session_20261129_010629_848", "S2": "wave_session_20261129_011847_869"}


def load(name):
    d = ROOT / name
    with (d / "samples.csv").open(newline="", encoding="utf-8") as f:
        s = list(csv.DictReader(f))
    for r in s:
        r["t"] = float(r["seconds"])
    with (d / "actions.csv").open(newline="", encoding="utf-8") as f:
        a = list(csv.DictReader(f))
    for r in a:
        r["t"] = float(r["seconds"])
    return s, a


def key(r):
    return (r["screen"], r["visible_rune"])


def rawkey(r):
    return (r["raw_phase"], r["raw_rune"], r["raw_screen"], r["reason"])


def cnt(rows, fn=key):
    return collections.Counter(fn(r) for r in rows).most_common()


for tag, name in SESS.items():
    s, a = load(name)
    print("=" * 70)
    print(tag, name, "samples", len(s), "actions", len(a))
    gaps = [b["t"] - x["t"] for x, b in zip(s, s[1:])]
    print("sample interval s: median %.3f  max %.3f  >1.0s: %d  >2.0s: %d  span %.1f..%.1f" % (
        statistics.median(gaps), max(gaps), sum(g > 1 for g in gaps), sum(g > 2 for g in gaps), s[0]["t"], s[-1]["t"]))
    print("match values:", sorted(set(r["match"] for r in s)))
    ev = {x["status"]: x["t"] for x in a if not x["intent"]}
    stun = next(x["t"] for x in a if x["status"] == "stun_detected")
    hud = next((x["t"] for x in a if x["status"] == "hud_suspended"), None)
    term = next((x["t"] for x in a if x["status"] == "terminated"), None)
    latch = [x for x in a if x["status"] in ("match_ending", "closeout", "latched") or "ending" in x["details"]]
    last_ack_cancel = max(x["t"] for x in a if x["intent"] == "cancel" and x["status"] == "acknowledged")
    print("last ack cancel %.3f  hud_suspended %s  stun_detected %.3f  terminated %s" % (last_ack_cancel, hud, stun, term))
    print("statuses:", collections.Counter(x["status"] for x in a))
    print("non-action events:")
    for x in a:
        if not x["intent"]:
            print("  %.3f %-22s %s" % (x["t"], x["status"], x["details"][:90]))

    # whole-session screen/rune bucket timeline (10 s)
    print("\n10s buckets (dominant screen/rune, unknown fraction):")
    b = collections.defaultdict(list)
    for r in s:
        b[int(r["t"] // 10) * 10].append(r)
    for t0 in sorted(b):
        rows = b[t0]
        c = collections.Counter(key(r) for r in rows).most_common(2)
        unk = sum(r["screen"] == "unknown" for r in rows)
        mark = ""
        if t0 <= stun < t0 + 10:
            mark = " <== stun_detected"
        if hud and t0 <= hud < t0 + 10:
            mark += " <== hud_suspended"
        print("  %5.0f n=%2d unk=%2d %s%s" % (t0, len(rows), unk, c, mark))

    # windows
    pre30 = [r for r in s if stun - 30 <= r["t"] <= stun]
    before_hud = [r for r in s if last_ack_cancel < r["t"] <= (hud or stun)]
    gap_hud_stun = [r for r in s if (hud or stun) < r["t"] <= stun]
    after = [r for r in s if r["t"] > stun]
    print("\nwindow last_ack_cancel -> hud_suspended/stun:", len(before_hud), cnt(before_hud))
    print("window hud_suspended -> stun_detected:", len(gap_hud_stun), cnt(gap_hud_stun))
    print("30s preceding stun_detected:", len(pre30), "unknown:", sum(r["screen"] == "unknown" for r in pre30))
    print("strictly after stun_detected:", len(after), cnt(after))
    print("  raw-phase/rune/screen/reason after stun:", cnt(after, rawkey))
    print("  markers after stun:", collections.Counter(r["markers"] for r in after).most_common(5))
    dis = [r for r in s if r["raw_phase"] != r["screen"] and r["screen"] != "unknown" and r["reason"] != "wave_observed"]
    print("raw/visible disagreements (all samples): rune", sum(r["raw_rune"] != r["visible_rune"] and r["screen"] in ("preparation", "combat") for r in s),
          "| classifier_disagreement rows:", sum(r["reason"] == "classifier_disagreement" for r in s))
    print("reason counts all:", collections.Counter(r["reason"] for r in s))

    # runs of unknown after the last known-good before stun
    print("\nlongest unknown runs (screen==unknown):")
    runs, cur = [], None
    for r in s:
        if r["screen"] == "unknown":
            if cur is None:
                cur = [r["t"], r["t"], 1]
            else:
                cur[1], cur[2] = r["t"], cur[2] + 1
        elif cur:
            runs.append(cur); cur = None
    if cur:
        runs.append(cur)
    for x in sorted(runs, key=lambda x: -x[2])[:6]:
        print("  %.2f..%.2f  n=%d  (%.1fs)" % (x[0], x[1], x[2], x[1] - x[0]))

    # three-consecutive-identical recognized observation test after stun
    def run3(rows):
        best = 0
        n = 0
        prev = None
        for r in rows:
            k = key(r)
            if k == prev and k[0] in ("preparation", "combat") and k[1] != "unknown":
                n += 1
            else:
                n = 1 if (k[0] in ("preparation", "combat") and k[1] != "unknown") else 0
            prev = k
            best = max(best, n)
        return best
    print("longest streak of identical recognized phase/rune after stun:", run3(after), "| 30s before stun:", run3(pre30))

    # when the unknown run began relative to events
    first_unknown_after_ack = next((r["t"] for r in s if r["t"] > last_ack_cancel and r["screen"] == "unknown"), None)
    print("first unknown after last ack cancel: %s" % first_unknown_after_ack)
    # last unknown-free recognized row before stun
    prev_known = [r for r in s if r["t"] < stun and r["screen"] in ("preparation", "combat")]
    if prev_known:
        print("last recognized prep/combat before stun: %.3f %s" % (prev_known[-1]["t"], key(prev_known[-1])))
    # rows between stun and termination detail dump (first 40)
    print("\nfirst 45 rows from last-ack-cancel+2s window to stun+6s (t screen rune | raw_phase raw_rune raw_screen reason):")
    lo = (hud or stun) - 4
    for r in s:
        if lo <= r["t"] <= stun + 6:
            print("  %7.2f %-13s %-9s | %-12s %-8s %-13s %s" % (r["t"], r["screen"], r["visible_rune"], r["raw_phase"], r["raw_rune"], r["raw_screen"], r["reason"]))


# ---- Onset alignment: when does the HUD first go unknown, relative to the last cancel acknowledgement,
# ---- to the earlier waves, and to the first logged stun signal?
print("=" * 70)
print("ONSET ALIGNMENT")
for tag, name in SESS.items():
    s, a = load(name)
    acts = [(x["t"], x["intent"], x["status"]) for x in a if x["intent"]]
    cancels = [t for t, i, st in acts if i == "cancel" and st == "acknowledged"]
    activations = [t for t, i, st in acts if i == "activate" and st == "attempt"]
    last = cancels[-1]
    first_unknown = next(r["t"] for r in s if r["t"] > last and r["screen"] == "unknown")
    stun = next(x["t"] for x in a if x["status"] == "stun_detected")
    between = [(r["screen"], r["visible_rune"]) for r in s if last < r["t"] < first_unknown]
    print(tag, "last cancel ack %.2f; first unknown %.2f (+%.2f s); stun_detected %.2f (+%.2f s after onset)" % (
        last, first_unknown, first_unknown - last, stun, stun - first_unknown))
    print("   rows between last cancel ack and onset:", len(between), dict(collections.Counter(between)))
    for c in cancels[:-1]:
        nxt = next((t for t in activations if t > c), None)
        if nxt:
            rows = [r for r in s if c < r["t"] <= nxt]
            print("   earlier wave: cancel ack %.1f -> next activation %.1f: %d rows, %d unknown" % (
                c, nxt, len(rows), sum(r["screen"] == "unknown" for r in rows)))
