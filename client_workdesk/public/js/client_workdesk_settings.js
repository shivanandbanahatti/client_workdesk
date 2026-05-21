frappe.ui.form.on("Client Workdesk Settings", {
	setup(frm) {
		frm.set_query("default_home_workspace", () => ({
			query: "client_workdesk.desk.user_workspace.query_default_workspace",
			filters: {
				user: frappe.session.user,
			},
		}));
	},
});
