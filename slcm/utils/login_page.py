"""The unified sign-in page at /login (slcm/www/login.py + frontend/src/login).

One page for everyone except admission / PACE applicants (they keep their own
login pages). Three tabs:

  staff            office users -> the desk (/desk). Username + password and the
                   stock Frappe options in System Settings (email link) plus
                   Google when a Google Social Login Key is enabled.
  faculty-student  Google SSO and/or username + password. Each group is switched
                   on/off by "Enable Google Login" and "Enable Username/Password
                   Login" in Faculty / Student Portal Settings.
  parent           username + password, plus Google when Parent Portal
                   Settings allows it.

Rules enforced on the server (the page only mirrors them). Tests:
slcm/tests/test_login_page.py.

  * `enforce_password_login_policy` (on_login hook): faculty and students may
    sign in with a password only when "Enable Username/Password Login" is
    enabled in their Portal Settings (staff are exempt). On /login, accounts
    with no staff/faculty/student/parent record are refused, and an account
    signing in on a tab that isn't its own is refused and the page moves to
    its own tab. The applicant login pages are exempt from this rule
    (applicants who became students).
  * `enforce_google_login` (on_session_creation hook): Google sign-ins are
    checked against the portal settings (switched on, allowed domain) and
    linked to their Faculty / Student Master record. /login then checks the
    tab (`check_google_sign_in_tab`) and signs a wrong-tab sign-in out.

After signing in the browser comes back to /login?tab=..., and
`get_landing_page` sends the user to their own portal.
"""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from slcm.security.access import safe_redirect_path
from slcm.utils.portal_access import PORTALS, has_portal_access

TAB_STAFF = "staff"
TAB_FACULTY_STUDENT = "faculty-student"
TAB_PARENT = "parent"
TABS = (TAB_STAFF, TAB_FACULTY_STUDENT, TAB_PARENT)

# /login?switch-account=1 signs the current user out and shows the sign-in form.
SWITCH_ACCOUNT_PARAM = "switch-account"

STAFF_HOME = "/desk"
# Staff whose only work is CLAT open the CLAT office app (slcm/www/clat_office.py) instead of the desk.
CLAT_OFFICE_HOME = "/clat-office"
# Roles Frappe or SLCM add by themselves, not a sign of other desk work: every System User has Desk
# User; a CLAT Admin is made a Helpdesk agent for CLAT tickets (Agent, slcm.admission.clat.helpdesk);
# HD Customer comes with Helpdesk.
IMPLICIT_STAFF_ROLES = {"Desk User", "Agent", "HD Customer"}
PORTAL_HOMES = {
	"faculty": "/faculty-portal",
	"student": "/student-portal",
	"parent": "/parent-portal",
}

# The account kinds each tab is for. Signing in on a tab the account has no
# kind for is refused, and the page moves to the account's own tab.
TAB_KINDS = {
	TAB_STAFF: ("staff",),
	TAB_FACULTY_STUDENT: ("faculty", "student"),
	TAB_PARENT: ("parent",),
}

# Applicant login pages: password sign-in stays allowed there for applicants who
# have since become students (offer letter, fees, status).
ADMISSION_LOGIN_PATHS = (
	"/nlsatadmissions/login",
	"/nlsat-international/login",
	"/paceadmissions/login",
	"/pace/login",
)

# The /login page sends this with a password sign-in: the tab it was made on.
TAB_FIELD = "slcm_tab"
# Set for a new Google session; /login checks its tab once, then clears it.
GOOGLE_TAB_CHECK_KEY = "slcm_google_tab_check:"

# Which account kind wins when a user has several, per tab they signed in from.
LANDING_ORDER = {
	TAB_STAFF: ("staff", "faculty", "student", "parent"),
	TAB_FACULTY_STUDENT: ("faculty", "student", "staff", "parent"),
	TAB_PARENT: ("parent", "staff", "faculty", "student"),
}

# Only these roles identify pure portal accounts; any other assigned role requires Staff login.
PORTAL_ROLE_MAP = {
	"faculty": "slcm_Faculty",
	"student": "slcm_Student",
	"parent": "slcm_parent",
}

SETTINGS = {
	"faculty": "Faculty Portal Settings",
	"student": "Student Portal Settings",
	"parent": "Parent Portal Settings",
}

DEFAULT_TITLE = "National Law School of India University"
DEFAULT_PRIMARY = "#920c24"


class LoginNotAllowed(frappe.AuthenticationError):
	"""Credentials were right, but this account may not sign in this way."""


# --------------------------------------------------------------------------- #
# Messages shown on the page (keyed by code so a URL can't inject text)
# --------------------------------------------------------------------------- #


def get_error_message(code: str) -> str:
	if not code:
		return ""
	if code == "wrong_tab_" + TAB_STAFF:
		return _("This account belongs to the Staff portal, not Faculty & Student. We've switched you to the Staff tab—please sign in here.")
	if code == "wrong_tab_" + TAB_FACULTY_STUDENT:
		return _(
			"This is a faculty or student account, so it cannot sign in under Staff. We've switched you to the Faculty & Student tab—please sign in here."
		)
	if code == "wrong_tab_" + TAB_PARENT:
		return _("This is a parent account, so please sign in on the Parent & Guardian tab. We've switched it for you.")
	if code == "extra_roles":
		return _(
			"Only accounts with a single Faculty or Student role can sign in on the Faculty & Student tab. "
			"We've switched you to the Staff tab—please sign in here with your staff account, or contact the administration office for help."
		)
	if code == "extra_roles_on_staff":
		return _(
			"Only staff accounts can sign in on the Staff tab. Please contact the administration office to check your account access."
		)
	group, _sep, reason = code.partition("_")
	label = {"faculty": _("Faculty"), "student": _("Student"), "parent": _("Parent")}.get(group)

	if reason == "disabled" and label:
		return _("{0} sign-in is currently turned off. Please contact the administration office if you need access.").format(label)
	if reason == "domain" and label:
		return _("Please sign in with your institutional Google account. Personal or other Google accounts cannot be used here.")
	if code == "no_account":
		return _(
			"We couldn't find a staff or portal account for these details. If you applied for admission, "
			"please sign in on the admission portal instead, or contact the administration office."
		)
	if code == "use_google":
		return _("Faculty and students must sign in with their institutional Google account on the Faculty & Student tab.")
	if code == "faculty_use_google":
		return _("Faculty accounts must sign in with their institutional Google account on the Faculty & Student tab.")
	if code == "student_use_google":
		return _("Student accounts must sign in with their institutional Google account on the Faculty & Student tab.")
	if code == "faculty_use_password":
		return _("Google sign-in is turned off for faculty. Please sign in using your email or username and password.")
	if code == "student_use_password":
		return _("Google sign-in is turned off for students. Please sign in using your email or username and password.")
	return _("Sign-in didn't complete. Please try again.")


# --------------------------------------------------------------------------- #
# Who is this user?
# --------------------------------------------------------------------------- #


def _explicit_roles(user: str) -> set[str]:
	"""Roles explicitly assigned to `user` (excluding Frappe's implicit All / Guest)."""
	return set(frappe.get_roles(user)) - {"All", "Guest"}


def get_account_kinds(user: str) -> dict:
	"""Strict classification of a user for /login tab validation and portal routing.

	- System Users (and Administrator) -> staff only (Staff tab).
	- Non-System Users with ONLY slcm_Faculty (or Faculty record) -> faculty only.
	- Non-System Users with ONLY slcm_Student (or Student record) -> student only.
	- Non-System Users with ONLY slcm_parent (or Parent wards) -> parent only.
	- Non-System Users mixing portal roles or holding extra roles -> extra_roles (must use Staff).
	"""
	from slcm.slcm.utils.parent_portal import get_parent_wards

	if is_staff(user):
		return {"staff": True, "faculty": False, "student": False, "parent": False, "extra_roles": False}

	roles = _explicit_roles(user)
	has_faculty = ("slcm_Faculty" in roles) or bool(get_faculty_for(user))
	has_student = ("slcm_Student" in roles) or bool(get_student_for(user))
	has_parent = ("slcm_parent" in roles) or bool(get_parent_wards(user))

	matched = [
		group
		for group, present in (("faculty", has_faculty), ("student", has_student), ("parent", has_parent))
		if present
	]
	if len(matched) == 1:
		group = matched[0]
		allowed_role = PORTAL_ROLE_MAP[group]
		if roles <= {allowed_role}:
			return {
				"staff": False,
				"faculty": group == "faculty",
				"student": group == "student",
				"parent": group == "parent",
				"extra_roles": False,
			}

	return {
		"staff": False,
		"faculty": False,
		"student": False,
		"parent": False,
		"extra_roles": bool(matched),
	}


def is_staff(user: str) -> bool:
	"""Office staff: strictly System Users (plus Administrator)."""
	if user == "Administrator":
		return True
	return frappe.db.get_value("User", user, "user_type") == "System User"


def get_faculty_for(user: str):
	for field in ("user_id", "official_email_id", "email"):
		name = frappe.db.get_value("Faculty", {field: user}, "name")
		if name:
			return name
	return None


def get_student_for(user: str):
	return frappe.db.get_value("Student Master", {"official_email_id": user}, "name") or frappe.db.get_value(
		"Student Master", {"user": user}, "name"
	)


def google_enabled(group: str) -> bool:
	return bool(frappe.db.get_single_value(SETTINGS[group], "enable_google_login"))


def password_login_enabled(group: str) -> bool:
	if group not in ("faculty", "student"):
		return True
	return bool(frappe.db.get_single_value(SETTINGS[group], "enable_password_login"))


def _allowed_domain(group: str) -> str:
	return (frappe.db.get_single_value(SETTINGS[group], "google_login_allowed_domain") or "").strip().lstrip("@").lower()


def install_prompt_enabled(group: str) -> bool:
	"""Whether the Portal Settings DocType for `group` allows the Install App popup."""
	doctype = SETTINGS.get(group)
	if not doctype:
		return True
	saved = frappe.db.get_singles_dict(doctype)
	if "show_install_app" in saved:
		return bool(int(saved["show_install_app"] or 0))
	return True


# --------------------------------------------------------------------------- #
# Where to go after signing in
# --------------------------------------------------------------------------- #


def home_tab_for(kinds: dict) -> str | None:
	"""The tab an account belongs on. Faculty/student first: they have the strictest rules."""
	for tab in (TAB_FACULTY_STUDENT, TAB_STAFF, TAB_PARENT):
		if any(kinds[k] for k in TAB_KINDS[tab]):
			return tab
	return None


def check_tab(kinds: dict, tab: str) -> tuple[str, str] | None:
	"""(error code, tab to show) when this account may not sign in on `tab`, else None."""
	if kinds.get("extra_roles"):
		code = "extra_roles_on_staff" if tab == TAB_STAFF else "extra_roles"
		return code, TAB_STAFF
	if kinds.get("staff"):
		return None if tab == TAB_STAFF else ("wrong_tab_" + TAB_STAFF, TAB_STAFF)
	if not any(kinds.get(k) for k in ("staff", "faculty", "student", "parent")):
		return "no_account", tab
	if any(kinds.get(k) for k in TAB_KINDS.get(tab, ())):
		return None
	right = home_tab_for(kinds) or tab
	return "wrong_tab_" + right, right


def get_landing_page(user: str, tab: str, redirect_to: str = "") -> str | None:
	"""The page to open for a signed-in user, or None when the account has no access."""
	kinds = get_account_kinds(user)
	if kinds.get("extra_roles"):
		return None
	if kinds.get("staff"):
		kind = "staff"
	else:
		kind = next((k for k in LANDING_ORDER.get(tab, LANDING_ORDER[TAB_STAFF]) if kinds.get(k)), None)
	if not kind:
		return None

	home = staff_home(user) if kind == "staff" else PORTAL_HOMES[kind]
	redirect_to = safe_redirect_path(redirect_to, "")
	if redirect_to and not redirect_to.startswith("/login"):
		if kind == "staff":
			# A portal link (e.g. the Parent sign-in's redirect-to=/parent-portal/) is followed only
			# when this account may open that portal; otherwise the portal guard would refuse it.
			portal = _portal_of(redirect_to)
			if portal and not has_portal_access(portal, user):
				return home
			return redirect_to
		# Portal users may only be sent somewhere inside their own portal.
		if redirect_to == home or redirect_to.startswith(home + "/") or redirect_to.startswith(home + "?"):
			return redirect_to
	return home


def staff_home(user: str) -> str:
	"""Where a staff member lands with no redirect-to: the CLAT office app when every role they hold is
	a CLAT office role and they may read CLAT candidates; the desk for everyone else (Administrator,
	Admission Admin, AAD, slcm_FINO Officer, anyone mixing a CLAT role with other desk work, …).

	CLAT office roles: CLAT Admin, CLAT Document Verifier and CLAT Correction Reviewer, plus any role
	whose Role → Home Page is /clat-office (CLAT Finance ships with it; a new CLAT role only needs it)."""
	# Role names on purpose: the CLAT office roles are the CLAT process roles (clat/permissions.py),
	# and this only picks the first page; what the user may see stays with the DocPerms.
	from slcm.admission.clat.permissions import CLAT_ADMIN_ROLE, CORRECTION_REVIEWER_ROLE, VERIFIER_ROLE

	if user == "Administrator":
		return STAFF_HOME
	roles = _explicit_roles(user) - IMPLICIT_STAFF_ROLES
	if not roles:
		return STAFF_HOME
	office_roles = {CLAT_ADMIN_ROLE, VERIFIER_ROLE, CORRECTION_REVIEWER_ROLE} | _roles_with_home(
		roles - {CLAT_ADMIN_ROLE, VERIFIER_ROLE, CORRECTION_REVIEWER_ROLE}, CLAT_OFFICE_HOME
	)
	if roles <= office_roles and frappe.has_permission("CLAT Admission Candidate", "read", user=user):
		return CLAT_OFFICE_HOME
	return STAFF_HOME


def _roles_with_home(roles: set[str], home: str) -> set[str]:
	"""Those of `roles` whose Role → Home Page is `home` ("clat-office", "/clat-office/" count too)."""
	if not roles:
		return set()
	rows = frappe.get_all("Role", filters={"name": ("in", sorted(roles))}, fields=["name", "home_page"])
	return {r.name for r in rows if _norm_route(r.home_page) == _norm_route(home)}


def _norm_route(route: str | None) -> str:
	route = (route or "").strip().split("?", 1)[0].split("#", 1)[0].strip("/")
	return "/" + route if route else ""


def _portal_of(path: str) -> str | None:
	"""The portal ("student" / "faculty" / "parent") a path opens, or None. /parent-portal-sw.js and
	the like are not portal pages."""
	path = path.split("?", 1)[0].split("#", 1)[0]
	return next(
		(p["key"] for p in PORTALS if path == p["route"] or path.startswith(p["route"] + "/")),
		None,
	)


def tab_for_redirect(redirect_to: str) -> str | None:
	"""Guess the tab from where the user was going (e.g. /parent-portal -> parent)."""
	if not redirect_to:
		return None
	if redirect_to.startswith(("/faculty-portal", "/student-portal")):
		return TAB_FACULTY_STUDENT
	if redirect_to.startswith("/parent-portal"):
		return TAB_PARENT
	if redirect_to.startswith(("/desk", "/app")):
		return TAB_STAFF
	return None


# --------------------------------------------------------------------------- #
# What the page shows
# --------------------------------------------------------------------------- #


def get_page_config(tab: str, redirect_to: str, error_code: str) -> dict:
	"""Branding and the sign-in options of each tab, from the portal settings."""
	student = frappe.get_cached_doc("Student Portal Settings")
	password = not frappe.get_system_settings("disable_user_pass_login")
	google_ready = _google_provider_ready()
	faculty_on, student_on = google_enabled("faculty"), google_enabled("student")
	faculty_pw = password and password_login_enabled("faculty")
	student_pw = password and password_login_enabled("student")

	return {
		"brand": {
			"title": student.get("portal_title") or DEFAULT_TITLE,
			"subtitle": student.get("portal_subtitle") or "",
			"logo": student.get("portal_favicon") or frappe.db.get_single_value("Website Settings", "app_logo") or "",
			"background": student.get("login_page_background_image") or "",
			"primary": student.get("primary_color") or DEFAULT_PRIMARY,
			"font": student.get("font_family") or "Merriweather",
		},
		"tabs": {
			TAB_STAFF: {
				"password": password,
				"google": google_ready,
			},
			TAB_FACULTY_STUDENT: {
				"faculty": faculty_on,
				"student": student_on,
				"faculty_google": google_ready and faculty_on,
				"student_google": google_ready and student_on,
				"faculty_password": faculty_pw,
				"student_password": student_pw,
				"password": faculty_pw or student_pw,
				"google": google_ready and (faculty_on or student_on),
				"domains": sorted(
					{
						d
						for enabled, d in (
							(faculty_on, _allowed_domain("faculty")),
							(student_on, _allowed_domain("student")),
						)
						if enabled and d
					}
				),
			},
			TAB_PARENT: {
				"password": password,
				"google": google_ready and google_enabled("parent"),
			},
		},
		"tab": tab,
		"redirect_to": redirect_to,
		"error_code": error_code,
		"error": get_error_message(error_code),
	}


def _google_provider_ready() -> bool:
	return bool(
		frappe.db.exists("Social Login Key", {"social_login_provider": "Google", "enable_social_login": 1})
	)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60)
def get_google_login_url(tab: str, redirect_to: str = "") -> str:
	"""Google authorize URL that returns to /login on the same tab.

	Made on click (not when the page renders): each URL holds a single-use
	state that Frappe keeps for 10 minutes.
	"""
	from frappe.utils.oauth import get_oauth2_authorize_url

	if tab not in TABS:
		tab = TAB_STAFF
	config = get_page_config(tab, "", "")["tabs"][tab]
	if not config.get("google"):
		frappe.throw(
			_("Google sign-in isn't available right now. Refresh the page and try again, or contact the IT office."),
			LoginNotAllowed,
		)

	callback = f"/login?tab={tab}"
	redirect_to = safe_redirect_path(redirect_to, "")
	if redirect_to:
		callback += "&redirect-to=" + quote(redirect_to, safe="")
	return get_oauth2_authorize_url("google", callback)


# --------------------------------------------------------------------------- #
# Hooks
# --------------------------------------------------------------------------- #


def _is_google_request() -> bool:
	path = getattr(getattr(frappe.local, "request", None), "path", "") or ""
	return "oauth2_logins.login_via_google" in path


def _is_impersonation() -> bool:
	path = getattr(getattr(frappe.local, "request", None), "path", "") or ""
	return path.endswith(".impersonate") or (frappe.form_dict.get("cmd") or "").endswith(".impersonate")


def _from_admission_login() -> bool:
	"""The sign-in was sent from an applicant login page (NLSAT / PACE)."""
	from urllib.parse import urlparse

	request = getattr(frappe.local, "request", None)
	referrer = request.headers.get("Referer", "") if request else ""
	path = urlparse(referrer).path.rstrip("/")
	return path in ADMISSION_LOGIN_PATHS


def _refuse(code: str, tab: str | None = None):
	"""Refuse a password sign-in. The reply carries the code and the tab the
	/login page should switch to (it reads `login_code` / `login_tab`)."""
	frappe.local.response["login_code"] = code
	if tab:
		frappe.local.response["login_tab"] = tab
	frappe.throw(get_error_message(code), LoginNotAllowed, title=_("Sign-in not allowed"))


def enforce_password_login_policy(login_manager=None):
	"""on_login: password (and every other non-Google) sign-in rules.

	Runs after the password check, so it never tells a stranger what kind of
	account an email belongs to.

	From the /login page (it sends the tab as `slcm_tab`):
	  1. No staff, faculty, student or parent record: refused (applicants too).
	  2. Faculty and students (not also staff) must use Google: refused, and
	     the page moves to the Faculty & Student tab.
	  3. The account doesn't belong on this tab: refused, and the page moves to
	     the account's own tab.
	From anywhere else, only rule 2 applies, and not on the applicant login
	pages: applicants who became students still sign in there with a password.
	"""
	user = getattr(login_manager, "user", None)
	if not user or user == "Guest" or _is_google_request() or _is_impersonation():
		return

	tab = frappe.form_dict.get(TAB_FIELD)
	if tab not in TABS:
		tab = None
	if user == "Administrator":
		if tab and tab != TAB_STAFF:
			_refuse("wrong_tab_" + TAB_STAFF, TAB_STAFF)
		return
	if not tab and _from_admission_login():
		return

	kinds = get_account_kinds(user)
	if tab and kinds.get("extra_roles"):
		code = "extra_roles_on_staff" if tab == TAB_STAFF else "extra_roles"
		_refuse(code, TAB_STAFF)
	if tab and not any(kinds.get(k) for k in ("staff", "faculty", "student", "parent")):
		_refuse("no_account", tab)

	if not kinds["staff"]:
		fs_groups = [group for group in ("faculty", "student") if kinds[group]]
		if fs_groups and not any(password_login_enabled(group) for group in fs_groups):
			primary = fs_groups[0]
			if not google_enabled(primary):
				_refuse(f"{primary}_disabled", TAB_FACULTY_STUDENT)
			other = "student" if primary == "faculty" else "faculty"
			code = f"{primary}_use_google" if password_login_enabled(other) else "use_google"
			_refuse(code, TAB_FACULTY_STUDENT)

	if tab:
		problem = check_tab(kinds, tab)
		if problem:
			_refuse(*problem)

	if tab == TAB_FACULTY_STUDENT:
		for group, getter in (("faculty", get_faculty_for), ("student", get_student_for)):
			if kinds[group] and password_login_enabled(group):
				record = getter(user)
				if record:
					_link_account(user, group, record)
				break


def check_google_sign_in_tab(user: str, tab: str) -> tuple[str, str] | None:
	"""For /login: right after a Google sign-in, whether it was made on the right tab.

	Returns (error code, tab to show), or None when it's fine or the session
	isn't a fresh Google sign-in. Checked once per session.
	"""
	sid = frappe.session.get("sid")
	key = GOOGLE_TAB_CHECK_KEY + str(sid)
	if not sid or not frappe.cache.get_value(key):
		return None
	frappe.cache.delete_value(key)
	return check_tab(get_account_kinds(user), tab if tab in TABS else TAB_STAFF)


def enforce_google_login(login_manager=None):
	"""on_session_creation: check Google sign-ins against strict portal & role rules.

	System Users pass here so `check_google_sign_in_tab` can confirm they came
	from the Staff tab (and kick them back to Staff if they came from
	Faculty & Student or Parent). Non-System Users must belong exclusively to
	one portal group (Faculty, Student, or Parent) and pass its portal settings.
	"""
	from slcm.slcm.utils.parent_portal import get_parent_wards

	user = getattr(login_manager, "user", None) or frappe.session.user
	if not user or user == "Guest" or not _is_google_request():
		return

	# The tab isn't known here (Frappe has already used up the OAuth state);
	# /login checks it when the browser comes back (check_google_sign_in_tab).
	sid = frappe.local.session.get("sid")
	if sid:
		frappe.cache.set_value(GOOGLE_TAB_CHECK_KEY + sid, 1, expires_in_sec=600)

	if is_staff(user):
		return

	roles = _explicit_roles(user)
	faculty_record = get_faculty_for(user)
	student_record = get_student_for(user)
	parent_wards = bool(get_parent_wards(user))

	checks = (
		("faculty", faculty_record or ("slcm_Faculty" in roles), faculty_record),
		("student", student_record or ("slcm_Student" in roles), student_record),
		("parent", parent_wards or ("slcm_parent" in roles), None),
	)
	matched = [(group, record) for group, present, record in checks if present]
	if len(matched) > 1:
		_reject(login_manager, "extra_roles", TAB_STAFF)

	if matched:
		group, record = matched[0]
		if roles - {PORTAL_ROLE_MAP[group]}:
			_reject(login_manager, "extra_roles", TAB_STAFF)

		problem = None
		if not google_enabled(group):
			if (
				group in ("faculty", "student")
				and password_login_enabled(group)
				and not frappe.get_system_settings("disable_user_pass_login")
			):
				problem = f"{group}_use_password"
			else:
				problem = f"{group}_disabled"
		else:
			domain = _allowed_domain(group)
			if domain and user.split("@")[-1].lower() != domain:
				problem = f"{group}_domain"
		if problem:
			_reject(login_manager, problem, TAB_PARENT if group == "parent" else TAB_FACULTY_STUDENT)
		_link_account(user, group, record)
		return

	_reject(login_manager, "no_account", TAB_STAFF)


def _link_account(user, group, record):
	"""Point the record at this user and ensure it holds only its portal role."""
	if isinstance(record, str):
		if group == "faculty" and frappe.db.get_value("Faculty", record, "user_id") != user:
			frappe.db.set_value("Faculty", record, "user_id", user)
		if group == "student" and frappe.db.get_value("Student Master", record, "user") != user:
			# NLSIU issues the institutional email after admission; Student Master.user
			# still holds the application email until the first Google sign-in.
			frappe.db.set_value("Student Master", record, "user", user)

	role = PORTAL_ROLE_MAP[group]
	if not frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": role}):
		user_doc = frappe.get_doc("User", user)
		user_doc.append("roles", {"role": role})
		user_doc.save(ignore_permissions=True)


def _reject(login_manager, code, tab):
	"""End the just-created Google session and go back to /login with a message.

	AuthRedirect (a werkzeug HTTPException), not frappe.Redirect: nothing in
	Frappe's login internals catches frappe.Redirect.
	"""
	from slcm.utils.auth_routing import AuthRedirect

	user = getattr(login_manager, "user", None) or frappe.session.user
	frappe.local.login_manager.logout()
	frappe.set_user("Guest")
	frappe.db.commit()
	frappe.log_error(f"Rejected Google sign-in for {user}: {code}", "Google login rejected")
	raise AuthRedirect(f"/login?tab={tab}&error={quote(code)}")


# --------------------------------------------------------------------------- #
# "Not Permitted" page
# --------------------------------------------------------------------------- #


def switch_account_on_not_permitted(context):
	"""update_website_context hook: make the Not Permitted page's Login button sign out first.

	Frappe's Not Permitted page (e.g. a portal user opening /desk) links its
	button to /login, but /login sends a signed-in user straight back to their
	landing page, so the sign-in form never shows. Point the button at
	/login?switch-account=1 instead, which signs out and then shows the form.
	"""
	if frappe.session.user == "Guest":
		return

	response_context = getattr(frappe.local, "response", {}).get("context")
	if not response_context:
		return

	action = response_context.get("primary_action") or ""
	if response_context.get("primary_label") != _("Login") or not action.startswith("/login"):
		return
	if f"{SWITCH_ACCOUNT_PARAM}=" in action:
		return

	separator = "&" if "?" in action else "?"
	response_context["primary_action"] = f"{action}{separator}{SWITCH_ACCOUNT_PARAM}=1"
