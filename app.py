
import os
import json
import sqlite3
import copy
from datetime import datetime
from io import BytesIO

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

FOLDER = os.path.dirname(os.path.abspath(__file__))

FILE_CONFIG = os.path.join(FOLDER, "rules_config.json")
FILE_DATA = os.path.join(FOLDER, "hasil_demo_streamlit.csv")
FILE_MENTAH = os.path.join(FOLDER, "Data_Pendaftar_KIP_Bersih.xlsx")
DB_PATH = os.path.join(FOLDER, "database_fdss.db")
FOLDER_BACKUP = os.path.join(FOLDER, "backup")

os.makedirs(FOLDER_BACKUP, exist_ok=True)


# =========================================================
# 2. TEMA BIRU LANGIT
# =========================================================

st.markdown("""
<style>
.stApp {
    background-color: #F2F9FF;
}

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg, #38BDF8 0%, #0284C7 55%, #075985 100%
    );
}

[data-testid="stSidebar"] * {
    color: white !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    font-weight: 800;
}

[data-testid="stSidebar"] [role="radiogroup"] label {
    background: rgba(255,255,255,0.13);
    border: 1px solid rgba(255,255,255,0.25);
    border-radius: 10px;
    padding: 9px 12px;
    margin-bottom: 7px;
}

h1, h2, h3 {
    color: #145A8D;
}

p {
    color: #35566F;
}

div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #C5E8FA;
    padding: 16px;
    border-radius: 14px;
    box-shadow: 0 3px 10px #B8DDF0;
}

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


# =========================================================
# 3. MEMUAT KONFIGURASI DAN DATA
# =========================================================

try:
    with open(FILE_CONFIG, "r", encoding="utf-8") as f:
        rules_config = json.load(f)

    df_mentah = pd.read_excel(FILE_MENTAH)
    df_mentah.columns = df_mentah.columns.astype(str).str.strip()

    if os.path.exists(FILE_DATA):
        df = pd.read_csv(FILE_DATA)
        df.columns = df.columns.astype(str).str.strip()
    else:
        df = evaluasi_dataframe(df_mentah.copy(), rules_config)
        df.to_csv(FILE_DATA, index=False)

except Exception as e:
    st.error(f"Gagal memuat data atau konfigurasi: {e}")
    st.stop()


# =========================================================
# 4. PROFILING DAN CLEANING DATA
# =========================================================

def cleaning_data(data):
    hasil = data.copy()
    hasil.columns = hasil.columns.astype(str).str.strip()

    jumlah_nan_awal = int(hasil.isna().sum().sum())

    for kolom in hasil.select_dtypes(include=["object"]).columns:
        hasil[kolom] = (
            hasil[kolom]
            .fillna("Tidak Diketahui")
            .astype(str)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

        hasil[kolom] = hasil[kolom].replace(
            "", "Tidak Diketahui"
        )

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

    for kolom in kolom_kategori:
        if kolom in hasil.columns:
            hasil[kolom] = hasil[kolom].str.lower()

    jumlah_nan_akhir = int(hasil.isna().sum().sum())

    return hasil, jumlah_nan_awal, jumlah_nan_akhir


df_mentah, nan_awal, nan_akhir = cleaning_data(df_mentah)

# Pastikan kriteria jarak tersedia.
jarak_dibuat_simulasi = False

if "Jarak Pusat Kota (KM)" not in df_mentah.columns:
    df_mentah["Jarak Pusat Kota (KM)"] = (
        (pd.Series(range(len(df_mentah))) % 60) + 1
    )
    jarak_dibuat_simulasi = True

# Jarak tidak boleh dianggap data nyata tanpa verifikasi.
jarak_terverifikasi = rules_config.get(
    "jarak_terverifikasi", False
)


# =========================================================
# 5. FUNGSI UMUM
# =========================================================

def koneksi_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def waktu_sekarang():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def simpan_audit(aktivitas, pengguna, keterangan):
    conn = koneksi_db()
    conn.execute("""
        INSERT INTO audit_trail
        (waktu, aktivitas, pengguna, keterangan)
        VALUES (?, ?, ?, ?)
    """, (
        waktu_sekarang(),
        aktivitas,
        str(pengguna),
        str(keterangan)
    ))
    conn.commit()
    conn.close()


def siapkan_database():
    conn = koneksi_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS data_kandidat (
            No_Pendaftaran TEXT PRIMARY KEY,
            NIK TEXT,
            Nama_Siswa TEXT,
            Asal_Sekolah TEXT,
            Pilihan_Prodi TEXT,
            Status_Administrasi TEXT,
            Flag_Gugur INTEGER DEFAULT 0,
            Status_Verifikasi TEXT DEFAULT 'BELUM DIVERIFIKASI',
            Catatan_Verifikasi TEXT,
            Petugas_Verifikasi TEXT,
            Waktu_Verifikasi TEXT,
            Profil_JSON TEXT,
            Nama_Dokumen TEXT,
            Dokumen BLOB,
            Waktu_Pendaftaran TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_trail (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TEXT,
            aktivitas TEXT,
            pengguna TEXT,
            keterangan TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS calon_penerima (
            No_Pendaftaran TEXT PRIMARY KEY,
            Indeks_Fuzzy REAL,
            Skor_Pakar REAL,
            Kategori_Fuzzy TEXT,
            Peringkat INTEGER,
            Waktu_Nominasi TEXT
        )
    """)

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

    conn.commit()
    conn.close()


def backup_database():
    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    tujuan_path = os.path.join(
        FOLDER_BACKUP,
        f"database_backup_{waktu}.db"
    )

    sumber = koneksi_db()
    tujuan = sqlite3.connect(tujuan_path)

    with tujuan:
        sumber.backup(tujuan)

    tujuan.close()
    sumber.close()

    return tujuan_path


def simpan_hasil_evaluasi(hasil):
    hasil.to_csv(FILE_DATA, index=False, encoding="utf-8-sig")


def kolom_tersedia(data, daftar):
    return [kolom for kolom in daftar if kolom in data.columns]


def status_admin(data):
    if "Flag_Gugur" not in data.columns:
        return pd.Series(False, index=data.index)

    return data["Flag_Gugur"].fillna(False).astype(bool)


def daftar_valid(data):
    return data.loc[~status_admin(data)].copy()


def tabel_aman(data, kolom):
    kolom = kolom_tersedia(data, kolom)
    st.dataframe(
        data[kolom],
        use_container_width=True,
        hide_index=True
    )


siapkan_database()


# =========================================================
# 6. HEADER DAN MENU
# =========================================================

logo_path = os.path.join(FOLDER, "logo_uniled.png")

col_logo, col_judul = st.columns([1, 5])

with col_logo:
    if os.path.exists(logo_path):
        st.image(logo_path, width=125)

with col_judul:
    st.title("Sistem Pendukung Keputusan KIP Kuliah")
    st.markdown("### Universitas Lembah Dempo")
    st.caption("Fuzzy Decision Support System | UAS Capstone Project")

if os.path.exists(logo_path):
    st.sidebar.image(logo_path, width=145)

st.sidebar.title("MENU UTAMA")
st.sidebar.markdown("### FDSS KIP KULIAH")

portal = st.sidebar.radio(
    "Pilih Portal",
    ["Publik", "Pendaftar", "Operator", "Admin"]
)

st.sidebar.divider()
st.sidebar.caption("Universitas Lembah Dempo")
st.sidebar.caption("UAS Capstone Project")


# =========================================================
# 7. INFORMASI DATA DAN PERINGATAN
# =========================================================

if jarak_dibuat_simulasi or not jarak_terverifikasi:
    st.warning(
        "PERHATIAN: Data Jarak Pusat Kota (KM) belum dinyatakan "
        "terverifikasi. Nilai jarak digunakan sebagai data simulasi "
        "akademik dan tidak boleh dianggap sebagai jarak aktual pendaftar."
    )


# =========================================================
# 8. PORTAL PUBLIK
# =========================================================

if portal == "Publik":

    st.header("📊 Dashboard Transparansi Seleksi")

    total = len(df)
    gugur = int(status_admin(df).sum())
    lolos = total - gugur

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Kandidat", total)
    c2.metric("Lolos Administrasi", lolos)
    c3.metric("Gugur Administratif", gugur)

    st.divider()
    st.subheader("📈 Distribusi Kategori Kelayakan FDSS")

    if "Kategori_Fuzzy" in df.columns:
        distribusi = df["Kategori_Fuzzy"].value_counts()

        fig, ax = plt.subplots(figsize=(9, 4))
        ax.bar(distribusi.index, distribusi.values)
        ax.set_ylabel("Jumlah Kandidat")
        ax.set_xlabel("Kategori Kelayakan")
        ax.tick_params(axis="x", rotation=10)

        for i, nilai in enumerate(distribusi.values):
            ax.text(i, nilai, str(nilai), ha="center", va="bottom")

        st.pyplot(fig)
        plt.close(fig)

    st.divider()
    st.subheader("🏆 Peringkat 10 Besar")

    if "Peringkat" in df.columns:
        top10 = (
            daftar_valid(df)
            .dropna(subset=["Peringkat"])
            .sort_values("Peringkat")
            .head(10)
        )

        tabel_aman(
            top10,
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Skor_Pakar",
                "Kategori_Fuzzy"
            ]
        )

    st.caption(
        "Informasi publik tidak menampilkan NIK atau data pribadi sensitif."
    )

    st.divider()
    st.subheader("🔎 Pencarian Status Pendaftaran")

    nomor = st.text_input(
        "Masukkan Nomor Pendaftaran",
        key="publik_nomor"
    )

    if nomor.strip():
        hasil_cari = df[
            df["No_Pendaftaran"].astype(str).str.strip()
            == nomor.strip()
        ]

        if not hasil_cari.empty:
            data = hasil_cari.iloc[0]

            st.success("Nomor pendaftaran ditemukan.")

            a, b = st.columns(2)

            a.write("**Nomor Pendaftaran:** " + str(data["No_Pendaftaran"]))
            a.write("**Status Administrasi:** " + str(data["Status_Administrasi"]))

            b.write("**Kategori FDSS:** " + str(data["Kategori_Fuzzy"]))
            b.write("**Peringkat:** " + str(data["Peringkat"]))

        else:
            st.warning("Nomor pendaftaran tidak ditemukan.")


# =========================================================
# 9. PORTAL PENDAFTAR
# =========================================================

elif portal == "Pendaftar":

    st.header("📝 Portal Pendaftar")
    st.write(
        "Pendaftaran mandiri dan pembaruan informasi ekonomi serta hunian."
    )

    tab_daftar, tab_profil, tab_hasil = st.tabs([
        "Pendaftaran Baru",
        "Pembaruan Profil",
        "Hasil Penilaian"
    ])

    # -----------------------------------------------------
    # 9A. PENDAFTARAN BARU
    # -----------------------------------------------------

    with tab_daftar:

        st.subheader("Formulir Pendaftaran")

        with st.form("form_pendaftaran"):
            nomor = st.text_input("Nomor Pendaftaran")
            nik = st.text_input("NIK", max_chars=16)
            nama = st.text_input("Nama Lengkap")
            sekolah = st.text_input("Asal Sekolah")
            prodi = st.text_input("Pilihan Program Studi")

            kirim = st.form_submit_button("Daftar Sekarang")

        if kirim:

            if not all([
                nomor.strip(),
                nik.strip(),
                nama.strip(),
                sekolah.strip(),
                prodi.strip()
            ]):
                st.warning("Semua kolom wajib diisi.")

            elif not nik.strip().isdigit() or len(nik.strip()) != 16:
                st.warning("NIK harus terdiri dari 16 angka.")

            else:
                conn = koneksi_db()

                try:
                    conn.execute("""
                        INSERT INTO data_kandidat (
                            No_Pendaftaran,
                            NIK,
                            Nama_Siswa,
                            Asal_Sekolah,
                            Pilihan_Prodi,
                            Status_Administrasi,
                            Flag_Gugur,
                            Waktu_Pendaftaran
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        nomor.strip(),
                        nik.strip(),
                        nama.strip(),
                        sekolah.strip(),
                        prodi.strip(),
                        "MENUNGGU VERIFIKASI",
                        0,
                        waktu_sekarang()
                    ))

                    conn.commit()
                    conn.close()

                    simpan_audit(
                        "PENDAFTARAN BARU",
                        nomor.strip(),
                        "Pendaftar mengirim formulir pendaftaran."
                    )

                    st.success("Pendaftaran berhasil disimpan.")

                except sqlite3.IntegrityError:
                    conn.close()
                    st.error("Nomor pendaftaran sudah terdaftar.")

    # -----------------------------------------------------
    # 9B. PEMBARUAN PROFIL
    # -----------------------------------------------------

    with tab_profil:

        st.subheader("Pembaruan Profil Ekonomi dan Hunian")

        st.info(
            "Pilih nomor pendaftaran yang sudah tercatat pada dataset. "
            "Perubahan profil akan disimpan di database dan digunakan "
            "ketika penilaian ulang dijalankan."
        )

        daftar_nomor = (
            df_mentah["No_Pendaftaran"].astype(str).tolist()
            if "No_Pendaftaran" in df_mentah.columns else []
        )

        if daftar_nomor:

            nomor_profil = st.selectbox(
                "Nomor Pendaftaran",
                daftar_nomor,
                key="nomor_profil"
            )

            data_profil = df_mentah[
                df_mentah["No_Pendaftaran"].astype(str) == nomor_profil
            ].iloc[0]

            kolom_profil = [
                "Pekerjaan Ayah",
                "Pekerjaan Ibu",
                "Penghasilan Ayah",
                "Penghasilan Ibu",
                "Kepemilikan Rumah",
                "Sumber Listrik",
                "Luas Tanah",
                "Luas Bangunan",
                "Sumber Air",
                "MCK",
                "Jumlah Tanggungan",
                "Prestasi Siswa"
            ]

            with st.form("form_update_profil"):

                nilai_baru = {}

                for kolom in kolom_profil:
                    if kolom in df_mentah.columns:
                        nilai_baru[kolom] = st.text_input(
                            kolom,
                            value=str(data_profil.get(kolom, ""))
                        )

                dokumen = st.file_uploader(
                    "Unggah Dokumen Pendukung",
                    type=["pdf", "jpg", "jpeg", "png"]
                )

                simpan_profil = st.form_submit_button(
                    "Simpan Pembaruan Profil"
                )

            if simpan_profil:

                conn = koneksi_db()

                data_file = dokumen.getvalue() if dokumen else None
                nama_file = dokumen.name if dokumen else None

                profil_json = json.dumps(
                    nilai_baru,
                    ensure_ascii=False
                )

                conn.execute("""
                    UPDATE data_kandidat
                    SET Profil_JSON = ?,
                        Nama_Dokumen = COALESCE(?, Nama_Dokumen),
                        Dokumen = COALESCE(?, Dokumen)
                    WHERE No_Pendaftaran = ?
                """, (
                    profil_json,
                    nama_file,
                    data_file,
                    nomor_profil
                ))

                conn.commit()
                conn.close()

                # Terapkan perubahan pada salinan data penilaian.
                for kolom, nilai in nilai_baru.items():
                    df_mentah.loc[
                        df_mentah["No_Pendaftaran"].astype(str)
                        == nomor_profil,
                        kolom
                    ] = nilai

                simpan_audit(
                    "PEMBARUAN PROFIL",
                    nomor_profil,
                    "Profil ekonomi dan hunian diperbarui."
                )

                st.success(
                    "Profil berhasil disimpan. "
                    "Hasil penilaian akan diperbarui melalui Batch Re-Evaluation Admin."
                )

        else:
            st.warning("Kolom No_Pendaftaran tidak ditemukan pada dataset.")

    # -----------------------------------------------------
    # 9C. HASIL PENILAIAN
    # -----------------------------------------------------

    with tab_hasil:

        st.subheader("Cek Hasil Penilaian")

        nomor_hasil = st.text_input(
            "Masukkan Nomor Pendaftaran",
            key="nomor_hasil_pendaftar"
        )

        if nomor_hasil.strip():

            hasil_cari = df[
                df["No_Pendaftaran"].astype(str).str.strip()
                == nomor_hasil.strip()
            ]

            if not hasil_cari.empty:

                data = hasil_cari.iloc[0]

                st.metric(
                    "Indeks Fuzzy",
                    round(float(data["Indeks_Fuzzy"]), 4)
                )

                st.write("**Kategori:**", data["Kategori_Fuzzy"])
                st.write("**Status Administrasi:**", data["Status_Administrasi"])
                st.write("**Peringkat:**", data["Peringkat"])

            else:
                st.warning("Data penilaian belum ditemukan.")


# =========================================================
# 10. PORTAL OPERATOR
# =========================================================

elif portal == "Operator":

    st.header("🧑‍💻 Portal Operator")

    tab_verifikasi, tab_hasil, tab_whatif, tab_nominasi = st.tabs([
        "Verifikasi Berkas",
        "Hasil Penilaian",
        "What-If Analysis",
        "Nominasi"
    ])

    # -----------------------------------------------------
    # 10A. VERIFIKASI BERKAS
    # -----------------------------------------------------

    with tab_verifikasi:

        st.subheader("Verifikasi Berkas Pendaftar")

        conn = koneksi_db()

        data_pendaftar = pd.read_sql_query(
            """
            SELECT
                No_Pendaftaran,
                Nama_Siswa,
                Asal_Sekolah,
                Pilihan_Prodi,
                Status_Verifikasi,
                Catatan_Verifikasi
            FROM data_kandidat
            ORDER BY No_Pendaftaran
            """,
            conn
        )

        conn.close()

        if not data_pendaftar.empty:

            nomor_verifikasi = st.selectbox(
                "Pilih Pendaftar",
                data_pendaftar["No_Pendaftaran"].tolist()
            )

            kandidat = data_pendaftar[
                data_pendaftar["No_Pendaftaran"] == nomor_verifikasi
            ].iloc[0]

            st.write("**Nama:**", kandidat["Nama_Siswa"])
            st.write("**Asal Sekolah:**", kandidat["Asal_Sekolah"])
            st.write("**Program Studi:**", kandidat["Pilihan_Prodi"])
            st.write("**Status:**", kandidat["Status_Verifikasi"])

            conn = koneksi_db()

            dokumen = conn.execute(
                """
                SELECT Nama_Dokumen, Dokumen
                FROM data_kandidat
                WHERE No_Pendaftaran = ?
                """,
                (nomor_verifikasi,)
            ).fetchone()

            conn.close()

            if dokumen and dokumen[1]:
                st.download_button(
                    "Unduh Dokumen Pendaftar",
                    data=dokumen[1],
                    file_name=dokumen[0] or "dokumen_pendaftar",
                    mime="application/octet-stream"
                )

            with st.form("form_verifikasi"):

                petugas = st.text_input("Nama Petugas")

                status_verifikasi = st.selectbox(
                    "Hasil Verifikasi",
                    [
                        "TERVERIFIKASI",
                        "PERLU PERBAIKAN",
                        "TIDAK VALID"
                    ]
                )

                catatan = st.text_area("Catatan Verifikasi")

                simpan_verifikasi = st.form_submit_button(
                    "Simpan Verifikasi"
                )

            if simpan_verifikasi:

                if not petugas.strip():
                    st.warning("Nama petugas wajib diisi.")

                else:

                    conn = koneksi_db()

                    conn.execute("""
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
                        waktu_sekarang(),
                        nomor_verifikasi
                    ))

                    conn.commit()
                    conn.close()

                    simpan_audit(
                        "VERIFIKASI BERKAS",
                        petugas.strip(),
                        f"{nomor_verifikasi}: {status_verifikasi}"
                    )

                    st.success("Verifikasi berhasil disimpan.")
                    st.rerun()

        else:
            st.info("Belum ada pendaftar baru pada database.")

    # -----------------------------------------------------
    # 10B. HASIL PENILAIAN
    # -----------------------------------------------------

    with tab_hasil:

        st.subheader("Hasil Penilaian FDSS")

        filter_status = st.selectbox(
            "Filter Status",
            [
                "Semua",
                "LOLOS ADMINISTRASI",
                "GUGUR ADMINISTRATIF"
            ]
        )

        if filter_status == "Semua":
            tampil = df.copy()
        else:
            tampil = df[
                df["Status_Administrasi"] == filter_status
            ].copy()

        st.metric("Jumlah Kandidat", len(tampil))

        tabel_aman(
            tampil,
            [
                "No_Pendaftaran",
                "Status_Administrasi",
                "Indeks_Fuzzy",
                "Skor_Pakar",
                "Kategori_Fuzzy",
                "Peringkat"
            ]
        )

        st.download_button(
            "Unduh Hasil Penilaian CSV",
            data=tampil.to_csv(index=False).encode("utf-8-sig"),
            file_name="hasil_penilaian_fdss.csv",
            mime="text/csv"
        )

    # -----------------------------------------------------
    # 10C. WHAT-IF ANALYSIS
    # -----------------------------------------------------

    with tab_whatif:

        st.subheader("What-If Analysis")
        st.write(
            "Ubah ambang kategori untuk mengamati perubahan klasifikasi."
        )

        batas = rules_config.get("fuzzy_membership", {})

        ambang_sangat = st.slider(
            "Ambang Sangat Layak",
            0.50, 1.00,
            float(batas.get("sangat_layak_min", 0.75)),
            0.01
        )

        ambang_layak = st.slider(
            "Ambang Layak",
            0.30, 0.90,
            float(batas.get("layak_min", 0.55)),
            0.01
        )

        ambang_pertimbangan = st.slider(
            "Ambang Dipertimbangkan",
            0.10, 0.70,
            float(batas.get("dipertimbangkan_min", 0.40)),
            0.01
        )

        if not (
            ambang_sangat > ambang_layak > ambang_pertimbangan
        ):
            st.warning(
                "Urutan ambang harus: Sangat Layak > Layak > Dipertimbangkan."
            )

        else:

            cfg_simulasi = copy.deepcopy(rules_config)

            cfg_simulasi["fuzzy_membership"] = {
                "sangat_layak_min": ambang_sangat,
                "layak_min": ambang_layak,
                "dipertimbangkan_min": ambang_pertimbangan
            }

            hasil_whatif = df.copy()

            hasil_whatif["Kategori_WhatIf"] = (
                hasil_whatif["Indeks_Fuzzy"].apply(
                    lambda x: kategori_fuzzy(x, cfg_simulasi)
                )
            )

            jumlah_layak = hasil_whatif[
                hasil_whatif["Kategori_WhatIf"].isin(
                    ["SANGAT LAYAK", "LAYAK"]
                )
            ].shape[0]

            jumlah_pertimbangan = hasil_whatif[
                hasil_whatif["Kategori_WhatIf"] == "DIPERTIMBANGKAN"
            ].shape[0]

            jumlah_kurang = hasil_whatif[
                hasil_whatif["Kategori_WhatIf"] == "KURANG LAYAK"
            ].shape[0]

            a, b, c = st.columns(3)

            a.metric("Layak", jumlah_layak)
            b.metric("Dipertimbangkan", jumlah_pertimbangan)
            c.metric("Kurang Layak", jumlah_kurang)

            tabel_aman(
                hasil_whatif.sort_values(
                    "Indeks_Fuzzy", ascending=False
                ),
                [
                    "No_Pendaftaran",
                    "Indeks_Fuzzy",
                    "Kategori_WhatIf"
                ]
            )

    # -----------------------------------------------------
    # 10D. NOMINASI CALON PENERIMA
    # -----------------------------------------------------

    with tab_nominasi:

        st.subheader("Nominasi Calon Penerima")

        kuota = st.number_input(
            "Jumlah kuota nominasi",
            min_value=1,
            max_value=max(1, len(df)),
            value=min(20, max(1, len(df))),
            step=1
        )

        calon = (
            daftar_valid(df)
            .sort_values(
                ["Indeks_Fuzzy", "Skor_Pakar"],
                ascending=[False, False]
            )
            .head(int(kuota))
            .copy()
        )

        tabel_aman(
            calon,
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Skor_Pakar",
                "Kategori_Fuzzy"
            ]
        )

        if st.button("Simpan Nominasi ke Database"):

            conn = koneksi_db()

            conn.execute("DELETE FROM calon_penerima")

            for _, baris in calon.iterrows():

                conn.execute("""
                    INSERT INTO calon_penerima (
                        No_Pendaftaran,
                        Indeks_Fuzzy,
                        Skor_Pakar,
                        Kategori_Fuzzy,
                        Peringkat,
                        Waktu_Nominasi
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    str(baris["No_Pendaftaran"]),
                    float(baris["Indeks_Fuzzy"]),
                    float(baris["Skor_Pakar"]),
                    str(baris["Kategori_Fuzzy"]),
                    int(baris["Peringkat"]),
                    waktu_sekarang()
                ))

            conn.commit()
            conn.close()

            simpan_audit(
                "SIMPAN NOMINASI",
                "OPERATOR",
                f"{len(calon)} kandidat masuk nominasi."
            )

            st.success("Nominasi berhasil disimpan.")


# =========================================================
# 11. PORTAL ADMIN
# =========================================================

elif portal == "Admin":

    st.header("⚙️ Portal Administrator")

    tab_batch, tab_aturan, tab_backup, tab_audit, tab_sk = st.tabs([
        "Batch Re-Evaluation",
        "Editor Aturan",
        "Backup",
        "Audit Trail",
        "Penerbitan SK"
    ])

    # -----------------------------------------------------
    # 11A. BATCH RE-EVALUATION
    # -----------------------------------------------------

    with tab_batch:

        st.subheader("Batch Re-Evaluation")

        st.write(
            "Hitung ulang seluruh kandidat berdasarkan aturan FDSS "
            "dan konfigurasi terbaru."
        )

        st.metric("Jumlah Data", len(df_mentah))

        if st.button(
            "Jalankan Evaluasi Ulang Seluruh Kandidat",
            key="jalankan_batch"
        ):

            try:

                with st.spinner("Sedang menghitung ulang seluruh kandidat..."):

                    with open(FILE_CONFIG, "r", encoding="utf-8") as f:
                        cfg_batch = json.load(f)

                    hasil_baru = evaluasi_dataframe(
                        df_mentah.copy(),
                        cfg_batch
                    )

                    simpan_hasil_evaluasi(hasil_baru)

                    df = hasil_baru

                    simpan_audit(
                        "BATCH RE-EVALUATION",
                        "ADMIN",
                        f"{len(hasil_baru)} kandidat dihitung ulang."
                    )

                st.success(
                    f"Evaluasi ulang berhasil untuk {len(hasil_baru)} kandidat."
                )

                tabel_aman(
                    hasil_baru,
                    [
                        "No_Pendaftaran",
                        "Status_Administrasi",
                        "Indeks_Fuzzy",
                        "Skor_Pakar",
                        "Kategori_Fuzzy",
                        "Peringkat"
                    ]
                )

            except Exception as e:
                st.error(f"Evaluasi ulang gagal: {e}")

        st.divider()

        a, b, c = st.columns(3)

        a.metric("Total Kandidat", len(df))
        b.metric("Lolos Administrasi", int((~status_admin(df)).sum()))
        c.metric("Gugur Administratif", int(status_admin(df).sum()))

    # -----------------------------------------------------
    # 11B. EDITOR ATURAN
    # -----------------------------------------------------

    with tab_aturan:

        st.subheader("Editor Bobot Prioritas FDSS")

        with open(FILE_CONFIG, "r", encoding="utf-8") as f:
            config = json.load(f)

        bobot = config.get("bobot_prioritas_umum", {})

        with st.form("form_editor_bobot"):

            st.write("Ubah nilai bobot prioritas.")

            col1, col2, col3 = st.columns(3)

            with col1:
                p1 = st.number_input(
                    "Bobot P1", 0, 100,
                    int(bobot.get("P1", 30))
                )
                p2 = st.number_input(
                    "Bobot P2", 0, 100,
                    int(bobot.get("P2", 25))
                )

            with col2:
                p3 = st.number_input(
                    "Bobot P3", 0, 100,
                    int(bobot.get("P3", 20))
                )
                p4 = st.number_input(
                    "Bobot P4", 0, 100,
                    int(bobot.get("P4", 15))
                )

            with col3:
                p5 = st.number_input(
                    "Bobot P5", 0, 100,
                    int(bobot.get("P5", 10))
                )
                p6 = st.number_input(
                    "Bobot P6", 0, 100,
                    int(bobot.get("P6", 5))
                )

            simpan_aturan = st.form_submit_button(
                "Simpan Aturan"
            )

        if simpan_aturan:

            config["bobot_prioritas_umum"] = {
                "P1": p1,
                "P2": p2,
                "P3": p3,
                "P4": p4,
                "P5": p5,
                "P6": p6
            }

            config["last_updated"] = waktu_sekarang()

            nama_backup = os.path.join(
                FOLDER_BACKUP,
                "rules_config_backup_" +
                datetime.now().strftime("%Y%m%d_%H%M%S") +
                ".json"
            )

            with open(FILE_CONFIG, "r", encoding="utf-8") as f:
                config_lama = json.load(f)

            with open(nama_backup, "w", encoding="utf-8") as f:
                json.dump(
                    config_lama,
                    f,
                    indent=4,
                    ensure_ascii=False
                )

            with open(FILE_CONFIG, "w", encoding="utf-8") as f:
                json.dump(
                    config,
                    f,
                    indent=4,
                    ensure_ascii=False
                )

            simpan_audit(
                "PERUBAHAN ATURAN",
                "ADMIN",
                "Bobot prioritas diperbarui."
            )

            st.success("Aturan berhasil disimpan dan backup dibuat.")
            st.rerun()

        st.divider()
        st.subheader("Konfigurasi Aktif")
        st.json(config)

    # -----------------------------------------------------
    # 11C. BACKUP
    # -----------------------------------------------------

    with tab_backup:

        st.subheader("Backup Database dan Konfigurasi")

        if st.button("Buat Backup Database"):

            try:
                hasil_backup = backup_database()

                with open(hasil_backup, "rb") as f:
                    st.download_button(
                        "Unduh Backup Database",
                        data=f.read(),
                        file_name=os.path.basename(hasil_backup),
                        mime="application/octet-stream"
                    )

                simpan_audit(
                    "BACKUP DATABASE",
                    "ADMIN",
                    os.path.basename(hasil_backup)
                )

                st.success("Backup database berhasil dibuat.")

            except Exception as e:
                st.error(f"Backup gagal: {e}")

        st.divider()

        st.write("File backup yang tersedia:")

        daftar_backup = sorted(
            os.listdir(FOLDER_BACKUP),
            reverse=True
        )

        if daftar_backup:
            st.write(daftar_backup)
        else:
            st.info("Belum ada file backup.")

    # -----------------------------------------------------
    # 11D. AUDIT TRAIL
    # -----------------------------------------------------

    with tab_audit:

        st.subheader("Riwayat Aktivitas Sistem")

        conn = koneksi_db()

        audit = pd.read_sql_query("""
            SELECT
                waktu,
                aktivitas,
                pengguna,
                keterangan
            FROM audit_trail
            ORDER BY id DESC
        """, conn)

        conn.close()

        if not audit.empty:
            st.dataframe(
                audit,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("Belum terdapat aktivitas yang tercatat.")

    # -----------------------------------------------------
    # 11E. PENERBITAN SK
    # -----------------------------------------------------

    with tab_sk:

        st.subheader("Penerbitan SK Penerima KIP Kuliah")

        kuota_sk = st.number_input(
            "Jumlah penerima yang ditetapkan",
            min_value=1,
            max_value=max(1, len(df)),
            value=min(20, max(1, len(df))),
            step=1,
            key="kuota_sk"
        )

        kandidat_sk = (
            daftar_valid(df)
            .sort_values(
                ["Indeks_Fuzzy", "Skor_Pakar"],
                ascending=[False, False]
            )
            .head(int(kuota_sk))
            .copy()
        )

        tabel_aman(
            kandidat_sk,
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Kategori_Fuzzy"
            ]
        )

        nomor_sk = st.text_input("Nomor SK Penetapan")

        if st.button("Terbitkan SK Penerima"):

            if not nomor_sk.strip():
                st.warning("Nomor SK wajib diisi.")

            elif kandidat_sk.empty:
                st.warning("Tidak ada kandidat yang dapat ditetapkan.")

            else:

                conn = koneksi_db()

                conn.execute("DELETE FROM penetapan_final")

                for _, baris in kandidat_sk.iterrows():

                    conn.execute("""
                        INSERT INTO penetapan_final (
                            No_Pendaftaran,
                            Nomor_SK,
                            Indeks_Fuzzy,
                            Kategori_Fuzzy,
                            Peringkat,
                            Tanggal_Penetapan
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        str(baris["No_Pendaftaran"]),
                        nomor_sk.strip(),
                        float(baris["Indeks_Fuzzy"]),
                        str(baris["Kategori_Fuzzy"]),
                        int(baris["Peringkat"]),
                        datetime.now().strftime("%Y-%m-%d")
                    ))

                conn.commit()
                conn.close()

                simpan_audit(
                    "PENERBITAN SK",
                    "ADMIN",
                    f"SK {nomor_sk} untuk {len(kandidat_sk)} kandidat."
                )

                st.success(
                    f"SK {nomor_sk} berhasil diterbitkan untuk "
                    f"{len(kandidat_sk)} kandidat."
                )


# =========================================================
# 12. ANALISIS SENSITIVITAS DAN PERBANDINGAN METODE
# =========================================================

st.divider()
st.header("📊 Analisis dan Evaluasi Metode FDSS")

try:

    hasil_baseline, hasil_ekonomi, hasil_jarak = analisis_sensitivitas(
        df_mentah.copy(),
        rules_config
    )

    perbandingan_sensitivitas, ringkasan_spearman = (
        ringkasan_sensitivitas(
            hasil_baseline,
            hasil_ekonomi,
            hasil_jarak
        )
    )

    hasil_saw = evaluasi_saw(hasil_baseline)

    # -----------------------------------------------------
    # 12A. RINGKASAN KORELASI
    # -----------------------------------------------------

    st.subheader("Korelasi Peringkat Spearman")

    st.dataframe(
        ringkasan_spearman,
        use_container_width=True,
        hide_index=True
    )

    # -----------------------------------------------------
    # 12B. TOP 10 TIGA SKENARIO
    # -----------------------------------------------------

    st.subheader("Perbandingan Tiga Skenario Sensitivitas")

    tab1, tab2, tab3 = st.tabs([
        "Baseline",
        "Afirmasi Ekonomi",
        "Afirmasi Wilayah Terpencil"
    ])


    with tab1:
        tabel_aman(
            hasil_baseline[
                hasil_baseline["Peringkat"] <= 10
            ].sort_values("Peringkat"),
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Kategori_Fuzzy"
            ]
        )

    with tab2:
        tabel_aman(
            hasil_ekonomi[
                hasil_ekonomi["Peringkat"] <= 10
            ].sort_values("Peringkat"),
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Kategori_Fuzzy"
            ]
        )

    with tab3:
        tabel_aman(
            hasil_jarak[
                hasil_jarak["Peringkat"] <= 10
            ].sort_values("Peringkat"),
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Kategori_Fuzzy"
            ]
        )

    st.subheader("Perubahan Peringkat Antar Skenario")

    st.dataframe(
        perbandingan_sensitivitas,
        use_container_width=True,
        hide_index=True
    )

    # -----------------------------------------------------
    # 12C. PERBANDINGAN FDSS DAN SAW
    # -----------------------------------------------------

    st.divider()
    st.subheader("Perbandingan FDSS dan SAW")

    tab_fdss, tab_saw = st.tabs([
        "Top 10 FDSS",
        "Top 10 SAW"
    ])

    with tab_fdss:
        top10_fdss = hasil_baseline[
            hasil_baseline["Peringkat"] <= 10
        ].sort_values("Peringkat")

        tabel_aman(
            top10_fdss,
            [
                "Peringkat",
                "No_Pendaftaran",
                "Indeks_Fuzzy",
                "Skor_Pakar"
            ]
        )

    with tab_saw:
        top10_saw = hasil_saw[
            hasil_saw["Peringkat_SAW"] <= 10
        ].sort_values("Peringkat_SAW")

        tabel_aman(
            top10_saw,
            [
                "Peringkat_SAW",
                "No_Pendaftaran",
                "Skor_SAW"
            ]
        )

    # -----------------------------------------------------
    # 12D. RANK REVERSAL
    # -----------------------------------------------------

    st.subheader("Analisis Rank Reversal")

    kolom_fdss = [
        "No_Pendaftaran",
        "Peringkat"
    ]

    kolom_saw = [
        "No_Pendaftaran",
        "Peringkat_SAW"
    ]

    perbandingan = hasil_baseline[kolom_fdss].merge(
        hasil_saw[kolom_saw],
        on="No_Pendaftaran",
        how="inner"
    )

    perbandingan = perbandingan.dropna(
        subset=["Peringkat", "Peringkat_SAW"]
    )

    perbandingan["Peringkatan_FDSS"] = (
        perbandingan["Peringkat"].rank(
            method="min",
            ascending=True
        )
    )

    perbandingan["Peringkatan_SAW"] = (
        perbandingan["Peringkat_SAW"].rank(
            method="min",
            ascending=True
        )
    )

    perbandingan["Selisih_Peringkat"] = (
        perbandingan["Peringkat_SAW"]
        - perbandingan["Peringkat"]
    )

    perbandingan = perbandingan.sort_values(
        "Selisih_Peringkat",
        key=lambda x: x.abs(),
        ascending=False
    )

    st.dataframe(
        perbandingan,
        use_container_width=True,
        hide_index=True
    )

    # Hitung pasangan kandidat yang urutannya berbalik.
    data_rank = perbandingan.reset_index(drop=True)
    jumlah_reversal = 0

    for i in range(len(data_rank)):
        for j in range(i + 1, len(data_rank)):

            a = data_rank.iloc[i]
            b = data_rank.iloc[j]

            beda_fdss = a["Peringkat"] - b["Peringkat"]
            beda_saw = a["Peringkat_SAW"] - b["Peringkat_SAW"]

            if beda_fdss * beda_saw < 0:
                jumlah_reversal += 1

    st.metric(
        "Jumlah Pasangan Rank Reversal",
        jumlah_reversal
    )

    st.caption(
        "Rank reversal dihitung sebagai jumlah pasangan kandidat "
        "yang urutannya berbeda antara FDSS dan SAW."
    )

    st.info(
        "FDSS menggunakan inferensi fuzzy dan defuzzifikasi centroid "
        "untuk mengolah derajat kelayakan. SAW menggunakan penjumlahan "
        "berbobot secara linear. Perbedaan pendekatan dapat menghasilkan "
        "perubahan urutan kandidat."
    )

except Exception as e:
    st.error(
        "Analisis sensitivitas atau perbandingan metode belum dapat "
        f"ditampilkan: {e}"
    )


# =========================================================
# 13. FOOTER
# =========================================================

st.divider()

st.caption(
    "FDSS KIP Kuliah | Universitas Lembah Dempo | "
    "UAS Capstone Project | Sistem Pendukung Keputusan"
)

st.caption(
    "Hasil sistem merupakan rekomendasi pendukung keputusan. "
    "Penetapan akhir tetap memerlukan verifikasi dan kebijakan institusi."
)
