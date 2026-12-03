// Barcode Chop Etish — tovar tanlab, sonini kiritib, barcode yorliqlarini chop etish
const BC_API = "suviner.frappe_and_erpnext_based_app.page.barcode_print.barcode_print.";
const BC_SETTINGS_KEY = "suviner_barcode_print_settings";
// Do'kondagi stiker: 58×40 mm, oraliq (gap) ~4 mm — Xprinter XP-365B self-test va rulon rasmi bo'yicha
const BC_DEFAULTS = { v: 2, width: 58, height: 40, offset_x: 0, offset_y: 0 };
const BC_PRESETS = ["58×40", "58×30", "50×30", "40×30", "30×20"];

frappe.pages["barcode-print"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Barcode Chop Etish"),
		single_column: true,
	});
	wrapper.barcode_print = new BarcodePrint(page);
};

class BarcodePrint {
	constructor(page) {
		this.page = page;
		this.rows = []; // {item_code, item_name, barcode, qty}
		const saved = JSON.parse(localStorage.getItem(BC_SETTINGS_KEY) || "{}");
		// Eski (v1) saqlangan o'lchamlar noto'g'ri bo'lishi mumkin — yangi standartdan boshlaymiz
		this.settings = Object.assign({}, BC_DEFAULTS, saved.v === BC_DEFAULTS.v ? saved : {});
		this.make_fields();
		this.make_body();
		this.page.set_primary_action(__("Chop etish"), () => this.print(), "printer");
		// "Sozlamalar" custom-actions ichida — "Tozalash" dan oldin chiqadi
		this.page.add_button(__("Sozlamalar"), () => this.open_settings(), { icon: "setting-gear" });
		this.page.set_secondary_action(__("Tozalash"), () => {
			this.rows = [];
			this.render();
		});
	}

	make_fields() {
		const p = this.page;
		this.fields = {};
		this.fields.item = p.add_field({
			fieldname: "item",
			label: __("Tovar"),
			fieldtype: "Link",
			options: "Item",
			get_query: () => ({ filters: { disabled: 0 } }),
		});
		this.fields.qty = p.add_field({
			fieldname: "qty",
			label: __("Soni"),
			fieldtype: "Int",
			default: 1,
		});
		this.fields.add = p.add_field({
			fieldname: "add",
			label: __("Qo'shish"),
			fieldtype: "Button",
			click: () => this.add_item(),
		});
		this.fields.add.$input && this.fields.add.$input.addClass("btn-primary");

		// Enter bosilganda qo'shish (tovar va son maydonlarida)
		[this.fields.item, this.fields.qty].forEach((f) => {
			f.$input.on("keydown", (e) => {
				if (e.key === "Enter") {
					// Link dropdown tanlovi tugashini kutamiz
					setTimeout(() => this.add_item(), 150);
				}
			});
		});
	}

	save_setting(key, value) {
		this.settings[key] = value;
		localStorage.setItem(BC_SETTINGS_KEY, JSON.stringify(this.settings));
	}

	open_settings() {
		const cur = `${flt(this.settings.width)}×${flt(this.settings.height)}`;
		const d = new frappe.ui.Dialog({
			title: __("Yorliq o'lchami"),
			size: "small",
			fields: [
				{
					fieldname: "preset",
					label: __("Stiker o'lchami (mm)"),
					fieldtype: "Select",
					options: [...BC_PRESETS, __("Boshqa")].join("\n"),
					default: BC_PRESETS.includes(cur) ? cur : __("Boshqa"),
					change: () => {
						const p = d.get_value("preset");
						if (!BC_PRESETS.includes(p)) return;
						const [w, h] = p.split("×").map(flt);
						d.set_value("width", w);
						d.set_value("height", h);
					},
				},
				{ fieldtype: "Section Break" },
				{ fieldname: "width", label: __("Eni (mm)"), fieldtype: "Float", reqd: 1, default: this.settings.width },
				{ fieldtype: "Column Break" },
				{ fieldname: "height", label: __("Bo'yi (mm)"), fieldtype: "Float", reqd: 1, default: this.settings.height },
				{ fieldtype: "Section Break", label: __("Siljitish (markazga to'g'rilash)") },
				{
					fieldname: "offset_x",
					label: __("Chapga/o'ngga (mm)"),
					fieldtype: "Float",
					default: this.settings.offset_x,
					description: __("Musbat — o'ngga, manfiy — chapga"),
				},
				{ fieldtype: "Column Break" },
				{
					fieldname: "offset_y",
					label: __("Tepaga/pastga (mm)"),
					fieldtype: "Float",
					default: this.settings.offset_y,
					description: __("Musbat — pastga, manfiy — tepaga"),
				},
				{ fieldtype: "Section Break" },
				{
					fieldname: "hint",
					fieldtype: "HTML",
					options: `<div class="text-muted small">
						${__("Muhim: printer drayverida ham qog'oz o'lchami xuddi shu bo'lishi kerak (masalan 58×40 mm, gap 4 mm).")}<br>
						${__("Chrome chop etish oynasida: Margins — None, Scale — Default, Headers and footers — o'chiq.")}
					</div>`,
				},
			],
			primary_action_label: __("Saqlash"),
			primary_action: (v) => {
				if (flt(v.width) <= 0 || flt(v.height) <= 0) {
					frappe.msgprint(__("Eni va bo'yi 0 dan katta bo'lishi kerak"));
					return;
				}
				this.save_setting("v", BC_DEFAULTS.v);
				this.save_setting("width", flt(v.width));
				this.save_setting("height", flt(v.height));
				this.save_setting("offset_x", flt(v.offset_x));
				this.save_setting("offset_y", flt(v.offset_y));
				d.hide();
				this.render();
				frappe.show_alert({ message: __("Saqlandi"), indicator: "green" });
			},
			secondary_action_label: __("Standartga qaytarish"),
			secondary_action: () => {
				["width", "height", "offset_x", "offset_y"].forEach((k) => d.set_value(k, BC_DEFAULTS[k]));
				d.set_value("preset", `${BC_DEFAULTS.width}×${BC_DEFAULTS.height}`);
			},
		});
		d.show();
	}

	size_text() {
		const s = this.settings;
		let t = `${flt(s.width) || 58} × ${flt(s.height) || 40} mm`;
		if (flt(s.offset_x) || flt(s.offset_y)) t += ` (${__("siljitish")}: X ${flt(s.offset_x)}, Y ${flt(s.offset_y)} mm)`;
		return t;
	}

	make_body() {
		this.$body = $(`<div class="barcode-print"></div>`).appendTo(this.page.main);
		this.render();
	}

	async add_item() {
		const item_code = this.fields.item.get_value();
		const qty = cint(this.fields.qty.get_value()) || 1;
		if (!item_code) {
			frappe.show_alert({ message: __("Avval tovarni tanlang"), indicator: "orange" });
			return;
		}
		if (this._adding) return;
		this._adding = true;
		try {
			const existing = this.rows.find((r) => r.item_code === item_code);
			if (existing) {
				existing.qty += qty;
			} else {
				const d = await this.fetch(item_code);
				if (!d) return;
				if (!d.barcodes.length) {
					frappe.msgprint({
						title: __("Barcode yo'q"),
						message: __("{0} tovarida barcode yo'q. Avval Item → Barcodes jadvaliga barcode kiriting.", [
							`<b>${frappe.utils.escape_html(item_code)}</b>`,
						]),
						indicator: "red",
					});
					return;
				}
				this.rows.push({
					item_code: d.item_code,
					item_name: d.item_name,
					barcode: d.barcodes[0],
					qty,
				});
			}
			this.fields.item.set_value("");
			this.fields.qty.set_value(1);
			this.render();
			setTimeout(() => this.fields.item.$input.focus(), 100);
		} finally {
			this._adding = false;
		}
	}

	async fetch(item_code) {
		const r = await frappe.call({
			method: BC_API + "get_label_data",
			args: { item_code },
		});
		return r.message;
	}

	total_labels() {
		return this.rows.reduce((s, r) => s + (cint(r.qty) || 0), 0);
	}

	render() {
		const esc = frappe.utils.escape_html;
		if (!this.rows.length) {
			this.$body.html(`
				<div class="text-muted text-center" style="padding: 60px 20px;">
					<div style="font-size: 16px; margin-bottom: 6px;">${__("Ro'yxat bo'sh")}</div>
					<div>${__("Yuqoridan tovarni tanlang, sonini kiriting va «Qo'shish» ni bosing.")}</div>
				</div>`);
			return;
		}
		const rows_html = this.rows
			.map(
				(r, i) => `
			<tr data-idx="${i}">
				<td>${i + 1}</td>
				<td><a href="/app/item/${encodeURIComponent(r.item_code)}" target="_blank">${esc(r.item_code)}</a></td>
				<td>${esc(r.item_name || "")}</td>
				<td style="font-family: monospace;">${esc(r.barcode)}</td>
				<td style="width: 110px;">
					<input type="number" min="0" class="form-control input-xs bc-qty" value="${cint(r.qty)}">
				</td>
				<td style="width: 40px;" class="text-center">
					<button class="btn btn-xs btn-default bc-remove" title="${__("O'chirish")}">✕</button>
				</td>
			</tr>`
			)
			.join("");

		this.$body.html(`
			<table class="table table-bordered" style="background: var(--card-bg); margin-top: 10px;">
				<thead>
					<tr>
						<th style="width: 40px;">#</th>
						<th>${__("Kod")}</th>
						<th>${__("Nomi")}</th>
						<th>${__("Barcode")}</th>
						<th>${__("Soni")}</th>
						<th></th>
					</tr>
				</thead>
				<tbody>${rows_html}</tbody>
			</table>
			<div style="font-size: 14px; display: flex; justify-content: space-between;">
				<span class="text-muted">${__("Yorliq o'lchami")}: ${this.size_text()}</span>
				<span>${__("Jami yorliq")}: <b class="bc-total">${this.total_labels()}</b></span>
			</div>
		`);

		this.$body.find(".bc-qty").on("input change", (e) => {
			const idx = $(e.target).closest("tr").data("idx");
			this.rows[idx].qty = Math.max(0, cint(e.target.value));
			this.$body.find(".bc-total").text(this.total_labels());
		});
		this.$body.find(".bc-remove").on("click", (e) => {
			const idx = $(e.target).closest("tr").data("idx");
			this.rows.splice(idx, 1);
			this.render();
		});
	}

	print() {
		const total = this.total_labels();
		if (!total) {
			frappe.show_alert({ message: __("Chop etish uchun tovar qo'shing"), indicator: "orange" });
			return;
		}
		if (total > 1000) {
			frappe.confirm(__("{0} ta yorliq chop etiladi. Davom etamizmi?", [total]), () => this._print());
			return;
		}
		this._print();
	}

	_print() {
		const w = flt(this.settings.width) || 58;
		const h = flt(this.settings.height) || 40;

		const labels = [];
		for (const r of this.rows) {
			const label = bc_label_html(r);
			for (let i = 0; i < cint(r.qty); i++) labels.push(label);
		}

		const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>Barcode</title>
			<style>${bc_print_css(w, h, flt(this.settings.offset_x), flt(this.settings.offset_y))}</style></head>
			<body>${labels.join("")}</body></html>`;

		$("#bc-print-frame").remove();
		const iframe = $(`<iframe id="bc-print-frame" style="position:fixed; right:0; bottom:0; width:0; height:0; border:0;"></iframe>`)
			.appendTo("body")
			.get(0);
		const doc = iframe.contentWindow.document;
		doc.open();
		doc.write(html);
		doc.close();
		setTimeout(() => {
			iframe.contentWindow.focus();
			iframe.contentWindow.print();
		}, 300);
	}
}

// ---------- Yorliq HTML/CSS ----------

// Yorliq: tepada tovar kodi, o'rtada barcode chizmasi, ostida barcode raqami (SVG ichida)
function bc_label_html(r) {
	return `<div class="bc-label"><div class="bc-inner">
		<div class="bc-code">${frappe.utils.escape_html(r.item_code)}</div>
		<div class="bc-svg">${bc_barcode_svg(r.barcode)}</div>
	</div></div>`;
}

function bc_print_css(w, h, ox = 0, oy = 0) {
	// Shrift o'lchamlari yorliq balandligiga moslashadi
	const code_pt = Math.max(6, Math.min(11, h * 0.22));
	// Har bir yorliq — alohida sahifa (yorliq printeri)
	const page = `@page { size: ${w}mm ${h}mm; margin: 0; }
		.bc-label { page-break-after: always; break-after: page; }
		.bc-label:last-child { page-break-after: auto; break-after: auto; }`;
	return `
		* { box-sizing: border-box; margin: 0; padding: 0; }
		html, body { font-family: Arial, Helvetica, sans-serif; color: #000; }
		${page}
		.bc-label { width: ${w}mm; height: ${h}mm; overflow: hidden; }
		/* Kontent — yorliq ichida, X/Y siljitish bilan (printer surib chiqarsa to'g'rilash uchun) */
		.bc-inner {
			width: 100%; height: 100%; padding: 1.5mm 2mm;
			transform: translate(${ox}mm, ${oy}mm);
			display: flex; flex-direction: column; align-items: center; justify-content: space-between;
			text-align: center;
		}
		.bc-svg { flex: 1 1 0; width: 100%; min-height: 0; position: relative; margin: 0.8mm 0 0.3mm; }
		.bc-svg svg, .bc-svg > div { position: absolute; inset: 0; width: 100%; height: 100%; }
		.bc-code { font-size: ${code_pt}pt; font-weight: bold; line-height: 1.15; width: 100%; overflow-wrap: anywhere; }
	`;
}

// ---------- EAN-13 SVG (tashqi kutubxonasiz) ----------

const BC_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"];
const BC_R = BC_L.map((p) => p.replace(/./g, (c) => (c === "0" ? "1" : "0")));
const BC_G = BC_R.map((p) => p.split("").reverse().join(""));
const BC_PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"];

function bc_ean13_valid(code) {
	if (!/^\d{13}$/.test(code)) return false;
	let s = 0;
	for (let i = 0; i < 12; i++) s += +code[i] * (i % 2 ? 3 : 1);
	return (10 - (s % 10)) % 10 === +code[12];
}

function bc_barcode_svg(code) {
	code = String(code || "").trim();
	if (!bc_ean13_valid(code)) {
		// EAN-13 bo'lmagan barcode — faqat matn (ogohlantirish bilan)
		return `<div style="font: bold 9pt monospace; border: 0.3mm solid #000; padding: 1mm;">${frappe.utils.escape_html(code)}<br><small>EAN-13 emas</small></div>`;
	}
	const parity = BC_PARITY[+code[0]];
	let bits = "101";
	for (let i = 1; i <= 6; i++) bits += (parity[i - 1] === "L" ? BC_L : BC_G)[+code[i]];
	bits += "01010";
	for (let i = 7; i <= 12; i++) bits += BC_R[+code[i]];
	bits += "101";

	const qz = 11; // chap bo'sh joy (birinchi raqam uchun)
	const W = qz + 95 + 7;
	const barH = 50, guardH = 56, H = 64;
	let rects = "";
	for (let i = 0; i < bits.length; i++) {
		if (bits[i] !== "1") continue;
		// ketma-ket qora modullarni bitta to'rtburchakka birlashtiramiz
		let j = i;
		while (j + 1 < bits.length && bits[j + 1] === "1") j++;
		const guard = i < 3 || (i >= 45 && i < 50) || i >= 92;
		rects += `<rect x="${qz + i}" y="0" width="${j - i + 1}" height="${guard ? guardH : barH}"/>`;
		i = j;
	}
	const t = (x, s) => `<text x="${x}" y="${H - 0.5}" text-anchor="middle">${s}</text>`;
	const left = code.slice(1, 7).split("").map((d, k) => t(qz + 3 + 7 * k + 3.5, d)).join("");
	const right = code.slice(7).split("").map((d, k) => t(qz + 50 + 7 * k + 3.5, d)).join("");
	return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" shape-rendering="crispEdges">
		<g fill="#000">${rects}</g>
		<g font-family="Arial, Helvetica, sans-serif" font-size="9" fill="#000">${t(5, code[0])}${left}${right}</g>
	</svg>`;
}
