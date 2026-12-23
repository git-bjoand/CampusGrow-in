# Blueprint Produk: CampusGrow-in

> Ekosistem pengembangan talenta untuk satu perguruan tinggi, dirancang untuk tema Tech League 2026 GDGoC IPB, “Agentic Era: Human-AI Collaboration in the Digital Economy”.

## 1. Masalah dan misi

Ekonomi digital membutuhkan talenta yang siap mengerjakan kebutuhan industri, UMKM, dan proyek digital. Di kampus, informasi lomba dan magang tersebar, sementara kemampuan mahasiswa, kesempatan belajar, dosen pembimbing, rekan, dan kebutuhan proyek belum terhubung dalam satu alur. Kesenjangan ini membuat peluang sulit ditemukan dan potensi mahasiswa sulit terlihat.

CampusGrow-in menjembatani *digital talent gap* itu melalui satu ekosistem: lomba, loker/magang, analisis skill-gap dan jalur belajar, kolaborasi dosen/rekan, proyek stakeholder, serta pengumuman lomba satu arah melalui WhatsApp. AI membantu mencari, menyusun, dan menjelaskan hasil; manusia tetap memegang keputusan yang berdampak.

Ruang lingkupnya satu perguruan tinggi. Data prodi, mahasiswa, dan dosen adalah sintetis dan disimpan melalui `db/seeds/`. Tidak ada integrasi API SIAKAD eksternal pada MVP kompetisi.

## 2. Permukaan produk

### Halaman utama

| Rute | Fungsi |
| --- | --- |
| `/chat` | Satu-satunya antarmuka pencarian peluang, skill-gap, dosen, rekan, dan talenta. Pengguna bertanya dalam bahasa biasa. Jawaban ringkas disertai panel kecil **Langkah Agen** yang memperlihatkan tahapan dan tool yang dipanggil, serta kartu hasil terstruktur yang sumbernya database. Kartu membuka detail dalam modal/drawer. Tidak ada feed atau halaman eksplorasi terpisah. |
| `/admin` | Panel operasional CDC untuk `admin_cdc`, dengan tab **Lomba & Approval Gate (HITL)**, **Broadcast WA**, **Sumber Crawler**, dan **Pengecualian & Akses**. Tab terakhir mencakup arsip loker salah dan persetujuan akun stakeholder. |

### Halaman sekunder dan kanal

| Rute/kanal | Fungsi |
| --- | --- |
| `/` | Landing page ringkas dengan CTA Masuk; pengguna yang sudah login diarahkan ke halaman sesuai role. |
| `/login` | Login email dan kata sandi akun dummy lokal, dengan tombol quick-demo untuk pengembangan. |
| `/profile` | Profil mahasiswa. Data akademik hanya-baca; profil mandiri mencakup `interests`, `skills`, `experiences`, `portfolio_links`, `certificates`, `public_contact`, serta `open_to_discovery` yang default-nya `false` (Private). |
| WhatsApp | Pengumuman lomba satu arah ke grup resmi kampus. Bukan kanal percakapan atau pencarian. |

## 3. Perjalanan per role

### Mahasiswa (`student`)

Mahasiswa meminta rekomendasi lomba atau loker/magang lewat `/chat`. Urutan teratas memuat hasil paling cocok; peluang bidang lain tetap ditampilkan di bawah sebagai opsi, agar minat lama tidak membatasi eksplorasi. Profil kosong tetap mendapat hasil umum. Mahasiswa juga dapat bertanya, misalnya “kalau magang di posisi X kurangnya apa?”, lalu menerima analisis skill-gap serta saran belajar atau pengalaman untuk menutup gap.

Mahasiswa dapat mencari dosen yang `open_to_supervision = true` dan rekan lomba yang `open_to_discovery = true`. Permintaan perubahan skill, minat, portofolio, atau privasi melalui chat menghasilkan kartu konfirmasi sebelum data ditulis.

### Dosen (`lecturer`)

Dosen menggunakan chat untuk mencari peluang yang dapat dibagikan kepada mahasiswa, serta mencari mahasiswa yang memilih membuka profil (`open_to_discovery = true`) untuk riset, proyek, atau lomba. Dosen pembimbing yang dicari mahasiswa harus memilih `open_to_supervision = true`.

### Stakeholder (`stakeholder`)

Akun stakeholder baru aktif setelah disetujui `admin_cdc`. Stakeholder menjelaskan kebutuhan proyek, contohnya pembuatan website dengan spesifikasi tertentu. Chat menampilkan kandidat hanya dari mahasiswa dengan `open_to_discovery = true`, termasuk profil, skill, pengalaman, tautan portofolio/karya, sertifikat, dan `public_contact`. Profil Private tidak pernah ditampilkan.

### Admin CDC (`admin_cdc`)

Admin mengelola lomba dan approval, Quick-Paste URL/teks dari Instagram atau sumber lain, antrean WhatsApp, pengecualian loker yang keliru, status `crawl_sources`, serta persetujuan akun stakeholder. Admin dapat meninjau bukti dan confidence AI sebelum menyetujui atau menolak lomba.

## 4. Cara kerja agen dan batas data

AI bukan sekadar pembuat teks. Agen mengurai permintaan menjadi langkah, memilih tool baca/tulis sesuai role, mengambil fakta dari database, lalu menyusun jawaban dan kartu. Panel **Langkah Agen** menampilkan ringkasan langkah dan tool yang dipanggil, bukan penalaran internal model. Detail kartu selalu berasal dari data tersimpan, bukan fakta yang dikarang AI.

Crawler loker mencakup LinkedIn, Jobstreet, Glints, Kalibrr, dan Karirhub melalui adapter yang diizinkan. AI Crawler lomba mencari berdasarkan keyword, memeriksa URL duplikat dan mengekstrak fakta. Tidak ada bypass CAPTCHA atau login-wall. WhatsApp hanya untuk pengumuman lomba.

Semua data akademik mahasiswa dan dosen pada kompetisi menggunakan seed sintetis. Informasi eksternal yang dikumpulkan crawler tetap harus ditinjau sesuai aturan sumber, kelayakan, dan tanggal.

## 5. Confidence-Gated Human-in-the-Loop

### HITL #1: lomba dan broadcast WhatsApp

- Jika `ai_confidence >= 0.85`, `campus_eligible = true`, dan field wajib lengkap, sistem dapat mengubah status menjadi `published` dan memasukkan pengumuman ke antrean `whatsapp_broadcasts`.
- Jika confidence `0.50` sampai kurang dari `0.85`, atau syarat/tanggal ambigu, lomba berhenti sebagai `draft`. Admin melihat skor dan `eligibility_quote`, lalu memilih **Approve & Kirim WA** atau **Reject**.
- Jika confidence `< 0.50`, bukan lomba, atau sudah kedaluwarsa, kandidat ditolak dan dicatat di `crawl_seen_urls`.
- Admin dapat memaksa persetujuan manual dengan `WA_DELIVERY_MODE=manual` atau `WA_REQUIRE_APPROVAL=true`.

### HITL #2: perubahan profil melalui chat

Saat mahasiswa meminta perubahan profil atau Private/Public lewat chat, agen membuat `agent_pending_actions`. UI meminta **Approve** atau **Reject**; hanya persetujuan yang menulis perubahan ke tabel `students`.

## 6. Roadmap

### MVP Kompetisi

Aktifkan keempat role inti, halaman dan alur chat-first, profil/privasi mahasiswa, pencarian peluang dan kolaborator, crawler loker dan lomba, approval gate lomba, panel operasional CDC, serta antrean pengumuman WhatsApp. Seluruh data prodi/mahasiswa/dosen memakai seed sintetis. Stack Web dan API ditetapkan saat scaffold; rancangan data memakai PostgreSQL + pgvector dan engine Python.

### Pasca-Kompetisi

Evaluasi penggunaan, kualitas hasil, keamanan akses, dan operasional sumber. Integrasi SIAKAD hanya dipertimbangkan kemudian melalui persetujuan kampus, dasar pemrosesan data yang jelas, serta penyesuaian migrasi dan API. Integrasi tersebut bukan bagian MVP.

## Bacaan lanjutan

- [PRD](prd.md) untuk kebutuhan fungsional dan batas scope.
- [Arsitektur](arsitektur.md) untuk pembagian komponen dan akses.
- [Database schema](database-schema.md) untuk tabel dan field.
- [Crawler dan WhatsApp](crawler-dan-wa.md) untuk ingestion dan alur broadcast.
- [API](api.md) untuk kontrak endpoint.
