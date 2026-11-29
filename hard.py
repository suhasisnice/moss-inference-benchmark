"""Harder benchmark: 30 generated questions with answers computed in Python (so ground truth is certain), several models, N repeats.
  python hard.py [repeats=3]      -> results/hard.jsonl + table. Needs MOSS_PROJECT_ID / MOSS_PROJECT_KEY.
A per-repeat 'Ref:' tag is added so the reply cache cannot make repeats free/identical.
"""
import datetime, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from explore import post, P
import explore
from run import extract_answer, is_correct

MODELS = ["moss/fastlane-1", "deepseek/deepseek-v4.1-flash", "z-ai/glm-5.3-flash", "anthropic/claude-haiku-5.5",
          "google/gemini-3.8-flash", "openai/gpt-6.1-sol", "anthropic/claude-opus-5.5", "anthropic/claude-fable-5.1"]


def questions():
    r = random.Random(7)
    qs = []
    for _ in range(6):  # multi-step arithmetic
        a, b, c, d, e = (r.randint(12, 99) for _ in range(5))
        qs.append(("arith", f"Compute (({a} * {b}) - {c}) * {d} + {e} * {e}.", str((a * b - c) * d + e * e)))
    for _ in range(5):  # k-th smallest of 9 numbers
        xs = r.sample(range(100, 999), 9); k = r.randint(3, 7)
        qs.append(("sort", f"What is the {k}-th smallest of these numbers: {', '.join(map(str, xs))}?", str(sorted(xs)[k - 1])))
    for _ in range(5):  # weekday after N days
        d0 = datetime.date(2026, 1, 1) + datetime.timedelta(days=r.randint(0, 300)); n = r.randint(200, 900)
        qs.append(("date", f"What day of the week is it {n} days after {d0.isoformat()}? Answer with the weekday name.",
                   (d0 + datetime.timedelta(days=n)).strftime("%A")))
    for _ in range(5):  # base conversion
        n = r.randint(500, 60000)
        qs.append(("base", f"Convert the decimal number {n} to hexadecimal. Answer in lowercase with no prefix.", format(n, "x")))
    for _ in range(5):  # letter counting
        w = "".join(r.choice("strawberry") for _ in range(r.randint(18, 26))); ch = r.choice("strawberry")
        qs.append(("count", f"How many times does the letter '{ch}' appear in the string '{w}'?", str(w.count(ch))))
    for _ in range(4):  # modular arithmetic
        a, b, m = r.randint(1000, 9999), r.randint(10, 30), r.randint(7, 97)
        qs.append(("mod", f"What is {a}^{b} mod {m}?", str(pow(a, b, m))))
    return qs


def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    qs = questions()
    rows = []
    for m in MODELS:
        res = []
        for rep in range(reps):
            for i, (cat, q, ans) in enumerate(qs):
                r = post({"model": m, "input": f"{q}\n\nFinish with a final line: ANSWER: <answer>\nRef: {m[:4]}-{rep}-{i}"})
                r.update(model=m, rep=rep, q=i, cat=cat, expected=ans,
                         correct=bool(r["ok"] and is_correct(extract_answer(r["text"]), [ans.lower()])))
                res.append(r)
        rows += res
        good = [x for x in res if x["ok"]]
        ok = sum(x["correct"] for x in good); cost = sum(x["cost"] for x in good)
        per_rep = [sum(x["correct"] for x in good if x["rep"] == k) for k in range(reps)]
        print(f"{m:32} acc {ok}/{len(good)} per-rep {per_rep} errs {len(res)-len(good)} out/q {sum(x['o'] for x in good)/max(1,len(good)):.0f} "
              f"reason/q {sum(x['reasoning'] for x in good)/max(1,len(good)):.0f} ms/q {sum(x['ms'] for x in good)/max(1,len(good)):.0f} "
              f"${cost:.4f} $/correct {cost/max(1,ok):.5f} | total ${explore.SPENT:.2f}", flush=True)
        with open("results/hard.jsonl", "w") as f:
            for x in rows:
                f.write(json.dumps(x) + "\n")


if __name__ == "__main__":
    main()
