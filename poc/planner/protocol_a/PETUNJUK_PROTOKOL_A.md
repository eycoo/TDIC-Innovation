# Protokol A: ukur sendiri waktu dan kesepakatan

## Tujuan

Protokol ini menghasilkan angka dampak milik Anda sendiri untuk slide E:
- berapa menit Anda menyusun daftar regulasi yang terpicu secara manual;
- berapa menit yang dibutuhkan dengan HomoloGuard;
- seberapa sering jawaban Anda sama dengan jawaban planner.

MoM Technical Meeting (26/11/2026) meminta "estimasi manfaat, seperti persentase peningkatan workflow efficiency". MoM juga meminta data "konkret dan berasal dari data aktual, bukan data fiktif yang dihasilkan oleh AI". Angka yang Anda ukur sendiri memenuhi keduanya. Karena itu, bagian manual harus Anda kerjakan sendiri, tanpa bantuan AI.

## Skenario

Ketiga skenario memakai pasangan kendaraan nyata buatan TMMIN. Datanya dari catatan spesifikasi resmi Toyota-Astra.

| Skenario | Referensi → kandidat | Status |
|---|---|---|
| S7 | Kijang Innova Zenix 2.0 G CVT bensin → 2.0 G HV hybrid | wajib |
| S8 | Yaris Cross 1.5 G CVT bensin → 1.5 G Hybrid EV | disarankan |
| S9 | Innova Zenix Hybrid 2.0 G → 2.0 Q TSS Modellista | pilihan |

S7 dan S8 adalah turunan hybrid yang pernah dibuat TMMIN, mirip dengan rencana Avanza Hybrid. S9 hanya naik tingkat trim dalam satu model.

## Aturan buta

Sebelum bagian manual suatu skenario selesai, jangan buka file berikut. Semuanya memuat jawaban alat.
- `out/report.html` dan `out/summary.md`;
- `out/plan_S7.json`, `out/plan_S8.json`, `out/plan_S9.json`;
- bagian hasil S7–S9 di draf deck dan di gambar matriks hasil.

## Bahan

- **Lembar spesifikasi:** `protocol_a/lembar_spek_S7.md`, `lembar_spek_S8.md`, `lembar_spek_S9.md`. Isinya nilai resmi berdampingan, sengaja tanpa penanda perbedaan.
- **Lembar kerja.** Jika belum ada, jalankan `python -I protocol_a/make_kit.py` dari `poc/planner`. Isi sel kuning di `protocol_a/lembar_kerja_protokol_a.xlsx`. Jangan buat ulang setelah mulai mengisi.
- **PDF regulasi** di folder `sources/`:
  - PM 33/2018: `REG02_pm33_2018_uji_tipe/bn547-2018.pdf`
  - PM 30/2020: `REG19_pm30_2020_perubahan_pm33/bn517-2020.pdf`
  - PM 23/2021 (Pasal 52 dan 55 yang berlaku, termasuk toleransinya): `REG03_pm23_2021_perubahan_kedua_pm33/bn646-2021.pdf`
  - PM 44/2020: `REG15_pm44_2020_bn653/bn653-2020.pdf`
  - PM 86/2020: `REG18_pm86_2020_perubahan_pm44/Permenhub_86_2020.pdf`
  - UN R100, R94, R51, R83, R101, R10, R13-H: folder `UNR100_ods` sampai `UNR013H_ods`. Paragraf definisi "vehicle type" disebut di kolom Regulasi lembar kerja.
- **Stopwatch,** misalnya dari HP.

## Langkah per skenario

1. **Siapkan bahan.** Buka sheet skenario di lembar kerja, lembar spesifikasinya, dan PDF regulasi. Belum menyalakan stopwatch.
2. **Kerjakan manual, sambil diukur.** Nyalakan stopwatch, lalu isi tiga bagian:
   - **Bagian B, butir PM 33.** Bandingkan nilai referensi dan kandidat. Untuk butir bertoleransi (daya, torsi, berat, diameter ban, kapasitas sumbu), cari ayat toleransinya di PM 23/2021 Pasal 52 ayat (8)–(14), lalu hitung sendiri. Tulis nilai dan toleransi yang Anda pakai di kolom Catatan.
   - **Bagian C, uji PM 44.** Periksa apakah kandidat punya motor listrik, lalu tentukan uji mana yang dipicu.
   - **Bagian A, status per regulasi.** Untuk UN R, baca definisi "vehicle type" pada paragraf yang disebut, lalu putuskan. Tulis dasar singkatnya.
3. **Catat waktu manual.** Matikan stopwatch. Di sheet Waktu, isi menit manual, urutan pengerjaan, dan tanggal.
4. **Selesaikan bagian manual semua skenario yang dipilih lebih dulu.** Tabel ringkasan menampilkan semua jawaban sekaligus. Jangan baca kode pengujian atau deskripsi skenario selama pengukuran manual.
5. **Jangan ubah jawaban manual** setelah melihat keluaran alat. Kalau menyadari kekeliruan, tulis di kolom Catatan dengan awalan `SETELAH ALAT:`.

Setelah semua jawaban manual terkunci, jalankan perintah berikut dari `poc/planner` untuk membuat laporan lokal.

```bash
python -I run_planner.py --specs specs --rules rules --scenarios scenarios.json --out ../../build/private
```

Buka `../../build/private/report.html`. Untuk setiap skenario yang dikerjakan, ukur waktu membaca hasil sampai Anda bisa menyetujui atau menolak tiap status. Isi menit review di lembar Waktu.

## Menghitung hasil

Dari folder `poc/planner`, jalankan:

```
python -I protocol_a/compare.py protocol_a/lembar_kerja_protokol_a.xlsx ../../build/private ../../build/private/hasil_protokol_a.md
```

Hasil di `../../build/private/hasil_protokol_a.md` mencakup
- tabel waktu: manual, dengan alat, dan persentase lebih cepat;
- persentase kesepakatan per bagian;
- daftar perbedaan untuk dibahas;
- satu kalimat draf untuk slide E.

## Membaca perbedaan

Planner bukan kunci jawaban, Anda juga bukan. Untuk setiap baris berjenis "beda keputusan", buka pasalnya lagi:
- **Bila Anda yang benar,** aturan planner perlu diperbaiki. Itu temuan yang layak diceritakan, misalnya "Protokol A menemukan satu aturan yang perlu dikoreksi".
- **Bila planner yang benar,** itu contoh butir yang mudah terlewat secara manual. Itu bukti manfaat Quality.

"Beda kepastian" biasanya berarti satu pihak menganggap data cukup dan pihak lain tidak. Planner sengaja tidak pernah menganggap data yang kosong sebagai "sama".

## Yang wajib disebut bersama angkanya

1. Pengukurnya mahasiswa, bukan engineer homologasi. Engineer berpengalaman kemungkinan lebih cepat secara manual. Jangan menyebut angka ini sebagai penghematan di TMMIN.
2. Daftar butir sudah disediakan di lembar kerja. Kerja dari nol akan lebih lama, jadi waktu manual di sini cenderung lebih pendek dari kenyataan.
3. Review dilakukan setelah analisis manual skenario yang sama, sehingga waktu review cenderung lebih pendek.
4. Data publik tidak memuat berat, baterai, dan banyak butir lain. Kedua pihak sama-sama berhenti di "data kurang" untuk butir itu.

## Kejujuran pengukuran

- **Boleh:** Ctrl+F di PDF, kalkulator, dan catatan sendiri.
- **Tidak boleh:** bertanya ke AI untuk bagian manual, atau membuka keluaran alat lebih dulu.
- **Bila terganggu atau jeda,** catat di kolom Catatan dan kurangi dari waktu yang tercatat.

## Membuat ulang kit

Kit ini dibuat oleh `protocol_a/make_kit.py`. Menjalankannya lagi akan **menimpa lembar kerja yang sudah diisi**, jadi buat salinan dulu.
