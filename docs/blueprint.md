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
| `/chat` | Antarmuka pencarian. Guest tanpa login hanya memakai `search_students` untuk profil `open_to_discovery=true`, maksimal 5 hasil dengan proyeksi publik terbatas. Guest dibatasi 10 pesan/hari per `IP + guest_id` (reset pukul 00:00 WIB/UTC+7) dan 3 request/menit, tanpa `chat_sessions`; browser mengirim sliding window maksimal 6 pesan tunggal terakhir. `guest_id` disimpan di cookie HttpOnly `cg_guest_id`. Stakeholder terverifikasi mendapat lapisan kedua setelah persetujuan `admin_cdc`. Role login memakai tool sesuai izin. Tidak ada feed atau halaman eksplorasi terpisah. |
| `/admin` | Panel operasional CDC untuk `admin_cdc`, dengan empat tab: **Validasi & Akses**, **Kurasi Peluang** (loker/lomba draft/review/publish + trigger crawler), **Profil & Master Akademik** (data master akademik & status klaim), dan **WhatsApp & Log** (status bot/grup WA, log crawler, pengaturan ringan). |

### Halaman sekunder dan kanal

| Rute/kanal | Fungsi |
| --- | --- |
| `/` | Landing page ringkas dengan CTA Masuk; pengguna yang sudah login diarahkan ke halaman sesuai role. |
| `/login` | Tab Masuk dan Daftar/Aktivasi. Mahasiswa/dosen memasukkan email kampus, NIM atau NIDN/NIP, dan password baru; backend mencocokkan master akademik dummy. Quick-demo hanya untuk akun aktif sintetis. |
| `/profile` | Profil mahasiswa/dosen. Data akademik hanya-baca; field mandiri memakai `profile_items` JSONB array objek bertipe `experience|project|achievement|publication`, dengan judul, organisasi, periode, deskripsi, dan bukti opsional pada item yang sama (`project_url`, `attachment_url`, `attachment_label`). Allowlist kedua role mencakup `profile_items`; `student` juga mengedit `interests`, `skills`, `whatsapp_contact`, `open_to_discovery` default `false`, `show_whatsapp_to_public` default `false`; `lecturer` mengedit `expertise`, `whatsapp_contact`, `open_to_supervision` default `false`, dan `show_whatsapp_to_public` default `false`. |
| WhatsApp | Pengumuman lomba satu arah ke grup resmi kampus. Bukan kanal percakapan atau pencarian. |

## 3. Perjalanan per role

### Mahasiswa (`student`)

Mahasiswa meminta rekomendasi lomba atau loker/magang lewat `/chat`. Urutan teratas memuat hasil paling cocok; peluang bidang lain tetap ditampilkan di bawah sebagai opsi, agar minat lama tidak membatasi eksplorasi. Profil kosong tetap mendapat hasil umum. Mahasiswa juga dapat bertanya, misalnya “kalau magang di posisi X kurangnya apa?”, lalu menerima analisis skill-gap serta saran belajar atau pengalaman untuk menutup gap.

Mahasiswa dapat mencari dosen yang `open_to_supervision = true` dan rekan lomba yang `open_to_discovery = true`. Di `/profile`, pemilik mengatur skill, minat, tautan publik, nomor WhatsApp melalui `whatsapp_contact`, `open_to_discovery`, dan `show_whatsapp_to_public`. Permintaan perubahan lewat chat menghasilkan kartu konfirmasi sebelum data ditulis.

### Dosen (`lecturer`)

Dosen menggunakan chat untuk mencari peluang yang dapat dibagikan kepada mahasiswa, serta mencari mahasiswa yang memilih membuka profil (`open_to_discovery = true`) untuk riset, proyek, atau lomba. Dosen pembimbing yang dicari mahasiswa harus memilih `open_to_supervision = true`.

### Stakeholder (`stakeholder`)

Akun stakeholder baru aktif setelah disetujui `admin_cdc`. Stakeholder terverifikasi menjadi lapisan kedua untuk akses/kuota lebih besar daripada guest. Chat menampilkan kandidat hanya dari mahasiswa `open_to_discovery = true` dan field sesuai izin. Profil Private tidak pernah ditampilkan.

### Admin CDC (`admin_cdc`)

Admin mengelola lomba dan approval, Quick-Paste URL/teks dari Instagram atau sumber lain, antrean WhatsApp, pengecualian loker yang keliru, status `crawl_sources`, serta persetujuan akun stakeholder. Admin dapat meninjau bukti dan confidence AI sebelum menyetujui atau menolak lomba.

## 4. Cara kerja agen dan batas data

AI bukan sekadar pembuat teks. Agen mengurai permintaan menjadi langkah, memilih tool baca/tulis sesuai role, mengambil fakta dari database, lalu menyusun jawaban dan kartu. Panel **Langkah Agen** menampilkan ringkasan langkah dan tool yang dipanggil, bukan penalaran internal model. Detail kartu selalu berasal dari data tersimpan, bukan fakta yang dikarang AI.

Crawler loker mencakup LinkedIn, Jobstreet, Glints, Kalibrr, dan Karirhub melalui adapter yang diizinkan. AI Crawler lomba mencari berdasarkan keyword, memeriksa URL duplikat dan mengekstrak fakta. Tidak ada bypass CAPTCHA atau login-wall. WhatsApp hanya untuk pengumuman lomba.

Semua data akademik mahasiswa dan dosen pada kompetisi menggunakan seed sintetis. Master akademik dummy memvalidasi klaim akun melalui pasangan email kampus + NIM/NIDN/NIP; produksi dapat mengganti pemeriksaan dengan SIAKAD/SSO tanpa mengubah alur UI. Informasi eksternal crawler tetap ditinjau sesuai sumber, kelayakan, dan tanggal.

## 5. Confidence-Gated Human-in-the-Loop

### HITL #1: lomba dan broadcast WhatsApp

Aturan threshold confidence, auto-publish, review, dan penolakan mengikuti [crawler-dan-wa.md](crawler-dan-wa.md).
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
