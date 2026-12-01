"""DocType sxemasi va yozuvlarni o'qish (Frappe permission bilan)."""
import json
import re

import frappe

from suviner.ai import rollar
from suviner.ai.tools import (
    DENY_DOCTYPES,
    MAX_ROWS,
    ToolError,
    check_doctype,
    parse_json_arg,
    rol_tekshir,
    rows_payload,
    tool,
)

LAYOUT = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Fold", "Heading", "Image"}
SECRET = {"Password"}


def search_doctypes(query):
    rows = frappe.db.sql(
        """SELECT name, module, istable, issingle FROM `tabDocType`
        WHERE name LIKE %(q)s ORDER BY istable, name LIMIT 50""",
        {"q": f"%{query}%"},
        as_dict=True,
    )
    h = rollar.joriy()
    return [r for r in rows if r.name not in DENY_DOCTYPES and not rollar.doctype_xato(r.name, h)]


def describe_doctype(doctype):
    check_doctype(doctype)
    meta = frappe.get_meta(doctype)
    fields = []
    h = rollar.joriy()
    for df in meta.fields:
        if df.fieldtype in LAYOUT or df.fieldtype in SECRET or rollar.yopiq_maydon(df.fieldname, h, doctype):
            continue
        f = {"fieldname": df.fieldname, "type": df.fieldtype, "label": df.label}
        if df.fieldtype in ("Link", "Dynamic Link", "Table", "Table MultiSelect", "Select") and df.options:
            f["options"] = df.options[:200]
        fields.append(f)
    return {
        "doctype": doctype,
        "table": f"tab{doctype}",
        "is_child_table": meta.istable,
        "is_submittable": meta.is_submittable,
        "standard_columns": "name, owner, creation, modified, docstatus"
        + (", parent, parenttype, parentfield, idx" if meta.istable else ""),
        "fields": fields,
    }


def _clean(doctype, row):
    meta = frappe.get_meta(doctype)
    secret = {df.fieldname for df in meta.fields if df.fieldtype in SECRET}
    h = rollar.joriy()
    return {
        k: v
        for k, v in row.items()
        if k not in secret and v not in (None, "") and not rollar.yopiq_maydon(k, h, doctype)
    }


LINK_REF = re.compile(r"(?<![\w`.])([A-Za-z_]\w*)\s*\.\s*`?[A-Za-z_]")


def _filter_fields(filters):
    """filters ichidagi maydon nomlari (qiymatlar emas)."""
    if isinstance(filters, dict):
        return list(filters)
    out = []
    for f in filters or []:
        if isinstance(f, (list, tuple)) and len(f) >= 3:
            out.append(f[1] if len(f) >= 4 else f[0])
    return out


def _no_foreign_tables(fields, filters, order_by, doctype=None):
    """fields/filters/order_by orqali yopiq jadvalga (`tabUser`.api_key kabi) murojaatni bloklaydi.

    Link orqali boshqa jadvalga o'tish (`user.api_key`, `tabUser.api_key`) ham taqiqlangan:
    frappe.get_list uni o'zi JOIN qiladi va DENY ro'yxatini chetlab o'tadi.
    """
    for ref in [*(fields or []), *_filter_fields(filters), order_by or ""]:
        if isinstance(ref, str) and LINK_REF.search(re.sub(r"`[^`]*`", "``", ref)):
            raise ToolError(
                f"'{ref}': link orqali boshqa jadval maydoni olinmaydi — kerak bo'lsa o'sha doctype'ni alohida o'qi"
            )
    # rol: tannarx yopiq bo'lsa hisoblangan ustun orqali ham olinmasin (SUM(incoming_rate*qty) as x)
    refs = [*(fields or []), *_filter_fields(filters), order_by or ""]
    rol_tekshir(rollar.tannarx_havola_xato(refs, rollar.joriy(), doctype))
    parts = (fields, filters, order_by)
    text = json.dumps(parts, ensure_ascii=False)
    for name in re.findall(r"tab([A-Za-z][\w ]*?)`", text) + re.findall(r"\[\s*\"([^\"]+)\"\s*,\s*\"[^\"]+\"\s*,", text):
        if name.strip().lower() in {d.lower() for d in DENY_DOCTYPES}:
            raise ToolError(f"'{name}' ma'lumotiga ruxsat yo'q")
    if "__" in text.replace("__note", ""):
        raise ToolError("Tizim jadvallariga ruxsat yo'q")


def _rol_filtrlari(doctype, filters):
    """Rol doirasini filtrga qo'shadi: child table — faqat ochiq ota'lar qatorlari; Item Price — tannarx yopiq
    bo'lsa xarid (buying) narxlari chiqmaydi."""
    h = rollar.joriy()
    qosh = []
    ota = rollar.ota_cheklovi(doctype, h)
    if ota is not None:
        qosh.append([doctype, "parenttype", "in", sorted(ota)])
    if doctype == "Item Price" and rollar.yopiq_maydon("buying", h):
        qosh.append([doctype, "buying", "=", 0])
    if not qosh:
        return filters
    if isinstance(filters, dict):
        filters = [[doctype, k, *(v if isinstance(v, (list, tuple)) else ["=", v])] for k, v in filters.items()]
    return list(filters or []) + qosh


def list_records(doctype, filters_json=None, fields=None, order_by=None, limit=None):
    check_doctype(doctype)
    filters = parse_json_arg(filters_json, {}, "filters_json")
    _no_foreign_tables(fields, filters, order_by, doctype)
    filters = _rol_filtrlari(doctype, filters)
    limit = min(int(limit or 50), MAX_ROWS)
    # Nazorat Roli bilan — doira rol bo'yicha (check_doctype), ERP ruxsati emas
    getter = frappe.get_all if rollar.erp_ruxsatsiz() else frappe.get_list
    rows = getter(
        doctype,
        filters=filters,
        fields=fields or ["name"],
        order_by=order_by or f"`tab{doctype}`.creation desc",
        limit_page_length=limit,
    )
    return rows_payload([_clean(doctype, r) for r in rows])


def get_record(doctype, name):
    check_doctype(doctype)
    if not frappe.db.exists(doctype, name):
        raise ToolError(f"{doctype} '{name}' topilmadi")
    doc = frappe.get_doc(doctype, name)
    if not rollar.erp_ruxsatsiz():
        doc.check_permission("read")
    h = rollar.joriy()
    ota = rollar.ota_cheklovi(doctype, h)
    if ota is not None and doc.get("parenttype") not in ota:
        rol_tekshir(f"Bu qator ({doc.get('parenttype')}) foydalanuvchining roliga kirmaydi")
    if doctype == "Item Price" and doc.get("buying") and rollar.yopiq_maydon("buying", h):
        rol_tekshir("Xarid narxi (tannarx) foydalanuvchining roliga kirmaydi")
    data = doc.as_dict(no_default_fields=False)
    out = {}
    meta = frappe.get_meta(doctype)
    for k, v in data.items():
        df = meta.get_field(k)
        if (df and df.fieldtype in SECRET) or rollar.yopiq_maydon(k, h, doctype):
            continue
        if isinstance(v, list):
            child = df.options if df else None
            out[k] = [_clean(child, c) if child else c for c in v[:100]]
            if len(v) > 100:
                out[k + "__note"] = f"{len(v)} qatordan 100 tasi"
        elif v not in (None, ""):
            out[k] = v
    return out


TOOLS = [
    (
        tool(
            "search_doctypes",
            "DocType (jadval) nomini qidiradi. Qaysi jadvalda ma'lumot borligini bilmasang ishlat.",
            {"query": {"type": "string", "description": "Nomning bir qismi, masalan 'Invoice' yoki 'Kassa'"}},
            ["query"],
        ),
        search_doctypes,
    ),
    (
        tool(
            "describe_doctype",
            "DocType maydonlarini (fieldname, turi, label, link) qaytaradi. SQL yozishdan oldin ishlat.",
            {"doctype": {"type": "string", "description": "Masalan 'Sales Invoice'"}},
            ["doctype"],
        ),
        describe_doctype,
    ),
    (
        tool(
            "list_records",
            "Frappe get_list orqali yozuvlar ro'yxati (foydalanuvchi ruxsati bilan). Oddiy ro'yxat va "
            "filtrlash uchun. Agregatsiya (SUM, GROUP BY) uchun sql_query ishlat.",
            {
                "doctype": {"type": "string"},
                "filters_json": {
                    "type": "string",
                    "description": 'Frappe filtrlari JSON: {"customer": "X", "docstatus": 1} yoki '
                    '[["posting_date", ">=", "2026-10-01"]]',
                },
                "fields": {"type": "array", "items": {"type": "string"}, "description": "Maydonlar ro'yxati"},
                "order_by": {"type": "string", "description": "Masalan 'posting_date desc'"},
                "limit": {"type": "integer", "description": "Max 200, standart 50"},
            },
            ["doctype"],
        ),
        list_records,
    ),
    (
        tool(
            "get_record",
            "Bitta hujjatni to'liq (child jadvallari bilan) qaytaradi.",
            {"doctype": {"type": "string"}, "name": {"type": "string"}},
            ["doctype", "name"],
        ),
        get_record,
    ),
]
