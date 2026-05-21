// Fix Default Workspace search: v16 public workspaces use for_user NULL or "" (IN (null,…) matches neither).
frappe.ui.form.on("User", {
	setup(frm) {
		frm.set_query("default_workspace", () => ({
			query: "client_workdesk.desk.user_workspace.query_default_workspace",
			filters: {
				user: frm.doc.email || frappe.session.user,
			},
		}));
	},
});
