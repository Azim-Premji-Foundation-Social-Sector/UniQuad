"""/parent: the Parent Portal app's front door, and its start page once installed (PWA).

It is the unified sign-in page (www/login.py, same tabs and rules) opened on the
Parent & Guardian tab, plus the app manifest, so parents get the "Install the Parent Portal"
popup here. A signed-in parent is sent straight on to /parent-portal (login.py's landing rules).
The installed app's scope is "/parent", which covers both this page and /parent-portal.
"""

import frappe

from slcm.parent_portal.pwa import head_tags
from slcm.utils.login_page import TAB_PARENT, install_prompt_enabled
from slcm.www import login as login_page

no_cache = 1
sitemap = 0


def get_context(context):
	# The Parent & Guardian tab unless ?tab= asks for another one (read by login.get_context)
	frappe.local.flags.default_login_tab = TAB_PARENT
	login_page.get_context(context)  # raises Redirect for a signed-in user
	context.pwa = head_tags()
	# Tells the login app to offer the install popup (frontend/src/login/App.vue)
	context.config["pwa"] = {
		"key": "parent",
		"app_name": context.pwa["app_name"],
		"icon": f"{context.pwa['icon_dir']}/icon-192.png",
		"enabled": install_prompt_enabled("parent"),
	}
	return context
