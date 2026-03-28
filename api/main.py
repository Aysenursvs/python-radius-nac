from fastapi import FastAPI
from pydantic import BaseModel
import os
import psycopg2



class AuthRequest(BaseModel):
    username: str
    password: str

app = FastAPI()



@app.get("/")
def read_root():
    return {"mesaj": "NAC System API is working!"}

@app.post("/auth")
def authenticate_user(auth_request: AuthRequest):
    return {"status": "success", "message": "Auth rotasi calisiyor"}

@app.post("/authorize")
def authorize_user(authorize_request):
    return {"status": "success", "message": "Authorize rotasi calisiyor"}

@app.post("/accounting")
def accounting_user(accounting_request):
    return {"status": "success", "message": "Accounting rotasi calisiyor"}