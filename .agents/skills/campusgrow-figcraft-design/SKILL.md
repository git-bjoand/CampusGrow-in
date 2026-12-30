---
name: campusgrow-figcraft-design
description: Mendesain dan merevisi UI CampusGrow-in dengan FigCraft MCP mengikuti kontrak route, token visual, dan batas MVP proyek.
---

# CampusGrow-in FigCraft Design

Saat membuat atau mengubah desain UI CampusGrow-in menggunakan FigCraft MCP:

1. Baca `design/design-system.md` dan `docs/ui-dan-halaman.md` terlebih dahulu. Gunakan `docs/api.md` saat memerlukan bentuk data atau batas aksi API.
2. Ikuti identitas Campus Editorial-Tech, ikon Phosphor vector only, zero emoji, dan lima route kanonis: `/`, `/login`, `/chat`, `/profile`, `/admin`. Jaga kontras WCAG AA.
3. Terapkan komponen reusable di FigCraft dan `apps/web/src/components/`; jangan copy-paste layer lepas.
4. Pertahankan state loading, kosong, error, validasi, dan hasil aksi. Jangan mengarang data atau menambah fitur/route di luar MVP.
5. Jalankan `design.audit` setelah desain direvisi. Export PNG/screenshot hanya jika diminta user; jangan memaksa screenshot jika user memantau langsung di FigCraft.

## Zero Over-Sharing & Batas Audiens

- Halaman publik (`/`, `/login`) harus benefit-first dengan bahasa Indonesia natural. Jangan tampilkan nama hackathon/event internal (misalnya Tech League, GDGoC), infrastruktur (PostgreSQL, pgvector, seed dummy), nama kolom DB (`open_to_discovery`, `ai_confidence`, `eligibility_quote`), route/role mentah (`role: student • /chat`), label internal (`HITL #1/#2`, `search_competitions`), atau mekanisme admin/crawler.
- Halaman pengguna (`/chat`, `/profile`) memakai label manusiawi, misalnya `Langkah Pencarian`, `Konfirmasi Perubahan Profil`, `Visibilitas Profil`, `Tersedia Membimbing`, dan contoh kampus netral, misalnya `GEMASTIK 2026 — Divisi Data Mining`, `Puspresnas Kemendikbud`.
- Istilah teknis/operasional (`draft`, `confidence`, `crawl_sources`, `crawl_seen_urls`, `antrean WA`, `verifikasi mitra`) hanya boleh muncul di `/admin`.

## Anti-Clutter & Tanpa Kebocoran Skor/Sistem

- DILARANG menampilkan persentase bobot/skor internal (`+15%`, `+8%`, `+7%`), badge status sistem (`Sumber DB Terverifikasi`, `DB Kampus`, `DB`), atau pill mode profil (`Profil: Mahasiswa IF`) di UI pengguna (`/chat`, `/profile`, maupun mobile). Poin sertifikat dihitung di backend; UI cukup menampilkan tipe file `PDF`/`Tautan` dan ajakan mengunggah sertifikat untuk memperkuat profil dan rekomendasi.
- Jaga `/chat` tetap bersih: `Langkah pencarian (n)` default tertutup sebagai satu baris ringan; maksimal 2 badge per kartu hasil; saran belajar/skill-gap berupa prosa atau bullet alami di atas kanvas, bukan kotak border tambahan; user bubble ringkas (`hug`, `radius: 20px`); composer minimal, hanya `+` di kiri dan tombol kirim bulat `ArrowUp` di kanan.
- Saat memanggil `node.create`, SELALU set `fills: []` secara eksplisit pada setiap `frame` wrapper layout transparan. Default `frame` FigCraft adalah `#FFFFFF`.

## Reference-First Checklist

Sebelum mendesain ulang layar, telaah referensi dan terapkan arah tanpa menyalin identitas produk:

- `/`: Anthropic/Linear/Perplexity, warm editorial, product-as-hero, copy ringan tanpa oversharing.
- `/chat`: Kimi/Claude.ai/ChatGPT, sidebar riwayat ringan `256px` tanpa border per item, `Obrolan Baru [Ctrl K]`, composer rounded `20px` dengan tombol kirim bulat `Icon/ArrowUp`, right-side Detail Drawer.
- `/profile`: Read.cv/Contra/Linear Settings, dua kolom bersih, `profile_items` untuk deskripsi proyek/prestasi/pengalaman/publikasi dengan bukti atau tautan opsional, varian mahasiswa dan dosen; bobot rekomendasi tetap di backend.
- `/admin`: Linear/Stripe/Vercel, sidebar operasional lima modul, status dot/tabular mono, master-detail triage queue, tanpa Overview/charts.
- Mobile `390×844` untuk semua alur non-admin: `/`, `/login`, `/chat`, `/profile`.

## Alur FigCraft

- Sumber utama: `design/campusgrow.figcraft`.
- Worker menyerahkan hasil yang diminta kepada Supervisor untuk inspeksi dan revisi. Jangan ekspor screenshot kecuali user meminta.
