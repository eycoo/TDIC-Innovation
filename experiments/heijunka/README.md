# HEIJUNKA+ | Pengurutan kendaraan di lini perakitan campuran

[Makalah dan lampiran](HEIJUNKA.pdf) · [Diagram alur](figures/pipeline.pdf) · [Protokol](results/paired/protocol.json) · [Keputusan sebelum uji](results/paired/lock.json) · [Ringkasan dan interval](results/paired/summary.json) · [Riwayat eksperimen](../../README.md#6-research-history)

Penjadwal menyusun ulang kendaraan sebelum produksi tanpa mengubah jumlah setiap model. Ukuran utama adalah jumlah pasangan kendaraan dan stasiun yang memerlukan pengambilalihan tugas. Satu kejadian tidak sama dengan satu kali lini berhenti. Seluruh angka di sini berasal dari simulasi, bukan pengamatan di TMMIN.

## Hasil utama

**[Tabel 1 di bagian 4 makalah](HEIJUNKA.pdf)** membandingkan 15 metode pada 2.160 pesanan publik dengan 100 skenario yang sama per pesanan. Saat operator harus kembali ke awal stasiun, HEIJUNKA+ mencatat rata-rata terendah, yaitu **47,87 kejadian** dibanding 51,92 untuk hibrida lama. Tanpa syarat kembali, hibrida lama unggul dengan 44,36 dibanding 45,40. Panel publik mencakup data pemilihan metode. [Hasil per metode](results/paired/summary.json) tersedia di `public.by_method`.

Pada 720 pesanan baru dari 72 konfigurasi yang sama, HEIJUNKA+ mengurangi kejadian rata-rata **7,51% dibanding hibrida lama** saat operator wajib kembali ke awal pada akhir jadwal. Metode baru menang di 704 pesanan dan kalah di 16. Jika kewajiban itu tidak berlaku, versi lama lebih baik pada frekuensi kejadian.

| Rata-rata pada pesanan baru | Hibrida lama | HEIJUNKA+ |
|---|---:|---:|
| Kejadian dengan batas akhir ↓ | 49,35 | 45,64 |
| Kejadian tanpa syarat kembali ↓ | 42,25 | 43,13 |
| Kejadian nominal dengan batas akhir ↓ | 21,35 | 10,98 |
| Kelebihan permintaan bantuan ↓ | 6,63 | 6,38 |
| Sisa pekerjaan parsial (TU) ↓ | 675,72 | 602,18 |
| Jadwal yang memenuhi seluruh pesanan ↑ | 100% | 100% |

**Replikasi tidak menyamai angka publik.** Pada semua 2.160 kasus, RLsto lokal menghasilkan 80,56 kejadian, dibanding 57,84 dalam publikasi. Sebanyak 28 dari 216 kebijakan menghabiskan lebih dari separuh aksi latihan untuk memilih model yang sudah habis. Selisih HEIJUNKA+ terhadap RLsto lokal tidak dapat disebut peningkatan terhadap SOTA publik. Lihat [diagnostik per lini](results/paired/training_diagnostics.json) dan [kurva asli pelatihan](results/paired/training_curve.tsv). Kolom biaya kurva mencakup penalti aksi invalid, bukan jumlah kejadian evaluasi.

## Apa yang diuji

- **Acuan publik.** [Brammer, Lutz dan Neumann (2022)](https://doi.org/10.1007/s00291-021-00652-x) melaporkan 57,84 kejadian untuk RLsto dan 62,44 untuk SA. [Data asli](https://github.com/InformationSystemsFreiburg/stochastic_mms_dataset/tree/3561435eb646b1eaab0f6a18ba6a7c726be0b2e0) tersedia, tetapi kode, bobot dan seluruh rincian lampiran penulis tidak berhasil diperoleh. Jangan memakai 57,84 sebagai baris kontrol lokal. Klaim rekor global tidak didukung.
- **Pembanding langsung.** Implementasi ulang PPO2 melatih 216 kebijakan terpisah, masing-masing 50 juta aksi. HEIJUNKA+ tidak belajar dari bobot itu. Keduanya menyusun jadwal tetap, lalu menerima gangguan identik pada setiap posisi dan stasiun untuk setiap skenario. Batas perencanaan 300 detik berlaku per pesanan. Waktu aktual dan biaya latihan tetap berbeda.
- **Koreksi evaluator.** Algoritme 2 baris 13 memotong sampel ke rentang `[0, L]`. Eksperimen awal memakai pengambilan ulang. Nilai lama 31,93 tidak setara dengan publikasi. Gunakan `results/paired/` untuk perbandingan baru. Arsip di `results/` satu tingkat di atas tetap tersedia untuk melacak versi lama. Semua urutannya dinilai ulang.
- **Batas akhir.** Syarat utama mewajibkan operator kembali di akhir jadwal sesuai persamaan 8 dan 13. `open_events` dan `open_nominal` memakai batas stasiun biasa sampai unit terakhir. Latihan RLsto memakai batas biasa. Variasi `AB/open` dan `AB/closed` mengukur pengaruh tujuan pencarian di bawah kedua aturan.

## Penelusuran

| Pertanyaan | Kode | Bukti |
|---|---|---|
| Apa yang dilatih? | [rlsto.py](rlsto.py), [rlsto.cu](rlsto.cu) | [Konfigurasi](results/paired/training.json) dan [aktor per lini](results/paired/rlsto.npz) |
| Bagaimana risiko dihitung? | [paired_search.py](paired_search.py) | [Resolusi dan batas akhir](results/paired/numerics.json) |
| Bagaimana 25 kombinasi α dan β dipilih? | [paired_study.py](paired_study.py) | [Grid](results/paired/grid.npz), [komponen](results/paired/components.npz) dan [keputusan](results/paired/lock.json) |
| Apa yang terjadi jika A, B atau C dilepas? | [robustness.py](robustness.py) | [Delapan kombinasi](results/paired/holdout_factors.npz) dan [interaksi](results/paired/sensitivity.json) |
| Apa pengaruh urutan awal, jumlah percobaan dan pertukaran akhir? | [paper.py](paper.py) | Bagian 5 membandingkan [urutan awal](results/paired/crossovers.npz), [AB tiga kali](results/paired/numerics.npz) dan [kombinasi komponen](results/paired/holdout_factors.npz) pada 720 pesanan uji yang sama. |
| Apakah hasil bertahan pada pesanan baru? | [paired_eval.py](paired_eval.py) | [2.160 kasus publik](results/paired/public.npz) dan [720 pesanan baru](results/paired/fresh.npz) |
| Apakah jalur cepat atau kombinasi dengan RL membantu? | [crossovers.py](crossovers.py) | [Waktu dan skor CPU serial](results/paired/crossovers.json) |
| Bagaimana membedakan sisa pekerjaan dan bantuan penuh? | [partial_time.py](partial_time.py) | [Batas Markov, selisih berpasangan dan hash](results/paired/summary.json) |

`HEIJUNKA+` adalah varian yang dikunci pada 360 kasus pengembangan, dengan α = 0,25 dan β = 0,75. Pilihan itu harus menandingi rata-rata nominal Greedy di kedua batas akhir. Varian pascaseleksi tidak boleh menggantikannya berdasarkan panel uji. Tiga seed pencarian, lima seed evaluasi, dan satu seed pelatihan PPO mengukur sumber variasi yang berbeda. Panel 720 pesanan baru memakai konfigurasi fisik yang sudah dikenal. Generator membuang duplikat terhadap sepuluh pesanan publik di setiap lini. Tidak ada klaim bahwa permintaan acak yang sama belum pernah muncul dalam pelatihan.

### Cara membaca berkas NPZ

Setiap baris mewakili satu pesanan. `ids = 10 × nomor_lini + indeks_pesanan`. ID hanya unik di dalam satu panel. `methods` memberi urutan kolom metode. Kode `---` berarti Greedy. `sequence` memakai indeks model mulai nol dan mengisi sisa tempat dengan `-1`. `counts` menyimpan kejadian setiap skenario untuk aturan utama. `values` menyimpan angka berikut sesuai urutan `metrics`.

| Kolom | Makna | Arah |
|---|---|---|
| `events`, `nominal` | Kejadian bantuan penuh dengan gangguan atau pada waktu rata-rata | ↓ |
| `partial_tu` | Sisa pekerjaan jika bantuan hanya menyelesaikan kekurangan, dalam satuan waktu tolok ukur | ↓ |
| `excess_calls` | Permintaan melebihi kapasitas satu petugas per kelompok maksimal 20 stasiun pada siklus fisik yang sama | ↓ |
| `open_events`, `open_nominal`, `open_partial_tu` | Ukuran yang sama tanpa syarat kembali pada akhir urutan | ↓ |
| `full_handoff_tu` | Jumlah seluruh waktu tugas yang diambil alih, bukan sisa pekerjaan | ↓ |
| `plan_ms` | Waktu penyusunan jadwal, tidak termasuk evaluasi | ↓ |
| Pemenuhan pesanan | Setiap jadwal wajib lolos pemeriksaan jumlah unit sebelum mendapat skor | ↑ |

Untuk perbandingan kecepatan gunakan `crossovers.json`. Waktu di `public.npz` memadukan pekerjaan CPU paralel dan pengukuran arsip untuk kontrol lama. Nilai biaya Markov pada `partial_bounds` berurutan batas bawah dan atas untuk akhir terbuka, lalu batas bawah dan atas untuk akhir wajib. Ini bukan interval kepercayaan. Referensi teori ada pada [Zhao dkk. (2007)](https://doi.org/10.1002/nav.20241). Diskretisasi penulis tidak diklaim identik.

## Membuat ulang makalah dan gambar

Jalankan `python paper.py` dari folder ini setelah memasang dependensi Python, Times New Roman, serta pdfLaTeX dengan `geometry`, `amsmath`, `amssymb`, `booktabs`, `graphicx` dan `hyperref`. Tidak perlu GPU, data mentah atau pelatihan ulang. Naskah memakai Computer Modern di kertas Letter. [Sumber LaTeX](paper.tex) mengambil angka melalui [pembangun laporan](paper.py) yang memeriksa hash berkas eksperimen sebelum menyusun tabel.

[Skrip gambar](paper_figures.py) menghasilkan PDF vektor untuk makalah dan PNG untuk GitHub di `figures/`. [Diagram](figures/pipeline.png) menampilkan urutan Greedy dan HEIJUNKA+ untuk pesanan baru 3060. [Perubahan peringkat](figures/boundary.pdf) memakai semua 72 lini di `fresh.npz`. Setiap garis menghubungkan dua aturan akhir untuk satu lini. [Aksi latihan](figures/training.pdf) memakai `training_diagnostics.json`, [pemilihan bobot](figures/weights.pdf) memakai `lock.json`, dan [efek komponen](figures/contrasts.pdf) memakai `sensitivity.json`. Pada perbandingan dua metode, selisih negatif berarti HEIJUNKA+ membutuhkan lebih sedikit bantuan daripada pembanding.

## Menjalankan ulang

Jalankan dari folder ini dengan CPython 3.10 dalam lingkungan terpisah. Untuk memeriksa hasil tersimpan tanpa mengunduh data atau memakai GPU, jalankan perintah berikut.

```sh
python -m pip install -r requirements.txt
python check_results.py
python -m pytest -q
python readme_figures.py
```

[Pemeriksa](check_results.py) mencocokkan hash kode dan berkas, menghitung ulang tabel dari hasil per pesanan, lalu membandingkan angka dan interval dengan [ringkasan web](../../web/heijunka/evidence.json). [Skrip visual](readme_figures.py) membuat grafik perbandingan 15 metode, rincian kasus kalah, dan kurva pelatihan di [folder gambar](../../image/heijunka/).

Untuk mengulang simulasi, gunakan salinan terpisah. Perintah di bawah menulis ulang hasil dan waktu pengukuran. Pengunduhan pertama mengambil arsip Freiburg dan memeriksa SHA-256 atas nama berkas dan isi `main_analysis`. Skrip menyimpan data mentah dan checkpoint optimizer di `../../build/`, di luar arsip penelitian.

```sh
python training_diagnostics.py
python paired_report.py
python paper.py
```

`paired_report.py` memeriksa permintaan dan hitungan skenario, memutar ulang lima jadwal inti per pesanan, menghitung batas Markov dan interval per lini, lalu membangun ulang `summary.json`.

Untuk mengulang pelatihan dari nol, gunakan GPU NVIDIA dengan PyTorch CUDA. Mesin studi memakai RTX 4060 Laptop dan `torch 2.13.0+cu126`. Kernel dikompilasi saat mulai menggunakan NVRTC PyTorch. `--smoke` menguji GAE lintas lingkungan dan pemulihan checkpoint secara terpisah. `rlsto.py` melanjutkan otomatis dari `../../build/heijunka-ppo/train.pt` jika hash kode dan data sama. Gunakan folder kerja baru untuk memulai di langkah nol. Jangan memuat checkpoint PyTorch dari sumber yang tidak dipercaya.

```sh
python -m pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cu126
python rlsto.py --smoke
python rlsto.py
```

Untuk membangun ulang eksperimen dengan aktor tersimpan atau aktor hasil pelatihan di atas, jalankan berurutan. Dua perintah pertama hanya diperlukan jika ingin membuat ulang arsip pendahulu. `select` mengunci kode, parameter dan bukti pemilihan sebelum `factors` dan `compare`. Bila memakai aktor tersimpan, jalankan `python training_diagnostics.py` tanpa `--checkpoint` agar memakai sisa pesanan di `training_tail.npz`.

```sh
python run.py --workers 10
python confirm.py
python paired_study.py select
python paired_study.py factors
python numerics.py
python paired_study.py compare
python training_diagnostics.py --checkpoint ../../build/heijunka-ppo/train.pt
python crossovers.py
python robustness.py
python paired_report.py
python paper.py
```

Waktu CPU dan jumlah calon multicalon mengikuti mesin yang dipakai. Pelatihan GPU juga bisa menghasilkan bobot berbeda. Untuk memeriksa hasil yang dilaporkan tanpa variasi itu, gunakan berkas jadwal tersimpan, bukan pelatihan ulang. Batas generalisasi, kasus kalah, metode terdahulu dan penjelasan rumus ada di [naskah sumber](paper.tex).
