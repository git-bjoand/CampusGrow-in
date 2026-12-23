# Dokumentasi CampusGrow-in

Indeks dokumentasi rancangan layanan **CampusGrow-in** untuk satu perguruan tinggi: Feed & AI Chat berbasis database serta Live Announcement lomba satu arah di WhatsApp. Belum berupa implementasi kode aplikasi.

## Daftar Dokumen

| Dokumen | Isi Utama |
| --- | --- |
| [../README.md](../README.md) | Gambaran singkat, alasan monorepo, struktur path, dan setup lokal. |
| [blueprint.md](blueprint.md) | Masalah & misi kampus, pengalaman pengguna per role, prinsip data, dan roadmap V1 vs V2. |
| [prd.md](prd.md) | Scope pilot, role, kebutuhan fungsional (`FR-01`–`FR-10`), aturan rekomendasi, out of scope, dan risiko. |
| [arsitektur.md](arsitektur.md) | Pembagian `apps/web`, `apps/api`, `services/engine`, diagram alur, kontrak field per role, dan keamanan. |
| [database-schema.md](database-schema.md) | Rancangan SQL 3NF `PostgreSQL + pgvector` (inti V1 + ekstensi V2), seed dummy, dan uji singkat constraint. |
| [crawler-dan-wa.md](crawler-dan-wa.md) | Adapter crawler loker (LinkedIn/Jobstreet/dll.), AI Crawler lomba by keyword, JSON ekstraksi AI, dan state machine Bot WA. |
| [api.md](api.md) | Spesifikasi API internal (`apps/api`) dan komunikasi ke `services/engine` (tanpa API SIAKAD eksternal). |
| [ui-dan-halaman.md](ui-dan-halaman.md) | Peta UI, halaman, dan alur pengguna. |
| [struktur-proyek.md](struktur-proyek.md) | Struktur proyek dan tanggung jawab direktori/komponen. |
