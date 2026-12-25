# Design System CampusGrow-in

Lima route kanonis: `/`, `/login`, `/chat`, `/profile`, `/admin`. File FigCraft `design/campusgrow.figcraft` memuat 56 frame (28 Light + 28 Dark) dan prototype interaktif. Data dan aksi produk tetap bersumber dari API/DB.

## Token tema

Koleksi `Theme` menjadi sumber warna untuk `:root` dan `.dark`. Nilai teks telah disiapkan untuk kontras WCAG AA.

| Token | `:root` Light | `.dark` Dark |
| --- | --- | --- |
| `bg/canvas` | `#FAF8F4` | `#202422` |
| `bg/surface` | `#FFFFFF` | `#272C29` |
| `bg/sidebar` | `#F2EFE8` | `#1B1F1D` |
| `bg/sidebar-active` | `#E8E4DA` | `#313733` |
| `bg/bubble-user` | `#EDEAE2` | `#343A36` |
| `border/hairline` | `#E6E2D8` | `#3A413D` |
| `border/strong` | `#D9D4C8` | `#4A524D` |
| `text/ink` | `#161B19` | `#ECEFEC` |
| `text/muted` | `#555E5A` | `#B4BDB8` |
| `text/subtle` | `#5B645F` | `#9AA59F` |
| `brand/primary-bg` | `#135D4B` | `#18755E` |
| `brand/primary-text` | `#135D4B` | `#4AC4A2` |
| `brand/primary-tint` | `#ECF5F2` | `#142923` |
| `brand/accent-text` | `#9E471C` | `#E88B5A` |
| `brand/accent-tint` | `#FDF2EC` | `#2C1D15` |
| `status/danger-text` | `#B91C1C` | `#F87171` |
| `status/danger-tint` | `#FEF2F2` | `#2B1717` |

Mode Dark memakai palet Dark Charcoal Grey pada tabel. Teks putih `#FFFFFF` pada tombol primer memiliki kontras 5.61:1 (WCAG AA). Teks dan stroke putih pada tombol primer/brand mark sengaja tidak terikat agar tetap putih di kedua mode. Semua 28 layar Light terikat ke collection `Theme` (17 token warna); 28 layar Dark merupakan duplikasi 1:1 pada `dy: +4600`, memakai `variable.setMode` = `Dark`. Hanya palet berbeda, kecuali label toggle sidebar mobile `Tema: Gelap`. Prototype mobile menyediakan toggle `Tema: Terang` ↔ `Tema: Gelap`. Revisi Light: `text/subtle` `#5B645F`, `brand/accent-text` `#9E471C`.

## Tipografi dan ritme

Skala ukuran kanonis: `11, 12, 13, 14, 16, 18, 20, 22, 28, 40` px. Pecahan `11.5, 12.5, 13.5, 14.5, 15, 17` dinormalisasi; lima placeholder trailing period diganti `…`. Semua font weight dinormalisasi ke `Inter Semi Bold` (dengan spasi). Text Styles FigCraft: `Label/Eyebrow` (`S:1`), `Body/UI` (`S:2`), `Heading/Card` (`S:3`), `Body/Meta` (`S:4`). Grid 4/8px; gunakan `gap-*`, bukan `space-y-*`. Status selalu disertai label teks. Ikon Phosphor vector, tanpa emoji (`icon.emoji: 0`).

## Halaman dan pola

### Landing

`landing-desktop` menampilkan hero dengan browser mockup live AI Chat dan visual bento 2×2: Sertifikat, Dosen & Publikasi, WhatsApp Resmi, Privasi. `landing-mobile` berukuran `390×hug` dan dirancang mobile-first: hero display rata kiri, CTA bertumpuk setinggi 44px, phone chat preview card, tiga kartu visual bertumpuk, forest CTA card, lalu footer. Pasangan `landing-desktop-dark` memakai mode Dark. Copy publik hanya menjelaskan manfaat yang relevan.

### Auth

Route tetap lima, tanpa route `/register` terpisah. `/login` memakai tab `Masuk | Aktivasi & Daftar`; artboard mencakup `login-desktop`, `login-mobile`, `register-desktop`, `register-mobile`. Tab aktivasi menyediakan switch `Mahasiswa / Dosen` untuk klaim dengan email kampus dan NIM/NIDN/NIP melalui `POST /api/v1/auth/register/claim`, serta `Mitra Eksternal` untuk pengajuan akun yang aktif setelah persetujuan Admin CDC.

### `/chat`

Sidebar riwayat lokal sesi browser `256px`, tanpa border per item; aksi `Obrolan Baru [Ctrl K]`. Tampilkan percakapan natural, `Langkah Pencarian` collapsed, maksimal dua badge per kartu hasil, dan Detail Drawer untuk kartu. Composer ringkas. Sediakan state loading, kosong, error. Hasil wajib berbasis data nyata. Guest hanya dapat mencari mahasiswa opt-in lewat `search_students`, maksimal lima hasil; proyeksi publik menyembunyikan data privat. Jangan tampilkan persentase skor atau bobot internal.

### `/profile`

Profil mahasiswa dan dosen memisahkan data akademik read-only dan field editable, dengan kontrol visibilitas publik yang default nonaktif. Item `experience`, `project`, `achievement`, `publication` memuat judul, organisasi, periode, deskripsi serta bukti opsional `project_url`, `attachment_url`, `attachment_label` langsung di item. AI mengutip deskripsi dan tautan yang diizinkan; guest/privacy tetap membatasi proyeksi.

Profil dosen pada `profile-lecturer-desktop` dan `profile-lecturer-mobile` menampilkan data akademik read-only: NIP, prodi, fakultas, email. Toggle `Ketersediaan Membimbing` default nonaktif. DOI, Google Scholar, atau PDF menjadi bukti opsional dalam item, tanpa bagian upload terpisah. Tampilkan chips bidang keahlian/riset, rekam jejak bimbingan, dan kontak bimbingan publik.

### `/admin`

Panel admin mengikuti pola SirKom: sidebar `260px` dengan indikator kiri aktif `3px`, topbar `64px` dengan breadcrumb dan `Toggle/Theme` in-flow, `PageHeader`, `SectionCard` dengan shadow halus, dan `SegmentedFilter`. Tetap lima modul operasional, tanpa Overview atau charts.

1. `Lomba & Approval`: triage, detail, verifikasi, aksi dengan konfirmasi (`admin-desktop`, `admin-mobile`).
2. `Broadcast WA`: antrean dan status pengiriman (`admin-wa-desktop`, `admin-wa-mobile`).
3. `Job Crawler & Log`: buat job cepat; status Running/Completed/Failed dengan Cancel/Re-run; log audit `crawl_seen_urls` (`admin-crawler-desktop`, `admin-crawler-mobile`).
4. `Loker & Akses Mitra`: tinjau loker dan akses mitra (`admin-access-desktop`, `admin-access-mobile`).
5. `Pengaturan Sistem`: endpoint LLM, model, API key, Tes Koneksi, ambang auto-publish, approval dan mode WA, batas crawler, `Reset ke .env` (`admin-settings-desktop`, `admin-settings-mobile`).

Drawer navigasi mobile: `admin-sidebar-mobile`. Istilah teknis/operasional hanya tampil di admin. `Shell/MobileTopbar` setinggi `56px` memuat menu dan `Toggle/ThemeIcon`.

### Atomic Design Component Library (FigCraft, Page `1` Components)

Text Styles: `Label/Eyebrow` (`S:1`), `Body/UI` (`S:2`), `Heading/Card` (`S:3`), `Body/Meta` (`S:4`). Component Sets (Variants): `Toggle/Theme` (`Mode=Light|Dark`), `Toggle/ThemeIcon` (`Mode=Light|Dark`), `Nav/AdminItem` (`State=Default|Active`, left bar `3px`), `Attachment/Chip` (`Type=PDF|Link`), `Card/AdminQueueItem` (`State=Default|Selected`). Molecules: `Filter/Segmented`, `Card/ProfileItem` dengan 2 nested exposed `Attachment/Chip`. Organisms: `Shell/AdminSidebar` (`260px`, 5 exposed `Nav/AdminItem`), `Shell/AdminTopbar` (`64px`, breadcrumb + exposed `Toggle/Theme`), `Shell/MobileTopbar` (`56px`, menu + exposed `Toggle/ThemeIcon`). Amelia cukup mengedit master component/variant sekali agar seluruh layar ikut berubah.

## Responsif, gerak, dan aksesibilitas

Target mobile `390×hug`; gunakan `h-dvh`, `safe-area-inset-bottom`, target sentuh minimal 44px, left Sheet untuk riwayat chat, bottom Drawer untuk detail kartu. Halaman non-admin tersusun satu kolom; admin desktop-first dengan horizontal scroll aman. Animasi compositor-only, durasi 150–250ms ease-out, tanpa bounce; patuhi `prefers-reduced-motion: reduce`.

Untuk ekspor Figma, nested frame/card diset `clip: false`; `spacing.off-grid: 0`, `icon.emoji: 0`, `high: 0` pada `design.audit`.

## Peta 56 frame

### 13 Desktop Light

`landing-desktop`, `login-desktop`, `register-desktop`, `chat-desktop`, `chat-empty-desktop`, `chat-detail-drawer-desktop`, `profile-desktop`, `profile-lecturer-desktop`, `admin-desktop`, `admin-wa-desktop`, `admin-crawler-desktop`, `admin-access-desktop`, `admin-settings-desktop`.

### 15 Mobile Light

`landing-mobile`, `login-mobile`, `register-mobile`, `chat-mobile`, `chat-empty-mobile`, `chat-sidebar-mobile`, `chat-detail-drawer-mobile`, `profile-mobile`, `profile-lecturer-mobile`, `admin-mobile`, `admin-wa-mobile`, `admin-crawler-mobile`, `admin-access-mobile`, `admin-settings-mobile`, `admin-sidebar-mobile`.

Pasangan Dark: `landing-desktop-dark`, `login-desktop-dark`, `register-desktop-dark`, `chat-empty-desktop-dark`, `chat-desktop-dark`, `chat-detail-drawer-desktop-dark`, `profile-desktop-dark`, `profile-lecturer-desktop-dark`, `admin-desktop-dark`, `admin-wa-desktop-dark`, `admin-crawler-desktop-dark`, `admin-access-desktop-dark`, `admin-settings-desktop-dark`, `landing-mobile-dark`, `login-mobile-dark`, `register-mobile-dark`, `chat-empty-mobile-dark`, `chat-mobile-dark`, `chat-sidebar-mobile-dark`, `chat-detail-drawer-mobile-dark`, `profile-mobile-dark`, `profile-lecturer-mobile-dark`, `admin-mobile-dark`, `admin-wa-mobile-dark`, `admin-crawler-mobile-dark`, `admin-access-mobile-dark`, `admin-settings-mobile-dark`, `admin-sidebar-mobile-dark` (offset `y + 4600`).

## Prototype interaktif

Delapan starting point: `Desktop (Light)`, `Mobile (Light)`, `Admin (Light)`, `Admin Mobile (Light)`, `Desktop (Dark Charcoal)`, `Mobile (Dark Charcoal)`, `Admin (Dark Charcoal)`, `Admin Mobile (Dark Charcoal)`. Prototype **56/56 layar (100%)** terhubung dengan 202 koneksi klik `proto.interaction.add`, dicerminkan 1:1 untuk Light/Dark. File sumber `design/campusgrow.figcraft` (`959.188` bytes); ekspor Figma `design/campusgrow.fig` (`132.061` bytes).

## Audit FigCraft final

| Temuan | Hasil |
| --- | ---: |
| High (Light + Dark) | 0 |
| `copy.trailing-period` | 0 |
| `type.sizes` | tepat 10 ukuran |
| `token.hardcoded-color` | 112 (turun dari 1261; putih sengaja dan border alpha) |
*** Delete File: docs/ui-dan-halaman.md
*** Add File: docs/ui-dan-halaman.md
# Rancangan UI dan Halaman CampusGrow-in

Lima route kanonis: `/`, `/login`, `/chat`, `/profile`, `/admin`. Desain final mencakup 34 artboard dan 34 komponen. Data dan aksi berasal dari API/DB.

## Halaman publik

### `/`

Landing menampilkan manfaat produk dengan bahasa Indonesia natural dan CTA menuju `/login`. Desktop memakai hero browser mockup live AI Chat serta bento visual 2×2 untuk Sertifikat, Dosen & Publikasi, WhatsApp Resmi, dan Privasi. Mobile berukuran `390×hug`, disusun native mobile-first: hero rata kiri, CTA bertumpuk 44px, phone chat preview card, tiga visual bento cards bertumpuk, forest CTA card, dan footer. Tidak menampilkan detail operasional internal.

### `/login`

Route autentikasi tetap `/login`; tidak ada route `/register` terpisah. Tab `Masuk | Aktivasi & Daftar` tampil pada `login-desktop`, `login-mobile`, `register-desktop`, dan `register-mobile`. Aktivasi menyediakan switch `Mahasiswa / Dosen`, dengan email kampus dan NIM/NIDN/NIP sesuai `POST /api/v1/auth/register/claim`. `Mitra Eksternal` mengajukan akun yang aktif setelah disetujui Admin CDC. Form menampilkan validasi dan feedback hasil.

## Halaman pengguna

### `/chat`

Chat menggunakan sidebar riwayat `256px`, aksi `Obrolan Baru [Ctrl K]`, dan Detail Drawer pada kartu hasil. Guest hanya mencari mahasiswa yang memilih tampil, dengan proyeksi data publik. Sediakan state loading, kosong, dan error. Data hasil harus nyata; jangan tampilkan persentase skor atau bobot internal.

### `/profile`

Profil mahasiswa memisahkan data akademik read-only dari bagian yang dapat diedit. Pemilik mengatur visibilitas kontak dan profil.

Profil dosen di `profile-lecturer-desktop` dan `profile-lecturer-mobile` memuat NIP, prodi, fakultas, dan email sebagai data akademik read-only. Toggle `Ketersediaan Membimbing` default nonaktif. Bagian `Artikel, Paper & Publikasi` menerima DOI, Google Scholar, atau PDF dengan badge `Paper`/`Artikel`. Tampilkan bidang keahlian/riset sebagai chips, rekam jejak bimbingan, dan kontak bimbingan publik.

## `/admin`

Panel admin punya sidebar `280px` dan lima modul operasional, tanpa Overview atau charts. Cakupan terinspirasi operasional inti `aitf-platform`.

1. `Lomba & Approval` (`admin-desktop`, `admin-mobile`): antrean, detail, dan aksi review dengan konfirmasi.
2. `Broadcast WA` (`admin-wa-desktop`, `admin-wa-mobile`): antrean dan status pengiriman.
3. `Job Crawler & Log` (`admin-crawler-desktop`, `admin-crawler-mobile`): buat job cepat, status Running/Completed/Failed, aksi Cancel/Re-run, serta log audit `crawl_seen_urls`.
4. `Loker & Akses Mitra` (`admin-access-desktop`, `admin-access-mobile`): tinjau loker dan kelola akses mitra.
5. `Pengaturan Sistem` (`admin-settings-desktop`, `admin-settings-mobile`): endpoint LLM/model/API key, Tes Koneksi, ambang auto-publish, approval dan mode WA, batas crawler, serta `Reset ke .env`.

Drawer navigasi mobile memakai `admin-sidebar-mobile`.

## Tema, responsif, aksesibilitas

Light/Dark memakai 17 variabel koleksi `Theme` di `:root` dan `.dark`, dengan revisi kontras WCAG AA. Tema mengikuti `prefers-color-scheme`; toggle manual `Terang | Gelap` tersedia di topbar landing, `/profile`, dan footer sidebar/drawer. Mobile dirancang untuk `390×hug`, target sentuh minimal 44px, layout satu kolom non-admin, keyboard navigation, focus jelas, dan state loading/kosong/error. Detail token tercantum di `design/design-system.md`.

## Peta desain final

Sumber: `design/campusgrow.figcraft`. Total 34 artboard dan 34 komponen.

### 13 Desktop Light

`landing-desktop`, `login-desktop`, `register-desktop`, `chat-desktop`, `chat-empty-desktop`, `chat-detail-drawer-desktop`, `profile-desktop`, `profile-lecturer-desktop`, `admin-desktop`, `admin-wa-desktop`, `admin-crawler-desktop`, `admin-access-desktop`, `admin-settings-desktop`.

### 15 Mobile Light

`landing-mobile`, `login-mobile`, `register-mobile`, `chat-mobile`, `chat-empty-mobile`, `chat-sidebar-mobile`, `chat-detail-drawer-mobile`, `profile-mobile`, `profile-lecturer-mobile`, `admin-mobile`, `admin-wa-mobile`, `admin-crawler-mobile`, `admin-access-mobile`, `admin-settings-mobile`, `admin-sidebar-mobile`.

### 6 Variable-Bound Dark Mode Showcase

`landing-dark-desktop`, `chat-dark-desktop`, `profile-dark-desktop`, `admin-dark-desktop`, `chat-dark-mobile`, `admin-dark-mobile`.

## Audit FigCraft final

`0` high; `color.contrast` turun dari 25 ke 0. `spacing.off-grid`: 0; `type.too-small`: 0; `radius.off-scale`: 0. Satu temuan medium `type.sizes`.
