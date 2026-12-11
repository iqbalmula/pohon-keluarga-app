from datetime import date, datetime

import pandas as pd
import streamlit as st

from utils import auth, pengumuman, sheets

st.set_page_config(page_title="Pengumuman", page_icon="📢", layout="wide")
st.title("📢 Pengumuman Keluarga")
st.caption(
    "Kabar kelahiran, kematian, pernikahan, haul, walimatus safar (haji), dan aqiqah "
    "di keluarga besar kita."
)

# Batas kalender: bawaan Streamlit hanya 10 tahun ke belakang, padahal haul
# bisa untuk wafat puluhan tahun lalu.
TGL_MIN = date(1900, 1, 1)
TGL_MAX = date(date.today().year + 10, 12, 31)


def parse_tanggal(teks) -> date | None:
    """Baca tanggal dari teks: 2019-03-14, 14/03/2019, 14-03-2019, 2019/03/14."""
    teks = str(teks or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(teks, fmt).date()
        except ValueError:
            pass
    return None


pesan_flash = st.session_state.pop("pengumuman_flash", None)
if pesan_flash:
    st.success(pesan_flash)

# Admin selalu membaca data segar: data inilah yang dipakai sebagai dasar saat
# menyimpan, jadi tidak boleh dari cache lama (bisa memunculkan lagi data yang
# sudah dihapus).
# strict (admin): kalau gagal dibaca, halaman berhenti alih-alih memakai data kosong.
df_p = sheets.load_announcements(force_refresh=auth.is_admin(), strict=auth.is_admin())
df_m = sheets.load_data()
nama_map = sheets.name_lookup(df_m)

jenis_opsi = list(pengumuman.JENIS_PENGUMUMAN.keys())

if df_p.empty:
    st.info("Belum ada pengumuman. Admin bisa menambahkannya lewat form di bagian bawah setelah masuk mode admin.")
else:
    jenis_pilihan = st.multiselect(
        "Filter jenis pengumuman",
        jenis_opsi,
        format_func=lambda k: f"{pengumuman.jenis_icon(k)} {pengumuman.jenis_label(k)}",
    )
    df_show = df_p.copy()
    if jenis_pilihan:
        df_show = df_show[df_show["jenis"].isin(jenis_pilihan)]
    df_show["_tgl"] = pd.to_datetime(df_show["tanggal_acara"].map(parse_tanggal), errors="coerce")
    df_show = df_show.sort_values("_tgl", ascending=False, na_position="last")

    st.caption(f"Menampilkan {len(df_show)} dari {len(df_p)} pengumuman.")

    if df_show.empty:
        st.warning("Tidak ada pengumuman yang cocok dengan filter saat ini.")

    for _, row in df_show.iterrows():
        icon = pengumuman.jenis_icon(row["jenis"])
        label = pengumuman.jenis_label(row["jenis"])
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            with c1:
                st.markdown(f"**{icon} {label} — {row['judul'] or row['nama_terkait']}**")
            with c2:
                st.caption(row["tanggal_acara"] or "-")
            if row["lokasi"]:
                st.caption(f"📍 {row['lokasi']}")
            st.write(row["isi"])

            terkait_ids = [i.strip() for i in str(row["id_terkait_anggota"]).split(",") if i.strip()]
            terkait_valid = [i for i in terkait_ids if i in nama_map]
            if terkait_valid:
                tombol_cols = st.columns(len(terkait_valid))
                for col, tid in zip(tombol_cols, terkait_valid):
                    if col.button(f"👤 {nama_map[tid]}", key=f"lihat_{row['id']}_{tid}", width="stretch"):
                        st.session_state["selected_id"] = tid
                        st.switch_page("pages/3_Detail_Anggota.py")

st.markdown("---")
st.subheader("🔐 Kelola pengumuman (admin)")

if not auth.login_widget():
    st.info(
        "Menambah, mengubah, atau menghapus pengumuman butuh kata sandi admin (lihat sidebar kiri)."
    )
    st.stop()

opsi_anggota = [""] + df_m.sort_values("nama_lengkap")["id"].tolist() if not df_m.empty else [""]

tab_tambah, tab_edit, tab_hapus = st.tabs(["➕ Tambah Pengumuman", "✏️ Edit Pengumuman", "🗑️ Hapus Pengumuman"])


def form_pengumuman(existing: pd.Series | None, form_key: str):
    e = existing if existing is not None else pd.Series({c: "" for c in sheets.PENGUMUMAN_COLUMNS})

    jenis_default_idx = jenis_opsi.index(e["jenis"]) if e["jenis"] in jenis_opsi else 0
    jenis = st.selectbox(
        "Jenis pengumuman",
        jenis_opsi,
        index=jenis_default_idx,
        format_func=lambda k: f"{pengumuman.jenis_icon(k)} {pengumuman.jenis_label(k)}",
        key=f"{form_key}_jenis",
    )

    c1, c2 = st.columns(2)
    with c1:
        nama_terkait = st.text_input(
            "Nama terkait *", value=e["nama_terkait"], placeholder="mis. Ahmad Wirjono", key=f"{form_key}_nama"
        )
    with c2:
        tgl_default = parse_tanggal(e["tanggal_acara"]) or date.today()
        tgl_default = min(max(tgl_default, TGL_MIN), TGL_MAX)
        tanggal_acara = st.date_input(
            "Tanggal acara",
            value=tgl_default,
            min_value=TGL_MIN,
            max_value=TGL_MAX,
            format="DD/MM/YYYY",
            key=f"{form_key}_tanggal",
        )

    c3, c4 = st.columns(2)
    with c3:
        lokasi = st.text_input("Lokasi (opsional)", value=e["lokasi"], key=f"{form_key}_lokasi")
    with c4:
        terkait_default = [i.strip() for i in str(e["id_terkait_anggota"]).split(",") if i.strip()]
        id_terkait = st.multiselect(
            "Kaitkan dengan anggota (opsional)",
            [i for i in opsi_anggota if i],
            default=[i for i in terkait_default if i in opsi_anggota],
            format_func=lambda i: nama_map.get(i, i),
            key=f"{form_key}_terkait",
        )

    isi_key = f"{form_key}_isi"
    if st.button("📝 Isi otomatis dari template", key=f"{form_key}_template"):
        st.session_state[isi_key] = pengumuman.render_template(
            jenis, nama_terkait, tanggal_acara.strftime("%Y-%m-%d"), lokasi
        )
        st.rerun()
    st.session_state.setdefault(isi_key, e["isi"])

    judul_default = e["judul"]
    judul = st.text_input("Judul", value=judul_default, key=f"{form_key}_judul")
    isi = st.text_area("Isi pengumuman", key=isi_key, height=180)

    return {
        "jenis": jenis,
        "tanggal_acara": tanggal_acara.strftime("%Y-%m-%d"),
        "judul": judul.strip() or f"{pengumuman.jenis_label(jenis)}: {nama_terkait.strip()}",
        "isi": isi.strip(),
        "nama_terkait": nama_terkait.strip(),
        "id_terkait_anggota": ",".join(id_terkait),
        "lokasi": lokasi.strip(),
    }


with tab_tambah:
    data_baru = form_pengumuman(None, form_key="tambah")
    if st.button("💾 Simpan pengumuman baru", type="primary", key="simpan_tambah"):
        if not data_baru["nama_terkait"]:
            st.error("Nama terkait wajib diisi.")
        elif not data_baru["isi"]:
            st.error("Isi pengumuman wajib diisi (klik 'Isi otomatis dari template' atau tulis sendiri).")
        else:
            new_id = sheets.next_announcement_id(df_p)
            data_baru["id"] = new_id
            data_baru["dibuat_pada"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            df_baru = pd.concat([df_p, pd.DataFrame([data_baru])], ignore_index=True)
            ok, pesan = sheets.save_announcements(df_baru)
            if ok:
                st.session_state["pengumuman_flash"] = f"{pesan} ({new_id})"
                for k in list(st.session_state.keys()):
                    if k.startswith("tambah_"):
                        del st.session_state[k]
                st.rerun()
            else:
                st.error(pesan)

with tab_edit:
    if df_p.empty:
        st.info("Belum ada pengumuman untuk diedit.")
    else:
        label_map = {
            row["id"]: f"{pengumuman.jenis_icon(row['jenis'])} {row['judul'] or row['nama_terkait']} ({row['tanggal_acara']})"
            for _, row in df_p.iterrows()
        }
        target_id = st.selectbox(
            "Pilih pengumuman yang ingin diedit",
            df_p["id"].tolist(),
            format_func=lambda i: label_map.get(i, i),
            key="edit_target_pengumuman",
        )
        existing_row = df_p[df_p["id"] == target_id].iloc[0]
        data_edit = form_pengumuman(existing_row, form_key=f"edit_{target_id}")
        if st.button("💾 Simpan perubahan", type="primary", key="simpan_edit"):
            if not data_edit["nama_terkait"]:
                st.error("Nama terkait wajib diisi.")
            elif not data_edit["isi"]:
                st.error("Isi pengumuman wajib diisi.")
            else:
                data_edit["id"] = target_id
                data_edit["dibuat_pada"] = existing_row["dibuat_pada"]
                df_edit = df_p.copy()
                idx = df_edit.index[df_edit["id"] == target_id][0]
                for k, v in data_edit.items():
                    df_edit.at[idx, k] = v
                ok, pesan = sheets.save_announcements(df_edit)
                if ok:
                    st.session_state["pengumuman_flash"] = pesan
                    st.rerun()
                else:
                    st.error(pesan)

with tab_hapus:
    if df_p.empty:
        st.info("Belum ada pengumuman untuk dihapus.")
    else:
        label_map = {
            row["id"]: f"{pengumuman.jenis_icon(row['jenis'])} {row['judul'] or row['nama_terkait']} ({row['tanggal_acara']})"
            for _, row in df_p.iterrows()
        }
        hapus_id = st.selectbox(
            "Pilih pengumuman yang ingin dihapus",
            df_p["id"].tolist(),
            format_func=lambda i: label_map.get(i, i),
            key="hapus_target_pengumuman",
        )
        yakin = st.checkbox(
            f"Saya yakin ingin menghapus '{label_map.get(hapus_id, hapus_id)}'", key="hapus_yakin"
        )
        if not yakin:
            st.caption("Centang kotak di atas dulu untuk mengaktifkan tombol hapus.")
        if st.button("Hapus pengumuman ini", type="primary", disabled=not yakin):
            judul_dihapus = label_map.get(hapus_id, hapus_id)
            df_hapus = df_p[df_p["id"] != hapus_id].copy()
            ok, pesan = sheets.save_announcements(df_hapus, deleted_ids=[hapus_id])
            if ok:
                st.session_state["pengumuman_flash"] = f"Pengumuman '{judul_dihapus}' sudah dihapus."
                st.session_state.pop("hapus_yakin", None)
                st.session_state.pop("hapus_target_pengumuman", None)
                st.rerun()
            else:
                st.error(pesan)
