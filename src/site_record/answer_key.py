"""
Next step 2 helper: the answer-key spreadsheet.

Picks up to N stored messages and writes them to an Excel file with empty
columns for Vathna's own reading of each message (workers, work done, delays,
instructions, event type...). That reading is the standard every model is
measured against at next step 4, so the sheet has to be easy to fill and
hard to break:

- Messages are picked evenly across the whole project timeline, so the start,
  the delays in the middle and the handover all show up. Roughly 80% have
  text and 20% are media without text (photos or voice with no caption).
  No randomness: the same store always gives the same 50.
- Text is shown after normalisation (Khmer digits as 0-9), exactly what the
  model will see.
- Photos and files link to their copy in the evidence store, so a click opens them.
- An existing sheet is never overwritten unless --force is given, because it
  may hold hours of filled-in answers.

The file contains real client messages, so it belongs under data/ (gitignored).
"""

from pathlib import Path
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from .ceip_enums import EventType
from .models import Message
from .normalize import normalize_text, role_for, site_date

# Filled by the program: (column title, width)
INFO_COLUMNS = [
    ("message_id", 11), ("site_date", 12), ("time", 7), ("sender", 20),
    ("role", 14), ("kind", 14), ("text", 60), ("media_file", 16),
]
# Filled by Vathna: (column title, width, how to fill)
ANSWER_COLUMNS = [
    ("relevant", 9, "Y or N. N for greetings, thanks, 'ok', jokes, stickers."),
    ("manpower", 26, "trade = count; trade = count   e.g. general labour = 12; steel fixer = 6. Only numbers written in the message."),
    ("work_completed", 30, "What work, where, quantity if written. e.g. slab pour, L3 grid A-C"),
    ("equipment", 20, "Equipment named in the message."),
    ("delivery", 20, "What was delivered, from whom, time if written."),
    ("inspection", 20, "Inspection type, by whom, where, result."),
    ("hse", 20, "Toolbox talk, near miss, incident, PPE..."),
    ("visitor", 18, "Who visited, company, purpose."),
    ("weather", 22, "start-end, delay Y/N   e.g. 14:00-15:30, delay Y"),
    ("instruction", 30, "Only an instruction actually given, not a question or plan."),
    ("event_type", 30, "Pick from the list if this could be a delay/claim event. Leave empty if not."),
    ("event_description", 30, "One line: what happened and why it matters."),
    ("tomorrow_plan", 24, "Plan for the next day, if stated."),
    ("notes", 30, "Anything the form can't hold, or doubts about the message."),
]

_HEADER_FILL_INFO = PatternFill("solid", fgColor="D9D9D9")
_HEADER_FILL_ANSWER = PatternFill("solid", fgColor="FFF2CC")


def _spread(items: list, k: int) -> list:
    """k items spaced evenly across the list (first item always included)."""
    if k <= 0:
        return []
    if k >= len(items):
        return list(items)
    step = len(items) / k
    return [items[int(i * step)] for i in range(k)]


def select_messages(messages: list[Message], n: int = 50) -> list[Message]:
    """Pick up to n messages spread over the timeline, about 80% with text."""
    ordered = sorted(messages, key=lambda m: (m.sent_at_utc, m.message_id))
    usable = [m for m in ordered if m.text.strip() or m.attachment]
    if len(usable) <= n:
        return usable
    with_text = [m for m in usable if m.text.strip()]
    no_text = [m for m in usable if not m.text.strip()]
    n_no_text = min(len(no_text), round(n * 0.2))
    n_text = min(len(with_text), n - n_no_text)
    n_no_text = min(len(no_text), n - n_text)  # top up if there are few text messages
    picked = _spread(with_text, n_text) + _spread(no_text, n_no_text)
    return sorted(picked, key=lambda m: (m.sent_at_utc, m.message_id))


def _media_file(msg: Message, media_dir: Path | None) -> Path | None:
    att = msg.attachment
    if not (att and att.sha256 and media_dir and media_dir.exists()):
        return None
    return next(media_dir.glob(f"{att.sha256}.*"), None)


def build_answer_key(
    messages: list[Message],
    out_path: str | Path,
    roles: dict[str, str] | None = None,
    media_dir: str | Path | None = None,
    n: int = 50,
    tz: str = "Asia/Phnom_Penh",
    force: bool = False,
) -> int:
    """Write the answer-key workbook. Returns the number of messages written."""
    out_path = Path(out_path)
    if out_path.exists() and not force:
        raise FileExistsError(f"{out_path} already exists; it may hold your answers. Use --force to replace it.")
    roles = roles or {}
    media_dir = Path(media_dir) if media_dir else None
    zone = ZoneInfo(tz)
    picked = select_messages(messages, n)

    wb = Workbook()
    ws = wb.active
    ws.title = "answers"

    # Hidden sheet holding the dropdown values (an inline list is capped at 255 characters).
    lists = wb.create_sheet("lists")
    for i, et in enumerate(EventType, start=1):
        lists.cell(row=i, column=1, value=et.value)
    lists.sheet_state = "hidden"

    headers = [c[0] for c in INFO_COLUMNS] + [c[0] for c in ANSWER_COLUMNS]
    widths = [c[1] for c in INFO_COLUMNS] + [c[1] for c in ANSWER_COLUMNS]
    for col, (title, width) in enumerate(zip(headers, widths), start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.font = Font(bold=True)
        cell.fill = _HEADER_FILL_INFO if col <= len(INFO_COLUMNS) else _HEADER_FILL_ANSWER
        ws.column_dimensions[cell.column_letter].width = width

    for row, msg in enumerate(picked, start=2):
        local = msg.sent_at_utc.astimezone(zone)
        kind = msg.attachment.kind.value if msg.attachment else "text"
        # path None: Telegram wrote "File not included". sha256 None: listed in the
        # export but the file isn't there (seen on the first real export: 2 large RARs).
        if msg.attachment and (msg.attachment.path is None or msg.attachment.sha256 is None):
            kind += " (not exported)"
        values = [
            msg.message_id,
            site_date(msg.sent_at_utc, tz).isoformat(),
            local.strftime("%H:%M"),
            msg.sender_name,
            role_for(msg.sender_id, roles),
            kind,
            normalize_text(msg.text),
        ]
        for col, value in enumerate(values, start=1):
            ws.cell(row=row, column=col, value=value)
        media = _media_file(msg, media_dir)
        if media is not None:
            link = ws.cell(row=row, column=len(values) + 1, value="open")
            try:  # relative link keeps working if the project folder moves
                link.hyperlink = str(media.resolve().relative_to(out_path.parent.resolve()))
            except ValueError:
                link.hyperlink = str(media.resolve())
            link.font = Font(color="0563C1", underline="single")
        for col in range(1, len(headers) + 1):
            ws.cell(row=row, column=col).alignment = Alignment(wrap_text=True, vertical="top")

    last = len(picked) + 1
    col_of = {h: ws.cell(row=1, column=i).column_letter for i, h in enumerate(headers, start=1)}
    yes_no = DataValidation(type="list", formula1='"Y,N"', allow_blank=True)
    yes_no.add(f"{col_of['relevant']}2:{col_of['relevant']}{max(last, 2)}")
    events = DataValidation(type="list", formula1=f"=lists!$A$1:$A${len(EventType)}", allow_blank=True)
    events.add(f"{col_of['event_type']}2:{col_of['event_type']}{max(last, 2)}")
    ws.add_data_validation(yes_no)
    ws.add_data_validation(events)
    ws.freeze_panes = ws.cell(row=2, column=len(INFO_COLUMNS) + 1)  # keep header and text visible

    howto = wb.create_sheet("how to fill", 0)
    howto.column_dimensions["A"].width = 20
    howto.column_dimensions["B"].width = 100
    intro = [
        "Fill the yellow columns on the 'answers' sheet with YOUR reading of each message.",
        "Write only what the message says. Never estimate a number from a photo (CLAUDE.md rule 4).",
        "Leave a cell empty if the message says nothing about it. Empty is an answer too.",
        "One message can fill several columns (e.g. weather + event).",
        "This sheet contains real client messages: keep it under data/, never commit or share it.",
    ]
    for i, line in enumerate(intro, start=1):
        howto.cell(row=i, column=1, value=line).font = Font(bold=(i == 1))
    start = len(intro) + 2
    howto.cell(row=start, column=1, value="column").font = Font(bold=True)
    howto.cell(row=start, column=2, value="how to fill").font = Font(bold=True)
    for i, (title, _, hint) in enumerate(ANSWER_COLUMNS, start=start + 1):
        howto.cell(row=i, column=1, value=title)
        howto.cell(row=i, column=2, value=hint)
    wb.active = wb.index(ws)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return len(picked)
