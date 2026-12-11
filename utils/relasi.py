"""
Pencari hubungan kekerabatan antara dua anggota keluarga (mis. "A itu apanya B?").

Cara kerja singkat: telusuri garis keturunan (id_ayah/id_ibu) ke atas dari
kedua orang untuk menemukan leluhur bersama TERDEKAT (LCA — lowest common
ancestor). Jarak generasi masing-masing orang ke leluhur itu (dx, dy)
menentukan istilah kekerabatannya (anak, cucu, paman/bibi, sepupu, dst).
Kalau tidak ada hubungan darah langsung, dicoba juga satu langkah lewat
pernikahan (pasangan salah satu pihak) untuk mendeteksi hubungan ipar/besan.
"""
from __future__ import annotations

from collections import deque

import pandas as pd


def _split_ids(value: str) -> list[str]:
    if not value:
        return []
    return [v.strip() for v in str(value).split(",") if v.strip()]


def _build_graph(df: pd.DataFrame):
    ids = set(df["id"])
    by_id = {r["id"]: r for r in df.to_dict("records")}
    parents_of: dict[str, list[str]] = {}
    spouses_of: dict[str, list[str]] = {pid: [] for pid in ids}
    for pid, r in by_id.items():
        parents_of[pid] = [x for x in [r["id_ayah"], r["id_ibu"]] if x in ids]
        for s in _split_ids(r["id_pasangan"]):
            if s not in ids:
                continue
            if s not in spouses_of[pid]:
                spouses_of[pid].append(s)
            if pid not in spouses_of.setdefault(s, []):
                spouses_of[s].append(pid)
    return by_id, parents_of, spouses_of


def _ancestor_depths(pid: str, parents_of: dict[str, list[str]]) -> dict[str, int]:
    """id -> jarak generasi terdekat ke atas dari pid (pid sendiri berjarak 0)."""
    depths = {pid: 0}
    dq = deque([pid])
    while dq:
        cur = dq.popleft()
        for p in parents_of.get(cur, []):
            nd = depths[cur] + 1
            if p not in depths or nd < depths[p]:
                depths[p] = nd
                dq.append(p)
    return depths


def _descendant_term(depth: int, gender: str) -> str:
    if depth == 1:
        if gender.startswith("L"):
            return "Anak laki-laki"
        if gender.startswith("P"):
            return "Anak perempuan"
        return "Anak"
    label = {2: "Cucu", 3: "Cicit", 4: "Piut", 5: "Anggas"}.get(depth)
    return label or f"keturunan generasi ke-{depth}"


def _ancestor_term(depth: int, gender: str) -> str:
    if depth == 1:
        if gender.startswith("L"):
            return "Ayah"
        if gender.startswith("P"):
            return "Ibu"
        return "Orang tua"
    if depth == 2:
        if gender.startswith("L"):
            return "Kakek"
        if gender.startswith("P"):
            return "Nenek"
        return "Kakek/Nenek"
    label = {3: "Buyut", 4: "Canggah", 5: "Wareng"}.get(depth)
    return label or f"leluhur generasi ke-{depth}"


def _blood_label(dx: int, dy: int, num_lca: int, gender_y: str) -> str:
    """Label hubungan Y terhadap X ("Y adalah ___ dari X"), dengan X berjarak
    dx generasi dan Y berjarak dy generasi dari leluhur bersama terdekat."""
    if dy == 0:
        return _ancestor_term(dx, gender_y)
    if dx == 0:
        return _descendant_term(dy, gender_y)
    if dx == 1 and dy == 1:
        return "Saudara kandung" if num_lca == 2 else "Saudara tiri (beda ayah/ibu)"

    removed = abs(dx - dy)  # selisih jarak generasi ke leluhur bersama

    if removed == 0:
        tingkat = dx - 1
        return "Sepupu" if tingkat == 1 else f"Sepupu tingkat {tingkat}"

    # Salah satu pihak satu (atau lebih) generasi lebih muda dari yang lain,
    # meski leluhur bersamanya baru ketemu lewat sepupu (bukan saudara
    # langsung). Dalam percakapan sehari-hari orang Indonesia tetap
    # menyebutnya paman/bibi & keponakan, bukan "sepupu berjenjang" —
    # jadi istilah yang sama dipakai berapa pun tingkat sepupunya, dan
    # baru ditambah keterangan generasi kalau jaraknya lebih dari 1.
    if dy > dx:
        label = "Keponakan"
    else:
        label = "Paman" if gender_y.startswith("L") else ("Bibi" if gender_y.startswith("P") else "Paman/Bibi")
    return label if removed == 1 else f"{label} (generasi ke-{removed})"


def _find_blood_relation(x_id: str, y_id: str, parents_of: dict, by_id: dict) -> dict | None:
    depths_x = _ancestor_depths(x_id, parents_of)
    depths_y = _ancestor_depths(y_id, parents_of)
    common = set(depths_x) & set(depths_y)
    if not common:
        return None
    best_total = min(depths_x[c] + depths_y[c] for c in common)
    best_lcas = [c for c in common if depths_x[c] + depths_y[c] == best_total]
    dx, dy = depths_x[best_lcas[0]], depths_y[best_lcas[0]]
    num_lca = len(best_lcas)
    gender_x = str(by_id[x_id]["jenis_kelamin"]).strip().upper()
    gender_y = str(by_id[y_id]["jenis_kelamin"]).strip().upper()
    return {
        "dx": dx,
        "dy": dy,
        "num_lca": num_lca,
        "lca_ids": best_lcas,
        "y_rel_to_x": _blood_label(dx, dy, num_lca, gender_y),  # "y adalah ___ dari x"
        "x_rel_to_y": _blood_label(dy, dx, num_lca, gender_x),  # "x adalah ___ dari y"
    }


def find_relationship(df: pd.DataFrame, id_a: str, id_b: str) -> dict:
    """Cari hubungan kekerabatan antara dua anggota (id_a, id_b).

    Mengembalikan dict dengan key "kind" salah satu dari:
    "self", "spouse", "blood", "in_law", "none" — lihat pemakaiannya di
    pages/6_Hubungan_Keluarga.py.
    """
    by_id, parents_of, spouses_of = _build_graph(df)

    if id_a == id_b:
        return {"kind": "self"}

    if id_b in spouses_of.get(id_a, []):
        result = {"kind": "spouse"}
        blood = _find_blood_relation(id_a, id_b, parents_of, by_id)
        if blood:
            result["blood"] = blood
        return result

    blood = _find_blood_relation(id_a, id_b, parents_of, by_id)
    if blood:
        return {"kind": "blood", "blood": blood}

    # Tidak ada hubungan darah langsung — coba satu langkah lewat pernikahan
    # (pasangan dari A, atau pasangan dari B) untuk mendeteksi ipar/besan/mertua.
    for sp in spouses_of.get(id_a, []):
        rel = _find_blood_relation(sp, id_b, parents_of, by_id)
        if rel:
            return {"kind": "in_law", "via": "a", "spouse_id": sp, "blood": rel}
    for sp in spouses_of.get(id_b, []):
        rel = _find_blood_relation(id_a, sp, parents_of, by_id)
        if rel:
            return {"kind": "in_law", "via": "b", "spouse_id": sp, "blood": rel}

    return {"kind": "none"}
