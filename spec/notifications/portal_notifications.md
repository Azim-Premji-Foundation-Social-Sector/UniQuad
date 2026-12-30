# Portal notifications (push and in-app)

One notification system for the **Parent**, **Faculty** and **Student** portals: a stored history
with read state and a bell in each portal, live updates while the portal is open, and Web Push
to phones and computers when it is closed.

## How it works

```
Business event (doc event / scheduler / Portal Push Message)
  → slcm.notifications.notify(portal, category, users, title, message, path=..., event_key=...)
      queues; nothing runs inside the business transaction, a rollback queues nothing
  → background job (after commit), 500 users per job
      → recipients filtered: enabled users with the portal's role (Roles & Permissions > Portals)
      → Notification Log per user  (history, unread count, bell; realtime "slcm_notifications")
      → Web Push to the user's active devices for that portal (Portal Push Subscription)
      → Portal Push Delivery Log per device (Sent / Retry / Failed / Expired)
      → email per person, when the portal's settings have "Email portal notifications" on
  → browser push service (Google FCM, Mozilla, Microsoft, Apple)
  → the portal's service worker shows the notification; a tap opens the page inside that portal
```

- **Standard Web Push with VAPID** (`pywebpush`). No Firebase SDK, no Frappe relay, no paid
  service. The payload is encrypted for the browser (RFC 8291): push services only see ciphertext.
  (HRMS uses Frappe's central relay and Firebase; that sends notification text through a third
  party and can't tell portals apart, so it wasn't used here.)
- **One service worker per portal**, from one template (`slcm/portal_pwa/service-worker.js`),
  served at `/parent-portal-sw.js` (scope `/parent`), `/faculty-portal-sw.js` (`/faculty`) and
  `/student-portal-sw.js` (`/student`). Each portal's subscription belongs to its own worker, so a
  push for the Parent Portal can never open in the Faculty Portal.
- **Idempotent**: each notification carries an event key (`ABS:<attendance>`, `PAY:<payment>`,
  `MSG:<message>`…). A unique index on `(for_user, slcm_event_key)` gives each person one
  notification per event, even when an event fires twice or two workers race.
- **Never blocks the business action**: notify() only queues; event handlers catch and log
  their own errors (Error Log, title "Portal notification: …").

## What users can and can't change

Users **can't** choose categories. The institution decides what is sent.

### Push is on by default

Every signed-in portal user gets push on each device without visiting Settings:

- **The browser already allows notifications for the site:** each time the portal opens, this
  browser is subscribed and registered, with no tap (`pushSync` in
  `frontend/src/shared/notifications/push.js`, about 1.5 s after load).
- **The browser hasn't been asked yet:** browsers only show their permission dialog after a tap,
  so a **"Turn on notifications"** card (`PushPrompt.vue`) appears bottom-right a few seconds after
  the portal opens. It waits while the *Install* card is on screen (`pwa.promptOpen`), so the two
  never overlap. *Turn on* asks the browser and subscribes; *Not now* hides it for this visit
  (tab session).
- **Never shown / never subscribed:** when the user turned push off on this device, when the
  browser blocks notifications (Settings shows how to unblock), where push can't work (iPhone or
  iPad outside the Home Screen app, plain http, unsupported browsers), when Portal Notification
  Settings › *Send push notifications* is off, and in admin preview / View as.
- A **Turn off** (or *Remove* on this device) is remembered per user and device
  (`localStorage` `slcm-push-off:<portal>:<user>`), so push isn't switched back on by itself. An
  expired subscription found by *Send a test* is dropped without counting as a Turn off.
- Shared computers: signing out still unsubscribes the browser; the next person who signs in gets
  their own subscription by default.

### What a user can change

In each portal (*Notifications › Settings*) a user can:

- turn push off (or back on) **for this device**,
- see their devices and remove any of them,
- send a test notification to this device.

Turning push off never removes anything from the notification history.

## Data model

| What | Where |
|---|---|
| History, read state, bell | Frappe **Notification Log**, plus custom fields `slcm_portal`, `slcm_priority`, `slcm_event_key`, `slcm_dismissed`, `slcm_push_message` (added on migrate by `slcm/notifications/setup.py`), with an index `(for_user, slcm_portal, read)` and a unique `(for_user, slcm_event_key)` |
| Categories | **Portal Notification Category** (one per Notification Type). The list is fixed in code (`slcm/notifications/constants.py`). Admins switch a category on or off, turn its push off, set the default priority, or **hide details on the lock screen** (push shows "New fee reminder", the full text appears once the portal is open) |
| Devices | **Portal Push Subscription**: user, portal, device label, endpoint (only push-service hosts), keys (auth secret encrypted), status Active / Expired / Revoked, last delivery, failures |
| Delivery | **Portal Push Delivery Log**: one row per device per notification, HTTP status, attempts, next retry. Cleared after 30 days (Log Settings) |
| Announcements | **Portal Push Message** (submittable): title, message, portal, category, priority, page it opens, audience, schedule, delivery counts |
| Settings | **Portal Notification Settings** (Single): push on/off, VAPID keys, contact address, max pushes per person per hour (default 30; beyond that, in-app only) |

### Email

Each portal's settings (**Parent / Faculty / Student Portal Settings › Notifications › Email
portal notifications**, on by default) decides whether its notifications are also emailed. The
email goes to the user's email address and has the title, the message and a link that opens the
page in that portal (and marks the notification read). It is sent by the same background job
(`slcm.notifications.service.email_logs`) and queued in Email Queue like any other email.

- **Fee Reminder** and **Campus Entry and Exit** are never emailed from here: the fee reminder job
  and the RFID alert already send their own emails, so that would be a second copy.
- Frappe's own "new notification" email stays off for portal categories
  (`notification_skip_email_types` in hooks.py): it links to the Desk form, which portal users
  can't open, and can't follow a per-portal switch.
- Turning email off changes nothing else: the bell, history and push work the same.
- Existing sites: the patch `enable_portal_notification_emails` turns the switch on where it was
  never saved (a new Check on a Single otherwise reads as off).

## Categories and the events that send them

| Category | Portals | Sent by |
|---|---|---|
| Student Absent | Parent | Student Attendance saved as Absent, **only when Attendance Settings › Parent Absence Alert › "Notify when a student is marked absent in class" is ticked (off by default)**; today's or yesterday's classes only, so imports of old registers send nothing |
| Attendance Update | Student | Same event and the same switch |
| Payment Confirmation | Parent, Student | Fee Payment submitted |
| Fee Reminder | Parent, Student | The daily fee reminder job (`slcm.slcm.fee.scheduler.send_due_reminders`), next to its email |
| Campus Entry and Exit | Parent | The hourly RFID no-swipe alert (`slcm.slcm.utils.parent_rfid_alert`), next to its email: only when Attendance Settings › Parent Absence Alert › "Enable Parent RFID Absence Alert" is ticked, inside its days and time window |
| Announcement / Important Notice | All | Student Announcement and Faculty Announcement when published (same audience rules as the portals); a daily job catches ones published with a future date. Urgent priority uses Important Notice |
| Approval Request | Faculty | Student Attendance Condonation submitted (to the class's faculty member) |
| Attendance Shortage, Exam Timetable, Exam Schedule, Results Published, Grades Updated, Course Enrolment, Timetable Change, Course Assignment, Attendance Reminder, Academic Task, Student Notice | as listed in Desk | **Portal Push Message** for now (no automatic event yet) |

Adding an automatic event: call `notify()` from the module's doc event with a stable `event_key`
and a `path` inside the portal (see `slcm/notifications/events.py`).

The live alerts each portal already worked out from its own data stay in the bell's **Needs
attention** section (Parent: courses below the attendance threshold; Faculty: pending attendance
sessions and condonation requests; Student: the existing live feed).

## Admin (Desk)

- **Portal Push Message**: write the message, pick the portal, category and audience, then
  **Submit** to send now (or at *Send at*). Audiences: All, Programmes, Batches, Courses, Academic
  Years, Students, Users (Parent and Student portals; for parents these mean the parents of those
  students), and All, Departments, Faculty Members, Users (Faculty Portal). *Count recipients*
  before sending; *Retry failed pushes* and *Delivery log* after. A scheduled message can be
  cancelled until it goes out.
- **Student Announcement › Send again** (form button): sends a live announcement's
  notification once more to its current audience (bell, push, and email when the portal's
  settings have it on), instead of creating a new announcement. Saving an announcement again never
  re-sends (same event key `ANN:<name>`); *Send again* uses a fresh one (`ANN:<name>:R<timestamp>`).
  Needs write permission on the announcement; only active, published, not-expired announcements;
  unsaved changes must be saved first; a second send within 2 minutes is refused (double clicks);
  each send leaves a timeline comment ("Notification sent again to N student(s)").
  Server: `slcm.slcm.doctype.student_announcement.student_announcement.send_again` (POST).
- **Student Announcement › Set reminder** (form button) and the **Reminders** table: send the
  announcement's notification again at a chosen date and time, to its audience at that moment.
  Each row (child DocType **Announcement Reminder**: Remind At, Status Scheduled / Sent / Skipped,
  Sent On, Recipients) is sent by `slcm.notifications.events.send_due_announcement_reminders`
  (every 5 minutes, so up to 5 minutes late), with its own event key `ANN:<name>:REM:<row>`: a row
  processed twice still reaches each person once. Rules (`StudentAnnouncement.validate_reminders`):
  a new or changed time must be in the future, on/after the Publish Date and on/before the Expiry
  Date; a sent or skipped reminder can't be moved; no two waiting reminders at the same time; at
  most 10 waiting. Status, Sent On and Recipients are set only by the server (a form left open
  while a reminder went out can't turn it back into Scheduled). An announcement that is inactive
  or expired when its reminder is due gets the row marked **Skipped**. Remove a Scheduled row to
  cancel it. Each sent / skipped reminder leaves a timeline comment. The button calls
  `...student_announcement.add_reminder` (POST, write permission); a refused time changes nothing.
- **Portal Notification Category**: switch categories, push and lock-screen text.
- **Portal Push Subscription**: see devices; set a device to Revoked to stop it.
- **Portal Push Delivery Log**: delivery per device, with errors.
- Role **slcm_Notification Manager** (and System Manager) has access to all of these.
- Where to find them: **Desk › Master**, section **Portal Notifications** (sidebar and workspace,
  `slcm/master/sidebar/master/master.json` and `slcm/master/workspace/master/master.json`):
  Send Portal Message, Notification Categories, Notification Settings, Push Devices, Push
  Delivery Log.

## Portal pages and API

| Portal | Pages |
|---|---|
| Parent | bell in the navbar, `/parent-portal/notifications`, `/parent-portal/notifications/settings` |
| Faculty | bell in the navbar, `/faculty-portal/notifications`, `/faculty-portal/notifications/settings` |
| Student | bell in the navbar, `/student-portal/notifications`, `/student-portal/notifications/settings` |

Shared Vue code: `frontend/src/shared/notifications/` (bell, centre, settings, feed store, push).
The student page mounts the same settings component (`frontend/src/student_notifications`).

`slcm.api.portal_notifications` (every method takes `portal` = parent / faculty / student):
`get_unread_count`, `get_feed`, `get_categories` (GET); `mark_read`, `mark_all_read`, `dismiss`
(POST); `get_push_config`, `get_devices` (GET); `register_subscription`, `unregister_subscription`,
`send_test` (POST, rate-limited per user).

A page opened from a notification carries `?n=<id>`: the page marks it read and removes the
parameter. A push tapped while the portal is open focuses that window and goes to the page.

## Security

- Every method: signed-in user, the portal's role, and only the user's own notifications and
  devices. Recipients are always worked out on the server; ids from the browser are never trusted.
  Parent links only ever carry the parent's own ward.
- Registering a device: only HTTPS endpoints on known push services (the server posts to them,
  so this blocks requests to internal addresses), valid keys, and only real portal members (not an
  administrator's preview). A browser signed in as someone else moves to the new user, and
  signing out unsubscribes the browser, so a shared computer never shows the previous person's
  notifications.
- Links in notifications can only point inside the portal (server and service worker both check).
- The VAPID private key and device auth secrets are stored encrypted and never sent to a browser.
- Admin actions are tracked (Version history on Portal Push Message, categories and settings).

## Browser support

| Browser | Push |
|---|---|
| Chrome / Edge (Windows, macOS, Linux, Android) | Yes |
| Firefox (desktop, Android) | Yes |
| Safari on macOS 13+ | Yes |
| iPhone / iPad (iOS 16.4+) | Only when the portal is **added to the Home Screen** and opened from there; the settings page shows the steps |
| Older browsers, in-app browsers, private windows | No: the settings page says so; the bell and history still work |

Push needs HTTPS (localhost is allowed for development).

## Setup and deployment

0. **Frappe v16.52 or later** (`bench version`): portal categories are Notification Types, and
   the `notification_skip_email_types` hook stops Frappe's own email for them; both arrived in
   v16.52. Don't use newer-only Frappe APIs here: the per-user limit on `register_subscription`
   and `send_test` is our own (`_per_user_limit`), because `rate_limit(user_based=True)` only
   exists from v16.61 and broke every method of the API on older sites.
1. `pywebpush` is in `pyproject.toml`: `bench setup requirements` (Frappe Cloud installs it on deploy).
2. `bench --site <site> migrate`: creates the DocTypes, the Notification Log fields and indexes,
   the categories and, the first time, a VAPID key pair (Portal Notification Settings).
3. `bench build --app slcm` (the Vue build output is not in git).
4. Restart the bench (web, workers, scheduler) so workers load the new code.
5. In **Portal Notification Settings**, set *Contact for push services* to a real address,
   e.g. `mailto:it@university.edu` (Apple and Mozilla may refuse pushes without one).
6. Give notification admins the role **slcm_Notification Manager**.
7. On-prem servers: allow outbound HTTPS from the workers to `fcm.googleapis.com`,
   `updates.push.services.mozilla.com`, `*.notify.windows.com` and `web.push.apple.com`.

### VAPID keys

Generated once on migrate and kept in Portal Notification Settings (private key encrypted with
the site's encryption key). To manage them yourself instead (several sites sharing keys, or keys
kept outside the database), put them in site config; these take precedence:

```
bench --site <site> set-config slcm_vapid_public_key  <base64url public key>
bench --site <site> set-config slcm_vapid_private_key <base64url raw private key>
bench --site <site> set-config slcm_vapid_subject     mailto:it@university.edu
```

`slcm.notifications.webpush.generate_vapid_keys()` (bench console) makes a pair. *Generate new
keys* in Portal Notification Settings replaces them: every device then stops receiving push (marked
Expired); each device subscribes again with the new key the next time its user opens the portal
(push is on by default). Don't change keys without a reason.

## Troubleshooting

| Symptom | Check |
|---|---|
| Bell works, no push at all | Portal Notification Settings › Send push notifications; the category's *Send push*; workers running (`bench doctor`); Error Log "Portal notification: push failed" |
| Delivery Log shows 403 or 401 | VAPID keys changed or don't match: devices re-subscribe the next time their user opens the portal |
| Delivery Log shows 404 / 410 (Expired) | Normal: the browser dropped the subscription; the device is marked Expired |
| Delivery Log shows Retry with status 0 | The server can't reach the push service (firewall / DNS, step 7 above) |
| "Turn on" says the browser can't receive push | Private window, in-app browser, or iPhone not installed to the Home Screen |
| Settings say "Blocked in the browser" | The user blocked notifications for the site; the page lists how to allow them |
| No live update of the bell | socket.io not reachable: the bell still refreshes every 2 minutes and when the tab comes back |
| A user gets nothing | They need the portal role (Roles & Permissions › Portals), an enabled User, and for parents an email on the student's Parent Details |

## Tests

- `bench --site <site> run-tests --module slcm.tests.test_portal_notifications`: recipients and
  portals, idempotency, categories, the API's ownership and access rules, subscription validation,
  push delivered encrypted to a local push server and decrypted, 410/429/400 handling and retries,
  lock-screen text, hourly cap, Portal Push Message (audiences, send, schedule, cancel), the
  business events, link safety, the student bell and the service worker template.
- `slcm.tests.test_fresh_install`: slcm still installs on a brand-new site (Single DocType Link
  defaults, fixture workspace routes, notification setup on install). CI
  (`.github/workflows/portal-notifications.yml`) installs a new Frappe v16 site and runs both modules.
- Browser tests (`slcm/tests/portal_notifications/ui/`, see the spec file header): bell, opening a
  notification, `?n=` links, the centre (filters, search, read/unread, dismiss and undo, mark all),
  settings without category choices, live updates, phone width, the student page, the public
  worker files. With `NT_CHROME=/opt/google/chrome/chrome` the installed-Chrome tests also run:
  a real push through Google's push service, and, for each portal, push on by default (the
  "Turn on notifications" card after the Install card; silent subscribe when the browser already
  allows it; Turn off stays off after a reload). FCM can take ~30 s to subscribe headless Chrome.
- Still to check by hand on real devices: Android Chrome, iPhone (installed), Safari on macOS,
  tapping a notification with the portal closed.
