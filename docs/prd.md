# PRD: CampusGrow-in

Produk kompetisi Tech League 2026 GDGoC IPB untuk menghubungkan talenta kampus dengan peluang dan kolaborasi.

## Tujuan & Target Pengguna

MVP melayani satu kampus dengan empat role: `student`, `lecturer`, `stakeholder`, dan `admin_cdc`. Data mahasiswa, dosen, dan program studi menggunakan data dummy sintetis. Produk membantu pengguna menemukan peluang, memahami skill-gap, berkolaborasi, dan mengelola informasi melalui persetujuan yang tepat.

## Target Wajib (Must-Have MVP)

- **FR-01 | Role dan data demo:** empat role dapat menjalankan tugas sesuai hak akses; stakeholder perlu disetujui admin.
- **FR-02 | Chat-first:** `/chat` menjadi pengalaman utama dengan panel **Langkah Agen**, kartu hasil dari database, dan modal detail.
- **FR-03 | Halaman inti:** `/admin` menyediakan empat tab: Lomba & Approval Gate, Broadcast WA, Sumber Crawler, dan Pengecualian & Akses. Halaman sekunder meliputi `/`, `/login`, dan `/profile`.
- **FR-04 | Rekomendasi personal:** peluang paling cocok tampil di atas; bidang lain tetap dapat ditampilkan sebagai opsi di bawah.
- **FR-05 | Skill-gap:** mahasiswa memperoleh analisis gap terhadap tujuan/peran dan saran belajar atau pengalaman yang relevan.
- **FR-06 | Profil private-by-default:** `open_to_discovery = false`. Profil yang dibuka pemiliknya boleh terlihat oleh rekan, dosen, dan stakeholder ter-approve, termasuk tautan karya/portofolio/sertifikat/kontak yang diizinkan.
- **FR-07 | Kolaborasi:** mahasiswa dapat menemukan dosen yang membuka supervisi dan rekan yang membuka profil; dosen dapat menemukan peluang dan talenta opt-in.
- **FR-08 | Pencarian talenta:** stakeholder ter-approve hanya menemukan mahasiswa yang secara sadar membuka profil.
- **FR-09 | HITL #1, kurasi lomba:** confidence-gated competition masuk ke Approval Gate `/admin` sebelum publikasi/pengumuman sesuai ambang dan aturan.
- **FR-10 | HITL #2 dan WhatsApp:** perubahan profil/privasi yang diusulkan lewat chat menunggu persetujuan melalui `agent_pending_actions`. Pengumuman lomba ke grup WhatsApp bersifat satu arah.

Kontrak data dan endpoint tetap mengacu pada [database-schema.md](database-schema.md) dan [api.md](api.md). Ketentuan kompetisi Tech League 2026 GDGoC IPB tetap berlaku.

## Ruang Bebas Tim

Strategi crawler/ekstraksi, keyword, prompt engineering, ranking dan UX visual, serta pilihan library dan gateway WhatsApp bebas dieksplorasi selama memenuhi kontrak database dan API.

## Batasan Wajib (Out of Scope / Guardrails)

- Tidak ada integrasi API SIAKAD eksternal; data demo sintetis.
- Tidak ada OCR atau verifikasi keaslian sertifikat.
- Tidak ada auto-scrape profil LinkedIn pengguna.
- Tidak boleh bypass login-wall atau CAPTCHA.
