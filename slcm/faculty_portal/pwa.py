"""Installable Faculty Portal app (PWA), the same approach as the Parent Portal (slcm/parent_portal/pwa.py).

Two root-level files, served by FacultyPortalPWAPage (hooks.page_renderer):

	/faculty-portal.webmanifest  the web app manifest, named and coloured from Faculty Portal Settings
	/faculty-portal-sw.js        the service worker (slcm/portal_pwa/service-worker.js, shared)

The app's scope is "/faculty": that prefix covers both /faculty (the sign-in page on the Faculty &
Student tab, where the install popup first shows, and the app's start page) and /faculty-portal/...
(the portal itself), so signing in inside the installed app never leaves the app window. Neither
path matches the "/faculty-portal/<path:app_path>" route rule, so they reach this renderer.
"""

import re

import frappe
from frappe.utils import get_url
from frappe.website.page_renderers.base_renderer import BaseRenderer

MANIFEST_PATH = "faculty-portal.webmanifest"
SW_PATH = "faculty-portal-sw.js"

APP_SCOPE = "/faculty"
START_URL = "/faculty"
DEFAULT_NAME = "Faculty Portal"
DEFAULT_COLOR = "#920C24"


def icon_dir():
	"""The App Icon set from Faculty Portal Settings, or the built-in icons (slcm/portal_pwa/icons.py)."""
	from slcm.portal_pwa.icons import icon_dir as _icon_dir

	return _icon_dir("faculty")


def _appearance():
	# The admin's own values, not get_faculty_portal_settings(): that merges the signed-in faculty
	# member's accent preference, and the manifest is publicly cached (one person's colour for all).
	try:
		s = frappe.db.get_singles_dict("Faculty Portal Settings")
		return s.get("portal_title"), s.get("primary_color")
	except Exception:
		# Never break the manifest over settings (e.g. during install).
		return None, None


def theme_color():
	color = _appearance()[1]
	return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else DEFAULT_COLOR


def app_names():
	"""(full name, short name): "<title> Faculty Portal", shown as "Faculty Portal" under the icon."""
	title = (_appearance()[0] or "").strip()
	if not title or title.lower() == DEFAULT_NAME.lower():
		return DEFAULT_NAME, DEFAULT_NAME
	full = title if "faculty" in title.lower() else f"{title} {DEFAULT_NAME}"
	return full, DEFAULT_NAME


def build_manifest():
	icons = icon_dir()
	name, short_name = app_names()
	return {
		"id": APP_SCOPE,
		"name": name,
		"short_name": short_name,
		"description": "Your classes, attendance, grades and announcements",
		"start_url": START_URL,
		"scope": APP_SCOPE,
		"display": "standalone",
		"orientation": "any",
		"background_color": "#FFFFFF",
		"theme_color": theme_color(),
		"categories": ["education"],
		# Lets the page ask whether it is already installed (navigator.getInstalledRelatedApps)
		"related_applications": [{"platform": "webapp", "url": get_url(f"/{MANIFEST_PATH}")}],
		"icons": [
			{"src": f"{icons}/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
			{"src": f"{icons}/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
			{"src": f"{icons}/maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
			{"src": f"{icons}/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
		],
	}


def head_tags():
	"""The <head> values both PWA pages (/faculty and /faculty-portal) put in their HTML, plus what
	the frontend's shared/pwa.js needs to register the worker (sw_url, scope, key)."""
	return {
		"manifest": f"/{MANIFEST_PATH}",
		"theme_color": theme_color(),
		"icon_dir": icon_dir(),
		"sw_url": f"/{SW_PATH}",
		"scope": APP_SCOPE,
		"key": "faculty",
		"app_name": app_names()[1],
	}


class FacultyPortalPWAPage(BaseRenderer):
	def can_render(self):
		return self.path in (MANIFEST_PATH, SW_PATH)

	def render(self):
		if self.path == SW_PATH:
			# no-cache: the browser revalidates the worker on every visit
			from slcm.portal_pwa import render_service_worker

			source = render_service_worker("faculty", APP_SCOPE, "/faculty-portal", icon_dir(), app_names()[1], theme_color())
			return self.build_response(source, headers={"Cache-Control": "no-cache"})
		return self.build_response(
			frappe.as_json(build_manifest(), indent=None), headers={"Cache-Control": "public, max-age=600"}
		)
