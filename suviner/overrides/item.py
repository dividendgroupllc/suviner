"""Item: barcode'i yo'q tovarga avtomatik ichki EAN-13 barcode berish.

Format: 200 + 9 xonali tartib raqami + nazorat raqami (masalan 2000000003290).
200–299 prefikslari xalqaro standartda do'kon ichki kodlari uchun ajratilgan.
Tartib raqami `tabSeries`dagi SERIES_KEY orqali olinadi (SELECT ... FOR UPDATE),
shuning uchun bir vaqtda yaratilgan tovarlarga bir xil raqam tushmaydi.
"""

import frappe
from frappe.model.naming import getseries

PREFIX = "200"
SEQ_DIGITS = 9
SERIES_KEY = "SUVINER-EAN-200-"


def ean13_check_digit(d12: str) -> str:
	s = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(d12))
	return str((10 - s % 10) % 10)


def _max_existing_seq() -> int:
	"""Bazadagi eng katta 200-prefiksli EAN-13 tartib raqami."""
	rows = frappe.db.sql(
		"""select max(cast(substring(barcode, 4, 9) as unsigned))
		from `tabItem Barcode`
		where barcode like %s and char_length(barcode) = 13 and barcode regexp '^[0-9]+$'""",
		(PREFIX + "%",),
	)
	return int(rows[0][0] or 0) if rows else 0


def _ensure_series():
	"""Series yozuvi yo'q bo'lsa — mavjud barcode'larning eng kattasidan boshlab yaratiladi."""
	# tabSeries'da `modified` ustuni yo'q — frappe.db.get_value ishlatib bo'lmaydi
	if not frappe.db.sql("select 1 from `tabSeries` where name = %s", (SERIES_KEY,)):
		frappe.db.sql(
			"insert ignore into `tabSeries` (`name`, `current`) values (%s, %s)",
			(SERIES_KEY, _max_existing_seq()),
		)


def next_barcode() -> str:
	_ensure_series()
	for _ in range(1000):
		seq = getseries(SERIES_KEY, SEQ_DIGITS)  # atomik +1, nol bilan to'ldirilgan
		d12 = PREFIX + seq
		code = d12 + ean13_check_digit(d12)
		# Kimdir qo'lda 200-li barcode kiritgan bo'lsa — band raqamni o'tkazib yuboramiz
		if not frappe.db.exists("Item Barcode", {"barcode": code}):
			return code
	frappe.throw("Bo'sh barcode raqami topilmadi")


def before_validate(doc, method=None):
	"""Barcodes jadvali bo'sh bo'lsa — avtomatik EAN-13 qo'shadi.

	Qo'lda kiritilgan (zavod) barcode bo'lsa — tegmaydi.
	Variant shabloni (has_variants) sotilmaydi — unga berilmaydi.
	"""
	if doc.get("has_variants"):
		return
	if any((row.barcode or "").strip() for row in doc.get("barcodes") or []):
		return
	# Bo'sh qatorlarni (barcode kiritilmagan) olib tashlaymiz
	doc.set("barcodes", [row for row in doc.get("barcodes") or [] if (row.barcode or "").strip()])
	doc.append("barcodes", {"barcode": next_barcode(), "barcode_type": "EAN"})
