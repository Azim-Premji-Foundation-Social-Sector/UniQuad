"""Installable Parent Portal app (PWA), the same approach as Pathways (pathways/pwa).

Two root-level files, served by ParentPortalPWAPage (hooks.page_renderer):

	/parent-portal.webmanifest  the web app manifest, named and coloured from Parent Portal Settings
	/parent-portal-sw.js        the service worker (slcm/portal_pwa/service-worker.js, shared)

The app's scope is "/parent": that prefix covers both /parent (the parent sign-in page, where the
install popup first shows, and the app's start page) and /parent-portal/... (the portal itself),
so signing in inside the installed app never leaves the app window. A worker at the site root
may control that scope; one under /assets could not. Neither path matches the
"/parent-portal/<path:app_path>" route rule, so they reach this renderer.
"""

import re

import frappe
from frappe.utils import get_url
from frappe.website.page_renderers.base_renderer import BaseRenderer

MANIFEST_PATH = "parent-portal.webmanifest"
SW_PATH = "parent-portal-sw.js"

APP_SCOPE = "/parent"
START_URL = "/parent"
DEFAULT_NAME = "Parent Portal"
DEFAULT_COLOR = "#920C24"


def icon_dir():
	"""The App Icon set from Parent Portal Settings, or the built-in icons (slcm/portal_pwa/icons.py)."""
	from slcm.portal_pwa.icons import icon_dir as _icon_dir

	return _icon_dir("parent")


def _appearance():
	try:
		from slcm.slcm.doctype.parent_portal_settings.parent_portal_settings import get_parent_portal_settings

		s = get_parent_portal_settings()
		return s.get("portal_title"), s.get("primary_color")
	except Exception:
		# Never break the manifest over settings (e.g. during install).
		return None, None


def theme_color():
	color = _appearance()[1]
	return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else DEFAULT_COLOR


def app_names():
	"""(full name, short name). Parent Portal Settings' title is often the institution's name, so
	the app is "<title> Parent Portal", shown as "Parent Portal" under its home-screen icon."""
	title = (_appearance()[0] or "").strip()
	if not title or title.lower() == DEFAULT_NAME.lower():
		return DEFAULT_NAME, DEFAULT_NAME
	full = title if "parent" in title.lower() else f"{title} {DEFAULT_NAME}"
	return full, DEFAULT_NAME


def build_manifest():
	icons = icon_dir()
	name, short_name = app_names()
	return {
		"id": APP_SCOPE,
		"name": name,
		"short_name": short_name,
		"description": "Follow your ward's attendance, grades and fees",
		"start_url": START_URL,
		"scope": APP_SCOPE,
		"display": "standalone",
		"orientation": "any",
		"background_color": "#FFFFFF",
		"theme_color": theme_color(),
		"categories": ["education"],
		# Lets the page ask whether it is already installed
		# (navigator.getInstalledRelatedApps), so the install popup can stay away.
		"related_applications": [{"platform": "webapp", "url": get_url(f"/{MANIFEST_PATH}")}],
		"icons": [
			{"src": f"{icons}/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
			{"src": f"{icons}/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
			{"src": f"{icons}/maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
			{"src": f"{icons}/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
		],
	}


def head_tags():
	"""The <head> values both PWA pages (/parent and /parent-portal) put in their HTML."""
	return {
		"manifest": f"/{MANIFEST_PATH}",
		"theme_color": theme_color(),
		"icon_dir": icon_dir(),
		"sw_url": f"/{SW_PATH}",
		"scope": APP_SCOPE,
		"app_name": app_names()[1],
	}


class ParentPortalPWAPage(BaseRenderer):
	def can_render(self):
		return self.path in (MANIFEST_PATH, SW_PATH)

	def render(self):
		# Mimetype comes from the extension (frappe.website.utils.set_content_type):
		# application/manifest+json and text/javascript.
		if self.path == SW_PATH:
			# no-cache: the browser revalidates the worker on every visit, so a
			# deploy that changes it is picked up straight away.
			from slcm.portal_pwa import render_service_worker

			source = render_service_worker("parent", APP_SCOPE, "/parent-portal", icon_dir(), app_names()[1], theme_color())
			return self.build_response(source, headers={"Cache-Control": "no-cache"})
		return self.build_response(
			frappe.as_json(build_manifest(), indent=None), headers={"Cache-Control": "public, max-age=600"}
		)
