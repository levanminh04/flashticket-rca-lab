#!/usr/bin/env bash
# Tạo CA tự ký và chứng chỉ máy nhận OTLP cho đường thu bản chạy thật (FlashTicket K8s → exp-obs).
# Chạy bằng root trên exp-obs. Khóa riêng (ca.key, server.key) không rời máy; chỉ ca.crt (công khai)
# được chép vào repo (observability/tls/ca.crt) và vào ConfigMap của FlashTicket (OTEL_CA_PEM_B64).
#
#   sudo bash tao-chung-chi.sh <IP công khai của obs> [<IP nội bộ của obs>]
#
# Không ghi đè: đã có ca.key thì dừng (thay CA nghĩa là phải cập nhật ConfigMap bên FlashTicket).
set -euo pipefail
PUB=${1:?IP công khai}
PRIV=${2:-}
D=/etc/flashticket-rca/production
umask 077
install -d -m 0700 -o root -g root "$D"
if [ -e "$D/ca.key" ]; then echo "đã có $D/ca.key; không ghi đè" >&2; exit 1; fi

openssl ecparam -name prime256v1 -genkey -noout -out "$D/ca.key"
openssl req -x509 -new -key "$D/ca.key" -sha256 -days 3650 \
  -subj "/CN=FlashTicket observability CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -out "$D/ca.crt"

SAN="IP:$PUB"
if [ -n "$PRIV" ]; then SAN="$SAN,IP:$PRIV"; fi
openssl ecparam -name prime256v1 -genkey -noout -out "$D/server.key"
openssl req -new -key "$D/server.key" -subj "/CN=$PUB" -out "$D/server.csr"
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=%s\n' \
  "$SAN" > "$D/server.ext"
openssl x509 -req -in "$D/server.csr" -CA "$D/ca.crt" -CAkey "$D/ca.key" -CAcreateserial \
  -days 825 -sha256 -extfile "$D/server.ext" -out "$D/server.crt"
rm -f "$D/server.csr" "$D/server.ext"
chown root:root "$D"/*
chmod 0600 "$D"/*

openssl verify -CAfile "$D/ca.crt" "$D/server.crt"
openssl x509 -in "$D/server.crt" -noout -subject -ext subjectAltName -dates
openssl x509 -in "$D/ca.crt" -noout -subject -dates -fingerprint -sha256
