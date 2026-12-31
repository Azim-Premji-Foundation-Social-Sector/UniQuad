# SLCM glossary

Domain terms used in code, specs and architecture reviews. Add a term when a module is named after it.

**Portal viewer**: the person a portal request acts for, and the students they may see. A student
(themselves), a parent (their wards, by Student Parent email) or a faculty member (their Faculty
record). In View as Student / Parent / Faculty, the person a desk user chose. Each portal resolves
it in one module: `student_portal/access.py`, `parent_portal/access.py`, `faculty_portal/access.py`
(+ `identity.py`). _Avoid_: "current user" (the desk user in view-as is not the viewer).

**Ward**: a Student Master a parent may see, because the parent's email is on its Parent Details
(Student Parent) table.

**Student Portal role**: the roles set on Roles & Permissions > Portals for the Student Portal
(default `slcm_Student`, `Student`). Without it a login is not a student viewer, even with a linked
Student Master.

**View as**: a desk user opening a portal as one student, parent or faculty member, without signing in
as them (`<portal>/view_as.py`).

See also: [Package layout](platform/package_layout.md).
