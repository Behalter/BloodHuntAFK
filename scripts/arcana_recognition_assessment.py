"""Feature #6 (Arcana Store): the OFFLINE, reproducible assessment of how well the BLESSING SHOP can be read from the owner's recordings.

Strictly offline and non-actuating: it decodes private video files and reads private images, prints a report, and sends nothing. It is
not imported by the runtime or the purchase controller, and it sets NO threshold: the readers (scripts/arcana_offline_readers.py) return
scores, and this report only counts what the best score would have been right or wrong about.

How reference and evaluation material are kept apart:
  * CARD NAMES, protocol P1: the reference bands are cut from the two Common Arcana overview screenshots (a different screen, capture and
    scale, rescaled by the card-width ratio); every shop frame of both recordings is evaluation material.
  * CARD NAMES, protocol P2 (cross-recording): the reference bands are the opening frame of every visit of ONE recording, evaluated on all
    frames of the OTHER recording. A card absent from the reference recording is an unknown card for that reader.
  * BALANCE: one reference crop per digit from a named sample; the visit that holds a digit's reference sample is excluded from the
    evaluation of that digit.
Frames of one visit are near-duplicates: the report counts visits and offer sets next to frames and never treats frames as independent.

Truth comes from tests/fixtures/arcana_owner_labels/recording_truth.json (one labeler, container times). The phase boundaries below are
constants read off the full-rate review; the first frame of each selection (t0) is taken from that file.

Usage (from the repository root):
    python -m scripts.arcana_recognition_assessment <recording_truth.json> <images_root> <recordings_dir>
  <images_root> holds Arcana_Overview_Screenshots/ and the evidence frames; <recordings_dir> holds the two original recordings.
"""
import json
import os
import sys
from collections import defaultdict

import numpy as np

from scripts import arcana_offline_readers as rd

# phase boundaries (seconds from a selection's first frame t0), read off the full-rate review of ten selections
PRE = 0.06
EARLY_END = 0.15
ANIM_END = 0.47
DARK_END = 0.53
FADE_END = 0.80
DIGIT_CHANGE = (0.10, 0.35)
STALE_END, STALE_FADE_END = 0.09, 0.30      # a reopened shop shows the stale 0, then cross-fades to the real balance
OPENING_SPAN = 0.04
OVERVIEW_LEFTS = (257, 492, 727, 962, 1197, 1432)
OVERVIEW_ROWS = (("lethal_strike", "deep_freeze", "chain_lightning", "close_quarters", "first_blood", "boss_hunter"),
                 ("final_prey", "iron_body", "indomitable", "ironclad", "swift_evasion"))
OVERVIEW_ROW_Y = {"overview_083224.png": (360, 741), "overview_083247.png": (266, 648)}
OVERVIEW_SCALE = 240.0 / 216.0           # shop card width over overview card width


# ------------------------------------------------------------------------------------------------ pure helpers (unit tested)
def classify_time(t, visit):
    """Phase and truth of container time `t` inside `visit`. Returns (phase, set or None, chosen position or None)."""
    if t < visit["open"][0] + OPENING_SPAN:
        return "opening", visit["set"], None
    current = visit["set"]
    for s in visit["selections"]:
        t0 = s["t0"]
        if t < t0 - PRE:
            break
        if t < t0 + EARLY_END:
            return "animation_early", current, s["position"]
        if t < t0 + ANIM_END:
            return "animation_late", current, s["position"]
        if t < t0 + DARK_END:
            return "dark", current, s["position"]
        if s["after_set"] is None:
            return "closing", current, s["position"]
        if t < t0 + FADE_END:
            return "next_set_fade", s["after_set"], None
        current = s["after_set"]
    return "stable", current, None


def seconds_since_selection(t, visit):
    """Seconds since the most recent selection of `visit` began (t0), counting a selection from 0.06 s before t0; None before the first."""
    last = None
    for s in visit["selections"]:
        if t >= s["t0"] - PRE:
            last = t - s["t0"]
    return last


def digit_truth(t, visit):
    """(digit, state) for the digit DISPLAYED at time `t`. state: 'steady'; 'changing' (a cross-fade: neighbouring values acceptable);
    'stale' (a reopened shop still shows the previous 0 although the balance is higher)."""
    if visit["balance"] is None:
        return None, "unlabeled"
    b = visit["balance"]
    if visit.get("stale_open") and b > 0:
        dt = t - visit["open"][0]
        if dt < STALE_END:
            return 0, "stale"
        if dt < STALE_FADE_END:
            return b, "changing"
    for s in visit["selections"]:
        t0 = s["t0"]
        if t < t0 + DIGIT_CHANGE[0]:
            return b, "steady"
        if t < t0 + DIGIT_CHANGE[1]:
            return b, "changing"
        b -= 1
    return b, "steady"


class Agg:
    """Counts for one group of name readings."""

    def __init__(self):
        self.reads = self.correct = self.wrong = self.unknown = 0
        self.min_correct_score = self.min_correct_margin = 9.0
        self.max_wrong_score = self.max_unknown_score = -9.0
        self.visits = set()
        self.sets = set()

    def add(self, visit_id, set_key, truth, known, best, score, margin):
        self.reads += 1
        self.visits.add(visit_id)
        self.sets.add(set_key)
        if not known:
            self.unknown += 1
            self.max_unknown_score = max(self.max_unknown_score, score)
        elif best == truth:
            self.correct += 1
            self.min_correct_score = min(self.min_correct_score, score)
            self.min_correct_margin = min(self.min_correct_margin, margin)
        else:
            self.wrong += 1
            self.max_wrong_score = max(self.max_wrong_score, score)

    def row(self):
        f = lambda v, lo: "-" if v == lo else f"{v:.3f}"
        known = self.reads - self.unknown
        return [str(self.reads), str(len(self.visits)), str(len(self.sets)), f"{self.correct}/{known}", str(self.wrong),
                str(self.unknown), f(self.min_correct_score, 9.0), f(self.min_correct_margin, 9.0), f(self.max_wrong_score, -9.0),
                f(self.max_unknown_score, -9.0)]


NAME_HEADER = ["reads", "visits", "sets", "argmax right/known", "wrong", "unknown card", "lowest right score", "lowest right margin",
               "highest wrong score", "highest unknown-card score"]


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------ reference builders
def overview_references(images_root):
    import cv2
    from scripts.analyze_video import normalize
    refs = defaultdict(list)
    for name, (y_row1, y_row2) in OVERVIEW_ROW_Y.items():
        img = normalize(cv2.imread(os.path.join(images_root, "Arcana_Overview_Screenshots", name), cv2.IMREAD_COLOR))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        for row, cards in enumerate(OVERVIEW_ROWS):
            for col, card in enumerate(cards):
                left = OVERVIEW_LEFTS[col]
                guess = (y_row1, y_row2)[row]
                best_y, best_n = guess, -1
                for y in range(guess - 25, guess + 26):
                    n = int((gray[y - 10:y + 10, left + 10:left + 206] >= 235).sum())
                    if n > best_n:
                        best_y, best_n = y, n
                half_h = int(round(20 / OVERVIEW_SCALE))
                x0 = left + int(round(10 / OVERVIEW_SCALE))
                band = gray[best_y - half_h - 1:best_y + half_h + 1, x0:x0 + int(round(rd.NAME_W / OVERVIEW_SCALE))]
                refs[card].append(cv2.resize(band, (rd.NAME_W, 40), interpolation=cv2.INTER_CUBIC))
    return dict(refs)


# ------------------------------------------------------------------------------------------------ decoding
def decode_recording(path, visits, detector_template, margin=0.3):
    """Sequentially decode the windows of `visits`; return one record per frame (container time, title score, name bands, digit
    window, price states, body medians, yellow pixels, name-strip change)."""
    import cv2
    from scripts.post_match_detector import MARKERS
    x0, y0, x1, y1 = MARKERS["shop"][1]
    windows = [(v["open"][0] - margin, v["open"][1] + margin, v["id"]) for v in visits]
    cap = cv2.VideoCapture(path)
    records, prev_strip, prev_vid = [], None, None
    while True:
        if not cap.grab():
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        w = next((x for x in windows if x[0] <= t <= x[1]), None)
        if w is None:
            if t > windows[-1][1]:
                break
            continue
        ok, fr = cap.retrieve()
        if not ok:
            break
        title = float(cv2.matchTemplate(cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), detector_template, cv2.TM_CCOEFF_NORMED)[0, 0])
        strip = rd.name_strip(fr)
        change = 0.0 if prev_strip is None or prev_vid != w[2] else float(np.abs(strip - prev_strip).mean())
        prev_strip, prev_vid = strip, w[2]
        records.append({"t": t, "visit": w[2], "title": title, "bands": [rd.name_band(fr, s) for s in range(3)],
                        "window": rd.balance_search(fr), "core": rd.balance_crop(fr), "price": [rd.price_state(fr, s) for s in range(3)],
                        "medians": rd.body_medians(fr), "yellow": rd.yellow_pixels(fr), "change": change})
    cap.release()
    return records


def nearest(records, t):
    return min(records, key=lambda r: abs(r["t"] - t))




def prepare(truth, images_root, recordings_dir):
    """Decode both recordings and build every reference: returns the frame records, the visits, the P1 and P2 name references, the digit
    references and the lines that describe them. Shared by the assessment and the robustness evaluation."""
    import cv2
    from scripts.analyze_video import normalize
    from scripts.post_match_detector import MARKERS, PostMatchDetector
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = np.load(os.path.join(repo, "profiles", "16x9", "wave_templates.npz"))
    tpl = data["post_shop"]
    out = []
    recs = {}
    visits = {}
    for key, rec in truth["recordings"].items():
        visits[key] = {v["id"]: v for v in rec["visits"]}
        recs[key] = decode_recording(os.path.join(recordings_dir, rec["file"]), rec["visits"], tpl)
    out.append(f"frames decoded: " + ", ".join(f"recording {k}: {len(v)}" for k, v in recs.items()))

    # ---- references
    p1 = overview_references(images_root)
    p2 = {}
    for key, rec in truth["recordings"].items():
        refs = defaultdict(list)
        for v in rec["visits"]:
            if v["set"] is None:
                continue
            opening = next(r for r in recs[key] if r["visit"] == v["id"] and r["title"] > 0.9)
            for slot, card in enumerate(v["set"]):
                refs[card].append(opening["bands"][slot])
        p2[key] = dict(refs)
    digit_refs = {}
    for digit, (key, t) in truth["reference_samples"]["digits"].items():
        digit_refs[digit] = [nearest(recs[key], t)["core"]]
    ref_visit_of_digit = {d: next(v["id"] for v in truth["recordings"][k]["visits"] if v["open"][0] <= t <= v["open"][1])
                          for d, (k, t) in truth["reference_samples"]["digits"].items()}
    out.append("reference material: P1 = " + ", ".join(sorted(p1)) + f" ({sum(len(x) for x in p1.values())} bands from two scroll positions of one interface); "
               f"P2 cards per recording: " + "; ".join(f"{k}: {len(v)} cards" for k, v in p2.items()))
    return {"recs": recs, "visits": visits, "p1": p1, "p2": p2, "digit_refs": digit_refs, "ref_visit_of_digit": ref_visit_of_digit, "lines": out}


def assess(truth, images_root, recordings_dir):
    import cv2
    from scripts.analyze_video import normalize
    from scripts.post_match_detector import MARKERS, PostMatchDetector
    prep = prepare(truth, images_root, recordings_dir)
    recs, visits, p1, p2, digit_refs, ref_visit_of_digit = (prep[k] for k in ("recs", "visits", "p1", "p2", "digit_refs", "ref_visit_of_digit"))
    out = list(prep["lines"])

    # ---- names
    groups = ["opening frame", "stable, as bright as at opening", "stable, lighter than at opening (hover inferred)",
              "stable after the set changed", "animation early (-0.06 to +0.15 s): chosen card",
              "animation early: other cards", "animation late (+0.15 to +0.47 s): chosen card", "animation late: other cards",
              "dark / closing (+0.47 s on)", "next set fading in (+0.53 to +0.80 s)"]
    agg = {proto: {g: Agg() for g in groups} for proto in ("P1", "P2")}
    cover = {"P1": defaultdict(lambda: [0, 0]), "P2": defaultdict(lambda: [0, 0])}      # (card, position) -> [reads, right], stable frames only
    opening_median = {}
    for key, rl in recs.items():
        for v in truth["recordings"][key]["visits"]:
            frames = [r for r in rl if r["visit"] == v["id"] and r["title"] > 0.9]
            if frames:
                opening_median[v["id"]] = frames[0]["medians"]
    title_mid = 0
    for key, rl in recs.items():
        other = [k for k in recs if k != key][0]
        for r in rl:
            if 0.1 < r["title"] < 0.9:
                title_mid += 1
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            if v["set"] is None:
                continue
            phase, cur, chosen = classify_time(r["t"], v)
            for slot in range(3):
                truth_card = cur[slot]
                if phase == "opening":
                    g = "opening frame"
                elif phase == "stable":
                    after_change = bool(v["selections"]) and r["t"] > v["selections"][0]["t0"] + FADE_END
                    lighter = r["medians"][slot] - opening_median[v["id"]][slot] > 5
                    g = ("stable after the set changed" if after_change else
                         "stable, lighter than at opening (hover inferred)" if lighter else "stable, as bright as at opening")
                elif phase == "animation_early":
                    g = "animation early (-0.06 to +0.15 s): chosen card" if slot == chosen else "animation early: other cards"
                elif phase == "animation_late":
                    g = "animation late (+0.15 to +0.47 s): chosen card" if slot == chosen else "animation late: other cards"
                elif phase in ("dark", "closing"):
                    g = "dark / closing (+0.47 s on)"
                else:
                    g = "next set fading in (+0.53 to +0.80 s)"
                for proto, refs in (("P1", p1), ("P2", p2[other])):
                    best, score, margin = rd.best_and_margin(rd.name_scores(r["bands"][slot], refs))
                    known = truth_card in refs
                    agg[proto][g].add(r["visit"], tuple(cur), truth_card, known, best, score, margin)
                    if phase == "stable" and known:
                        c = cover[proto][(truth_card, slot)]
                        c[0] += 1
                        c[1] += int(best == truth_card)
    for proto, label in (("P1", "P1: reference = Common Arcana overview screenshots (all 11 cards)"),
                         ("P2", "P2: reference = opening frames of the OTHER recording (unknown cards possible)")):
        out.append(f"\n### Card names, {label}\n")
        out.append(table(["group"] + NAME_HEADER, [[g] + agg[proto][g].row() for g in groups if agg[proto][g].reads]))
        cells = []
        for card in sorted({c for c, _ in cover[proto]}):
            cells.append([card] + [f"{cover[proto][(card, p)][1]}/{cover[proto][(card, p)][0]}" if (card, p) in cover[proto] else "no evidence" for p in range(3)])
        out.append("\nStable-frame readings by card and position (right/total, frames): \n")
        out.append(table(["card", "left", "middle", "right"], cells))

    # ---- named cursor-interference cases
    out.append("\n### Cursor over a card name (named cases, labeled by eye)\n")
    rows = []
    for key, t, slot in truth["named_cases"]["cursor_over_name"]:
        r = nearest(recs[key], t)
        v = visits[key][r["visit"]]
        phase, cur, _ = classify_time(r["t"], v)
        truth_card = cur[slot]
        for proto, refs in (("P1", p1), ("P2", p2[[k for k in recs if k != key][0]])):
            sc = rd.name_scores(r["bands"][slot], refs)
            best, score, margin = rd.best_and_margin(sc)
            rows.append([f"{key} {r['t']:.3f} s", proto, truth_card, str(best), f"{score:.3f}", f"{margin:.3f}", "known" if truth_card in refs else "unknown card"])
    out.append(table(["frame", "protocol", "card under the cursor's name", "argmax", "score", "margin", "reference"], rows))

    # ---- balance
    out.append("\n### Balance digit (REMAINING)\n")
    wrong_digit = []
    bag = defaultdict(lambda: {"reads": 0, "right": 0, "wrong": 0, "visits": set(), "min_right": 9.0, "max_wrong": -9.0, "min_margin": 9.0})
    for key, rl in recs.items():
        for r in rl:
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            digit, state = digit_truth(r["t"], v)
            if digit is None:
                continue
            phase, _, _ = classify_time(r["t"], v) if v["set"] is not None else ("stable", None, None)
            sc = rd.balance_scores_from_window(r["window"], digit_refs)
            best, score, margin = rd.best_and_margin(sc)
            if state == "stale":
                group = "reopened shop, first 0.09 s: displays a stale 0 (the real balance is higher)"
                ok = best == "0"
            elif state == "changing":
                group = "digit cross-fading (after a selection or a reopen): either neighbouring value acceptable"
                ok = best in (str(digit), str(digit - 1), "0")
            else:
                if ref_visit_of_digit.get(str(digit)) == r["visit"]:
                    continue                                  # the reference sample's own visit is not evaluation material for that digit
                since = seconds_since_selection(r["t"], v)
                if since is not None and since < DIGIT_CHANGE[0]:
                    group = f"selection animation, before the digit changes (truth digit {digit})"
                elif since is not None and since < ANIM_END + 0.1:
                    group = f"selection animation, after the digit changed (truth digit {digit})"
                else:
                    group = f"steady, truth digit {digit}"
                ok = best == str(digit)
            if not ok:
                wrong_digit.append((r["visit"], r["t"], digit, best, score, state))
            a = bag[group]
            a["reads"] += 1
            a["visits"].add(r["visit"])
            if ok:
                a["right"] += 1
                a["min_right"] = min(a["min_right"], score)
                a["min_margin"] = min(a["min_margin"], margin)
            else:
                a["wrong"] += 1
                a["max_wrong"] = min(max(a["max_wrong"], score), 9.0)
    rows = []
    for g in sorted(bag):
        a = bag[g]
        rows.append([g, str(a["reads"]), str(len(a["visits"])), f"{a['right']}/{a['reads']}", str(a["wrong"]),
                     "-" if a["min_right"] == 9.0 else f"{a['min_right']:.3f}", "-" if a["min_margin"] == 9.0 else f"{a['min_margin']:.3f}",
                     "-" if a["max_wrong"] == -9.0 else f"{a['max_wrong']:.3f}"])
    out.append(table(["group", "reads", "visits", "argmax right", "wrong", "lowest right score", "lowest right margin", "highest wrong score"], rows))
    by_visit = defaultdict(list)
    for vid, t, d, best, score, state in wrong_digit:
        by_visit[vid].append((t, d, best, score))
    if by_visit:
        out.append("\nWrong digit readings by visit (first time, last time, truth, reader, highest score): " + "; ".join(
            f"{vid}: {len(x)} reads, {min(a[0] for a in x):.2f} to {max(a[0] for a in x):.2f} s, truth {x[0][1]}, read {sorted(set(a[2] for a in x))}, up to {max(a[3] for a in x):.3f}"
            for vid, x in sorted(by_visit.items())))
    out.append("\nDigit references: " + ", ".join(f"'{d}' from visit {ref_visit_of_digit[d]} (that visit excluded for that digit)" for d in sorted(ref_visit_of_digit)))

    # ---- price colour
    out.append("\n### Price box (the price was always 1)\n")
    price = defaultdict(list)
    for key, rl in recs.items():
        for r in rl:
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            digit, state = digit_truth(r["t"], v)
            if digit is None or state != "steady" or classify_time(r["t"], v)[0] not in ("opening", "stable"):
                continue
            for slot in range(3):
                price["balance 0" if digit == 0 else "balance above 0"].append(r["price"][slot])
    rows = []
    for g, vals in sorted(price.items()):
        ink = [a for a, _ in vals]
        red = [b for _, b in vals]
        rows.append([g, str(len(vals)), f"{min(ink):.2f} to {max(ink):.2f}", f"{min(red):.2f} to {max(red):.2f}"])
    out.append(table(["steady frames' price boxes", "boxes", "dark-pixel share range", "red share range"], rows))

    # ---- stable versus transitional measures
    out.append("\n### Measures that separate a settled screen from an animation (no gate is defined)\n")
    meas = defaultdict(lambda: {"min": [], "max": [], "yellow": [], "change": [], "frames": 0})
    for key, rl in recs.items():
        for r in rl:
            if r["title"] <= 0.9:
                continue
            v = visits[key][r["visit"]]
            if v["set"] is None:
                continue
            phase, _, _ = classify_time(r["t"], v)
            m = meas[phase]
            m["frames"] += 1
            m["min"].append(min(r["medians"]))
            m["max"].append(max(r["medians"]))
            m["yellow"].append(r["yellow"])
            m["change"].append(r["change"])
    order = ["opening", "stable", "animation_early", "animation_late", "dark", "closing", "next_set_fade"]
    rows = [[p, str(meas[p]["frames"]), f"{min(meas[p]['min']):.0f} to {max(meas[p]['min']):.0f}", f"{min(meas[p]['max']):.0f} to {max(meas[p]['max']):.0f}",
             f"{max(meas[p]['yellow'])}", f"{max(meas[p]['change']):.1f}"] for p in order if meas[p]["frames"]]
    out.append(table(["phase", "frames", "dimmest card median", "brightest card median", "most yellow px", "largest name-strip change"], rows))
    out.append(f"\nFrames whose title score fell between 0.1 and 0.9 across both recordings (a gradual open or close would show up here): {title_mid}")

    # ---- independent static images: title and ungated readers
    out.append("\n### Labeled still images (30): the production title marker and the readers run WITHOUT the title gate\n")
    return "\n".join(out), p1, digit_refs, recs, visits


def static_section(labels, images_root, p1, digit_refs):
    import cv2
    from scripts.analyze_video import normalize
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tpl = np.load(os.path.join(repo, "profiles", "16x9", "wave_templates.npz"))["post_shop"]
    from scripts.post_match_detector import MARKERS
    x0, y0, x1, y1 = MARKERS["shop"][1]
    rows = {"store": [], "other": []}
    for f in labels["fixtures"]:
        img = cv2.imread(os.path.join(images_root, f["file"][len("tests/fixtures/arcana_private/"):]), cv2.IMREAD_COLOR)
        if img is None:
            continue
        img = normalize(img)
        title = float(cv2.matchTemplate(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), tpl, cv2.TM_CCOEFF_NORMED)[0, 0])
        names = [rd.best_and_margin(rd.name_scores(rd.name_band(img, s), p1)) for s in range(3)]
        digits = rd.best_and_margin(rd.balance_scores_from_window(rd.balance_search(img), digit_refs))
        kind = "store" if f["screen"] == "arcana_store" else "other"
        truth_cards = [o["card"] for o in f["offers"]]
        right = sum(1 for s in range(3) if truth_cards and truth_cards[s] == names[s][0])
        rows[kind].append((f["id"], title, max(n[1] for n in names), digits[1], right, bool(truth_cards)))
    lines = []
    for kind, label in (("store", "store frames"), ("other", "non-store images (gameplay and the overview)")):
        r = rows[kind]
        if not r:
            continue
        lines.append([label, str(len(r)), f"{min(x[1] for x in r):.3f} to {max(x[1] for x in r):.3f}", f"{min(x[2] for x in r):.3f} to {max(x[2] for x in r):.3f}",
                      f"{min(x[3] for x in r):.3f} to {max(x[3] for x in r):.3f}"])
    text = table(["images", "count", "title score range", "best name score range (ungated)", "best digit score range (ungated)"], lines)
    return text


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    truth_path, images_root, recordings_dir = argv
    with open(truth_path, encoding="utf-8") as handle:
        truth = json.load(handle)
    text, p1, digit_refs, recs, visits = assess(truth, images_root, recordings_dir)
    labels_path = os.path.join(os.path.dirname(truth_path), "owner_frames_labels.json")
    with open(labels_path, encoding="utf-8") as handle:
        labels = json.load(handle)
    print(text)
    print(static_section(labels, images_root, p1, digit_refs))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
