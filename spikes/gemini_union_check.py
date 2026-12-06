"""
THROWAWAY SPIKE (not part of the package). Answers the open item in
src/site_record/extract.py: does Gemini structured output accept the
discriminated union in schema.MessageExtraction.items?

Tests two ways of passing the schema:
  A  response_schema=MessageExtraction          (SDK converts to Gemini's OpenAPI-subset Schema)
  B  response_json_schema=<model_json_schema()> (raw JSON Schema path)
  C  as B, with `section` made required + enum  (see tag_enforced_schema)

Synthetic fixture data only (tests/fixtures/sample_export). Never point this at a real export.
Prompt is read from prompts/extract_v1.md.

Run from repo root, inside the conda env:
    conda run -n site-record python spikes/gemini_union_check.py
"""

import json
import os
import sys
import time
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from site_record.ingest.telegram_export import parse_export
from site_record.normalize import normalize_text, role_for
from site_record.schema import MessageExtraction

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "sample_export"
PROMPT_FILE = ROOT / "prompts" / "extract_v1.md"
CONFIG = ROOT / "config" / "project.example.toml"
OUT_DIR = ROOT / "spikes" / "out"
MESSAGE_IDS = [3, 4, 7, 9]
PATHS = ("A", "B", "C")
TZ = ZoneInfo("Asia/Phnom_Penh")


def real_image(msg) -> bytes | None:
    """Fixture photos are 13-byte fakes for the hashing tests; only send real JPEGs."""
    if not (msg.attachment and msg.attachment.kind.value == "photo" and msg.attachment.path):
        return None
    data = (FIXTURE / msg.attachment.path).read_bytes()
    return data if data[:3] == b"\xff\xd8\xff" else None


def build_prompt(template: str, msg, role: str | None) -> str:
    att = msg.attachment.kind.value if msg.attachment else "none"
    if msg.attachment and msg.attachment.path is None:
        att += " (file not included in export)"
    elif att == "photo" and real_image(msg) is None:
        att += " (image not available, use caption only)"
    return template.format(
        role=role or "unknown",
        message_id=msg.message_id,
        sent_at_local=msg.sent_at_utc.astimezone(TZ).strftime("%Y-%m-%d %H:%M"),
        text=normalize_text(msg.text) or "(no text)",
        attachment_kind=att,
    )


def build_contents(prompt: str, msg) -> list:
    parts = [types.Part.from_text(text=prompt)]
    img = real_image(msg)
    if img is not None:
        parts.append(types.Part.from_bytes(data=img, mime_type="image/jpeg"))
    return parts


def tag_enforced_schema() -> dict:
    """
    Path C: same union, but every item's `section` is required, listed first,
    and an enum instead of const (path B showed Gemini skips defaulted fields
    and ignores const). Patched here only; schema.py is unchanged.
    """
    s = MessageExtraction.model_json_schema()
    for d in s["$defs"].values():
        props = d.get("properties", {})
        if "section" in props and "const" in props["section"]:
            tag = props["section"]["const"]
            sec = {"type": "string", "enum": [tag]}
            d["properties"] = {"section": sec, **{k: v for k, v in props.items() if k != "section"}}
            d["required"] = ["section"] + [r for r in d.get("required", []) if r != "section"]
    return s


def run_one(client, model: str, path: str, contents) -> dict:
    cfg = dict(response_mime_type="application/json", temperature=0)
    if path == "A":
        cfg["response_schema"] = MessageExtraction
    elif path == "B":
        cfg["response_json_schema"] = MessageExtraction.model_json_schema()
    else:
        cfg["response_json_schema"] = tag_enforced_schema()

    rec: dict = {"path": path, "attempts": 0}
    for attempt in range(4):
        rec["attempts"] = attempt + 1
        try:
            resp = client.models.generate_content(
                model=model, contents=contents, config=types.GenerateContentConfig(**cfg)
            )
            break
        except genai_errors.ServerError as e:  # 503 overload: transport retry only
            if attempt == 3:
                rec.update(accepted=False, error=f"{type(e).__name__}: {e}")
                return rec
            time.sleep(5 * (attempt + 1))
        except Exception as e:  # spike: record whatever fails, schema rejection included
            rec.update(accepted=False, error=f"{type(e).__name__}: {e}")
            return rec

    rec["accepted"] = True
    rec["finish_reason"] = str(resp.candidates[0].finish_reason) if resp.candidates else None
    rec["raw_json"] = resp.text
    try:
        parsed = MessageExtraction.model_validate_json(resp.text or "")
        rec["validates"] = True
        rec["parsed"] = parsed.model_dump(mode="json")
    except ValidationError as e:
        rec["validates"] = False
        rec["validation_errors"] = e.errors(include_url=False)
    return rec


def main() -> int:
    # override=True: the shell may hold a different global GEMINI_API_KEY; .env must win.
    load_dotenv(ROOT / ".env", override=True)
    if not os.environ.get("GEMINI_API_KEY"):
        print("GEMINI_API_KEY missing in .env", file=sys.stderr)
        return 1
    # Optional CLI: python spikes/gemini_union_check.py [model] [paths, e.g. ABC]
    global PATHS
    model = (sys.argv[1] if len(sys.argv) > 1 else None) or os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    PATHS = tuple(sys.argv[2]) if len(sys.argv) > 2 else ("A", "B", "C")
    # vertexai=False: a global GOOGLE_GENAI_USE_VERTEXAI would otherwise route to Vertex AI.
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], vertexai=False)

    template = PROMPT_FILE.read_text(encoding="utf-8")
    roles = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["roles"]
    _, _, messages = parse_export(FIXTURE)
    by_id = {m.message_id: m for m in messages}

    results = {
        "run_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "model": model,
        "genai_version": genai.__version__,
        "backend": "vertex" if client.vertexai else "gemini-developer-api",
        "prompt_file": PROMPT_FILE.name,
        "runs": [],
    }
    for mid in MESSAGE_IDS:
        msg = by_id[mid]
        role = role_for(msg.sender_id, roles)
        prompt = build_prompt(template, msg, role)
        contents = build_contents(prompt, msg)
        for path in PATHS:
            rec = run_one(client, model, path, contents)
            if rec.get("accepted") or "ServerError" in rec.get("error", "") or "ClientError" in rec.get("error", ""):
                time.sleep(13)  # free tier: 5 requests/min per model
            rec["message_id"] = mid
            rec["normalized_text"] = normalize_text(msg.text)
            results["runs"].append(rec)
            status = (
                "REJECTED" if not rec["accepted"]
                else ("VALID" if rec["validates"] else "INVALID")
            )
            print(f"\n=== msg {mid} | path {path} | {status}")
            print(rec.get("error") or rec.get("raw_json"))
            if rec.get("validation_errors"):
                print("validation errors:", json.dumps(rec["validation_errors"], ensure_ascii=False, default=str))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"union_check_{datetime.now(TZ):%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
