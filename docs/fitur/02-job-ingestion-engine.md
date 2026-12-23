# 02: Ingestion lowongan kerja dan magang

1. Konfigurasikan sumber yang boleh diakses: feed/API yang tersedia, portal karier kampus/mitra dan halaman karier resmi. LinkedIn atau Jobstreet hanya masuk jika kampus punya jalur akses yang diizinkan. Pilot tidak menjanjikan cakupan seluruh platform.
2. Ambil listing yang masih baru/aktif dari sumber tersebut tanpa membatasi bidang. Baca metadata listing dahulu. Lewati posting yang jelas ditutup atau sudah usang; cek detail jika metadata yang menentukan kurang.
3. Simpan satu listing di `jobs`: judul, perusahaan, lokasi/moda, tanggal, syarat penting, ringkasan dari deskripsi sumber dan tautan lamaran asli. Gunakan parser per sumber, tanpa LLM untuk mengumpulkan lowongan. Jangan simpan HTML atau menebak syarat dari judul.
4. Gunakan URL sumber kanonik untuk upsert. Jika konten berubah, invalidasi embedding lama dan buat ulang. Jangan buat embedding baru hanya karena crawler melihat listing lagi.

Deadline resmi membatasi `valid_until`. Tanpa deadline, gunakan batas umur berdasarkan tanggal posting atau bukti listing masih aktif. Jika keduanya tidak ada, jangan publikasikan. HTTP 200 tidak cukup untuk memperpanjang. Jika sumber mengonfirmasi tutup atau URL definitif hilang, tarik item; timeout/403 bukan bukti tutup.

Crawler tidak membaca profil pengguna. Loker dan magang masuk AI Chat, bukan grup pengumuman lomba.
