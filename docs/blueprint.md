# Blueprint Produk: CampusGrow-in

> Rancangan produk untuk diadopsi dan dikelola oleh satu perguruan tinggi.

## 1. Masalah dan Misi Kampus

Informasi lomba, magang, dan lowongan kerja tersebar di banyak sumber, sementara data pengalaman dan keterampilan mahasiswa jarang terhubung dengan peluang tersebut. Dosen dan pihak luar juga kesulitan menemukan talenta yang tepat tanpa mengenal mahasiswa atau program studinya terlebih dahulu.

**CampusGrow-in** membantu kampus mengembangkan talenta mahasiswa dengan menghubungkan profil mereka dengan peluang yang relevan. Pada tahap pengembangan saat ini, data mahasiswa dan program studi menggunakan **data dummy (seed lokal)** sambil menunggu akses resmi dari kampus. Produk ini tidak menjanjikan penerimaan kerja atau kemenangan lomba.

## 2. Permukaan Produk

| Permukaan | Kegunaan |
| --- | --- |
| **Feed & Filter (Web)** | Daftar peluang aktif lintas bidang dengan query SQL langsung (filter jenis, lokasi, platform, kategori, urutan deadline/terbaru, pagination). Cepat dan tanpa biaya token LLM. |
| **AI Chat (Web)** | Menerima pertanyaan bahasa natural, mencari data tersimpan via fungsi read-only, menampilkan daftar peluang/talenta, dan menjelaskan relevansinya. Tidak melakukan browsing web. |
| **Live Announcement WhatsApp** | Mengirim pengumuman lomba yang lolos pemeriksaan ke grup resmi kampus. Satu arah, tanpa membaca/membalas chat anggota, dan tanpa memanggil LLM. |

Ketiganya membaca koleksi data yang sama di PostgreSQL. V1 memakai FTS `tsvector` sebagai baseline Rp0 dan dapat mengaktifkan `pgvector` untuk pencarian hybrid. Pengumuman menjangkau mahasiswa yang belum membuka web; Feed memberi eksplorasi cepat; AI Chat membantu pertanyaan kontekstual dan rekomendasi personal.

## 3. Pengalaman Pengguna

### Mahasiswa *(V1)*

- Menjelajahi daftar lomba, magang, dan loker yang masih aktif lewat Feed atau bertanya lewat AI Chat.
- Pengalaman, skill, dan minat membantu mengurutkan rekomendasi, bukan mengunci bidang yang boleh ditemukan. Profil kosong tidak menghalangi pencarian.
- Mengelola profil mandiri (minat, skill, pengalaman ringkas) dan 1 toggle `open_to_discovery` (diperluas di V2). Data akademik dummy tampil read-only.

### Admin CDC *(V1)*

- Meninjau antrean lomba hasil AI Crawler by Keyword (`status = 'draft'`) serta memasukkan lomba secara cepat lewat **Quick-Paste** (paste URL/teks caption → AI ekstrak jadi draft → publish).
- Memperbaiki atau menonaktifkan peluang yang salah serta memantau status sumber crawler.
- Mengambil template pengumuman lomba siap kirim dari `whatsapp_broadcasts` (mode manual) atau memantau pengiriman otomatis (mode bot).

### Dosen *(V2)*

- Mencari lomba atau magang/loker untuk dibagikan kepada mahasiswa; rekomendasi awal mengikuti bidang keahlian dosen.
- Mencari mahasiswa yang memberi izin untuk kebutuhan riset, proyek, atau lomba. Pembentukan tim dan komunikasi berlangsung di luar aplikasi.

### Stakeholder / Pihak Luar *(V2)*

- Perusahaan, instansi, atau individu mengajukan akses kepada kampus dan baru dapat mencari talenta setelah akun disetujui admin CDC.
- Menulis kebutuhan dengan bahasa sendiri dan hanya menerima ringkasan talenta opt-in bebas identitas (tanpa nama, NIM, atau kontak). Tindak lanjut melalui CDC.

## 4. Prinsip Pengumpulan Informasi

- **Loker & magang**: V1 mulai dari Karirhub, RSS, dan JSON-LD publik, tanpa bypass login-wall atau CAPTCHA. Google Jobs API untuk cakupan LinkedIn/Jobstreet penuh merupakan adapter opsional saat anggaran tersedia. Crawler tidak membaca profil pengguna.
- **Lomba (AI Crawler by Keyword)**: agregator sumber publik dan `ddg_free` mencari kandidat terjadwal memakai matriks keyword lintas jurusan + operator negatif; URL disaring melalui `crawl_seen_urls`, lalu fakta diekstrak menjadi JSON dengan Ollama lokal atau free-tier LLM. Quick-Paste Admin tetap tersedia. Search API komersial opsional.
- **Simpan inti saja**: ekstrak judul, syarat peserta, kutipan bukti, tanggal, ringkasan, dan tautan resmi — bukan HTML mentah. Embedding dibuat dari ringkasan dan hanya diperbarui bila `content_hash` berubah.
- **Waktu & kelayakan nyata**: status, deadline, dan kelayakan kampus diperiksa sebelum publikasi. AI Chat hanya mencari data yang sudah tersimpan.

## 5. Roadmap 2 Fase

1. **V1 (Pilot Kampus — Data Profil Dummy)**:
   - Role `student` dan `admin_cdc` dengan seed data dummy (`db/seeds/`).
    - Jalankan dengan Skema Alternatif Awal Rp0: PostgreSQL FTS `tsvector` (Hybrid `tsvector` + `pgvector` opsional), crawler sumber publik, serta Ollama lokal atau free-tier LLM. Tidak wajib API key atau anggaran API berbayar.
    - Crawler loker Karirhub/RSS/JSON-LD, lomba via agregator + `ddg_free` + Quick-Paste Admin, serta broadcast WhatsApp `manual`/share link atau Telegram Bot gratis. Google Jobs API, Search API komersial, OpenAI, dan WA Gateway opsional saat anggaran tersedia.
2. **V2 (Lanjutan setelah pilot)**:
   - Integrasi data resmi kampus (impor CSV/Excel atau API SIAKAD saat tersedia).
   - Role `lecturer` (rekomendasi dosen pembimbing & pencarian mahasiswa/rekan lintas peran).
   - Role `stakeholder` eksternal dengan approval admin, `discovery_summary` bebas-PII, `audit_events`, dan kontrol pencabutan izin real-time.

Spesifikasi rinci tersedia di [PRD](prd.md), [arsitektur](arsitektur.md), [database schema](database-schema.md), [crawler & WA](crawler-dan-wa.md), dan [API](api.md).
