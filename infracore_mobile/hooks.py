app_name = "infracore_mobile"
app_title = "Infracore Mobile"
app_publisher = "Sanvidhi"
app_description = "Backend for the Infracore site mobile app: daily site work updates and expense claims"
app_email = ""
app_license = "mit"

required_apps = ["frappe/erpnext", "frappe/hrms"]

after_install = "infracore_mobile.install.after_install"
after_migrate = "infracore_mobile.install.after_migrate"
