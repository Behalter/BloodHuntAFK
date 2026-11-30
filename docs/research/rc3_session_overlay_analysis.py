"""RC3 sessions: corrected cancel timeline, shop-overlay episodes against the phase, and every boss-column row.
Usage: python -I docs/research/rc3_session_overlay_analysis.py <folder holding the two session folders>"""
import csv, sys, collections
from pathlib import Path
R = Path(sys.argv[1])
S1, S2 = "wave_session_20261130_145355_622", "wave_session_20261130_145814_239"

def load(n, f):
    rows = list(csv.DictReader((R / n / f).open(newline="", encoding="utf-8")))
    for r in rows:
        if "seconds" in r: r["t"] = float(r["seconds"])
    return rows

# ---- A (corrected): the LAST cancel attempt
a, s = load(S1, "actions.csv"), load(S1, "samples.csv")
cancel = [r for r in a if r["intent"] == "cancel" and r["status"] == "attempt"][-1]
act_ack = [r for r in a if r["intent"] == "activate" and r["status"] == "acknowledged" and r["t"] < cancel["t"]][-1]
first_cd = next(r for r in s if r["t"] > cancel["t"] and r["visible_rune"] == "cooldown")
shop = next(r for r in s if r["t"] > cancel["t"] and r["screen"] == "blessing_shop")
unack = [r for r in a if r["status"] == "unacknowledged"][-1]
print("A) last cancel tap %.3f | activation ack %.3f (tap is %.3f s later) | first cooldown %.3f (%.3f s after tap, %.3f s after activation ack) | shop %.3f | unack %.3f (%.3f s after shop)" % (
    cancel["t"], act_ack["t"], cancel["t"] - act_ack["t"], first_cd["t"], first_cd["t"] - cancel["t"], first_cd["t"] - act_ack["t"], shop["t"], unack["t"], unack["t"] - shop["t"]))
print("   cancel deadline would have been %.3f s; overlay arrived %.3f s after the tap (deadline unexpired)" % (cancel["t"] + 3, shop["t"] - cancel["t"]))
print("   observations after tap:", [(r["t"], r["screen"], r["visible_rune"]) for r in s if cancel["t"] <= r["t"] <= unack["t"]])

# ---- overlay vs phase, both sessions
for tag, n in (("S1", S1), ("S2", S2)):
    a, s = load(n, "actions.csv"), load(n, "samples.csv")
    print("\n== %s blessing_shop episodes against the phase around them" % tag)
    eps, cur = [], None
    for r in s:
        if r["screen"] == "blessing_shop":
            if cur and r["t"] - cur[1] <= 1.0: cur[1] = r["t"]; cur[2] += 1
            else:
                if cur: eps.append(cur)
                cur = [r["t"], r["t"], 1]
        elif cur and r["t"] - cur[1] > 1.0:
            eps.append(cur); cur = None
    if cur: eps.append(cur)
    # phase run starts (consolidated screen label)
    runs, last = [], None
    for r in s:
        lab = r["raw_phase"] if r["raw_phase"] in ("preparation", "combat") else None
        if lab and lab != last:
            runs.append((r["t"], lab)); last = lab
    pend = []
    open_ = None
    for r in a:
        if r["status"] == "attempt": open_ = (r["intent"], r["t"])
        elif r["status"] in ("acknowledged", "unacknowledged", "reconciled", "interrupted") and open_ and r["intent"] == open_[0]:
            pend.append((open_[0], open_[1], r["t"])); open_ = None
    for lo, hi, n_ in eps:
        before = [x for x in runs if x[0] <= lo]
        ph = before[-1] if before else None
        over = [p for p in pend if p[1] <= hi and p[2] >= lo]
        print("   shop %.1f-%.1f (%d samples): phase %s began %.1f s earlier | pending tap overlapping: %s" % (
            lo, hi, n_, ph[1] if ph else "?", lo - ph[0] if ph else -1, over or "none"))
    print("   prep phase starts:", [round(t, 1) for t, p in runs if p == "preparation"][:12])
    print("   screens seen with shop label per second (S) count:", len([r for r in s if r["screen"] == "blessing_shop"]))

# ---- B: every boss-column row
t = load(S2, "detector_trace.csv")
print("\nB) trace rows with boss columns filled (cue / panel / ring / applied / label)")
for r in t:
    if r["boss_cue"] != "":
        print("   %9.3f cue %-7s panel %-7s ring %-9s applied %-2s label %s/%s trigger %s" % (
            float(r["seconds"]), r["boss_cue"], r["boss_panel"], r["boss_ring"], r["boss_applied"], r["label_screen"], r["label_rune"], r["trigger"]))
print("   trigger rows:", [(r["seconds"], r["trigger"]) for r in t if r["trigger"]])
s2 = load(S2, "samples.csv")
print("   S2 samples 236-252 (screen, rune, raw_phase, reason):")
for r in s2:
    if 236 <= r["t"] <= 252: print("     %8.3f %-12s %-9s %-12s %s" % (r["t"], r["screen"], r["visible_rune"], r["raw_phase"], r["reason"]))
