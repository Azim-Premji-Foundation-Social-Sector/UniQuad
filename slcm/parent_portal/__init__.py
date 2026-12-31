"""Parent Portal (/parent-portal): data builders for the Vue app in frontend/src/parent_portal.

The whitelisted API is slcm.api.parent_portal; these modules only build the data for one ward.
Every builder starts with get_parent_context(), which allows only the signed-in parent's own
wards (or any student in an admin preview), so a ward id from the browser is never trusted.
"""
