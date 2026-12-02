#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    printf 'Run this script with sudo.\n' >&2
    exit 1
fi

if [[ ! -r /etc/os-release ]] || ! grep -q '^ID=ubuntu$' /etc/os-release; then
    printf 'This setup script supports Ubuntu only.\n' >&2
    exit 1
fi

if [[ "$#" -ne 1 ]]; then
    printf 'Usage: sudo bash setup-oci.sh <api-hostname>\n' >&2
    exit 2
fi

api_hostname="$1"
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
server_source="${script_dir}/server.py"

if [[ ! -f "${server_source}" ]]; then
    printf 'server.py must be beside this script.\n' >&2
    exit 1
fi

if [[ ! "${api_hostname}" =~ ^([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$ ]]; then
    printf 'Provide a valid public DNS hostname, not an IP address.\n' >&2
    exit 2
fi

if ! getent ahostsv4 "${api_hostname}" >/dev/null; then
    printf 'The hostname does not resolve to an IPv4 address yet: %s\n' "${api_hostname}" >&2
    printf 'Create its DNS A record first, then rerun this script.\n' >&2
    exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl gnupg

install -m 0755 -d /usr/share/keyrings
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key \
    | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt \
    | tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null

apt-get update
apt-get install -y python3 caddy

if ! getent passwd librolab >/dev/null; then
    useradd --system --home-dir /var/lib/librolab --shell /usr/sbin/nologin librolab
fi

install -d -o root -g root -m 0755 /opt/librolab
install -d -o librolab -g librolab -m 0750 /var/lib/librolab
install -o root -g root -m 0644 "${server_source}" /opt/librolab/server.py

cat >/etc/systemd/system/librolab-api.service <<'UNIT'
[Unit]
Description=LibroLab API
After=network.target

[Service]
Type=simple
User=librolab
Group=librolab
WorkingDirectory=/opt/librolab
Environment=LIBROLAB_DATA_DIR=/var/lib/librolab
Environment=LIBROLAB_TRUST_PROXY=true
Environment=LIBROLAB_HTTPS_PROXY=true
ExecStart=/usr/bin/python3 /opt/librolab/server.py --host 127.0.0.1 --port 8765
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/var/lib/librolab
UMask=0027

[Install]
WantedBy=multi-user.target
UNIT

if [[ -f /etc/caddy/Caddyfile ]]; then
    cp -a /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.pre-librolab.$(date +%Y%m%d%H%M%S)"
fi

cat >/etc/caddy/Caddyfile <<CADDY
${api_hostname} {
    reverse_proxy 127.0.0.1:8765
}
CADDY

caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl daemon-reload
systemctl enable --now librolab-api.service
systemctl enable caddy.service
systemctl restart caddy.service

for attempt in {1..20}; do
    if curl --fail --silent --show-error --max-time 2 http://127.0.0.1:8765/api/health; then
        printf '\nLibroLab API is responding locally. Caddy will serve https://%s\n' "${api_hostname}"
        exit 0
    fi
    sleep 1
done

printf 'LibroLab API did not become healthy. Recent service logs:\n' >&2
journalctl -u librolab-api.service -n 40 --no-pager >&2
exit 1
