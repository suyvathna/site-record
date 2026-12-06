# How to export a site group from Telegram (for the contractor contact)

Use this for next step 1. Send the "For the contractor" part to your contact.

## For the contractor

1. Use **Telegram Desktop** on a Windows or Mac computer (download it from desktop.telegram.org). The phone app can't make this kind of export.
2. Log in with an account that was in the site group for the whole project, ideally the site engineer's.
3. Open the group. Click the **⋮** menu (three dots, top right) → **Export chat history**.
4. Tick only these:

   | Option | Tick? | Why |
   |---|---|---|
   | **Photos** | **yes** | Required. Without it photos come out as "File not included". |
   | **Files** | **yes** | Required. Excel, PDF and Word attachments. |
   | **Voice messages** | **yes** | Stored as evidence (not transcribed in v1). Small files. |
   | Video messages (round videos) | yes | Usually small. |
   | Videos | only if disk space allows | Stored but not read in v1; can be gigabytes. |
   | Stickers | no | No site information. |
   | GIFs | no | No site information. |

5. Set **Size limit** to the maximum, so large files aren't skipped.
6. Set **Format** to **Machine-readable JSON**. Not HTML.
7. Date range: the whole project is best. One month is enough for the first test, but pick a month **with a real delay or problem in it**, and export **one day extra on each side** (e.g. 30 Sep to 31 Oct for October). Telegram uses the exporting computer's clock, and site-record re-cuts the days in Phnom Penh time anyway.
8. Click **Export**. Telegram creates a folder named like `ChatExport_2026-11-12` containing `result.json` and folders such as `photos/` and `files/`.
9. Zip that folder and send it privately: a shared drive link or USB stick, **not** posted in any group.

## For Vathna, before you receive it

- **Get written permission** first (an email or a message is enough). Say what the data will be used for, that it stays on your computer, that it's processed by Google's paid service (which doesn't use it for training), and that you'll show them the result. Keep that message.
- Save the unzipped folder **outside the repo or under `data/`**. Never anywhere git could pick it up.
- Then run:
  ```
  site-record ingest <path to ChatExport folder> --project <CODE>
  site-record days --project <CODE>
  ```
- Check that the message count roughly matches what you see in the group, and that `photo` counts aren't zero.
