# 13: Pencarian talenta untuk pihak luar

Perusahaan, instansi dan individu dapat meminta akses melalui CDC. Admin kampus memeriksa identitas dan keperluan, lalu mengaktifkan akun bila disetujui. Backend menolak pencarian jika akun stakeholder belum aktif.

1. Stakeholder menulis kebutuhan pekerjaan/proyek dalam bahasa sendiri. Sistem mencari hanya profil yang `open_to_work` dan memakai ringkasan yang disetujui untuk penggunaan eksternal.
2. Backend dan LLM hanya memakai ringkasan yang telah disaring, tanpa nama, `user_id`, kontak, CV, nilai, tautan personal atau detail yang langsung mengungkap identitas. Tampilkan kemampuan, pengalaman ringkas dan alasan kecocokan, bukan penilaian seleksi otomatis.
3. Jika tertarik, stakeholder menghubungi CDC melalui kontak institusi. Aplikasi tidak membuka data pribadi, mengirim undangan atau mengelola komunikasi. CDC mengikuti prosedur kampus dan meminta persetujuan mahasiswa sebelum membagikan data di luar aplikasi.

Mahasiswa dapat mencabut izin ditemukan kapan saja; hasil berikutnya dan konteks chat tidak boleh memuat ulang ringkasan tersebut. Batasi pencarian massal, audit akses sensitif dan hentikan akses akun yang dinonaktifkan. Ini pencarian talenta, bukan sistem rekrutmen.
