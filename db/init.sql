-- 1. Kimlik Doğrulama Tablosu (Kullanıcı Adı ve Şifreler)
CREATE TABLE radcheck (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '==',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radcheck_username ON radcheck(username, attribute);

-- 2. Kullanıcıya Özel Yanıtlar Tablosu (Özel IP atamak vb. için)
CREATE TABLE radreply (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '=',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radreply_username ON radreply(username, attribute);

-- 3. Gruplara Atanacak Özellikler Tablosu (VLAN atamaları burada olacak)
CREATE TABLE radgroupreply (
    id serial PRIMARY KEY,
    groupname VARCHAR(64) NOT NULL DEFAULT '',
    attribute VARCHAR(64) NOT NULL DEFAULT '',
    op VARCHAR(2) NOT NULL DEFAULT '=',
    value VARCHAR(253) NOT NULL DEFAULT ''
);
CREATE INDEX radgroupreply_groupname ON radgroupreply(groupname, attribute);

-- 4. Kullanıcıları Gruplara Bağlayan Tablo (Kim admin, kim employee?)
CREATE TABLE radusergroup (
    id serial PRIMARY KEY,
    username VARCHAR(64) NOT NULL DEFAULT '',
    groupname VARCHAR(64) NOT NULL DEFAULT '',
    priority integer NOT NULL DEFAULT 0
);
CREATE INDEX radusergroup_username ON radusergroup(username);

-- 5. Hesap ve Log Tablosu (Kim ne kadar bağlı kaldı, ne kadar veri indirdi?)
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