import streamlit as st
import pandas as pd
import os
import json
import matplotlib.pyplot as plt

st.set_page_config(
    page_title="FDSS KIP Kuliah",
    page_icon="🎓",
    layout="wide"
)

# ===== TEMA BIRU LANGIT =====
st.markdown("""
<style>
.stApp {
    background-color: #F2F9FF;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #8ED8FF, #D9F1FF);
}
[data-testid="stSidebar"] * {
    color: #123B5D !important;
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
    padding: 18px;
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

# ===== MEMUAT DATA =====
folder = os.path.dirname(__file__)
file_data = os.path.join(folder, "hasil_demo_streamlit.csv")
df = pd.read_csv(file_data)

df["Flag_Gugur"] = (
    df["Flag_Gugur"].astype(str).str.lower().isin(["true", "1", "yes"])
)

if "Peringkat" in df.columns:
    df["Peringkat"] = pd.to_numeric(df["Peringkat"], errors="coerce")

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

    st.divider()
        # ===== GRAFIK DISTRIBUSI KELAYAKAN =====
    st.divider()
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

# ===== PORTAL PENDAFTAR =====
elif portal == "Pendaftar":
    st.header("🔎 Portal Pendaftar")
    st.write("Periksa hasil penilaian menggunakan nomor pendaftaran.")

    nomor = st.text_input("Masukkan Nomor Pendaftaran", placeholder="Contoh: KIP2026-0015")

    if nomor:
        hasil = df[df["No_Pendaftaran"].astype(str).str.strip() == nomor.strip()]

           elif portal == "Pendaftar":
    st.header("🔎 Portal Pendaftar")
    st.write("Periksa hasil penilaian menggunakan nomor pendaftaran.")

    nomor = st.text_input(
        "Masukkan Nomor Pendaftaran",
        placeholder="Contoh: KIP2026-0015"
    )

    if nomor:
        hasil = df[
            df["No_Pendaftaran"].astype(str).str.strip() == nomor.strip()
        ]

        if not hasil.empty:
            data = hasil.iloc[0]
            st.success("Data pendaftar ditemukan!")

            st.markdown(f"""
            <div style="background:linear-gradient(135deg,#38BDF8,#0284C7);
            padding:25px;border-radius:18px;color:white;">
                <h2 style="color:white;">🎓 Hasil Seleksi KIP Kuliah</h2>
                <h3 style="color:white;">{data['No_Pendaftaran']}</h3>
                <p style="color:white;">Status: {data['Status_Administrasi']}</p>
            </div>
            """, unsafe_allow_html=True)

            a, b, c = st.columns(3)

            with a:
                peringkat = data["Peringkat"]
                st.metric("🏅 Peringkat", int(peringkat) if pd.notna(peringkat) else "-")

            with b:
                st.metric("📊 Indeks Fuzzy", round(float(data["Indeks_Fuzzy"]), 4))

            with c:
                st.metric("📌 Kategori", str(data["Kategori_Fuzzy"]))

            st.info("Data ini merupakan hasil simulasi akademik UAS.")

        else:
            st.warning("Nomor pendaftaran tidak ditemukan.")
# ===== PORTAL OPERATOR =====
elif portal == "Operator":
    st.header("🧑‍💻 Portal Operator")
    st.write("Pemantauan dan penyaringan data kandidat.")

    pilihan = st.selectbox(
        "Filter Status Administrasi",
        ["Semua", "LOLOS ADMINISTRASI", "GUGUR ADMINISTRATIF"]
    )

    if pilihan == "Semua":
        tampil = df.copy()
    else:
        tampil = df[df["Status_Administrasi"] == pilihan].copy()

    st.metric("Jumlah Data Ditampilkan", len(tampil))

    kolom = [
        c for c in [
            "No_Pendaftaran", "Status_Administrasi",
            "Indeks_Fuzzy", "Skor_Pakar",
            "Kategori_Fuzzy", "Peringkat"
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

# ===== PORTAL ADMIN =====
elif portal == "Admin":
    st.header("⚙️ Portal Administrator")
    st.write("Ringkasan data dan konfigurasi sistem.")

    a, b = st.columns(2)
    a.metric("Total Kandidat", len(df))
    b.metric("Jumlah Lolos Administrasi", int((~df["Flag_Gugur"]).sum()))

    st.divider()
    st.subheader("📁 Konfigurasi Aturan FDSS")

    file_config = os.path.join(folder, "rules_config.json")

    if os.path.exists(file_config):
        with open(file_config, encoding="utf-8") as f:
            config = json.load(f)
        st.json(config)
    else:
        st.warning("File konfigurasi tidak ditemukan.")

    st.subheader("📋 Data Hasil Penilaian")
    st.dataframe(df, use_container_width=True)

st.divider()
st.caption("FDSS KIP Kuliah | Universitas Lembah Dempo | Dataset simulasi UAS")
