# Role and Module Profiles shipped by SLCM

SLCM ships 4 Module Profiles and 23 Role Profiles: the `slcm_*` profiles and the Admission / PACE
ones. They live in `slcm/setup/profiles/` (`module_profile.json`, `role_profile.json`) and are
applied by `slcm.setup.profiles.sync.sync`, which runs from `after_migrate`.

## Why they are not fixtures (2026-12-22)

Frappe re-imports every file in `slcm/fixtures/` on every migrate, even when nothing changed.
Saving a Module or Role Profile queues an "update all users" job and locks the profile (a file in
`sites/<site>/locks/`) until a worker runs that job. With no worker running (a local bench without
`bench start`), the next `bench migrate` stopped at the first profile:

> DocumentLockedError: This document is currently locked and queued for execution.

The sync saves a profile only when it differs from the JSON. So:

- A migrate with no profile change queues nothing and locks nothing.
- A changed profile is saved, and its users are updated by the background job, as before.
- A changed profile that is still locked from an earlier save is skipped with a message and synced
  on the next migrate. The migrate itself goes on.
- A profile missing on the site is created.
- As with fixtures, a profile edited by hand on a site is set back to the JSON on migrate.

## Changing a profile

1. Edit it in Desk on a dev site.
2. Write the JSON back: `bench --site <site> execute slcm.setup.profiles.sync.export`.
   It exports the profiles already listed in the files. For a new profile, add a stub
   `{"doctype": ..., "name": ...}` to the file first, then export.
3. Commit the JSON. `bench migrate` applies it on the other sites.

## Clearing old locks on a local bench

Locks left by earlier migrates go away when their jobs run: `bench worker --burst`, or keep
`bench start` running.

## Tests

`bench --site <site> run-tests --module slcm.setup.profiles.test_sync`
