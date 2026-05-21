// Redirect bare /desk (v16 Desktop icons) to site default workspace (Client Workdesk Settings).
(function () {
	function cwd_should_redirect() {
		if (!frappe.boot?.setup_complete || frappe.session.user === "Guest") {
			return false;
		}
		const path = (window.location.pathname || "").replace(/\/$/, "") || "/desk";
		if (path !== "/desk") {
			return false;
		}
		const sub = frappe.router.get_sub_path();
		return !sub || sub === "desktop";
	}

	function cwd_default_path() {
		return frappe.boot.cwd_default_desk_path || null;
	}

	function cwd_redirect_to_default_workspace() {
		if (!cwd_should_redirect()) {
			return;
		}
		const target = cwd_default_path();
		if (!target || window.location.pathname.replace(/\/$/, "") === target.replace(/\/$/, "")) {
			return;
		}
		frappe.route_flags.replace_route = true;
		const segment = target.replace(/^\/desk\/?/, "");
		frappe.set_route(segment);
	}

	$(document).on("app_ready", () => {
		cwd_redirect_to_default_workspace();
		frappe.router.on("change", cwd_redirect_to_default_workspace);
	});
})();
