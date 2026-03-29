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
def get_users(db=Depends(get_db)):
    cursor = db.cursor()
    # SQL JOIN ile hem kullanıcı adını hem de grubunu tek seferde çekiyoruz
    cursor.execute('''
        SELECT c.username, g.groupname 
        FROM radcheck c 
        LEFT JOIN radusergroup g ON c.username = g.username 
        WHERE c.attribute = 'SHA256-Password'
    ''')
    
    users = [{"username": row[0], "groupname": row[1]} for row in cursor.fetchall()]
    return {"total_users": len(users), "users": users}

@app.post("/auth")
def authenticate_user(payload: dict = Body(...), db=Depends(get_db)):
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]
    raw_password = payload.get("User-Password", {}).get("value", [""])[0]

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
def accounting_user(payload: dict = Body(...), db=Depends(get_db), redis_client=Depends(get_redis)):
    acct_username = payload.get("User-Name", {}).get("value", [""])[0]
    status_type = payload.get("Acct-Status-Type", {}).get("value", [""])[0]
    session_id = payload.get("Acct-Session-Id", {}).get("value", [""])[0]
    nas_ip = payload.get("NAS-IP-Address", {}).get("value", ["127.0.0.1"])[0] 

    cursor = db.cursor()

    if status_type == "Start":
        cursor.execute(
            "INSERT INTO radacct (username, acctsessionid, acctstarttime, nasipaddress) VALUES (%s, %s, NOW(), %s)", 
            (acct_username, session_id, nas_ip)
        )
        redis_client.set(f"session:{session_id}", acct_username)
    elif status_type == "Stop":
        cursor.execute(
            "UPDATE radacct SET acctstoptime=NOW() WHERE acctsessionid=%s", 
            (session_id,)
        )
        redis_client.delete(f"session:{session_id}")

    db.commit()
    return {"status": "success"}