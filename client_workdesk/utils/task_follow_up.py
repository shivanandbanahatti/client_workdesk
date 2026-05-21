# Copyright (c) 2026, Client Workdesk contributors
# License: MIT

"""Create/update Follow-up documents linked from Tasks (task field)."""

from __future__ import annotations

import frappe
from frappe import _

from client_workdesk.utils.workdesk_notify import parse_assign_json

PENDING_FOLLOW_UP_STATUSES = (
	"Pending",
	"Waiting for Client",
	"Waiting for Internal Team",
	"Escalated",
)


def get_pending_follow_up_for_task(task: str) -> str | None:
	return frappe.db.get_value(
		"Follow-up",
		{"task": task, "status": ["in", PENDING_FOLLOW_UP_STATUSES]},
		"name",
		order_by="due_date asc",
	)


def sync_linked_follow_up_from_task(doc) -> None:
	"""Maintain one pending Follow-up per Task when follow_up_required and follow_up_date are set."""
	if getattr(doc.flags, "cwd_skip_linked_follow_up", False):
		return
	if not doc.get("follow_up_required") or not doc.get("follow_up_date"):
		_cancel_pending_follow_ups_for_task(doc.name)
		_clear_active_follow_up_link(doc)
		return

	subject = (doc.subject or _("Follow-up"))[:140]
	ftype = _task_type_to_follow_up_type(doc.get("task_type"))
	existing = get_pending_follow_up_for_task(doc.name)
	owner = _default_follow_up_owner(doc)

	if existing:
		fup = frappe.get_doc("Follow-up", existing)
		fup.subject = subject
		fup.customer = doc.customer
		fup.project = doc.project
		fup.task = doc.name
		fup.due_date = doc.follow_up_date
		fup.due_time = doc.due_time
		if ftype:
			fup.follow_up_type = ftype
		if owner and not fup.owner_user:
			fup.owner_user = owner
		fup.flags.ignore_permissions = True
		fup.save()
		_set_active_follow_up_link(doc, existing)
		return

	fup = frappe.new_doc("Follow-up")
	fup.subject = subject
	fup.customer = doc.customer
	fup.project = doc.project
	fup.task = doc.name
	fup.due_date = doc.follow_up_date
	fup.due_time = doc.due_time
	fup.status = "Pending"
	fup.follow_up_type = ftype or "Client Call"
	fup.owner_user = owner
	fup.flags.ignore_permissions = True
	fup.insert()
	_set_active_follow_up_link(doc, fup.name)


def _set_active_follow_up_link(doc, follow_up_name: str) -> None:
	if frappe.db.has_column("Task", "active_follow_up") and doc.name:
		frappe.db.set_value("Task", doc.name, "active_follow_up", follow_up_name, update_modified=False)


def _clear_active_follow_up_link(doc) -> None:
	if frappe.db.has_column("Task", "active_follow_up") and doc.name:
		frappe.db.set_value("Task", doc.name, "active_follow_up", None, update_modified=False)


def _cancel_pending_follow_ups_for_task(task: str) -> None:
	for name in frappe.get_all(
		"Follow-up",
		filters={"task": task, "status": ["in", PENDING_FOLLOW_UP_STATUSES]},
		pluck="name",
	):
		frappe.db.set_value("Follow-up", name, "status", "Cancelled", update_modified=False)


def _default_follow_up_owner(doc) -> str | None:
	u = frappe.session.user
	if u and u not in ("Guest", "Administrator"):
		return u
	assignees = parse_assign_json(doc._assign)
	return assignees[0] if assignees else None


def _task_type_to_follow_up_type(task_type: str | None) -> str | None:
	if not task_type:
		return None
	mapping = {
		"Client Follow-up": "Client Call",
		"Invoice Follow-up": "Invoice",
		"Payment Follow-up": "Payment",
		"Document Sharing": "Document",
		"Internal Review": "Internal",
		"Deployment": "Deployment",
		"UAT": "UAT",
		"Meeting": "Client Call",
		"Research": "Internal",
		"Support": "Other",
	}
	return mapping.get(task_type)
