import streamlit as st

from utils import sheets

st.set_page_config(page_title="Detail Anggota", page_icon="👤", layout="wide")
st.title("👤 Profil Anggota Keluarga")

df = sheets.load_data()

if df.empty:
    st.warning("Belum ada data anggota keluarga. Tambahkan lewat menu **Tambah / Edit Anggota**.")
    st.stop()

nama_map = sheets.name_lookup(df)
ids_urut = df.sort_values("nama_lengkap")["id"].tolist()

default_id = st.session_state.get("selected_id")
if default_id not in ids_urut:
    default_id = ids_urut[0] if ids_urut else None

pilihan = st.selectbox(
    "Pilih anggota keluarga",
    ids_urut,
    index=ids_urut.index(default_id) if default_id in ids_urut else 0,
    format_func=lambda i: nama_map.get(i, i),
)
st.session_state["selected_id"] = pilihan

row = df[df["id"] == pilihan].iloc[0]

col1, col2 = st.columns([1, 2])
with col1:
    st.image(sheets.photo_or_placeholder(row["foto_url"], row["nama_lengkap"]), width="stretch")
with col2:
    st.header(row["nama_lengkap"] or row["nama_panggilan"])
    if row["nama_panggilan"] and row["nama_panggilan"] != row["nama_lengkap"]:
        st.caption(f"Panggilan: {row['nama_panggilan']}")

    biodata = {
        "Jenis kelamin": "Laki-laki" if str(row["jenis_kelamin"]).upper().startswith("L") else (
            "Perempuan" if str(row["jenis_kelamin"]).upper().startswith("P") else "-"
        ),
        "Tanggal lahir": row["tanggal_lahir"] or "-",
        "Tanggal wafat": row["tanggal_wafat"] or "Masih hidup",
        "Tempat lahir": row["tempat_lahir"] or "-",
        "Pekerjaan": row["pekerjaan"] or "-",
        "Cabang keluarga": row["cabang_keluarga"] or "-",
        "Kontak": row["kontak"] or "-",
    }
    for label, val in biodata.items():
        st.markdown(f"**{label}:** {val}")

if row["cerita"]:
    st.markdown("---")
    st.subheader("📖 Cerita / Riwayat")
    st.write(row["cerita"])

st.markdown("---")
st.subheader("👪 Relasi Keluarga")


def tombol_relasi(label: str, id_relasi: str, key: str):
    if not id_relasi or id_relasi not in nama_map:
        return
    if st.button(f"{label}: {nama_map[id_relasi]}", key=key):
        st.session_state["selected_id"] = id_relasi
        st.rerun()


def keterangan_ortu(label: str, id_relasi: str, nama_teks: str) -> bool:
    """Nama ayah/ibu yang tidak ada di silsilah (mis. orang tua menantu)."""
    if (id_relasi and id_relasi in nama_map) or not str(nama_teks).strip():
        return False
    st.markdown(f"{label}: **{str(nama_teks).strip()}**")
    return True


c1, c2 = st.columns(2)
with c1:
    tombol_relasi("👨 Ayah", row["id_ayah"], "ayah")
    tombol_relasi("👩 Ibu", row["id_ibu"], "ibu")
    ada_ket = keterangan_ortu("👨 Ayah", row["id_ayah"], row["nama_ayah"])
    ada_ket = keterangan_ortu("👩 Ibu", row["id_ibu"], row["nama_ibu"]) or ada_ket
    if ada_ket:
        st.caption("Nama orang tua di atas hanya keterangan (tidak tercatat di silsilah).")

with c2:
    # pasangan dari kedua arah: yang dicatat orang ini, dan orang lain yang mencatat orang ini
    pasangan_ids = sheets.split_ids(row["id_pasangan"])
    pasangan_ids += [
        i for i, v in zip(df["id"], df["id_pasangan"])
        if row["id"] in sheets.split_ids(v) and i not in pasangan_ids
    ]
    for i, sp in enumerate(pasangan_ids):
        tombol_relasi("💍 Pasangan", sp, f"pasangan_{i}")

anak = df[(df["id_ayah"] == row["id"]) | (df["id_ibu"] == row["id"])]
if not anak.empty:
    st.markdown("**👶 Anak:**")
    for _, a in anak.sort_values("tanggal_lahir").iterrows():
        if st.button(nama_map.get(a["id"], a["id"]), key=f"anak_{a['id']}"):
            st.session_state["selected_id"] = a["id"]
            st.rerun()
