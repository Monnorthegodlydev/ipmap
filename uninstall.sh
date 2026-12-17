#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run this as root." >&2; exit 1; }
systemctl disable --now ipmap || true
iface=$(sed -n 's/^IPMAP_IFACE=//p' /etc/ipmap.env)
python3 -c 'import json; print(*json.load(open("/var/lib/ipmap/state.json"))["owned"], sep="\n")' 2>/dev/null |
  while read -r ip; do [[ -z $ip ]] || ip addr del "$ip/32" dev "$iface" || true; done
sed -i '\#include /etc/nginx/ipmap.conf;#d' /etc/nginx/nginx.conf
rm -rf /opt/ipmap /var/lib/ipmap /etc/ipmap.env /etc/nginx/ipmap.conf /etc/systemd/system/ipmap.service
systemctl daemon-reload
systemctl restart nginx
echo "Removed. nginx is still installed."
