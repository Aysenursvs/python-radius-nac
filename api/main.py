from fastapi import FastAPI, Depends
from pydantic import BaseModel
import os
import psycopg2
import hashlib



class AuthRequest(BaseModel):
    username: str
    password: str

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

@app.get("/")
def read_root():
    return {"mesaj": "NAC System API is working!"}

@app.post("/auth")
def authenticate_user(auth_request: AuthRequest, db=Depends(get_db)):
    
    return {"status": "success", "message": "Auth rotasi calisiyor"}

@app.post("/authorize")
def authorize_user(authorize_request):
    return {"status": "success", "message": "Authorize rotasi calisiyor"}

@app.post("/accounting")
def accounting_user(accounting_request):
    return {"status": "success", "message": "Accounting rotasi calisiyor"}