"""AI rollari (Nazorat Roli) joriy etilishi.

Ilgari "AI Foydalanuvchi" rolidagi har kim hamma ma'lumotni ko'rardi. Endi doira User.ai_roli bo'yicha,
maydon bo'sh — AI ma'lumot bermaydi. Shuning uchun:
- tizim roli "Rahbar" (to'liq ruxsat) yaratiladi;
- ai_roli BO'SH bo'lgan faol System Manager'larga "Rahbar" yoziladi (avvalgi holat saqlanadi) va ularning
  mavjud suhbatlari "Rahbar" doirasiga bog'lanadi (aks holda eski suhbatni davom ettirib bo'lmasdi).
System Manager bo'lmagan "AI Foydalanuvchi"lar — administrator ularga Nazorat Roli yaratib, User sahifasida
«AI roli»ni biriktirguncha AI ma'lumot bermaydi (rol taxmin qilinmaydi).
"""
import frappe


def execute():
	from suviner.custom.ai_roli import execute as ai_roli_field

	frappe.reload_doc("frappe_and_erpnext_based_app", "doctype", "nazorat_roli")
	frappe.reload_doc("frappe_and_erpnext_based_app", "doctype", "ai_suhbat")
	ai_roli_field()  # after_migrate'dan oldin kerak — maydonga qiymat yozamiz

	if not frappe.db.exists("Nazorat Roli", "Rahbar"):
		frappe.get_doc(
			{
				"doctype": "Nazorat Roli",
				"rol_nomi": "Rahbar",
				"toliq_ruxsat": 1,
				"izoh": "Tizim roli: investor / rahbar — AI barcha ma'lumotni ko'radi.",
			}
		).insert(ignore_permissions=True)

	sys_managers = frappe.get_all(
		"Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent", distinct=True
	)
	for user in sys_managers:
		if user in ("Administrator", "Guest"):
			continue
		u = frappe.db.get_value("User", user, ["enabled", "user_type", "ai_roli"], as_dict=True)
		if u and u.enabled and u.user_type == "System User" and not u.ai_roli:
			frappe.db.set_value("User", user, "ai_roli", "Rahbar", update_modified=False)

	rahbarlar = frappe.get_all("User", filters={"ai_roli": "Rahbar"}, pluck="name")
	if rahbarlar:
		frappe.db.sql(
			"""UPDATE `tabAI Suhbat` SET bolim = 'Rahbar'
			WHERE user IN %(users)s AND IFNULL(bolim, '') = ''""",
			{"users": tuple(rahbarlar)},
		)
