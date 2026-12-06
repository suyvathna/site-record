# 0005 Gemini structured output and the discriminated union

Date: 2026-11-11. Status: accepted (Vathna, 2026-11-11).

Question (open item in `extract.py`): does Gemini structured output accept the `section`-discriminated union in `MessageExtraction.items`, or must it be flattened?

Spike: `spikes/gemini_union_check.py`, synthetic fixture messages 3, 4, 7, 9 only, prompt `prompts/extract_v1.md`, temperature 0, one call per message per path. google-genai 3.1.0, Pydantic 2.14.3, Gemini Developer API (free tier, allowed for synthetic data by 0003). Raw outputs in `spikes/out/`.

## Results

| Path | How the schema is passed | Result | Confidence |
|---|---|---|---|
| A | `response_schema=MessageExtraction` | Rejected by the SDK before any request: its `Schema` type forbids `oneOf` and `discriminator`. Model-independent. | verified |
| B | `response_json_schema=MessageExtraction.model_json_schema()` (model note: `gemini-3.5-flash` is routed by Google to `gemini-3.6-flash`, see 0006) | Accepted by the API, 0 of 4 validate. Gemini omits `section` (3, 4, 9) or invents values (`"Instructions"`, `"Events"` in 7). Content otherwise right. | verified (`gemini-3.5-flash`) |
| C | As B, with `section` moved first, made `required`, and `const` replaced by a one-value `enum` | Accepted, **4 of 4 validate**, content correct (see below). | verified on 4 messages, 1 run each |

Why B fails: Pydantic gives `section` a default, so it is not in `required`, and Gemini skips non-required fields. Gemini also did not enforce `const`.

Path C output, checked by hand:
- 3: two manpower items, 12 កម្មករ and 6 ជាងដែក (Khmer digits converted by `normalize` first).
- 4: work item "ចាក់ slab", location "ជាន់ទី 3 grid A-C", quantity null (nothing invented). The fixture photo is a 13-byte fake, so only the caption was sent.
- 7: instruction (role engineer_rep) plus event candidate "Delayed Drawings or Instructions".
- 9: weather 14:00-15:30, `caused_delay` true, plus event candidate "Adverse Weather".

## Decision

Keep the discriminated union. Do not flatten. Pass the schema with `response_json_schema`, built by a small adapter in `extract.py` that does what the spike's `tag_enforced_schema()` does. `schema.py` stays as it is: the patch only changes the JSON Schema sent to Gemini, and the Pydantic model still validates the reply.

## Problems found that `extract.py` must handle

1. **Times come back with a UTC offset** (`"14:00:00-00:00"`, path B gave `"14:00:00.000Z"`). Pydantic accepts them as UTC-aware `time`, so a Phnom Penh 14:00 is silently labelled UTC (verified). Fix in code: drop `tzinfo` from extracted times, since every chat time is local site time (rule 3: deterministic work in code). Or type them as `HH:MM` strings in the sent schema. A one-line prompt note would help but must not be the only guard.
2. **Runaway text.** In path B message 9, `comments` turned into 12.8 KB of filler ("ok. ok. ok. ...") with finish reason STOP. Free-text fields have no `maxLength` and the call had no output cap. Fix: set `max_output_tokens`, add `max_length` to free-text fields (that would be a `schema.py` change, so it needs approval), and treat oversized output as a validation failure (retry once, then store as unextracted, as the contract says).
3. **"Adverse Weather" for 1.5 h of rain** is a weak candidate. Under FIDIC 8.5 it has to be exceptionally adverse climatic conditions. This is a prompt issue (rule 4 in `extract_v1.md`), not a schema issue. The engineer confirms candidates anyway (rule 5).
4. **Environment traps** (verified on this machine): the shell has a global `GEMINI_API_KEY` that differs from `.env`, and `GOOGLE_GENAI_USE_VERTEXAI` is set, so `genai.Client()` silently went to Vertex AI with the other key. `extract.py` must call `load_dotenv(override=True)` and `genai.Client(api_key=..., vertexai=False)`. This matters for decision 0003, because we have to know which key and tier real data goes through. **Rule (Vathna, 2026-11-11): no Vertex AI during development. It may be used for deployment later, only when Vathna explicitly says so. The Vertex credit is used up. Always go through the Google AI Studio key in `.env`.**
5. **`gemini-2.5-flash` is closed to new keys** (404 "no longer available to new users"). `.env.example` and the cost estimate in 0003 both assumed it. Done in 0006: the default is now `gemini-3.5-flash-lite`. The spike used `gemini-3.5-flash`, because `gemini-3.8-flash` returned 503 "high demand" at the time.

## Not shown by this spike

- Reliability: 4 messages, 1 run each. The 50-message measurement (next step 4) is the real test.
- Union plus a real photo in the same request (no real image in the fixtures).
- Behaviour on the paid tier or on other model versions.

## Fallback if the union breaks later: flat item

One `FlatItem` with `section: Literal[...11 tags]` (required) plus every type-specific field as optional (`activity`, `workers_count`, `event_type`, ...). Code then converts each one to the typed item with `TypeAdapter(ExtractedItem).validate_python(...)`, so missing required fields (e.g. `workers_count` on a manpower item) still fail validation. Cost: a larger prompt schema with many irrelevant nullable fields, and a weaker signal to the model about which fields belong together. Not needed now.
