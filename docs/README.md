# Dokumentasi CampusGrow-in

CampusGrow-in adalah rancangan ekosistem talenta untuk satu perguruan tinggi. Produk menghubungkan peluang ekonomi digital dengan mahasiswa melalui chat, rekomendasi skill-gap, kolaborasi, proyek stakeholder, dan pengumuman lomba WhatsApp. Data prodi, mahasiswa, dan dosen pada MVP bersifat sintetis di `db/seeds/`; tidak ada integrasi API SIAKAD eksternal.

## Mulai membaca

1. Baca [README proyek](../README.md) untuk gambaran, struktur monorepo, prasyarat, dan setup yang direncanakan.
2. Baca [blueprint](blueprint.md) untuk memahami masalah, permukaan produk, perjalanan empat role, HITL, dan roadmap.
3. Baca [PRD](prd.md) untuk kebutuhan fungsional FR-01 sampai FR-11 dan batas scope.
4. Lanjutkan ke dokumen teknis sesuai tugas: arsitektur, database, crawler/WhatsApp, API, UI, atau struktur proyek.

## Daftar dokumen

| Dokumen | Isi utama |
| --- | --- |
| [../README.md](../README.md) | Ringkasan produk, kriteria Agentic, setup monorepo, contoh demo, dan tautan dokumentasi. |
| [blueprint.md](blueprint.md) | Digital talent gap, chat-first surfaces, perjalanan `student`, `lecturer`, `stakeholder`, `admin_cdc`, dua approval gate, dan roadmap. |
| [prd.md](prd.md) | FR-01 sampai FR-11, kriteria penerimaan, privasi, crawler, WhatsApp, dan out-of-scope. |
| [arsitektur.md](arsitektur.md) | Pembagian `apps/web`, `apps/api`, `services/engine`, aliran data, kontrak akses, dan keamanan. |
| [database-schema.md](database-schema.md) | Rancangan PostgreSQL + pgvector, tabel inti, constraint, status, dan seed dummy. |
| [crawler-dan-wa.md](crawler-dan-wa.md) | Crawler loker, AI Crawler lomba berbasis keyword, ekstraksi, dan state machine WhatsApp. |
| [api.md](api.md) | API internal, autentikasi, profil, chat, admin, dan batas integrasi eksternal. |
| [ui-dan-halaman.md](ui-dan-halaman.md) | Lima rute UI chat-first, profil mahasiswa, empat tab admin, dan media WhatsApp. |
| [struktur-proyek.md](struktur-proyek.md) | Struktur monorepo, tanggung jawab frontend/API/engine, tabel inti, dan seed data. |
