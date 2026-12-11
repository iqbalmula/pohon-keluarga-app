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
    tanggal_wafat   -> kosongkan jika masih hidup
    tempat_lahir    -> opsional
    pekerjaan       -> opsional
    foto_url        -> tautan gambar (mis. dari Google Drive/Google Photos)
    cerita          -> biografi / cerita singkat
    id_ayah         -> id milik ayah (kosong jika tidak diketahui)
    id_ibu          -> id milik ibu (kosong jika tidak diketahui)
    id_pasangan     -> id pasangan, pisahkan dengan koma jika lebih dari satu
    cabang_keluarga -> label bebas untuk mengelompokkan cabang keluarga
    kontak          -> opsional, no. HP / email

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
]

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


@st.cache_resource(show_spinner=False)
def _connection():
    from streamlit_gsheets import GSheetsConnection

    return st.connection("gsheets", type=GSheetsConnection)


def _normalize(df: pd.DataFrame, columns: list[str] = COLUMNS) -> pd.DataFrame:
    if df is None:
        df = pd.DataFrame(columns=columns)
    df = df.copy()
    for col in columns:
        if col not in df.columns:
            df[col] = ""
    df = df[columns]
    df = df.dropna(how="all")
    df = df.fillna("")
    df["id"] = df["id"].astype(str).str.strip()
    df = df[df["id"] != ""]
    return df.reset_index(drop=True)


def load_data(force_refresh: bool = False) -> pd.DataFrame:
    """Ambil seluruh data anggota keluarga sebagai DataFrame."""
    if using_gsheets():
        conn = _connection()
        ttl = 0 if force_refresh else 300  # cache 5 menit supaya hemat kuota API
        try:
            df = conn.read(worksheet=WORKSHEET_NAME, ttl=ttl)
        except Exception as e:
            st.error(
                "Gagal membaca data dari Google Sheets. Pastikan nama sheet "
                f"'{WORKSHEET_NAME}' ada dan akun layanan sudah diberi akses. Detail: {e}"
            )
            df = pd.DataFrame(columns=COLUMNS)
        return _normalize(df)

    if SAMPLE_CSV.exists():
        df = pd.read_csv(SAMPLE_CSV, dtype=str)
    else:
        df = pd.DataFrame(columns=COLUMNS)
    return _normalize(df)


def save_data(df: pd.DataFrame) -> tuple[bool, str]:
    """Simpan seluruh DataFrame (menimpa data lama)."""
    df = _normalize(df)
    if using_gsheets():
        try:
            conn = _connection()
            conn.update(worksheet=WORKSHEET_NAME, data=df)
            # Hasil baca sheet di-cache lewat st.cache_data (bukan cache_resource),
            # jadi harus dibersihkan supaya halaman langsung menampilkan data terbaru
            # dan simpanan berikutnya tidak memakai data lama.
            st.cache_data.clear()
            return True, "Data berhasil disimpan ke Google Sheets."
        except Exception as e:
            return False, (
                "Gagal menyimpan ke Google Sheets. Pastikan akun layanan diberi akses "
                f"'Editor' (bukan hanya 'Viewer') pada spreadsheet. Detail: {e}"
            )
    try:
        SAMPLE_CSV.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(SAMPLE_CSV, index=False)
        return True, "Data contoh (mode demo) berhasil disimpan. Hubungkan Google Sheets di secrets.toml agar data permanen."
    except Exception as e:
        return False, f"Gagal menyimpan data demo: {e}"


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


def name_lookup(df: pd.DataFrame) -> dict[str, str]:
    """Peta id -> nama tampilan, untuk dropdown & label."""
    out = {}
    for _, row in df.iterrows():
        nama = row["nama_lengkap"] or row["nama_panggilan"] or row["id"]
        tahun = str(row["tanggal_lahir"])[:4] if row["tanggal_lahir"] else ""
        out[row["id"]] = f"{nama} ({tahun})" if tahun else nama
    return out


def photo_or_placeholder(url: str, nama: str) -> str:
    if url and str(url).strip():
        return str(url).strip()
    huruf = (nama or "?").strip()[:1].upper() or "?"
    return f"https://placehold.co/300x300/e9ecef/495057?text={huruf}"


def load_announcements(force_refresh: bool = False) -> pd.DataFrame:
    """Ambil seluruh data pengumuman keluarga sebagai DataFrame."""
    if using_gsheets():
        conn = _connection()
        ttl = 0 if force_refresh else 300
        try:
            df = conn.read(worksheet=WORKSHEET_NAME_PENGUMUMAN, ttl=ttl)
        except Exception as e:
            st.error(
                "Gagal membaca data pengumuman dari Google Sheets. Pastikan sheet "
                f"'{WORKSHEET_NAME_PENGUMUMAN}' ada dan akun layanan sudah diberi akses. Detail: {e}"
            )
            df = pd.DataFrame(columns=PENGUMUMAN_COLUMNS)
        return _normalize(df, PENGUMUMAN_COLUMNS)

    if SAMPLE_CSV_PENGUMUMAN.exists():
        df = pd.read_csv(SAMPLE_CSV_PENGUMUMAN, dtype=str)
    else:
        df = pd.DataFrame(columns=PENGUMUMAN_COLUMNS)
    return _normalize(df, PENGUMUMAN_COLUMNS)


def save_announcements(df: pd.DataFrame) -> tuple[bool, str]:
    """Simpan seluruh DataFrame pengumuman (menimpa data lama)."""
    df = _normalize(df, PENGUMUMAN_COLUMNS)
    if using_gsheets():
        try:
            conn = _connection()
            conn.update(worksheet=WORKSHEET_NAME_PENGUMUMAN, data=df)
            st.cache_data.clear()  # lihat catatan di save_data()
            return True, "Pengumuman berhasil disimpan ke Google Sheets."
        except Exception as e:
            return False, (
                "Gagal menyimpan ke Google Sheets. Pastikan akun layanan diberi akses "
                f"'Editor' (bukan hanya 'Viewer') pada spreadsheet. Detail: {e}"
            )
    try:
        SAMPLE_CSV_PENGUMUMAN.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(SAMPLE_CSV_PENGUMUMAN, index=False)
        return True, "Data contoh (mode demo) berhasil disimpan. Hubungkan Google Sheets di secrets.toml agar data permanen."
    except Exception as e:
        return False, f"Gagal menyimpan data demo: {e}"


def next_announcement_id(df: pd.DataFrame) -> str:
    nums = []
    for v in df["id"]:
        v = str(v).strip()
        if v.startswith("PG") and v[2:].isdigit():
            nums.append(int(v[2:]))
    n = (max(nums) + 1) if nums else 1
    return f"PG{n:04d}"
