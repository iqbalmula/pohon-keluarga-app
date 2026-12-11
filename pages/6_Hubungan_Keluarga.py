import streamlit as st

from utils import relasi, sheets

st.set_page_config(page_title="Hubungan Keluarga", page_icon="🔗", layout="wide")
st.title("🔗 Cari Hubungan Keluarga")
st.caption("Cari tahu hubungan kekerabatan antara dua anggota keluarga, mis. \"A itu apanya B?\"")

df = sheets.load_data()

if df.empty:
    st.warning("Belum ada data anggota keluarga. Tambahkan lewat menu **Tambah / Edit Anggota**.")
    st.stop()

nama_map = sheets.name_lookup(df)
opsi = df.sort_values("nama_lengkap")["id"].tolist()

c1, c2 = st.columns(2)
with c1:
    id_a = st.selectbox("Orang pertama (A)", opsi, format_func=lambda i: nama_map.get(i, i), key="rel_a")
with c2:
    id_b = st.selectbox("Orang kedua (B)", opsi, format_func=lambda i: nama_map.get(i, i), key="rel_b")

if st.button("🔍 Cari hubungan", type="primary", width="stretch"):
    hasil = relasi.find_relationship(df, id_a, id_b)
    nama_a, nama_b = nama_map.get(id_a, id_a), nama_map.get(id_b, id_b)

    if hasil["kind"] == "self":
        st.info("Itu orang yang sama.")

    elif hasil["kind"] == "none":
        st.warning(
            f"Tidak ditemukan hubungan kekerabatan (darah maupun pernikahan) antara "
            f"**{nama_a}** dan **{nama_b}** dalam data yang tercatat."
        )

    elif hasil["kind"] == "spouse":
        st.success(f"💍 **{nama_a}** dan **{nama_b}** adalah **pasangan (suami-istri)**.")
        if "blood" in hasil:
            b = hasil["blood"]
            st.caption(
                f"Selain itu, mereka juga berkerabat darah: **{nama_b}** adalah "
                f"**{b['y_rel_to_x']}** dari **{nama_a}**."
            )

    elif hasil["kind"] == "blood":
        b = hasil["blood"]
        st.success(f"🩸 **{nama_b}** adalah **{b['y_rel_to_x']}** dari **{nama_a}**.")
        st.caption(f"(Sebaliknya: **{nama_a}** adalah **{b['x_rel_to_y']}** dari **{nama_b}**.)")
        if b["lca_ids"]:
            lca_names = ", ".join(nama_map.get(i, i) for i in b["lca_ids"])
            kata = "Leluhur bersama terdekat" if len(b["lca_ids"]) == 1 else "Leluhur bersama terdekat (kedua orang tua)"
            st.caption(f"{kata}: {lca_names}")

    elif hasil["kind"] == "in_law":
        b = hasil["blood"]
        spouse_name = nama_map.get(hasil["spouse_id"], hasil["spouse_id"])
        if hasil["via"] == "a":
            sub_relasi = b["x_rel_to_y"]  # "sp adalah ___ dari B"
            st.success(
                f"👪 **{nama_a}** bukan kerabat darah langsung dari **{nama_b}**, tapi merupakan "
                f"pasangan dari **{spouse_name}**, yang merupakan **{sub_relasi}** dari **{nama_b}**."
            )
        else:
            sub_relasi = b["y_rel_to_x"]  # "sp adalah ___ dari A"
            st.success(
                f"👪 **{nama_b}** bukan kerabat darah langsung dari **{nama_a}**, tapi merupakan "
                f"pasangan dari **{spouse_name}**, yang merupakan **{sub_relasi}** dari **{nama_a}**."
            )
        st.caption("Ini semacam hubungan ipar/besan/mertua — dihitung lewat satu langkah pernikahan.")

st.markdown("---")
st.caption(
    "Istilah generasi memakai skala yang sama dengan warna di halaman Pohon Keluarga: "
    "Anak → Cucu → Cicit → Piut → Anggas (ke bawah), Orang tua → Kakek/Nenek → Buyut → "
    "Canggah → Wareng (ke atas)."
)
