# PRD: CampusGrow-in

Produk kompetisi Tech League 2026 GDGoC IPB untuk menghubungkan talenta kampus dengan peluang dan kolaborasi.

## Tujuan & Target Pengguna

MVP melayani satu kampus dengan empat role terautentikasi: `student`, `lecturer`, `stakeholder`, dan `admin_cdc`, serta akses `guest` terbatas di `/chat`. Data mahasiswa, dosen, dan program studi memakai master data dummy sintetis. Produk membantu pengguna menemukan peluang, memahami skill-gap, berkolaborasi, dan mengelola informasi melalui persetujuan yang tepat.

## Target Wajib (Must-Have MVP)

- **FR-01 | Role dan data demo:** empat role terautentikasi dapat menjalankan tugas sesuai hak akses; stakeholder perlu disetujui admin. Mahasiswa dan dosen mendaftar/mengaktivasi akun dengan mencocokkan email kampus serta NIM atau NIDN/NIP ke master data akademik, lalu menetapkan password baru; bukan akun massal berpassword default.
- **FR-02 | Chat-first:** `/chat` menjadi pengalaman utama dengan panel **Langkah Agen**, kartu hasil dari database, dan modal detail.
- **FR-03 | Halaman inti:** `/admin` menyediakan empat tab: Validasi & Akses, Kurasi Peluang, Profil & Master Akademik, serta WhatsApp & Log. Halaman sekunder meliputi `/`, `/login`, dan `/profile`.
- **FR-04 | Rekomendasi personal:** peluang paling cocok tampil di atas; bidang lain tetap dapat ditampilkan sebagai opsi di bawah.
- **FR-05 | Skill-gap:** mahasiswa memperoleh analisis gap terhadap tujuan/peran dan saran belajar atau pengalaman yang relevan.
- **FR-06 | Profil private-by-default:** `open_to_discovery = false`, `show_whatsapp_to_public = false`. Pemilik mengatur bio/ringkasan, skill, minat, item profil LinkedIn-style di `profile_items`, nomor WhatsApp, dan kedua toggle. Item bertipe `experience`, `project`, `achievement`, atau `publication` memuat judul, organisasi, periode, deskripsi peran/capaian, serta bukti opsional langsung di item berupa `project_url` atau lampiran `attachment_url`/`attachment_label`. Field akademik tetap read-only. Profil terbuka dapat dilihat role berizin; guest hanya menerima proyeksi publik terbatas.
- **FR-07 | Kolaborasi:** mahasiswa dapat menemukan dosen yang membuka supervisi dan rekan yang membuka profil; dosen dapat menemukan peluang dan talenta opt-in.
- **FR-08 | Pencarian talenta:** stakeholder ter-approve hanya menemukan mahasiswa yang secara sadar membuka profil.
- **FR-08a | Guest `/chat`:** tanpa login, hanya tool `search_students` dengan `open_to_discovery=true`, maksimal 5 profil/query. Hanya nama, prodi, angkatan, ringkasan skill/minat, tautan publik, dan WhatsApp bila `show_whatsapp_to_public=true`. NIM, email kampus, IPK, proyek privat, dosen, loker/lomba internal tidak pernah dikirim. Kuota harian **10 pesan/hari** per `IP + guest_id` (reset pukul 00:00 WIB/UTC+7 pada counter in-memory MVP) dan rate limit **3 request/menit** per `IP + guest_id`, memakai counter in-memory ringan tanpa Redis wajib. `guest_id` disimpan di cookie HttpOnly `cg_guest_id` (UUID v4, `SameSite=Lax`, `Path=/`, `Max-Age=2592000`) yang dibuat `apps/api` pada request guest pertama tanpa session login. Habis kuota, UI menawarkan login atau pengajuan akun stakeholder terverifikasi.
- **FR-08b | Session guest:** backend stateless; guest tidak ditulis ke `chat_sessions`. Browser menyimpan riwayat sementara dan mengirim sliding window maksimal 6 pesan tunggal terakhir (3 pasang user/assistant) ke `POST /api/v1/chat`. Saat guest login di tengah hari, setelah login memakai cookie HttpOnly `cg_session`, limit guest tidak lagi berlaku untuk sesi terlogin dan percakapan baru mulai disimpan di `chat_sessions`; riwayat sementara browser tidak wajib dimigrasikan ke DB di MVP. Stakeholder terverifikasi tetap lapisan kedua dengan akses dan kuota lebih besar setelah persetujuan `admin_cdc`.
- **FR-09 | HITL #1, kurasi lomba:** confidence-gated competition masuk ke Approval Gate `/admin` sebelum publikasi/pengumuman sesuai ambang dan aturan.
- **FR-10 | HITL #2 dan WhatsApp:** perubahan profil/privasi yang diusulkan lewat chat menunggu persetujuan melalui `agent_pending_actions`. Pengumuman lomba ke grup WhatsApp bersifat satu arah.

Kontrak data dan endpoint tetap mengacu pada [database-schema.md](database-schema.md) dan [api.md](api.md). Ketentuan kompetisi Tech League 2026 GDGoC IPB tetap berlaku.

## Ruang Bebas Tim

Strategi crawler/ekstraksi, keyword, prompt engineering, ranking dan UX visual, serta pilihan library dan gateway WhatsApp bebas dieksplorasi selama memenuhi kontrak database dan API.

## Batasan Wajib (Out of Scope / Guardrails)

- Tidak ada integrasi API SIAKAD eksternal; data master demo sintetis. Produksi dapat mengganti validasi master data dengan API SIAKAD/SSO tanpa mengubah alur UI.
- Tidak ada OCR atau verifikasi keaslian sertifikat untuk lampiran opsional di dalam `profile_items`.
- Tidak ada auto-scrape profil LinkedIn pengguna.
- Tidak boleh bypass login-wall atau CAPTCHA.
