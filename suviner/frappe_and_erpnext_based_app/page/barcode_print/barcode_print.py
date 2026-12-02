import frappe
from frappe import _


@frappe.whitelist()
def get_defaults():
	"""Sahifa uchun standart narx ro'yxati (birinchi faol POS Profile'dan)."""
	price_list = frappe.db.get_value("POS Profile", {"disabled": 0}, "selling_price_list") or frappe.db.get_single_value(
		"Selling Settings", "selling_price_list"
	)
	return {"price_list": price_list}


@frappe.whitelist()
def get_label_data(item_code, price_list=None):
	"""Yorliq uchun tovar ma'lumoti: nomi, barcode'lari va narxi."""
	if not frappe.has_permission("Item", "read", item_code):
		frappe.throw(_("Tovarni ko'rishga ruxsat yo'q"), frappe.PermissionError)

	item = frappe.db.get_value("Item", item_code, ["name", "item_name", "stock_uom", "disabled"], as_dict=True)
	if not item:
		frappe.throw(_("Tovar topilmadi: {0}").format(item_code))

	barcodes = frappe.get_all(
		"Item Barcode",
		filters={"parent": item_code, "parenttype": "Item"},
		fields=["barcode", "barcode_type"],
		order_by="idx asc",
	)

	price, currency = None, None
	if price_list:
		row = frappe.db.get_value(
			"Item Price",
			{"item_code": item_code, "price_list": price_list, "uom": item.stock_uom},
			["price_list_rate", "currency"],
			as_dict=True,
		) or frappe.db.get_value(
			"Item Price",
			{"item_code": item_code, "price_list": price_list},
			["price_list_rate", "currency"],
			as_dict=True,
		)
		if row:
			price, currency = row.price_list_rate, row.currency

	return {
		"item_code": item.name,
		"item_name": item.item_name,
		"disabled": item.disabled,
		"barcodes": [b.barcode for b in barcodes],
		"price": price,
		"currency": currency,
	}
