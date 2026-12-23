# Struktur Proyek

Monorepo CampusGrow-in menempatkan antarmuka, API, engine, database, dan dokumentasi dalam satu repositori. Folder internal dan pilihan framework dapat ditentukan tim saat implementasi.

## Folder utama

### `apps/web/`

Berisi aplikasi web untuk mahasiswa, dosen, stakeholder, dan admin. Tanggung jawabnya mencakup tampilan, navigasi, interaksi pengguna, serta komunikasi dengan API. Susunan internal mengikuti kebutuhan tim.

### `apps/api/`

Berisi layanan API untuk autentikasi, pemeriksaan role dan izin, akses data, serta kontrak yang dipakai aplikasi web. Aturan akses diperiksa di sisi server. Detail internal dan framework diserahkan kepada tim.

### `services/engine/`

Berisi proses pendukung seperti crawler, ekstraksi informasi, dan pekerjaan terjadwal atau asinkron. Engine menyimpan hasil yang dapat ditinjau melalui API.

### `db/migrations/`

Berisi perubahan skema database yang diterapkan secara terurut dan dapat ditinjau. Detail tabel dan constraint dirujuk pada [database-schema.md](database-schema.md).

### `db/seeds/`

Berisi data awal untuk pengembangan, pengujian, dan demo lokal. Data harus sintetis atau dummy, bukan data pribadi kampus maupun integrasi SIAKAD.

### `docs/`

Berisi rancangan produk, kebutuhan, arsitektur, skema data, kontrak API, alur crawler/WhatsApp, UI, dan panduan proyek. [README utama](../README.md) menjadi hub dokumentasi.

## Batas tanggung jawab

- Web menangani pengalaman pengguna; API menjadi batas akses dan validasi server.
- Engine menjalankan pemrosesan pendukung, bukan menggantikan pemeriksaan izin API.
- Migrasi mengubah struktur data; seed menyediakan data awal non-produksi.
- Dokumen teknis terkait menjadi rujukan rinci untuk perilaku tiap komponen.
- Nama folder menetapkan tanggung jawab tingkat tinggi, bukan susunan file atau framework.
