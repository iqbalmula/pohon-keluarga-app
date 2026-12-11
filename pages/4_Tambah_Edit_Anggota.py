import pandas as pd
import streamlit as st

from utils import auth, sheets

st.set_page_config(page_title="Tambah / Edit Anggota", page_icon="➕", layout="wide")
st.title("➕ Tambah / Edit Anggota Keluarga")

if not auth.login_widget():
    st.info(
        "Halaman ini butuh kata sandi admin (lihat sidebar kiri) supaya data keluarga "
        "tidak sembarangan diubah orang lain. Minta kata sandinya ke pengelola website ini."
    )
    st.stop()

# Pesan hasil simpan dari proses sebelumnya (ditampilkan setelah st.rerun()).
pesan_flash = st.session_state.pop("anggota_flash", None)
if pesan_flash:
    st.success(pesan_flash)

# strict=True: kalau sheet gagal dibaca, halaman berhenti alih-alih memakai data
# kosong (yang kalau disimpan akan menimpa seluruh isi sheet).
df = sheets.load_data(force_refresh=True, strict=True)
# Versi form: naik setiap kali penyimpanan berhasil, sehingga semua kolom isian
# dibuat ulang dari data terbaru (form tambah kosong lagi, form edit tidak
# memegang nilai lama).
ver = st.session_state.setdefault("anggota_form_ver", 0)
nama_map = sheets.name_lookup(df)
opsi_orang = [""] + df.sort_values("nama_lengkap")["id"].tolist()


def selesai_simpan(pesan: str):
    st.session_state["anggota_flash"] = pesan
    st.session_state["anggota_form_ver"] = ver + 1
    st.rerun()


def form_anggota(existing: pd.Series | None, form_key: str):
    """Form input data satu anggota. `existing` diisi kalau mode edit."""
    e = existing if existing is not None else pd.Series({c: "" for c in sheets.COLUMNS})

    def k(nama: str) -> str:
        return f"{form_key}_{nama}"

    nama_lengkap = st.text_input("Nama lengkap *", value=e["nama_lengkap"], key=k("nama"))
    nama_panggilan = st.text_input("Nama panggilan", value=e["nama_panggilan"], key=k("panggilan"))

    c1, c2 = st.columns(2)
    with c1:
        jk_opsi = ["", "L", "P"]
        jk_default = e["jenis_kelamin"] if e["jenis_kelamin"] in jk_opsi else ""
        jenis_kelamin = st.selectbox(
            "Jenis kelamin",
            jk_opsi,
            index=jk_opsi.index(jk_default),
            format_func=lambda v: {"": "-", "L": "Laki-laki", "P": "Perempuan"}[v],
            key=k("jk"),
        )
    with c2:
        tempat_lahir = st.text_input("Tempat lahir", value=e["tempat_lahir"], key=k("tempat"))

    c3, c4 = st.columns(2)
    with c3:
        tanggal_lahir = st.text_input(
            "Tanggal lahir (bebas format, mis. 1990-05-20 atau hanya '1990')",
            value=e["tanggal_lahir"],
            key=k("lahir"),
        )
    with c4:
        # Kolom & kotak centang selalu ditampilkan (tidak muncul-hilang): widget di
        # dalam st.form tidak memicu rerun, jadi kolom yang baru muncul setelah
        # dicentang tidak akan pernah tampil.
        tanggal_wafat = st.text_input(
            "Tanggal wafat (kosongkan jika masih hidup)",
            value=e["tanggal_wafat"],
            placeholder="mis. 14-03-2019, 2019, atau sekitar 1990-an",
            help=(
                "Boleh ditulis bebas: tanggal lengkap, tahunnya saja, atau perkiraan "
                "(mis. 'sekitar 1990-an', 'sebelum 1980'). Kalau lupa sama sekali, "
                "centang kotak di bawah."
            ),
            key=k("wafat"),
        )
        wafat_lupa = st.checkbox(
            "Sudah wafat, tapi tanggalnya lupa / tidak diketahui",
            key=k("wafat_lupa"),
        )

    pekerjaan = st.text_input("Pekerjaan", value=e["pekerjaan"], key=k("pekerjaan"))
    kontak = st.text_input("Kontak (no. HP / email, opsional)", value=e["kontak"], key=k("kontak"))
    foto_url = st.text_input(
        "Tautan foto (opsional)",
        value=e["foto_url"],
        help=(
            "Tempel tautan gambar publik, contoh: upload foto ke Google Drive/Google Photos, "
            "lalu atur berbagi menjadi 'siapa saja yang punya tautan', dan salin tautannya di sini."
        ),
        key=k("foto"),
    )
    cabang_default = e["cabang_keluarga"]
    cabang_opsi = sorted({c for c in df["cabang_keluarga"].unique() if c} | ({cabang_default} if cabang_default else set()))
    cabang_keluarga = st.text_input(
        "Cabang keluarga (label bebas, mis. 'Trah Bambang')", value=cabang_default, key=k("cabang")
    )
    if cabang_opsi:
        st.caption("Label yang sudah ada: " + ", ".join(cabang_opsi))

    cerita = st.text_area("Cerita / riwayat singkat (opsional)", value=e["cerita"], height=100, key=k("cerita"))

    st.markdown("**Hubungan keluarga**")
    exclude_self = e["id"] if existing is not None else None
    opsi_orang_lokal = [i for i in opsi_orang if i != exclude_self]

    c5, c6 = st.columns(2)
    with c5:
        id_ayah = st.selectbox(
            "Ayah",
            opsi_orang_lokal,
            index=opsi_orang_lokal.index(e["id_ayah"]) if e["id_ayah"] in opsi_orang_lokal else 0,
            format_func=lambda i: "— Tidak diketahui —" if i == "" else nama_map.get(i, i),
            key=k("ayah"),
        )
    with c6:
        id_ibu = st.selectbox(
            "Ibu",
            opsi_orang_lokal,
            index=opsi_orang_lokal.index(e["id_ibu"]) if e["id_ibu"] in opsi_orang_lokal else 0,
            format_func=lambda i: "— Tidak diketahui —" if i == "" else nama_map.get(i, i),
            key=k("ibu"),
        )

    c7, c8 = st.columns(2)
    with c7:
        nama_ayah = st.text_input(
            "Nama ayah (keterangan saja)",
            value=e["nama_ayah"],
            placeholder="mis. H. Abdullah",
            key=k("nama_ayah"),
        )
    with c8:
        nama_ibu = st.text_input(
            "Nama ibu (keterangan saja)",
            value=e["nama_ibu"],
            placeholder="mis. Hj. Maryam",
            key=k("nama_ibu"),
        )
    st.caption(
        "ℹ️ Isi dua kolom di atas kalau ayah/ibu **tidak ada di daftar** (mis. orang tua "
        "menantu). Namanya hanya ditampilkan sebagai keterangan di profil, **tidak masuk "
        "bagan silsilah**."
    )

    pasangan_default = sheets.split_ids(e["id_pasangan"])
    pasangan_ids = st.multiselect(
        "Pasangan (bisa lebih dari satu)",
        [i for i in opsi_orang_lokal if i],
        default=[i for i in pasangan_default if i in opsi_orang_lokal],
        format_func=lambda i: nama_map.get(i, i),
        key=k("pasangan"),
    )

    hasil = {
        "nama_lengkap": nama_lengkap.strip(),
        "nama_panggilan": nama_panggilan.strip(),
        "jenis_kelamin": jenis_kelamin,
        "tanggal_lahir": tanggal_lahir.strip(),
        # Kolom ini juga penanda status: terisi = sudah wafat. Kalau tanggalnya lupa,
        # disimpan teks TANGGAL_WAFAT_LUPA supaya tetap tercatat sudah wafat.
        "tanggal_wafat": tanggal_wafat.strip() or (sheets.TANGGAL_WAFAT_LUPA if wafat_lupa else ""),
        "tempat_lahir": tempat_lahir.strip(),
        "pekerjaan": pekerjaan.strip(),
        "foto_url": foto_url.strip(),
        "cerita": cerita.strip(),
        "id_ayah": id_ayah,
        "id_ibu": id_ibu,
        "id_pasangan": ",".join(pasangan_ids),
        "cabang_keluarga": cabang_keluarga.strip(),
        "kontak": kontak.strip(),
        "nama_ayah": nama_ayah.strip(),
        "nama_ibu": nama_ibu.strip(),
    }
    return hasil


tab_tambah, tab_edit, tab_hapus = st.tabs(["➕ Tambah Anggota Baru", "✏️ Edit Anggota", "🗑️ Hapus Anggota"])

with tab_tambah:
    with st.form("form_tambah"):
        data_baru = form_anggota(None, form_key=f"tambah_v{ver}")
        simpan = st.form_submit_button("Simpan anggota baru", type="primary")
    if simpan:
        if not data_baru["nama_lengkap"]:
            st.error("Nama lengkap wajib diisi.")
        else:
            new_id = sheets.next_id(df)
            data_baru["id"] = new_id
            pasangan_baru = sheets.split_ids(data_baru.pop("id_pasangan"))
            df_baru = pd.concat([df, pd.DataFrame([data_baru])], ignore_index=True)
            # pasangan dicatat di kedua sisi
            df_baru = sheets.set_spouses(df_baru, new_id, pasangan_baru)
            ok, pesan = sheets.save_data(df_baru)
            if ok:
                selesai_simpan(f"{pesan} ({data_baru['nama_lengkap']} ditambahkan sebagai {new_id})")
            else:
                st.error(pesan)

with tab_edit:
    if df.empty:
        st.info("Belum ada anggota untuk diedit.")
    else:
        target_id = st.selectbox(
            "Pilih anggota yang ingin diedit",
            df.sort_values("nama_lengkap")["id"].tolist(),
            format_func=lambda i: nama_map.get(i, i),
            key="edit_target",
        )
        existing_row = df[df["id"] == target_id].iloc[0]
        with st.form("form_edit"):
            data_edit = form_anggota(existing_row, form_key=f"edit_{target_id}_v{ver}")
            simpan_edit = st.form_submit_button("Simpan perubahan", type="primary")
        if simpan_edit:
            if not data_edit["nama_lengkap"]:
                st.error("Nama lengkap wajib diisi.")
            else:
                data_edit["id"] = target_id
                df_edit = df.copy()
                idx = df_edit.index[df_edit["id"] == target_id][0]
                pasangan_edit = sheets.split_ids(data_edit.pop("id_pasangan"))
                for kolom, nilai in data_edit.items():
                    df_edit.at[idx, kolom] = nilai
                # kolom pasangan hanya diatur lewat set_spouses supaya tercatat di kedua
                # sisi (pasangan yang dilepas ikut diperbarui)
                df_edit = sheets.set_spouses(df_edit, target_id, pasangan_edit)
                ok, pesan = sheets.save_data(df_edit)
                if ok:
                    selesai_simpan(f"{pesan} (data {data_edit['nama_lengkap']} diperbarui)")
                else:
                    st.error(pesan)

with tab_hapus:
    if df.empty:
        st.info("Belum ada anggota untuk dihapus.")
    else:
        hapus_id = st.selectbox(
            "Pilih anggota yang ingin dihapus",
            df.sort_values("nama_lengkap")["id"].tolist(),
            format_func=lambda i: nama_map.get(i, i),
            key="hapus_target",
        )
        anak_terdampak = df[(df["id_ayah"] == hapus_id) | (df["id_ibu"] == hapus_id)]
        pasangan_terdampak = [i for i, v in zip(df["id"], df["id_pasangan"]) if hapus_id in sheets.split_ids(v)]
        if not anak_terdampak.empty or pasangan_terdampak:
            bagian = []
            if not anak_terdampak.empty:
                bagian.append(
                    "tercatat sebagai ayah/ibu dari "
                    + ", ".join(nama_map.get(i, i) for i in anak_terdampak["id"])
                    + " (anak-anaknya TIDAK ikut terhapus, hanya kolom ayah/ibunya yang dikosongkan)"
                )
            if pasangan_terdampak:
                bagian.append(
                    "tercatat sebagai pasangan dari "
                    + ", ".join(nama_map.get(i, i) for i in pasangan_terdampak)
                    + " (namanya dilepas dari daftar pasangan mereka)"
                )
            st.warning("⚠️ Orang ini " + "; dan ".join(bagian) + ".")
        # key ikut nama orang & versi: centang tidak terbawa ke orang lain / setelah menghapus
        yakin = st.checkbox(
            f"Saya yakin ingin menghapus '{nama_map.get(hapus_id, hapus_id)}'",
            key=f"hapus_yakin_{hapus_id}_v{ver}",
        )
        if st.button("Hapus anggota ini", type="primary", disabled=not yakin):
            nama_dihapus = nama_map.get(hapus_id, hapus_id)
            # lepas juga semua tautan ke orang ini (pasangan, ayah/ibu anak-anaknya)
            df_hapus = sheets.remove_member_refs(df[df["id"] != hapus_id], hapus_id)
            ok, pesan = sheets.save_data(df_hapus, deleted_ids=[hapus_id])
            if ok:
                pesan = f"{pesan} ({nama_dihapus} dihapus)"
                # tautan di pengumuman ikut dilepas (teks pengumumannya tetap)
                n_pengumuman, galat = sheets.remove_announcement_refs(hapus_id)
                if n_pengumuman:
                    pesan += f" Tautannya di {n_pengumuman} pengumuman juga sudah dilepas."
                elif galat:
                    pesan += f" Catatan: tautan di pengumuman belum bisa dilepas ({galat}); tidak masalah, aplikasi mengabaikannya."
                selesai_simpan(pesan)
            else:
                st.error(pesan)
