# Blueprint Produk: Campus Talent Intelligence

> Rancangan produk untuk diadopsi dan dikelola oleh satu perguruan tinggi.

## 1. Masalah dan misi kampus

Informasi lomba, magang dan lowongan kerja tersebar di banyak sumber. Data pengalaman dan keterampilan mahasiswa juga sering tidak terhubung dengan peluang tersebut. Dosen dan pihak luar kesulitan menemukan talenta yang tepat tanpa mengenal mahasiswa atau program studinya terlebih dahulu.

Campus Talent Intelligence membantu kampus mengembangkan talenta mahasiswa dengan menghubungkan profil mereka dengan peluang yang tersedia. Kampus menjadi pemilik layanan, menyediakan data identitas resmi, menunjuk pengelola, membiayai operasional dan mengatur penggunaan data mahasiswa. Produk ini tidak menjanjikan penyerapan kerja atau kemenangan lomba; keberhasilan bergantung juga pada partisipasi mahasiswa dan dukungan kampus.

## 2. Dua produk yang saling melengkapi

| Produk | Kegunaan |
| --- | --- |
| AI Chat di web kampus | Menerima pertanyaan, mencari data yang sudah tersimpan, menampilkan daftar peluang atau talenta dan menjelaskan relevansinya. Tidak browsing. |
| Live Announcement WhatsApp | Mengirim informasi lomba yang telah lolos pemeriksaan ke grup resmi kampus. Satu arah, tanpa membaca atau menjawab chat anggota. |

Keduanya menggunakan koleksi peluang yang sama. Pengumuman menjangkau mahasiswa yang belum membuka aplikasi. AI Chat memberi ruang untuk mencari, memperluas hasil dan memilih peluang sendiri.

## 3. Pengalaman pengguna

### Mahasiswa

- Melihat rekomendasi lomba, magang dan loker yang masih relevan waktunya. Pengalaman, skill dan minat membantu menentukan urutan, bukan menentukan apa yang boleh ditemukan.
- Contoh: mahasiswa yang sering mengikuti lomba AI, machine learning dan game development mendapat lomba terkait di atas daftar rekomendasi. Ia tetap dapat mencari lomba bisnis, desain atau bidang baru selama memenuhi syarat penyelenggara.
- Bertanya tentang peluang, meminta alternatif, menampilkan semua bidang atau mengurutkan berdasarkan deadline/terbaru. Profil kosong tidak menghalangi pencarian.
- Mencari dosen pembimbing atau rekan satu kampus berdasarkan topik dan role yang dibutuhkan. Pembentukan tim dan komunikasi berlangsung di luar aplikasi.

### Dosen

- Mencari lomba atau magang/loker yang ingin dibagikan kepada mahasiswa. Rekomendasi awal mengikuti bidang keahlian dosen; pencarian bebas tetap tersedia.
- Mencari mahasiswa untuk riset, proyek atau lomba dengan mendeskripsikan kebutuhan. Profil, pengalaman dan skill menjadi bukti kecocokan; dosen menentukan pilihan akhir.

### Stakeholder / pihak luar

- Perusahaan, instansi atau individu dengan kebutuhan proyek/rekrutmen dapat mengajukan akses kepada kampus. Akses pencarian talenta diberikan setelah akun disetujui kampus.
- Menulis kebutuhan dengan bahasa sendiri, misalnya mencari mahasiswa yang mampu membangun prototipe computer vision. AI menyajikan daftar talenta yang bersedia ditemukan beserta alasan berbasis profil.
- Pihak luar hanya melihat ringkasan talenta yang mahasiswa izinkan untuk tampil. Jika tertarik, stakeholder menghubungi CDC melalui jalur resmi kampus. Tidak ada pembukaan kontak pribadi otomatis atau sistem undangan dalam aplikasi.

## 4. Pengumpulan informasi

- Loker/magang: crawler terjadwal dari portal loker, feed/API yang diizinkan dan halaman karier. Ambil listing lintas bidang yang masih relevan waktunya; tidak perlu AI Agent untuk discovery atau filter berdasarkan pengguna.
- Lomba: worker background mencari kompetisi secara dinamis lewat Google Search melalui akses yang diizinkan, lalu memeriksa website penyelenggara. Ambil metadata dahulu; buka detail hanya kandidat yang masuk akal. Lomba sudah tutup atau khusus kampus lain gugur. Syarat kampus yang ambigu dilewati atau ditahan untuk pemeriksaan.
- Ambil informasi penting saja, bukan seluruh HTML. Gunakan AI untuk memahami syarat lomba dan poster/PDF jika teks tidak cukup. Simpan ringkasan, field yang diperlukan dan embedding dalam SQL. Crawler sama sekali tidak memakai profil pengguna.
- Status, waktu dan kelayakan kampus diperiksa sebelum publikasi; informasi yang salah dapat dinonaktifkan admin. Chat hanya mencari data tersimpan, termasuk saat database tidak memiliki hasil yang cocok.

## 5. Arsitektur dan pengelolaan

Satu aplikasi web/backend dan satu PostgreSQL dengan pgvector. Scheduler menjalankan crawler loker, crawler lomba dan pengirim WhatsApp sebagai tugas background. Data loker dan lomba memiliki tabel masing-masing; embedding dibuat dari ringkasan untuk pencarian semantik. Bot merender pengumuman langsung dari data lomba, tanpa salinan template per lomba.

Kampus menyiapkan data resmi mahasiswa/dosen dari SIAKAD (impor file sebagai awal), grup WhatsApp, admin layanan, kebijakan privasi dan anggaran model. Mahasiswa melengkapi minat, pengalaman dan keterampilan; informasi mandiri bukan sertifikasi kemampuan.

Pengumuman WhatsApp bergantung pada kemampuan integrasi resmi/yang diizinkan untuk grup kampus. Sebelum otomatisasi tersedia, pengelola dapat mengirim template siap pakai secara manual dan mencatat pengiriman. Jangan menjadikan otomasi WhatsApp sebagai syarat agar AI Chat dapat berjalan.

## 6. Roadmap

1. Pilot kampus: profil dasar, sumber peluang terpilih, AI Chat mahasiswa, dosen dan stakeholder yang disetujui, rekomendasi dan pencarian bebas, serta pengumuman lomba satu arah. Mulai dengan sejumlah pengguna dan sumber yang mampu dikelola kampus.
2. Setelah pilot: perbaiki kualitas discovery, pencarian dan rekomendasi; tambah sumber berdasarkan kebutuhan nyata. Pengelolaan tim, rekrutmen, verifikasi sertifikat dan guidebook RAG bukan scope saat ini.

Spesifikasi operasional ada di [PRD](docs/prd.md), [arsitektur](docs/arsitektur.md), [schema database](docs/database-schema.md) dan [indeks fitur](docs/README.md).
