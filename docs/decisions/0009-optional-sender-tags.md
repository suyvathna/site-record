# 0009 Sender tags (party, role) are optional

Date: 2026-12-06. Status: accepted (Vathna).

## Context

The first role file (PROJ-001) put company and job in one word, like `<company>_site_engineer`. That breaks on the next project, where the companies differ. Real groups also hold any number of companies, and many members are added at random and have no role on site.

## Decision

- The pipeline must run with **no config at all**. An untagged sender is just their Telegram name, and their messages are read and used like everyone else's.
- An optional `config/<project>.toml` (gitignored) can list:
  - `[parties]`: any number of companies, each with a party type: employer, engineer, contractor, subcontractor, supplier, consultant or other.
  - `[senders]`: for any sender, a `party`, a `role`, both, or neither. Roles are free text, but the same words should be used across projects.
- Mistakes are refused with a message saying which line to fix: an unknown party type, a sender pointing to a company not listed, or a typo in a key.
- The older `[roles]` table (role only) is still read.
- The CLI picks up `config/<project>.toml` by itself when it exists.

## Why tags still exist

The goal is the most complete and accurate daily record. Tags aren't needed for that. They matter for the delay register, though: an instruction from the Engineer can found a claim, while the contractor's own planning can't. A tag is the most reliable way to know who spoke. Without one, the AI reads the party from the text when it's written, and that stays a candidate until the site engineer confirms it (CLAUDE.md rule 5).

## Also in this change

- The answer key shows a `party` column, plus a yellow `photo_category` dropdown using CEIP's `PhotoCategory` values.
- `answer-key --force` now **keeps the answers**: it reads the filled yellow cells, backs up the old file with a timestamp, and writes them into the rebuilt sheet by message id. Rows that drop out of the selection are reported, and their answers stay in the backup.

## Open

`schema.InstructionItem.given_by_role` is the only place in the schema that uses a role. Whether it should also carry the party is decided at next step 3, when `extract.py` is built. `schema.py` is unchanged here.
