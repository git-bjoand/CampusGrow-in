# Rancangan UI dan Halaman CampusGrow-in

Lima route kanonis: `/`, `/login`, `/chat`, `/profile`, `/admin`. Prototype interaktif memuat 56/56 layar (100%) terhubung, 202 koneksi klik, dan 8 flow starting points. Data dan aksi berasal dari API/DB.

## Halaman publik

### `/`

Landing menampilkan manfaat produk dengan bahasa Indonesia natural dan CTA menuju `/login`. Desktop memakai hero browser mockup live AI Chat serta bento visual 2×2 untuk Sertifikat, Dosen & Publikasi, WhatsApp Resmi, dan Privasi. Mobile berukuran `390×hug`, disusun native mobile-first: hero rata kiri, CTA bertumpuk 44px, phone chat preview card, tiga visual bento cards bertumpuk, forest CTA card, dan footer. Tidak menampilkan detail operasional internal.

### `/login` & `/register`

Route autentikasi utama adalah `/login`, dengan `/register` tersedia sebagai layar terhubung untuk tab `Aktivasi & Daftar` (`login-desktop`, `login-mobile`, `register-desktop`, `register-mobile`). Aktivasi menyediakan switch `Mahasiswa / Dosen`, dengan email kampus, NIM/NIDN/NIP, dan password **minimal 8 karakter** sesuai `POST /api/v1/auth/claim`. `Mitra Eksternal` mengajukan akun via `POST /api/v1/auth/register-stakeholder` (password minimal 8 karakter) yang aktif setelah disetujui Admin CDC. Form menampilkan validasi dan feedback hasil.

## Halaman pengguna

### `/chat`

Chat menggunakan sidebar riwayat `256px`, aksi `Obrolan Baru [Ctrl K]`, dan Detail Drawer pada kartu hasil. Guest hanya mencari mahasiswa yang memilih tampil, dengan proyeksi data publik. Sediakan state loading, kosong, dan error. Data hasil harus nyata; jangan tampilkan persentase skor atau bobot internal.

### `/profile`

Profil mahasiswa dan dosen memisahkan data akademik read-only dari bagian yang dapat diedit. Di `/profile`, pemilik menambah item `experience`, `project`, `achievement`, atau `publication` dengan judul, organisasi/penyelenggara, periode, deskripsi peran/capaian, serta bukti opsional (file sertifikat/PDF atau tautan proyek/DOI/Google Scholar) langsung di item. Tidak ada bagian upload sertifikat terpisah. Pemilik mengatur visibilitas kontak dan profil. AI menjawab pertanyaan prestasi/pengalaman/proyek dengan mengutip deskripsi dan tautan bukti yang diizinkan; guest tetap menerima proyeksi terbatas.

Profil dosen di `profile-lecturer-desktop` dan `profile-lecturer-mobile` memuat NIP, prodi, fakultas, dan email sebagai data akademik read-only. Toggle `Ketersediaan Membimbing` default nonaktif. Publikasi, DOI, Google Scholar, dan PDF dicatat sebagai item profil dengan bukti opsional pada item yang sama. Tampilkan bidang keahlian/riset sebagai chips, rekam jejak bimbingan, dan kontak bimbingan publik.

## `/admin`

Panel admin memakai pola SirKom: sidebar `260px` dengan indikator kiri aktif `3px`, topbar `64px` dengan breadcrumb dan `Toggle/Theme` in-flow, `PageHeader`, `SectionCard` dengan shadow halus, serta `SegmentedFilter`. Lima modul operasional, tanpa Overview atau charts. Cakupan terinspirasi operasional inti `aitf-platform`.

1. `Lomba & Approval` (`admin-desktop`, `admin-mobile`): antrean, detail, Quick-Paste URL/caption IG, verifikasi, aksi review dengan konfirmasi.
2. `Broadcast WA` (`admin-wa-desktop`, `admin-wa-mobile`): antrean, `Mark Sent`, `Retry`, dan status pengiriman.
3. `Job Crawler & Log` (`admin-crawler-desktop`, `admin-crawler-mobile`): kelola sumber portal (`crawl_sources` + indikator `cookie_configured`), jadwal otomatis *sleep-by-default* (toggle aktif/sleep), buat job manual (loker/lomba), daftar job dengan progress & aksi `Cancel` / `Re-run`, serta log audit `crawl_seen_urls`.
4. `Loker & Akses Mitra` (`admin-access-desktop`, `admin-access-mobile`): tinjau/arsip/pulihkan loker dan kelola akses mitra (`Approve`, `Nonaktifkan`, `Tolak`). *(Catatan MVP: `academic_master` memakai data seed dummy, tidak ada CRUD admin di MVP.)*
5. `Pengaturan Sistem` (`admin-settings-desktop`, `admin-settings-mobile`): endpoint LLM/model/API key (*write-only*, terenkripsi di DB)/timeout, `Tes Koneksi`, ambang auto-publish, approval/mode WA, batas crawler, `Reset ke .env`, serta **kartu ringkas Pemakaian Token LLM** (total hari ini, bulan ini, dan error API terakhir — tanpa chart berat).

Drawer navigasi mobile memakai `admin-sidebar-mobile` dan `Shell/MobileTopbar` setinggi `56px` dengan menu dan `Toggle/ThemeIcon`.

### Atomic Design Component Library (FigCraft, Page `1` Components)

Text Styles: `Label/Eyebrow` (`S:1`), `Body/UI` (`S:2`), `Heading/Card` (`S:3`), `Body/Meta` (`S:4`). Component Sets: `Toggle/Theme` (`Mode=Light|Dark`), `Toggle/ThemeIcon` (`Mode=Light|Dark`), `Nav/AdminItem` (`State=Default|Active`, left bar `3px`), `Attachment/Chip` (`Type=PDF|Link`), `Card/AdminQueueItem` (`State=Default|Selected`). Molecules: `Filter/Segmented`, `Card/ProfileItem` dengan 2 nested exposed `Attachment/Chip`. Organisms: `Shell/AdminSidebar` (`260px`, 5 exposed `Nav/AdminItem`), `Shell/AdminTopbar` (`64px`, breadcrumb + exposed `Toggle/Theme`), `Shell/MobileTopbar` (`56px`, menu + exposed `Toggle/ThemeIcon`). Amelia cukup mengubah master component/variant sekali agar semua layar pemakai instance ikut berubah.

## Tema, responsif, aksesibilitas

Semua 28 layar Light terikat ke collection `Theme` (17 token warna). 28 layar Dark dibuat lewat duplikasi 1:1 pada `dy: +4600` dan `variable.setMode` = `Dark`; hanya palet berubah, kecuali label toggle sidebar mobile menjadi `Tema: Gelap`. Teks/stroke `#FFFFFF` tombol primer dan brand mark sengaja tidak terikat. Palet Dark Charcoal Grey: canvas `#202422`, surface `#272C29`, sidebar `#1B1F1D`, sidebar-active `#313733`, bubble-user `#343A36`, hairline `#3A413D`, strong `#4A524D`, ink `#ECEFEC`, muted `#B4BDB8`, subtle `#9AA59F`, primary-bg `#18755E`, primary-text `#4AC4A2`, primary-tint `#142923`, accent-text `#E88B5A`, accent-tint `#2C1D15`, danger-text `#F87171`, danger-tint `#2B1717`. Teks putih pada tombol primer berkontras 5.61:1 WCAG AA. Skala tipografi kanonis: `11, 12, 13, 14, 16, 18, 20, 22, 28, 40` px; pecahan `11.5, 12.5, 13.5, 14.5, 15, 17` dinormalisasi dan lima placeholder trailing period diganti `…`. Mobile dirancang untuk `390×hug`, target sentuh minimal 44px, layout satu kolom non-admin, keyboard navigation, focus jelas, dan state loading/kosong/error. Detail token tercantum di `design/design-system.md`.

## Peta desain final

Sumber: `design/campusgrow.figcraft` (`959.188` bytes); ekspor Figma `design/campusgrow.fig` (`132.061` bytes). Total 56 frame: 28 Light dan 28 Dark. Semua nama Light berikut punya pasangan Dark berakhiran `-dark` pada offset `y + 4600`.

### 13 Desktop Light

`landing-desktop`, `login-desktop`, `register-desktop`, `chat-desktop`, `chat-empty-desktop`, `chat-detail-drawer-desktop`, `profile-desktop`, `profile-lecturer-desktop`, `admin-desktop`, `admin-wa-desktop`, `admin-crawler-desktop`, `admin-access-desktop`, `admin-settings-desktop`.

### 15 Mobile Light

`landing-mobile`, `login-mobile`, `register-mobile`, `chat-mobile`, `chat-empty-mobile`, `chat-sidebar-mobile`, `chat-detail-drawer-mobile`, `profile-mobile`, `profile-lecturer-mobile`, `admin-mobile`, `admin-wa-mobile`, `admin-crawler-mobile`, `admin-access-mobile`, `admin-settings-mobile`, `admin-sidebar-mobile`.

Pasangan Dark (28): `landing-desktop-dark`, `login-desktop-dark`, `register-desktop-dark`, `chat-empty-desktop-dark`, `chat-desktop-dark`, `chat-detail-drawer-desktop-dark`, `profile-desktop-dark`, `profile-lecturer-desktop-dark`, `admin-desktop-dark`, `admin-wa-desktop-dark`, `admin-crawler-desktop-dark`, `admin-access-desktop-dark`, `admin-settings-desktop-dark`, `landing-mobile-dark`, `login-mobile-dark`, `register-mobile-dark`, `chat-empty-mobile-dark`, `chat-mobile-dark`, `chat-sidebar-mobile-dark`, `chat-detail-drawer-mobile-dark`, `profile-mobile-dark`, `profile-lecturer-mobile-dark`, `admin-mobile-dark`, `admin-wa-mobile-dark`, `admin-crawler-mobile-dark`, `admin-access-mobile-dark`, `admin-settings-mobile-dark`, `admin-sidebar-mobile-dark`.

## Prototype interaktif

Starting point: `Desktop (Light)`, `Mobile (Light)`, `Admin (Light)`, `Admin Mobile (Light)`, `Desktop (Dark Charcoal)`, `Mobile (Dark Charcoal)`, `Admin (Dark Charcoal)`, `Admin Mobile (Dark Charcoal)`. Ada 202 koneksi klik Light/Dark yang dicerminkan 1:1: landing → login ↔ register → chat-empty → chat ↔ detail drawer; sidebar `Profil Saya` → profile dan `Obrolan Baru` → chat-empty; menu mobile → `chat-sidebar-mobile`; lima modul admin terhubung pada sidebar desktop dan melalui `admin-sidebar-mobile`; toggle `Tema: Terang` ↔ `Tema: Gelap` pada sidebar mobile.

## Audit FigCraft final

`high: 0` (Light + Dark); `spacing.off-grid: 0`; `icon.emoji: 0`; `copy.trailing-period: 0`. Font weight dinormalisasi ke `Inter Semi Bold`; nested frame/card memakai `clip: false`. `type.sizes`: tepat 10 ukuran; `token.hardcoded-color`: 112, turun dari 1261. Sisa warna hardcoded hanya `#FFFFFF` sengaja pada tombol primer/mark dan border alpha.

## Guardrail & Yang Dilarang di UI

- `/admin` hanya lima modul operasional; tanpa Overview/charts.
- UI publik dan pengguna tidak membocorkan bobot `%`, detail infra, atau skema DB.
- Tidak ada feed terpisah di luar `/chat`.
- Guest tetap stateless; jangan simpan guest ke `chat_sessions`.
