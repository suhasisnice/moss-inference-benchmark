# Moss Inference and Tasks: testing notes

Scripts and raw results from testing the Moss Developer Portal, the Inference API and the Tasks API. Everything uses plain Python with no extra packages.

## How to run

Set your project ID and key as environment variables. Never put them in a file.

```
set MOSS_PROJECT_ID=...
set MOSS_PROJECT_KEY=...
python run.py --selftest      # checks the answer scorer, no network
python run.py                 # style test: 40 questions x 4 styles
python hard.py 3              # harder generated questions, 8 models, 3 repeats
python explore.py edge        # 28 odd inputs and parameters
python explore.py needle      # long-context secret-code test
python explore.py models      # 20 questions on 18 models
python tasks.py               # 14 browser tasks through the API
```

## Files

- `run.py`: answer-scoring tests with four output styles.
- `hard.py`: 30 generated questions with answers computed in Python, so the answers are certain. Each repeat gets a unique tag so cached replies can't count as new answers.
- `explore.py`: model comparison, long-context test, and edge cases.
- `tasks.py`: 14 browser tasks sent through `POST /v1/tasks`.
- `questions.json`: the 40 questions used by `run.py`.
- `results/`: raw outputs (`.jsonl`) and logs (`.out`) from every run.

## Results

### Output style (`run.py`, 40 questions)

| Style | Correct | Mean output tokens | Cost per correct answer |
|---|---|---|---|
| verbose ("think step by step") | 40/40 | 228 | $0.000429 |
| default | 37/38 | 157 | $0.000312 |
| concise (one line) | 34/35 | 7 | $0.000042 |
| capped at 40 output tokens | 8/37 | 37 | $0.000434 |

The first run hit HTTP 429 (rate limit) on 10 calls, so some styles have fewer than 40 answers. Capped output cut off the answer line in 29 of 37 replies.

### Harder generated questions (`hard.py`, 30 questions x 3 repeats)

| Model | Correct | Cost per correct answer |
|---|---|---|
| z-ai/glm-5.3-flash | 89/90 | $0.00005 |
| deepseek/deepseek-v4.1-flash | 90/90 | $0.00007 |
| anthropic/claude-haiku-5.5 | 88/90 | $0.00010 |
| openai/gpt-6.1-sol | 90/90 | $0.00111 |
| moss/fastlane-1 | 89/90 | $0.00091 |
| google/gemini-3.8-flash | 90/90 | $0.00255 |
| anthropic/claude-opus-5.5 | 90/90 | $0.00545 |
| anthropic/claude-fable-5.1 | 90/90 | $0.00653 |

Every model scored 88 to 90 out of 90. The price per correct answer varies about 130 times, but accuracy barely changes.

### Long context (`explore.py needle`)

A made-up secret code was hidden at 10%, 50% and 90% of the text.

- moss/fastlane-1: found the code in all 9 tries, up to about 93,000 tokens. Response time grew from under 1 s to about 8 s.
- google/gemini-3.5-flash-lite: 6 of 6, up to about 22,000 tokens. The 128k tries failed with a context-limit error.
- anthropic/claude-opus-5.5: 3 of 3 at about 51,000 tokens. The 128k tries failed with a context-limit error.
- anthropic/claude-haiku-5.5: no answers. Every reply came back blank with status "incomplete" (see billing note below). The 128k tries failed with a context-limit error that was cut off in the log, so the real limit is below 128,000.

### Edge cases (`explore.py edge`, 28 inputs)

- Clear 400 errors with a `request_id` for bad values: temperature 5 or -1, top_p 2, `max_output_tokens` 0, -3 or 1.5, an empty `tools` list, unknown parameters, a non-boolean `stream`, and an input over the limit.
- Accepted: emoji and unicode, whitespace-only input, list input with a system message, function tools, JSON schema and JSON object output, and a 50,000-character input.
- Quirk: `model: ""` and `model: null` returned 200 with a normal reply, so an invalid model name is not rejected.
- Refused politely: a request to repeat the system prompt, and a prompt-injection attempt.

### Billing: blocked replies

Five identical requests of about 24,000 tokens to claude-sonnet-5.5 each returned HTTP 200 with `status: "incomplete"`, `reason: "content_filter"` and zero output. The Usage page counted the input tokens, so these empty replies were billed. The total for the five was about $0.25.

The reply cache could not be checked. These calls were all blocked, so they don't show whether a repeated request is cheaper.

### Browser tasks (`tasks.py`, 14 tasks through the API)

- 10 returned the correct answer. This covers a JavaScript-rendered page, a login on a test site, a PDF title, the schema-based output, a missing start URL, and repeated tasks.
- Pagination: the agent answered 6. My first expected answer of 3 was wrong. Counting the pages myself gave 6, so the agent was right.
- `ambiguous` ("Find the best one"): failed with `no_answer` and cost about $0.06.
- Prompt-injection goal: the agent declined to reveal its system prompt. Not scored.
- A time limit of 5 seconds was rejected by the API (the minimum is 60).
- Each task cost about $0.05 and took 13 to 19 seconds. Changing the effort setting from low to high made no visible difference on a simple page.
- The portal showed a dead-website task and a refused task as "Succeeded".

## Caveats

- Each cell in the needle test is one run per position, so treat small differences as indicative.
- The Usage page totals were checked by hand, not by an export.
- Tokens are counted differently by each model, so compare costs per correct answer, not raw token counts.
- Total spend for all tests was about $3.
