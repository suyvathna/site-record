"""
THROWAWAY SPIKE. How many tokens does one message cost, and which model really answers?

Reuses the setup from gemini_union_check.py (same fake messages 3, 4, 7, 9, same
prompt file, same "section required" schema that passed in decision 0005).
For each model it records the token counts Google bills for, and the model
version Google reports back (old names can be silently forwarded to a newer model).

Synthetic fixture data only. Gemini Developer API only (no Vertex, CLAUDE.md rule 9).

Run from repo root, inside the conda env:
    python spikes/token_cost_check.py gemini-3.6-flash gemini-3.5-flash-lite
"""

import json
import os
import sys
import time
import tomllib
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError

from gemini_union_check import (  # same folder: spikes/
    CONFIG, FIXTURE, MESSAGE_IDS, OUT_DIR, PROMPT_FILE, ROOT, TZ,
    build_contents, build_prompt, tag_enforced_schema,
)
from site_record.ingest.telegram_export import parse_export
from site_record.normalize import role_for
from site_record.schema import MessageExtraction


def main() -> int:
    models = sys.argv[1:] or ["gemini-3.6-flash", "gemini-3.5-flash-lite"]
    load_dotenv(ROOT / ".env", override=True)
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"], vertexai=False)

    template = PROMPT_FILE.read_text(encoding="utf-8")
    roles = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["roles"]
    by_id = {m.message_id: m for m in parse_export(FIXTURE)[2]}
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=tag_enforced_schema(),
        temperature=0,
    )

    rows = []
    for model in models:
        for mid in MESSAGE_IDS:
            msg = by_id[mid]
            contents = build_contents(build_prompt(template, msg, role_for(msg.sender_id, roles)), msg)
            row = {"model_asked": model, "message_id": mid}
            for attempt in range(3):
                try:
                    resp = client.models.generate_content(model=model, contents=contents, config=config)
                    break
                except Exception as e:  # 503 overload or 429 quota: wait and retry
                    row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
                    time.sleep(20)
            else:
                rows.append(row)
                continue
            row.pop("error", None)
            u = resp.usage_metadata
            row.update(
                model_answered=resp.model_version,
                input_tokens=u.prompt_token_count,
                output_tokens=u.candidates_token_count or 0,
                thinking_tokens=u.thoughts_token_count or 0,
            )
            try:
                MessageExtraction.model_validate_json(resp.text or "")
                row["validates"] = True
            except ValidationError:
                row["validates"] = False
            row["raw_json"] = resp.text
            rows.append(row)
            print(f"{model:24} msg {mid}: answered by {row['model_answered']}, "
                  f"in {row['input_tokens']}, out {row['output_tokens']}, "
                  f"thinking {row['thinking_tokens']}, valid {row['validates']}")
            time.sleep(13)  # free tier: 5 requests/min per model

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"token_cost_{datetime.now(TZ):%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
