from fastapi import FastAPI, Depends, Body, HTTPException
from pydantic import BaseModel
import os
import psycopg2
import hashlib
import redis

# --- DATA MODELS ---
class UserCreate(BaseModel):
    """Model for user registration requests"""
    username: str
    password: str
    groupname: str  # IT_Admin, Academics or Students

app = FastAPI()

# --- DATABASE & CACHE DEPENDENCIES ---
def get_db():
    """
    Dependency that manages PostgreSQL database connection lifecycle.
    Opens connection for each request and safely closes it after completion.
    """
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
    """
    Dependency that manages Redis connection for real-time session tracking.
    Handles connection lifecycle for each request.
    """
    r = redis.Redis(host="redis", port=6379, db=0, decode_responses=True)
    try:
        yield r
    finally:
        r.close()


# --- PUBLIC ENDPOINTS ---
@app.get("/")
def read_root():
    """Health check endpoint to verify API is running"""
    return {"message": "NAC System API is working!"}

@app.post("/users")
def create_user(user: UserCreate, db=Depends(get_db)):
    """
    Create a new user with hashed password and group assignment.
    Stores credentials in radcheck table and group membership in radusergroup table.
    """
    # 1. Hash password immediately (Security!)
    password_hash = hashlib.sha256(user.password.encode()).hexdigest()
    cursor = db.cursor()
    
    try:
        # 2. Write password hash to radcheck table
        cursor.execute(
            "INSERT INTO radcheck (username, attribute, op, value) VALUES (%s, 'SHA256-Password', ':=', %s)",
            (user.username, password_hash)
        )
        
        # 3. Write user group membership to radusergroup table
        cursor.execute(
            "INSERT INTO radusergroup (username, groupname, priority) VALUES (%s, %s, 1)",
            (user.username, user.groupname)
        )
        
        db.commit() # Confirm changes
        return {"message": f"Registration Successful: {user.username} added to {user.groupname} group."}
        
    except Exception as e:
        db.rollback() # Rollback transaction if error occurs (Database safety)
        raise HTTPException(status_code=400, detail=f"Could not add user (Maybe already exists?): {str(e)}")
    
@app.get("/users")
def get_users(db=Depends(get_db), redis_client=Depends(get_redis)):
    """
    Retrieve all registered users with their groups and current online status.
    Combines PostgreSQL user data with real-time Redis session status.
    """
    cursor = db.cursor()
    # 1. POSTGRES: Fetch registered users and groups
    cursor.execute('''
        SELECT c.username, g.groupname 
        FROM radcheck c 
        LEFT JOIN radusergroup g ON c.username = g.username 
        WHERE c.attribute = 'SHA256-Password'
    ''')
    
    users = []
    
    # 2. REDIS: Check real-time status for each user
    for row in cursor.fetchall():
        username = row[0]
        groupname = row[1]
        
        # Check if "session:username" key exists in Redis
        # If it exists, returns IP address (or ONLINE text), otherwise returns None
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
    """
    Authenticate user credentials against stored hash.
    Implements brute-force protection via rate limiting.
    Called by FreeRADIUS during Access-Request.
    """
    # Extract credentials from FreeRADIUS payload
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]
    raw_password = payload.get("User-Password", {}).get("value", [""])[0]

    print(f"\n--- NEW LOGIN ATTEMPT ---")
    print(f"User: {coming_username}")
    
    # --- RATE LIMITING (PROTECTION SHIELD) START ---
    # Prevents brute-force attacks by limiting login attempts
    rate_key = f"rate_limit:{coming_username}"
    # Increment user's attempt count (Sets to 1 if doesn't exist)
    current_attempts = redis_client.incr(rate_key)
    
    # If first attempt, set counter lifetime to 60 seconds (1 minute window)
    if current_attempts == 1:
        redis_client.expire(rate_key, 60)
        
    if current_attempts > 3:
        print(f"SECURITY WARNING: Rate limit exceeded for {coming_username}! (Brute-force attempt)")
        raise HTTPException(status_code=429, detail="Too many login attempts. Please wait 1 minute.")
    # --- RATE LIMITING END ---

    # Hash incoming password using same algorithm as stored hash
    coming_password_hash = hashlib.sha256(raw_password.encode()).hexdigest()

    print(f"\n--- NEW LOGIN ATTEMPT ---")
    print(f"Incoming Username: {coming_username}")
    print(f"Incoming Password: {raw_password}")

    # Query database for stored password hash
    cursor = db.cursor()
    cursor.execute("SELECT value FROM radcheck WHERE username = %s AND attribute = 'SHA256-Password'", (coming_username,))
    result = cursor.fetchone()

    if result is None:
        print("ERROR: User not found in database!")
        # Raise error (FreeRADIUS will see this and reject)
        raise HTTPException(status_code=401, detail="User not found")

    db_hash = result[0]

    # Compare hashes - if they match, authentication succeeds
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
    """
    Determine network access policies based on user's group membership.
    Fetches VLAN and other network attributes for the user's assigned group.
    Called by FreeRADIUS after successful authentication.
    """
    # Extract username from FreeRADIUS payload
    coming_username = payload.get("User-Name", {}).get("value", [""])[0]

    cursor = db.cursor()
    
    # 1. First find the user's group membership
    cursor.execute("SELECT groupname FROM radusergroup WHERE username = %s", (coming_username,))
    group_result = cursor.fetchone()
    
    if not group_result:
        return {} # If no group found, user gets standard network access

    user_group = group_result[0]
    
    # 2. Fetch network attributes for that group
    cursor.execute("SELECT attribute, value FROM radgroupreply WHERE groupname = %s", (user_group,))
    group_rules = cursor.fetchall()

    # 3. Convert to JSON format that FreeRADIUS understands
    response_data = {}
    for rule in group_rules:
        attribute_name = rule[0]
        attribute_value = rule[1]
        response_data[attribute_name] = attribute_value

    response_data["control:Auth-Type"] = "rest"

    print(f"\n--- AUTHORIZATION ---")
    print(f"User: {coming_username} | Group: {user_group}")
    print(f"Assigned Rules: {response_data}")

    return response_data


@app.post("/accounting")
def accounting(payload: dict = Body(...), db=Depends(get_db), redis_client=Depends(get_redis)):
    """
    Track user session lifecycle and data usage.
    Handles Start, Interim-Update, and Stop accounting messages from FreeRADIUS.
    Updates both real-time Redis cache and persistent PostgreSQL records.
    """
    # Extract session data from FreeRADIUS accounting packet
    username = payload.get("User-Name", {}).get("value", [""])[0]
    status_type = payload.get("Acct-Status-Type", {}).get("value", [""])[0]
    session_id = payload.get("Acct-Session-Id", {}).get("value", [""])[0]
    nas_ip = payload.get("NAS-IP-Address", {}).get("value", [""])[0]
    
    # Session time and data amounts (Available if packet is Stop or Interim, otherwise 0)
    session_time = payload.get("Acct-Session-Time", {}).get("value", [0])[0]
    input_octets = payload.get("Acct-Input-Octets", {}).get("value", [0])[0]
    output_octets = payload.get("Acct-Output-Octets", {}).get("value", [0])[0]

    print(f"\n--- NEW LOG (ACCOUNTING) ---")
    print(f"User: {username} | Status: {status_type} | Duration: {session_time}s")
    print(f"Data: Downloaded {input_octets} bytes / Uploaded {output_octets} bytes")

    cursor = db.cursor()

    try:
        if status_type == "Start":
            # 1. REDIS: Set user as "ONLINE" in real-time for active sessions list
            redis_client.set(f"session:{username}", nas_ip, ex=86400) 
            
            # 2. POSTGRES: Open new session record in database (Archive)
            cursor.execute("""
                INSERT INTO radacct (username, acctsessionid, nasipaddress, acctstarttime)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            """, (username, session_id, nas_ip))
            
        elif status_type == "Interim-Update":
            # 1. REDIS: Refresh user's online duration (extend session TTL)
            redis_client.expire(f"session:{username}", 86400)
            
            # 2. POSTGRES: User still connected, update data usage (Octets)
            cursor.execute("""
                UPDATE radacct 
                SET acctupdatetime = CURRENT_TIMESTAMP,
                    acctsessiontime = %s,
                    acctinputoctets = %s,
                    acctoutputoctets = %s
                WHERE acctsessionid = %s AND username = %s
            """, (session_time, input_octets, output_octets, session_id, username))
            
        elif status_type == "Stop":
            # 1. REDIS: User disconnected, remove from active sessions list
            redis_client.delete(f"session:{username}")
            
            # 2. POSTGRES: Close session and write final data totals
            cursor.execute("""
                UPDATE radacct 
                SET acctstoptime = CURRENT_TIMESTAMP,
                    acctsessiontime = %s,
                    acctinputoctets = %s,
                    acctoutputoctets = %s
                WHERE acctsessionid = %s AND username = %s
            """, (session_time, input_octets, output_octets, session_id, username))

        db.commit() # Confirm and save database transactions
        return {"message": "Log processed successfully", "REST-HTTP-Status-Code": "200"}

    except Exception as e:
        db.rollback() # Rollback transaction to protect database on error
        print(f"Log Processing Error: {e}")
        return {"message": "Log could not be processed", "REST-HTTP-Status-Code": "500"}
    
@app.get("/sessions/active")
def get_active_sessions(redis_client=Depends(get_redis)):
    """
    Retrieve all currently active user sessions from real-time cache.
    Returns username and NAS IP address for each active session.
    """
    # Find all keys starting with "session:" in Redis
    active_keys = redis_client.keys("session:*")
    
    sessions = []
    for key in active_keys:
        username = key.split(":")[1] # Extract "ali" from "session:ali"
        nas_ip = redis_client.get(key)
        sessions.append({"username": username, "nas_ip": nas_ip})
        
    return {"active_count": len(sessions), "sessions": sessions}