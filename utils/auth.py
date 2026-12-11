"""Otentikasi admin sederhana berbasis kata sandi (bukan sistem login penuh —
cukup untuk mencegah orang asing iseng mengubah data keluarga)."""
from __future__ import annotations

import streamlit as st

DEFAULT_DEMO_PASSWORD = "keluarga123"


def _configured_password() -> str:
    try:
        return str(st.secrets["admin"]["password"])
    except Exception:
        return DEFAULT_DEMO_PASSWORD


def is_admin() -> bool:
    return bool(st.session_state.get("is_admin", False))


def login_widget() -> bool:
    """Tampilkan form login admin di sidebar. Kembalikan True jika sudah login."""
    st.session_state.setdefault("is_admin", False)

    with st.sidebar:
        st.markdown("---")
        if st.session_state["is_admin"]:
            st.success("✅ Mode admin aktif")
            if st.button("Keluar dari mode admin", width="stretch"):
                st.session_state["is_admin"] = False
                st.rerun()
        else:
            with st.form("form_login_admin", clear_on_submit=True):
                st.caption("\U0001F510 Masuk sebagai admin untuk menambah/mengedit data")
                pw = st.text_input("Kata sandi admin", type="password")
                ok = st.form_submit_button("Masuk", width="stretch")
            if ok:
                if pw == _configured_password():
                    st.session_state["is_admin"] = True
                    st.rerun()
                else:
                    st.error("Kata sandi salah.")
            if _configured_password() == DEFAULT_DEMO_PASSWORD:
                st.caption(
                    f"Mode demo: kata sandi default adalah `{DEFAULT_DEMO_PASSWORD}`. "
                    "Ganti lewat secrets.toml sebelum website ini dibagikan ke keluarga."
                )
    return st.session_state["is_admin"]
