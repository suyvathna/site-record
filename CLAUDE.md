# CLAUDE.md

Read this first in every session. It holds the decisions made before this repo existed (planning chat with Vathna, 10 Nov 2026). Detailed reasons are in `docs/decisions/`.

## What this is

site-record reads a construction project's existing Telegram group and turns it into confirmed daily site records plus a register of delay events that can later be used as claim evidence. The target market is contractors in Phnom Penh, Cambodia, where Telegram is the main business messaging app. Owner: Vathna (construction PM background, FIDIC contracts, Python). This is a business project, not the thesis.

The key product idea: site staff change nothing. They keep posting photos and messages to their group as they already do. The system captures everything, drafts the day's record, and asks the site engineer to fill gaps in the evening.

## Relationship to CEIP

`suyvathna/CEIP` (Construction Evidence Intelligence Platform) already models the Cambodian site diary (DailyLog with manpower, equipment, delivery, inspection, HSE, visitor and rain-record tables), Evidence, FIDIC event types, claims and notice deadlines. Its weak point is input: everything is typed in by hand.

This repo is that missing input layer, kept separate and lightweight on purpose. `schema.DailyRecord` copies the shape of CEIP's `DailyLogCreate`, and `ceip_enums.py` copies CEIP's `EventType` and `PhotoCategory`, so records can be posted into CEIP later without a rewrite. Do not add a dependency on CEIP's stack (Postgres, MinIO, FastAPI, React). See `docs/ceip-mapping.md`.

## Scope of v1

In: Khmer or English text, photos with captions, Excel attachments.
Stored and listed but content not read: voice notes, PDFs, Word files, video.
Out: voice transcription, web dashboard, user accounts or multiple companies, weekly/monthly reports, schedule integration.

## Pipeline

```
Telegram export JSON (phase 1) ─┐
Telegram webhook (phase 2) ─────┴─► 1 ingest → models.Message
                                    2 store    (append-only evidence)
                                    3 normalize (plain Python)
                                    4 extract  (LLM → schema.MessageExtraction)
                                    5 assemble (plain Python → schema.DailyRecord)
                                    6 confirm  (site engineer fills gaps)
                                    7 report   (Excel daily report, delay register)
```

Phase 1 runs offline on a Telegram Desktop chat export from a past project. Phase 2 adds the live bot (python-telegram-bot, webhook) as a second ingest source. Nothing after step 1 may know which source a message came from.

## Rules that must not be broken

1. The evidence store is append-only. SQLite triggers enforce it. Never add a code path that edits or deletes raw messages.
2. Every extracted fact keeps the message id(s) it came from. No orphan facts.
3. The LLM interprets meaning only. Anything deterministic (Khmer digits ០-៩ to 0-9, timezones, role mapping, Excel parsing) is done in code before the LLM sees the message.
4. Never estimate quantities, worker counts or progress % from a photo. Numbers come from text only.
5. FIDIC event types from the LLM are candidates until the engineer confirms them.
6. Group messages by Phnom Penh calendar day (`normalize.site_date`), never by UTC date.
7. Prompts live in `prompts/extract_vN.md`, never inline in code. Store the prompt version with each extraction.
8. Real client chat exports never go through the Gemini free tier (Google uses free-tier content to improve its products) and never get committed. `data/` is gitignored.
9. No Vertex AI unless Vathna explicitly says so (no Vertex credit left). That holds for all of development; Vertex may come back for deployment, again only on Vathna's word. Always use the Google AI Studio key from `.env`: `load_dotenv(override=True)` and `genai.Client(api_key=..., vertexai=False)`. This machine has a global `GOOGLE_GENAI_USE_VERTEXAI` and a different global `GEMINI_API_KEY` that would otherwise win. See `docs/decisions/0005-*`.

## Environment

Always work inside the Anaconda environment `site-record` defined in `environment.yml` (`conda env create -f environment.yml`, then `conda activate site-record`). Don't create venvs or install packages globally. New dependencies go into `environment.yml` (and `pyproject.toml` if the package needs them at runtime), then `conda env update -f environment.yml --prune`.

## Stack

Python 3.12, Pydantic, SQLite plus a media folder, Gemini (`google-genai`, paid tier for real data, model in `.env`), openpyxl. Phase 2: python-telegram-bot on a small VPS.

## Status (6 Dec 2026)

Built and tested (`pytest`, 26 tests passing): Telegram export parser, normaliser, append-only evidence store with SHA-256 file hashing, record schema, optional project config (`project_config.py`, 0009), CLI `ingest`, `days` and `answer-key` (Excel sheet of 50 messages for Vathna's own reading; `--force` rebuilds and keeps the answers). Export instructions for the contractor: `docs/export-guide.md`.

Decided: keep the discriminated union (0005), default model `gemini-3.5-flash-lite` (0006), local Ollama model as third candidate (0007), sender tags optional with any number of parties (0009).

Next step 1 done 11 Nov: first real export ingested as `PROJ-001` (318 messages, 31 Aug-31 Oct; format matches the parser). Findings and open questions in 0008. Its config `config/PROJ-001.toml` is gitignored.

Stubs with written contracts: `extract.py`, `assemble.py`, `report.py`. Draft prompt: `prompts/extract_v1.md`.

## Goal that steers every choice

The most complete and accurate daily record from whatever the group posts, with no setup required. Every relevant message lands somewhere in the day's record (an "other site information" section if it fits nowhere else), and missing items are listed as gaps for the site engineer. Sender tags are an optional improvement, never a requirement (0009).

## Next steps, in order (plan revised 6 Dec 2026)

1. Done: real export ingested (0008).
2. Ground truth, in three parts:
   a. Done: optional sender tags (0009).
   b. Vathna: finish the 50-message answer key (`data/PROJ-001/answer_key.xlsx`).
   c. Vathna: write 3 full daily records by hand for 3 real days: one normal, one busy, one with a delay or problem. These are the real target, because the product is the daily record, not single messages.
   Then adjust `schema.py` (with Vathna's approval) and the prompt to what sites actually post.
3. Build `extract.py` with Gemini structured output (the union works with the patched schema, 0005). Read each message **with its context**: the message it replies to, nearby messages from the same day, and photos linked to a nearby caption. Every fact still keeps its own message id (rule 2).
4. Measure against 2b and 2c before building anything else: `gemini-3.5-flash-lite`, `gemini-3.6-flash` (0006) and a free local model via Ollama (0007; install only at this step, remove fully if it fails). Also compare message-with-context against the whole day in one call. This costs money: estimate first (see Money).
5. Build `assemble.py` (nothing dropped, gaps listed), then the Excel daily report and delay register in `report.py`.
6. Demo: show the contact their own finished project rebuilt as daily records and a delay register.
7. Only after the demo lands: Phase 2 live bot.

## Money

Before any step that can cost money (paid API calls, hosting, paid packages or services), say so up front with a rough cost estimate and wait for Vathna's go. The Gemini key currently lives in the Google Cloud project he also uses for his thesis. Whether calls are billed depends on whether that project has billing linked (AI Studio > API keys shows the tier per project). Assume billed until he confirms otherwise.

## Working style

Vathna wants direct answers, code with the reasoning behind design choices, and explicit confidence labels (verified, inferred, guessed). Push back when an idea is weak. Record any non-obvious choice in `docs/decisions/` as a short numbered note.
