#!/usr/bin/env bash
# Install or upgrade ipmap on Debian. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID -eq 0 ]] || { echo "Run this as root." >&2; exit 1; }

apt-get update -qq
apt-get install -y nginx libnginx-mod-stream python3 iproute2 iputils-ping

install -d /opt/ipmap /var/lib/ipmap
install -m 644 app/* /opt/ipmap/
install -m 644 ipmap.service /etc/systemd/system/

if [[ ! -f /etc/ipmap.env ]]; then
  iface=$(ip -4 route show default | awk '{print $5; exit}')
  password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')
  (umask 077; printf 'IPMAP_IFACE=%s\nIPMAP_PASSWORD=%s\n' "$iface" "$password" > /etc/ipmap.env)
  echo "Your login: admin / $password"
fi

# The default site holds port 80 on every IP, which would block mappings.
rm -f /etc/nginx/sites-enabled/default
touch /etc/nginx/ipmap.conf
grep -qF 'include /etc/nginx/ipmap.conf;' /etc/nginx/nginx.conf ||
  echo 'include /etc/nginx/ipmap.conf;' >> /etc/nginx/nginx.conf
nginx -t

systemctl daemon-reload
systemctl enable nginx ipmap
systemctl restart nginx ipmap
echo "Done. Open http://$(hostname -I | awk '{print $1}'):8088"
