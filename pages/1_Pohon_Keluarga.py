import streamlit as st

from utils import sheets
from utils.tree_builder import build_chart, compute_generations, render_html

st.set_page_config(page_title="Pohon Keluarga", page_icon="🌳", layout="wide")
st.title("🌳 Pohon Keluarga")

with st.expander("ℹ️ Cara membaca & menggunakan bagan ini", expanded=False):
    st.markdown(
        "- Setiap kotak = satu orang. **Warna kotak menandakan generasi** (Leluhur, Anak, Cucu, "
        "Cicit, Piut, Anggas, dst.) — lihat legenda di pojok kanan atas bagan.\n"
        "- Garis lurus kuning tebal menghubungkan **pasangan suami-istri**; garis siku abu-abu "
        "menghubungkan **orang tua ke anak-anaknya**.\n"
        "- Kotak dengan garis **putus-putus** menandakan anggota yang **sudah wafat**.\n"
        "- **Geser (drag)** untuk menggeser tampilan, **scroll / pinch** untuk zoom.\n"
        "- Arahkan kursor ke kotak nama untuk melihat detail singkat (generasi, cabang, pekerjaan).\n"
        "- Gunakan kotak **Cari nama** di pojok kiri atas bagan untuk langsung menemukan seseorang "
        "— anggota lain akan diredupkan.\n"
        "- Klik **↩ Tampilkan semua** untuk mengembalikan tampilan ke posisi awal.\n"
        "- Klik **⬇ Ekspor** untuk membuka bagan di tab baru, lalu unduh sebagai **PNG** atau "
        "cetak/simpan sebagai **PDF** dari sana (izinkan pop-up kalau browser memblokirnya)."
    )

df = sheets.load_data()

if df.empty:
    st.warning("Belum ada data anggota keluarga. Tambahkan lewat menu **Tambah / Edit Anggota**.")
    st.stop()

generasi_map = compute_generations(df)
if generasi_map:
    min_g, max_g = min(generasi_map.values()), max(generasi_map.values())
else:
    min_g, max_g = 0, 0

with st.sidebar:
    st.subheader("🔎 Filter")
    cabang_list = sorted([c for c in df["cabang_keluarga"].unique() if c])
    pilihan_cabang = st.multiselect(
        "Cabang keluarga (kosongkan untuk tampilkan semua)",
        cabang_list,
        key="filter_cabang",
    )
    if max_g > min_g:
        rentang_generasi = st.slider(
            "Rentang generasi", min_g, max_g, (min_g, max_g), key="filter_generasi"
        )
    else:
        rentang_generasi = (min_g, max_g)

    if pilihan_cabang or rentang_generasi != (min_g, max_g):
        if st.button("↺ Reset filter", width="stretch"):
            st.session_state.pop("filter_cabang", None)
            st.session_state.pop("filter_generasi", None)
            st.rerun()

df_filtered = df.copy()
if pilihan_cabang:
    df_filtered = df_filtered[df_filtered["cabang_keluarga"].isin(pilihan_cabang)]
if generasi_map:
    df_filtered["_gen"] = df_filtered["id"].map(generasi_map).fillna(0).astype(int)
    df_filtered = df_filtered[
        (df_filtered["_gen"] >= rentang_generasi[0]) & (df_filtered["_gen"] <= rentang_generasi[1])
    ]

m1, m2, m3 = st.columns(3)
m1.metric("Ditampilkan", f"{len(df_filtered)} / {len(df)}", help="Jumlah anggota sesuai filter saat ini")
jumlah_gen_tampil = df_filtered["id"].map(generasi_map).nunique() if generasi_map else 0
m2.metric("Generasi ditampilkan", jumlah_gen_tampil)
jumlah_cabang_tampil = (
    df_filtered.loc[df_filtered["cabang_keluarga"] != "", "cabang_keluarga"].nunique()
    if not df_filtered.empty
    else 0
)
m3.metric("Cabang keluarga", jumlah_cabang_tampil)

if len(df_filtered) > 150:
    st.info(
        "Data cukup banyak — jika grafik terasa berat/lambat, coba persempit dengan "
        "filter cabang keluarga atau rentang generasi di sidebar."
    )

if df_filtered.empty:
    st.warning("Tidak ada anggota yang cocok dengan filter saat ini.")
else:
    chart = build_chart(df_filtered)
    html = render_html(chart, height=720)
    st.iframe(html, height=740)

st.markdown("---")
st.caption(
    "Ingin lihat foto & cerita lengkap seseorang? Buka menu **Cari Anggota** lalu pilih "
    "orangnya untuk membuka halaman profil."
)
