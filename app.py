"""Halaman utama (Home) aplikasi Pohon Keluarga.

Struktur aplikasi (multipage bawaan Streamlit):
    app.py                              -> halaman ini (Beranda)
    pages/1_Pohon_Keluarga.py           -> visualisasi pohon interaktif
    pages/2_Cari_Anggota.py             -> pencarian & filter anggota
    pages/3_Detail_Anggota.py           -> profil lengkap satu anggota
    pages/4_Tambah_Edit_Anggota.py      -> form input (perlu kata sandi admin)
    pages/5_Pengumuman.py               -> pengumuman keluarga (kelahiran, kematian, dst.)
    pages/6_Hubungan_Keluarga.py        -> cari hubungan kekerabatan antara dua anggota

Catatan: nama file sengaja TIDAK memakai emoji (walau tampilannya tetap
memakai emoji lewat parameter icon=/page_icon=) karena beberapa alat ekstrak
zip bawaan Windows gagal menangani nama file berisi emoji dan menimbulkan
error semacam "0x80004005".
"""
import pandas as pd
import streamlit as st

from utils import pengumuman, sheets

st.set_page_config(page_title="Pohon Keluarga", page_icon="🌳", layout="wide")

st.title("🌳 Pohon Keluarga")
st.write(
    "Selamat datang di situs silsilah keluarga kita. Gunakan menu di sidebar kiri "
    "untuk menjelajahi pohon keluarga, mencari anggota, melihat profil lengkap, "
    "atau menambahkan anggota baru."
)

df = sheets.load_data()

if sheets.using_gsheets():
    st.caption("📊 Terhubung ke Google Sheets sebagai sumber data.")
else:
    st.info(
        "ℹ️ Aplikasi ini sedang berjalan dalam **mode demo** memakai data contoh "
        "(belum terhubung ke Google Sheets). Lihat `README.md` untuk panduan "
        "menghubungkan spreadsheet Anda sendiri secara gratis."
    )

col1, col2, col3, col4 = st.columns(4)
col1.metric("Jumlah anggota", len(df))
if not df.empty:
    from utils.tree_builder import compute_generations

    generasi = compute_generations(df)
    col2.metric("Jumlah generasi", (max(generasi.values()) + 1) if generasi else 0)
else:
    col2.metric("Jumlah generasi", 0)
col3.metric("Masih hidup", int((df["tanggal_wafat"] == "").sum()) if not df.empty else 0)
jumlah_cabang = df.loc[df["cabang_keluarga"] != "", "cabang_keluarga"].nunique() if not df.empty else 0
col4.metric("Cabang keluarga", jumlah_cabang)

st.markdown("---")
st.subheader("Mulai dari mana?")
c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    st.page_link("pages/1_Pohon_Keluarga.py", label="Lihat Pohon Keluarga", icon="🌳")
with c2:
    st.page_link("pages/2_Cari_Anggota.py", label="Cari Anggota", icon="🔍")
with c3:
    st.page_link("pages/3_Detail_Anggota.py", label="Lihat Profil", icon="👤")
with c4:
    st.page_link("pages/4_Tambah_Edit_Anggota.py", label="Tambah / Edit Data", icon="➕")
with c5:
    st.page_link("pages/5_Pengumuman.py", label="Pengumuman", icon="📢")
with c6:
    st.page_link("pages/6_Hubungan_Keluarga.py", label="Cari Hubungan", icon="🔗")

st.markdown("---")
st.subheader("📢 Pengumuman terbaru")

df_p = sheets.load_announcements()
if df_p.empty:
    st.caption("Belum ada pengumuman.")
else:
    df_p["_tgl"] = pd.to_datetime(df_p["tanggal_acara"], errors="coerce")
    terbaru = df_p.sort_values("_tgl", ascending=False, na_position="last").head(3)
    for _, row in terbaru.iterrows():
        icon = pengumuman.jenis_icon(row["jenis"])
        label = pengumuman.jenis_label(row["jenis"])
        with st.container(border=True):
            cc1, cc2 = st.columns([4, 1])
            with cc1:
                st.markdown(f"**{icon} {label} — {row['judul'] or row['nama_terkait']}**")
            with cc2:
                st.caption(row["tanggal_acara"] or "-")
    st.page_link("pages/5_Pengumuman.py", label="Lihat semua pengumuman", icon="📢")
