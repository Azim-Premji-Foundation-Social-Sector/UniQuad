"""The portals' shared service worker (service-worker.js beside this file).

Each portal serves it from the site root with its own values filled in, so one worker per portal
controls that portal's scope and receives that portal's push notifications:

	/parent-portal-sw.js   scope /parent   (slcm/parent_portal/pwa.py)
	/faculty-portal-sw.js  scope /faculty  (slcm/faculty_portal/pwa.py)
	/student-portal-sw.js  scope /student  (slcm/portal_pwa/student.py)
"""

import json
import re
from pathlib import Path

SW_TEMPLATE = Path(__file__).with_name("service-worker.js")


def render_service_worker(
	key: str, app_path: str, portal_path: str, icon_dir: str, app_name: str, theme: str
) -> str:
	theme = theme if re.fullmatch(r"#[0-9a-fA-F]{6}", theme or "") else "#920C24"
	values = {
		"__SLCM_KEY__": key,
		"__SLCM_APP_PATH__": app_path,
		"__SLCM_PORTAL_PATH__": portal_path,
		"__SLCM_ICON_DIR__": icon_dir,
		"__SLCM_APP_NAME__": app_name,
		"__SLCM_THEME__": theme,
	}
	source = SW_TEMPLATE.read_text()
	for token, value in values.items():
		# json.dumps()[1:-1]: a safe JS string body (quotes, backslashes, </script>)
		source = source.replace(
			token,
			json.dumps(str(value))[1:-1]
			.replace("<", "\\u003c")
			.replace("`", "\\u0060")
			.replace("$", "\\u0024")
			.replace("'", "\\u0027"),
		)
	return source
