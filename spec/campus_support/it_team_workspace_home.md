# IT Team workspace home

The **IT Team** workspace (Campus & Support) opens on one Custom HTML Block, **IT Team Home**,
built the same way as the Fees workspace home ("Fees Home"). The two ID card charts stay below it
under **Analytics**. The old number cards and shortcuts were removed from the workspace: the
block covers them, and the sidebar still lists every link.

## Sections

| Section | What it shows | Click opens |
|---|---|---|
| Header | Short description; buttons RFID Agent, RFID Cards, Attendance Report, **Generate ID cards** | The page, report or tool |
| Cards & readers | Active students; active students with an RFID card; with ID card issued (`id_card_issued = Yes`); swipes today (RFID SQL Punch Log); active readers (+ active room mappings); cards printed this month (sum of `total_cards_in_bulk` on ID Card Print Log) | The list, filtered the same way |
| Waiting for someone | Only items with a count: RFID sync stopped, RFID agent errors (24 h), active students without RFID card / ID card / photo, unmatched swipes (7 days), ID cards in Error / Draft / Generated (to print), failed or partial generation runs (30 days) | The filtered list |
| One-time setup | RFID Device, Device Mapping, Student RFID Card, ID Card Template (counts), RFID Configuration (on/off) | The list or settings |
| How it works | Six steps from readers to printing, with links | — |
| Records & logs | All IT Team pages, reports and lists | — |

**RFID sync has stopped** shows when RFID SQL Agent Settings is enabled and configured, and
`last_polled_at` is older than 3 poll intervals (at least 15 minutes).

## Access

- Data comes from `slcm.campus_support.it_team_home.get_home` (GET, logged-in users only).
- Every count runs through the Fees home's `_agg` helper: `None` without read permission on the
  DocType, otherwise the user's DocPerm, User Permissions and permission query conditions apply.
- The sync status is returned only to users who can read RFID SQL Agent Settings (System Manager).
- In the block, DocType links show only when `frappe.model.can_read`; pages and reports only when
  they are in `frappe.boot.page_info` / `frappe.boot.allowed_reports`. No role names are hardcoded.
- If the API call fails, the tiles show `—` and the attention area says the numbers couldn't load.

## Files

- `slcm/campus_support/it_team_home.py` (API), `slcm/campus_support/test_it_team_home.py` (tests)
- `slcm/fixtures/custom_html_block.json` ("IT Team Home"), listed in `hooks.py` fixtures
- `slcm/campus_support/workspace/it_team/it_team.json` and the copy in `slcm/fixtures/workspace.json`

## Deploy

`bench --site <site> migrate` (imports the block and the workspace), then clear cache.
No build step, no patch.
