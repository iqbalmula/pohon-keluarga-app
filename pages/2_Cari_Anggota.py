import re

import streamlit as st

from utils import sheets

st.set_page_config(page_title="Cari Anggota", page_icon="🔍", layout="wide")
st.title("🔍 Cari Anggota Keluarga")

df = sheets.load_data()

if df.empty:
    st.warning("Belum ada data anggota keluarga. Tambahkan lewat menu **Tambah / Edit Anggota**.")
    st.stop()

col_a, col_b, col_c = st.columns([2, 1, 1])
with col_a:
    kata_kunci = st.text_input("Cari berdasarkan nama", placeholder="mis. Wirjono, Andi, ...")
with col_b:
    cabang_list = sorted([c for c in df["cabang_keluarga"].unique() if c])
    cabang_pilih = st.multiselect("Cabang keluarga", cabang_list)
with col_c:
    status_pilih = st.selectbox("Status", ["Semua", "Masih hidup", "Sudah wafat"])

hasil = df.copy()
if kata_kunci:
    kk = kata_kunci.strip().lower()
    # regex=False: tanda baca seperti ( ? + . dicari apa adanya, tidak bikin error
    hasil = hasil[
        hasil["nama_lengkap"].str.lower().str.contains(kk, regex=False)
        | hasil["nama_panggilan"].str.lower().str.contains(kk, regex=False)
    ]
if cabang_pilih:
    hasil = hasil[hasil["cabang_keluarga"].isin(cabang_pilih)]
if status_pilih == "Masih hidup":
    hasil = hasil[hasil["tanggal_wafat"] == ""]
elif status_pilih == "Sudah wafat":
    hasil = hasil[hasil["tanggal_wafat"] != ""]

# Daftar ditampilkan bertahap (25 orang dulu) supaya halaman tetap ringan di HP;
# batasnya kembali ke awal setiap kali kata kunci / filter diubah.
PER_HALAMAN = 25
filter_sekarang = (kata_kunci.strip().lower(), tuple(cabang_pilih), status_pilih)
if st.session_state.get("cari_filter") != filter_sekarang:
    st.session_state["cari_filter"] = filter_sekarang
    st.session_state["cari_batas"] = PER_HALAMAN
batas = st.session_state.get("cari_batas", PER_HALAMAN)

tampil = hasil.sort_values("nama_lengkap").head(batas)
nama_by_id = {i: (nl or np_) for i, nl, np_ in zip(df["id"], df["nama_lengkap"], df["nama_panggilan"])}


def dengan_bin(row) -> str:
    """'**Nama** bin/binti Ayah' supaya nasabnya jelas (mis. untuk doa/tahlil
    almarhum/ah); untuk menantu dipakai keterangan nama ayah. 'anak dari' kalau
    jenis kelamin belum diisi; tidak ditambah
    kalau ayah belum tercatat atau namanya sudah memuat bin/binti."""
    nama = row["nama_lengkap"] or row["nama_panggilan"]
    ayah, _ = sheets.nama_ortu(row, nama_by_id)  # dari silsilah, atau keterangan nama_ayah
    if not ayah or re.search(r"\b(bin|binti)\b", nama, re.IGNORECASE):
        return f"**{nama}**"
    jk = str(row["jenis_kelamin"]).strip().upper()
    kata = "bin" if jk.startswith("L") else ("binti" if jk.startswith("P") else "anak dari")
    return f"**{nama}** {kata} {ayah}"

keterangan = f"Ditemukan {len(hasil)} orang."
if len(hasil) > len(tampil):
    keterangan += f" Ditampilkan {len(tampil)} dulu; ketik nama untuk mempersempit pencarian."
st.caption(keterangan)
st.markdown("---")

if hasil.empty:
    st.info("Tidak ada anggota yang cocok. Coba ubah kata kunci atau filter.")
else:
    for _, row in tampil.iterrows():
        c1, c2, c3 = st.columns([1, 4, 1])
        with c1:
            st.image(sheets.photo_or_placeholder(row["foto_url"], row["nama_lengkap"]), width=64)
        with c2:
            th_lahir = sheets.tahun_dari(row["tanggal_lahir"])
            wafat_teks = row["tanggal_wafat"]
            th_wafat = sheets.tahun_dari(wafat_teks)
            lahir_dulu = f"lahir {th_lahir} · " if th_lahir else ""
            if not wafat_teks:
                sub = f"lahir {th_lahir or '?'}"
            elif th_wafat and re.fullmatch(r"[\d\s/.\-]+", wafat_teks):  # tanggal biasa
                sub = f"{th_lahir}–{th_wafat}" if th_lahir else f"wafat {th_wafat}"
            elif wafat_teks == sheets.TANGGAL_WAFAT_LUPA:
                sub = lahir_dulu + "sudah wafat"
            else:  # perkiraan, mis. "sekitar 1990-an": tampilkan apa adanya
                sub = lahir_dulu + f"wafat {wafat_teks}"
            cabang = f" · {row['cabang_keluarga']}" if row["cabang_keluarga"] else ""
            st.markdown(f"{dengan_bin(row)}  \n{sub}{cabang}")
        with c3:
            if st.button("Lihat profil", key=f"lihat_{row['id']}", width="stretch"):
                st.session_state["selected_id"] = row["id"]
                st.switch_page("pages/3_Detail_Anggota.py")
        st.divider()

    sisa = len(hasil) - len(tampil)
    if sisa > 0:
        if st.button(
            f"⬇️ Tampilkan {min(PER_HALAMAN, sisa)} orang lagi (masih ada {sisa})",
            key="cari_lagi",
            width="stretch",
        ):
            st.session_state["cari_batas"] = batas + PER_HALAMAN
            st.rerun()
