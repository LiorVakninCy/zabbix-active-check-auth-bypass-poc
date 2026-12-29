#!/bin/bash
set -euo pipefail
if test -f /work/zabbix_server.pid; then
  python3 - <<'PY'
import os,pathlib,signal,time
p=pathlib.Path('/work/zabbix_server.pid')
try:
 pid=int(p.read_text()); cmd=pathlib.Path(f'/proc/{pid}/cmdline').read_bytes()
 if b'zabbix_server' in cmd:
  os.kill(pid,signal.SIGTERM)
  for _ in range(100):
   if not pathlib.Path(f'/proc/{pid}').exists():break
   time.sleep(.1)
except (FileNotFoundError,ProcessLookupError):pass
PY
fi
mkdir -p /work/pgdata /work/pgsocket
chown postgres:postgres /work/pgdata /work/pgsocket
touch /work/postgres.log
chown postgres:postgres /work/postgres.log
if ! test -f /work/pgdata/PG_VERSION; then
  runuser -u postgres -- /usr/lib/postgresql/15/bin/initdb -D /work/pgdata --auth=trust --encoding=UTF8 --locale=C
fi
if ! runuser -u postgres -- /usr/lib/postgresql/15/bin/pg_ctl -D /work/pgdata status; then
  runuser -u postgres -- /usr/lib/postgresql/15/bin/pg_ctl -D /work/pgdata -l /work/postgres.log -o '-h 127.0.0.1 -p 5432 -k /work/pgsocket' start
fi
psql -h 127.0.0.1 -U postgres -v ON_ERROR_STOP=1 <<'SQL'
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='zabbix' AND pid<>pg_backend_pid();
DROP DATABASE IF EXISTS zabbix;
DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='zabbix') THEN CREATE ROLE zabbix LOGIN; END IF; END $$;
CREATE DATABASE zabbix OWNER zabbix;
SQL
for f in schema images data; do
  psql -h 127.0.0.1 -U zabbix -d zabbix -v ON_ERROR_STOP=1 -f "/src/database/postgresql/$f.sql"
done
cp /src/ui/conf/zabbix.conf.php.example /src/ui/conf/zabbix.conf.php
cat >> /src/ui/conf/zabbix.conf.php <<'PHP'
$DB['TYPE']='POSTGRESQL';
$DB['SERVER']='127.0.0.1';
$DB['PORT']='5432';
$DB['DATABASE']='zabbix';
$DB['USER']='zabbix';
$DB['PASSWORD']='';
PHP
cat > /work/zabbix_server.conf <<'CONF'
LogType=file
LogFile=/work/zabbix_server.log
LogFileSize=0
DebugLevel=3
PidFile=/work/zabbix_server.pid
SocketDir=/work
DBHost=127.0.0.1
DBName=zabbix
DBUser=zabbix
DBPort=5432
ListenIP=127.0.0.1
ListenPort=10051
StartPollers=0
StartPollersUnreachable=0
StartPingers=0
StartDiscoverers=0
StartHTTPPollers=0
StartTrappers=2
StartDBSyncers=1
CacheSize=32M
HistoryCacheSize=16M
HistoryIndexCacheSize=4M
AllowRoot=1
CONF
/src/src/zabbix_server/zabbix_server -c /work/zabbix_server.conf
if ! curl -s http://127.0.0.1:8080/ >/dev/null; then
  nohup php -d date.timezone=UTC -d memory_limit=256M -S 127.0.0.1:8080 -t /src/ui > /work/php-server.log 2>&1 &
  echo $! > /work/php-server.pid
fi
