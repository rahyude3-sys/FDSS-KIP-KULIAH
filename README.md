# SISTEM PENDUKUNG KEPUTUSAN KIP KULIAH

## Identitas

- **Nama:** Delta Rahayu
- **NIM:** 2431006
- **Institusi:** Universitas Lembah Dempo

## Deskripsi Proyek

Sistem Pendukung Keputusan (SPK) KIP Kuliah merupakan aplikasi berbasis web yang dikembangkan menggunakan metode **Fuzzy Decision Support System (FDSS)** untuk membantu proses evaluasi dan pemeringkatan kandidat penerima KIP Kuliah.

Sistem mengolah data kandidat berdasarkan empat dimensi penilaian (C1–C4), menggunakan mekanisme fuzzy inference dan defuzzifikasi centroid untuk menghasilkan skor serta kategori kelayakan.

## Tujuan

1. Membantu proses penilaian kandidat secara sistematis.
2. Mengolah beberapa kriteria penilaian menjadi skor kelayakan.
3. Menghasilkan pemeringkatan kandidat.
4. Mendukung analisis dan evaluasi hasil pengambilan keputusan.

## Fitur Sistem

- Penilaian empat dimensi kriteria C1–C4.
- Fuzzy inference menggunakan fungsi keanggotaan.
- Defuzzifikasi menggunakan metode centroid.
- Klasifikasi status kelayakan kandidat.
- Pemeringkatan kandidat.
- Pengelolaan data menggunakan SQLite dengan mode WAL.
- Audit trail dan riwayat evaluasi.
- Evaluasi ulang data kandidat.
- Analisis sensitivitas.
- Perbandingan hasil FDSS dan SAW.
- Laporan Excel dan visualisasi hasil.

## Metode

Metode utama yang digunakan adalah Fuzzy Decision Support System (FDSS).

Tahapan pengolahan meliputi:
1. Persiapan dan pembersihan data.
2. Penilaian berdasarkan kriteria C1–C4.
3. Fuzzifikasi menggunakan fungsi keanggotaan.
4. Evaluasi aturan fuzzy.
5. Defuzzifikasi menggunakan centroid.
6. Penentuan kategori kelayakan dan peringkat.
7. Analisis sensitivitas dan perbandingan dengan metode SAW.

## Teknologi

- Python
- Streamlit
- Pandas
- NumPy
- Matplotlib
- SQLite

## Struktur File

| File | Keterangan |
|---|---|
| `app.py` | Aplikasi utama Streamlit |
| `fdss_engine.py` | Mesin perhitungan FDSS dan evaluasi |
| `rules_config.json` | Konfigurasi kriteria dan aturan penilaian |
| `requirements.txt` | Daftar dependensi Python |
| `Data_Pendaftar_KIP_Bersih.xlsx` | Dataset kandidat |
| `hasil_demo_streamlit.csv` | Data hasil demonstrasi |
| `logo_uniled.png` | Logo aplikasi |

## Instalasi dan Menjalankan Aplikasi

Pastikan Python sudah terpasang.

Clone repositori:

```bash
git clone https://github.com/rahyude3-sys/FDSS-KIP-KULIAH.git
```

Masuk ke folder proyek:

```bash
cd FDSS-KIP-KULIAH
```

Instal dependensi:

```bash
pip install -r requirements.txt
```

Jalankan aplikasi:

```bash
streamlit run app.py
```

## Catatan Dataset

Dataset yang digunakan dalam demonstrasi dan pengujian sistem terdiri atas 80 kandidat simulasi. Data tersebut bukan data pendaftar KIP Kuliah yang sebenarnya dan tidak merepresentasikan penerima bantuan yang telah ditetapkan secara resmi.

## Batasan Penggunaan

Sistem merupakan alat bantu pengambilan keputusan. Hasil perhitungan dan pemeringkatan perlu ditinjau bersama kelengkapan administrasi serta verifikasi data sebelum digunakan sebagai dasar penetapan penerima.

## Penutup

Proyek ini dikembangkan sebagai bagian dari UAS Capstone Project Sistem Pendukung Keputusan.
