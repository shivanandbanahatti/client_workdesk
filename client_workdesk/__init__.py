__version__ = "0.0.1"


def _patch_login_redirect():
	from client_workdesk.desk.login_home import patch_login_home_page

	patch_login_home_page()


_patch_login_redirect()
