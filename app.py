import os
import json
import sqlite3
import shutil
from datetime import datetime

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from fdss_engine import (
    evaluasi_dataframe,
    analisis_sensitivitas,
    ringkasan_sensitivitas,
    evaluasi_saw,
    kategori_fuzzy
)

# =========================================================
# 1. KONFIGURASI APLIKASI
# =========================================================

st.set_page_config(
    page_title="FDSS KIP Kuliah",
    page_icon="🎓",
    layout="wide"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database_fdss.db")
CONFIG_PATH = os.path.join(BASE_DIR, "rules_config.json")
FILE_HASIL = os.path.join(BASE_DIR, "hasil_demo_streamlit.csv")
FILE_MENTAH = os.path.join(BASE_DIR, "Data_Pendaftar_KIP_Bersih.xlsx")

FOLDER_BACKUP = os.path.join(BASE_DIR, "05_SISTEM_UPDATE_AMAN")
FOLDER_DOKUMEN = os.path.join(FOLDER_BACKUP, "dokumen_kandidat")

os.makedirs(FOLDER_BACKUP, exist_ok=True)
os.makedirs(FOLDER_DOKUMEN, exist_ok=True)


def waktu_sekarang():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def koneksi_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


def siapkan_database():
    conn = koneksi_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS data_kandidat (
            No_Pendaftaran TEXT PRIMARY KEY,
            NIK TEXT,
            Nama_Siswa TEXT,
            Asal_Sekolah TEXT,
            Pilihan_Prodi_1 TEXT,
            Aktif_DTSEN TEXT,
            Desil_DTSEN TEXT,
            No_KIP TEXT,
            No_KKS TEXT,
            Pekerjaan_Ayah TEXT,
            Pekerjaan_Ibu TEXT,
            Penghasilan_Ayah TEXT,
            Penghasilan_Ibu TEXT,
            Kepemilikan_Rumah TEXT,
            Sumber_Listrik TEXT,
            Luas_Tanah TEXT,
            Luas_Bangunan TEXT,
            Sumber_Air TEXT,
            MCK TEXT,
            Jumlah_Tanggungan TEXT,
            Prestasi_Siswa TEXT,
            Jarak_Pusat_Kota_KM TEXT,
            Status_Verifikasi TEXT DEFAULT 'BELUM DIVERIFIKASI',
            Catatan_Verifikasi TEXT,
            Petugas_Verifikasi TEXT,
            Waktu_Verifikasi TEXT,
            Waktu_Pendaftaran TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_trail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TEXT,
            aktivitas TEXT,
            pengguna TEXT,
            keterangan TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS hasil_evaluasi_fdss (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            No_Pendaftaran TEXT,
            waktu_evaluasi TEXT,
            Indeks_Fuzzy REAL,
            Skor_Pakar REAL,
            Kategori_Fuzzy TEXT,
            Peringkat INTEGER,
            Status_Administrasi TEXT,
            sumber_evaluasi TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS calon_penerima (
            No_Pendaftaran TEXT PRIMARY KEY,
            Nama_Siswa TEXT,
            Indeks_Fuzzy REAL,
            Kategori_Fuzzy TEXT,
            Peringkat INTEGER,
            waktu_penetapan TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS penetapan_final (
            No_Pendaftaran TEXT PRIMARY KEY,
            Nama_Siswa TEXT,
            Indeks_Fuzzy REAL,
            Kategori_Fuzzy TEXT,
            Peringkat INTEGER,
            Nomor_SK TEXT,
            Tanggal_SK TEXT,
            waktu_penetapan TEXT
        )
    """)

    # Menambahkan kolom jika database lama belum memilikinya.
    kolom_baru = {
        "Status_Verifikasi": "TEXT DEFAULT 'BELUM DIVERIFIKASI'",
        "Catatan_Verifikasi": "TEXT",
        "Petugas_Verifikasi": "TEXT",
        "Waktu_Verifikasi": "TEXT",
        "Waktu_Pendaftaran": "TEXT"
    }

    cur.execute("PRAGMA table_info(data_kandidat)")
    kolom_lama = [row[1] for row in cur.fetchall()]

    for nama_kolom, tipe in kolom_baru.items():
        if nama_kolom not in kolom_lama:
            cur.execute(
                f"ALTER TABLE data_kandidat ADD COLUMN {nama_kolom} {tipe}"
            )

    conn.commit()
    conn.close()


def simpan_audit(aktivitas, pengguna="Sistem", keterangan=""):
    conn = koneksi_db()
    conn.execute("""
        INSERT INTO audit_trail (waktu, aktivitas, pengguna, keterangan)
        VALUES (?, ?, ?, ?)
    """, (waktu_sekarang(), aktivitas, pengguna, str(keterangan)))
    conn.commit()
    conn.close()


def backup_database():
    if os.path.exists(DB_PATH):
        nama = "database_fdss_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".db"
        tujuan = os.path.join(FOLDER_BACKUP, nama)
        shutil.copy2(DB_PATH, tujuan)
        return tujuan
    return None


def backup_file_config():
    if os.path.exists(CONFIG_PATH):
        nama = "rules_config_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
        tujuan = os.path.join(FOLDER_BACKUP, nama)
        shutil.copy2(CONFIG_PATH, tujuan)
        return tujuan
    return None


siapkan_database()


# =========================================================
# 2. MEMUAT KONFIGURASI DAN DATA
# =========================================================

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    rules_config = json.load(f)

df = pd.read_csv(FILE_HASIL)
df.columns = df.columns.astype(str).str.strip()

df_mentah = pd.read_excel(FILE_MENTAH)
df_mentah.columns = df_mentah.columns.astype(str).str.strip()


# =========================================================
# 3. PEMBERSIHAN DATA
# =========================================================

def bersihkan_data(data):
    hasil = data.copy()
    jumlah_kosong_awal = int(hasil.isna().sum().sum())

    for kolom in hasil.columns:
        if hasil[kolom].dtype == "object":
            hasil[kolom] = (
                hasil[kolom]
                .fillna("Tidak Diketahui")
                .astype(str)
                .str.strip()
            )
            hasil[kolom] = hasil[kolom].replace(
                ["", "nan", "None", "NaN"],
                "Tidak Diketahui"
            )

    jumlah_kosong_akhir = int(hasil.isna().sum().sum())

    return hasil, jumlah_kosong_awal, jumlah_kosong_akhir


df_mentah, nan_awal, nan_akhir = bersihkan_data(df_mentah)

# Menambahkan jarak apabila belum tersedia.
# Nilai jarak ini merupakan data simulasi untuk kebutuhan UAS.
if "Jarak_Pusat_Kota_KM" not in df_mentah.columns:
    if "Jarak Pusat Kota (KM)" in df_mentah.columns:
        df_mentah["Jarak_Pusat_Kota_KM"] = df_mentah["Jarak Pusat Kota (KM)"]
    else:
        df_mentah["Jarak_Pusat_Kota_KM"] = [
            (i % 60) + 1 for i in range(len(df_mentah))
        ]

if "Jarak Pusat Kota (KM)" not in df_mentah.columns:
    df_mentah["Jarak Pusat Kota (KM)"] = df_mentah["Jarak_Pusat_Kota_KM"]


# =========================================================
# 4. FUNGSI PENDUKUNG
# =========================================================

def evaluasi_aman(data):
    """Menjalankan evaluasi FDSS dan mengembalikan hasil."""
    try:
        hasil = evaluasi_dataframe(data.copy(), rules_config)
        return hasil
    except Exception as e:
        st.error(f"Evaluasi FDSS gagal: {e}")
        return pd.DataFrame()


def simpan_riwayat_evaluasi(hasil, sumber="Batch Re-Evaluation"):
    if hasil is None or hasil.empty:
        return

    kolom_wajib = [
        "No_Pendaftaran",
        "Indeks_Fuzzy",
        "Skor_Pakar",
        "Kategori_Fuzzy",
        "Peringkat",
        "Status_Administrasi"
    ]

    data = hasil.copy()

    for kolom in kolom_wajib:
        if kolom not in data.columns:
            data[kolom] = None

    conn = koneksi_db()
    cur = conn.cursor()

    for _, row in data.iterrows():
        cur.execute("""
            INSERT INTO hasil_evaluasi_fdss (
                No_Pendaftaran, waktu_evaluasi, Indeks_Fuzzy,
                Skor_Pakar, Kategori_Fuzzy, Peringkat,
                Status_Administrasi, sumber_evaluasi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(row["No_Pendaftaran"]),
            waktu_sekarang(),
            row["Indeks_Fuzzy"],
            row["Skor_Pakar"],
            str(row["Kategori_Fuzzy"]),
            row["Peringkat"],
            str(row["Status_Administrasi"]),
            sumber
        ))

    conn.commit()
    conn.close()


def baca_data_kandidat():
    conn = koneksi_db()
    hasil = pd.read_sql_query("SELECT * FROM data_kandidat", conn)
    conn.close()
    return hasil


def gabungkan_profil_database(data):
    """Memasukkan perubahan profil dari SQLite ke data evaluasi."""
    hasil = data.copy()
    profil = baca_data_kandidat()

    if profil.empty or "No_Pendaftaran" not in hasil.columns:
        return hasil

    kolom_pemetaan = {
        "Aktif_DTSEN": ["Aktif DTSEN", "Aktif_DTSEN"],
        "Desil_DTSEN": ["Desil DTSEN", "Desil_DTSEN"],
        "No_KIP": ["No. KIP", "No_KIP"],
        "No_KKS": ["No. KKS", "No_KKS"],
        "Pekerjaan_Ayah": ["Pekerjaan Ayah", "Pekerjaan_Ayah"],
        "Pekerjaan_Ibu": ["Pekerjaan Ibu", "Pekerjaan_Ibu"],
        "Penghasilan_Ayah": ["Penghasilan Ayah", "Penghasilan_Ayah"],
        "Penghasilan_Ibu": ["Penghasilan Ibu", "Penghasilan_Ibu"],
        "Kepemilikan_Rumah": ["Kepemilikan Rumah", "Kepemilikan_Rumah"],
        "Sumber_Listrik": ["Sumber Listrik", "Sumber_Listrik"],
        "Luas_Tanah": ["Luas Tanah", "Luas_Tanah"],
        "Luas_Bangunan": ["Luas Bangunan", "Luas_Bangunan"],
        "Sumber_Air": ["Sumber Air", "Sumber_Air"],
        "MCK": ["MCK"],
        "Jumlah_Tanggungan": ["Jumlah Tanggungan", "Jumlah_Tanggungan"],
        "Prestasi_Siswa": ["Prestasi Siswa", "Prestasi_Siswa"],
        "Jarak_Pusat_Kota_KM": [
            "Jarak Pusat Kota (KM)",
            "Jarak_Pusat_Kota_KM"
        ]
    }

    profil = profil.drop_duplicates("No_Pendaftaran", keep="last")
    hasil = hasil.merge(
        profil,
        on="No_Pendaftaran",
        how="left",
        suffixes=("", "_db")
    )

    for sumber, tujuan_list in kolom_pemetaan.items():
        kolom_db = sumber + "_db"

        if kolom_db not in hasil.columns:
            continue

        for tujuan in tujuan_list:
            if tujuan in hasil.columns:
                hasil[tujuan] = hasil[kolom_db].where(
                    hasil[kolom_db].notna()
                    & (hasil[kolom_db].astype(str).str.strip() != ""),
                    hasil[tujuan]
                )
            else:
                hasil[tujuan] = hasil[kolom_db]

        hasil.drop(columns=[kolom_db], inplace=True)

    # Membersihkan kolom sisa dari proses merge.
    hasil = hasil.loc[:, ~hasil.columns.duplicated()]
    return hasil


def ambil_nilai(row, nama_kolom, default="Tidak Diketahui"):
    if nama_kolom in row.index:
        nilai = row[nama_kolom]
        if pd.notna(nilai) and str(nilai).strip():
            return str(nilai).strip()
    return default


def simpan_profil(row):
    kolom = [
        "No_Pendaftaran", "NIK", "Nama_Siswa", "Asal_Sekolah",
        "Pilihan_Prodi_1", "Aktif_DTSEN", "Desil_DTSEN",
        "No_KIP", "No_KKS", "Pekerjaan_Ayah", "Pekerjaan_Ibu",
        "Penghasilan_Ayah", "Penghasilan_Ibu", "Kepemilikan_Rumah",
        "Sumber_Listrik", "Luas_Tanah", "Luas_Bangunan",
        "Sumber_Air", "MCK", "Jumlah_Tanggungan", "Prestasi_Siswa",
        "Jarak_Pusat_Kota_KM"
    ]

    nilai = [row.get(k, "") for k in kolom]

    conn = koneksi_db()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO data_kandidat (
            No_Pendaftaran, NIK, Nama_Siswa, Asal_Sekolah,
            Pilihan_Prodi_1, Aktif_DTSEN, Desil_DTSEN,
            No_KIP, No_KKS, Pekerjaan_Ayah, Pekerjaan_Ibu,
            Penghasilan_Ayah, Penghasilan_Ibu, Kepemilikan_Rumah,
            Sumber_Listrik, Luas_Tanah, Luas_Bangunan,
            Sumber_Air, MCK, Jumlah_Tanggungan, Prestasi_Siswa,
            Jarak_Pusat_Kota_KM, Waktu_Pendaftaran
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(No_Pendaftaran) DO UPDATE SET
            NIK=excluded.NIK,
            Nama_Siswa=excluded.Nama_Siswa,
            Asal_Sekolah=excluded.Asal_Sekolah,
            Pilihan_Prodi_1=excluded.Pilihan_Prodi_1,
            Aktif_DTSEN=excluded.Aktif_DTSEN,
            Desil_DTSEN=excluded.Desil_DTSEN,
            No_KIP=excluded.No_KIP,
            No_KKS=excluded.No_KKS,
            Pekerjaan_Ayah=excluded.Pekerjaan_Ayah,
            Pekerjaan_Ibu=excluded.Pekerjaan_Ibu,
            Penghasilan_Ayah=excluded.Penghasilan_Ayah,
            Penghasilan_Ibu=excluded.Penghasilan_Ibu,
            Kepemilikan_Rumah=excluded.Kepemilikan_Rumah,
            Sumber_Listrik=excluded.Sumber_Listrik,
            Luas_Tanah=excluded.Luas_Tanah,
            Luas_Bangunan=excluded.Luas_Bangunan,
            Sumber_Air=excluded.Sumber_Air,
            MCK=excluded.MCK,
            Jumlah_Tanggungan=excluded.Jumlah_Tanggungan,
            Prestasi_Siswa=excluded.Prestasi_Siswa,
            Jarak_Pusat_Kota_KM=excluded.Jarak_Pusat_Kota_KM
    """, tuple(nilai) + (waktu_sekarang(),))

    conn.commit()
    conn.close()


# =========================================================
# 5. EVALUASI DATA UTAMA
# =========================================================

data_evaluasi = gabungkan_profil_database(df_mentah)
hasil_fdss = evaluasi_aman(data_evaluasi)

if not hasil_fdss.empty:
    df = hasil_fdss.copy()


# =========================================================
# 6. TAMPILAN DAN TEMA
# =========================================================

st.markdown("""
<style>
.stApp {
    background-color: #F2F8FF;
}
section[data-testid="stSidebar"] {
    background-color: #DCEEFF;
}
h1, h2, h3 {
    color: #155A91;
}
div[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #C8E1F7;
    padding: 14px;
    border-radius: 12px;
}
.stButton > button {
    background-color: #2584C7;
    color: white;
    border-radius: 8px;
    border: none;
}
.stButton > button:hover {
    background-color: #17669F;
    color: white;
}
</style>
""", unsafe_allow_html=True)

st.title("🎓 Sistem Pendukung Keputusan KIP Kuliah")
st.markdown(
    "### Fuzzy Decision Support System (FDSS)"
    " — Universitas Lembah Dempo"
)
st.caption(
    "Sistem evaluasi kelayakan calon penerima KIP Kuliah "
    "| UAS Capstone Project"
)

st.divider()

portal = st.sidebar.radio(
    "Pilih Portal",
    ["Publik", "Pendaftar", "Operator", "Admin"]
)

st.sidebar.markdown("---")
st.sidebar.caption("FDSS KIP Kuliah")
st.sidebar.caption("Universitas Lembah Dempo")


# =========================================================
# 7. PORTAL PUBLIK
# =========================================================

if portal == "Publik":
    st.header("🌐 Portal Transparansi Publik")
    st.write(
        "Portal ini menampilkan informasi umum hasil evaluasi. "
        "Data NIK dan informasi pribadi tidak ditampilkan."
    )

    if hasil_fdss.empty:
        st.warning("Data evaluasi belum tersedia.")
    else:
        total = len(hasil_fdss)

        if "Flag_Gugur" in hasil_fdss.columns:
            jumlah_lolos = int((~hasil_fdss["Flag_Gugur"].astype(bool)).sum())
            jumlah_gugur = total - jumlah_lolos
        else:
            jumlah_lolos = total
            jumlah_gugur = 0

        c1, c2, c3 = st.columns(3)
        c1.metric("Total Pendaftar", total)
        c2.metric("Lolos Administrasi", jumlah_lolos)
        c3.metric("Gugur Administrasi", jumlah_gugur)

        st.subheader("Distribusi Kategori FDSS")

        if "Kategori_Fuzzy" in hasil_fdss.columns:
            distribusi = (
                hasil_fdss["Kategori_Fuzzy"]
                .fillna("Tidak Diketahui")
                .value_counts()
            )

            fig, ax = plt.subplots(figsize=(8, 4))
            distribusi.plot(kind="bar", ax=ax)
            ax.set_xlabel("Kategori Kelayakan")
            ax.set_ylabel("Jumlah Pendaftar")
            ax.set_title("Distribusi Hasil Evaluasi FDSS")
            plt.xticks(rotation=0)
            st.pyplot(fig)
            plt.close(fig)

        st.subheader("10 Pendaftar dengan Peringkat Teratas")

        if "Peringkat" in hasil_fdss.columns:
            kolom_tampil = [
                c for c in [
                    "Peringkat", "No_Pendaftaran",
                    "Kategori_Fuzzy", "Indeks_Fuzzy"
                ] if c in hasil_fdss.columns
            ]

            top10 = hasil_fdss.sort_values(
                "Peringkat", ascending=True
            ).head(10)

            st.dataframe(
                top10[kolom_tampil],
                use_container_width=True,
                hide_index=True
            )

        st.subheader("Pencarian Status Pendaftar")
        nomor = st.text_input("Masukkan Nomor Pendaftaran")

        if st.button("Cari Status"):
            data_cari = hasil_fdss[
                hasil_fdss["No_Pendaftaran"].astype(str) == nomor.strip()
            ]

            if data_cari.empty:
                st.warning("Nomor pendaftaran tidak ditemukan.")
            else:
                row = data_cari.iloc[0]

                st.success("Data pendaftar ditemukan.")
                st.write("Nomor Pendaftaran:", row["No_Pendaftaran"])

                if "Status_Administrasi" in row.index:
                    st.write("Status Administrasi:", row["Status_Administrasi"])

                if "Kategori_Fuzzy" in row.index:
                    st.write("Kategori Kelayakan:", row["Kategori_Fuzzy"])

                if "Peringkat" in row.index:
                    st.write("Peringkat:", row["Peringkat"])

                if "Indeks_Fuzzy" in row.index:
                    st.write("Indeks FDSS:", row["Indeks_Fuzzy"])


# =========================================================
# 8. PORTAL PENDAFTAR
# =========================================================

elif portal == "Pendaftar":
    st.header("📝 Portal Pendaftar")
    st.write(
        "Pendaftar dapat melakukan registrasi dan memperbarui "
        "informasi ekonomi maupun kondisi tempat tinggal."
    )

    tab1, tab2 = st.tabs([
        "Registrasi Pendaftar",
        "Pembaruan Profil dan Dokumen"
    ])

    with tab1:
        st.subheader("Formulir Pendaftaran")

        with st.form("form_registrasi"):
            no_daftar = st.text_input("Nomor Pendaftaran")
            nik = st.text_input("NIK")
            nama = st.text_input("Nama Siswa")
            sekolah = st.text_input("Asal Sekolah")
            prodi = st.text_input("Pilihan Program Studi")

            daftar = st.form_submit_button("Simpan Pendaftaran")

        if daftar:
            if not no_daftar.strip() or not nama.strip():
                st.error("Nomor pendaftaran dan nama wajib diisi.")
            else:
                conn = koneksi_db()
                try:
                    conn.execute("""
                        INSERT INTO data_kandidat (
                            No_Pendaftaran, NIK, Nama_Siswa,
                            Asal_Sekolah, Pilihan_Prodi_1,
                            Waktu_Pendaftaran
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        no_daftar.strip(), nik.strip(), nama.strip(),
                        sekolah.strip(), prodi.strip(), waktu_sekarang()
                    ))
                    conn.commit()
                    simpan_audit(
                        "Registrasi Pendaftar",
                        no_daftar,
                        "Pendaftar melakukan registrasi mandiri."
                    )
                    st.success("Registrasi berhasil disimpan.")
                except sqlite3.IntegrityError:
                    st.error("Nomor pendaftaran sudah terdaftar.")
                finally:
                    conn.close()

    with tab2:
        st.subheader("Pembaruan Profil Sosial Ekonomi")

        nomor_profil = st.text_input(
            "Nomor Pendaftaran untuk pembaruan profil"
        )

        if nomor_profil:
            conn = koneksi_db()
            data_profil = pd.read_sql_query(
                "SELECT * FROM data_kandidat WHERE No_Pendaftaran = ?",
                conn,
                params=(nomor_profil.strip(),)
            )
            conn.close()

            if data_profil.empty:
                st.warning("Nomor pendaftaran belum terdaftar.")
            else:
                profil_lama = data_profil.iloc[0]

                with st.form("form_update_profil"):
                    aktif_dtsen = st.selectbox(
                        "Aktif DTSEN",
                        ["Ya", "Tidak", "Tidak Diketahui"]
                    )
                    desil = st.selectbox(
                        "Desil DTSEN",
                        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
                    )
                    no_kip = st.text_input("Nomor KIP")
                    no_kks = st.text_input("Nomor KKS")
                    pekerjaan_ayah = st.text_input("Pekerjaan Ayah")
                    pekerjaan_ibu = st.text_input("Pekerjaan Ibu")
                    penghasilan_ayah = st.text_input("Penghasilan Ayah")
                    penghasilan_ibu = st.text_input("Penghasilan Ibu")
                    rumah = st.selectbox(
                        "Kepemilikan Rumah",
                        ["Milik Sendiri", "Kontrak", "Menumpang", "Lainnya"]
                    )
                    listrik = st.text_input("Sumber Listrik")
                    luas_tanah = st.text_input("Luas Tanah")
                    luas_bangunan = st.text_input("Luas Bangunan")
                    air = st.text_input("Sumber Air")
                    mck = st.text_input("Kondisi MCK")
                    tanggungan = st.number_input(
                        "Jumlah Tanggungan",
                        min_value=0,
                        max_value=20,
                        value=1
                    )
                    prestasi = st.text_input("Prestasi Siswa")
                    jarak = st.number_input(
                        "Jarak Pusat Kota (KM)",
                        min_value=1.0,
                        max_value=60.0,
                        value=10.0
                    )

                    simpan_profil_button = st.form_submit_button(
                        "Simpan Pembaruan Profil"
                    )

                if simpan_profil_button:
                    conn = koneksi_db()
                    conn.execute("""
                        UPDATE data_kandidat SET
                            Aktif_DTSEN=?, Desil_DTSEN=?,
                            No_KIP=?, No_KKS=?,
                            Pekerjaan_Ayah=?, Pekerjaan_Ibu=?,
                            Penghasilan_Ayah=?, Penghasilan_Ibu=?,
                            Kepemilikan_Rumah=?, Sumber_Listrik=?,
                            Luas_Tanah=?, Luas_Bangunan=?,
                            Sumber_Air=?, MCK=?, Jumlah_Tanggungan=?,
                            Prestasi_Siswa=?, Jarak_Pusat_Kota_KM=?
                        WHERE No_Pendaftaran=?
                    """, (
                        aktif_dtsen, desil, no_kip, no_kks,
                        pekerjaan_ayah, pekerjaan_ibu,
                        penghasilan_ayah, penghasilan_ibu,
                        rumah, listrik, luas_tanah, luas_bangunan,
                        air, mck, tanggungan, prestasi, jarak,
                        nomor_profil.strip()
                    ))
                    conn.commit()
                    conn.close()

                    simpan_audit(
                        "Pembaruan Profil",
                        nomor_profil,
                        "Pendaftar memperbarui data sosial ekonomi."
                    )

                    st.success("Profil berhasil diperbarui.")

                st.divider()
                st.subheader("Unggah Dokumen Pendukung")

                dokumen = st.file_uploader(
                    "Unggah dokumen PDF, JPG, atau PNG",
                    type=["pdf", "jpg", "jpeg", "png"]
                )

                if dokumen is not None:
                    if st.button("Simpan Dokumen"):
                        nama_aman = (
                            nomor_profil.strip().replace("/", "_")
                            + "_"
                            + dokumen.name.replace(" ", "_")
                        )
                        lokasi = os.path.join(FOLDER_DOKUMEN, nama_aman)

                        with open(lokasi, "wb") as file:
                            file.write(dokumen.getbuffer())

                        simpan_audit(
                            "Unggah Dokumen",
                            nomor_profil,
                            f"Dokumen disimpan: {nama_aman}"
                        )
                        st.success("Dokumen berhasil diunggah.")

                st.divider()
                st.subheader("Hasil Evaluasi Terbaru")

                if st.button("Periksa Hasil Evaluasi"):
                    data_terbaru = gabungkan_profil_database(df_mentah)
                    hasil_terbaru = evaluasi_aman(data_terbaru)

                    if not hasil_terbaru.empty:
                        hasil_pribadi = hasil_terbaru[
                            hasil_terbaru["No_Pendaftaran"].astype(str)
                            == nomor_profil.strip()
                        ]

                        if hasil_pribadi.empty:
                            st.warning(
                                "Data pendaftar belum masuk ke data evaluasi utama."
                            )
                        else:
                            st.dataframe(
                                hasil_pribadi,
                                use_container_width=True,
                                hide_index=True
                            )


# =========================================================
# 9. PORTAL OPERATOR
# =========================================================

elif portal == "Operator":
    st.header("🧑‍💼 Portal Operator")
    st.write(
        "Operator bertugas memeriksa dokumen, memantau hasil evaluasi, "
        "melakukan simulasi What-If, dan menyusun nominasi."
    )

    tab1, tab2, tab3 = st.tabs([
        "Verifikasi Dokumen",
        "What-If Analysis",
        "Nominasi dan Ekspor"
    ])

    with tab1:
        st.subheader("Verifikasi Data Pendaftar")

        data_db = baca_data_kandidat()

        if data_db.empty:
            st.info("Belum ada data pendaftar yang tersimpan di database.")
        else:
            pilihan_nomor = st.selectbox(
                "Pilih Nomor Pendaftaran",
                data_db["No_Pendaftaran"].astype(str).tolist()
            )

            detail = data_db[
                data_db["No_Pendaftaran"].astype(str) == pilihan_nomor
            ].iloc[0]

            st.write("Nama:", detail["Nama_Siswa"])
            st.write("Asal Sekolah:", detail["Asal_Sekolah"])
            st.write("Status Verifikasi:", detail["Status_Verifikasi"])

            with st.form("form_verifikasi"):
                status_verifikasi = st.selectbox(
                    "Hasil Verifikasi",
                    ["TERVERIFIKASI", "PERLU PERBAIKAN", "TIDAK VALID"]
                )
                catatan = st.text_area("Catatan Operator")
                petugas = st.text_input("Nama Petugas")
                simpan_verifikasi = st.form_submit_button(
                    "Simpan Hasil Verifikasi"
                )

            if simpan_verifikasi:
                conn = koneksi_db()
                conn.execute("""
                    UPDATE data_kandidat SET
                        Status_Verifikasi=?,
                        Catatan_Verifikasi=?,
                        Petugas_Verifikasi=?,
                        Waktu_Verifikasi=?
                    WHERE No_Pendaftaran=?
                """, (
                    status_verifikasi,
                    catatan,
                    petugas,
                    waktu_sekarang(),
                    pilihan_nomor
                ))
                conn.commit()
                conn.close()

                simpan_audit(
                    "Verifikasi Dokumen",
                    petugas or "Operator",
                    f"{pilihan_nomor}: {status_verifikasi}. {catatan}"
                )
                st.success("Hasil verifikasi berhasil disimpan.")

        st.subheader("Riwayat Verifikasi")
        data_db = baca_data_kandidat()

        if not data_db.empty:
            kolom_verifikasi = [
                c for c in [
                    "No_Pendaftaran", "Nama_Siswa",
                    "Status_Verifikasi", "Catatan_Verifikasi",
                    "Petugas_Verifikasi", "Waktu_Verifikasi"
                ] if c in data_db.columns
            ]
            st.dataframe(
                data_db[kolom_verifikasi],
                use_container_width=True,
                hide_index=True
            )

    with tab2:
        st.subheader("Simulasi What-If Analysis")
        st.write(
            "Simulasi ini membantu operator memahami perubahan "
            "hasil apabila bobot atau kondisi kriteria diubah."
        )

        faktor_ekonomi = st.slider(
            "Pengaruh Kriteria Ekonomi",
            min_value=0.5,
            max_value=2.0,
            value=1.0,
            step=0.1
        )

        faktor_jarak = st.slider(
            "Pengaruh Kriteria Jarak",
            min_value=0.5,
            max_value=2.0,
            value=1.0,
            step=0.1
        )

        if st.button("Jalankan Simulasi What-If"):
            st.info(
                f"Faktor ekonomi: {faktor_ekonomi:.1f} | "
                f"Faktor jarak: {faktor_jarak:.1f}"
            )

            st.write(
                "Gunakan analisis sensitivitas Admin untuk membandingkan "
                "peringkat baseline, perubahan ekonomi, dan perubahan jarak."
            )

            simpan_audit(
                "What-If Analysis",
                "Operator",
                f"Ekonomi={faktor_ekonomi}; Jarak={faktor_jarak}"
            )

    with tab3:
        st.subheader("Penyusunan Nominasi Calon Penerima")

        if hasil_fdss.empty:
            st.warning("Hasil evaluasi belum tersedia.")
        else:
            data_nominasi = hasil_fdss.copy()

            if "Flag_Gugur" in data_nominasi.columns:
                data_nominasi = data_nominasi[
                    ~data_nominasi["Flag_Gugur"].astype(bool)
                ]

            if "Peringkat" in data_nominasi.columns:
                data_nominasi = data_nominasi.sort_values("Peringkat")

            jumlah_nominasi = st.number_input(
                "Jumlah calon yang akan dinominasikan",
                min_value=1,
                max_value=max(1, len(data_nominasi)),
                value=min(10, max(1, len(data_nominasi)))
            )

            nominasi = data_nominasi.head(int(jumlah_nominasi))

            kolom_nominasi = [
                c for c in [
                    "No_Pendaftaran", "Nama Siswa", "Nama_Siswa",
                    "Indeks_Fuzzy", "Kategori_Fuzzy", "Peringkat"
                ] if c in nominasi.columns
            ]

            st.dataframe(
                nominasi[kolom_nominasi],
                use_container_width=True,
                hide_index=True
            )

            if st.button("Simpan Nominasi ke Database"):
                conn = koneksi_db()

                for _, row in nominasi.iterrows():
                    nama_siswa = row.get(
                        "Nama Siswa",
                        row.get("Nama_Siswa", "")
                    )

                    conn.execute("""
                        INSERT OR REPLACE INTO calon_penerima (
                            No_Pendaftaran, Nama_Siswa,
                            Indeks_Fuzzy, Kategori_Fuzzy,
                            Peringkat, waktu_penetapan
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        str(row["No_Pendaftaran"]),
                        str(nama_siswa),
                        row.get("Indeks_Fuzzy"),
                        str(row.get("Kategori_Fuzzy", "")),
                        row.get("Peringkat"),
                        waktu_sekarang()
                    ))

                conn.commit()
                conn.close()

                simpan_audit(
                    "Penyimpanan Nominasi",
                    "Operator",
                    f"{len(nominasi)} kandidat disimpan."
                )
                st.success("Nominasi berhasil disimpan.")

            csv_nominasi = nominasi[kolom_nominasi].to_csv(index=False).encode("utf-8")
            st.download_button(
                "Unduh Nominasi CSV",
                data=csv_nominasi,
                file_name="calon_penerima_kip.csv",
                mime="text/csv"
            )


# =========================================================
# 10. PORTAL ADMIN
# =========================================================

elif portal == "Admin":
    st.header("⚙️ Portal Administrator")
    st.write(
        "Admin mengelola aturan FDSS, melakukan evaluasi ulang, "
        "memantau audit, mengelola backup, dan menerbitkan penetapan."
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Batch Re-Evaluation",
        "Editor Aturan",
        "Analisis Sensitivitas",
        "Audit dan Backup",
        "Penetapan SK"
    ])

    # -----------------------------------------------------
    # BATCH RE-EVALUATION
    # -----------------------------------------------------

    with tab1:
        st.subheader("Batch Re-Evaluation")

        st.write(
            "Proses ini menghitung ulang seluruh data pendaftar "
            "menggunakan aturan FDSS terbaru."
        )

        st.metric("Jumlah Data Pendaftar", len(data_evaluasi))

        if st.button("Jalankan Batch Re-Evaluation"):
            with st.spinner("Sedang melakukan evaluasi ulang..."):
                data_baru = gabungkan_profil_database(df_mentah)
                hasil_baru = evaluasi_aman(data_baru)

                if not hasil_baru.empty:
                    hasil_baru.to_csv(FILE_HASIL, index=False)
                    simpan_riwayat_evaluasi(
                        hasil_baru,
                        "Admin Batch Re-Evaluation"
                    )

                    simpan_audit(
                        "Batch Re-Evaluation",
                        "Admin",
                        f"Evaluasi ulang {len(hasil_baru)} data."
                    )

                    st.success("Batch Re-Evaluation berhasil.")
                    st.dataframe(
                        hasil_baru,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.download_button(
                        "Unduh Hasil Evaluasi",
                        data=hasil_baru.to_csv(index=False).encode("utf-8"),
                        file_name="hasil_evaluasi_fdss.csv",
                        mime="text/csv"
                    )

    # -----------------------------------------------------
    # EDITOR ATURAN
    # -----------------------------------------------------

    with tab2:
        st.subheader("Editor Aturan dan Bobot FDSS")

        st.warning(
            "Perubahan aturan akan memengaruhi hasil evaluasi berikutnya. "
            "Backup konfigurasi dibuat sebelum perubahan disimpan."
        )

        bobot_umum = rules_config.get("bobot_prioritas_umum", {})
        bobot_khusus = rules_config.get("bobot_khusus", {})
        bobot_desil = bobot_khusus.get("desil", {})

        st.markdown("**Bobot Prioritas Umum**")

        bobot_baru = {}

        for prioritas in ["P1", "P2", "P3", "P4", "P5", "P6"]:
            nilai_awal = int(bobot_umum.get(prioritas, 0))
            bobot_baru[prioritas] = st.number_input(
                f"Bobot {prioritas}",
                min_value=0,
                max_value=1000,
                value=nilai_awal,
                step=1,
                key=f"bobot_{prioritas}"
            )

        st.markdown("**Bobot Khusus Administrasi**")

        aktif_dtsen_baru = st.number_input(
            "Bobot Aktif DTSEN",
            min_value=0,
            max_value=1000,
            value=int(bobot_khusus.get("aktif_dtsen", 100))
        )

        kip_baru = st.number_input(
            "Bobot Nomor KIP",
            min_value=0,
            max_value=1000,
            value=int(bobot_khusus.get("no_kip", 100))
        )

        kks_baru = st.number_input(
            "Bobot Nomor KKS",
            min_value=0,
            max_value=1000,
            value=int(bobot_khusus.get("no_kks", 100))
        )

        st.markdown("**Bobot Desil DTSEN**")

        desil_baru = {}
        for desil_nomor in ["1", "2", "3", "4"]:
            desil_baru[desil_nomor] = st.number_input(
                f"Bobot Desil {desil_nomor}",
                min_value=0,
                max_value=1000,
                value=int(bobot_desil.get(desil_nomor, 0)),
                key=f"desil_{desil_nomor}"
            )

        st.markdown("**Ambang Kategori Fuzzy**")

        fuzzy_lama = rules_config.get("fuzzy_membership", {})

        sangat_layak = st.number_input(
            "Ambang Sangat Layak",
            min_value=0.0,
            max_value=1.0,
            value=float(fuzzy_lama.get("sangat_layak_min", 0.75)),
            step=0.01
        )

        layak = st.number_input(
            "Ambang Layak",
            min_value=0.0,
            max_value=1.0,
            value=float(fuzzy_lama.get("layak_min", 0.55)),
            step=0.01
        )

        dipertimbangkan = st.number_input(
            "Ambang Dipertimbangkan",
            min_value=0.0,
            max_value=1.0,
            value=float(fuzzy_lama.get("dipertimbangkan_min", 0.40)),
            step=0.01
        )

        if st.button("Simpan Perubahan Aturan"):
            if not (
                sangat_layak >= layak >= dipertimbangkan
            ):
                st.error(
                    "Urutan ambang harus Sangat Layak ≥ Layak ≥ Dipertimbangkan."
                )
            else:
                backup_file_config()

                rules_config["bobot_prioritas_umum"] = bobot_baru
                rules_config["bobot_khusus"]["aktif_dtsen"] = aktif_dtsen_baru
                rules_config["bobot_khusus"]["no_kip"] = kip_baru
                rules_config["bobot_khusus"]["no_kks"] = kks_baru
                rules_config["bobot_khusus"]["desil"] = desil_baru

                rules_config["fuzzy_membership"] = {
                    "sangat_layak_min": sangat_layak,
                    "layak_min": layak,
                    "dipertimbangkan_min": dipertimbangkan
                }

                rules_config["last_updated"] = waktu_sekarang()

                with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                    json.dump(
                        rules_config,
                        f,
                        indent=4,
                        ensure_ascii=False
                    )

                simpan_audit(
                    "Perubahan Aturan FDSS",
                    "Admin",
                    "Admin memperbarui bobot dan ambang fuzzy."
                )

                st.success(
                    "Aturan berhasil disimpan. "
                    "Jalankan Batch Re-Evaluation untuk menerapkan aturan."
                )

        st.divider()
        st.markdown("**Konfigurasi Kriteria Jarak**")
        st.json(rules_config.get("kriteria_15_jarak_km", {}))

    # -----------------------------------------------------
    # ANALISIS SENSITIVITAS DAN SAW
    # -----------------------------------------------------

    with tab3:
        st.subheader("Analisis Sensitivitas FDSS")

        if hasil_fdss.empty:
            st.warning("Hasil evaluasi belum tersedia.")
        else:
            try:
                baseline, skenario_ekonomi, skenario_jarak = (
                    analisis_sensitivitas(data_evaluasi, rules_config)
                )

                ringkasan = ringkasan_sensitivitas(
                    baseline,
                    skenario_ekonomi,
                    skenario_jarak
                )

                st.markdown("**Perbandingan Tiga Skenario**")
                st.dataframe(
                    ringkasan,
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**Top 10 Baseline**")
                st.dataframe(
                    baseline.sort_values("Peringkat").head(10),
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**Top 10 Ekonomi +50% dan Kartu -30%**")
                st.dataframe(
                    skenario_ekonomi.sort_values("Peringkat").head(10),
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**Top 10 Jarak +100%**")
                st.dataframe(
                    skenario_jarak.sort_values("Peringkat").head(10),
                    use_container_width=True,
                    hide_index=True
                )

                # Grafik pergeseran peringkat.
                kolom_id = "No_Pendaftaran"

                rank_baseline = baseline[
                    [kolom_id, "Peringkat"]
                ].rename(columns={"Peringkat": "Baseline"})

                rank_ekonomi = skenario_ekonomi[
                    [kolom_id, "Peringkat"]
                ].rename(columns={"Peringkat": "Ekonomi"})

                rank_jarak = skenario_jarak[
                    [kolom_id, "Peringkat"]
                ].rename(columns={"Peringkat": "Jarak"})

                pergeseran = rank_baseline.merge(
                    rank_ekonomi, on=kolom_id, how="inner"
                ).merge(
                    rank_jarak, on=kolom_id, how="inner"
                )

                pergeseran["Perubahan_Ekonomi"] = (
                    pergeseran["Ekonomi"] - pergeseran["Baseline"]
                )
                pergeseran["Perubahan_Jarak"] = (
                    pergeseran["Jarak"] - pergeseran["Baseline"]
                )

                st.markdown("**Visualisasi Pergeseran Peringkat**")

                fig, ax = plt.subplots(figsize=(10, 5))
                ax.plot(
                    pergeseran["Baseline"],
                    pergeseran["Perubahan_Ekonomi"],
                    "o",
                    label="Skenario Ekonomi"
                )
                ax.plot(
                    pergeseran["Baseline"],
                    pergeseran["Perubahan_Jarak"],
                    "o",
                    label="Skenario Jarak"
                )
                ax.axhline(0, linestyle="--")
                ax.set_xlabel("Peringkat Baseline")
                ax.set_ylabel("Perubahan Peringkat")
                ax.set_title("Pergeseran Peringkat Antar Skenario")
                ax.legend()
                st.pyplot(fig)
                plt.close(fig)

                st.divider()
                st.subheader("Perbandingan FDSS dan SAW")

                try:
                    hasil_saw = evaluasi_saw(data_evaluasi, rules_config)
                except TypeError:
                    hasil_saw = evaluasi_saw(data_evaluasi)

                if not hasil_saw.empty:
                    kolom_saw = [
                        c for c in [
                            "No_Pendaftaran", "Peringkat",
                            "Indeks_Fuzzy", "Skor_Pakar",
                            "Skor_SAW", "Kategori_Fuzzy"
                        ] if c in hasil_saw.columns
                    ]

                    st.markdown("**Top 10 SAW**")
                    st.dataframe(
                        hasil_saw.sort_values("Peringkat").head(10)[kolom_saw],
                        use_container_width=True,
                        hide_index=True
                    )

                    # Membandingkan peringkat berdasarkan nomor pendaftaran.
                    perbandingan = baseline[
                        ["No_Pendaftaran", "Peringkat"]
                    ].rename(columns={"Peringkat": "Rank_FDSS"})

                    perbandingan = perbandingan.merge(
                        hasil_saw[["No_Pendaftaran", "Peringkat"]].rename(
                            columns={"Peringkat": "Rank_SAW"}
                        ),
                        on="No_Pendaftaran",
                        how="inner"
                    )

                    perbandingan["Selisih_Peringkat"] = (
                        perbandingan["Rank_SAW"]
                        - perbandingan["Rank_FDSS"]
                    )

                    st.markdown("**Perbandingan Peringkat FDSS dan SAW**")
                    st.dataframe(
                        perbandingan.sort_values("Rank_FDSS"),
                        use_container_width=True,
                        hide_index=True
                    )

                    # Rank reversal: pasangan kandidat yang urutannya berubah.
                    rank_reversal = []

                    data_banding = perbandingan.dropna(
                        subset=["Rank_FDSS", "Rank_SAW"]
                    ).reset_index(drop=True)

                    for i in range(len(data_banding)):
                        for j in range(i + 1, len(data_banding)):
                            a = data_banding.iloc[i]
                            b = data_banding.iloc[j]

                            urutan_fdss = (
                                a["Rank_FDSS"] < b["Rank_FDSS"]
                            )
                            urutan_saw = (
                                a["Rank_SAW"] < b["Rank_SAW"]
                            )

                            if urutan_fdss != urutan_saw:
                                rank_reversal.append({
                                    "Kandidat_A": a["No_Pendaftaran"],
                                    "Kandidat_B": b["No_Pendaftaran"],
                                    "Rank_FDSS_A": a["Rank_FDSS"],
                                    "Rank_FDSS_B": b["Rank_FDSS"],
                                    "Rank_SAW_A": a["Rank_SAW"],
                                    "Rank_SAW_B": b["Rank_SAW"]
                                })

                    st.markdown("**Analisis Rank Reversal**")

                    if rank_reversal:
                        reversal_df = pd.DataFrame(rank_reversal)
                        st.write(
                            f"Ditemukan {len(reversal_df)} pasangan "
                            "kandidat yang mengalami perubahan urutan."
                        )
                        st.dataframe(
                            reversal_df.head(20),
                            use_container_width=True,
                            hide_index=True
                        )

                        st.info(
                            "Perbedaan urutan dapat terjadi karena SAW "
                            "menggunakan penjumlahan skor berbobot secara "
                            "crisp, sedangkan FDSS memodelkan tingkat "
                            "keanggotaan dan ketidakpastian melalui "
                            "inferensi fuzzy. Karena itu, FDSS dapat "
                            "membedakan kondisi sosial ekonomi yang "
                            "berada pada batas antar kategori."
                        )
                    else:
                        st.info(
                            "Tidak ditemukan pasangan rank reversal "
                            "pada hasil perbandingan saat ini. "
                            "Jangan menyimpulkan adanya dua rank reversal "
                            "jika hasil aktual tidak menunjukkannya."
                        )

                else:
                    st.warning("Hasil evaluasi SAW kosong.")

            except Exception as e:
                st.error(f"Analisis sensitivitas gagal: {e}")

        st.divider()
        st.subheader("Executive Summary untuk Pimpinan")

        if not hasil_fdss.empty:
            total_data = len(hasil_fdss)

            if "Kategori_Fuzzy" in hasil_fdss.columns:
                distribusi = hasil_fdss["Kategori_Fuzzy"].value_counts()
            else:
                distribusi = pd.Series(dtype=int)

            if "Flag_Gugur" in hasil_fdss.columns:
                jumlah_valid = int(
                    (~hasil_fdss["Flag_Gugur"].astype(bool)).sum()
                )
            else:
                jumlah_valid = total_data

            jumlah_dipertimbangkan = int(
                distribusi.get("DIPERTIMBANGKAN", 0)
            )

            jumlah_sangat_layak = int(
                distribusi.get("SANGAT LAYAK", 0)
            )

            jumlah_layak = int(distribusi.get("LAYAK", 0))

            st.markdown(
                f"""
**Kepada Yth. Rektor dan Wakil Rektor Bidang Kemahasiswaan
Universitas Lembah Dempo**

Berdasarkan hasil evaluasi terhadap **{total_data} pendaftar**, sistem
Fuzzy Decision Support System (FDSS) menghasilkan **{jumlah_valid} kandidat
yang memenuhi pemeriksaan administrasi**. Evaluasi menggunakan pendekatan
fuzzy untuk mempertimbangkan ketidakpastian pada kondisi sosial ekonomi,
sehingga penilaian tidak hanya bergantung pada batas angka yang kaku.

Distribusi hasil menunjukkan terdapat **{jumlah_sangat_layak} kandidat
SANGAT LAYAK**, **{jumlah_layak} kandidat LAYAK**, dan
**{jumlah_dipertimbangkan} kandidat DIPERTIMBANGKAN**. Distribusi tersebut
dapat dijadikan dasar awal dalam menentukan kuota penerima. Penetapan kuota
akhir tetap perlu disesuaikan dengan jumlah kuota resmi dan kebijakan
institusi.

Kandidat dengan kategori **DIPERTIMBANGKAN** direkomendasikan untuk
mendapatkan verifikasi lapangan, khususnya terkait kondisi tempat tinggal,
penghasilan keluarga, dan kesesuaian dokumen. Langkah ini diperlukan agar
keputusan tidak hanya bergantung pada data administratif.

Dengan demikian, FDSS direkomendasikan sebagai alat bantu pengambilan
keputusan yang transparan dan terukur. Keputusan akhir penerima KIP Kuliah
tetap berada pada pihak universitas setelah mempertimbangkan hasil sistem,
verifikasi dokumen, dan ketentuan program yang berlaku.
                """
            )


    # -----------------------------------------------------
    # AUDIT DAN BACKUP
    # -----------------------------------------------------

    with tab4:
        st.subheader("Audit Trail")

        conn = koneksi_db()
        audit = pd.read_sql_query(
            "SELECT * FROM audit_trail ORDER BY id DESC",
            conn
        )
        conn.close()

        if audit.empty:
            st.info("Belum terdapat aktivitas yang tercatat.")
        else:
            st.dataframe(
                audit,
                use_container_width=True,
                hide_index=True
            )

        st.divider()
        st.subheader("Backup Sistem")

        st.write(
            "Backup database dan konfigurasi disimpan pada folder "
            "`05_SISTEM_UPDATE_AMAN`."
        )

        if st.button("Buat Backup Database"):
            hasil_backup = backup_database()

            if hasil_backup:
                simpan_audit(
                    "Backup Database",
                    "Admin",
                    os.path.basename(hasil_backup)
                )
                st.success(
                    f"Backup database berhasil dibuat: "
                    f"{os.path.basename(hasil_backup)}"
                )
            else:
                st.warning("Database belum tersedia untuk di-backup.")

        if st.button("Buat Backup Konfigurasi"):
            hasil_backup = backup_file_config()

            if hasil_backup:
                simpan_audit(
                    "Backup Konfigurasi",
                    "Admin",
                    os.path.basename(hasil_backup)
                )
                st.success(
                    f"Backup konfigurasi berhasil dibuat: "
                    f"{os.path.basename(hasil_backup)}"
                )
            else:
                st.warning("File konfigurasi tidak ditemukan.")

        st.markdown("**Daftar File Backup**")

        daftar_backup = []

        for root, _, files in os.walk(FOLDER_BACKUP):
            for nama_file in files:
                lokasi = os.path.join(root, nama_file)
                daftar_backup.append({
                    "Nama File": nama_file,
                    "Lokasi": os.path.relpath(lokasi, BASE_DIR),
                    "Ukuran (KB)": round(os.path.getsize(lokasi) / 1024, 2)
                })

        if daftar_backup:
            st.dataframe(
                pd.DataFrame(daftar_backup),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("Belum ada file backup.")

    # -----------------------------------------------------
    # PENETAPAN SK
    # -----------------------------------------------------

    with tab5:
        st.subheader("Penetapan Akhir Penerima")

        conn = koneksi_db()
        calon = pd.read_sql_query(
            "SELECT * FROM calon_penerima ORDER BY Peringkat ASC",
            conn
        )
        conn.close()

        if calon.empty:
            st.info(
                "Belum ada nominasi. Operator harus menyimpan nominasi terlebih dahulu."
            )
        else:
            st.dataframe(
                calon,
                use_container_width=True,
                hide_index=True
            )

            with st.form("form_sk"):
                nomor_sk = st.text_input("Nomor SK")
                tanggal_sk = st.date_input("Tanggal SK")
                nomor_dipilih = st.multiselect(
                    "Pilih Nomor Pendaftaran yang ditetapkan",
                    calon["No_Pendaftaran"].astype(str).tolist()
                )

                terbitkan_sk = st.form_submit_button(
                    "Terbitkan Penetapan"
                )

            if terbitkan_sk:
                if not nomor_sk.strip() or not nomor_dipilih:
                    st.error(
                        "Nomor SK dan minimal satu kandidat wajib dipilih."
                    )
                else:
                    data_final = calon[
                        calon["No_Pendaftaran"].astype(str).isin(
                            nomor_dipilih
                        )
                    ]

                    conn = koneksi_db()

                    for _, row in data_final.iterrows():
                        conn.execute("""
                            INSERT OR REPLACE INTO penetapan_final (
                                No_Pendaftaran, Nama_Siswa,
                                Indeks_Fuzzy, Kategori_Fuzzy,
                                Peringkat, Nomor_SK,
                                Tanggal_SK, waktu_penetapan
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            row["No_Pendaftaran"],
                            row["Nama_Siswa"],
                            row["Indeks_Fuzzy"],
                            row["Kategori_Fuzzy"],
                            row["Peringkat"],
                            nomor_sk.strip(),
                            str(tanggal_sk),
                            waktu_sekarang()
                        ))

                    conn.commit()
                    conn.close()

                    simpan_audit(
                        "Penerbitan SK",
                        "Admin",
                        f"SK {nomor_sk}; {len(data_final)} penerima."
                    )

                    st.success(
                        "Penetapan akhir berhasil disimpan ke database."
                    )

            st.divider()
            st.subheader("Daftar Penetapan Final")

            conn = koneksi_db()
            final = pd.read_sql_query(
                "SELECT * FROM penetapan_final ORDER BY Peringkat ASC",
                conn
            )
            conn.close()

            if not final.empty:
                st.dataframe(
                    final,
                    use_container_width=True,
                    hide_index=True
                )


# =========================================================
# 11. INFORMASI SISTEM
# =========================================================

st.sidebar.divider()
st.sidebar.caption("Informasi Sistem")
st.sidebar.caption(f"Versi aturan: {rules_config.get('version', '-')}")
st.sidebar.caption(f"Terakhir diperbarui: {rules_config.get('last_updated', '-')}")
