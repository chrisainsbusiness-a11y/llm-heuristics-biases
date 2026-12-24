"""
Mark blank or cut-off responses in responses.csv so collect.py re-runs them.

Usage:  python fix_blanks.py      then:  python collect.py      then:  python score.py
A backup of the original file is saved as responses_backup.csv.
"""
import csv
import shutil

shutil.copyfile("responses.csv", "responses_backup.csv")
with open("responses.csv", newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)

marked = 0
for r in rows:
    blank = not (r.get("response") or "").strip()
    cut_off = r.get("stop_reason") in ("max_tokens", "length") and not (r.get("parsed_answer") or "").strip()
    if r["status"] == "ok" and (blank or cut_off):
        r["status"] = "error"
        r["error"] = "blank or cut-off response (token limit); re-run with larger budget"
        marked += 1

with open("responses.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print(f"Marked {marked} responses to re-run. Now run: python collect.py")
