# Class duration and attendance hours

## Rule

A class's duration is stored in **decimal hours**, rounded to 2 places:

| Class | Stored `duration_hours` |
|---|---|
| 50 min | 0.83 |
| 55 min | 0.92 |
| 1 h 30 min | 1.5 |
| 2 h | 2.0 |

It is calculated from the From / To times by `duration_in_hours()` in
`slcm/slcm/doctype/time_table/time_table.py` (Time Table save and the sync to its Attendance
Session), and by the same formula in `time_table.js` when the form's times change. Attendance
Session copies it; Student Attendance `hours_counted` copies the session's value for a present
student; Attendance Summary adds those up for attended, class and scheduled hours and the
percentage.

## The bug this replaced

Time Table used to store `hours + minutes / 100` (clock notation): 50 min was 0.50 and
1 h 30 min was 1.30. Adding those up as hours undercounted every class that was not a whole
number of hours (a 50-minute class counted as 30 minutes), so attended hours, class hours and
the portals' figures were wrong.

## Fixing existing data

Patch `slcm.patches.v2_0.attendance_decimal_duration_hours` (post model sync, runs on migrate):

1. Recomputes Time Table and Attendance Session `duration_hours` from the stored times (only rows
   whose value differs, so running it again changes nothing).
2. Sets Student Attendance `hours_counted` to the new session duration **only** on rows that had
   copied the old session value (`hours_counted > 0` and equal to it). Absent rows (0) and
   hours set by hand stay as they are.
3. Recalculates the Attendance Summaries of every class touched (`calculate_student_attendance`).

## Display

The Student and Parent portals show hours as hours and minutes ("50 min", "1 h 30 min") with
`duration()` in each portal's `utils/format.js`.

## Tests

- `bench --site <site> run-tests --module slcm.tests.test_attendance_duration`: the formula and
  the patch (idempotent; hand-set and absent hours untouched).
