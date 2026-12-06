"""
Command line entry point.

    site-record ingest <export_dir> --project DEMO-001
    site-record days --project DEMO-001
    site-record answer-key --project DEMO-001            # uses config/DEMO-001.toml if it exists

`days` is the first thing to run on a real export: it shows per site-day how
many messages, photos, voice notes and files arrived, and who sent them.
That table alone tells you whether a group is rich enough to build records from.
"""

import argparse
import sys
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .answer_key import build_answer_key, read_answers, select_messages
from .ingest.telegram_export import parse_export
from .models import MediaKind
from .normalize import site_date
from .project_config import ConfigError, load_config
from .store import EvidenceStore

DATA_ROOT = Path("data")
CONFIG_ROOT = Path("config")


def _config(project: str, explicit: str | None):
    """--config if given, else config/<project>.toml if it exists, else no tags at all."""
    path = Path(explicit) if explicit else CONFIG_ROOT / f"{project}.toml"
    if not path.exists():
        if explicit:
            sys.exit(f"Config file not found: {path}")
        return load_config(None)
    try:
        return load_config(path)
    except ConfigError as e:
        sys.exit(str(e))


def _store(project: str) -> EvidenceStore:
    return EvidenceStore(DATA_ROOT / project)


def cmd_ingest(args) -> None:
    chat_id, chat_name, messages = parse_export(args.export_dir)
    store = _store(args.project)
    inserted, skipped = store.ingest(messages, args.export_dir)
    store.close()
    print(f"Chat: {chat_name} ({chat_id})")
    print(f"Parsed {len(messages)} messages: {inserted} new, {skipped} already stored")


def cmd_days(args) -> None:
    store = _store(args.project)
    rows = defaultdict(lambda: defaultdict(int))
    senders = defaultdict(set)
    for m in store.messages():
        day = site_date(m.sent_at_utc, args.tz)
        rows[day]["msgs"] += 1
        if m.text.strip():
            rows[day]["text"] += 1
        if m.attachment:
            rows[day][m.attachment.kind.value] += 1
        if m.sender_name:
            senders[day].add(m.sender_name)
    store.close()

    cols = ["msgs", "text", MediaKind.PHOTO.value, MediaKind.VOICE.value,
            MediaKind.EXCEL.value, MediaKind.PDF.value, MediaKind.VIDEO.value]
    print("date        " + "".join(f"{c:>8}" for c in cols) + "  senders")
    for day in sorted(rows):
        r = rows[day]
        print(f"{day}  " + "".join(f"{r[c]:>8}" for c in cols) + f"  {len(senders[day])}")


def cmd_answer_key(args) -> None:
    config = _config(args.project, args.config)
    out = Path(args.out) if args.out else DATA_ROOT / args.project / "answer_key.xlsx"
    if out.exists() and not args.force:
        sys.exit(f"{out} already exists; it may hold your answers. Use --force to rebuild it "
                 f"(answers are kept, and the old file is backed up first).")
    carry = {}
    if out.exists():
        try:
            carry = read_answers(out)
        except PermissionError:
            sys.exit(f"{out} is open in Excel. Close it and run again.")
        backup = out.with_name(f"{out.stem}.backup-{datetime.now():%Y%m%d-%H%M%S}{out.suffix}")
        shutil.copy2(out, backup)
        print(f"Backed up the old sheet to {backup}")
    store = _store(args.project)
    messages = store.messages()
    store.close()
    count = build_answer_key(messages, out, config=config, media_dir=store.media_dir,
                             n=args.n, tz=args.tz, force=True, carry=carry)
    print(f"Wrote {count} of {len(messages)} stored messages to {out}")
    if carry:
        kept = {m.message_id for m in select_messages(messages, args.n)} & set(carry)
        print(f"Carried over answers for {len(carry)} rows")
        lost = sorted(set(carry) - kept)
        if lost:
            print(f"WARNING: {len(lost)} answered rows are no longer in the sheet (ids {lost}); "
                  f"their answers are only in the backup")
    tagged = len(config.senders)
    print(f"Sender tags: {tagged} tagged, {len(config.parties)} parties"
          + ("" if tagged else " (none; that's fine, tags are optional)"))


def main() -> None:
    p = argparse.ArgumentParser(prog="site-record")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("ingest", help="Ingest a Telegram Desktop JSON export")
    pi.add_argument("export_dir")
    pi.add_argument("--project", required=True)
    pi.set_defaults(func=cmd_ingest)

    pd = sub.add_parser("days", help="Per-day activity summary of stored messages")
    pd.add_argument("--project", required=True)
    pd.add_argument("--tz", default="Asia/Phnom_Penh")
    pd.set_defaults(func=cmd_days)

    pa = sub.add_parser("answer-key", help="Write an Excel sheet of N messages for your own reading")
    pa.add_argument("--project", required=True)
    pa.add_argument("--n", type=int, default=50, help="how many messages (default 50)")
    pa.add_argument("--config", help="project TOML with optional [parties] and [senders] "
                                     "(default: config/<project>.toml if it exists)")
    pa.add_argument("--out", help="default: data/<project>/answer_key.xlsx")
    pa.add_argument("--force", action="store_true",
                    help="rebuild an existing sheet; answers are kept and the old file backed up")
    pa.add_argument("--tz", default="Asia/Phnom_Penh")
    pa.set_defaults(func=cmd_answer_key)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
