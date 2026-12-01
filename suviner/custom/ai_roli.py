# Copyright (c) 2026, Sardorbek Qamchibekov and contributors
# For license information, please see license.txt
"""User.ai_roli — Suviner AI chat foydalanuvchiga qaysi Nazorat Roli doirasida javob berishi.
create_custom_fields idempotent."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

CUSTOM_FIELDS = {
	"User": [
		{
			"fieldname": "ai_roli",
			"fieldtype": "Link",
			"options": "Nazorat Roli",
			"label": "AI roli",
			"insert_after": "role_profile_name",
			"in_standard_filter": 1,
			"description": "Suviner AI chat shu foydalanuvchiga faqat shu rol doirasidagi ma'lumotni beradi. "
			"Bo'sh — AI ma'lumot bermaydi. System Manager ham shu rol bilan cheklanadi.",
		}
	],
}


def execute():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
