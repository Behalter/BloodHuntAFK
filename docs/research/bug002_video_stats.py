"""BUG-002: summarize two timelines written by bug002_video_timeline.py (window times are specific to
the two Nov 28 Kingpin/Capwolf recordings and need adjusting for other clips)."""
import csv, sys, statistics
def load(p): return list(csv.DictReader(open(p, encoding='utf-8')))
def f(r, k): return float(r[k])
def stats(name, rows, lo, hi):
    w = [r for r in rows if lo <= f(r,'t') < hi]
    print("==", name, "window %.1f-%.1f s, %d samples" % (lo, hi, len(w)))
    known = lambda r: r['phase'] in ('preparation','combat')
    print(" phase recognised (prep/combat): %d/%d = %.0f%%" % (sum(map(known, w)), len(w), 100*sum(map(known, w))/len(w)))
    for state in ('clear','blocked','unknown'):
        s = [r for r in w if r['ab_state'] == state]
        if s: print("   ability %-8s n=%2d phase-recognised %2d (%.0f%%)" % (state, len(s), sum(map(known, s)), 100*sum(map(known, s))/len(s)))
    # F-icon probe cleanliness in frames where phase was unknown
    unk = [r for r in w if r['phase'] == 'unknown']
    pr = sum(r['probe'] != 'unknown' for r in unk)
    print(" frames with phase unknown: %d; F-icon probe still classified in %d of them (%.0f%%)" % (len(unk), pr, 100*pr/max(len(unk),1)))
    # combat routes
    print(" combat banner >=.86: %d | header>=.88: %d | boss route (obj>=.90 & bar>=180): %d | bar>=180: %d" % (
        sum(f(r,'combat')>=.86 for r in w), sum(f(r,'header')>=.88 for r in w),
        sum(f(r,'boss_obj')>=.90 and int(r['bar'])>=180 for r in w), sum(int(r['bar'])>=180 for r in w)))
    b = [f(r,'boss_obj') for r in w if int(r['bar'])>=180]
    if b: print(" boss_obj while boss bar visible: n=%d min %.3f median %.3f max %.3f; >=.90: %d (%.0f%%)  within .05 below threshold: %d" % (
        len(b), min(b), statistics.median(b), max(b), sum(x>=.9 for x in b), 100*sum(x>=.9 for x in b)/len(b), sum(.85<=x<.9 for x in b)))
    # recovery-gate analogue: runs of >=3 identical recognised (phase,probe) with ability clear
    best = run = 0; prev = None
    for r in w:
        k = (r['phase'], r['probe']); ok = known(r) and r['probe'] != 'unknown' and r['ab_state'] == 'clear'
        run = (run + 1 if k == prev else 1) if ok else 0
        prev = k if ok else None
        best = max(best, run)
    print(" longest run of identical recognised phase/Rune with ability clear (gate needs 3): %d" % best)
    gates = 0; run = 0; prev = None
    for r in w:
        k = (r['phase'], r['probe']); ok = known(r) and r['probe'] != 'unknown' and r['ab_state'] == 'clear'
        run = (run + 1 if k == prev else 1) if ok else 0
        prev = k if ok else None
        gates += run == 3
    print(" number of times the 3-in-a-row clear gate would be satisfied: %d" % gates)
# argv: <primary timeline csv> <comparison timeline csv>
a = load(sys.argv[1]); b = load(sys.argv[2])
stats("PRIMARY clip (boss wave + stuns)", a, 13.0, 53.5)
stats("PRIMARY clip, preparation part", a, 0.0, 13.0)
stats("COMPARISON clip, boss-bar part (no stun)", b, 25.0, 31.0)
stats("COMPARISON clip, whole pre-ending part", b, 0.0, 31.0)
