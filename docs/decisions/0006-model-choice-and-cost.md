# 0006 Model choice and running cost

Date: 2026-11-11. Status: accepted for development. Revisit at next step 4 (the 50-message measurement).

## Why this note

`.env.example` and the cost estimate in 0003 assumed `gemini-2.5-flash`. That model is closed to new AI Studio keys (404 "no longer available to new users", verified 2026-11-11), and it shuts down on 1 Dec 2026, when requests route to `gemini-3.5-flash-lite`.

Google's deprecations page (checked 2026-11-11) also shows `gemini-3.5-flash`, the model named in 0005, is no longer in AI Studio: its requests are routed to `gemini-3.6-flash`. So the 0005 spike most likely ran on 3.6 Flash (inferred; that run didn't record which model answered).

## Candidates (Google pricing and deprecations pages, checked 2026-11-11)

Paid-tier price per 1 million tokens. Output includes "thinking" tokens.

| Model | Input | Output | Shutdown |
|---|---|---|---|
| `gemini-3.5-flash-lite` | $0.30 | $2.50 | none announced |
| `gemini-3.6-flash` | $0.75 to 31 Dec 2026, then $1.50 | $3.75, then $7.50 | none announced |
| `gemini-3.8-flash` | same as 3.6 Flash | same as 3.6 Flash | none announced; returned 503 "high demand" during the 0005 spike |
| `gemini-3.1-flash-lite` | $0.25 | $1.50 | 7 May 2027, too soon |

Batch API: half price on all of these. A good fit for the evening run, since nothing needs to be instant.

## Measured (`spikes/token_cost_check.py`, fake messages 3, 4, 7, 9, one run each)

Average per message:

| Model | Input | Answer | Thinking | Valid forms | Content |
|---|---|---|---|---|---|
| `gemini-3.6-flash` | 380 | 116 | 1,016 | 4 of 4 | correct |
| `gemini-3.5-flash-lite` | 380 | 189 | 0 | 4 of 4 | correct; quotes whole sentences as evidence rather than the exact words |

Verified: both models answered under their own names (`model_version`), so nothing was rerouted.

3.6 Flash "thinks" before answering, and that thinking costs about 9 times the answer itself. Flash-Lite doesn't think by default.

## Cost per active project

Assumptions (guessed, same as 0003): 150 messages a day, 30 of them photos. Each photo is about 1,100 extra input tokens, also a guess: the fixture photos are fakes, so photo tokens weren't measured.

| Model | Per day | Per month (30 days) | With Batch API |
|---|---|---|---|
| `gemini-3.5-flash-lite` | $0.10 | $2.93 | $0.05 / day |
| `gemini-3.6-flash` to 31 Dec 2026 | $0.70 | $21.13 | $0.35 / day |
| `gemini-3.6-flash` from 1 Jan 2027 | $1.41 | $42.26 | $0.70 / day |

## Decision

Use `gemini-3.5-flash-lite` as the default (`GEMINI_MODEL` in `.env`). It's 7 to 14 times cheaper than 3.6 Flash, has no shutdown date, matched 3.6 Flash on the four test messages, and is where Google itself routes old 2.5 Flash traffic.

Keep `gemini-3.6-flash` as the comparison model. At next step 4 (50 real messages against Vathna's own reading), run both. Switch only if Flash-Lite clearly misses things that matter for claims, such as instructions, delay causes or counts.

Not tested yet: turning 3.6 Flash's thinking down (`thinking_level`), which would cut most of its cost. Worth testing if Flash-Lite falls short.

## Confidence

- Prices, shutdown dates, rerouting: verified on Google's pages, 2026-11-11. Prices change, so check again before quoting to a client.
- Tokens per text message: verified on 4 fake messages. Real messages may be longer, but the prompt is most of the input, so the error is small (inferred).
- Photo tokens, messages per day: guessed.
- Flash-Lite quality on real site chat: unknown until the 50-message measurement.
