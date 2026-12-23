# Dokumentasi Campus Talent Intelligence

Rancangan layanan satu kampus dengan AI Chat untuk pencarian dan rekomendasi, serta Live Announcement lomba di WhatsApp. Belum berupa implementasi aplikasi.

## Dokumen utama

- [Blueprint produk](../blueprint_produk_campus_talent_opportunity_intelligence_1.md): misi, pengalaman pengguna dan peran kampus.
- [PRD](prd.md): scope pilot, kriteria penerimaan dan risiko.
- [Arsitektur](arsitektur.md): ingestion, RAG, personalisasi dan akses.
- [Database schema](database-schema.md): dokumen peluang, profil, pengumuman dan izin.

## Spesifikasi fitur

| Dokumen | Fungsi |
| --- | --- |
| [01: Data dan istilah](fitur/01-shared-taxonomy.md) | Skill/minat berbasis teks, tanpa katalog taksonomi global. |
| [02: Job ingestion](fitur/02-job-ingestion-engine.md) | Crawler loker/magang terjadwal tanpa agen. |
| [03: Competition engine](fitur/03-competition-engine.md) | Discovery lewat Google Search, ekstraksi selektif dan kelayakan kampus. |
| [04: Live Announcement](fitur/04-bot-broadcast.md) | Pengumuman lomba WhatsApp satu arah. |
| [05: Profil](fitur/05-profil-mahasiswa.md) | Data resmi, minat, skill, pengalaman dan izin ditemukan. |
| [07: Rekomendasi loker](fitur/07-job-matcher.md) | Pencarian RAG personal dan bebas. |
| [08: Rekomendasi lomba](fitur/08-competition-feed.md) | Ranking personal, daftar lintas bidang dan syarat nyata. |
| [09: Dosen pembimbing](fitur/09-rekomendasi-dosen-pembimbing.md) | Rekomendasi dosen berdasarkan topik. |
| [10: Pencarian rekan](fitur/10-smart-team-finder.md) | Discovery rekan tanpa manajemen tim lengkap. |
| [12: POV dosen](fitur/12-pov-dosen-team-builder.md) | Peluang dan pencarian talenta internal. |
| [13: POV stakeholder](fitur/13-pov-stakeholder.md) | Pencarian ringkasan talenta opt-in, tindak lanjut lewat CDC. |
| [14: Role-aware AI Chat](fitur/14-role-aware-ai-chat.md) | Pencarian database saja, tanpa browser atau agen tindakan. |
| [15: Admin kampus](fitur/15-admin-kampus.md) | Operasional sumber, data, akses dan kurasi. |
