# 0007 A free local model as a third candidate

Date: 2026-11-11. Status: accepted (Vathna, 2026-11-11). Nothing installed yet.

## Decision

At the 50-message measurement (CLAUDE.md next step 4), test a free open model running on Vathna's own computer alongside the two Gemini models from 0006:

| Candidate | Cost | Data leaves the computer? |
|---|---|---|
| `gemini-3.5-flash-lite` | ~$3 / month / project | yes (Google, paid tier) |
| `gemini-3.6-flash` | ~$21-42 / month / project | yes (Google, paid tier) |
| Local open model via Ollama (a Gemma model of about 8 billion parameters first) | free | no |

The local model is kept only if it meets the same bar as Gemini: **zero invented numbers**, and instructions and delays found about as well as Gemini finds them. Otherwise remove it (steps below).

## Why

- Free, and client data never leaves the machine, which fully satisfies rule 8.
- Ollama can force the model to fill only what the form allows (constrained decoding), so the missing-`section` problem from 0005 shouldn't happen (inferred).
- Main risk: small open models read Khmer less well than Gemini (guessed). Only the answer key can show how much.
- Speed: likely a few seconds to half a minute per message on this laptop (30 GB RAM, AMD Radeon 890M integrated graphics; guessed). Fine for an overnight batch, too slow for a live bot.

## How it is built (to keep removal simple)

- **Install at step 4 only, not now.** It is useless before real messages and an answer key exist.
- Python talks to Ollama through its local web address (`http://localhost:11434`) using Python's built-in `urllib`. **No new Python package**, so `environment.yml` doesn't change.
- The test code lives in one throwaway file, `spikes/local_model_check.py`. Nothing in `src/` depends on Ollama unless the model passes and Vathna approves.
- The exact model name (Ollama "tag") is picked at install time from Ollama's library, then recorded here.

## Install (at step 4, with Vathna's go)

1. Download the Windows installer from ollama.com and run it. About 1 GB for the program.
2. Download the model, about 5 GB:
   `ollama pull <model-tag>`
3. Check it runs: `ollama run <model-tag> "hello"`

## Remove completely (if it doesn't pass)

Run these in order. Each one frees disk space.

1. **See what's downloaded and how big it is:**
   `ollama list`
2. **Delete the model** (the big part, about 5 GB):
   `ollama rm <model-tag>`
3. **Quit Ollama:** right-click the llama icon in the taskbar tray → Quit Ollama. It runs in the background and starts with Windows.
4. **Uninstall the program:** Windows Settings → Apps → Installed apps → Ollama → Uninstall.
5. **Delete leftover folders**, if they're still there:
   - `C:\Users\User\.ollama`: models and settings
   - `C:\Users\User\AppData\Local\Ollama`: logs
   - `C:\Users\User\AppData\Local\Programs\Ollama`: the program, normally removed by step 4
6. **Delete the test script:** `spikes\local_model_check.py`.
7. **Check:** `ollama` in a new terminal should say "not recognized", and the folders above should be gone.

Nothing else on the machine or in the conda environment needs undoing.

Folder locations are Ollama's usual Windows defaults (inferred). Check them after install and correct this note if they differ.
