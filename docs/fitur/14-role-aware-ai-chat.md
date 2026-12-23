# 14: AI Chat dengan hasil pencarian

Chat hanya mencari di database. Tidak membuka Google, situs loker, browser atau memicu crawler. Daftar dibentuk dari hasil backend; setiap peluang memuat sumber asli dan kandidat ditampilkan sesuai role serta izin.

| Role | Operasi baca yang tersedia |
| --- | --- |
| `student` | `search_competitions`, `search_jobs`, `search_lecturers`, `search_students` untuk rekan tim yang memberi izin. |
| `lecturer` | `search_competitions`, `search_jobs`, `search_students` untuk riset/proyek/lomba. |
| `stakeholder` | `search_students` untuk ringkasan talenta eksternal setelah akun disetujui. |

Backend mengikat identitas ke session, membatasi fungsi berdasarkan role dan memeriksa metadata serta izin sebelum retrieval. Fungsi hanya baca, tanpa SQL bebas, kirim pesan, tulis profil atau akses kontak eksternal.

Gunakan profil untuk ranking ketika pengguna minta rekomendasi, query eksplisit ketika pengguna meminta tema tertentu, dan daftar metadata ketika pengguna ingin eksplorasi semua bidang. Jika hasil kosong, katakan bahwa kandidat/peluang tidak ditemukan dari sumber tersedia. Bangun kartu dari hasil backend, bukan ID, deadline atau tautan buatan model. Jangan menampilkan kartu kandidat lama jika akses tidak lagi berlaku. Pilot memakai konteks sesi aktif dengan retensi sesuai kebijakan kampus.
