"""
Lapisan data untuk aplikasi Pohon Keluarga.

Dua mode:
1. Mode Google Sheets — dipakai otomatis jika file .streamlit/secrets.toml
   berisi bagian [connections.gsheets] (lihat secrets.toml.example).
2. Mode Demo — jika secrets belum diisi, data dibaca/ditulis dari
   sample_data/contoh_data_keluarga.csv supaya aplikasi tetap bisa dicoba
   tanpa setup apa pun.

Skema kolom (satu baris = satu orang):
    id              -> kode unik, dibuat otomatis melanjutkan pola yang sudah
                       ada (mis. IML0853 -> IML0854; data demo memakai M0001)
    nama_lengkap    -> wajib diisi
    nama_panggilan  -> opsional
    jenis_kelamin   -> "L" atau "P"
    tanggal_lahir   -> format bebas, disarankan YYYY-MM-DD
    tanggal_wafat   -> kosongkan jika masih hidup; terisi = sudah wafat. Boleh
                       teks bebas (tanggal, tahun saja, "sekitar 1990-an"), atau
                       "Tidak diketahui" kalau tanggalnya lupa
    tempat_lahir    -> opsional
    pekerjaan       -> opsional
    foto_url        -> tautan gambar (mis. dari Google Drive/Google Photos)
    cerita          -> biografi / cerita singkat
    id_ayah         -> id milik ayah (kosong jika tidak diketahui)
    id_ibu          -> id milik ibu (kosong jika tidak diketahui)
    id_pasangan     -> id pasangan, pisahkan dengan koma jika lebih dari satu
    cabang_keluarga -> label bebas untuk mengelompokkan cabang keluarga
    kontak          -> opsional, no. HP / email
    nama_ayah       -> KETERANGAN saja: nama ayah yang tidak ada di silsilah
    nama_ibu           (mis. orang tua menantu). Tidak dipakai bagan maupun
                       pencarian hubungan; hanya tampil di profil & "bin/binti".

Sheet kedua "Pengumuman" (kelahiran, kematian, pernikahan, haul, walimatus
safar/haji, aqiqah) — satu baris = satu pengumuman:
    id                  -> kode unik, mis. PG0001 (dibuat otomatis)
    jenis               -> salah satu dari utils.pengumuman.JENIS_PENGUMUMAN
    tanggal_acara       -> format YYYY-MM-DD (diisi lewat date picker)
    judul               -> judul singkat pengumuman
    isi                 -> isi lengkap pengumuman (biasanya dari template)
    nama_terkait        -> nama orang yang menjadi subjek pengumuman
    id_terkait_anggota  -> id anggota terkait (opsional), pisahkan koma jika >1
    lokasi              -> tempat acara (opsional)
    dibuat_pada         -> stempel waktu saat pengumuman dibuat
"""
from __future__ import annotations

import base64
import html
import re
from pathlib import Path

import pandas as pd
import streamlit as st

SAMPLE_CSV = Path(__file__).resolve().parent.parent / "sample_data" / "contoh_data_keluarga.csv"
WORKSHEET_NAME = "Members"

COLUMNS = [
    "id",
    "nama_lengkap",
    "nama_panggilan",
    "jenis_kelamin",
    "tanggal_lahir",
    "tanggal_wafat",
    "tempat_lahir",
    "pekerjaan",
    "foto_url",
    "cerita",
    "id_ayah",
    "id_ibu",
    "id_pasangan",
    "cabang_keluarga",
    "kontak",
    # keterangan saja (bukan bagian silsilah), ditaruh di akhir supaya urutan
    # kolom lama di sheet tidak bergeser
    "nama_ayah",
    "nama_ibu",
]

# Isi kolom tanggal_wafat untuk anggota yang sudah wafat tapi tanggalnya lupa.
TANGGAL_WAFAT_LUPA = "Tidak diketahui"

# --- Pengumuman keluarga (kelahiran, kematian, pernikahan, haul, dst.) ---
SAMPLE_CSV_PENGUMUMAN = Path(__file__).resolve().parent.parent / "sample_data" / "contoh_pengumuman.csv"
WORKSHEET_NAME_PENGUMUMAN = "Pengumuman"

PENGUMUMAN_COLUMNS = [
    "id",
    "jenis",
    "tanggal_acara",
    "judul",
    "isi",
    "nama_terkait",
    "id_terkait_anggota",
    "lokasi",
    "dibuat_pada",
]


def using_gsheets() -> bool:
    """True jika secrets.toml sudah diisi dengan koneksi Google Sheets."""
    try:
        return "connections" in st.secrets and "gsheets" in st.secrets["connections"]
    except Exception:
        return False


# ---------------------------------------------------------------- Google Sheets
# Baca & tulis langsung lewat gspread (bukan st-gsheets-connection) karena:
# - penulisan harus mode RAW: mode USER_ENTERED membuat Google Sheets "mengetik
#   ulang" tiap sel, sehingga no. HP 0812.. jadi angka 812.. dan teks tanggal
#   diubah formatnya mengikuti locale spreadsheet;
# - penyimpanan perlu pengaman (lihat _write_sheet) supaya bacaan yang gagal
#   sesaat tidak berakhir dengan menimpa seluruh isi sheet.


@st.cache_resource(show_spinner=False)
def _spreadsheet():
    import gspread

    cfg = dict(st.secrets["connections"]["gsheets"])
    url = cfg.pop("spreadsheet")
    cfg.pop("worksheet", None)
    return gspread.service_account_from_dict(cfg).open_by_url(url)


def _a1(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def _read_sheet(name: str) -> pd.DataFrame:
    values = _spreadsheet().values_get(_a1(name)).get("values", [])
    if not values:
        return pd.DataFrame()
    header = [str(h).strip() for h in values[0]]
    width = len(header)
    rows = [(list(r) + [""] * width)[:width] for r in values[1:]]
    return pd.DataFrame(rows, columns=header, dtype=str)


@st.cache_data(ttl=300, show_spinner=False)  # cache 5 menit supaya hemat kuota API
def _read_sheet_cached(name: str) -> pd.DataFrame:
    return _read_sheet(name)


def _col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _write_sheet(name: str, df: pd.DataFrame, columns: list[str], deleted_ids=()) -> tuple[bool, str]:
    """Timpa isi sheet dengan `df`, tapi hanya kalau aman.

    Sebelum menulis, isi sheet saat ini dibaca ulang. Penyimpanan DITOLAK kalau:
    - bacaan itu gagal, atau
    - ada ID di sheet yang tidak ada di `df` dan tidak sengaja dihapus
      (tanda data yang dipegang aplikasi tidak lengkap/usang, mis. karena bacaan
      sebelumnya gagal atau ada orang lain yang baru mengubah sheet).
    Data baru ditulis lebih dulu, baru sisa baris lama dibersihkan, sehingga
    sheet tidak pernah sempat kosong.
    """
    sh = _spreadsheet()
    try:
        current = sh.values_get(_a1(name)).get("values", [])
    except Exception as e:
        return False, f"Gagal membaca sheet '{name}' sebelum menyimpan, jadi penyimpanan dibatalkan. Coba lagi sebentar. Detail: {e}"
    cur_ids = set()
    if current:
        header = [str(h).strip() for h in current[0]]
        if "id" in header:
            k = header.index("id")
            cur_ids = {str(r[k]).strip() for r in current[1:] if len(r) > k and str(r[k]).strip()}
    hilang = cur_ids - set(df["id"]) - set(deleted_ids)
    if hilang:
        contoh = ", ".join(sorted(hilang)[:5])
        return False, (
            f"Penyimpanan dibatalkan supaya tidak ada data yang terhapus: {len(hilang)} data di sheet "
            f"(mis. {contoh}) tidak ada di data yang sedang dibuka. Muat ulang halaman (F5), lalu ulangi."
        )
    body = [list(columns)] + df[columns].astype(str).values.tolist()
    try:
        ws = sh.worksheet(name)
        if ws.row_count < len(body):
            ws.add_rows(len(body) - ws.row_count + 50)
        if ws.col_count < len(columns):
            ws.add_cols(len(columns) - ws.col_count)
        sh.values_update(f"{_a1(name)}!A1", params={"valueInputOption": "RAW"}, body={"values": body})
        old_rows = len(current)
        old_cols = max((len(r) for r in current), default=0)
        if old_rows > len(body):
            sh.values_clear(f"{_a1(name)}!A{len(body) + 1}:{_col_letter(max(old_cols, len(columns)))}{old_rows}")
        if old_cols > len(columns):
            sh.values_clear(f"{_a1(name)}!{_col_letter(len(columns) + 1)}1:{_col_letter(old_cols)}{len(body)}")
    except Exception as e:
        return False, (
            "Gagal menyimpan ke Google Sheets. Pastikan akun layanan diberi akses "
            f"'Editor' (bukan hanya 'Viewer') pada spreadsheet. Detail: {e}"
        )
    # hasil baca di-cache (st.cache_data) -> bersihkan supaya halaman langsung
    # menampilkan data terbaru dan simpanan berikutnya tidak memakai data lama
    st.cache_data.clear()
    return True, "Data berhasil disimpan ke Google Sheets."


def _normalize(df: pd.DataFrame, columns: list[str] = COLUMNS) -> pd.DataFrame:
    if df is None:
        df = pd.DataFrame(columns=columns)
    df = df.copy()
    for col in columns:
        if col not in df.columns:
            df[col] = ""
    df = df[columns]
    df = df.dropna(how="all")
    df = df.fillna("").astype(str)
    df["id"] = df["id"].str.strip()
    df = df[df["id"] != ""]
    return df.reset_index(drop=True)


def _fetch(name: str, columns: list[str], csv: Path, force_refresh: bool) -> pd.DataFrame:
    """Baca satu sheet (atau CSV demo). Melempar exception kalau gagal."""
    if using_gsheets():
        df = _read_sheet(name) if force_refresh else _read_sheet_cached(name)
    else:
        df = pd.read_csv(csv, dtype=str) if csv.exists() else pd.DataFrame(columns=columns)
    return _normalize(df, columns)


def _load(name: str, columns: list[str], csv: Path, force_refresh: bool, strict: bool, label: str) -> pd.DataFrame:
    if using_gsheets():
        try:
            return _fetch(name, columns, csv, force_refresh)
        except Exception as e:
            st.error(
                f"Gagal membaca {label} dari Google Sheets. Pastikan sheet '{name}' ada dan "
                f"akun layanan sudah diberi akses. Detail: {e}"
            )
            if strict:
                st.info("Halaman ini dihentikan supaya tidak ada data yang tertimpa. Coba muat ulang (F5) sebentar lagi.")
                st.stop()
            return _normalize(pd.DataFrame(columns=columns), columns)
    return _fetch(name, columns, csv, force_refresh)


def _save_csv(df: pd.DataFrame, csv: Path) -> tuple[bool, str]:
    try:
        csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(csv, index=False)
        return True, "Data contoh (mode demo) berhasil disimpan. Hubungkan Google Sheets di secrets.toml agar data permanen."
    except Exception as e:
        return False, f"Gagal menyimpan data demo: {e}"


def load_data(force_refresh: bool = False, strict: bool = False) -> pd.DataFrame:
    """Ambil seluruh data anggota keluarga sebagai DataFrame.

    strict=True (dipakai halaman admin): kalau gagal dibaca, halaman dihentikan
    alih-alih melanjutkan dengan data kosong.
    """
    return _load(WORKSHEET_NAME, COLUMNS, SAMPLE_CSV, force_refresh, strict, "data anggota")


def save_data(df: pd.DataFrame, deleted_ids=()) -> tuple[bool, str]:
    """Simpan seluruh DataFrame anggota (menimpa data lama, dengan pengaman)."""
    df = _normalize(df)
    if using_gsheets():
        return _write_sheet(WORKSHEET_NAME, df, COLUMNS, deleted_ids)
    return _save_csv(df, SAMPLE_CSV)


def next_id(df: pd.DataFrame) -> str:
    """ID anggota berikutnya, melanjutkan pola ID yang paling banyak dipakai
    (mis. IML0853 -> IML0854, atau M0021 -> M0022 di data demo)."""
    per_prefix: dict[str, list[tuple[int, int]]] = {}
    for v in df["id"]:
        m = re.fullmatch(r"([A-Za-z]+)(\d+)", str(v).strip())
        if m:
            per_prefix.setdefault(m.group(1), []).append((int(m.group(2)), len(m.group(2))))
    if not per_prefix:
        return "M0001"
    prefix = max(per_prefix, key=lambda p: len(per_prefix[p]))
    width = max(w for _, w in per_prefix[prefix])
    n = max(num for num, _ in per_prefix[prefix]) + 1
    existing = {str(v).strip() for v in df["id"]}
    while f"{prefix}{n:0{width}d}" in existing:
        n += 1
    return f"{prefix}{n:0{width}d}"


def tahun_dari(teks) -> str:
    """Ambil tahun (4 digit) dari tanggal format apa pun: '2019-03-14',
    '14/03/2019', '14 Maret 2019', '2019' -> '2019'. Kosong kalau tidak ada."""
    m = re.search(r"(?<!\d)(\d{4})(?!\d)", str(teks or ""))
    return m.group(1) if m else ""


def split_ids(value) -> list[str]:
    return [v.strip() for v in str(value or "").split(",") if v.strip()]


def name_lookup(df: pd.DataFrame) -> dict[str, str]:
    """Peta id -> nama tampilan untuk dropdown & label.

    Nama yang kembar diberi keterangan orang tua (atau pasangan / cabang),
    dan kalau masih kembar juga, ditambah ID-nya, supaya setiap orang bisa
    dibedakan di daftar pilihan.
    """
    rec = df.to_dict("records")
    nama = {r["id"]: (r["nama_lengkap"] or r["nama_panggilan"] or r["id"]) for r in rec}
    out = {}
    for r in rec:
        th = tahun_dari(r["tanggal_lahir"])
        out[r["id"]] = f"{nama[r['id']]} ({th})" if th else nama[r["id"]]
    hitung = pd.Series(list(out.values())).value_counts()
    for r in rec:
        if hitung.get(out[r["id"]], 0) <= 1:
            continue
        ortu = [nama[p] for p in (r["id_ayah"], r["id_ibu"]) if p in nama] or [
            t.strip() for t in (r["nama_ayah"], r["nama_ibu"]) if str(t).strip()
        ]
        pas = [nama[s] for s in split_ids(r["id_pasangan"]) if s in nama]
        if ortu:
            out[r["id"]] += " — anak " + " & ".join(ortu)
        elif pas:
            out[r["id"]] += " — pasangan " + pas[0]
        elif r["cabang_keluarga"]:
            out[r["id"]] += " — " + r["cabang_keluarga"]
    hitung = pd.Series(list(out.values())).value_counts()
    return {i: (f"{lab} [{i}]" if hitung.get(lab, 0) > 1 else lab) for i, lab in out.items()}


def nama_ortu(row, nama_by_id: dict[str, str]) -> tuple[str, str]:
    """(nama ayah, nama ibu) untuk ditampilkan: dari silsilah kalau tercatat,
    kalau tidak dari kolom keterangan nama_ayah / nama_ibu."""
    ayah = nama_by_id.get(row["id_ayah"]) or str(row.get("nama_ayah", "") or "").strip()
    ibu = nama_by_id.get(row["id_ibu"]) or str(row.get("nama_ibu", "") or "").strip()
    return ayah, ibu


def set_spouses(df: pd.DataFrame, pid: str, pasangan: list[str]) -> pd.DataFrame:
    """Atur pasangan `pid` dan jaga supaya tercatat di KEDUA sisi: pasangan baru
    ikut mencatat `pid`, pasangan yang dilepas tidak lagi mencatat `pid`."""
    df = df.copy()
    ids = set(df["id"])
    baru = [s for s in dict.fromkeys(pasangan) if s and s != pid and s in ids]
    idx = df.index[df["id"] == pid]
    lama = set(split_ids(df.at[idx[0], "id_pasangan"])) if len(idx) else set()
    df.loc[idx, "id_pasangan"] = ",".join(baru)
    # semua pasangan (bukan hanya yang baru) dipastikan mencatat balik, karena
    # kolom id_pasangan orang ini bisa saja sudah diisi sebelum fungsi ini dipanggil
    for s in baru:
        j = df.index[df["id"] == s][0]
        daftar = split_ids(df.at[j, "id_pasangan"])
        if pid not in daftar:
            df.at[j, "id_pasangan"] = ",".join(daftar + [pid])
    for s in lama - set(baru):
        j = df.index[df["id"] == s]
        if len(j):
            df.at[j[0], "id_pasangan"] = ",".join(x for x in split_ids(df.at[j[0], "id_pasangan"]) if x != pid)
    return df


def remove_member_refs(df: pd.DataFrame, pid: str) -> pd.DataFrame:
    """Lepas semua tautan ke `pid` (dipakai saat menghapus anggota): dihapus dari
    daftar pasangan orang lain, dan kolom ayah/ibu anak-anaknya dikosongkan."""
    df = df.copy()
    df["id_pasangan"] = df["id_pasangan"].map(lambda v: ",".join(x for x in split_ids(v) if x != pid))
    for kolom in ("id_ayah", "id_ibu"):
        df.loc[df[kolom].astype(str).str.strip() == pid, kolom] = ""
    return df


def remove_announcement_refs(pid: str) -> tuple[int, str]:
    """Lepas `pid` dari kolom id_terkait_anggota semua pengumuman.

    Mengembalikan (jumlah pengumuman yang dibersihkan, pesan galat atau "").
    Isi pengumuman (teks, nama) tidak diubah.
    """
    try:
        dfp = _fetch(WORKSHEET_NAME_PENGUMUMAN, PENGUMUMAN_COLUMNS, SAMPLE_CSV_PENGUMUMAN, force_refresh=True)
    except Exception as e:
        return 0, f"gagal membaca pengumuman: {e}"
    kena = dfp["id_terkait_anggota"].map(lambda v: pid in split_ids(v))
    if not kena.any():
        return 0, ""
    dfp.loc[kena, "id_terkait_anggota"] = dfp.loc[kena, "id_terkait_anggota"].map(
        lambda v: ",".join(x for x in split_ids(v) if x != pid)
    )
    ok, pesan = save_announcements(dfp)
    return (int(kena.sum()), "") if ok else (0, pesan)


def photo_or_placeholder(url: str, nama: str) -> str:
    """Tautan foto, atau gambar inisial nama kalau belum ada foto.

    Gambar inisial dibuat langsung (SVG data URI), tidak diunduh dari internet,
    supaya daftar berisi ratusan orang tetap ringan dibuka di HP.
    """
    if url and str(url).strip():
        return str(url).strip()
    huruf = html.escape((nama or "?").strip()[:1].upper() or "?")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300" viewBox="0 0 300 300">'
        '<rect width="300" height="300" fill="#e9ecef"/>'
        '<text x="150" y="150" dy=".35em" text-anchor="middle" font-family="Arial, sans-serif" '
        f'font-size="140" fill="#495057">{huruf}</text></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def load_announcements(force_refresh: bool = False, strict: bool = False) -> pd.DataFrame:
    """Ambil seluruh data pengumuman keluarga sebagai DataFrame."""
    return _load(WORKSHEET_NAME_PENGUMUMAN, PENGUMUMAN_COLUMNS, SAMPLE_CSV_PENGUMUMAN,
                 force_refresh, strict, "data pengumuman")


def save_announcements(df: pd.DataFrame, deleted_ids=()) -> tuple[bool, str]:
    """Simpan seluruh DataFrame pengumuman (menimpa data lama, dengan pengaman)."""
    df = _normalize(df, PENGUMUMAN_COLUMNS)
    if using_gsheets():
        ok, pesan = _write_sheet(WORKSHEET_NAME_PENGUMUMAN, df, PENGUMUMAN_COLUMNS, deleted_ids)
        return ok, ("Pengumuman berhasil disimpan ke Google Sheets." if ok else pesan)
    return _save_csv(df, SAMPLE_CSV_PENGUMUMAN)


def next_announcement_id(df: pd.DataFrame) -> str:
    nums = []
    for v in df["id"]:
        v = str(v).strip()
        if v.startswith("PG") and v[2:].isdigit():
            nums.append(int(v[2:]))
    n = (max(nums) + 1) if nums else 1
    return f"PG{n:04d}"
