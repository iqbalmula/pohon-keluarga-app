# 🌳 Pohon Keluarga

Website silsilah keluarga yang bisa dijalankan **100% gratis**, dibuat dengan
[Streamlit](https://streamlit.io), memakai **Google Sheets** sebagai
"database" (jadi mudah diedit tanpa perlu tahu SQL), kode disimpan di
**GitHub**, dan di-hosting gratis di **Streamlit Community Cloud**.

Kalau Google Sheets belum disambungkan, aplikasi otomatis berjalan dalam
**mode demo** memakai data contoh di `sample_data/contoh_data_keluarga.csv`
— jadi Anda bisa coba dulu tanpa setup apa pun.

## Fitur

- 🌳 Visualisasi bagan silsilah keluarga interaktif (zoom, geser, cari nama,
  ekspor ke PNG/PDF), berwarna per generasi (Leluhur/Anak/Cucu/Cicit/Piut/Anggas)
- 🔍 Pencarian & filter anggota (nama, cabang keluarga, status hidup/wafat)
- 👤 Halaman profil per anggota: foto, biodata, cerita/riwayat, dan tombol
  lompat ke ayah/ibu/pasangan/anak
- ➕ Form tambah/edit/hapus anggota yang ramah untuk anggota keluarga yang
  kurang teknis, dilindungi kata sandi admin sederhana
- 📢 Pengumuman keluarga: kelahiran, kematian, pernikahan, haul, walimatus
  safar (haji), dan aqiqah — lengkap dengan template teks otomatis
- 🔗 Cari hubungan kekerabatan antar dua anggota (mis. "A itu apanya B?") —
  otomatis mendeteksi orang tua/anak, kakek-nenek/cucu, saudara kandung/tiri,
  paman-bibi/keponakan, sepupu, sampai hubungan ipar lewat pernikahan

## Menjalankan di komputer sendiri (mode demo, tanpa setup Google)

```bash
pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501` — aplikasi akan langsung berjalan memakai data
contoh.

## Menyambungkan Google Sheets (supaya data permanen & bisa diedit bersama)

### 1. Siapkan spreadsheet

1. Buat Google Sheet baru.
2. Buat satu sheet/tab bernama **`Members`** (harus persis nama ini).
3. Di baris pertama, isi header kolom persis seperti ini (urutan bebas, tapi
   nama harus sama):

   ```
   id, nama_lengkap, nama_panggilan, jenis_kelamin, tanggal_lahir,
   tanggal_wafat, tempat_lahir, pekerjaan, foto_url, cerita,
   id_ayah, id_ibu, id_pasangan, cabang_keluarga, kontak, nama_ayah, nama_ibu
   ```

   Tips: Anda bisa mengimpor `sample_data/contoh_data_keluarga.csv` (menu
   *File → Import* di Google Sheets) sebagai titik awal supaya tidak perlu
   mengetik header manual.

4. Buat satu sheet/tab **kedua** bernama **`Pengumuman`** (harus persis nama
   ini) untuk fitur pengumuman keluarga. Isi header kolom persis seperti ini:

   ```
   id, jenis, tanggal_acara, judul, isi, nama_terkait,
   id_terkait_anggota, lokasi, dibuat_pada
   ```

   Tips: bisa juga diimpor dari `sample_data/contoh_pengumuman.csv`.

   Kalau tab `Pengumuman` belum dibuat, halaman utama & halaman Pengumuman
   akan menampilkan pesan error yang jelas (bukan crash) dan otomatis
   dianggap kosong sampai tab-nya dibuat.

### 2. Buat akun layanan (service account) Google Cloud — gratis

1. Buka [Google Cloud Console](https://console.cloud.google.com/), buat
   project baru (gratis, tidak perlu kartu kredit untuk ini).
2. Di **APIs & Services → Library**, aktifkan **Google Sheets API**.
3. Di **APIs & Services → Credentials**, klik **Create Credentials → Service
   Account**. Beri nama bebas, lalu buat.
4. Buka service account yang baru dibuat → tab **Keys** → **Add Key → Create
   new key → JSON**. File JSON akan terunduh — simpan baik-baik, ini kunci
   rahasia.
5. Salin alamat email service account (bentuknya seperti
   `nama-acak@nama-project.iam.gserviceaccount.com`).

### 3. Bagikan spreadsheet ke service account

Di Google Sheet Anda, klik **Share**, tempel email service account tadi, dan
beri akses **Editor** (bukan Viewer, karena aplikasi perlu menulis data saat
ada yang menambah/edit anggota).

### 4. Isi `secrets.toml`

1. Salin `.streamlit/secrets.toml.example` menjadi `.streamlit/secrets.toml`.
2. Isi bagian `[connections.gsheets]` dengan:
   - `spreadsheet` = tautan lengkap Google Sheet Anda
   - Nilai-nilai lain (`type`, `project_id`, `private_key`, dst.) disalin
     langsung dari file JSON yang Anda unduh tadi
3. Isi `[admin] password` dengan kata sandi yang Anda pilih sendiri untuk
   melindungi menu tambah/edit data.
4. **Jangan pernah commit file `secrets.toml` ke GitHub** — file ini sudah
   otomatis diabaikan lewat `.gitignore`.

Jalankan lagi `streamlit run app.py` — kalau berhasil, akan muncul badge
"Terhubung ke Google Sheets" di halaman Beranda.

## Menaruh kode di GitHub

```bash
cd pohon-keluarga-app
git init
git add .
git commit -m "Inisialisasi website pohon keluarga"
git branch -M main
git remote add origin https://github.com/USERNAME/NAMA-REPO.git
git push -u origin main
```

Pastikan `secrets.toml` **tidak ikut ter-commit** (cek dengan `git status`
sebelum push — seharusnya file itu tidak muncul di daftar).

## Deploy gratis ke Streamlit Community Cloud

1. Buka [share.streamlit.io](https://share.streamlit.io) dan masuk memakai
   akun GitHub Anda.
2. Klik **New app**, pilih repo GitHub yang tadi dibuat, branch `main`, dan
   file utama `app.py`.
3. Sebelum/selesai deploy, buka **Settings → Secrets** pada aplikasi Anda di
   Streamlit Cloud, lalu tempel seluruh isi `secrets.toml` Anda ke sana
   (format sama persis, ini menggantikan file lokal di server).
4. Klik **Deploy**. Setiap kali Anda `git push` perubahan kode ke GitHub,
   Streamlit Cloud otomatis mem-build ulang aplikasinya.

Website akan punya alamat publik seperti
`https://nama-app-anda.streamlit.app` yang bisa dibagikan ke seluruh
anggota keluarga.

## Menambahkan foto

Cara termudah dan gratis:

1. Upload foto ke Google Drive atau Google Photos.
2. Klik kanan → **Bagikan** → atur menjadi "siapa saja yang memiliki
   tautan" bisa melihat.
3. Salin tautannya, tempel ke kolom **foto_url** lewat form Tambah/Edit
   Anggota (atau langsung di kolom `foto_url` pada Google Sheet).

Jika kolom foto dikosongkan, aplikasi otomatis menampilkan gambar
placeholder dengan huruf awal nama.

## Struktur proyek

```
pohon-keluarga-app/
├── app.py                              # Halaman Beranda
├── pages/
│   ├── 1_Pohon_Keluarga.py             # 🌳 Bagan silsilah interaktif
│   ├── 2_Cari_Anggota.py               # 🔍 Pencarian & filter
│   ├── 3_Detail_Anggota.py             # 👤 Profil satu anggota
│   ├── 4_Tambah_Edit_Anggota.py        # ➕ Form tambah/edit/hapus (perlu login admin)
│   ├── 5_Pengumuman.py                 # 📢 Pengumuman keluarga (perlu login admin utk kelola)
│   └── 6_Hubungan_Keluarga.py          # 🔗 Cari hubungan kekerabatan antar 2 anggota
├── utils/
│   ├── sheets.py                       # Baca/tulis data (Google Sheets / CSV demo)
│   ├── tree_builder.py                 # Susun & render bagan silsilah (SVG)
│   ├── pengumuman.py                   # Jenis & template teks pengumuman
│   ├── relasi.py                       # Pencari hubungan kekerabatan (LCA generasi)
│   └── auth.py                         # Login admin sederhana
├── sample_data/
│   ├── contoh_data_keluarga.csv
│   └── contoh_pengumuman.csv
├── .streamlit/
│   ├── config.toml                     # Tema tampilan
│   └── secrets.toml.example            # Contoh format secrets (salin jadi secrets.toml)
├── requirements.txt
└── README.md
```

## Batasan yang perlu diketahui

- Login admin di sini adalah proteksi sederhana (satu kata sandi bersama),
  bukan sistem akun multi-pengguna. Cukup untuk keperluan keluarga, tapi
  jangan dipakai untuk data sensitif.
- Google Sheets cocok untuk skala keluarga besar (ratusan anggota), tapi
  bukan database ber-performa tinggi — hindari banyak orang mengedit data
  secara bersamaan dalam detik yang sama.
- Bagan silsilah dirender sebagai SVG murni buatan sendiri (tanpa library
  JS/CDN eksternal), jadi tetap bisa dibuka tanpa koneksi internet selama
  aplikasinya sendiri sudah berjalan.

## Ide pengembangan lanjutan

- Tambah galeri foto per generasi
- Multi-bahasa (Indonesia/Inggris)
- Notifikasi/email otomatis saat ada pengumuman baru
