from fastapi import FastAPI, Depends, Body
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



app = FastAPI()

def get_db():
    # 1. Bağlantıyı kur (os.getenv'leri doğrudan burada kullanabilirsin)
    conn = psycopg2.connect(
        host="postgres",
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )
    
    try:
        # 2. Bağlantıyı endpoint'e teslim et
        yield conn
    finally:
        # 3. İşlem bitince bağlantıyı GÜVENLİ bir şekilde kapat
        conn.close()
        
def get_redis():
    r = redis.Redis(host="redis", port=6379, db=0, decode_responses=True)
    try:
        yield r
    finally:
        r.close()


@app.get("/")
def read_root():
    return {"mesaj": "NAC System API is working!"}

@app.post("/auth")
def authenticate_user(payload: dict = Body(...), db=Depends(get_db)):
    # FreeRADIUS'un karmaşık JSON yapısından verileri cımbızla çekiyoruz
    # payload.get("User-Name") deriz, yoksa boş döner. Sonra içindeki "value" listesinin 0. elemanını alırız.
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]
    raw_password = payload.get("User-Password", {}).get("value", [""])[0]

    coming_password_hash = hashlib.sha256(raw_password.encode()).hexdigest()

    cursor = db.cursor()
    cursor.execute("SELECT value FROM radcheck WHERE username = %s AND attribute = 'SHA256-Password'", (coming_username,))
    result = cursor.fetchone()

    if result is None: 
        return {"control:Auth-Type": "Reject"}

    if result[0] == coming_password_hash:
        return {"control:Auth-Type": "Accept"}
    else:
        return {"control:Auth-Type": "Reject"}

@app.post("/authorize")
def authorize_user(payload: dict = Body(...), db=Depends(get_db)):
    username = payload.get("User-Name", {}).get("value", [""])[0]

    cursor = db.cursor()
    cursor.execute("SELECT groupname FROM radusergroup WHERE username = %s ", (username,))
    result = cursor.fetchone()

    if result is None:
        return {}

    groupname = result[0]
    cursor.execute("SELECT attribute, value FROM radgroupreply WHERE groupname = %s", (groupname,))
    group_attributes_results_list = cursor.fetchall()

    result_dict = dict(group_attributes_results_list)
    result_dict["control:Auth-Type"] = "rest"

    return result_dict

@app.post("/accounting")
def accounting_user(payload: dict = Body(...), db=Depends(get_db), redis_client=Depends(get_redis)):
    acct_username = payload.get("User-Name", {}).get("value", [""])[0]
    status_type = payload.get("Acct-Status-Type", {}).get("value", [""])[0]
    session_id = payload.get("Acct-Session-Id", {}).get("value", [""])[0]
    
    # Harika Haber: Artık sahte IP yerine Switch'in GERÇEK IP'sini FreeRADIUS'tan çekiyoruz!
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