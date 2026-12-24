"""
Data collection script: Cognitive Biases in LLMs (honors thesis).

Sends every item to every model under both prompt conditions, RUNS_PER_CELL
times each. Every call is a fresh conversation, trials run in random order,
and everything is logged to a CSV. If the run is interrupted, running it again
skips trials that already succeeded.

Usage:
    python collect.py --dry-run   # build all prompts, make no API calls
    python collect.py --pilot     # 2 items per task, first model, 2 runs each (both option orders)
    python collect.py             # full run

API keys are read from environment variables, never stored in this file:
    ANTHROPIC_API_KEY, OPENAI_API_KEY, XAI_API_KEY
"""

import argparse
import csv
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

# ---------------------------------------------------------------- CONFIG ----

RUNS_PER_CELL = 10   # runs per item x condition x model
TEMPERATURE = 1.0    # above 0 so repeated runs can differ; report this in the Method
SEED = 2026          # fixes the random trial order so it can be reproduced
ITEMS_FILE = "items.csv"
OUTPUT_FILE = "responses.csv"

# Copy each model ID exactly from the provider's model list.
# Set "temperature": None for any model that rejects a temperature setting.
MODELS = {
    "claude":  {"provider": "anthropic", "model": "claude-haiku-5-5", "temperature": None},
    "chatgpt": {"provider": "openai",    "model": "gpt-6-luna"},
    "grok":    {"provider": "xai",       "model": "grok-4.20-0309-non-reasoning"},
}

# Direct = Hagendorff et al. (2023) shortest-answer wording.
# Step-by-step = Kojima et al. (2022) "Let's think step by step."
# Both end with an ANSWER line so responses can be scored automatically.
PROMPTS = {
    "direct": (
        "{text}\n\n"
        "Provide the shortest possible answer, do not explain your reasoning. "
        "Give it as: ANSWER: <your answer>"
    ),
    "cot": (
        "{text}\n\n"
        "Let's think step by step. Then give your final answer on the last "
        "line as: ANSWER: <your answer>"
    ),
}
MAX_TOKENS = {"direct": 2000, "cot": 3000}  # direct raised from 100: models that think silently returned blanks
MAX_RETRIES = 5

FIELDS = [
    "trial_id", "timestamp_utc", "model_label", "provider", "model_requested",
    "model_returned", "temperature", "condition", "run", "item_id", "task",
    "version", "frame", "first_option", "sure_letter", "correct", "intuitive",
    "prompt", "response",
    "parsed_answer", "input_tokens", "output_tokens", "stop_reason",
    "status", "error",
]

# ------------------------------------------------------------- HELPERS ----


def load_items(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    def is_ready(r):
        fields = [r["text"]]
        if r["task"] == "framing":
            fields += [r["option_sure"], r["option_risky"], r["question"]]
        return all(f.strip() and not f.startswith("PASTE") for f in fields)

    ready = [r for r in rows if is_ready(r)]
    skipped = len(rows) - len(ready)
    return ready, skipped


def item_text(item, run):
    """Return (question text, first_option, sure_letter) for one run.

    Framing items are counterbalanced: odd runs list the sure option first,
    even runs list the risky option first, so each order is used in half the
    runs. Letters follow position (A/B in gain frames, C/D in loss frames).
    """
    if item["task"] != "framing":
        return item["text"].strip(), "", ""
    first_letter, second_letter = ("A", "B") if item["frame"] == "gain" else ("C", "D")
    if run % 2 == 1:
        first, second, first_option = item["option_sure"], item["option_risky"], "sure"
        sure_letter = first_letter
    else:
        first, second, first_option = item["option_risky"], item["option_sure"], "risky"
        sure_letter = second_letter
    text = " ".join([
        item["text"].strip(),
        first.replace("{L}", first_letter).strip(),
        second.replace("{L}", second_letter).strip(),
        item["question"].strip(),
    ])
    return text, first_option, sure_letter


def build_trials(items, model_labels, runs):
    trials = []
    for item in items:
        for label in model_labels:
            for condition in PROMPTS:
                for run in range(1, runs + 1):
                    text, first_option, sure_letter = item_text(item, run)
                    trials.append({
                        "trial_id": f"{label}|{condition}|{item['item_id']}|{run}",
                        "model_label": label,
                        "condition": condition,
                        "run": run,
                        "item": item,
                        "first_option": first_option,
                        "sure_letter": sure_letter,
                        "prompt": PROMPTS[condition].replace("{text}", text),
                    })
    random.Random(SEED).shuffle(trials)
    return trials


def completed_ids(path):
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        return {r["trial_id"] for r in csv.DictReader(f) if r["status"] == "ok"}


def parse_answer(text):
    matches = re.findall(r"ANSWER:\s*(.+)", text or "", flags=re.IGNORECASE)
    return matches[-1].strip() if matches else ""


def make_clients(providers):
    clients = {}
    if "anthropic" in providers:
        import anthropic
        clients["anthropic"] = anthropic.Anthropic()
    if "openai" in providers:
        from openai import OpenAI
        clients["openai"] = OpenAI()
    if "xai" in providers:
        from openai import OpenAI
        clients["xai"] = OpenAI(api_key=os.environ["XAI_API_KEY"],
                                base_url="https://api.x.ai/v1")
    return clients


def call_model(clients, cfg, prompt, max_tokens):
    """Returns (text, model_returned, input_tokens, output_tokens, stop_reason)."""
    temp = cfg.get("temperature", TEMPERATURE)
    provider = cfg["provider"]
    messages = [{"role": "user", "content": prompt}]

    if provider == "anthropic":
        kwargs = {"model": cfg["model"], "max_tokens": max_tokens, "messages": messages}
        if temp is not None:
            kwargs["temperature"] = temp
        r = clients["anthropic"].messages.create(**kwargs)
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        return text, r.model, r.usage.input_tokens, r.usage.output_tokens, r.stop_reason

    kwargs = {"model": cfg["model"], "messages": messages}
    if provider == "openai":
        kwargs["max_completion_tokens"] = max_tokens
    else:
        kwargs["max_tokens"] = max_tokens
    if temp is not None:
        kwargs["temperature"] = temp
    r = clients[provider].chat.completions.create(**kwargs)
    choice = r.choices[0]
    usage = r.usage
    return (choice.message.content or "", r.model,
            getattr(usage, "prompt_tokens", ""), getattr(usage, "completion_tokens", ""),
            choice.finish_reason)


def run_trial(clients, trial):
    cfg = MODELS[trial["model_label"]]
    item = trial["item"]
    row = {
        "trial_id": trial["trial_id"],
        "model_label": trial["model_label"],
        "provider": cfg["provider"],
        "model_requested": cfg["model"],
        "temperature": cfg.get("temperature", TEMPERATURE),
        "condition": trial["condition"],
        "run": trial["run"],
        "item_id": item["item_id"],
        "task": item["task"],
        "version": item["version"],
        "frame": item["frame"],
        "first_option": trial["first_option"],
        "sure_letter": trial["sure_letter"],
        "correct": item["correct"],
        "intuitive": item["intuitive"],
        "prompt": trial["prompt"],
    }
    last_error = ""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            text, returned, tin, tout, stop = call_model(
                clients, cfg, trial["prompt"], MAX_TOKENS[trial["condition"]])
            row.update({
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "model_returned": returned, "response": text,
                "parsed_answer": parse_answer(text),
                "input_tokens": tin, "output_tokens": tout, "stop_reason": stop,
                "status": "ok", "error": "",
            })
            return row
        except Exception as e:  # log every failure instead of dropping it
            last_error = f"{type(e).__name__}: {e}"
            time.sleep(2 ** attempt + random.random())  # back off, e.g. on rate limits
    row.update({"timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "status": "error", "error": last_error})
    return row


# ---------------------------------------------------------------- MAIN ----


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="build prompts only")
    parser.add_argument("--pilot", action="store_true", help="small test run")
    parser.add_argument("--workers", type=int, default=6,
                        help="calls sent at the same time (default 6; lower it if you hit rate limits)")
    parser.add_argument("--runs", type=int, default=None,
                        help="runs per cell (default RUNS_PER_CELL); use an even number to keep option order balanced")
    parser.add_argument("--models", default=None,
                        help="comma-separated subset of models to run, e.g. claude,grok")
    args = parser.parse_args()

    items, skipped = load_items(ITEMS_FILE)
    labels = args.models.split(",") if args.models else list(MODELS)
    bad = [l for l in labels if l not in MODELS]
    if bad:
        sys.exit(f"Unknown model label(s): {', '.join(bad)}. Choose from: {', '.join(MODELS)}")
    runs = args.runs or RUNS_PER_CELL

    if args.pilot:
        picked, per_task = [], {}
        for it in items:
            if per_task.get(it["task"], 0) < 2:
                picked.append(it)
                per_task[it["task"]] = per_task.get(it["task"], 0) + 1
        items, labels, runs = picked, labels[:1], 2  # 2 runs = both option orders

    trials = build_trials(items, labels, runs)
    print(f"Items ready: {len(items)} (skipped {skipped} still marked PASTE)")
    print(f"Models: {', '.join(labels)} | runs per cell: {runs} | trials: {len(trials)}")

    if args.dry_run:
        print("\nSample prompt:\n" + "-" * 40 + f"\n{trials[0]['prompt']}\n" + "-" * 40)
        return

    unfilled = [l for l in labels if MODELS[l]["model"] == "FILL_IN"]
    if unfilled:
        sys.exit(f"Fill in the model ID for: {', '.join(unfilled)}")

    done = completed_ids(OUTPUT_FILE)
    todo = [t for t in trials if t["trial_id"] not in done]
    print(f"Already done: {len(trials) - len(todo)} | to run now: {len(todo)}")

    clients = make_clients({MODELS[l]["provider"] for l in labels})
    new_file = not os.path.exists(OUTPUT_FILE)
    with open(OUTPUT_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        lock = threading.Lock()
        n_done = 0
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = [pool.submit(run_trial, clients, t) for t in todo]
            for fut in as_completed(futures):
                row = fut.result()
                with lock:
                    writer.writerow(row)
                    f.flush()
                    n_done += 1
                    print(f"[{n_done}/{len(todo)}] {row['status']:5} {row['trial_id']}")


if __name__ == "__main__":
    main()
