# Copyright (c) 2026, Client Workdesk contributors
# License: MIT

"""Site-wide default desk home workspace (Client Workdesk Settings single)."""

from __future__ import annotations

import frappe
from frappe.desk.utils import slug


def get_site_default_home_workspace() -> str | None:
	"""Workspace name from Client Workdesk Settings, fallback to Projects."""
	if not frappe.db.exists("DocType", "Client Workdesk Settings"):
		return _fallback_workspace_name()

	ws_name = frappe.db.get_single_value("Client Workdesk Settings", "default_home_workspace")
	if not ws_name or not frappe.db.exists("Workspace", ws_name):
		return _fallback_workspace_name()
	return ws_name


def workspace_name_to_desk_path(ws_name: str) -> str | None:
	row = frappe.db.get_value("Workspace", ws_name, ["name", "public", "title"], as_dict=True)
	if not row:
		return None
	ws_slug = slug(row.name)
	if row.public:
		return f"/desk/{ws_slug}"
	return f"/desk/private/{slug(row.title)}"


def ensure_client_workdesk_settings() -> None:
	if not frappe.db.exists("DocType", "Client Workdesk Settings"):
		return
	doc = frappe.get_single("Client Workdesk Settings")
	if doc.get("default_home_workspace") and frappe.db.exists("Workspace", doc.default_home_workspace):
		return
	fallback = _fallback_workspace_name()
	if fallback and frappe.db.exists("Workspace", fallback):
		doc.default_home_workspace = fallback
		doc.flags.ignore_permissions = True
		doc.save()


def _fallback_workspace_name() -> str | None:
	if frappe.db.exists("Workspace", "Projects"):
		return "Projects"
	return None
