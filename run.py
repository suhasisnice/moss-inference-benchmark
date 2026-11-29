"""Moss token-vs-accuracy benchmark. Stdlib only.

Usage:
  set MOSS_PROJECT_ID=...  and  MOSS_PROJECT_KEY=...   (never commit them)
  python run.py --selftest      # checks the scorer, no network
  python run.py                 # runs 40 questions x 4 styles = 160 calls
  python run.py --model moss/fastlane-1 --workers 4
"""
import argparse, json, os, re, statistics, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

URL = "https://inference.moss.dev/v1/responses"
# Fastlane 1 price per 1M tokens (portal Models page, 2026-11-25): input, cached input, output
PRICE = {"in": 0.25, "cached": 0.03, "out": 1.75}

STYLES = {  # name: (text appended to every question, max_output_tokens)
    "verbose": ("Think step by step, then finish with a final line: ANSWER: <answer>", None),
    "default": ("Finish with a final line: ANSWER: <answer>", None),
    "concise": ("Reply with exactly one line: ANSWER: <answer>. No explanation.", None),
    "capped": ("Finish with a final line: ANSWER: <answer>", 40),
}


def extract_answer(text):
    """Text after the LAST 'ANSWER:' marker, or None (e.g. output was cut off)."""
    hits = re.findall(r"ANSWER:\s*(.*)", text or "", flags=re.I)
    return hits[-1].strip() if hits else None


def is_correct(answer, accepted):
    if answer is None:
        return False
    a = re.sub(r"[*`$,]", "", answer.lower())
    return any(re.search(r"(?<![\w.])" + re.escape(x.lower()) + r"(?!\w|\.\d)", a) for x in accepted)


def call(pid, key, model, prompt, max_out):
    body = {"input": prompt}
    if model:
        body["model"] = model
    if max_out:
        body["max_output_tokens"] = max_out
    req = urllib.request.Request(URL, json.dumps(body).encode(), {
        "Authorization": f"Bearer {pid}:{key}", "Content-Type": "application/json"})
    for attempt in (1, 2, 3, 4, 5):  # retry 429/5xx with growing waits (Developer plan allows 1 concurrent session)
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                j = json.load(r)
            text = "".join(c.get("text", "") for o in j.get("output", []) for c in o.get("content", []))
            u = j.get("usage") or {}
            return {"text": text, "status": j.get("status"), "ms": int((time.time() - t) * 1000),
                    "in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0),
                    "cached": (u.get("input_tokens_details") or {}).get("cached_tokens", 0), "error": None}
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 5:
                time.sleep(2 * attempt); continue
            return {"error": f"HTTP {e.code}", "text": "", "status": None, "ms": 0, "in": 0, "out": 0, "cached": 0}
        except Exception as e:
            return {"error": str(e)[:80], "text": "", "status": None, "ms": 0, "in": 0, "out": 0, "cached": 0}


def cost(r):
    return ((r["in"] - r["cached"]) * PRICE["in"] + r["cached"] * PRICE["cached"] + r["out"] * PRICE["out"]) / 1e6


def selftest():
    assert extract_answer("blah\nANSWER: 391") == "391"
    assert extract_answer("no marker") is None
    assert is_correct("$7.40", ["7.4", "7.40"]) and is_correct("5 cents", ["5"])
    assert not is_correct("15", ["5"]) and not is_correct("1,275.5", ["1275"]) and not is_correct(None, ["x"])
    assert is_correct("Canberra.", ["canberra"]) and is_correct("**42**", ["42"])
    qs = json.load(open(os.path.join(os.path.dirname(__file__) or ".", "questions.json")))
    assert len(qs) == 40 and all(len(q) == 3 and q[2] for q in qs)
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--model", default=None)
    ap.add_argument("--workers", type=int, default=1)  # 4 workers gave 10/160 HTTP 429s on the free plan
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    pid, key = os.environ.get("MOSS_PROJECT_ID"), os.environ.get("MOSS_PROJECT_KEY")
    if not pid or not key:
        sys.exit("Set MOSS_PROJECT_ID and MOSS_PROJECT_KEY first.")
    qs = json.load(open(os.path.join(os.path.dirname(__file__) or ".", "questions.json")))
    jobs = [(s, i, q) for s in STYLES for i, q in enumerate(qs)]

    def run(job):
        s, i, (cat, question, accepted) = job
        suffix, max_out = STYLES[s]
        r = call(pid, key, a.model, f"{question}\n\n{suffix}", max_out)
        ans = extract_answer(r["text"])
        r.update(style=s, q=i, cat=cat, answer=ans, correct=is_correct(ans, accepted), cost=cost(r))
        return r

    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(run, jobs))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "results.jsonl"), "w") as f:  # no key anywhere in rows
        for r in rows:
            f.write(json.dumps(r) + "\n")

    lines = ["# Results", "", f"model: {a.model or 'default (moss/fastlane-1)'} | calls: {len(rows)} | errors: {sum(1 for r in rows if r['error'])}", "",
             "| style | accuracy | mean in | mean out | mean ms | total $ | $ per correct | no ANSWER line |",
             "|---|---|---|---|---|---|---|---|"]
    for s in STYLES:
        rs = [r for r in rows if r["style"] == s and not r["error"]]
        if not rs:
            continue
        ok = sum(r["correct"] for r in rs)
        tot = sum(r["cost"] for r in rs)
        lines.append(f"| {s} | {ok}/{len(rs)} = {ok/len(rs):.0%} | {statistics.mean(r['in'] for r in rs):.0f} | "
                     f"{statistics.mean(r['out'] for r in rs):.0f} | {statistics.mean(r['ms'] for r in rs):.0f} | "
                     f"{tot:.5f} | {tot/ok if ok else float('nan'):.6f} | {sum(r['answer'] is None for r in rs)} |")
    lines += ["", "## Accuracy by category", "", "| style | " + " | ".join(sorted({q[0] for q in qs})) + " |",
              "|---|" + "---|" * len({q[0] for q in qs})]
    for s in STYLES:
        cells = []
        for c in sorted({q[0] for q in qs}):
            rs = [r for r in rows if r["style"] == s and r["cat"] == c and not r["error"]]
            cells.append(f"{sum(r['correct'] for r in rs)}/{len(rs)}")
        lines.append(f"| {s} | " + " | ".join(cells) + " |")
    open(os.path.join(a.out, "summary.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
