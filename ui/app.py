import streamlit as st
import requests
import os

"""
NAC (Network Access Control) Management and Monitoring Dashboard
A Streamlit-based web application that provides a comprehensive dashboard for managing
and monitoring network access control systems. The application communicates with a backend
API to manage users, sessions, authentication, and network accounting.
Features:
    - View registered users and their network status
    - Add new users with RBAC (Role-Based Access Control) group assignments
    - Monitor active sessions in real-time via Redis
    - Test RADIUS authentication with rate-limiting simulation
    - Simulate network connections and disconnections
Environment Variables:
    API_URL (str): The backend API URL. Defaults to "http://api:8000" if not set.
Main Sections:
    1. Sistemdeki Kullanıcılar (Registered Users):
       Displays a table of all registered users and their network status.
    2. Yeni Kullanıcı Ekle (Add New User):
       Allows adding new users with automatic VLAN assignment based on group membership.
       Supported groups: Students (VLAN 30), Academics (VLAN 20), IT_Admin (VLAN 10)
    3. Aktif Oturumlar (Active Sessions):
       Shows real-time active sessions currently connected to the network.
       Data is retrieved from Redis cache.
    4. Brute-Force Testi (Authentication Test):
       Tests RADIUS authentication and rate-limiting mechanisms.
       Simulates authentication attempts to validate security policies.
    5. Ağ Simülasyonu (Network Simulation):
       Simulates network switch events for user connection/disconnection.
       Generates accounting records with simulated data usage metrics.
"""

API_URL = os.getenv("API_URL", "http://api:8000")

st.set_page_config(page_title="NAC Yönetim Paneli", page_icon="🛡️", layout="wide")

st.title("🛡️ NAC Yönetim ve İzleme Paneli (SOC Dashboard)")
st.markdown("---")

# Left sidebar for navigation
st.sidebar.header("Menü")
menu = st.sidebar.radio(
    "İşlemler", 
    ["Sistemdeki Kullanıcılar", "Yeni Kullanıcı Ekle", "Aktif Oturumlar (Redis)", "Brute-Force Testi", "Ağ Simülasyonu (Start/Stop)"]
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
        # Group numbers at the scene: Students (VLAN 30), Academics (VLAN 20), IT_Admin (VLAN 10)
        groupname = st.selectbox("Erişim Grubu", ["Students (VLAN 30)", "Academics (VLAN 20)", "IT_Admin (VLAN 10)"])
        submit = st.form_submit_button("Kullanıcıyı Kaydet")

        if submit:
            # Remave the VLAN part from the group name to get the clean group name for API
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

elif menu == "Ağ Simülasyonu (Start/Stop)":
    st.subheader("🔌 Ağ Bağlantısı Simülasyonu (Accounting Testi)")
    st.write("Bu panel, kampüsteki Switch cihazının API'ye gönderdiği paketleri taklit eder. Terminal kullanmadan kullanıcıları ağa sokup (ONLINE) çıkarabilirsiniz (OFFLINE).")
    
    with st.form("accounting_form"):
        acc_user = st.text_input("Ağa Bağlanacak Kullanıcı Adı")
        action = st.radio("İşlem Seçimi", ["Start (Ağa Bağlan - ONLINE Yap)", "Stop (Ağdan Çık - OFFLINE Yap)"])
        acc_submit = st.form_submit_button("Simülasyonu Başlat")
        
        if acc_submit:
            # Set the Acct-Status-Type based on the selected action
            status_type = "Start" if "Start" in action else "Stop"
            
            # Create the payload with required attributes.
            payload = {
                "User-Name": {"value": [acc_user]},
                "Acct-Status-Type": {"value": [status_type]},
                "Acct-Session-Id": {"value": ["SESSION-UI-999"]},
                "NAS-IP-Address": {"value": ["10.0.1.50"]}
            }
            
            # If it's a Stop event, add additional attributes to simulate session duration and data usage
            if status_type == "Stop":
                payload["Acct-Session-Time"] = {"value": [1800]} # 30 dakika içeride kalmış gibi
                payload["Acct-Input-Octets"] = {"value": [2500000]} # 2.5 MB indirmiş
                payload["Acct-Output-Octets"] = {"value": [800000]}  # 800 KB yüklemiş
            
            try:
                res = requests.post(f"{API_URL}/accounting", json=payload)
                if res.status_code == 200:
                    if status_type == "Start":
                        st.success(f"🟢 Başarılı! Switch simülasyonu çalıştı. '{acc_user}' ağa bağlandı ve ONLINE olarak işaretlendi.")
                    else:
                        st.warning(f"🔴 Başarılı! Switch simülasyonu çalıştı. '{acc_user}' ağdan çıkarıldı, harcadığı veriler veritabanına loglandı.")
                else:
                    st.error(f"Hata oluştu. (Sistemde böyle bir kullanıcı olmayabilir veya API yanıt vermedi)")
            except Exception as e:
                st.error(f"API Bağlantı Hatası: {e}")