#!/usr/bin/env bash
# Generate self-signed TLS certificate for wisecow.local
# Run this script, then apply the generated secret to Kubernetes

set -e

CERT_DIR="tls-certs"
DOMAIN="wisecow.local"
DAYS=365

mkdir -p "$CERT_DIR"

echo "Generating self-signed TLS certificate for $DOMAIN..."

openssl req -x509 -nodes -days "$DAYS" -newkey rsa:2048 \
  -keyout "$CERT_DIR/tls.key" \
  -out "$CERT_DIR/tls.crt" \
  -subj "/CN=$DOMAIN"

echo "Certificate generated in $CERT_DIR/"
echo ""
echo "To create Kubernetes TLS secret, run:"
echo "  kubectl create secret tls wisecow-tls \\"
echo "    --cert=$CERT_DIR/tls.crt \\"
echo "    --key=$CERT_DIR/tls.key \\"
echo "    -n devops"
echo ""
echo "Or apply the manifest (after updating tls-secret.yaml with base64 values):"
echo "  kubectl apply -f k8s/tls-secret.yaml"