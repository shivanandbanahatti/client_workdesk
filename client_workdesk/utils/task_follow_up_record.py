# Copyright (c) 2026, Client Workdesk contributors
# License: MIT

"""Record follow-up attempts on Tasks (history, next schedule, dependent tasks)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import escape_html, get_datetime, now_datetime

from client_workdesk.utils.task_follow_up import (
	_task_type_to_follow_up_type,
	get_pending_follow_up_for_task,
	sync_linked_follow_up_from_task,
)

OUTCOME_TO_FOLLOW_UP_STATUS = {
	"Completed": "Done",
	"Waiting for Client": "Waiting for Client",
	"Waiting for Internal Team": "Waiting for Internal Team",
	"Escalated": "Escalated",
	"No Response": "Pending",
	"Cancelled": "Cancelled",
}


@frappe.whitelist()
def record_task_follow_up(
	task: str,
	outcome_status: str,
	notes: str | None = None,
	follow_up_type: str | None = None,
	follow_up_with: str | None = None,
	follow_up_on: str | None = None,
	next_follow_up_required: int | bool = 0,
	next_follow_up_date: str | None = None,
	create_dependent_task: int | bool = 0,
	dependent_task_subject: str | None = None,
	dependent_task_description: str | None = None,
) -> dict:
	"""Close the active Follow-up (if any), append history, schedule next, optional child Task."""
	if not frappe.has_permission("Task", "write", task):
		frappe.throw(_("Not permitted to update this Task."), frappe.PermissionError)

	if outcome_status not in OUTCOME_TO_FOLLOW_UP_STATUS:
		frappe.throw(_("Invalid outcome status: {0}").format(outcome_status))

	next_required = bool(int(next_follow_up_required or 0))
	if next_required and not next_follow_up_date:
		frappe.throw(_("Next Follow-up Date is required when another follow-up is needed."))

	doc = frappe.get_doc("Task", task)
	follow_up_on_dt = get_datetime(follow_up_on) if follow_up_on else now_datetime()
	pending_fup = get_pending_follow_up_for_task(task)
	ftype = follow_up_type or _task_type_to_follow_up_type(doc.get("task_type")) or "Client Call"

	spawned_task = None
	if bool(int(create_dependent_task or 0)):
		spawned_task = _create_dependent_task(
			doc,
			dependent_task_subject,
			dependent_task_description,
		)

	log = doc.append(
		"task_follow_up_log",
		{
			"follow_up_on": follow_up_on_dt,
			"follow_up_type": ftype,
			"follow_up_with": follow_up_with,
			"outcome_status": outcome_status,
			"notes": notes,
			"next_follow_up_required": next_required,
			"next_follow_up_date": next_follow_up_date if next_required else None,
			"follow_up_doc": pending_fup,
			"spawned_task": spawned_task,
		},
	)

	if pending_fup:
		_close_follow_up_doc(pending_fup, outcome_status, notes, follow_up_on_dt, next_follow_up_date)

	doc.last_follow_up_on = follow_up_on_dt
	if next_required:
		doc.follow_up_required = 1
		doc.follow_up_date = next_follow_up_date
	else:
		doc.follow_up_required = 0
		doc.follow_up_date = None
		doc.active_follow_up = None

	doc.flags.cwd_skip_linked_follow_up = not next_required
	doc.save(ignore_permissions=True)

	if next_required:
		sync_linked_follow_up_from_task(doc)
		doc.reload()
		doc.db_set("active_follow_up", get_pending_follow_up_for_task(task), update_modified=False)

	return {
		"task": doc.name,
		"log_row": log.name,
		"spawned_task": spawned_task,
		"active_follow_up": doc.get("active_follow_up"),
		"follow_up_required": doc.follow_up_required,
		"follow_up_date": doc.follow_up_date,
	}


def _close_follow_up_doc(
	name: str,
	outcome_status: str,
	notes: str | None,
	followed_on,
	next_follow_up_date: str | None,
) -> None:
	fup = frappe.get_doc("Follow-up", name)
	fup.status = OUTCOME_TO_FOLLOW_UP_STATUS.get(outcome_status, "Done")
	fup.last_followed_up_on = followed_on
	if notes:
		fup.notes = notes
	if next_follow_up_date and outcome_status != "Cancelled":
		fup.next_follow_up_date = None
	fup.flags.cwd_skip_chain_spawn = True
	fup.flags.ignore_permissions = True
	fup.save()


def _create_dependent_task(parent, subject: str | None, description: str | None) -> str:
	subj = (subject or _("Action from follow-up: {0}").format(parent.subject or parent.name))[:140]
	child = frappe.new_doc("Task")
	child.subject = subj
	child.description = description or ""
	child.parent_task = parent.name
	child.project = parent.project
	child.customer = parent.customer
	child.client_application = parent.get("client_application")
	child.cwd_blocks_parent = 1
	child.work_status = "To Do"
	child.task_type = parent.get("task_type") or "Client Follow-up"
	child.flags.ignore_permissions = True
	child.insert()
	return child.name


def open_blocking_child_tasks(parent_task: str) -> list[dict]:
	"""Child tasks that block marking the parent Done."""
	return frappe.get_all(
		"Task",
		filters={
			"parent_task": parent_task,
			"cwd_blocks_parent": 1,
			"status": ["not in", ["Cancelled", "Completed"]],
			"work_status": ["not in", ["Done", "Cancelled"]],
		},
		fields=["name", "subject", "work_status"],
		order_by="modified desc",
	)


def validate_parent_not_done_with_blocking_children(doc) -> None:
	if (doc.work_status or "") != "Done":
		return
	blocking = open_blocking_child_tasks(doc.name)
	if blocking:
		links = ", ".join(
			f'<a href="/app/task/{escape_html(r.name)}">{escape_html(r.subject or r.name)}</a>'
			for r in blocking[:5]
		)
		frappe.throw(
			_("Cannot mark this task Done. Complete dependent follow-up tasks first: {0}").format(links),
			title=_("Blocking Tasks Open"),
		)
