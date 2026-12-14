#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="${1:-default}"
SECRET_NAME="${2:-wisecow-tls}"
HOST="${3:-wisecow.local}"
TMP_DIR="$(mktemp -d)"

trap 'rm -rf "$TMP_DIR"' EXIT

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "$TMP_DIR/tls.key" \
  -out "$TMP_DIR/tls.crt" \
  -subj "/CN=${HOST}/O=Wisecow" \
  -addext "subjectAltName=DNS:${HOST},DNS:localhost,IP:127.0.0.1"

kubectl create secret tls "$SECRET_NAME" \
  --namespace "$NAMESPACE" \
  --cert="$TMP_DIR/tls.crt" \
  --key="$TMP_DIR/tls.key" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "TLS secret '$SECRET_NAME' applied in namespace '$NAMESPACE' for host '$HOST'."
