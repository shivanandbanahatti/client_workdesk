// Copyright (c) 2026, Client Workdesk contributors
// License: MIT

/** True when `frm` is a full desk Form (not Quick Entry dialog). */
function cwd_is_full_form(frm) {
	return frm && typeof frm.get_docfield === "function";
}

frappe.ui.form.on("Task", {
	onload(frm) {
		if (!cwd_is_full_form(frm)) {
			return;
		}
		if (!frm.is_new() || !frappe.route_options) {
			return;
		}
		const ro = frappe.route_options;
		if (ro.project) {
			frm.set_value("project", ro.project);
		}
		if (ro.customer) {
			frm.set_value("customer", ro.customer);
		}
		if (ro.client_application) {
			frm.set_value("client_application", ro.client_application);
		}
		frappe.route_options = null;
	},

	project(frm) {
		if (!cwd_is_full_form(frm)) {
			return;
		}
		cwd_task_sync_from_project(frm);
	},

	follow_up_required(frm) {
		cwd_task_toggle_follow_up(frm);
	},

	blocked(frm) {
		cwd_task_toggle_blocked(frm);
	},

	work_status(frm) {
		if (!cwd_is_full_form(frm)) {
			return;
		}
		if ((frm.doc.work_status || "") === "Done") {
			cwd_task_prompt_done_extras(frm);
		}
	},

	refresh(frm) {
		if (!cwd_is_full_form(frm)) {
			return;
		}
		cwd_task_toggle_follow_up(frm);
		cwd_task_toggle_blocked(frm);
		cwd_task_setup_follow_up_log(frm);
		cwd_task_add_workdesk_buttons(frm);
		cwd_task_show_follow_up_indicator(frm);
	},
});

function cwd_task_sync_from_project(frm) {
	if (!frm.doc.project) {
		frm.set_value("customer", "");
		frm.set_value("client_application", "");
		return;
	}
	frappe.db.get_value("Project", frm.doc.project, ["customer", "client_application"]).then((r) => {
		const row = r.message;
		if (!row) {
			return;
		}
		if (row.customer) {
			frm.set_value("customer", row.customer);
		}
		if (row.client_application) {
			frm.set_value("client_application", row.client_application);
		} else {
			frm.set_value("client_application", "");
		}
	});
}

function cwd_task_toggle_follow_up(frm) {
	if (!cwd_is_full_form(frm)) {
		return;
	}
	const on = !!frm.doc.follow_up_required;
	if (frm.get_docfield("follow_up_date")) {
		frm.set_df_property("follow_up_date", "hidden", !on);
		frm.set_df_property("follow_up_date", "reqd", on);
	}
}

function cwd_task_toggle_blocked(frm) {
	if (!cwd_is_full_form(frm)) {
		return;
	}
	const on = !!frm.doc.blocked;
	if (frm.get_docfield("blocked_reason")) {
		frm.set_df_property("blocked_reason", "hidden", !on);
		frm.set_df_property("blocked_reason", "reqd", on);
	}
}

function cwd_task_prompt_done_extras(frm) {
	const need_hours = frm.get_docfield("actual_hours") && !frm.doc.actual_hours;
	const need_note = frm.get_docfield("implementation_note") && !frm.doc.implementation_note;
	if (!need_hours && !need_note) {
		return;
	}
	frappe.confirm(
		__(
			"Work status is Done. Add actual hours and/or link an Implementation Note before saving?"
		),
		() => {
			if (need_hours) {
				frm.scroll_to_field("actual_hours");
			} else if (need_note) {
				frm.scroll_to_field("implementation_note");
			}
		},
		() => {}
	);
}

function cwd_task_add_workdesk_buttons(frm) {
	if (!cwd_is_full_form(frm) || typeof frm.add_custom_button !== "function") {
		return;
	}
	const grp = __("Workdesk");

	if (frappe.model.can_create("Implementation Note")) {
		frm.add_custom_button(
			__("Create Implementation Note"),
			() => {
				const opts = {};
				if (!frm.is_new()) {
					opts.related_task = frm.doc.name;
					opts.project = frm.doc.project;
				}
				frappe.route_options = opts;
				frappe.new_doc("Implementation Note");
			},
			grp
		);
	}

	if (!frm.is_new()) {
		frm.add_custom_button(__("Record Follow-up"), () => cwd_task_record_follow_up(frm), grp);
	}

	if (frappe.model.can_read("Follow-up")) {
		frm.add_custom_button(
			__("View Follow-ups"),
			() => {
				if (frm.is_new()) {
					frappe.msgprint(__("Save the Task first."));
					return;
				}
				frappe.set_route("List", "Follow-up", { task: frm.doc.name });
			},
			grp
		);
	}

	if (frappe.model.can_create("Follow-up")) {
		frm.add_custom_button(
			__("Schedule Follow-up"),
			() => {
				if (frm.is_new()) {
					frappe.msgprint(__("Save the Task first to link a Follow-up."));
					return;
				}
				frappe.route_options = {
					task: frm.doc.name,
					customer: frm.doc.customer,
					project: frm.doc.project,
					owner_user: frappe.session.user,
				};
				frappe.new_doc("Follow-up");
			},
			grp
		);
	}

	if (frappe.model.can_create("Deployment Plan")) {
		frm.add_custom_button(
			__("Create Deployment Plan"),
			() => {
				if (frm.is_new()) {
					frappe.msgprint(__("Save the Task first to link a Deployment Plan."));
					return;
				}
				frappe.route_options = {
					related_task: frm.doc.name,
					project: frm.doc.project,
					customer: frm.doc.customer,
					client_application: frm.doc.client_application,
				};
				frappe.new_doc("Deployment Plan");
			},
			grp
		);
	}

	if (frappe.model.can_create("Timesheet")) {
		frm.add_custom_button(
			__("Create Timesheet"),
			() => {
				if (frm.is_new()) {
					frappe.msgprint(__("Save the Task first to log time against it."));
					return;
				}
				cwd_open_new_timesheet_for_task(frm);
			},
			grp
		);
	}

	if (
		(frm.doc.billing_status || "") === "Ready to Invoice" &&
		frappe.model.can_create("Sales Invoice")
	) {
		frm.add_custom_button(
			__("Create Sales Invoice"),
			() => {
				if (frm.is_new()) {
					frappe.msgprint(__("Save the Task first."));
					return;
				}
				frappe.route_options = {
					customer: frm.doc.customer,
					project: frm.doc.project,
				};
				frappe.new_doc("Sales Invoice");
			},
			grp
		);
	}
}

function cwd_task_setup_follow_up_log(frm) {
	if (!cwd_is_full_form(frm) || !frm.get_docfield("task_follow_up_log")) {
		return;
	}
	frm.set_df_property("task_follow_up_log", "cannot_add_rows", true);
	frm.set_df_property("task_follow_up_log", "cannot_delete_rows", true);
}

function cwd_task_show_follow_up_indicator(frm) {
	if (frm.is_new() || !frm.get_docfield("task_follow_up_log")) {
		return;
	}
	const logs = frm.doc.task_follow_up_log || [];
	const count = logs.length;
	if (!count && !frm.doc.follow_up_required) {
		return;
	}
	let msg = count ? __("Follow-ups recorded: {0}", [count]) : "";
	if (frm.doc.follow_up_required && frm.doc.follow_up_date) {
		msg = msg
			? `${msg} · ${__("Next: {0}", [frappe.datetime.str_to_user(frm.doc.follow_up_date)])}`
			: __("Next follow-up: {0}", [frappe.datetime.str_to_user(frm.doc.follow_up_date)]);
	}
	if (msg) {
		frm.dashboard.add_indicator(msg, frm.doc.follow_up_required ? "orange" : "blue");
	}
}

function cwd_task_record_follow_up(frm) {
	if (frm.is_new()) {
		frappe.msgprint(__("Save the Task first."));
		return;
	}
	const fields = [
		{
			fieldname: "follow_up_type",
			label: __("Follow-up Type"),
			fieldtype: "Select",
			options:
				"Client Call\nClient Email\nWhatsApp\nInternal\nVendor\nInvoice\nPayment\nDocument\nApproval\nUAT\nDeployment\nOther",
			default: "Client Call",
		},
		{ fieldname: "follow_up_with", label: __("Follow-up With"), fieldtype: "Data" },
		{
			fieldname: "outcome_status",
			label: __("Outcome"),
			fieldtype: "Select",
			options:
				"Completed\nWaiting for Client\nWaiting for Internal Team\nEscalated\nNo Response\nCancelled",
			reqd: 1,
			default: "Completed",
		},
		{
			fieldname: "notes",
			label: __("What happened?"),
			fieldtype: "Small Text",
			reqd: 1,
		},
		{
			fieldname: "next_follow_up_required",
			label: __("Another follow-up required?"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "next_follow_up_date",
			label: __("Next Follow-up Date"),
			fieldtype: "Date",
			depends_on: "eval:doc.next_follow_up_required",
		},
		{
			fieldname: "create_dependent_task",
			label: __("Create dependent task"),
			fieldtype: "Check",
			default: 0,
		},
		{
			fieldname: "dependent_task_subject",
			label: __("Dependent Task Subject"),
			fieldtype: "Data",
			depends_on: "eval:doc.create_dependent_task",
		},
		{
			fieldname: "dependent_task_description",
			label: __("Dependent Task Details"),
			fieldtype: "Small Text",
			depends_on: "eval:doc.create_dependent_task",
		},
	];
	frappe.prompt(
		fields,
		(values) => {
			if (values.next_follow_up_required && !values.next_follow_up_date) {
				frappe.msgprint(__("Set the next follow-up date."));
				return;
			}
			frappe.call({
				method: "client_workdesk.utils.task_follow_up_record.record_task_follow_up",
				args: {
					task: frm.doc.name,
					outcome_status: values.outcome_status,
					notes: values.notes,
					follow_up_type: values.follow_up_type,
					follow_up_with: values.follow_up_with,
					next_follow_up_required: values.next_follow_up_required ? 1 : 0,
					next_follow_up_date: values.next_follow_up_date,
					create_dependent_task: values.create_dependent_task ? 1 : 0,
					dependent_task_subject: values.dependent_task_subject,
					dependent_task_description: values.dependent_task_description,
				},
				freeze: true,
				freeze_message: __("Recording follow-up…"),
				callback(r) {
					if (!r.message) {
						return;
					}
					const m = r.message;
					let text = __("Follow-up recorded.");
					if (m.spawned_task) {
						text += " " + __("Dependent task {0} created.", [m.spawned_task]);
					}
					if (m.follow_up_required && m.follow_up_date) {
						text +=
							" " +
							__("Next follow-up scheduled for {0}.", [
								frappe.datetime.str_to_user(m.follow_up_date),
							]);
					}
					frappe.show_alert({ message: text, indicator: "green" });
					frm.reload_doc();
				},
			});
		},
		__("Record Follow-up"),
		__("Save")
	);
}

function cwd_open_new_timesheet_for_task(frm) {
	frappe.model.with_doctype("Timesheet", () => {
		const doc = frappe.model.get_new_doc("Timesheet");
		doc.customer = frm.doc.customer;
		doc.project = frm.doc.project;
		doc.time_logs = [];
		const row = frappe.model.add_child(doc, "Timesheet Detail", "time_logs");
		row.project = frm.doc.project;
		row.task = frm.doc.name;
		frappe.set_route("Form", "Timesheet", doc.name);
	});
}
