# Copyright (c) 2026, Client Workdesk contributors
# License: MIT

"""Link-field query for User.default_workspace (Frappe v16 for_user NULL/empty)."""

from __future__ import annotations

import frappe


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def query_default_workspace(
	doctype,
	txt,
	searchfield,
	start,
	page_len,
	filters,
):
	user = (filters or {}).get("user") or frappe.session.user
	txt_like = f"%{txt}%"

	return frappe.db.sql(
		"""
		SELECT name, title
		FROM `tabWorkspace`
		WHERE title != 'Welcome Workspace'
			AND (
				IFNULL(for_user, '') IN ('', %(user)s)
				OR for_user = 'All'
			)
			AND (name LIKE %(txt)s OR title LIKE %(txt)s)
		ORDER BY title
		LIMIT %(page_len)s OFFSET %(start)s
		""",
		{
			"user": user,
			"txt": txt_like,
			"start": start,
			"page_len": page_len,
		},
	)
