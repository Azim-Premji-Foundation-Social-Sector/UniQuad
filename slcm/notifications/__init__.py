"""Portal notifications: one in-app feed and Web Push for the Parent, Faculty and Student portals.

	from slcm.notifications import notify
	notify(portal, category, users, title, message, path=..., event_key=...)

records each notification in Frappe's Notification Log (the user's history, read state and bell)
and pushes it to the user's devices for that portal (Portal Push Subscription) in a background job.
See spec/notifications/portal_notifications.md.

Kept import-free: hooks.py imports slcm.notifications.constants while apps load.
"""


def notify(*args, **kwargs):
	from slcm.notifications.service import notify as _notify

	return _notify(*args, **kwargs)
