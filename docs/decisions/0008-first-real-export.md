# 0008 First real export: format check and what it tells us

Date: 2026-11-11. Status: findings recorded; questions open for Vathna.

Export: one site group from a contractor contact, Telegram Desktop JSON, 31 Aug to 31 Oct 2026, 252 MB. Stored under `data/exports/ChatExport_2026-11-11/` and ingested as project `PROJ-001` (both gitignored). Only counts and field names were inspected; no message text or names were printed.

History: a first export of the same group (29 Sep to 2 Nov, 145 messages, 2 RAR downloads stopped by hand) was tested earlier the same day, then deleted with its store and role file, and replaced by this longer one. Same group verified: message ids 421548 and 422734 and their file sizes appear in both.

## Format: matches the parser (verified)

- 323 entries: 318 messages and 5 service entries (4 pins, 1 member invite). Service entries are skipped as designed.
- Every message has `date_unixtime`, so UTC timing is reliable.
- `text` is a plain string (232) or a list with entities (86): `mention`, `mention_name`, `bold`, `text_link`, `phone`. All flatten correctly to plain text.
- Chat `type` is `private_group` (the fixture used `private_supergroup`). The parser doesn't depend on it.
- Fields ignored on purpose: `text_entities` (duplicate of `text`), `reactions` (23), `thumbnail` (3), `photo_file_size`, `width` and `height`, `forwarded_from_id`.
- Media: 177 photos and 15 files (10 PDF, 3 MP4, 2 RAR), **all present** and fingerprinted. 192 files in `data/PROJ-001/media/`.
- Re-ingesting gives 0 new and 318 skipped.
- Lesson from the first export: a download stopped during export still leaves its path in `result.json`. The answer key marks such files "(not exported)" (fixed 2026-11-11).

## Evidence finding

- **Edited messages keep only the final text** (verified: 39 messages carry `edited` and `edited_unixtime`, with no field for the earlier text). The record shows what was said last, not first. The live bot (phase 2) can capture each version as it happens. An export can't.
- 101 replies and 52 forwards are kept (`reply_to_message_id`, `forwarded_from`).

## What this group looks like (verified counts)

| | |
|---|---|
| Messages | 318 over 62 days, posted on 44 of them |
| Per active day | median 5, max 22 |
| With text | 192 |
| Photos | 177 |
| Files | 10 PDF, 3 video, 2 RAR |
| Voice notes | **0** |
| Excel | **0** |
| Senders | 18; the most active sends 18% of messages |
| Silent stretches | 9-15 Oct (7 days), 24-27 Oct (4 days) |
| By month | Aug 5 (31st only), Sep 175, Oct 138 |

## Consequences

1. **Volume is far below the assumption** of 150 messages a day used for cost in 0003 and 0006. Cost per project is lower still, but a daily record built from about 5 messages a day will be thin, with many gaps for the engineer.
2. **No Excel and no voice** in this group, so the v1 Excel reader can't be tested on it.
3. 52 forwards suggest some site information lives in **other groups**.

## Open questions for Vathna

- Is this the contractor's main *site* group, or a coordination or management group? Do they have others?
- What happened on 9-15 Oct and 24-27 Oct? A holiday (Pchum Ben is usually around early-mid October; guessed) or a site stoppage? If it's a stoppage, that's exactly what the delay register should show.
