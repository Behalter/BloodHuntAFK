"""RC3 sessions: cadence, boss-path rows and the acknowledgement timeline (private data not included).
Usage: python -I docs/research/rc3_session_analysis.py <folder holding the two session folders>
Note: the Finding A block at the end picks the FIRST cancel of session 1; rc3_session_overlay_analysis.py uses the last."""
import csv, sys, collections, statistics
from pathlib import Path
R = Path(sys.argv[1])
S1, S2 = "wave_session_20261130_145355_622", "wave_session_20261130_145814_239"

def load(n, f):
    rows = list(csv.DictReader((R / n / f).open(newline="", encoding="utf-8")))
    for r in rows:
        if "seconds" in r: r["t"] = float(r["seconds"])
    return rows

for tag, n in (("S1", S1), ("S2", S2)):
    a, s, t = load(n, "actions.csv"), load(n, "samples.csv"), load(n, "detector_trace.csv")
    print("=" * 70); print(tag, n, "| actions", len(a), "samples", len(s), "trace rows", len(t))
    gaps = [y["t"] - x["t"] for x, y in zip(s, s[1:])]
    print("C) cadence: samples %d span %.1f..%.1f s | interval median %.3f max %.3f | >0.6 s: %d | >1.0 s: %d" % (
        len(s), s[0]["t"], s[-1]["t"], statistics.median(gaps), max(gaps), sum(g > .6 for g in gaps), sum(g > 1 for g in gaps)))
    print("   match values:", sorted({r["match"] for r in s}), "| statuses:", dict(collections.Counter(r["status"] for r in a)))
    print("   non-routine events:")
    for r in a:
        if not r["intent"] or r["status"] in ("unacknowledged", "terminated"):
            print("     %9.3f %-22s %s" % (r["t"], r["status"], r["details"][:110]))
    trig = collections.Counter(r["trigger"] for r in t if r["trigger"])
    print("   trace triggers:", dict(trig), "| boss_applied=1 rows:", sum(r["boss_applied"] == "1" for r in t),
          "| boss columns present:", all(k in t[0] for k in ("boss_cue", "boss_panel", "boss_ring", "boss_applied")) if t else None)

# ---- Finding A: session 1 timeline
a, s, t = load(S1, "actions.csv"), load(S1, "samples.csv"), load(S1, "detector_trace.csv")
print("\n" + "=" * 70 + "\nA) session 1 acknowledgement timeline")
for r in a:
    if r["intent"]: print("   %9.3f %-9s %-14s %s" % (r["t"], r["intent"], r["status"], r["details"][:70]))
print("   samples 117.5 - 122.5 (screen, visible_rune, raw_phase, reason):")
for r in s:
    if 117.5 <= r["t"] <= 122.5:
        print("     %8.3f %-14s %-9s %-12s %s" % (r["t"], r["screen"], r["visible_rune"], r["raw_phase"], r["reason"]))
cancel = next(r for r in a if r["intent"] == "cancel" and r["status"] == "attempt")
act_ack = [r for r in a if r["intent"] == "activate" and r["status"] == "acknowledged" and r["t"] < cancel["t"]][-1]
first_cd = next(r for r in s if r["t"] > cancel["t"] and r["visible_rune"] == "cooldown")
shop = next(r for r in s if r["t"] > cancel["t"] and r["screen"] == "blessing_shop")
term = next(r for r in a if r["status"] == "terminated")
unack = next(r for r in a if r["status"] == "unacknowledged")
print("   activation ack %.3f | cancel attempt %.3f (%.3f s after activation ack) | first cooldown %.3f (%.3f s after tap; %.3f s after activation ack) | shop %.3f | unack %.3f | terminated %.3f" % (
    act_ack["t"], cancel["t"], cancel["t"] - act_ack["t"], first_cd["t"], first_cd["t"] - cancel["t"], first_cd["t"] - act_ack["t"], shop["t"], unack["t"], term["t"]))
print("   Rune values between tap and overlay:", [(round(r["t"], 2), r["visible_rune"]) for r in s if cancel["t"] <= r["t"] <= shop["t"]])
print("   termination text:", term["details"])
print("   trace rows near abort (trigger, label_screen, rune_probe, ab_state):", [(r["seconds"], r["trigger"], r["label_screen"], r["rune_probe"], r["ab_state"]) for r in t if 118 <= float(r["seconds"]) <= 122][:12])
# was the shop open before? how long on screen
shop_rows = [r for r in s if r["screen"] == "blessing_shop"]
print("   blessing_shop samples in session:", len(shop_rows), [round(r["t"], 1) for r in shop_rows][:10])

# ---- Finding B: session 2
a, s, t = load(S2, "actions.csv"), load(S2, "samples.csv"), load(S2, "detector_trace.csv")
print("\n" + "=" * 70 + "\nB) session 2 boss path")
ap = [r for r in t if r["boss_applied"] == "1"]
print("   boss_applied=1 rows:", len(ap), [round(float(r["seconds"]), 2) for r in ap])
for r in ap: print("     t=%s cue=%s panel=%s ring=%s label=%s/%s raw_phase=%s trigger=%s" % (r["seconds"], r["boss_cue"], r["boss_panel"], r["boss_ring"], r["label_screen"], r["label_rune"], r["raw_phase"], r["trigger"]))
print("   boss columns non-blank rows:", sum(r["boss_cue"] != "" for r in t), "of", len(t))
bc = [r for r in t if r["boss_cue"] != ""]
if bc:
    print("   boss cue min/max %.3f/%.3f | panel when computed min/max %s/%s | ring min/max %s/%s" % (
        min(float(r["boss_cue"]) for r in bc), max(float(r["boss_cue"]) for r in bc),
        min([float(r["boss_panel"]) for r in bc if r["boss_panel"]] or [None]), max([float(r["boss_panel"]) for r in bc if r["boss_panel"]] or [None]),
        min([float(r["boss_ring"]) for r in bc if r["boss_ring"]] or [None]), max([float(r["boss_ring"]) for r in bc if r["boss_ring"]] or [None])))
for r in a:
    if r["status"] in ("boss_phase", "match_complete", "stun_detected", "stun_recovered", "hud_suspended", "terminated", "armed") or r["intent"] in ("replay",):
        print("     %9.3f %-14s %-9s %s" % (r["t"], r["status"], r["intent"], r["details"][:100]))
print("   sample labels around boss_applied rows:")
if ap:
    lo, hi = float(ap[0]["seconds"]) - 3, float(ap[-1]["seconds"]) + 3
    c = collections.Counter((r["screen"], r["visible_rune"], r["reason"]) for r in s if lo <= r["t"] <= hi)
    print("    ", dict(c))
print("   unique match numbers:", sorted({r["match"] for r in s}))
