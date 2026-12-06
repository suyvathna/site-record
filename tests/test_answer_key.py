"""Tests for the answer-key spreadsheet (fake fixture data only)."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from openpyxl import load_workbook

from site_record.answer_key import ANSWER_COLUMNS, INFO_COLUMNS, build_answer_key, read_answers, select_messages
from site_record.ingest.telegram_export import parse_export
from site_record.models import Message
from site_record.project_config import parse_config
from site_record.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "sample_export"
CONFIG = parse_config({
    "parties": {"Builder": "contractor", "Consult": "engineer"},
    "senders": {"user1001": {"party": "Builder", "role": "site_engineer"},
                "user1002": {"role": "foreman"},
                "user1003": {"party": "Consult"}},
})


@pytest.fixture
def stored(tmp_path):
    store = EvidenceStore(tmp_path / "proj")
    store.ingest(parse_export(FIXTURE)[2], FIXTURE)
    msgs = store.messages()
    yield store, msgs
    store.close()


def _fake(n_text: int, n_media: int) -> list[Message]:
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    out = [Message(chat_id="c", message_id=i, sent_at_utc=t0 + timedelta(hours=i), text=f"msg {i}")
           for i in range(n_text)]
    from site_record.models import Attachment, MediaKind
    out += [Message(chat_id="c", message_id=1000 + i, sent_at_utc=t0 + timedelta(hours=i, minutes=30),
                    attachment=Attachment(kind=MediaKind.PHOTO)) for i in range(n_media)]
    return out


def test_small_store_takes_everything(stored):
    _, msgs = stored
    assert [m.message_id for m in select_messages(msgs, 50)] == list(range(2, 12))


def test_selection_is_spread_and_mostly_text():
    picked = select_messages(_fake(n_text=300, n_media=100), 50)
    assert len(picked) == 50
    assert sum(1 for m in picked if not m.text) == 10          # 20% media without text
    text_ids = [m.message_id for m in picked if m.text]
    assert text_ids[0] == 0 and text_ids[-1] > 250             # covers start to end
    assert picked == select_messages(_fake(300, 100), 50)      # same input, same pick


def test_selection_tops_up_when_few_text_messages():
    picked = select_messages(_fake(n_text=5, n_media=100), 50)
    assert len(picked) == 50 and sum(1 for m in picked if m.text) == 5


def test_sheet_content(stored, tmp_path):
    store, msgs = stored
    out = tmp_path / "proj" / "answer_key.xlsx"
    assert build_answer_key(msgs, out, config=CONFIG, media_dir=store.media_dir) == 10

    wb = load_workbook(out)
    assert wb.sheetnames == ["how to fill", "answers", "lists"]
    ws = wb["answers"]
    headers = [c.value for c in ws[1]]
    assert headers == [c[0] for c in INFO_COLUMNS] + [c[0] for c in ANSWER_COLUMNS]
    rows = {r[0].value: r for r in ws.iter_rows(min_row=2)}

    msg3 = rows[3]
    assert msg3[headers.index("text")].value == "ថ្ងៃនេះ កម្មករ 12 នាក់ ជាងដែក 6 នាក់"   # Khmer digits converted
    assert msg3[headers.index("role")].value == "foreman"
    assert msg3[headers.index("party")].value is None                                  # role only, no party
    parties = {r[headers.index("party")].value for r in rows.values()}
    assert {"Builder (contractor)", "Consult (engineer)"} <= parties
    assert msg3[headers.index("time")].value == "08:25"                               # Phnom Penh time (01:25 UTC)
    assert rows[11][headers.index("site_date")].value == "2026-11-03"                 # 00:30 next day
    assert rows[9][headers.index("kind")].value == "photo (not exported)"

    link = rows[4][headers.index("media_file")].hyperlink
    assert link is not None and link.target.startswith("media")                      # relative to the sheet
    assert all(rows[3][headers.index(c[0])].value is None for c in ANSWER_COLUMNS)    # answers left empty


def test_listed_but_missing_file_is_marked(tmp_path):
    from site_record.models import Attachment, MediaKind
    msg = Message(chat_id="c", message_id=1, sent_at_utc=datetime(2026, 10, 1, tzinfo=timezone.utc),
                  text="drawings", attachment=Attachment(kind=MediaKind.OTHER_FILE, path="files/big.rar"))
    out = tmp_path / "k.xlsx"
    build_answer_key([msg], out)
    ws = load_workbook(out)["answers"]
    assert ws.cell(row=2, column=[c[0] for c in INFO_COLUMNS].index("kind") + 1).value == "other_file (not exported)"


def test_never_overwrites_answers(stored, tmp_path):
    store, msgs = stored
    out = tmp_path / "answer_key.xlsx"
    build_answer_key(msgs, out)
    with pytest.raises(FileExistsError):
        build_answer_key(msgs, out)
    build_answer_key(msgs, out, force=True)  # only on purpose


def test_works_with_no_config_at_all(stored, tmp_path):
    store, msgs = stored
    out = tmp_path / "k.xlsx"
    assert build_answer_key(msgs, out) == 10
    ws = load_workbook(out)["answers"]
    headers = [c.value for c in ws[1]]
    assert all(r[headers.index("party")].value is None for r in ws.iter_rows(min_row=2))


def test_rebuild_carries_answers_over(stored, tmp_path):
    store, msgs = stored
    out = tmp_path / "answer_key.xlsx"
    build_answer_key(msgs, out)
    wb = load_workbook(out)
    ws = wb["answers"]
    headers = [c.value for c in ws[1]]
    ws.cell(row=2, column=headers.index("relevant") + 1, value="Y")
    ws.cell(row=2, column=headers.index("manpower") + 1, value="labour = 12")
    first_id = ws.cell(row=2, column=1).value
    wb.save(out)

    carry = read_answers(out)
    assert carry == {first_id: {"relevant": "Y", "manpower": "labour = 12"}}
    build_answer_key(msgs, out, config=CONFIG, force=True, carry=carry)
    assert read_answers(out) == carry
