# 04: Live Announcement WhatsApp

Grup resmi kampus menerima pengumuman lomba satu arah. Aplikasi tidak membaca, menyimpan, memproses atau membalas pesan anggota. Pengiriman tidak memanggil LLM.

1. Pilih lomba aktif yang bisa diikuti mahasiswa kampus, sedang buka, belum lewat deadline dan belum dikirim. Jam dan jumlah pesan diatur kampus. Tidak ada approval per pesan.
2. Render judul, syarat, deadline, tautan daftar dan poster bila ada langsung dari `competitions`. Tidak perlu tabel template atau salinan data lomba. Jangan isi hadiah/biaya yang tidak disebutkan sumber.
3. Reservasi baris di `broadcasts` sebelum mengirim. Isi `sent_at` jika berhasil. Jika kegagalan dipastikan belum mengirim, reservasi bisa dilepas untuk percobaan terbatas. Bila hasilnya tidak pasti, periksa grup sebelum mencoba lagi. Lomba yang sudah diumumkan tetap bisa ditemukan di Chat.

Gunakan integrasi yang diizinkan setelah pengiriman ke grup diuji pada akun kampus. Jika belum didukung, admin dapat mengirim template yang sama secara manual dan mencatat hasil.
