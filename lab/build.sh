#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d
chmod +x /usr/sbin/policy-rc.d
apt-get update
apt-get install -y --no-install-recommends autoconf automake pkg-config make gcc g++ \
  libpq-dev libpcre2-dev libevent-dev libcurl4-openssl-dev libxml2-dev libssl-dev zlib1g-dev \
  php-cli php-pgsql php-mbstring php-bcmath php-xml php-curl php-gd \
  postgresql postgresql-client python3 python3-pil curl ca-certificates openssl \
  xvfb xterm x11-utils xauth fonts-dejavu-core ffmpeg util-linux
mkdir -p /evidence/build
dpkg-query -W -f='${Package}\t${Version}\n' > /evidence/build/packages.tsv
cd /src
./bootstrap.sh
./configure --enable-server --enable-agent --with-postgresql --with-libcurl --with-libxml2 --with-openssl
make -j4
make dbschema_postgresql
sha256sum src/zabbix_server/zabbix_server src/zabbix_agent/zabbix_agentd > /evidence/build/binaries.sha256
src/zabbix_server/zabbix_server --version > /evidence/build/server-version.txt
src/zabbix_agent/zabbix_agentd --version > /evidence/build/agent-version.txt
ffmpeg -version > /evidence/build/ffmpeg-version.txt
touch /work/build-complete
