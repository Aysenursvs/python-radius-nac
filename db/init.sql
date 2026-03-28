-- 1. Authentication Table (Username and Passwords)
CREATE TABLE radcheck (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '==',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radcheck_username ON radcheck(username, attribute);

-- 2. User-Specific Replies Table (For assigning custom IPs, etc.)
CREATE TABLE radreply (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '=',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radreply_username ON radreply(username, attribute);

-- 3. Group Attributes Table (VLAN assignments will be here)
CREATE TABLE radgroupreply (
    id serial PRIMARY KEY,
    groupname VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '=',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radgroupreply_groupname ON radgroupreply(groupname, attribute);

-- 4. User-to-Group Mapping Table (Who is admin, who is employee?)
CREATE TABLE radusergroup (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    groupname VARCHAR(64) NOT NULL DEFAULT '',
    priority integer NOT NULL DEFAULT 0
);
CREATE INDEX radusergroup_username ON radusergroup(username);

-- 5. Accounting and Log Table (Who stayed connected how long, how much data downloaded?)
CREATE TABLE radacct (
    radacctid bigserial PRIMARY KEY,
    acctsessionid VARCHAR(64) NOT NULL DEFAULT '',
    acctuniqueid VARCHAR(32) NOT NULL DEFAULT '',
    username VARCHAR(64) NOT NULL DEFAULT '',
    realm VARCHAR(64) DEFAULT '',
    nasipaddress inet NOT NULL,
    nasportid VARCHAR(32) DEFAULT NULL,
    nasporttype VARCHAR(32) DEFAULT NULL,
    acctstarttime timestamp with time zone NULL,
    acctupdatetime timestamp with time zone NULL,
    acctstoptime timestamp with time zone NULL,
    acctinterval integer NULL,
    acctsessiontime integer NULL,
    acctauthentic VARCHAR(32) DEFAULT NULL,
    connectinfo_start VARCHAR(128) DEFAULT NULL,
    connectinfo_stop VARCHAR(128) DEFAULT NULL,
    acctinputoctets bigint DEFAULT NULL,
    acctoutputoctets bigint DEFAULT NULL,
    calledstationid VARCHAR(50) NOT NULL DEFAULT '',
    callingstationid VARCHAR(50) NOT NULL DEFAULT '',
    acctterminatecause VARCHAR(32) NOT NULL DEFAULT '',
    servicetype VARCHAR(32) DEFAULT NULL,
    framedprotocol VARCHAR(32) DEFAULT NULL,
    framedipaddress inet NULL
);
CREATE INDEX radacct_active_session_idx ON radacct(acctsessionid, username, nasipaddress);
CREATE INDEX radacct_start_time_idx ON radacct(acctstarttime);

-- 1. USERS AND HASHED PASSWORDS (radcheck)
-- Note: '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92' is the SHA-256 hash of password '123456'.
INSERT INTO radcheck (username, attribute, op, value) VALUES 
('iyte_admin', 'SHA256-Password', ':=', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92'),
('soc_analyst', 'SHA256-Password', ':=', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92'),
('guest_device', 'SHA256-Password', ':=', '8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92');

-- 2. ASSIGN USERS TO GROUPS (radusergroup)
INSERT INTO radusergroup (username, groupname, priority) VALUES 
('iyte_admin', 'Management', 1),
('soc_analyst', 'BlueTeam', 1),
('guest_device', 'Guest', 1);

-- 3. VLAN ASSIGNMENTS TO GROUPS (radgroupreply)
-- In FreeRADIUS, assigning VLANs typically requires 3 standard parameters: Type, Medium-Type, and Group-Id (VLAN ID)

-- Management Group -> VLAN 10
INSERT INTO radgroupreply (groupname, attribute, op, value) VALUES 
('Management', 'Tunnel-Type', '=', '13'),
('Management', 'Tunnel-Medium-Type', '=', '6'),
('Management', 'Tunnel-Private-Group-Id', '=', '10');

-- Blue Team Group -> VLAN 20
INSERT INTO radgroupreply (groupname, attribute, op, value) VALUES 
('BlueTeam', 'Tunnel-Type', '=', '13'),
('BlueTeam', 'Tunnel-Medium-Type', '=', '6'),
('BlueTeam', 'Tunnel-Private-Group-Id', '=', '20');

-- Guest Group -> VLAN 30
INSERT INTO radgroupreply (groupname, attribute, op, value) VALUES 
('Guest', 'Tunnel-Type', '=', '13'),
('Guest', 'Tunnel-Medium-Type', '=', '6'),
('Guest', 'Tunnel-Private-Group-Id', '=', '30');