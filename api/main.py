from fastapi import FastAPI, Depends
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
def authenticate_user(auth_request: AuthRequest, db=Depends(get_db)):
    coming_username = auth_request.username
    coming_password_hash = hashlib.sha256(auth_request.password.encode()).hexdigest()

    cursor = db.cursor()
    cursor.execute("SELECT value FROM radcheck WHERE username = %s AND attribute = 'SHA256-Password'", (coming_username,))
    result = cursor.fetchone() #Retrieve first matched line

    if result is None: 
        return {"control:Auth-Type": "Reject"}


    if result[0] == coming_password_hash:
        return {"control:Auth-Type": "Accept"}
    else:
        return {"control:Auth-Type": "Reject"}
    

@app.post("/authorize")
def authorize_user(authorize_request: AuthorizeRequest, db=Depends(get_db)):
    username= authorize_request.username

    cursor = db.cursor()
    cursor.execute("SELECT groupname FROM radusergroup WHERE username = %s ", (username,))
    result = cursor.fetchone()

    if result is None:
        return {}

    groupname = result[0]

    if groupname is None:
        return {}
    else:
        cursor.execute("SELECT attribute, value FROM radgroupreply WHERE groupname = %s", (groupname,))
        group_attributes_results_list = cursor.fetchall()

    results_dict = dict(group_attributes_results_list)

    return results_dict


@app.post("/accounting")
def accounting_user(accounting_request: AccountingRequest, db=Depends(get_db), redis_client=Depends(get_redis)):
    acct_username = accounting_request.username
    status_type = accounting_request.status_type
    session_id = accounting_request.session_id

    cursor = db.cursor()
    nas_ip = "127.0.0.1"

    if status_type == "Start":
        cursor.execute("INSERT INTO radacct (username, acctsessionid, acctstarttime, nasipaddress) VALUES (%s, %s, NOW(), %s)", (acct_username, session_id, nas_ip))
        redis_client.set(f"session:{session_id}", acct_username)
    elif status_type == "Stop":
        cursor.execute("UPDATE radacct SET acctstoptime=NOW() WHERE acctsessionid=%s", (session_id,))
        redis_client.delete(f"session:{session_id}")
    
    db.commit()

    return {"status": "success"}