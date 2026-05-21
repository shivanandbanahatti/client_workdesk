# Copyright (c) 2026, Client Workdesk contributors
# License: MIT

"""Send login and bare /desk visits to the site default workspace (v16 desktop bypass)."""

from __future__ import annotations

import frappe

from client_workdesk.setup.default_home_workspace import (
	get_site_default_home_workspace,
	workspace_name_to_desk_path,
)


def get_default_workspace_path(user: str | None = None) -> str | None:
	"""Desk URL from Client Workdesk Settings (same for all users)."""
	_ = user  # site-wide; kept for callers that pass user
	ws_name = get_site_default_home_workspace()
	if not ws_name:
		return None
	return workspace_name_to_desk_path(ws_name)


def patch_login_home_page() -> None:
	"""Override LoginManager.set_user_info so home_page is the default workspace."""
	from frappe.auth import LoginManager

	if getattr(LoginManager.set_user_info, "_cwd_patched", False):
		return

	_original = LoginManager.set_user_info

	def set_user_info(self, resume=False):
		_original(self, resume=resume)
		if resume or self.info.user_type != "System User":
			return
		path = get_default_workspace_path(self.user)
		if path:
			frappe.local.response["home_page"] = path

	set_user_info._cwd_patched = True
	LoginManager.set_user_info = set_user_info


def boot_session(bootinfo) -> None:
	bootinfo.cwd_default_desk_path = get_default_workspace_path()
	bootinfo.cwd_default_home_workspace = get_site_default_home_workspace()
