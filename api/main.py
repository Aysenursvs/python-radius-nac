from fastapi import FastAPI, Depends, Body, HTTPException
from pydantic import BaseModel
import os
import psycopg2
import hashlib
import redis



class AuthRequest(BaseModel):
    username: str
    password: str

class AuthorizeRequest(BaseModel):
    username: str

class AccountingRequest(BaseModel):
    username: str
    session_id: str
    status_type: str

class UserCreate(BaseModel):
    username: str
    password: str
    groupname: str  # IT_Admin, Academics veya Students



app = FastAPI()

def get_db():
    # 1. Establish connection 
    conn = psycopg2.connect(
        host="postgres",
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )
    
    try:
        # 2. Pass connection to endpoint
        yield conn
    finally:
        # 3. Close connection SAFELY when done
        conn.close()
        
def get_redis():
    r = redis.Redis(host="redis", port=6379, db=0, decode_responses=True)
    try:
        yield r
    finally:
        r.close()


@app.get("/")
def read_root():
    return {"message": "NAC System API is working!"}

@app.post("/users")
def create_user(user: UserCreate, db=Depends(get_db)):
    # 1. Şifreyi anında hash'liyoruz (Güvenlik!)
    password_hash = hashlib.sha256(user.password.encode()).hexdigest()
    cursor = db.cursor()
    
    try:
        # 2. Şifreyi radcheck tablosuna yaz
        cursor.execute(
            "INSERT INTO radcheck (username, attribute, op, value) VALUES (%s, 'SHA256-Password', ':=', %s)",
            (user.username, password_hash)
        )
        
        # 3. Kullanıcının grubunu radusergroup tablosuna yaz
        cursor.execute(
            "INSERT INTO radusergroup (username, groupname, priority) VALUES (%s, %s, 1)",
            (user.username, user.groupname)
        )
        
        db.commit() # Değişiklikleri onayla
        return {"message": f"Kayıt Başarılı: {user.username}, {user.groupname} grubuna eklendi."}
        
    except Exception as e:
        db.rollback() # Hata çıkarsa işlemi geri al (Veritabanı çökmesin)
        raise HTTPException(status_code=400, detail=f"Kullanıcı eklenemedi (Belki zaten vardır?): {str(e)}")
    
@app.get("/users")
def get_users(db=Depends(get_db), redis_client=Depends(get_redis)):
    cursor = db.cursor()
    # 1. POSTGRES: Kayıtlı kullanıcıları ve gruplarını çek
    cursor.execute('''
        SELECT c.username, g.groupname 
        FROM radcheck c 
        LEFT JOIN radusergroup g ON c.username = g.username 
        WHERE c.attribute = 'SHA256-Password'
    ''')
    
    users = []
    
    # 2. REDİS: Her bir kullanıcı için anlık durumu kontrol et
    for row in cursor.fetchall():
        username = row[0]
        groupname = row[1]
        
        # Redis'te "session:kullanici_adi" diye bir anahtar var mı bakıyoruz
        # Eğer varsa bize IP adresini (veya ONLINE yazısını) döner, yoksa None döner.
        is_active = redis_client.get(f"session:{username}")
        
        status = "ONLINE" if is_active else "OFFLINE"
        
        users.append({
            "username": username,
            "groupname": groupname,
            "status": status
        })
    
    return {"total_users": len(users), "users": users}

@app.post("/auth")
def authenticate_user(payload: dict = Body(...), db=Depends(get_db), redis_client=Depends(get_redis)):
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]
    raw_password = payload.get("User-Password", {}).get("value", [""])[0]

    print(f"\n--- YENİ GİRİŞ DENEMESİ ---")
    print(f"Kullanıcı: {coming_username}")
    
    # --- RATE LIMITING (KORUMA KALKANI) BAŞLANGICI ---
    rate_key = f"rate_limit:{coming_username}"
    # Kullanıcının deneme sayısını 1 artır (Yoksa 1 yapar)
    current_attempts = redis_client.incr(rate_key)
    
    # Eğer ilk denemesiyse, sayacın ömrünü 60 saniye yap (1 dakikalık pencere)
    if current_attempts == 1:
        redis_client.expire(rate_key, 60)
        
    if current_attempts > 3:
        print(f"GÜVENLİK UYARISI: {coming_username} için Rate Limit aşıldı! (Brute-Force girişimi)")
        raise HTTPException(status_code=429, detail="Çok fazla giriş denemesi. Lütfen 1 dakika bekleyin.")
    # --- RATE LIMITING BİTİŞİ ---

    coming_password_hash = hashlib.sha256(raw_password.encode()).hexdigest()

    print(f"\n--- NEW LOGIN ATTEMPT ---")
    print(f"Incoming Username: {coming_username}")
    print(f"Incoming Password: {raw_password}")

    cursor = db.cursor()
    cursor.execute("SELECT value FROM radcheck WHERE username = %s AND attribute = 'SHA256-Password'", (coming_username,))
    result = cursor.fetchone()

    if result is None:
        print("ERROR: User not found in database!")
        # Raise error (FreeRADIUS will see this and reject)
        raise HTTPException(status_code=401, detail="User not found")

    db_hash = result[0]

    if db_hash == coming_password_hash:
        print("RESULT: Match successful! Access granted.")
        # Return empty dict (FreeRADIUS sees 200 OK and accepts)
        return {} 
    else:
        print("RESULT: Hashes DO NOT MATCH! Access denied.")
        # Raise error (FreeRADIUS will see this and reject)
        raise HTTPException(status_code=401, detail="Incorrect password")

@app.post("/authorize")
def authorize_user(payload: dict = Body(...), db=Depends(get_db)):
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]

    cursor = db.cursor()
    
    # 1. Önce adamın grubunu bul
    cursor.execute("SELECT groupname FROM radusergroup WHERE username = %s", (coming_username,))
    group_result = cursor.fetchone()
    
    if not group_result:
        return {} # Grubu yoksa standart ağa atılır

    user_group = group_result[0]
    
    # 2. O grubun VLAN kurallarını (radgroupreply) çek
    cursor.execute("SELECT attribute, value FROM radgroupreply WHERE groupname = %s", (user_group,))
    group_rules = cursor.fetchall()

    # 3. FreeRADIUS'un anlayacağı formata (JSON) çevir
    response_data = {}
    for rule in group_rules:
        attribute_name = rule[0]
        attribute_value = rule[1]
        response_data[attribute_name] = attribute_value

    response_data["control:Auth-Type"] = "rest"

    print(f"\n--- YETKİLENDİRME ---")
    print(f"Kullanıcı: {coming_username} | Grup: {user_group}")
    print(f"Atanan Kurallar: {response_data}")

    return response_data


@app.post("/accounting")
def accounting(payload: dict = Body(...), db=Depends(get_db), redis_client=Depends(get_redis)):
    # Switch'ten gelen verileri ayıklıyoruz
    username = payload.get("User-Name", {}).get("value", [""])[0]
    status_type = payload.get("Acct-Status-Type", {}).get("value", [""])[0]
    session_id = payload.get("Acct-Session-Id", {}).get("value", [""])[0]
    nas_ip = payload.get("NAS-IP-Address", {}).get("value", [""])[0]
    
    # Oturum süresi ve Veri miktarları (Eğer paket Stop veya Interim ise gelir, yoksa 0 olur)
    session_time = payload.get("Acct-Session-Time", {}).get("value", [0])[0]
    input_octets = payload.get("Acct-Input-Octets", {}).get("value", [0])[0]
    output_octets = payload.get("Acct-Output-Octets", {}).get("value", [0])[0]

    print(f"\n--- YENİ LOG (ACCOUNTING) ---")
    print(f"Kullanıcı: {username} | Durum: {status_type} | Süre: {session_time}sn")
    print(f"Veri: İndirilen {input_octets} bytes / Yüklenen {output_octets} bytes")

    cursor = db.cursor()

    try:
        if status_type == "Start":
            # 1. REDİS: Kullanıcıyı anlık olarak "ONLINE" yap
            redis_client.set(f"session:{username}", nas_ip, ex=86400) 
            
            # 2. POSTGRES: Veritabanına yeni oturum kaydı (Arşiv) aç
            cursor.execute("""
                INSERT INTO radacct (username, acctsessionid, nasipaddress, acctstarttime)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            """, (username, session_id, nas_ip))
            
        elif status_type == "Interim-Update":
            # 1. REDİS: Kullanıcının online kalma süresini tazele
            redis_client.expire(f"session:{username}", 86400)
            
            # 2. POSTGRES: Adam hala içeride, kullandığı veri miktarını (Octets) güncelle
            cursor.execute("""
                UPDATE radacct 
                SET acctupdatetime = CURRENT_TIMESTAMP,
                    acctsessiontime = %s,
                    acctinputoctets = %s,
                    acctoutputoctets = %s
                WHERE acctsessionid = %s AND username = %s
            """, (session_time, input_octets, output_octets, session_id, username))
            
        elif status_type == "Stop":
            # 1. REDİS: Kullanıcı ağdan çıktı, anlık listeden sil
            redis_client.delete(f"session:{username}")
            
            # 2. POSTGRES: Oturumu tamamen kapat ve final verilerini yaz
            cursor.execute("""
                UPDATE radacct 
                SET acctstoptime = CURRENT_TIMESTAMP,
                    acctsessiontime = %s,
                    acctinputoctets = %s,
                    acctoutputoctets = %s
                WHERE acctsessionid = %s AND username = %s
            """, (session_time, input_octets, output_octets, session_id, username))

        db.commit() # Veritabanı işlemlerini onayla ve kaydet
        return {"message": "Log başarıyla işlendi", "REST-HTTP-Status-Code": "200"}

    except Exception as e:
        db.rollback() # Hata olursa veritabanını korumak için işlemi geri al
        print(f"Log İşleme Hatası: {e}")
        return {"message": "Log islenemedi", "REST-HTTP-Status-Code": "500"}
    
@app.get("/sessions/active")
def get_active_sessions(redis_client=Depends(get_redis)):
    # Redis'te "session:" ile başlayan tüm anahtarları bul
    active_keys = redis_client.keys("session:*")
    
    sessions = []
    for key in active_keys:
        username = key.split(":")[1] # "session:ali" metninden "ali" kısmını ayır
        nas_ip = redis_client.get(key)
        sessions.append({"username": username, "nas_ip": nas_ip})
        
    return {"active_count": len(sessions), "sessions": sessions}