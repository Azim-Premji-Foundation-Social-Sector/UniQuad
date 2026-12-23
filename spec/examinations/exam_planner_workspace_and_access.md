# Exam Planner: workspace and plan access

## What changed for users

The Exam Planner (`/desk/examination-planner`) is now a workspace instead of a five-step wizard.

- **Left rail:** the exam plan picker and the sections, ending with **Team**. It stays put when you scroll or switch sections. A new section opens at its top and loads in place: the content keeps its height until the new content arrives, and only saves freeze the screen. The counts on a section show what is waiting there.
- **Desk sidebar:** folds away while the planner is open, to give it the width, and comes back as you had it when you leave. It is folded for this page only (Frappe v16.61 `fold_for_page`) and never saved, so a reload, a typed URL or a new tab elsewhere always shows the sidebar. Ctrl+/ still opens it on the planner.
- **Plan header:** term, course and student counts, whether the timetable is published, and a progress track.
  Clicking a progress step lists the courses that have not reached it yet.
- **Overview:** key numbers, and **Needs attention** (most urgent first, each with a button to where it is done).
- **Courses:** every course with its schemas, exam, marks progress, status and **next step**.
  - Tabs: Needs action, Ready, Waiting and Done.
  - You can search, filter by programme and group by status or programme.
  - Clicking a row opens the section where the next step is done.
- **Schemas, Timetable, Students & marks, Results and After results** are the original five steps, unchanged.
  Links from other pages that open a step (`frappe.route_options = { step: 0-4 }`) still land on it.

### Course status (worked out from existing records, nothing new to fill in)

| Status | Meaning | Next step |
|---|---|---|
| Setup | No Evaluation or Grading Schema | Set schemas (Schemas) |
| Mapped | Schemas set, no complete timetable line | Add to the exam timetable |
| Scheduled | In the timetable, marks entry not open | Students arrive from Classes; open marks entry |
| Marking | Marks being entered | Waiting on evaluators, or the marks deadline has passed (needs action), or Submit |
| Submitted | Every student's marks submitted | Lock the marks |
| Locked | Every student's marks locked | Wait for the other courses, then generate and publish results |
| Published | Locked and the plan's results are published | Done |

Once marks entry is open or marks exist, the marks decide the status, even for a course without a timetable line (for example a clinic).

## Who sees which exam plan, and what they can do

**Examination Settings › Exam Planner Access:**

| Setting | Effect |
|---|---|
| Show each exam plan only to its team | **On**: people work only on the plans whose **Team** lists them. **Off**: everyone with Exam Planner access works on every plan (the old behaviour). |
| Roles that see every exam plan | Users with these roles see and manage every plan, for example the Controller of Examinations. System Managers always do. |
| Who can change a plan's team | **Plan team**: a member with Read & write on every programme can change the team. **Plan admins only**: only System Managers and the roles above can. |

### The team

Manage the team in the planner's **Team** section (last in the menu) or on the Exam Plan form. The section has two tabs.

**Members** is a table with one row per person: **Person**, **Access** and **Programmes**. People who can't change the team see it as **View only**.

- **Add several people at once:** search, tick as many people as you need, pick the access and programmes they all get, then click **Add**.
- **Change several at once:** tick rows (or the header box for everyone). A bar appears to set access, set programmes, or remove them.
- **Selected programmes** show as tags; **Change** opens the programme ticks.
- Changes are kept until you click **Save team**. The footer says **Unsaved changes**, and **Discard** puts the team back.
- Leaving the section, switching plan or switching tab with unsaved changes asks first.
- **Save team** refuses while people are picked but not added, or while a row has Selected programmes with none ticked.

**Change log** lists every change to the team, newest first, grouped by day:

- Each save shows who made it and when, and one line per person: **Added**, **Changed** (old → new access or programmes) or **Removed**, with their access and programmes.
- Filter by All, Added, Changed or Removed. **Show older changes** loads 20 saves at a time; the oldest page ends with who created the plan.
- Every team member can read it, including Read only and programme-limited members.
- It comes from the Exam Plan's version history (**Track Changes** is on for Exam Plan), so saves from the Exam Plan form show too. `get_team_log` matches rows by user, because Save team replaces every row. Saves that don't touch the team are left out.
- History starts when Track Changes was switched on; earlier team changes were not recorded.

Each person in the team has two settings:

- **Access:**
  - **Read & write:** works on the plan.
  - **Read only:** can open everything, but no change is saved.
- **Programmes:**
  - **All programmes:** every course of the plan.
  - **Selected programmes:** only the courses taught in those programmes, from the Classes of the plan's term. On the form they are stored one per line, because programme names can contain commas.

Rules for the team list:

- Whoever creates a plan joins its team with Read & write on all programmes.
- Only active desk users can be added.
- Programmes must exist.
- A member limited to some programmes, or read only, cannot change the team. Otherwise they could widen their own access.

| | Read & write, all programmes | Read & write, some programmes | Read only |
|---|---|---|---|
| Overview, Courses | Every course | Their courses | Every course (or theirs, if limited) |
| Schemas | Edit | Edit their courses | View |
| Timetable | Edit, import, publish | View their courses | View |
| Students & marks | Everything | Their courses: open, enter, lock marks | View |
| Results, After results | Everything | Not available (whole plan) | View |
| Team | Change it | View | View |

### How it is enforced

Everything is enforced on the server.

**Request gate:** `slcm.slcm.utils.exam_plan_access.gate`, a `before_request` hook, checks every call to the exam page APIs:

- Exam Planner, Course Results, Term Results, Publish Results, Result Settings, Re-exam, Improvement Exam, Barcode Sheet, Exam Dashboard and `exam_plan_api`.
- This includes methods that never call their module's `_check_access()`.

For a call that names a plan:

- **Not in the team:** refused.
- **Read only:** anything that isn't a read is refused. A read is a method named `get_*`, `download_*`, `export_*`, `check_*`, `preview_*` or `search_*`. So a new endpoint is refused to Read only members until it is named like a read.
- **Selected programmes:** every course the call names must be theirs. This covers `course`, `courses`, `selected_courses` and the courses in `assignments`. A call that names no course is refused, apart from the planner's lists, which are filtered to their courses, and the team change log.

Calls that name no plan (shared lookups and setup) keep their own checks.

**Writes are POST-only, with their own check (2026-12-23):**
- Every Exam Planner write, and the `exam_plan_api` writes, accept POST only.
- The `exam_plan_api` writes are `save_component`, `save_assessment_type`, `save_schema`, `save_course_schema`, `unmap_course_schema`, `sync_course_schedule_from_assignments` and `purge_old_change_logs`. They also run the Examination pages' `_check_access()`, because they save with `ignore_permissions`.
- The `download_*` methods stay GET; they are opened as links.
- See [Security hardening, December 2026](../platform/security_hardening_2026_12.md).

**Desk:** the Exam Plan list, form and Link fields follow the team through the `permission_query_conditions` and `has_permission` hooks. Only full Read & write members may write the Exam Plan document itself, because it holds the whole timetable.

**Plan pickers and the Exam Dashboard** show only the user's plans.

## Deployment

1. Run `bench migrate`. It creates *Exam Plan Member* and *Exam Plan Admin Role*, adds the fields, switches on Track Changes for Exam Plan, and runs the patch `slcm.patches.v2_0.exam_plan_team_from_owner`.
   - **Check every app's branch first.**
   - The patch puts each existing plan's creator in its team (Read & write, all programmes), gives any older team rows Read & write, and switches the restriction **on** the first time it runs.
   - Plans created by Administrator get no team, so only System Managers see them until a team is set.
2. After migrate, in **Examination Settings › Exam Planner Access**:
   - Add the roles that should see every plan.
   - Then fill each plan's **Team**.
3. No `bench build` is needed: the planner is a desk page. Clear the cache if browsers show the old page.

## Tests

```
bench --site <site> run-tests --module slcm.slcm.tests.test_exam_plan_access
```

25 tests cover:
- Visibility in the list, form, `get_list` and API for members, non-members, admin roles and System Manager.
- Read only and programme-limited members through the request gate, including a method that has no access check of its own.
- The planner lists for every access level, the team user search, and the team change log (added, changed, removed, paging, who may read it).
- The restriction turned on and off.
- Team edits, including the "Plan admins only" rule.
- Inactive and website users.
- The patch running twice.
- Every course status and next step.
