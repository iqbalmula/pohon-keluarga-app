"""
Metadata & template teks untuk fitur Pengumuman Keluarga (kelahiran,
kematian, pernikahan, haul, walimatus safar/haji, aqiqah).
"""
from __future__ import annotations

JENIS_PENGUMUMAN: dict[str, dict[str, str]] = {
    "kelahiran": {"label": "Kelahiran", "icon": "\U0001F476"},  # 👶
    "kematian": {"label": "Kematian", "icon": "\U0001FA76"},  # 🩶 (netral, tanpa simbol agama)
    "pernikahan": {"label": "Pernikahan", "icon": "\U0001F48D"},  # 💍
    "haul": {"label": "Haul", "icon": "\U0001F56F"},  # 🕯
    "walimatus_safar": {"label": "Walimatus Safar (Haji)", "icon": "\U0001F54B"},  # 🕋
    "aqiqah": {"label": "Aqiqah", "icon": "\U0001F410"},  # 🐐
}

TEMPLATES: dict[str, str] = {
    "kelahiran": (
        "Alhamdulillah, telah lahir dengan selamat ananda {nama}, "
        "pada {tanggal} di {tempat}.\n\n"
        "Semoga menjadi anak yang sholeh/sholehah, sehat, dan menjadi kebanggaan "
        "keluarga. Aamiin."
    ),
    "kematian": (
        "Innalillahi wa inna ilaihi raji'un.\n\n"
        "Telah berpulang ke Rahmatullah, {nama}, pada {tanggal} di {tempat}.\n\n"
        "Semoga amal ibadahnya diterima di sisi Allah SWT, segala khilaf dan "
        "dosanya diampuni, dan keluarga yang ditinggalkan diberikan kesabaran "
        "serta keikhlasan. Aamiin."
    ),
    "pernikahan": (
        "Alhamdulillah, telah dilangsungkan akad nikah {nama}, "
        "pada {tanggal} di {tempat}.\n\n"
        "Semoga menjadi keluarga yang sakinah, mawaddah, warahmah. "
        "Barakallahu laka wa baraka 'alaika."
    ),
    "haul": (
        "Mengenang wafatnya {nama}, akan diselenggarakan acara Haul "
        "pada {tanggal} di {tempat}.\n\n"
        "Mari kita doakan bersama, semoga arwah beliau diterima di sisi Allah SWT "
        "dan mendapat tempat terbaik. Al-Fatihah."
    ),
    "walimatus_safar": (
        "Dengan mengucap Bismillahirrahmanirrahim, {nama} InsyaAllah akan "
        "menunaikan ibadah Haji.\n\n"
        "Acara Walimatus Safar akan diselenggarakan pada {tanggal} di {tempat}. "
        "Mohon doa restu dari seluruh keluarga, semoga menjadi haji/hajjah yang mabrur."
    ),
    "aqiqah": (
        "Dalam rangka mensyukuri nikmat kelahiran ananda {nama}, akan "
        "diselenggarakan acara Aqiqah pada {tanggal} di {tempat}.\n\n"
        "Mohon doa restu dari seluruh keluarga, semoga menjadi anak yang "
        "sholeh/sholehah dan berbakti kepada orang tua."
    ),
}


def jenis_label(kode: str) -> str:
    return JENIS_PENGUMUMAN.get(kode, {}).get("label", kode)


def jenis_icon(kode: str) -> str:
    return JENIS_PENGUMUMAN.get(kode, {}).get("icon", "\U0001F4E2")  # 📢


def render_template(jenis: str, nama: str, tanggal: str, tempat: str) -> str:
    template = TEMPLATES.get(jenis, "{nama} — {tanggal} di {tempat}.")
    return template.format(
        nama=nama or "-",
        tanggal=tanggal or "-",
        tempat=tempat or "(lokasi belum diisi)",
    )
