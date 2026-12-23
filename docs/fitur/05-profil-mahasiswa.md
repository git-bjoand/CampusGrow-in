# 05: Profil mahasiswa dan dosen

Admin mengimpor data mahasiswa/dosen dari file resmi kampus. Identitas, prodi, jenjang, semester dan status akademik mahasiswa terkunci dari edit mandiri. Impor ulang memperbarui data resmi tanpa menimpa data yang ditulis pengguna. Tidak perlu IPK, nilai mata kuliah, atau CV mentah untuk rekomendasi pilot.

Mahasiswa mengisi minat, skill dan ringkasan pengalaman (proyek, lomba, magang) langsung di profil. Dosen menulis bidang keahlian dan topik riset. Tidak perlu parser CV, tabel pengalaman per entri atau verifikasi sertifikat.

Pisahkan data untuk personalisasi milik sendiri dari ringkasan yang disetujui untuk pencarian talenta. `open_to_research`, `open_to_competition`, `open_to_work` dan `open_to_supervision` default `false` dan diperiksa di backend sesuai tujuan pencarian. Perubahan ringkasan menginvalidasi embedding lama; perubahan izin berlaku langsung. Tidak perlu embedding profil untuk rekomendasi peluang sendiri: query semantik dapat dibentuk dari ringkasan minat dan pengalaman terkini.
