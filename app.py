from fdss_engine import (
    evaluasi_dataframe,
    analisis_sensitivitas,
    ringkasan_sensitivitas,
    evaluasi_saw,
    kategori_fuzzy
)
import streamlit as st
import pandas as pd
import os
import json
import sqlite3
from datetime import datetime
import matplotlib.pyplot as plt

st.set_page_config(
    page_title="FDSS KIP Kuliah",
    page_icon="🎓",
    layout="wide"
)

folder = os.path.dirname(__file__)

config_path = os.path.join(folder, "rules_config.json")
with open(config_path, "r", encoding="utf-8") as f:
    rules_config = json.load(f)
    
# ===== TEMA BIRU LANGIT =====
st.markdown("""
<style>
.stApp {
    background-color: #F2F9FF;
}

/* SIDEBAR: BIRU LANGIT LEBIH MENYALA */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #38BDF8 0%, #0284C7 55%, #075985 100%);
}

/* TEKS SIDEBAR */
[data-testid="stSidebar"] * {
    color: #FFFFFF !important;
}

/* MENU UTAMA */
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #FFFFFF !important;
    font-weight: 800;
}

/* PILIHAN MENU RADIO */
[data-testid="stSidebar"] [role="radiogroup"] label {
    background-color: rgba(255,255,255,0.13);
    border: 1px solid rgba(255,255,255,0.25);
    border-radius: 10px;
    padding: 9px 12px;
    margin-bottom: 7px;
    transition: 0.2s ease;
}

/* EFEK HOVER */
[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background-color: #0EA5E9;
    border-color: #FFFFFF;
}

/* HALAMAN UTAMA */
h1, h2, h3 {
    color: #145A8D;
}
p {
    color: #35566F;
}

/* KARTU METRIK */
div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #C5E8FA;
    padding: 18px;
    border-radius: 14px;
    box-shadow: 0 3px 10px #B8DDF0;
}

/* TOMBOL */
.stButton button {
    background-color: #39A9E8;
    color: white;
    border-radius: 10px;
    border: none;
}
.stButton button:hover {
    background-color: #1687C7;
    color: white;
}
</style>
""", unsafe_allow_html=True)



# ===== MEMUAT DATA =====
folder = os.path.dirname(__file__)

file_data = os.path.join(folder, "hasil_demo_streamlit.csv")
df = pd.read_csv(file_data)
df.columns = df.columns.str.strip()

file_mentah = os.path.join(folder, "Data_Pendaftar_KIP_Bersih.xlsx")
df_mentah = pd.read_excel(file_mentah)
df_mentah.columns = df_mentah.columns.str.strip()


# ===== PROFILING DAN CLEANING DATA =====
def cleaning_data(data):
    data = data.copy()
    data.columns = data.columns.str.strip()

    kolom_kategori = [
        "Aktif DTSEN",
        "Desil DTSEN",
        "Pekerjaan Ayah",
        "Pekerjaan Ibu",
        "Kepemilikan Rumah",
        "Sumber Listrik",
        "Sumber Air",
        "MCK",
        "Prestasi Siswa"
    ]

    for kolom in data.select_dtypes(include=["object"]).columns:
        data[kolom] = (
            data[kolom]
            .fillna("Tidak Diketahui")
            .astype(str)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )
        data[kolom] = data[kolom].replace(
            "", "Tidak Diketahui"
        )

    for kolom in kolom_kategori:
        if kolom in data.columns:
            data[kolom] = data[kolom].str.lower()

    return data


# Hitung nilai kosong sebelum cleaning
jumlah_nan_awal = int(df_mentah.isna().sum().sum())

# Jalankan cleaning
df_mentah = cleaning_data(df_mentah)

# Hitung nilai kosong setelah cleaning
jumlah_nan_akhir = int(df_mentah.isna().sum().sum())

# Tampilkan hasil profiling
st.write("### Profiling Data")
col1, col2 = st.columns(2)

with col1:
    st.metric("Data Kosong Sebelum Cleaning", jumlah_nan_awal)

with col2:
    st.metric("Data Kosong Setelah Cleaning", jumlah_nan_akhir)


# ===== MENAMBAHKAN KRITERIA JARAK =====
if "Jarak Pusat Kota (KM)" not in df_mentah.columns:
    df_mentah["Jarak Pusat Kota (KM)"] = (
        pd.Series(range(len(df_mentah))) % 60
    ) + 1
    
# ===== ANALISIS SENSITIVITAS =====
hasil_baseline, hasil_ekonomi, hasil_jarak = analisis_sensitivitas(
    df_mentah, rules_config
)

perbandingan_sensitivitas, ringkasan_spearman = ringkasan_sensitivitas(
    hasil_baseline, hasil_ekonomi, hasil_jarak
)
# ===== PERBANDINGAN FDSS DAN SAW =====
hasil_saw = evaluasi_saw(hasil_baseline)
# ===== DATABASE SQLITE =====
db_path = os.path.join(folder, "database_fdss.db")

def simpan_audit(aktivitas, pengguna, keterangan):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO audit_trail (waktu, aktivitas, pengguna, keterangan)
        VALUES (?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        aktivitas,
        pengguna,
        keterangan
    ))
    conn.commit()
    conn.close()
    
def siapkan_database():
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS data_kandidat (
            No_Pendaftaran TEXT PRIMARY KEY,
            NIK TEXT,
            Nama_Siswa TEXT,
            Asal_Sekolah TEXT,
            Pilihan_Prodi TEXT,
            Status_Administrasi TEXT,
            Flag_Gugur INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_trail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TEXT,
            aktivitas TEXT,
            pengguna TEXT,
            keterangan TEXT
        )
    """)
        # Menambahkan kolom profil ekonomi dan tempat tinggal
    kolom_profil = {
        "Aktif_DTSEN": "TEXT",
        "Desil_DTSEN": "TEXT",
        "No_KIP": "TEXT",
        "No_KKS": "TEXT",
        "Pekerjaan_Ayah": "TEXT",
        "Pekerjaan_Ibu": "TEXT",
        "Penghasilan_Ayah": "TEXT",
        "Penghasilan_Ibu": "TEXT",
        "Kepemilikan_Rumah": "TEXT",
        "Sumber_Listrik": "TEXT",
        "Luas_Tanah": "TEXT",
        "Luas_Bangunan": "TEXT",
        "Sumber_Air": "TEXT",
        "MCK": "TEXT",
        "Jumlah_Tanggungan": "TEXT",
        "Prestasi_Siswa": "TEXT",
        "Jarak_Pusat_Kota_KM": "REAL"
    }

    kolom_ada = [
        row[1] for row in cursor.execute(
            "PRAGMA table_info(data_kandidat)"
        ).fetchall()
    ]

    for nama_kolom, tipe in kolom_profil.items():
        if nama_kolom not in kolom_ada:
            cursor.execute(
                f"ALTER TABLE data_kandidat ADD COLUMN {nama_kolom} {tipe}"
            )

    conn.commit()
    conn.close()


siapkan_database()
# ===== BACKUP DATABASE =====
def backup_database():
    folder_backup = os.path.join(folder, "backup")
    os.makedirs(folder_backup, exist_ok=True)

    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_backup = os.path.join(
        folder_backup,
        f"database_backup_{waktu}.db"
    )

    sumber = sqlite3.connect(db_path)
    tujuan = sqlite3.connect(file_backup)

    with tujuan:
        sumber.backup(tujuan)

    tujuan.close()
    sumber.close()

    return file_backup

# ===== HEADER =====

logo_path = os.path.join(folder, "logo_uniled.png")

col_logo, col_judul = st.columns([1, 5])

with col_logo:
    if os.path.exists(logo_path):
        st.image(logo_path, width=130)

with col_judul:
    st.title("Sistem Pendukung Keputusan KIP Kuliah")
    st.markdown("### Universitas Lembah Dempo")
    
# ===== SIDEBAR =====
if os.path.exists(logo_path):
    st.sidebar.image(logo_path, width=150)

st.sidebar.title("MENU UTAMA")
st.sidebar.markdown("### FDSS KIP KULIAH")

portal = st.sidebar.radio(
    "Pilih Portal",
    ["Publik", "Pendaftar", "Operator", "Admin"]
)

st.sidebar.divider()
st.sidebar.caption("Universitas Lembah Dempo")
st.sidebar.caption("UAS Capstone Project")

# ===== WARNA STATUS =====
def warna_status(row):
    if row.get("Status_Administrasi") == "GUGUR ADMINISTRATIF":
        return ["background-color: #FFE1E1; color: #9B2222"] * len(row)
    return ["background-color: #DDF5E8; color: #176B43"] * len(row)

# ===== PORTAL PUBLIK =====
if portal == "Publik":
    st.header("📊 Dashboard Hasil Seleksi")

    total = len(df)
    gugur = int(df["Flag_Gugur"].sum())
    lolos = total - gugur
    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("""
        <div style="background:#38BDF8;padding:20px;border-radius:15px;color:white;text-align:center;">
        <h3 style="color:white;">👥 Total Kandidat</h3>
        <h1 style="color:white;">{}</h1>
        <p style="color:white;">Data Simulasi</p>
        </div>
        """.format(total), unsafe_allow_html=True)

    with c2:
        st.markdown(f"""
        <div style="background:#34D399;padding:20px;border-radius:15px;color:white;text-align:center;">
        <h3 style="color:white;">✅ Lolos Administrasi</h3>
        <h1 style="color:white;">{lolos}</h1>
        <p style="color:white;">Memenuhi Syarat</p>
        </div>
        """, unsafe_allow_html=True)

    with c3:
        st.markdown(f"""
        <div style="background:#F87171;padding:20px;border-radius:15px;color:white;text-align:center;">
        <h3 style="color:white;">❌ Gugur Administratif</h3>
        <h1 style="color:white;">{gugur}</h1>
        <p style="color:white;">Tidak Memenuhi Syarat</p>
        </div>
        """, unsafe_allow_html=True)

    # ===== GRAFIK DISTRIBUSI KELAYAKAN =====
    st.subheader("📊 Distribusi Kategori Kelayakan FDSS")

    if "Kategori_Fuzzy" in df.columns:
        kategori = df["Kategori_Fuzzy"].value_counts()

        warna = {
            "SANGAT LAYAK": "#16A34A",
            "LAYAK": "#38BDF8",
            "DIPERTIMBANGKAN": "#FACC15",
            "KURANG LAYAK": "#F87171"
        }

        fig, ax = plt.subplots(figsize=(9, 4))
        ax.bar(
            kategori.index,
            kategori.values,
            color=[warna.get(x, "#60A5FA") for x in kategori.index]
        )

        ax.set_ylabel("Jumlah Kandidat")
        ax.tick_params(axis="x", rotation=10)

        for i, nilai in enumerate(kategori.values):
            ax.text(i, nilai + 0.2, str(nilai), ha="center")

        fig.patch.set_facecolor("#F2F9FF")
        ax.set_facecolor("#F2F9FF")
        st.pyplot(fig)
        plt.close(fig)
    st.subheader("🏆 Peringkat 10 Besar")

    if "Peringkat" in df.columns:
        top10 = df.dropna(subset=["Peringkat"]).sort_values("Peringkat").head(10)
        kolom = [
            c for c in [
                "Peringkat", "No_Pendaftaran",
                "Indeks_Fuzzy", "Skor_Pakar", "Kategori_Fuzzy"
            ] if c in df.columns
        ]
        st.dataframe(top10[kolom], use_container_width=True, hide_index=True)

    st.caption("Data yang ditampilkan merupakan data simulasi untuk keperluan akademik.")
    st.divider()
    st.subheader("🔎 Cek Status Kelulusan")

    nomor = st.text_input("Masukkan Nomor Pendaftaran")

    if nomor:
        hasil_cari = df[
            df["No_Pendaftaran"].astype(str).str.strip()
            == nomor.strip()
        ]

        if not hasil_cari.empty:
            data = hasil_cari.iloc[0]

            st.success("Data pendaftaran ditemukan.")

            col1, col2 = st.columns(2)

            with col1:
                st.write("**Nomor Pendaftaran:**", data["No_Pendaftaran"])
                st.write("**Status Administrasi:**", data["Status_Administrasi"])

            with col2:
                st.write("**Kategori Kelayakan:**", data["Kategori_Fuzzy"])
                st.write("**Peringkat:**", data["Peringkat"])

        else:
            st.warning("Nomor pendaftaran tidak ditemukan.")

# ===== PORTAL PENDAFTAR =====
elif portal == "Pendaftar":
    st.header("📝 Portal Pendaftar")
    st.write("Formulir pendaftaran mandiri KIP Kuliah.")

    with st.form("form_pendaftaran"):
        nomor = st.text_input("Nomor Pendaftaran")
        nik = st.text_input("NIK")
        nama = st.text_input("Nama Lengkap")
        sekolah = st.text_input("Asal Sekolah")
        prodi = st.text_input("Pilihan Program Studi")

        kirim = st.form_submit_button("Daftar Sekarang")

    if kirim:
        if not all([nomor, nik, nama, sekolah, prodi]):
            st.warning("Semua kolom wajib diisi.")
        else:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            try:
                cursor.execute("""
                    INSERT INTO data_kandidat
                    (No_Pendaftaran, NIK, Nama_Siswa, Asal_Sekolah,
                     Pilihan_Prodi, Status_Administrasi, Flag_Gugur)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    nomor.strip(),
                    nik.strip(),
                    nama.strip(),
                    sekolah.strip(),
                    prodi.strip(),
                    "MENUNGGU VERIFIKASI",
                    0
                ))

                conn.commit()
                simpan_audit(
                    "PENDAFTARAN BARU",
                    nomor.strip(),
                    "Pendaftar mengirim formulir pendaftaran."
                )
                st.success("Pendaftaran berhasil disimpan!")

            except sqlite3.IntegrityError:
                st.error("Nomor pendaftaran sudah terdaftar.")

            finally:
                conn.close()

    st.divider()
    st.subheader("📋 Pembaruan Data Ekonomi dan Tempat Tinggal")

    with st.form("form_update_profil"):
        nomor_update = st.text_input("Nomor Pendaftaran untuk Pembaruan")

        col1, col2 = st.columns(2)

        with col1:
            aktif_dtsen = st.selectbox("Aktif DTSEN", ["Ya", "Tidak"])
            desil = st.selectbox("Desil DTSEN", ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"])
            no_kip = st.text_input("Nomor KIP")
            no_kks = st.text_input("Nomor KKS")
            pekerjaan_ayah = st.text_input("Pekerjaan Ayah")
            pekerjaan_ibu = st.text_input("Pekerjaan Ibu")
            penghasilan_ayah = st.text_input("Penghasilan Ayah")
            penghasilan_ibu = st.text_input("Penghasilan Ibu")

        with col2:
            rumah = st.text_input("Kepemilikan Rumah")
            listrik = st.text_input("Sumber Listrik")
            luas_tanah = st.text_input("Luas Tanah")
            luas_bangunan = st.text_input("Luas Bangunan")
            air = st.text_input("Sumber Air")
            mck = st.text_input("MCK")
            tanggungan = st.text_input("Jumlah Tanggungan")
            prestasi = st.text_input("Prestasi Siswa")
            jarak = st.number_input("Jarak Pusat Kota (KM)", min_value=1.0, max_value=60.0, value=1.0)

        simpan_profil = st.form_submit_button("Simpan Pembaruan Profil")

    
    if simpan_profil:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE data_kandidat SET
                Aktif_DTSEN=?, Desil_DTSEN=?, No_KIP=?, No_KKS=?,
                Pekerjaan_Ayah=?, Pekerjaan_Ibu=?,
                Penghasilan_Ayah=?, Penghasilan_Ibu=?,
                Kepemilikan_Rumah=?, Sumber_Listrik=?,
                Luas_Tanah=?, Luas_Bangunan=?, Sumber_Air=?,
                MCK=?, Jumlah_Tanggungan=?, Prestasi_Siswa=?,
                Jarak_Pusat_Kota_KM=?
            WHERE No_Pendaftaran=?
        """, (
            aktif_dtsen, desil, no_kip, no_kks,
            pekerjaan_ayah, pekerjaan_ibu,
            penghasilan_ayah, penghasilan_ibu,
            rumah, listrik, luas_tanah, luas_bangunan,
            air, mck, tanggungan, prestasi, jarak,
            nomor_update.strip()
        ))

        conn.commit()

        if cursor.rowcount > 0:
            data_db = pd.read_sql_query(
                "SELECT * FROM data_kandidat WHERE No_Pendaftaran=?",
                conn,
                params=(nomor_update.strip(),)
            )

            pemetaan = {
                "Aktif_DTSEN": "Aktif DTSEN",
                "Desil_DTSEN": "Desil DTSEN",
                "No_KIP": "No. KIP",
                "No_KKS": "No. KKS",
                "Pekerjaan_Ayah": "Pekerjaan Ayah",
                "Pekerjaan_Ibu": "Pekerjaan Ibu",
                "Penghasilan_Ayah": "Penghasilan Ayah",
                "Penghasilan_Ibu": "Penghasilan Ibu",
                "Kepemilikan_Rumah": "Kepemilikan Rumah",
                "Sumber_Listrik": "Sumber Listrik",
                "Luas_Tanah": "Luas Tanah",
                "Luas_Bangunan": "Luas Bangunan",
                "Sumber_Air": "Sumber Air",
                "MCK": "MCK",
                "Jumlah_Tanggungan": "Jumlah Tanggungan",
                "Prestasi_Siswa": "Prestasi Siswa",
                "Jarak_Pusat_Kota_KM": "Jarak Pusat Kota (KM)"
            }

            data_uji = df_mentah.copy()
            nomor = nomor_update.strip()

            baris = data_uji[
                data_uji["No_Pendaftaran"].astype(str).str.strip() == nomor
            ]

            if baris.empty:
                data_baru = {
                    kolom: "Tidak Diketahui"
                    for kolom in data_uji.columns
                }
                data_baru["No_Pendaftaran"] = nomor
                data_baru["NIK"] = data_db.iloc[0]["NIK"]
                data_baru["Nama Siswa"] = data_db.iloc[0]["Nama_Siswa"]
                data_baru["Asal Sekolah"] = data_db.iloc[0]["Asal_Sekolah"]
                data_baru["Pilihan Prodi 1"] = data_db.iloc[0]["Pilihan_Prodi"]
                data_uji = pd.concat(
                    [data_uji, pd.DataFrame([data_baru])],
                    ignore_index=True
                )

            indeks = data_uji[
                data_uji["No_Pendaftaran"].astype(str).str.strip() == nomor
            ].index[0]

            for kolom_db, kolom_data in pemetaan.items():
                if kolom_data in data_uji.columns:
                    data_uji.loc[indeks, kolom_data] = data_db.iloc[0][kolom_db]

            hasil_realtime = evaluasi_dataframe(data_uji, rules_config)

            hasil_personal = hasil_realtime[
                hasil_realtime["No_Pendaftaran"].astype(str).str.strip() == nomor
            ]

            simpan_audit(
                "PEMBARUAN PROFIL DAN EVALUASI FDSS",
                nomor,
                "Profil diperbarui dan dievaluasi ulang."
            )

            st.success("Profil berhasil diperbarui dan dinilai ulang.")

            st.subheader("📊 Hasil Penilaian FDSS Terbaru")
            st.dataframe(
                hasil_personal[
                    ["No_Pendaftaran", "Indeks_Fuzzy", "Skor_Pakar",
                     "Kategori_Fuzzy", "Peringkat"]
                ],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.error("Nomor pendaftaran tidak ditemukan.")

        conn.close()


# ===== PORTAL OPERATOR =====
elif portal == "Operator":
    st.header("🧑‍💻 Portal Operator")
    st.write("Verifikasi berkas lapangan dan pemantauan kandidat.")

    # Menambahkan kolom verifikasi jika belum tersedia
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    kolom_db = [
        row[1] for row in cursor.execute(
            "PRAGMA table_info(data_kandidat)"
        ).fetchall()
    ]

    kolom_tambahan = {
        "Status_Verifikasi": "TEXT DEFAULT 'BELUM DIVERIFIKASI'",
        "Catatan_Verifikasi": "TEXT",
        "Petugas_Verifikasi": "TEXT",
        "Waktu_Verifikasi": "TEXT"
    }

    for nama_kolom, tipe in kolom_tambahan.items():
        if nama_kolom not in kolom_db:
            cursor.execute(
                f"ALTER TABLE data_kandidat ADD COLUMN {nama_kolom} {tipe}"
            )

    conn.commit()

    df_pendaftar = pd.read_sql_query(
        "SELECT * FROM data_kandidat ORDER BY No_Pendaftaran",
        conn
    )
    conn.close()

    st.subheader("📋 Verifikasi Berkas Lapangan")

    if not df_pendaftar.empty:
        nomor_pendaftar = st.selectbox(
            "Pilih Nomor Pendaftaran",
            df_pendaftar["No_Pendaftaran"].tolist()
        )

        kandidat = df_pendaftar[
            df_pendaftar["No_Pendaftaran"] == nomor_pendaftar
        ].iloc[0]

        col1, col2 = st.columns(2)

        with col1:
            st.write("**Nama:**", kandidat["Nama_Siswa"])
            st.write("**Asal Sekolah:**", kandidat["Asal_Sekolah"])

        with col2:
            st.write("**Program Studi:**", kandidat["Pilihan_Prodi"])
            st.write(
                "**Status Saat Ini:**",
                kandidat["Status_Verifikasi"]
            )

        with st.form("form_verifikasi_lapangan"):
            petugas = st.text_input("Nama Petugas Verifikasi")

            status_verifikasi = st.selectbox(
                "Hasil Verifikasi Berkas",
                [
                    "TERVERIFIKASI",
                    "PERLU PERBAIKAN",
                    "TIDAK VALID"
                ]
            )

            catatan = st.text_area(
                "Catatan Hasil Verifikasi"
            )

            simpan_verifikasi = st.form_submit_button(
                "Simpan Hasil Verifikasi"
            )

        if simpan_verifikasi:
            if not petugas.strip():
                st.warning("Nama petugas wajib diisi.")
            else:
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()

                waktu = datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                cursor.execute("""
                    UPDATE data_kandidat
                    SET Status_Verifikasi = ?,
                        Catatan_Verifikasi = ?,
                        Petugas_Verifikasi = ?,
                        Waktu_Verifikasi = ?
                    WHERE No_Pendaftaran = ?
                """, (
                    status_verifikasi,
                    catatan.strip(),
                    petugas.strip(),
                    waktu,
                    nomor_pendaftar
                ))

                conn.commit()
                conn.close()

                simpan_audit(
                    "VERIFIKASI BERKAS",
                    petugas.strip(),
                    f"{nomor_pendaftar}: {status_verifikasi}"
                )

                st.success("Hasil verifikasi berhasil disimpan.")
                st.rerun()

        st.divider()
        st.subheader("📑 Riwayat Verifikasi Kandidat")

        conn = sqlite3.connect(db_path)
        df_verifikasi = pd.read_sql_query("""
            SELECT
                No_Pendaftaran,
                Nama_Siswa,
                Status_Verifikasi,
                Catatan_Verifikasi,
                Petugas_Verifikasi,
                Waktu_Verifikasi
            FROM data_kandidat
            ORDER BY Waktu_Verifikasi DESC
        """, conn)
        conn.close()

        st.dataframe(
            df_verifikasi,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("Belum ada pendaftar yang tersimpan di database.")

    # ===== DATA HASIL PENILAIAN =====
    st.divider()
    st.subheader("📊 Data Hasil Penilaian FDSS")

    pilihan = st.selectbox(
        "Filter Status Administrasi",
        ["Semua", "LOLOS ADMINISTRASI", "GUGUR ADMINISTRATIF"]
    )

    if pilihan == "Semua":
        tampil = df.copy()
    else:
        tampil = df[
            df["Status_Administrasi"] == pilihan
        ].copy()

    st.metric("Jumlah Data Ditampilkan", len(tampil))

    kolom = [
        c for c in [
            "No_Pendaftaran",
            "Status_Administrasi",
            "Indeks_Fuzzy",
            "Skor_Pakar",
            "Kategori_Fuzzy",
            "Peringkat"
        ] if c in tampil.columns
    ]

    st.dataframe(
        tampil[kolom].style.apply(warna_status, axis=1),
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "⬇️ Unduh Data Hasil Filter",
        data=tampil.to_csv(index=False).encode("utf-8"),
        file_name="hasil_filter_fdss.csv",
        mime="text/csv"
    )
    
    # ===== WHAT-IF ANALYSIS =====
    st.divider()
    st.subheader("🔍 What-If Analysis")
    st.write("Ubah ambang kategori fuzzy dan lihat perubahan jumlah kandidat.")

    batas_asli = rules_config["fuzzy_membership"]

    ambang_sangat = st.slider(
        "Ambang Sangat Layak",
        0.50, 1.00,
        float(batas_asli["sangat_layak_min"]),
        0.01
    )

    ambang_layak = st.slider(
        "Ambang Layak",
        0.30, 0.90,
        float(batas_asli["layak_min"]),
        0.01
    )

    ambang_pertimbangan = st.slider(
        "Ambang Dipertimbangkan",
        0.10, 0.70,
        float(batas_asli["dipertimbangkan_min"]),
        0.01
    )

    if not (
        ambang_sangat > ambang_layak > ambang_pertimbangan
    ):
        st.warning(
            "Urutan ambang harus: Sangat Layak > Layak > Dipertimbangkan."
        )
    else:
        cfg_simulasi = json.loads(json.dumps(rules_config))

        cfg_simulasi["fuzzy_membership"] = {
            "sangat_layak_min": ambang_sangat,
            "layak_min": ambang_layak,
            "dipertimbangkan_min": ambang_pertimbangan
        }

        hasil_simulasi = df.copy()

        hasil_simulasi["Kategori_WhatIf"] = (
            hasil_simulasi["Indeks_Fuzzy"].apply(
                lambda nilai: kategori_fuzzy(nilai, cfg_simulasi)
            )
        )

        st.caption("Hasil simulasi berdasarkan indeks FDSS yang sudah dihitung.")

        jumlah_layak = hasil_simulasi[
            hasil_simulasi["Kategori_WhatIf"].isin(
                ["SANGAT LAYAK", "LAYAK"]
            )
        ].shape[0]

        jumlah_pertimbangan = hasil_simulasi[
            hasil_simulasi["Kategori_WhatIf"] == "DIPERTIMBANGKAN"
        ].shape[0]

        jumlah_kurang = hasil_simulasi[
            hasil_simulasi["Kategori_WhatIf"] == "KURANG LAYAK"
        ].shape[0]

        col1, col2, col3 = st.columns(3)

        col1.metric("Layak", jumlah_layak)
        col2.metric("Dipertimbangkan", jumlah_pertimbangan)
        col3.metric("Kurang Layak", jumlah_kurang)

        st.dataframe(
            hasil_simulasi[
                ["No_Pendaftaran", "Indeks_Fuzzy", "Kategori_WhatIf"]
            ].sort_values("Indeks_Fuzzy", ascending=False),
            use_container_width=True,
            hide_index=True
        )


    # ===== EXPORT CALON PENERIMA =====
    st.divider()
    st.subheader("📤 Export Nominasi Calon Penerima")

    batas_kuota = st.number_input(
        "Jumlah kuota penerima",
        min_value=1,
        value=20,
        step=1
    )

    calon = df[
        (df["Flag_Gugur"] == False)
    ].sort_values(
        ["Indeks_Fuzzy", "Skor_Pakar"],
        ascending=[False, False]
    ).head(int(batas_kuota)).copy()

    st.write("Daftar nominasi berdasarkan peringkat FDSS:")
    st.dataframe(calon, use_container_width=True, hide_index=True)

    if st.button("Simpan Nominasi ke Database"):
        conn = sqlite3.connect(db_path)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS calon_penerima (
                No_Pendaftaran TEXT PRIMARY KEY,
                Indeks_Fuzzy REAL,
                Skor_Pakar REAL,
                Kategori_Fuzzy TEXT,
                Peringkat INTEGER
            )
        """)

        calon_simpan = calon[
            [
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Skor_Pakar",
                "Kategori_Fuzzy",
                "Peringkat"
            ]
        ]

        calon_simpan.to_sql(
            "calon_penerima",
            conn,
            if_exists="replace",
            index=False
        )

        conn.close()
        st.success(
            f"{len(calon_simpan)} kandidat berhasil disimpan ke tabel calon_penerima."
        )
   
# ===== PORTAL ADMIN =====
elif portal == "Admin":
    st.header("⚙️ Portal Administrator")
    st.write("Pengelolaan konfigurasi dan data sistem FDSS.")

    # ===== BATCH RE-EVALUATION =====
    st.divider()
    st.subheader("🔄 Batch Re-Evaluation")
    st.write(
        "Hitung ulang seluruh pendaftar menggunakan aturan FDSS terbaru."
    )

    if st.button("🚀 Jalankan Evaluasi Ulang", key="batch_reevaluation"):
        try:
            with open(
                os.path.join(folder, "rules_config.json"),
                "r",
                encoding="utf-8"
            ) as f:
                cfg_batch = json.load(f)

            hasil_baru = evaluasi_dataframe(
                df_mentah.copy(),
                cfg_batch
            )

            hasil_baru.to_csv(file_data, index=False)
            df = hasil_baru

            st.success(
                f"Evaluasi ulang berhasil! "
                f"{len(hasil_baru)} data telah dihitung ulang."
            )
            st.dataframe(hasil_baru, use_container_width=True)

        except Exception as e:
            st.error(f"Evaluasi ulang gagal: {e}")

    a, b = st.columns(2)
    a.metric("Total Kandidat", len(df))
    b.metric(
        "Jumlah Lolos Administrasi",
        int((~df["Flag_Gugur"].astype(bool)).sum())
    )

    # ===== EDITOR BOBOT PRIORITAS =====
    st.divider()
    st.subheader("🛠️ Editor Bobot Prioritas FDSS")

    file_config = os.path.join(folder, "rules_config.json")

    with open(file_config, "r", encoding="utf-8") as f:
        config = json.load(f)

    bobot = config["bobot_prioritas_umum"]

    with st.form("form_editor_bobot"):
        st.write("Ubah nilai bobot prioritas:")

        col1, col2, col3 = st.columns(3)

        with col1:
            p1 = st.number_input("Bobot P1", 0, 100, int(bobot["P1"]))
            p2 = st.number_input("Bobot P2", 0, 100, int(bobot["P2"]))

        with col2:
            p3 = st.number_input("Bobot P3", 0, 100, int(bobot["P3"]))
            p4 = st.number_input("Bobot P4", 0, 100, int(bobot["P4"]))

        with col3:
            p5 = st.number_input("Bobot P5", 0, 100, int(bobot["P5"]))
            p6 = st.number_input("Bobot P6", 0, 100, int(bobot["P6"]))

        simpan_bobot = st.form_submit_button("💾 Simpan Konfigurasi")

    if simpan_bobot:
        config["bobot_prioritas_umum"] = {
            "P1": p1,
            "P2": p2,
            "P3": p3,
            "P4": p4,
            "P5": p5,
            "P6": p6
        }

        config["last_updated"] = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        folder_aman = os.path.join(
            folder, "05_SISTEM_UPDATE_AMAN"
        )
        os.makedirs(folder_aman, exist_ok=True)

        waktu_backup = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_backup_config = os.path.join(
            folder_aman,
            f"rules_config_backup_{waktu_backup}.json"
        )

        with open(file_config, "r", encoding="utf-8") as sumber:
            config_lama = json.load(sumber)

        with open(file_backup_config, "w", encoding="utf-8") as tujuan:
            json.dump(
                config_lama,
                tujuan,
                indent=4,
                ensure_ascii=False
            )

        with open(file_config, "w", encoding="utf-8") as f:
            json.dump(
                config,
                f,
                indent=4,
                ensure_ascii=False
            )

        st.success("Konfigurasi berhasil disimpan dan backup otomatis dibuat.")
        st.rerun()

    st.caption("Konfigurasi aktif saat ini:")
    st.json(config)

    # ===== DATA HASIL PENILAIAN =====
    st.divider()
    st.subheader("📋 Data Hasil Penilaian")

    df_admin = df.sort_values(
        by="Peringkat",
        ascending=True,
        na_position="last"
    )

    st.dataframe(df_admin, use_container_width=True)

    # ===== BACKUP DATABASE =====
    st.divider()
    st.subheader("💾 Backup Database")

    if st.button("Buat Backup Database"):
        hasil_backup = backup_database()
        st.session_state["file_backup"] = hasil_backup
        st.success("Backup database berhasil dibuat!")

    if st.session_state.get("file_backup") and os.path.exists(
        st.session_state["file_backup"]
    ):
        with open(st.session_state["file_backup"], "rb") as file:
            st.download_button(
                label="⬇️ Download Backup Database",
                data=file.read(),
                file_name=os.path.basename(
                    st.session_state["file_backup"]
                ),
                mime="application/octet-stream"
            )

    # ===== RIWAYAT AKTIVITAS =====
    st.divider()
    st.subheader("📜 Riwayat Aktivitas Sistem")

    conn = sqlite3.connect(db_path)

    df_audit = pd.read_sql_query(
        """
        SELECT waktu, aktivitas, pengguna, keterangan
        FROM audit_trail
        ORDER BY id DESC
        """,
        conn
    )

    conn.close()

    if not df_audit.empty:
        st.dataframe(df_audit, use_container_width=True)
    else:
        st.info("Belum ada riwayat aktivitas.")

    # ===== PENERBITAN SK =====
    st.divider()
    st.subheader("📜 Penerbitan SK Penerima KIP Kuliah")

    kuota_sk = st.number_input(
        "Jumlah penerima yang ditetapkan",
        min_value=1,
        value=20,
        step=1,
        key="kuota_sk"
    )

    kandidat_sk = df[
        df["Flag_Gugur"].astype(bool) == False
    ].sort_values(
        ["Indeks_Fuzzy", "Skor_Pakar"],
        ascending=[False, False]
    ).head(int(kuota_sk)).copy()

    st.dataframe(
        kandidat_sk[
            [
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Kategori_Fuzzy",
                "Peringkat"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    nomor_sk = st.text_input("Nomor SK Penetapan")

    if st.button("Terbitkan SK Penerima"):
        if not nomor_sk.strip():
            st.warning("Nomor SK wajib diisi.")
        elif kandidat_sk.empty:
            st.warning("Tidak ada kandidat untuk ditetapkan.")
        else:
            conn = sqlite3.connect(db_path)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS penetapan_final (
                    No_Pendaftaran TEXT PRIMARY KEY,
                    Nomor_SK TEXT,
                    Indeks_Fuzzy REAL,
                    Kategori_Fuzzy TEXT,
                    Peringkat INTEGER,
                    Tanggal_Penetapan TEXT
                )
            """)

            conn.execute(
                "DELETE FROM penetapan_final"
            )

            kandidat_sk["Nomor_SK"] = nomor_sk.strip()
            kandidat_sk["Tanggal_Penetapan"] = (
                datetime.now().strftime("%Y-%m-%d")
            )

            kandidat_sk[
                [
                    "No_Pendaftaran",
                    "Nomor_SK",
                    "Indeks_Fuzzy",
                    "Kategori_Fuzzy",
                    "Peringkat",
                    "Tanggal_Penetapan"
                ]
            ].to_sql(
                "penetapan_final",
                conn,
                if_exists="append",
                index=False
            )

            conn.commit()
            conn.close()

            st.success(
                f"SK {nomor_sk} berhasil diterbitkan untuk "
                f"{len(kandidat_sk)} kandidat."
            )

# ===== FOOTER =====
st.divider()
st.caption(
    "FDSS KIP Kuliah | Universitas Lembah Dempo | Dataset simulasi UAS")

# =====================================================
# ANALISIS SENSITIVITAS
# =====================================================

st.markdown("---")
st.header("📊 Analisis Sensitivitas")

st.subheader("Perbandingan Korelasi Peringkat")
st.dataframe(ringkasan_spearman, use_container_width=True)

st.subheader("Perubahan Peringkat Setiap Kandidat")
st.dataframe(
    perbandingan_sensitivitas,
    use_container_width=True
)

st.subheader("Top 10 Setiap Skenario")

tab1, tab2, tab3 = st.tabs([
    "Baseline",
    "Afirmasi Ekonomi",
    "Afirmasi Wilayah Terpencil"
])

with tab1:
    st.dataframe(
        hasil_baseline[hasil_baseline["Peringkat"] <= 10]
        .sort_values("Peringkat"),
        use_container_width=True
    )

with tab2:
    st.dataframe(
        hasil_ekonomi[hasil_ekonomi["Peringkat"] <= 10]
        .sort_values("Peringkat"),
        use_container_width=True
    )

with tab3:
    st.dataframe(
        hasil_jarak[hasil_jarak["Peringkat"] <= 10]
        .sort_values("Peringkat"),
        use_container_width=True
    )


# =====================================================
# PERBANDINGAN METODE FDSS DAN SAW
# =====================================================

st.markdown("---")
st.header("📊 Perbandingan Metode FDSS vs SAW")

top10_fdss = (
    hasil_baseline[hasil_baseline["Peringkat"] <= 10]
    .sort_values("Peringkat")
)

top10_saw = (
    hasil_saw[hasil_saw["Peringkat_SAW"] <= 10]
    .sort_values("Peringkat_SAW")
)

tab_fdss, tab_saw = st.tabs(["Top 10 FDSS", "Top 10 SAW"])

with tab_fdss:
    st.dataframe(top10_fdss, use_container_width=True)

with tab_saw:
    st.dataframe(top10_saw, use_container_width=True)

# =====================================================
# ANALISIS PERUBAHAN PERINGKAT FDSS VS SAW
# =====================================================

perbandingan_fdss_saw = hasil_baseline[
    ["No_Pendaftaran", "Nama Siswa", "Peringkat"]
].merge(
    hasil_saw[["No_Pendaftaran", "Peringkat_SAW"]],
    on="No_Pendaftaran"
)

perbandingan_fdss_saw["Perubahan_Peringkat"] = (
    perbandingan_fdss_saw["Peringkat_SAW"]
    - perbandingan_fdss_saw["Peringkat"]
)

perbandingan_fdss_saw = perbandingan_fdss_saw.dropna(
    subset=["Peringkat", "Peringkat_SAW"]
).sort_values("Perubahan_Peringkat", key=abs, ascending=False)

st.subheader("Perubahan Peringkat Kandidat")
st.dataframe(
    perbandingan_fdss_saw,
    use_container_width=True
)
# ===== UJI ENGINE FDSS =====
hasil_uji = evaluasi_dataframe(df_mentah.copy(), rules_config)

st.success("Engine FDSS berhasil dijalankan.")

st.write("Jumlah data:", len(hasil_uji))
st.write("Jumlah kandidat gugur:", int(hasil_uji["Flag_Gugur"].sum()))
st.write("Jumlah kandidat lolos:", int((~hasil_uji["Flag_Gugur"]).sum()))

st.dataframe(
    hasil_uji[
        ["No_Pendaftaran", "Indeks_Fuzzy", "Skor_Pakar",
         "Kategori_Fuzzy", "Peringkat"]
    ].head(10),
    use_container_width=True
)
# =====================================================
# IDENTIFIKASI RANK REVERSAL
# =====================================================

data_rank = perbandingan_fdss_saw.dropna(
    subset=["Peringkat", "Peringkat_SAW"]
).reset_index(drop=True)

rank_reversal = []

for i in range(len(data_rank)):
    for j in range(i + 1, len(data_rank)):
        a = data_rank.iloc[i]
        b = data_rank.iloc[j]

        if (
            (a["Peringkat"] - b["Peringkat"])
            * (a["Peringkat_SAW"] - b["Peringkat_SAW"]) < 0
        ):
            rank_reversal.append({
                "Kandidat_A": a["Nama Siswa"],
                "Rank_FDSS_A": a["Peringkat"],
                "Rank_SAW_A": a["Peringkat_SAW"],
                "Kandidat_B": b["Nama Siswa"],
                "Rank_FDSS_B": b["Peringkat"],
                "Rank_SAW_B": b["Peringkat_SAW"]
            })

df_rank_reversal = pd.DataFrame(rank_reversal)

st.subheader("Identifikasi Rank Reversal")
st.write("Jumlah pasangan kandidat yang bertukar urutan:",
         len(df_rank_reversal))

if not df_rank_reversal.empty:
    st.dataframe(df_rank_reversal.head(10), use_container_width=True)
else:
    st.info("Tidak ditemukan rank reversal pada hasil perbandingan.")
