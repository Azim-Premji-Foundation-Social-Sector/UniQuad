# Desk navigation: the SLCM dock and area modules (Frappe v16.61)

Frappe v16.61 replaced the desktop icon grid (folders such as Academics, Examination
Management, Student Services) with a **dock**: a rail of buttons, each opening one **Sidebar**.
This page describes how SLCM is laid out for it, and the rules to follow when changing it.

## What the user sees

The SLCM dock (`slcm/dock/slcm/slcm.json`) has these entries, in this order:

| Dock entry | Sidebar | Module | Workspaces in the module | Was (old desktop) |
|---|---|---|---|---|
| Admission | Admission | Admission | (Admission module, unchanged) | Admission folder |
| CLAT Admission | CLAT Admission | Admission | (none: links only) | CLAT Admission icon (Admission folder) |
| PACE Admission | PACE | PACE | (unchanged) | Admission folder |
| Programme Management | Programme Management | Programme Management | Programme Management, Promotions, Student Registration | Academics folder |
| Attendance | Attendance | Attendance | Attendance | Academics folder |
| Examinations | Examinations | Examinations | Examination Management, Transcript Management | Examination Management folder |
| Faculty Management | Faculty Management | Faculty Management | (none: links only) | Faculty Management icon |
| Student Services | Student Services | Student Services | Student Portal, Hostel Management, Placement | Student Services folder |
| Fees Management | Fees Management | Fees Management | Fees Management | Fees Management icon |
| Campus & Support | Campus & Support | Campus Support | IT Team, Venue Bookings | Campus & Support folder |
| Master | Master | Master | Master | Master icon |

The sidebars for Attendance, Examinations, Faculty Management, Student Services, Campus &
Support and Master were converted from the curated v16 sidebar files in
`slcm/workspace_sidebar/` (no longer read by Frappe). Where one dock entry replaces a folder,
the extra areas are collapsed sections (Examinations → Transcripts; Student Services → Hostel,
Placement; Campus & Support → Venue Bookings). Programme Management also gained Department,
Student Registration, Promotions, Promotion Management and Student Promotion.

## Why each area is its own module

The desk decides which sidebar to show from the **module**:

- A workspace opens in the sidebar of its own module (`module_for_workspace` in the desk; a
  Sidebar's `workspaces` are all workspaces of its module). When every area sat in module
  `SLCM`, every SLCM workspace, and every dock click that lands on one, opened in whichever SLCM
  sidebar sorted first (Fees Management, later Attendance).
- So each area is a module (listed in `slcm/modules.txt`, folder `slcm/<module>/`) holding its
  workspaces (`workspace/`) and its sidebar (`sidebar/`).
- The DocTypes, reports and pages stay in module **SLCM**. `hooks.py` declares SLCM a
  *code-only* module whose navigation went to the area modules:
  `code_only_modules = {"SLCM": _SLCM_AREA_MODULES}`. A list or page from SLCM then opens in the
  area sidebar that lists it, or in the first area (Programme Management) if none does.
- Pages that an area sidebar lists must have **System Page** off. In v16.61 a system page opens
  in no sidebar, so a reload or a shared link showed the home sidebar (Accounts). It was turned
  off for the attendance, exam, fee and consolidated dashboards and reports, the exam planner,
  re-exam, improvement exam, promotion management, data map and roles pages, and (2026-12-01)
  the Admission Dashboard. That page is the Admission sidebar's first item, so the SLCM app
  tile and the Admission dock entry land on it; as a system page it switched the desk to ERPNext
  (Accounts sidebar and dock).
- Pages that no sidebar lists and that stay system pages (Course Results, Term Results, Publish
  Results, Result Settings, barcode sheet, transcript pages, Fee Reminder Tool, programme
  dashboard, wiki, module flow, applicant results) are kept in SLCM by
  `public/js/sidebar_fallback.js`: when the desk would show another app's sidebar for a system
  page of the slcm app (a reload, a shared link, a jump from ERPNext), it shows the page's area
  (`PAGE_AREA` there), else the SLCM sidebar last used, else the first area. Moving between SLCM
  pages is unchanged. Add a new exam or fee system page to `PAGE_AREA`.

### CLAT Admission (added 2026-12-08)

CLAT counselling admissions have their own dock entry (icon `scale`, right after Admission) and
sidebar `slcm/admission/sidebar/clat_admission/` (Dashboard, Rounds, Candidates, Payment
Requests, Mail Templates, Settings). It replaced the v16 `workspace_sidebar/clat_admission.json`,
which v16.61 no longer reads.

- The sidebar sits in module **Admission**, so the entry shows for exactly the users who can see
  Admission (no new Module Def, no Module Profile change).
- Admission now owns two sidebars. Frappe orders them by name, so `Admission` stays the module's
  own sidebar: Admission workspaces and the Admission Dashboard still open there. The CLAT
  DocTypes and `clat-admission-dashboard` are listed only in the CLAT sidebar, so they open in it.
  SLCM Payment Request and Email Template keep their own homes (Fees Management, Email).
- Known Frappe limit: a Desk "Edit sidebar" customization is one layer per module, so editing it
  from the CLAT sidebar reads the Admission sidebar's rows. Change the CLAT sidebar in its JSON.
- Its **Open CLAT Office** link (`/clat-office`) is not in the JSON: `slcm/admission/clat/desk_tile.py`
  adds it to the boot for users who may open the office (2027-01-01). It replaces the CLAT Office tile
  on the apps screen, see "From the desk to the office" in `spec/admission/clat_admission.md`.
- Patch `slcm.patches.v2_0.add_clat_sidebar_to_saved_docks` adds the entry after Admission on
  every saved SLCM dock layer (site or user), the same way as the area patch below.
- The desktop-grid icon `slcm/desktop_icon/clat_admission.json` (Admission folder) is an External
  link to `/clat-office`, the Vue staff app, not the desk sidebar (2026-12-21). The dock entry still
  opens the desk sidebar.
- Test: `bench --site <site> run-tests --module slcm.tests.test_clat_dock`.

## Access

Module visibility gates the dock: a user who cannot see a module does not get its entry. To keep
access the same after the split, every area module is blocked wherever SLCM was blocked:

- `fixtures/module_profile.json`: the **PACE** Module Profile blocks all eight area modules.
- Patch `slcm.patches.v2_0.block_slcm_area_modules_like_slcm` does the same for any other Module
  Profile or User that blocks SLCM on a site (rows are inserted directly; saving a Module
  Profile in a patch locks it and the fixture import later in migrate then fails).

Inside a sidebar, Frappe shows a link only if the user may open its target; that is unchanged.

### SLCM tile on the apps screen (`/desk`), added 2026-12-22

The SLCM entry in `add_to_apps_screen` (`hooks.py`) is gated by
`slcm.permissions.has_slcm_app_permission`. Before this, the entry had no `has_permission`, so
every desk user saw the tile, including Pathways-only staff. The tile now shows when:

- the user is Administrator, or
- the user is a System User and one of their **non-automatic** roles has read permission
  (DocPerm / Custom DocPerm, via `frappe.permissions.get_valid_perms`) on a DocType in SLCM or
  one of the eight area modules.

Automatic roles (`All`, `Guest`, `Desk User`, `Administrator`) are ignored, because shared
masters (Gender, State, District, Building, Venue Master, Programme, …) give `All` read access.
Without that rule, every desk user would pass. No role names are hardcoded: to show or hide
SLCM for a role, change that role's permissions on SLCM DocTypes. Website (portal) users never
get the tile. A user with another app's role that can read an SLCM DocType still sees the tile,
for example Helpdesk **Agent** through `HD Ticket Type Of Issue`.

Known gap: the old desktop hid the non-Academics icons from **AAD / AAD Staff**
(`slcm/slcm/utils/academics_desktop.py`, desktop icons only). The dock does not use desktop
icons, so these users see every SLCM area they have module access to, with each sidebar
filtered by permissions. Restricting the dock per role needs a Module Profile per role group.

## Saved dock arrangements

A site's or user's saved dock layer (Manage Dock / "Arrange dock") is the whole rail in v16.61:
entries the app ships later do not appear on it. Frappe's upgrade patch
`convert_custom_sidebars` also saves a site layer when the site has its own sidebars (on the
local site it added the stale `Exam` and `Fees & Payments` sidebars).

- Patch `slcm.patches.v2_0.add_area_sidebars_to_saved_docks` adds the six new areas to every
  saved SLCM layer, after their neighbour in the app's order. It never removes, reorders or
  unhides anything.
- To drop a site's arrangement and go back to the app's dock: **Manage Dock → Reset for
  everyone** (`frappe.desk.doctype.dock.dock.reset_dock_for_everyone("slcm")`), as Workspace
  Manager.

## Rules when changing navigation

- Add or reorder dock entries in `slcm/dock/slcm/slcm.json` and bump `modified`, or migrate skips
  the file. Every row needs an `icon` (a Lucide name, e.g. `clipboard-check`) and a `title`.
- Edit a sidebar on a developer-mode site (it exports to `slcm/<module>/sidebar/<name>/`), or edit
  the JSON and bump `modified`.
- A new workspace goes in its area module, not SLCM, and the area sidebar should link it.
  Workspaces that are not standard ship through `fixtures/workspace.json`; its filter includes
  the area modules, and the fixture copy wins on migrate, so keep it in step with the module file.
- Moving a workspace between modules on a developer site: save it with the new module (a
  standard workspace moves its folder itself; a non-standard one must be exported with
  `export_to_files(..., record_module=...)`, the old folder removed and the fixture updated).
  Never force-import a Workspace JSON (see the workspace re-import trap).
- A sidebar title may differ from its module (`Campus & Support` lives in module
  `Campus Support`, because a module folder cannot contain `&`). A title may not be another
  module's name.
- A page that wants the full width folds the sidebar with `frappe.app.sidebar.fold_for_page()` and
  calls `unfold_after_leaving_page()` on its `hide` event. Never call `close()` for this: it saves
  "collapsed" in the browser, and beside the pinned dock a collapsed sidebar is hidden, so every
  later page opens without one. (The Exam Planner did this until 2026-12-01; `sidebar_toggle.js`
  repairs browsers it left that way.)

## Deployment (UAT / live)

1. Pull the slcm branch with these changes. `bench migrate` creates the eight Module Defs from
   `modules.txt`, imports the moved workspaces, sidebars, pages, dock and the PACE profile, and
   runs both patches.
2. Check the migrate log for `Deleting entity` lines; none are expected from SLCM.
3. If the site has its own SLCM dock arrangement with stale entries, use **Reset for everyone**.
4. `bench --site <site> clear-cache`; users reload the desk.

## If the dock goes back to five entries

Running `bench migrate` with an slcm branch that predates the area modules (for example
`development` before it was merged) undoes this layout on that site:

- it deletes the six area Sidebars that branch lacks (Attendance, Examinations, Faculty
  Management, Student Services, Campus & Support, Master) and moves the area workspaces back to
  module SLCM;
- it can also delete or revert DocTypes that branch lacks (on 2026-11-30 locally: Exam Plan
  Member and Exam Plan Admin Role were deleted; Exam Plan, Examination Settings and Student
  Attendance Condonation lost fields). Their tables and data stay.

Symptom: the Exam dock entry opens an empty "Welcome to the Exam workspace" page, or a
Desk dock edit made then points an entry at an old custom sidebar (such as `Exam`). In developer mode
that edit is written to `slcm/dock/slcm/slcm.json`, so check the file before committing.

Fix: switch back to the right branch and run `bench migrate`. Because the reverted DocTypes now
carry a newer `modified` than their files, also force-reload them, for example
`bench --site <site> --force reload-doc slcm doctype exam_plan` (and the others above). The deleted
Sidebars and DocTypes are listed in **Deleted Document** with the migrate's timestamp.

## Not covered

- **FLE** workspace stays in module SLCM and is in no dock sidebar (the Admission sidebar does
  not list it); it opens by URL or search.
- The Placement workspace links three Number Cards that were never shipped (Placement Applied,
  Placement Shortlisted, Placement Rejected); the desk skips them.
