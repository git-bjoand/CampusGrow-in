# Rancangan UI dan Halaman CampusGrow-in

Dokumen ini menetapkan UI chat-first CampusGrow-in dengan lima route. `/chat` menjadi ruang utama semua role aktif (`student`, `lecturer`, dan `stakeholder` yang disetujui admin); `/admin` menyatukan pekerjaan CDC dalam empat tab. Data peluang dan aksi tetap bersumber dari API dan database, bukan dikarang oleh model.

## Checklist Fitur Wajib Platform (Acuan Pembuat UI)

- [ ] `/`: landing satu layar, ringkasan produk yang faktual, CTA **Masuk** ke `/login`.
- [ ] `/login`: form email/password dan quick-demo hanya untuk lingkungan lokal/demo; feedback validasi dan kegagalan login.
- [ ] `/chat`: satu tempat untuk semua pencarian melalui bahasa natural; tampilkan jawaban, `steps[]` sebagai Langkah Agen, kartu `items[]` dari DB, rekomendasi belajar bila relevan, dan detail kartu via modal/drawer. Dukung loading/kosong/error serta HITL #2 untuk perubahan profil.
- [ ] `/profile` (student): data akademik read-only; edit `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, `public_contact`, dan toggle `open_to_discovery` default Private; tampilkan validasi, status simpan, dan error.
- [ ] `/admin` (khusus `admin_cdc`), langsung ke empat tab operasional:
  - [ ] **Lomba & Approval**: daftar/filter lomba, confidence dan bukti eligibility, Quick-Paste, trigger crawler, review/publish/reject/archive dengan konfirmasi.
  - [ ] **Broadcast WA**: antrean, mode manual/bot, status, preview pesan, mark sent/retry sesuai aksi API.
  - [ ] **Sumber Crawler**: sumber, tipe/adapter, aktif/nonaktif, crawl terakhir, dan error.
  - [ ] **Pengecualian & Akses**: arsipkan loker yang salah dan tinjau/aktifkan/nonaktifkan stakeholder.

## Yang Dilarang / Jangan Over-Engineer di UI

- **Tidak ada halaman Overview atau Dashboard Analytics**, di `/admin` maupun route lain. Dilarang membuat double chart, pie chart, bar chart, grafik tren, atau deretan kartu KPI/statistik. `/admin` langsung menampilkan empat tab operasional; bila membantu, gunakan badge counter kecil pada label tab, misalnya `Lomba & Approval (2 draft)`.
- **Tidak ada halaman Feed atau Explore terpisah.** Semua pencarian dilakukan lewat `/chat`; detail dibuka dari kartu hasil melalui modal/drawer.
- **Tidak ada fitur di luar MVP:** chat/DM antar-pengguna, manajemen tim/slot, bookmark/favorit, lonceng notifikasi real-time, upload file CV/sertifikat (cukup tautan/teks), atau histori chat persisten di server.

## Prinsip antarmuka

- Landing satu layar mengarahkan pengguna ke login. Setelah masuk, role dan session ditetapkan server.
- Jawaban chat ringkas; detail alasan proses dapat dibuka tanpa mengganggu percakapan. Data hasil ditampilkan dari record database yang terstruktur.
- Halaman data memiliki state loading, kosong, dan error yang dibedakan.
- Browser memanggil `/api/v1/*` same-origin; API memeriksa autentikasi, role, dan izin pada setiap aksi.

## 2 Halaman Utama (Index)

### `/chat` - AI Chat

Ini murni AI Chat tanpa feed SQL terpisah. Chat mengirim pertanyaan bahasa natural ke API dan menampilkan jawaban ringkas, rekomendasi belajar untuk menutup skill-gap, serta hasil yang tersedia.

- Panel collapsible **Langkah Agen** merender `steps[]` dari hasil proses agar pengguna dapat melihat langkah yang relevan.
- Kartu hasil terstruktur berasal dari `items[]` yang dibentuk backend dari baris DB. Klik kartu membuka modal/drawer detail; tautan sumber asli ditampilkan bila tersedia.
- Riwayat percakapan hanya disimpan di browser selama sesi kecuali kontrak penyimpanan server ditambahkan secara eksplisit.
- Saat mahasiswa meminta perubahan profil atau privasi melalui chat, tampilkan kartu konfirmasi HITL #2 dari `agent_pending_actions` dengan aksi **Approve** dan **Reject**. Perubahan baru diterapkan sesudah persetujuan; tampilkan status dan hasil aksi.
- Bila LLM atau embedding tidak aktif, labeli jawaban berbasis aturan/template atau retrieval FTS secara jujur. State kosong tidak mengarang peluang.

### `/admin` - Panel Admin CDC

Satu halaman admin dengan empat tab ringkas, bukan sub-route terpisah. Akses dibatasi role `admin_cdc` oleh server.

1. **Lomba & Approval Gate HITL**: kelola status `draft`, `published`, `rejected`, `archived`; tampilkan skor `ai_confidence` dan kutipan bukti `eligibility_quote`; sediakan Quick-Paste dan trigger crawler. Jika `ai_confidence >= 0.85`, `campus_eligible = true`, dan semua field wajib lengkap, proses auto-publish serta antrekan broadcast kecuali `WA_REQUIRE_APPROVAL=true`. Confidence `0.50–0.84` atau data ambigu ditahan sebagai `draft` untuk review manusia sebelum di-publish. Tampilkan validasi dan konfirmasi pada aksi manual.
2. **Broadcast WA**: daftar `whatsapp_broadcasts`, mode `manual` atau `bot`, status pengiriman, pesan yang akan dikirim, dan aksi sesuai kemampuan endpoint. Pengiriman hanya pengumuman lomba satu arah ke grup resmi.
3. **Sumber Crawler**: kelola/lihat `crawl_sources`, tipe target dan adapter, status aktif, hasil crawl terakhir, serta error.
4. **Pengecualian & Akses**: arsipkan loker yang salah; tinjau dan setujui akun `stakeholder` sebelum aksesnya aktif. Tampilkan konfirmasi serta hasil setiap aksi.

## 3 Halaman Sekunder

### `/`

Landing satu layar yang menjelaskan CampusGrow-in secara ringkas dan memiliki CTA **Masuk** menuju `/login`.

### `/login`

Form login dengan akun dummy dan quick-demo untuk lingkungan demo. Quick-demo tidak menggantikan pemeriksaan session/role server dan tidak tersedia sebagai jalan pintas produksi.

### `/profile`

- Data akademik read-only: identitas mahasiswa, program studi, fakultas, jenjang, semester, status akademik, dan email sesuai data yang tersedia.
- Field yang dapat diedit: `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, dan `public_contact`.
- Satu toggle **Private/Public** untuk `open_to_discovery`, default `false`. Private tidak mengizinkan discovery; Public berarti pengguna memberi opt-in sesuai pemeriksaan izin backend.
- Perubahan melalui chat menggunakan kartu konfirmasi HITL #2. Form profil menampilkan validasi, status tersimpan, serta kegagalan penyimpanan.

## Media Terusan: WhatsApp

WhatsApp digunakan untuk pengumuman lomba satu arah ke grup resmi. Admin meninjau publikasi terlebih dahulu; broadcast manual atau bot mengikuti status `whatsapp_broadcasts`. WhatsApp bukan kanal pencarian atau percakapan dua arah dengan mahasiswa.

## Pemetaan route dan akses

| Route | Tujuan | Akses |
| --- | --- | --- |
| `/` | Landing satu layar dan CTA Masuk | Publik |
| `/login` | Login akun dummy dan quick-demo | Publik |
| `/chat` | AI Chat, hasil DB, Langkah Agen, dan konfirmasi HITL #2 | Semua role aktif terautentikasi: `student`, `lecturer`, dan `stakeholder` yang disetujui admin |
| `/profile` | Data akademik read-only dan profil mandiri | Mahasiswa terautentikasi |
| `/admin` | Empat tab panel CDC | `admin_cdc` |

Role `lecturer` dan `stakeholder` yang disetujui admin menggunakan `/chat` sesuai izin masing-masing; tidak menambah route dari daftar kanonis ini. Semua aksi tetap memerlukan pemeriksaan backend.

