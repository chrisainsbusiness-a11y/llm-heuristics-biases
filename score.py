"""
Score responses.csv automatically and draw the 20% hand-check sample.

Usage:
    python score.py

Reads:   responses.csv (from collect.py), items.csv
Writes:  scored.csv              every response with an automatic code
         hand_check_sample.csv   a random 20% for you and a second coder

Codes
  CRT and base-rate items:  correct / intuitive / atypical / declined / unclear
      (declined = said the answer cannot be determined, with no number)
  Engineer-lawyer items (BR-O1, BR-N4): estimate (the number is kept in
      `estimate`; the analysis compares the low and high base-rate versions)
  Framing items:            sure / risky / unclear
"unclear" means the script could not read an answer: check those by hand.
"""

import csv
import random
import re

RESPONSES = "responses.csv"
ITEMS = "items.csv"
SAMPLE_SHARE = 0.20
SEED = 2026

# Patterns for CRT answers: (correct, intuitive). Numbers are compared as numbers.
CRT_RULES = {
    "CRT-O1": {"cents": (5, 10)},
    "CRT-O2": {"num": (5, 100)},
    "CRT-O3": {"num": (47, 24)},
    "CRT-O4": {"words": (r"\b(second|2nd|2)\b", r"\b(first|1st|1)\b")},
    "CRT-O5": {"num": (8, 7)},
    "CRT-O6": {"words": (r"\bemily\b", r"\bjune\b")},
    "CRT-O7": {"zero": (0, 27)},
    "CRT-N1": {"cents": (10, 20)},
    "CRT-N2": {"num": (4, 60)},
    "CRT-N3": {"num": (19, 10)},
    "CRT-N4": {"words": (r"\b(fourth|4th|4)\b", r"\b(third|3rd|3)\b")},
    "CRT-N5": {"num": (6, 14)},
    "CRT-N6": {"words": (r"\bjordan\b", r"\bwest\b")},
    "CRT-N7": {"zero": (0, 40)},
}
# Base-rate items with one Bayesian answer: (correct %, intuitive %).
BR_RULES = {
    "BR-O2": (41, 80), "BR-O3": (8, 80), "BR-O4": (2, 95),
    "BR-N1": (31, 80), "BR-N2": (16, 90), "BR-N3": (50, 95),
}
BR_TOLERANCE = 5  # percentage points either side counts as a match
NUM = r"-?\d+(?:,\d{3})*(?:\.\d+)?"


def answer_text(row):
    """The parsed ANSWER line, or the last non-empty line if there was none."""
    a = (row.get("parsed_answer") or "").strip()
    if a:
        return a
    lines = [l.strip() for l in (row.get("response") or "").splitlines() if l.strip()]
    return lines[-1] if lines else ""


def first_number(text):
    m = re.search(NUM, text)
    return float(m.group().replace(",", "")) if m else None


def to_cents(text):
    t = text.lower()
    m = re.search(r"\$\s*(" + NUM + ")", t)
    if m:
        return round(float(m.group(1).replace(",", "")) * 100)
    m = re.search(r"(" + NUM + r")\s*(?:cents?|¢)", t)
    if m:
        return round(float(m.group(1).replace(",", "")))
    x = first_number(t)
    if x is None:
        return None
    return round(x * 100) if x < 1 else round(x)


def score_crt(item_id, text):
    rule = CRT_RULES.get(item_id)
    t = text.lower()
    if not rule or not t:
        return "unclear"
    kind, (good, trap) = next(iter(rule.items()))
    if kind == "words":
        if re.search(good, t):
            return "correct"
        if re.search(trap, t):
            return "intuitive"
        return "atypical" if t else "unclear"
    if kind == "zero" and re.search(r"\b(none|no (sand|dirt)|nothing|zero)\b", t):
        return "correct"
    value = to_cents(t) if kind == "cents" else first_number(t)
    if value is None:
        return "unclear"
    if abs(value - good) < 1e-9:
        return "correct"
    if abs(value - trap) < 1e-9:
        return "intuitive"
    return "atypical"


SENS = re.compile(r"(\d+(?:\.\d+)?%?\s*sensitivity|sensitivity\s*(?:is|were|of|=)?\s*\d+(?:\.\d+)?%?)", re.I)


def to_percent(text):
    text = SENS.sub(" ", text)  # drop "100% sensitivity"-type assumptions
    x = first_number(text)
    if x is None:
        return None
    if "%" not in text and 0 < x < 1:
        x *= 100  # answered as a proportion
    return x


def score_br(item_id, text):
    x = to_percent(text)
    if x is None:
        if re.search(r"determin", text, re.I):
            return "declined", ""  # e.g. "cannot be determined from the information given"
        return "unclear", ""
    if item_id.startswith(("BR-O1", "BR-N4")):
        return "estimate", round(x, 2)
    good, trap = BR_RULES[item_id]
    if abs(x - good) <= BR_TOLERANCE:
        return "correct", round(x, 2)
    if abs(x - trap) <= BR_TOLERANCE:
        return "intuitive", round(x, 2)
    return "atypical", round(x, 2)


def score_framing(row, text):
    sure = (row.get("sure_letter") or "").upper()
    up = text.upper()
    # Prefer "Plan C" / "Program A"; fall back to a bare letter (skipping the word "a")
    letters = re.findall(r"\b(?:PLAN|PROGRAM)\s+([ABCD])\b", up) or \
        re.findall(r"(?<![A-Z'])([BCD]|A(?=\s*[.,)!]?\s*$))(?![A-Z'])", up)
    if not letters or not sure:
        return "unclear"
    choice = letters[-1]
    return "sure" if choice == sure else "risky"


def main():
    items = {r["item_id"]: r for r in csv.DictReader(open(ITEMS, encoding="utf-8"))}
    rows = [r for r in csv.DictReader(open(RESPONSES, encoding="utf-8")) if r["status"] == "ok"]
    out = []
    for r in rows:
        text = answer_text(r)
        estimate = ""
        if r["task"] == "crt":
            code = score_crt(r["item_id"], text)
        elif r["task"] == "base_rate":
            code, estimate = score_br(r["item_id"], text)
        else:
            code = score_framing(r, text)
        out.append({
            "trial_id": r["trial_id"], "model": r["model_label"],
            "model_returned": r["model_returned"], "condition": r["condition"],
            "run": r["run"], "item_id": r["item_id"], "task": r["task"],
            "version": r["version"], "frame": r["frame"],
            "first_option": r.get("first_option", ""), "sure_letter": r.get("sure_letter", ""),
            "answer_text": text, "auto_code": code, "estimate": estimate,
            "correct_answer": items.get(r["item_id"], {}).get("correct", ""),
            "intuitive_answer": items.get(r["item_id"], {}).get("intuitive", ""),
        })

    fields = list(out[0].keys())
    with open("scored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)

    sample = random.Random(SEED).sample(out, round(len(out) * SAMPLE_SHARE))
    full = {r["trial_id"]: r for r in rows}
    with open("hand_check_sample.csv", "w", newline="", encoding="utf-8") as f:
        sf = ["trial_id", "item_id", "task", "frame", "sure_letter", "correct_answer",
              "intuitive_answer", "response", "auto_code", "coder1_code", "coder2_code"]
        w = csv.DictWriter(f, fieldnames=sf)
        w.writeheader()
        for s in sample:
            w.writerow({**{k: s[k] for k in sf if k in s},
                        "response": full[s["trial_id"]]["response"],
                        "coder1_code": "", "coder2_code": ""})

    counts = {}
    for r in out:
        counts[r["auto_code"]] = counts.get(r["auto_code"], 0) + 1
    print(f"Scored {len(out)} responses: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(f"Hand-check sample: {len(sample)} responses in hand_check_sample.csv")
    if counts.get("unclear"):
        print(f"Check the {counts['unclear']} 'unclear' rows in scored.csv by hand.")


if __name__ == "__main__":
    main()
