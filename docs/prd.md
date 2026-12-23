# PRD: CampusGrow-in

> Rancangan produk kompetisi Tech League 2026 GDGoC IPB. CampusGrow-in menghubungkan talenta satu perguruan tinggi dengan kebutuhan ekonomi digital melalui peluang, pembelajaran, kolaborasi, proyek, dan pengumuman kampus.

## 1. Tujuan dan batas produk

Produk membantu mahasiswa menemukan peluang dan menutup skill-gap, dosen menemukan peluang serta kolaborator, dan stakeholder yang disetujui menemukan talenta yang secara sadar membuka profil. Admin CDC mengelola kualitas informasi dan pengumuman dengan persetujuan manusia pada kasus yang perlu ditinjau.

Data prodi, mahasiswa, dan dosen pada MVP berupa data dummy/sintetis di `db/seeds/`. Tidak ada API SIAKAD eksternal. Semua role `student`, `lecturer`, `stakeholder`, dan `admin_cdc` aktif dalam core MVP.

## 2. Struktur antarmuka

- `/chat` adalah UI AI Chat murni. Pencarian peluang, skill-gap, dosen/rekan, dan talenta semuanya melalui chat, tanpa area eksplorasi terpisah. Respons menampilkan jawaban ringkas, panel **Langkah Agen** (ringkasan langkah dan tool, bukan chain-of-thought internal), serta kartu data terstruktur dari DB. Kartu dapat dibuka ke modal/drawer detail.
- `/admin` adalah panel CDC dengan empat tab: **Lomba & Approval Gate (HITL)**, **Broadcast WA**, **Sumber Crawler**, dan **Pengecualian & Akses** (arsip loker salah dan approval stakeholder).
- `/` adalah landing ringkas dan CTA Masuk, dengan auto-redirect jika sudah login. `/login` memakai akun dummy lokal (email dan password) serta quick-demo untuk pengembangan.
- `/profile` menampilkan data akademik read-only dan profil mandiri editable: `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, `public_contact`, dan `open_to_discovery`. Default `open_to_discovery = false` berarti Private.
- WhatsApp digunakan hanya untuk pengumuman lomba satu arah ke grup resmi kampus.

## 3. Kebutuhan fungsional

| ID | Kebutuhan | Kriteria penerimaan |
| --- | --- | --- |
| FR-01 | Akun, role, dan data sintetis | Sistem mendukung `student`, `lecturer`, `stakeholder`, dan `admin_cdc`. Akun login lokal memakai email/password. Data prodi, mahasiswa, dan dosen berasal dari `db/seeds/`; tidak ada API SIAKAD eksternal. Stakeholder tidak dapat menggunakan fitur sebelum disetujui admin. |
| FR-02 | Chat-first dan hasil terstruktur | Semua pencarian inti terjadi di `/chat`, tanpa area eksplorasi terpisah. Chat menunjukkan jawaban ringkas, **Langkah Agen**, dan kartu hasil yang dibangun dari baris database. Kartu membuka modal/drawer detail. Jika tidak ada data, sistem menyatakan belum ada hasil dan tidak mengarang atau diam-diam browsing. |
| FR-03 | Rekomendasi lomba dan loker/magang | Mahasiswa dapat meminta peluang secara personal atau eksplisit. Hasil paling cocok tampil lebih dahulu, sementara bidang lain yang relevan tetap tersedia di urutan bawah sebagai opsi. Profil kosong tetap memperoleh hasil umum; profil tidak menjadi syarat untuk mencari. Peluang kedaluwarsa tidak direkomendasikan. |
| FR-04 | Skill-gap dan jalur belajar | Mahasiswa dapat menanyakan gap untuk peran tertentu, misalnya “kalau magang di posisi X kurangnya apa?”. Sistem membandingkan kebutuhan yang tercatat pada peluang dengan skill/pengalaman yang tersedia, menyebut bagian yang belum tercatat secara jujur, lalu menyarankan pembelajaran atau pengalaman yang relevan. Sistem tidak menyatakan mahasiswa tidak mampu. |
| FR-05 | Profil mahasiswa dan privasi | Mahasiswa dapat mengedit `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, dan `public_contact`; data akademik tetap read-only. `open_to_discovery` default `false` (Private). Profil Private tidak pernah muncul dalam hasil pencarian mahasiswa/talenta. |
| FR-06 | Kolaborasi dosen dan rekan | Mahasiswa dapat mencari dosen dengan `open_to_supervision = true` dan rekan lomba dengan `open_to_discovery = true`. Dosen dapat mencari peluang untuk dibagikan dan mahasiswa opt-in untuk riset, proyek, atau lomba. Hasil pencarian tidak membocorkan profil mahasiswa Private. |
| FR-07 | Pencarian talenta untuk stakeholder | Setelah persetujuan admin, stakeholder menjelaskan kebutuhan proyek dalam bahasa biasa. Agen menampilkan hanya mahasiswa `open_to_discovery = true`, dengan profil, skills, experiences, portfolio/karya, certificates, dan `public_contact` yang tersedia untuk membantu penilaian dan tindak lanjut. Mahasiswa Private tidak pernah muncul, termasuk dalam jawaban teks atau kartu. |
| FR-08 | Crawler loker/magang | Engine mendukung sumber LinkedIn, Jobstreet, Glints, Kalibrr, dan Karirhub melalui adapter yang diizinkan dan menyimpan asal platform serta URL. Crawler tidak melewati CAPTCHA, login-wall, atau pembatasan akses. Item yang salah dapat diarsipkan admin. |
| FR-09 | AI Crawler lomba berbasis keyword | Engine menemukan kandidat lomba berdasarkan keyword, menyimpan URL yang sudah dilihat di `crawl_seen_urls`, dan mengekstrak field terstruktur termasuk confidence, kelayakan kampus, tanggal, serta `eligibility_quote`. Admin juga dapat Quick-Paste URL/teks, termasuk caption Instagram. Kandidat tidak otomatis dianggap benar hanya karena ditemukan crawler. |
| FR-10 | Confidence gate lomba dan WhatsApp (HITL #1) | Jika `ai_confidence >= 0.85`, `campus_eligible = true`, dan field wajib lengkap, sistem dapat auto-publish sebagai `published` dan membuat antrean `whatsapp_broadcasts`. Confidence `0.50 <= ai_confidence < 0.85` atau syarat/tanggal ambigu ditahan sebagai `draft`, dengan skor dan `eligibility_quote` untuk keputusan Admin **Approve & Kirim WA** atau **Reject**. Confidence `< 0.50`, bukan lomba, atau kedaluwarsa ditolak ke `crawl_seen_urls`. `WA_DELIVERY_MODE=manual` atau `WA_REQUIRE_APPROVAL=true` memaksa approval manual. WhatsApp tetap satu arah. |
| FR-11 | Konfirmasi perubahan profil via chat (HITL #2) | Permintaan mahasiswa untuk mengubah skill, minat, pengalaman/portofolio, kontak, atau status Private/Public menghasilkan `agent_pending_actions` dan kartu **Approve / Reject**. Tabel `students` hanya diperbarui setelah persetujuan eksplisit. Admin CDC mengelola empat tab operasional yang dijelaskan di atas, termasuk approval stakeholder dan pemantauan `crawl_sources`. |

## 4. Prinsip kualitas hasil dan keselamatan

- Semua tool dibatasi berdasarkan role dari session server, bukan role yang dikirim pengguna dalam isi chat.
- **Langkah Agen** menjelaskan urutan kerja dan tool yang digunakan dengan ringkas; jangan tampilkan penalaran internal tersembunyi, kredensial, atau data yang tidak berhak dilihat pengguna.
- Kartu peluang dan talenta berasal dari DB. Ringkasan dapat menjelaskan relevansi, tetapi tidak boleh mengubah fakta sumber atau menjanjikan penerimaan kerja/kemenangan lomba.
- Personalisasi mengurutkan, bukan mengunci. Permintaan eksplisit pengguna mengalahkan minat lama, dan hasil lintas bidang tetap dapat ditemukan.
- Mahasiswa Private tidak boleh masuk ke kandidat, ringkasan, kartu, maupun jawaban stakeholder. `public_contact` hanya disajikan pada jalur akses yang telah diizinkan.
- Pengumuman WhatsApp adalah pengiriman satu arah ke grup resmi kampus. Pengelolaan pengiriman mengikuti antrean dan mode manual/otomatis yang dikonfigurasi.

## 5. Di luar scope (Out of Scope)

- Integrasi API SIAKAD atau sistem eksternal kampus; data akademik tetap seed sintetis pada MVP.
- Parser CV otomatis.
- OCR atau verifikasi keaslian sertifikat.
- Pengambilan otomatis/scraping profil LinkedIn milik pengguna.
- Bypass CAPTCHA, login-wall, Turnstile, atau pembatasan akses sumber.
- Jaminan diterima kerja, lolos seleksi, atau menang lomba.
- Pengiriman pesan WhatsApp dua arah, inbox rekrutmen, dan komunikasi proyek di dalam aplikasi.

## 6. Kriteria demo kompetisi

1. Mahasiswa meminta lomba atau magang; hasil paling cocok berada di atas, opsi bidang lain tetap tampak, dan langkah agen serta kartu DB terlihat.
2. Mahasiswa menanyakan skill-gap posisi magang dan memperoleh saran belajar/pengalaman yang terkait kebutuhan posisi.
3. Dosen mencari peluang untuk dibagikan atau mahasiswa opt-in; stakeholder yang telah disetujui mencari kandidat proyek dan hanya melihat profil Public.
4. Admin meninjau lomba ambigu dengan confidence serta kutipan bukti, menyetujui/menolak, dan melihat antrean WhatsApp.
5. Mahasiswa meminta perubahan profil melalui chat; perubahan baru tersimpan setelah Approve, sedangkan Reject tidak mengubah data.
