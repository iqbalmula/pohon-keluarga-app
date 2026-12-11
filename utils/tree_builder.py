"""
Mengubah data anggota keluarga (tabel datar) menjadi bagan silsilah
bergaya organisasi: setiap orang = satu kotak, diwarnai per generasi
(Leluhur/Anak/Cucu/Cicit/Piut/Anggas), dihubungkan dengan garis siku
(garis "T") ke anak-anaknya, dan garis lurus ke pasangan. Dirender
sebagai SVG murni (tanpa CDN/JS eksternal) yang ditempel sebagai HTML
di Streamlit lewat st.iframe.
"""
from __future__ import annotations

import html
import json
import textwrap

import pandas as pd

from utils.sheets import tahun_dari

# ---------------------------------------------------------------------------
# Perhitungan nomor generasi (dipakai untuk filter & metrik di sidebar).
# ---------------------------------------------------------------------------


def _split_ids(value: str) -> list[str]:
    if not value:
        return []
    return [v.strip() for v in str(value).split(",") if v.strip()]


def compute_generations(df: pd.DataFrame) -> dict[str, int]:
    """Hitung nomor generasi (0 = generasi tertua/leluhur) tiap orang.

    Level dihitung lewat garis keturunan murni: level(anak) = 1 + level
    tertinggi di antara ayah/ibunya (dihitung rekursif, dengan memoisasi).
    Ini menghindari bug urutan pemrosesan yang bisa terjadi kalau memakai
    BFS naif dari semua "akar" sekaligus (orang yang menikah masuk ke
    keluarga tanpa data orang tua bisa salah dianggap generasi 0 meski
    pasangannya sudah di generasi lebih bawah).

    Setelah itu, orang yang levelnya "bebas" (tidak diketahui orang
    tuanya di data) diselaraskan ke level pasangannya, supaya pasangan
    suami-istri tergambar sejajar di pohon.
    """
    ids = set(df["id"])
    parents_of: dict[str, list[str]] = {}
    for _, row in df.iterrows():
        parents = [p for p in [row["id_ayah"], row["id_ibu"]] if p in ids]
        parents_of[row["id"]] = parents

    spouses_of: dict[str, list[str]] = {
        row["id"]: [s for s in _split_ids(row["id_pasangan"]) if s in ids] for _, row in df.iterrows()
    }

    memo: dict[str, int] = {}
    visiting: set[str] = set()

    def level_of(node: str) -> int:
        if node in memo:
            return memo[node]
        if node in visiting:
            # Data siklik/tidak konsisten (mis. salah input) — cegah infinite loop.
            memo[node] = 0
            return 0
        visiting.add(node)
        parents = parents_of.get(node, [])
        memo[node] = 1 + max(level_of(p) for p in parents) if parents else 0
        visiting.discard(node)
        return memo[node]

    for i in ids:
        level_of(i)

    # Selaraskan pasangan yang tidak diketahui orang tuanya ke level pasangannya.
    for _ in range(4):
        changed = False
        for i in ids:
            if parents_of.get(i):
                continue  # level orang ini sudah pasti dari garis keturunannya sendiri
            for sp in spouses_of.get(i, []):
                if memo.get(sp, memo[i]) != memo[i]:
                    memo[i] = memo[sp]
                    changed = True
        if not changed:
            break

    return memo


# ---------------------------------------------------------------------------
# Palet warna per baris/generasi bagan (meniru istilah silsilah Indonesia).
# ---------------------------------------------------------------------------

ROW_PALETTE = [
    ("#f6e05e", "#b7960a", "Leluhur"),
    ("#e8544f", "#a3312d", "Anak"),
    ("#4fa3e3", "#215a8c", "Cucu"),
    ("#4caf7d", "#276b49", "Cicit"),
    ("#9b7fd4", "#5b3fa0", "Piut"),
    ("#f2a444", "#a5670f", "Anggas"),
]


def _row_color(row: int) -> tuple[str, str]:
    if row < len(ROW_PALETTE):
        bg, border, _ = ROW_PALETTE[row]
        return bg, border
    return "#d9d9d9", "#6b6b6b"


def _row_label(row: int) -> str:
    if row < len(ROW_PALETTE):
        return ROW_PALETTE[row][2]
    return f"Generasi {row + 1}"


def _wrap_name(nama: str, width: int = 19) -> list[str]:
    lines = textwrap.wrap(nama, width=width, max_lines=2, placeholder="…")
    return lines or [nama[:width]]


# ---------------------------------------------------------------------------
# Membangun struktur pohon (satu kotak = satu orang) dari tabel datar.
# ---------------------------------------------------------------------------


def _precompute(df: pd.DataFrame):
    ids = set(df["id"])
    records = df.to_dict("records")
    by_id = {r["id"]: r for r in records}

    spouses_of: dict[str, list[str]] = {pid: [] for pid in ids}
    for r in records:
        pid = r["id"]
        for s in _split_ids(r["id_pasangan"]):
            if s not in ids:
                continue
            if s not in spouses_of[pid]:
                spouses_of[pid].append(s)
            if pid not in spouses_of[s]:
                spouses_of[s].append(pid)

    couple_children: dict[frozenset, list[str]] = {}
    solo_children: dict[str, list[str]] = {}
    has_blood_parent: dict[str, bool] = {}

    for r in records:
        pid = r["id"]
        a = r["id_ayah"] if r["id_ayah"] in ids else ""
        b = r["id_ibu"] if r["id_ibu"] in ids else ""
        has_blood_parent[pid] = bool(a or b)
        if a and b:
            couple_children.setdefault(frozenset({a, b}), []).append(pid)
        elif a:
            solo_children.setdefault(a, []).append(pid)
        elif b:
            solo_children.setdefault(b, []).append(pid)

    # Pasangan yang sama-sama tercatat jadi orang tua seorang anak juga dianggap
    # "menikah" untuk keperluan tata letak, meski id_pasangan tidak diisi.
    for pair in couple_children:
        a, b = tuple(pair)
        if b not in spouses_of.setdefault(a, []):
            spouses_of[a].append(b)
        if a not in spouses_of.setdefault(b, []):
            spouses_of[b].append(a)

    return by_id, ids, spouses_of, couple_children, solo_children, has_blood_parent


def _all_spouse_pairs(spouses_of: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Semua pasangan menikah, dihitung dari data mentah — tidak bergantung pada
    urutan penempatan kotak. Dipakai supaya garis pasangan tetap tergambar walau
    salah satu pasangan sudah lebih dulu "diklaim" lewat jalur lain (mis. kasus
    dua bersaudara menikah dengan orang yang sama)."""
    seen: set[frozenset] = set()
    pairs: list[tuple[str, str]] = []
    for a, sps in spouses_of.items():
        for b in sps:
            if a == b:
                continue
            key = frozenset({a, b})
            if key in seen:
                continue
            seen.add(key)
            pairs.append(tuple(sorted(key)))
    return pairs


def _build_forest(df: pd.DataFrame):
    by_id, ids, spouses_of, couple_children, solo_children, has_blood_parent = _precompute(df)
    placed: set[str] = set()

    def build_columns(pid: str) -> list[dict]:
        if pid in placed or pid not in ids:
            return []
        placed.add(pid)
        # "child_groups" = daftar kelompok anak; tiap kelompok = [anak, pasangan anak (jika ada), ...]
        # dipertahankan sebagai satu kesatuan supaya garis penghubung dari sini hanya
        # menyasar anak kandungnya sendiri, bukan ikut menyasar mantu (pasangan si anak).
        self_col = {"id": pid, "child_groups": []}
        columns = [self_col]

        # Garis keturunan ditarik dari titik tengah suami-istri HANYA kalau orang ini
        # bersuami/beristri satu (posisi pasangan pasti bersebelahan). Kalau poligami,
        # tiap istri lain bisa berjarak jauh dari suami (dipisah oleh keturunan istri
        # sebelumnya) — titik tengahnya jadi menyesatkan, jadi tetap ditarik dari kotak
        # istri tersebut sendiri.
        monogami = len(spouses_of.get(pid, [])) == 1

        for sp in spouses_of.get(pid, []):
            kid_ids = list(couple_children.get(frozenset({pid, sp}), []))
            if sp in placed:
                # Pasangan ini sudah dapat kotak sendiri lewat jalur lain (mis. dia
                # sendiri keturunan darah dari cabang lain — kasus dua bersaudara
                # menikah dengan orang yang sama). Jangan buat kotak duplikat, tapi
                # anak-anak dari pasangan ini tetap disertakan di bawah kotak pid
                # supaya tidak hilang dari bagan. Garis pasangannya ditangani
                # terpisah lewat _all_spouse_pairs().
                for k in kid_ids:
                    if k in placed:
                        continue
                    group = build_columns(k)
                    if group:
                        self_col["child_groups"].append(group)
                continue
            placed.add(sp)
            for k in solo_children.get(sp, []):
                if k not in kid_ids:
                    kid_ids.append(k)
            sp_child_groups: list[list[dict]] = []
            for k in kid_ids:
                group = build_columns(k)
                if group:
                    sp_child_groups.append(group)
            sp_col: dict = {"id": sp, "child_groups": sp_child_groups}
            if monogami:
                sp_col["partner"] = self_col
            columns.append(sp_col)

        for k in solo_children.get(pid, []):
            group = build_columns(k)
            if group:
                self_col["child_groups"].append(group)

        return columns

    order = list(df["id"])
    roots: list[dict] = []
    for pid in order:
        if pid in placed or has_blood_parent.get(pid):
            continue
        roots.extend(build_columns(pid))
    for pid in order:  # jaring pengaman: rujukan orang tua yang tidak valid/kefilter
        if pid not in placed:
            roots.extend(build_columns(pid))

    marriage_ties = _all_spouse_pairs(spouses_of)
    return roots, marriage_ties, by_id


def _compute_width(col: dict) -> int:
    if not col["child_groups"]:
        col["width"] = 1
    else:
        total = sum(sum(_compute_width(c) for c in group) for group in col["child_groups"])
        col["width"] = max(1, total)
    return col["width"]


def _assign_x(col: dict, x_start: float) -> float:
    if not col["child_groups"]:
        col["x"] = x_start + 0.5
        return x_start + 1
    cursor = x_start
    for group in col["child_groups"]:
        for c in group:
            cursor = _assign_x(c, cursor)
    first_group, last_group = col["child_groups"][0], col["child_groups"][-1]
    col["x"] = (first_group[0]["x"] + last_group[-1]["x"]) / 2
    return cursor


def _assign_rows(col: dict, row: int) -> None:
    col["row"] = row
    for group in col["child_groups"]:
        for c in group:
            _assign_rows(c, row + 1)


# ---------------------------------------------------------------------------
# Geometri & rendering.
# ---------------------------------------------------------------------------

BOX_W, BOX_H = 172, 60
COL_GAP = 24
ROW_H = 132
MARGIN_X, MARGIN_Y = 50, 40


def build_chart(df: pd.DataFrame) -> dict:
    """Hitung tata letak lengkap (posisi kotak, garis) siap dirender."""
    if df.empty:
        return {"boxes": [], "ties": [], "connectors": [], "separators": [], "width": 0, "height": 0, "legend": []}

    roots, marriage_ties, by_id = _build_forest(df)
    for r in roots:
        _compute_width(r)
    cursor = 0.0
    for r in roots:
        cursor = _assign_x(r, cursor)
    for r in roots:
        _assign_rows(r, 0)

    boxes: list[dict] = []
    raw_connectors: list[dict] = []
    max_row = 0

    def walk(col: dict) -> None:
        nonlocal max_row
        max_row = max(max_row, col["row"])
        boxes.append({"id": col["id"], "row": col["row"], "x": col["x"]})
        if col["child_groups"]:
            # Garis penghubung hanya menyasar kotak pertama tiap kelompok (anak kandung),
            # bukan pasangan si anak — pasangan sudah tersambung lewat garis pasangan (tie).
            # Titik asal garis keturunan ditarik dari tengah-tengah suami-istri (bukan
            # dari kotak salah satu pasangan saja) kalau kolom ini punya pasangan.
            partner = col.get("partner")
            has_partner = partner is not None
            origin_x = (col["x"] + partner["x"]) / 2 if has_partner else col["x"]
            raw_connectors.append(
                {
                    "from_id": col["id"],
                    "from_row": col["row"],
                    "from_x": origin_x,
                    # Kalau garis ditarik dari titik tengah pasangan, titik itu tidak berada
                    # di bawah kotak manapun — garis harus mulai dari tinggi garis pasangan
                    # (tengah kotak), bukan dari tepi bawah kotak, supaya tidak ada celah.
                    "has_partner": has_partner,
                    "to_row": col["child_groups"][0][0]["row"],
                    "kid_xs": [group[0]["x"] for group in col["child_groups"]],
                }
            )
        for group in col["child_groups"]:
            for c in group:
                walk(c)

    for r in roots:
        walk(r)

    pitch = BOX_W + COL_GAP
    width_px = MARGIN_X * 2 + cursor * pitch
    height_px = MARGIN_Y * 2 + (max_row + 1) * ROW_H

    def px_x(slot_x: float) -> float:
        return MARGIN_X + slot_x * pitch

    def px_y_center(row: int) -> float:
        return MARGIN_Y + row * ROW_H + BOX_H / 2

    svg_boxes = []
    for b in boxes:
        rec = by_id[b["id"]]
        nama = rec["nama_lengkap"] or rec["nama_panggilan"] or b["id"]
        # tahun diambil dari format tanggal apa pun (2019-03-14, 14/03/2019, ...)
        thn_lahir = tahun_dari(rec["tanggal_lahir"])
        thn_wafat = tahun_dari(rec["tanggal_wafat"])
        sudah_wafat = bool(str(rec["tanggal_wafat"]).strip())
        n_pasangan = len(_split_ids(rec["id_pasangan"]))
        gender = str(rec["jenis_kelamin"]).strip().upper()
        if n_pasangan > 1:
            kata = "beristri" if gender.startswith("L") else ("bersuami" if gender.startswith("P") else "menikah dgn")
            subtitle = f"{kata} {n_pasangan}"
        elif sudah_wafat:
            alm = "Alm." if gender.startswith("L") else ("Almh." if gender.startswith("P") else "Alm/Almh.")
            if thn_lahir and thn_wafat:
                subtitle = f"{alm} {thn_lahir}–{thn_wafat}"
            elif thn_wafat:
                subtitle = f"{alm}, w. {thn_wafat}"
            elif thn_lahir:  # tanggal wafat lupa / tidak diketahui
                subtitle = f"{alm}, l. {thn_lahir}"
            else:
                subtitle = alm
        elif thn_lahir:
            subtitle = f"lahir {thn_lahir}"
        else:
            subtitle = ""

        tooltip_lines = [nama, f"Generasi {b['row'] + 1} ({_row_label(b['row'])})"]
        if rec["cabang_keluarga"]:
            tooltip_lines.append(f"Cabang: {rec['cabang_keluarga']}")
        if rec["pekerjaan"]:
            tooltip_lines.append(str(rec["pekerjaan"]))

        bg, border = _row_color(b["row"])
        cx, cy = px_x(b["x"]), px_y_center(b["row"])
        svg_boxes.append(
            {
                "id": b["id"],
                "row": b["row"],
                "cx": cx,
                "cy": cy,
                "left": cx - BOX_W / 2,
                "top": cy - BOX_H / 2,
                "bg": bg,
                "border": border,
                "lines": _wrap_name(nama),
                "subtitle": subtitle,
                "wafat": sudah_wafat,
                "tooltip": "\n".join(tooltip_lines),
                "search": nama.lower(),
            }
        )

    box_by_id = {b["id"]: b for b in svg_boxes}

    ties = [
        {"a": box_by_id[a]["id"], "b": box_by_id[b_]["id"]}
        for a, b_ in marriage_ties
        if a in box_by_id and b_ in box_by_id
    ]

    gap = ROW_H - BOX_H
    connectors = []
    for c in raw_connectors:
        if c["from_id"] not in box_by_id:
            continue
        fb = box_by_id[c["from_id"]]
        bus_y = fb["top"] + BOX_H + gap * 0.5
        # Kalau garis mulai dari titik tengah pasangan (bukan dari kotak ini sendiri),
        # mulai dari tinggi garis pasangan (tengah kotak) supaya nyambung tanpa celah.
        from_y = fb["cy"] if c["has_partner"] else fb["top"] + BOX_H
        connectors.append(
            {
                "from_x": px_x(c["from_x"]),
                "from_y": from_y,
                "bus_y": bus_y,
                "kid_top_y": px_y_center(c["to_row"]) - BOX_H / 2,
                "kid_xs": [px_x(x) for x in c["kid_xs"]],
            }
        )

    separators = [MARGIN_Y + r * ROW_H - gap * 0.32 for r in range(1, max_row + 1)]

    legend = [
        {"color": _row_color(r)[0], "border": _row_color(r)[1], "label": _row_label(r)}
        for r in range(min(max_row + 1, len(ROW_PALETTE)))
    ]
    if max_row + 1 > len(ROW_PALETTE):
        legend.append({"color": "#d9d9d9", "border": "#6b6b6b", "label": f"Generasi {len(ROW_PALETTE) + 1}+"})

    return {
        "boxes": svg_boxes,
        "ties": ties,
        "connectors": connectors,
        "separators": separators,
        "width": width_px,
        "height": height_px,
        "legend": legend,
    }


def render_html(chart: dict, height: int = 720) -> str:
    toolbar_h = 56
    canvas_h = max(height - toolbar_h, 320)
    cw, ch = max(chart["width"], 400), max(chart["height"], 300)

    svg_parts: list[str] = []
    for sep_y in chart["separators"]:
        svg_parts.append(
            f'<line x1="0" y1="{sep_y:.1f}" x2="{cw:.1f}" y2="{sep_y:.1f}" class="sepline" />'
        )
    for conn in chart["connectors"]:
        fx, fy, bus_y = conn["from_x"], conn["from_y"], conn["bus_y"]
        kid_xs = conn["kid_xs"]
        svg_parts.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{fx:.1f}" y2="{bus_y:.1f}" class="connline" />')
        # Rentang garis mendatar harus mencakup fx juga (bukan cuma kid_xs) — kalau garis
        # ditarik dari titik tengah pasangan, fx bisa tidak sejajar dengan anak tunggalnya,
        # jadi tetap butuh garis mendatar penghubung meski anaknya cuma satu.
        span_lo, span_hi = min(kid_xs + [fx]), max(kid_xs + [fx])
        if span_hi > span_lo:
            svg_parts.append(
                f'<line x1="{span_lo:.1f}" y1="{bus_y:.1f}" x2="{span_hi:.1f}" y2="{bus_y:.1f}" class="connline" />'
            )
        for kx in kid_xs:
            svg_parts.append(
                f'<line x1="{kx:.1f}" y1="{bus_y:.1f}" x2="{kx:.1f}" y2="{conn["kid_top_y"]:.1f}" class="connline" />'
            )
    box_by_id_svg = {b["id"]: b for b in chart["boxes"]}
    boxes_by_row: dict[int, list[dict]] = {}
    for b in chart["boxes"]:
        boxes_by_row.setdefault(b["row"], []).append(b)

    for tie in chart["ties"]:
        a, b = tie["a"], tie["b"]
        ba, bb = box_by_id_svg[a], box_by_id_svg[b]
        lo, hi = (ba, bb) if ba["cx"] < bb["cx"] else (bb, ba)
        # Kalau ada kotak lain (bukan pasangan ini) yang berada persis di antara
        # keduanya pada baris yang sama, garis pasangan dibelokkan melengkung di
        # atas baris supaya tidak menembus kotak orang lain.
        obstructed = any(
            other["id"] not in (a, b) and lo["cx"] < other["cx"] < hi["cx"]
            for other in boxes_by_row.get(lo["row"], [])
        )
        if obstructed:
            arc_y = min(lo["top"], hi["top"]) - 18
            svg_parts.append(f'<line x1="{lo["cx"]:.1f}" y1="{lo["top"]:.1f}" x2="{lo["cx"]:.1f}" y2="{arc_y:.1f}" class="tieline" />')
            svg_parts.append(f'<line x1="{lo["cx"]:.1f}" y1="{arc_y:.1f}" x2="{hi["cx"]:.1f}" y2="{arc_y:.1f}" class="tieline" />')
            svg_parts.append(f'<line x1="{hi["cx"]:.1f}" y1="{arc_y:.1f}" x2="{hi["cx"]:.1f}" y2="{hi["top"]:.1f}" class="tieline" />')
        else:
            x1, x2 = lo["left"] + BOX_W, hi["left"]
            svg_parts.append(f'<line x1="{x1:.1f}" y1="{lo["cy"]:.1f}" x2="{x2:.1f}" y2="{hi["cy"]:.1f}" class="tieline" />')

    for b in chart["boxes"]:
        dash = ' stroke-dasharray="6,4"' if b["wafat"] else ""
        text_lines = []
        line_y = b["cy"] - (7 if len(b["lines"]) > 1 else 0) - (6 if b["subtitle"] else 0)
        for i, line in enumerate(b["lines"]):
            text_lines.append(
                f'<text x="{b["cx"]:.1f}" y="{line_y + i * 16:.1f}" class="nameline">{html.escape(line)}</text>'
            )
        if b["subtitle"]:
            sub_y = line_y + len(b["lines"]) * 16 + 3
            text_lines.append(
                f'<text x="{b["cx"]:.1f}" y="{sub_y:.1f}" class="subline">{html.escape(b["subtitle"])}</text>'
            )
        svg_parts.append(
            f'<g class="box" data-id="{html.escape(b["id"])}">'
            f'<rect x="{b["left"]:.1f}" y="{b["top"]:.1f}" width="{BOX_W}" height="{BOX_H}" rx="9" '
            f'fill="{b["bg"]}" stroke="{b["border"]}" stroke-width="2"{dash} />'
            f'<title>{html.escape(b["tooltip"])}</title>'
            + "".join(text_lines)
            + "</g>"
        )

    svg = (
        f'<svg id="chart-svg" width="{cw:.0f}" height="{ch:.0f}" viewBox="0 0 {cw:.0f} {ch:.0f}" '
        f'xmlns="http://www.w3.org/2000/svg">' + "".join(svg_parts) + "</svg>"
    )

    legend_html = "".join(
        f'<span class="legend-item"><span class="swatch" style="background:{item["color"]};'
        f'border-color:{item["border"]}"></span>{html.escape(item["label"])}</span>'
        for item in chart["legend"]
    )

    box_data = json.dumps([{"id": b["id"], "search": b["search"], "cx": b["cx"], "cy": b["cy"]} for b in chart["boxes"]])

    # Dibangun terpisah (bukan f-string) supaya kurung kurawal CSS/JS di dalamnya
    # tidak perlu di-escape ganda saat ditempel ke f-string utama di bawah.
    export_popup_js = r"""
  function openExportTab() {
    const svgEl = document.getElementById('chart-svg');
    const xml = new XMLSerializer().serializeToString(svgEl);
    const w = window.open('', '_blank');
    if (!w) {
      alert('Popup diblokir browser. Izinkan pop-up untuk situs ini lalu coba lagi.');
      return;
    }
    w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8" /><title>Bagan Silsilah Keluarga</title>
<style>
  body { margin:0; padding:24px; background:#fff; font-family:'Segoe UI', system-ui, sans-serif; }
  #toolbar { margin-bottom:16px; display:flex; gap:10px; }
  .ebtn { padding:8px 14px; border:1px solid #ced4da; border-radius:8px; background:#fff; cursor:pointer; font-size:14px; }
  .ebtn:hover { background:#f1f3f5; }
  #holder { overflow:auto; }
  @media print {
    #toolbar { display:none; }
    body { padding:0; }
  }
</style></head><body>
<div id="toolbar">
  <button class="ebtn" id="dl-png">⬇ Unduh sebagai PNG</button>
  <button class="ebtn" id="do-print">🖨 Cetak / Simpan sebagai PDF</button>
</div>
<div id="holder">${xml}</div>
<script>
  document.getElementById('do-print').addEventListener('click', () => window.print());
  document.getElementById('dl-png').addEventListener('click', () => {
    const svgEl2 = document.querySelector('#holder svg');
    const xml2 = new XMLSerializer().serializeToString(svgEl2);
    const svg64 = btoa(unescape(encodeURIComponent(xml2)));
    const img = new Image();
    img.onload = () => {
      const scale = 2;
      const canvasEl = document.createElement('canvas');
      canvasEl.width = img.width * scale;
      canvasEl.height = img.height * scale;
      const ctx = canvasEl.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvasEl.width, canvasEl.height);
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0);
      canvasEl.toBlob((blob) => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'pohon-keluarga.png';
        a.click();
      }, 'image/png');
    };
    img.src = 'data:image/svg+xml;base64,' + svg64;
  });
<\/script>
</body></html>`);
    w.document.close();
  }
"""

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{ margin: 0; padding: 0; background: #f8f9fa; font-family: 'Segoe UI', system-ui, sans-serif; }}
  #wrap {{
    border: 1px solid #e3e3e3; border-radius: 12px; overflow: hidden;
    background: #ffffff; box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  }}
  #toolbar {{
    height: {toolbar_h}px; box-sizing: border-box; display: flex; align-items: center;
    gap: 10px; padding: 0 12px; border-bottom: 1px solid #eee; flex-wrap: wrap;
  }}
  #search {{
    flex: 0 0 220px; padding: 6px 10px; border: 1px solid #ced4da; border-radius: 8px;
    font-size: 13px; outline: none;
  }}
  #search:focus {{ border-color: #6c8ebf; }}
  .btn {{
    border: 1px solid #ced4da; background: #fff; border-radius: 8px; padding: 6px 10px;
    font-size: 13px; cursor: pointer; color: #343a40;
  }}
  .btn:hover {{ background: #f1f3f5; }}
  #legend {{
    margin-left: auto; display: flex; align-items: center; gap: 10px; font-size: 12px;
    color: #495057; flex-wrap: wrap;
  }}
  .legend-item {{ display: flex; align-items: center; gap: 4px; white-space: nowrap; }}
  .swatch {{ width: 12px; height: 12px; border-radius: 3px; display: inline-block; border: 2px solid; }}
  #viewport {{
    position: relative; width: 100%; height: {canvas_h}px; overflow: hidden;
    cursor: grab; touch-action: none; background:
      repeating-linear-gradient(0deg, #fbfbfc, #fbfbfc 39px, #f3f4f5 40px),
      repeating-linear-gradient(90deg, #fbfbfc, #fbfbfc 39px, #f3f4f5 40px);
  }}
  #canvas {{ position: absolute; top: 0; left: 0; transform-origin: 0 0; }}
  .connline {{ stroke: #6c757d; stroke-width: 3; stroke-linecap: round; }}
  .tieline {{ stroke: #c9960a; stroke-width: 3.5; stroke-linecap: round; }}
  .sepline {{ stroke: #b5b5b5; stroke-width: 2; stroke-dasharray: 8,5; }}
  .box rect {{ transition: opacity .15s, stroke-width .15s; }}
  .box .nameline {{ font-size: 13px; font-weight: 700; fill: #1a1a1a; text-anchor: middle; }}
  .box .subline {{ font-size: 10.5px; font-style: italic; fill: #495057; text-anchor: middle; }}
  .box.dim rect {{ opacity: 0.25; }}
  .box.dim text {{ opacity: 0.3; }}
  .box.match rect {{ stroke-width: 3.5; }}
  #empty-msg {{
    position: absolute; display: none; background: #fff8e1; border: 1px solid #ffe08a;
    color: #7a5c00; padding: 6px 12px; border-radius: 8px; font-size: 13px;
    top: 50%; left: 50%; transform: translate(-50%, -50%);
  }}
</style>
</head>
<body>
<div id="wrap">
  <div id="toolbar">
    <input id="search" type="text" placeholder="\U0001F50D Cari nama di bagan..." />
    <button class="btn" id="btn-fit">↩ Tampilkan semua</button>
    <button class="btn" id="btn-export">⬇ Ekspor</button>
    <div id="legend">{legend_html}</div>
  </div>
  <div id="viewport">
    <div id="canvas">{svg}</div>
    <div id="empty-msg">Tidak ada nama yang cocok.</div>
  </div>
</div>
<script>
{export_popup_js}
  document.getElementById('btn-export').addEventListener('click', openExportTab);

  const viewport = document.getElementById('viewport');
  const canvas = document.getElementById('canvas');
  const emptyMsg = document.getElementById('empty-msg');
  const chartW = {cw:.1f}, chartH = {ch:.1f};
  let scale = 1, tx = 0, ty = 0;

  function applyTransform() {{
    canvas.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{scale}})`;
  }}

  function fitAll() {{
    const vw = viewport.clientWidth, vh = viewport.clientHeight;
    scale = Math.max(0.05, Math.min(vw / chartW, vh / chartH) * 0.94);
    tx = (vw - chartW * scale) / 2;
    ty = (vh - chartH * scale) / 2;
    applyTransform();
  }}

  let dragging = false, lastX = 0, lastY = 0;
  viewport.addEventListener('mousedown', e => {{ dragging = true; lastX = e.clientX; lastY = e.clientY; viewport.style.cursor = 'grabbing'; }});
  window.addEventListener('mouseup', () => {{ dragging = false; viewport.style.cursor = 'grab'; }});
  window.addEventListener('mousemove', e => {{
    if (!dragging) return;
    tx += e.clientX - lastX; ty += e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    applyTransform();
  }});
  viewport.addEventListener('wheel', e => {{
    e.preventDefault();
    const rect = viewport.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const delta = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    const newScale = Math.min(4, Math.max(0.05, scale * delta));
    tx = mx - (mx - tx) * (newScale / scale);
    ty = my - (my - ty) * (newScale / scale);
    scale = newScale;
    applyTransform();
  }}, {{ passive: false }});

  function touchDist(t) {{ const dx = t[0].clientX - t[1].clientX, dy = t[0].clientY - t[1].clientY; return Math.sqrt(dx*dx + dy*dy); }}
  let lastTouchDist = null;
  viewport.addEventListener('touchstart', e => {{
    if (e.touches.length === 1) {{ dragging = true; lastX = e.touches[0].clientX; lastY = e.touches[0].clientY; }}
    else if (e.touches.length === 2) {{ lastTouchDist = touchDist(e.touches); }}
  }}, {{ passive: false }});
  viewport.addEventListener('touchmove', e => {{
    e.preventDefault();
    if (e.touches.length === 1 && dragging) {{
      tx += e.touches[0].clientX - lastX; ty += e.touches[0].clientY - lastY;
      lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
      applyTransform();
    }} else if (e.touches.length === 2 && lastTouchDist) {{
      const d = touchDist(e.touches);
      const newScale = Math.min(4, Math.max(0.05, scale * (d / lastTouchDist)));
      const rect = viewport.getBoundingClientRect();
      const mx = (e.touches[0].clientX + e.touches[1].clientX) / 2 - rect.left;
      const my = (e.touches[0].clientY + e.touches[1].clientY) / 2 - rect.top;
      tx = mx - (mx - tx) * (newScale / scale);
      ty = my - (my - ty) * (newScale / scale);
      scale = newScale; lastTouchDist = d;
      applyTransform();
    }}
  }}, {{ passive: false }});
  viewport.addEventListener('touchend', () => {{ dragging = false; lastTouchDist = null; }});

  const boxData = {box_data};
  const groups = {{}};
  boxData.forEach(b => {{ groups[b.id] = canvas.querySelector('[data-id="' + b.id + '"]'); }});

  function resetHighlight() {{
    boxData.forEach(b => {{ const g = groups[b.id]; g.classList.remove('dim', 'match'); }});
    emptyMsg.style.display = 'none';
  }}

  function runSearch(q) {{
    if (!q) {{ resetHighlight(); return; }}
    const matches = [];
    boxData.forEach(b => {{
      const g = groups[b.id];
      const isMatch = b.search.includes(q);
      g.classList.toggle('match', isMatch);
      g.classList.toggle('dim', !isMatch);
      if (isMatch) matches.push(b);
    }});
    if (matches.length === 0) {{ emptyMsg.style.display = 'block'; return; }}
    emptyMsg.style.display = 'none';
    const xs = matches.map(m => m.cx), ys = matches.map(m => m.cy);
    const minx = Math.min(...xs), maxx = Math.max(...xs), miny = Math.min(...ys), maxy = Math.max(...ys);
    const vw = viewport.clientWidth, vh = viewport.clientHeight;
    const spanW = Math.max(maxx - minx, 200) + 260, spanH = Math.max(maxy - miny, 200) + 260;
    scale = Math.min(vw / spanW, vh / spanH, 1.5);
    tx = vw / 2 - ((minx + maxx) / 2) * scale;
    ty = vh / 2 - ((miny + maxy) / 2) * scale;
    applyTransform();
  }}

  let debounceTimer = null;
  document.getElementById('search').addEventListener('input', function () {{
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => runSearch(this.value.trim().toLowerCase()), 150);
  }});
  document.getElementById('btn-fit').addEventListener('click', () => {{
    document.getElementById('search').value = '';
    resetHighlight();
    fitAll();
  }});

  fitAll();
</script>
</body>
</html>"""
