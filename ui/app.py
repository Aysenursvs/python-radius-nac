import streamlit as st
import requests
import os

# API konteynerimizin Docker ağındaki adresi
API_URL = os.getenv("API_URL", "http://api:8000")

st.set_page_config(page_title="NAC Yönetim Paneli", page_icon="🛡️", layout="wide")

st.title("🛡️ NAC Yönetim ve İzleme Paneli (SOC Dashboard)")
st.markdown("---")

# Sol Menü (Sidebar)
st.sidebar.header("Menü")
menu = st.sidebar.radio(
    "İşlemler", 
    ["Sistemdeki Kullanıcılar", "Yeni Kullanıcı Ekle", "Aktif Oturumlar (Redis)", "Brute-Force Testi"]
)

if menu == "Sistemdeki Kullanıcılar":
    st.subheader("👥 Kayıtlı Kullanıcılar ve Ağ Durumları")
    try:
        response = requests.get(f"{API_URL}/users")
        if response.status_code == 200:
            data = response.json()
            users = data.get("users", [])
            if users:
                st.table(users)
            else:
                st.info("Sistemde henüz kayıtlı kullanıcı yok.")
        else:
            st.error("API'den veri alınamadı.")
    except Exception as e:
        st.error(f"API Bağlantı Hatası: {e}")

elif menu == "Yeni Kullanıcı Ekle":
    st.subheader("➕ Yeni Kullanıcı Kaydı (RBAC Mimarisi)")
    st.write("Sisteme eklenecek kullanıcıların VLAN atamaları gruplarına göre otomatik yapılır.")
    
    with st.form("add_user_form"):
        username = st.text_input("Kullanıcı Adı")
        password = st.text_input("Şifre", type="password")
        # Senaryomuzdaki VLAN grupları
        groupname = st.selectbox("Erişim Grubu", ["Students (VLAN 30)", "Academics (VLAN 20)", "IT_Admin (VLAN 10)"])
        submit = st.form_submit_button("Kullanıcıyı Kaydet")

        if submit:
            # Sadece grup adını yollamak için parantez içini kırpıyoruz
            clean_groupname = groupname.split(" ")[0] 
            payload = {"username": username, "password": password, "groupname": clean_groupname}
            
            try:
                res = requests.post(f"{API_URL}/users", json=payload)
                if res.status_code == 200:
                    st.success(f"✅ Başarılı! {username}, {clean_groupname} grubuna eklendi.")
                else:
                    st.error(f"Hata: {res.json().get('detail', 'Bilinmeyen hata')}")
            except Exception as e:
                st.error(f"API Bağlantı Hatası: {e}")

elif menu == "Aktif Oturumlar (Redis)":
    st.subheader("🟢 Anlık Aktif Oturumlar (Live Monitor)")
    st.write("Şu an ağda (ONLINE) olan kullanıcılar Redis üzerinden anlık listelenmektedir.")
    try:
        response = requests.get(f"{API_URL}/sessions/active")
        if response.status_code == 200:
            data = response.json()
            sessions = data.get("sessions", [])
            if sessions:
                st.table(sessions)
            else:
                st.info("Şu an ağda aktif kullanıcı bulunmuyor.")
        else:
            st.error("API'den veri alınamadı.")
    except Exception as e:
        st.error(f"API Bağlantı Hatası: {e}")

elif menu == "Brute-Force Testi":
    st.subheader("🔐 RADIUS Kimlik Doğrulama ve Rate Limit Testi")
    st.write("Bu araç, FreeRADIUS'tan gelen paketleri simüle eder. Arka arkaya yanlış şifre deneyerek Rate-Limit kalkanını test edebilirsiniz.")
    
    with st.form("auth_test_form"):
        test_user = st.text_input("Test Kullanıcı Adı")
        test_pass = st.text_input("Test Şifresi", type="password")
        test_submit = st.form_submit_button("Ağa Giriş Yap (Simüle Et)")
        
        if test_submit:
            payload = {
                "User-Name": {"value": [test_user]},
                "User-Password": {"value": [test_pass]}
            }
            try:
                res = requests.post(f"{API_URL}/auth", json=payload)
                if res.status_code == 200:
                    st.success("🟢 ACCESS-ACCEPT: Şifre doğru, port açıldı!")
                elif res.status_code == 429:
                    st.error("⏳ RATE LIMIT: Brute-Force algılandı! Sistem bu kullanıcıyı 1 dakikalığına kilitledi.")
                else:
                    st.warning("🔴 ACCESS-REJECT: Şifre yanlış veya kullanıcı bulunamadı!")
            except Exception as e:
                st.error(f"API Bağlantı Hatası: {e}")