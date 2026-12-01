"""Tayyor Frappe/ERPNext va Suviner report'larini ishga tushirish."""
import frappe

from suviner.ai.tools import ToolError, parse_json_arg, rows_payload, tool

# report nomi -> filtrlar tavsifi (AI uchun)
REPORTS = {
    # Suviner
    "DDS": "Pul oqimi (ДДС) kassa hisoblari bo'yicha, summalar kassa hisobi valyutasida. "
    "from_date, to_date, [mode_of_payment, party_type, party, category]",
    "Akt Sverka": "Kontragent bilan solishtirma dalolatnoma (акт сверки). from_date, to_date, party_type, party",
    "Kontragent Otchet": "Kontragentlar bo'yicha qoldiq/aylanma. from_date, to_date, [party_type, party, currency]",
    "Kassa Sheets": "Kassa hujjatlari kassa-kitob ko'rinishida. company, from_date, to_date, [transaction_type (list: "
    "Приход/Расход/Перемещения/Конвертация), mode_of_payment, currency (list), party_type, party, include_drafts]",
    "Kunlik Hisobot": "Kun (yoki davr) bo'yicha barcha pul tranzaksiyalari (sotuv, o'tkazma, xarajat), summalar kassa "
    "valyutasida. company, from_date, to_date, [transaction_type (list)]",
    "Prodaja Sheets": "Sotuv (Sales Invoice) qatorlari tannarx va ustama bilan; narx/summa/tannarx USD'da (kompaniya "
    "valyutasi), SAR emas. from_date, to_date, [company, customer, item_group]",
    "Prixod Sheets": "Xarid/kirim (Purchase Invoice) varag'i. from_date, to_date, [company, supplier]",
    "Tannarx Shakllanishi": "Sotib olingan tovar tannarxi qanday shakllangani (xarid narxi + Доп. расход). "
    "company, from_date, to_date, [supplier, item, dop_rasxod_supplier, only_with_dop_rasxod]",
    "Dop Rasxod Taqsimoti": "Partiya (Purchase Invoice) bo'yicha har bir Доп. расход qaysi tovarga qancha tushgani. "
    "company, [purchase_invoice, from_date, to_date, supplier, currency_mode ('Валюта счета'/'Валюта компании'), "
    "row_mode ('На 1 единицу'/'Итого по строке')]",
    # Suviner POS
    "Ellikboshi Ulushi": "Ellikboshilar bo'yicha: cheklar soni, qaytarishlar, savdo, hisoblangan ulush, berilgan va "
    "qoldiq (qarz), chek valyutasida. company, from_date, to_date, [ellikboshi]",
    # ERPNext
    "General Ledger": "Bosh kitob. company, from_date, to_date, [account (list), party_type, party (list), group_by]",
    "Accounts Receivable": "Debitorlik (mijozlar qarzi) yoshlari bilan. company, report_date, [party_type='Customer', party (list)]",
    "Accounts Payable": "Kreditorlik (yetkazib beruvchilarga qarz). company, report_date, [party_type='Supplier']",
    "Customer Ledger Summary": "Mijozlar bo'yicha boshlang'ich/aylanma/yakuniy qoldiq. company, from_date, to_date",
    "Supplier Ledger Summary": "Yetkazib beruvchilar bo'yicha qoldiq. company, from_date, to_date",
    "Stock Balance": "Ombor qoldig'i va harakati. company, from_date, to_date, [warehouse, item_code]",
    "Gross Profit": "Yalpi foyda. company, from_date, to_date, group_by ('Invoice','Item Code','Customer','Item Group')",
    "Profit and Loss Statement": "ERPNext P&L. DIQQAT: 'Stock Adjustment - S' (PI'siz kirimlar) sof foydani sun'iy oshiradi — "
    "foydani 'Foyda va P&L' qoidasi bo'yicha hisobla. company, period_start_date, period_end_date, periodicity, "
    "filter_based_on='Date Range'",
    "Balance Sheet": "Balans. company, period_start_date, period_end_date, periodicity, filter_based_on='Date Range'",
    "Sales Analytics": "Sotuv dinamikasi. company, from_date, to_date, tree_type ('Customer','Item'), value_quantity ('Value','Quantity'), range ('Monthly'), doc_type ('Sales Invoice' yoki 'Sales Order'). Quantity — har xil o'lchov birliklari aralash qo'shiladi",
}


def _columns(cols):
    out = []
    for c in cols or []:
        if isinstance(c, dict):
            out.append({"fieldname": c.get("fieldname"), "label": c.get("label"), "fieldtype": c.get("fieldtype")})
        else:
            # "Label:Type/Options:width" formati
            parts = str(c).split(":")
            label = parts[0]
            fieldtype = parts[1].split("/")[0] if len(parts) > 1 else None
            out.append({"fieldname": frappe.scrub(label), "label": label, "fieldtype": fieldtype})
    return out


def execute_report(report, filters_json=None):
    """(columns, rows, filters, message): to'liq natija, qatorlar dict (fieldname -> qiymat)."""
    if report not in REPORTS:
        raise ToolError(f"Report ruxsat ro'yxatida yo'q. Mavjud: {', '.join(REPORTS)}")
    filters = parse_json_arg(filters_json, {}, "filters_json")
    if not isinstance(filters, dict):
        raise ToolError("filters_json obyekt bo'lishi kerak")
    filters.setdefault("company", frappe.defaults.get_user_default("Company"))
    from suviner.ai import rollar
    from suviner.ai.tools import rol_tekshir

    h = rollar.joriy()
    rol_tekshir(rollar.report_xato(report, filters, h))
    if report == "Sales Analytics":
        filters.setdefault("doc_type", "Sales Invoice")  # bo'lmasa report ichida AttributeError

    from frappe.desk.query_report import run

    if rollar.erp_ruxsatsiz():
        # Nazorat Roli bilan — report rol bo'yicha ochilgan (report_xato), ERP report rollari tekshirilmaydi
        user = frappe.session.user
        frappe.set_user("Administrator")
        try:
            res = run(report, filters=filters, ignore_prepared_report=True, are_default_filters=False)
        finally:
            frappe.set_user(user)
    else:
        res = run(report, filters=filters, ignore_prepared_report=True, are_default_filters=False)
    columns = _columns(res.get("columns"))
    keys = [c["fieldname"] for c in columns]  # ro'yxat qatorlar shu tartibda keladi — avval to'liq ro'yxat bilan
    # rol: tannarx guruhi yopiq bo'lsa tannarx/marja/qiymat ustunlari olib tashlanadi
    yopiq = {k for k in keys if rollar.yopiq_maydon(k, h)}
    rows = []
    for r in res.get("result") or []:
        if isinstance(r, dict):
            rows.append({k: r.get(k) for k in keys if k not in yopiq and r.get(k) not in (None, "")})
        elif isinstance(r, (list, tuple)):
            rows.append({k: v for k, v in zip(keys, r) if k not in yopiq and v not in (None, "")})
    rows = [r for r in rows if r]
    columns = [c for c in columns if c["fieldname"] not in yopiq]
    message = str(res["message"])[:500] if res.get("message") else None
    return columns, rows, filters, message


def run_report(report, filters_json=None):
    columns, rows, filters, message = execute_report(report, filters_json)
    out = rows_payload(rows, columns=[c["label"] for c in columns])
    out["filters"] = filters
    if message:
        out["message"] = message
    return out


TOOLS = [
    (
        {
            **tool(
                "run_report",
                "Tayyor report'ni ishga tushiradi. Mavjud report'lar va filtrlari:\n"
                + "\n".join(f"- {k}: {v}" for k, v in REPORTS.items())
                + "\nSanalar YYYY-MM-DD formatida. company berilmasa standart kompaniya olinadi.",
                {
                    "report": {"type": "string", "enum": list(REPORTS)},
                    "filters_json": {"type": "string", "description": 'JSON obyekt: {"from_date": "2026-10-01", "to_date": "2026-10-31"}'},
                },
                ["report"],
            )
        },
        run_report,
    ),
]
