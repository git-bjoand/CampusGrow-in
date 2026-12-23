# PRD: CampusGrow-in

> Status: rancangan monorepo satu kampus dengan pemisahan tegas antara **V1 (Pilot)** dan **V2 (Lanjutan)**. V1 memakai Skema Alternatif Awal Rp0 dan tidak mewajibkan anggaran API berbayar. Mengacu pada [blueprint](blueprint.md).

## 1. Tujuan Produk

Mempermudah mahasiswa menemukan peluang nyata (lomba, magang, loker) untuk mengembangkan pengalaman dan karier, serta secara bertahap membantu dosen dan pihak luar menemukan talenta kampus. Kampus mengelola layanan sebagai bagian dari pembinaan mahasiswa dan pusat karier (CDC).

## 2. Pengguna dan Akses

| Role | Fase | Kebutuhan Utama |
| --- | --- | --- |
| `student` | V1 | Melihat Feed & rekomendasi personal, bertanya lewat AI Chat, dan mengelola profil mandiri. *(Pencarian dosen/rekan aktif di V2.)* |
| `admin_cdc` | V1 | Kurasi draft lomba/quick-paste, nonaktifkan peluang salah, pantau status crawler, kelola pengumuman WA. *(Impor resmi & approval stakeholder aktif di V2.)* |
| `lecturer` | V2 | Rekomendasi/eksplorasi peluang sesuai keahlian; pencarian mahasiswa untuk riset, proyek, dan lomba. |
| `stakeholder` | V2 | Mencari ringkasan talenta eksternal opt-in setelah akun disetujui admin; tindak lanjut lewat CDC. |

Publik tanpa akun hanya dapat melihat informasi layanan (dan mengajukan akses stakeholder pada V2), tidak dapat menjelajahi database mahasiswa. Identitas dan role selalu berasal dari session server.

## 3. Kebutuhan Fungsional & Kriteria Penerimaan

| ID | Kebutuhan | Fase | Kriteria Penerimaan |
| --- | --- | --- | --- |
| FR-01 | Data dummy & profil mandiri | V1 | Data program studi, akun, dan identitas akademik mahasiswa memakai seed data dummy (`db/seeds/`). Field akademik tetap read-only dari sisi mahasiswa, sementara profil mandiri (`interests`, `skills`, `experiences`, `open_to_discovery`) bisa diubah lewat API internal. Tidak ada integrasi API SIAKAD eksternal di V1. |
| FR-02 | Ingestion loker/magang lintas platform | V1 | `services/engine` mengambil listing melalui Karirhub, RSS, dan JSON-LD publik tanpa bypass login/CAPTCHA. Google Jobs API untuk cakupan LinkedIn/Jobstreet penuh adalah adapter opsional saat anggaran tersedia. Menyimpan `platform_origin`, dedup lintas portal, dan hanya mempublikasikan listing dengan `valid_until` jelas. |
| FR-03 | AI Crawler Lomba by Keyword + Quick-Paste | V1 | Worker memakai agregator sumber publik dan `ddg_free` dengan matriks keyword lintas jurusan + operator negatif, menyaring URL berulang via `crawl_seen_urls`, dan mengekstrak JSON via Ollama lokal atau free-tier LLM. Kandidat confidence tinggi + syarat lengkap auto-publish; kandidat ambigu ditahan sebagai `'draft'`. Panel admin menyediakan Quick-Paste teks/URL. Search API komersial opsional saat anggaran tersedia. |
| FR-04 | Feed/filter SQL & personalisasi tanpa mengunci bidang | V1 | Halaman Feed memakai query SQL langsung (filter jenis, lokasi, platform, kategori, urutan terbaru/deadline, pagination) tanpa LLM. Rekomendasi AI Chat mengutamakan profil; pertanyaan eksplisit lintas bidang mengikuti permintaan pengguna. Profil kosong tetap mendapat hasil. |
| FR-05 | AI Chat read-only berbasis database | V1 | Chat hanya memanggil fungsi baca database (`search_jobs`, `search_competitions` di V1). Kartu hasil (`items[]`) selalu dibangun backend dari DB (judul, ringkasan, alasan berbasis data, deadline bila ada, tautan asli). Jika kosong, AI tidak browsing atau mengarang. |
| FR-06 | Kelayakan & ketepatan waktu | V1 | Peluang kedaluwarsa atau lomba khusus kampus lain tidak muncul di rekomendasi. Tanggal buka (`opens_at`) boleh `NULL`; jika terisi di masa depan, lomba belum masuk daftar buka sekarang. Syarat pribadi yang belum pasti dijelaskan apa adanya, bukan dijanjikan lolos. |
| FR-07 | Live Announcement satu arah | V1 | Lomba `'published'` yang layak untuk kampus dan belum melewati deadline otomatis masuk antrean `whatsapp_broadcasts` dengan template ter-render dari `competitions` (tanpa LLM). Mendukung WhatsApp `manual` (salin/share link & tandai terkirim) atau Telegram Bot gratis; WA Gateway berbayar opsional. |
| FR-08 | Kurasi pengecualian admin | V1 | Admin dapat menambah draft lomba (Quick-Paste), meninjau draft AI Crawler, memperbaiki syarat/tanggal/tautan, mengarsipkan peluang yang salah, serta memantau `crawl_sources` dan `whatsapp_broadcasts`. Tidak ada approval wajib untuk setiap hasil crawler loker. |
| FR-09 | Pencarian dosen pembimbing & rekan | V2 | Mahasiswa dapat mencari dosen (`open_to_supervision`) dan rekan lomba (`open_to_competition`); dosen dapat mencari mahasiswa (`open_to_research`/`open_to_competition`). Komunikasi dan pembentukan tim berlangsung di luar aplikasi. |
| FR-10 | Pencarian talenta stakeholder & audit | V2 | Akun stakeholder yang belum `is_active = true` ditolak backend. Backend & LLM hanya menerima `discovery_summary` bebas-PII dari mahasiswa yang `open_to_work = true`. Perubahan akses, opt-in, dan pencarian sensitif dicatat di `audit_events` tanpa menyimpan profil mentah. |

## 4. Perilaku Rekomendasi

- **Pertanyaan personal** (*"lomba apa yang cocok buat saya?"*): gunakan `interests`, `skills`, dan `experiences` pengguna untuk membentuk query semantik/ranking.
- **Pertanyaan eksplisit** (*"cari lomba bisnis"* atau *"magang desain di Bandung"*): prioritaskan maksud pertanyaan; jangan memfilter atau menenggelamkan hasil karena profil lama.
- **Daftar umum**: gunakan SQL metadata langsung dengan pagination di halaman Feed, tanpa ambang kemiripan embedding.
- **Kejujuran data**: skill/minat bersifat teks bebas (tanpa taksonomi global atau verifikasi sertifikat). Jangan tampilkan persentase kecocokan buatan atau menjamin lolos seleksi. Jika skill di listing tidak tercatat di profil, nyatakan *"belum tercatat"*, bukan *"tidak mampu"*.
- **Aturan loker vs lomba**: jangan mengarang syarat semester/jenjang loker tanpa dasar listing. Untuk lomba, syarat penyelenggara (`eligibility`) adalah batas nyata bila diketahui.

## 5. Tanggung Jawab & Prasyarat Kampus

- Menunjuk pemilik operasional (CDC/kemahasiswaan), kurator lomba, dan penanggung jawab grup WhatsApp.
- Menyediakan daftar nama/alias kampus, zona waktu, kontak resmi CDC, dan kebijakan privasi (UU PDP).
- V1 dapat berjalan tanpa API berbayar memakai sumber publik, PostgreSQL FTS `tsvector`, dan Ollama lokal atau free-tier. Anggaran LLM/embedding, Search API komersial, dan Google Jobs API hanya diperlukan bila memilih adapter berbayar.
- *(V2)* Menyediakan data resmi SIAKAD untuk menggantikan seed data dummy.

## 6. Evaluasi Pilot (V1)

Uji dengan sampel peluang dan profil mahasiswa dummy:
- Apakah peluang dari crawler (loker lintas platform & lomba by keyword) masih aktif, akurat, dan tautannya valid?
- Apakah pertanyaan lintas bidang tidak terkunci pada minat historis?
- Apakah antrean `whatsapp_broadcasts` ter-render rapi tanpa duplikat dan waktu kurasi draft tetap ringan?
- Pantau biaya token LLM/Search API dan kesehatan worker melalui `crawl_sources` serta log standar.

## 7. Di Luar Scope (Out of Scope)

- **Integrasi API ke SIAKAD atau sistem eksternal kampus** (saat ini memakai seed data dummy di `db/seeds/`).
- Parsing CV otomatis, verifikasi sertifikat, dan RAG dokumen guidebook per halaman.
- Multi-campus SaaS, taksonomi/kamus alias skill global, rumus scoring berbobot, dan cache ranking.
- Sistem rekrutmen, histori lamaran, inbox undangan, manajemen tim/bimbingan/proyek, workflow laporan pengguna, dan analitik khusus.
- Approval manual untuk setiap broadcast atau setiap item crawler loker.
- Otomasi bypass login, CAPTCHA, Turnstile, atau rate limit portal pihak ketiga.

## 8. Risiko dan Mitigasi

| Risiko | Mitigasi |
| --- | --- |
| LinkedIn, Jobstreet, dan portal lain membatasi scraping langsung | Mulai dari Karirhub, RSS, dan JSON-LD publik; Google Jobs API untuk cakupan penuh bersifat opsional berbayar. Jangan mengakali anti-bot/login. |
| Lomba dari keyword tercampur berita pemenang atau lomba SMA | Pakai operator negatif wajib, pre-filter regex, `crawl_seen_urls` untuk mencegah LLM ulang, dan tahan kasus ambigu sebagai `'draft'`. |
| Lomba hanya rilis di Instagram / poster gambar | Gunakan fitur Quick-Paste Admin yang memakai ulang ekstraktor LLM yang sama. |
| WhatsApp API resmi tidak mendukung kirim ke grup biasa | Gunakan `WA_DELIVERY_MODE=manual` (copy/mark-sent dari `whatsapp_broadcasts`) di V1; jangan mengandalkan konektor tidak resmi yang rawan ban. |
| Friksi pengisian profil mahasiswa | V1 cukup 1 profil + 1 toggle opt-in; profil kosong tetap dapat menjelajahi peluang. |
| Bias personalisasi | Pertanyaan eksplisit mengalahkan profil; Feed umum tersedia tanpa personalisasi. |
| Kebocoran PII pada fitur stakeholder (V2) | Tunda ke V2; pisahkan `discovery_summary` bebas-PII, saring di backend sebelum masuk ke LLM, terapkan rate limit dan `audit_events`. |
| Biaya model & kuota Search API | V1 memakai FTS `tsvector`, Ollama lokal/free-tier, agregator publik/`ddg_free`, dan Quick-Paste. Search API komersial dan embedding berbayar opsional; cache URL di `crawl_seen_urls` dan buat ulang embedding hanya saat `content_hash` berubah. |
