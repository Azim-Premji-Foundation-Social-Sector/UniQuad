"""Installable Student Portal (PWA) and its push service worker, the same approach as the Parent
and Faculty portals (slcm/parent_portal/pwa.py).

	/student-portal.webmanifest  the web app manifest, named and coloured from Student Portal Settings
	/student-portal-sw.js        the shared portal service worker (slcm/portal_pwa/service-worker.js)

Scope "/student" covers the student sign-in page (/student/login) and the portal (/student-portal/...).
iPhone and iPad only deliver push to an installed (Home Screen) web app, which needs this manifest.
"""

import re

import frappe
from frappe.utils import get_url
from frappe.website.page_renderers.base_renderer import BaseRenderer

MANIFEST_PATH = "student-portal.webmanifest"
SW_PATH = "student-portal-sw.js"
APP_SCOPE = "/student"
START_URL = "/student-portal"
DEFAULT_NAME = "Student Portal"
DEFAULT_COLOR = "#920C24"


def icon_dir():
	"""The App Icon set from Student Portal Settings, or the built-in icons (slcm/portal_pwa/icons.py)."""
	from slcm.portal_pwa.icons import icon_dir as _icon_dir

	return _icon_dir("student")


def _appearance():
	try:
		# The admin's own values (the manifest is publicly cached)
		s = frappe.db.get_singles_dict("Student Portal Settings")
		return s.get("portal_title"), s.get("primary_color")
	except Exception:
		return None, None


def theme_color():
	color = _appearance()[1]
	return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else DEFAULT_COLOR


def app_names():
	title = (_appearance()[0] or "").strip()
	if not title or title.lower() == DEFAULT_NAME.lower():
		return DEFAULT_NAME, DEFAULT_NAME
	full = title if "student" in title.lower() else f"{title} {DEFAULT_NAME}"
	return full, DEFAULT_NAME


def build_manifest():
	icons = icon_dir()
	name, short_name = app_names()
	return {
		"id": APP_SCOPE,
		"name": name,
		"short_name": short_name,
		"description": "Your courses, attendance, exams and fees",
		"start_url": START_URL,
		"scope": APP_SCOPE,
		"display": "standalone",
		"orientation": "any",
		"background_color": "#FFFFFF",
		"theme_color": theme_color(),
		"categories": ["education"],
		"related_applications": [{"platform": "webapp", "url": get_url(f"/{MANIFEST_PATH}")}],
		"icons": [
			{"src": f"{icons}/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
			{"src": f"{icons}/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
			{
				"src": f"{icons}/maskable-192.png",
				"sizes": "192x192",
				"type": "image/png",
				"purpose": "maskable",
			},
			{
				"src": f"{icons}/maskable-512.png",
				"sizes": "512x512",
				"type": "image/png",
				"purpose": "maskable",
			},
		],
	}


def head_tags():
	"""<head> values for the Student Portal app (www/student-portal.html) and its sign-in page (www/student/login.html)."""
	return {
		"manifest": f"/{MANIFEST_PATH}",
		"theme_color": theme_color(),
		"icon_dir": icon_dir(),
		"sw_url": f"/{SW_PATH}",
		"scope": APP_SCOPE,
		"app_name": app_names()[1],
	}


class StudentPortalPWAPage(BaseRenderer):
	def can_render(self):
		return self.path in (MANIFEST_PATH, SW_PATH)

	def render(self):
		if self.path == SW_PATH:
			from slcm.portal_pwa import render_service_worker

			source = render_service_worker(
				"student", APP_SCOPE, START_URL, icon_dir(), app_names()[1], theme_color()
			)
			return self.build_response(source, headers={"Cache-Control": "no-cache"})
		return self.build_response(
			frappe.as_json(build_manifest(), indent=None), headers={"Cache-Control": "public, max-age=600"}
		)
