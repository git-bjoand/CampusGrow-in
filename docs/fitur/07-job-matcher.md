# 07: Rekomendasi loker dan magang

Pencarian memakai `jobs` dengan `is_active` dan `valid_until > now()`. Filter permintaan eksplisit seperti jenis, lokasi atau kerja remote jika datanya tersedia. Tampilkan persyaratan perusahaan dan catat yang belum bisa dipastikan, tanpa membuat aturan semester sendiri.

Untuk rekomendasi, bentuk query semantik dari minat, skill dan pengalaman. Untuk pertanyaan seperti "magang desain di Bandung", prioritaskan query tersebut meski profil dominan AI. Daftar terbaru tetap bisa dijelajahi tanpa profil dan tanpa ketergantungan embedding. Jangan menyembunyikan bidang hanya karena skor rendah terhadap profil lama.

Kembalikan judul, perusahaan, ringkasan, alasan relevansi, waktu dan tautan lamaran. Jika skill tertentu tidak tercatat di profil, nyatakan belum tercatat, bukan mahasiswa tidak punya kemampuan tersebut. Tidak perlu rumus bobot, persentase kecocokan atau tabel relasional skill loker.
