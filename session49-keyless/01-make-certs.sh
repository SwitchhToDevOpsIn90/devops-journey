#!/usr/bin/env bash
# Makes a private CA and ONE client certificate for Jenkins. The keys stay OUTSIDE the repository.
set -euo pipefail
DIR="${KEYLESS_DIR:-$HOME/jenkins-keyless}"
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -e "$DIR/ca.key" ]; then echo "refusing to overwrite: $DIR already has a CA"; exit 1; fi
umask 077
mkdir -p "$DIR"
cd "$DIR"
openssl ecparam -name prime256v1 -genkey -noout -out ca.key
openssl req -new -x509 -key ca.key -sha256 -days 60 -config "$HERE/ca.cnf" -extensions v3_ca -out ca.pem
openssl ecparam -name prime256v1 -genkey -noout -out jenkins.key
openssl req -new -key jenkins.key -subj "/CN=jenkins-builder" -config "$HERE/ca.cnf" -out jenkins.csr
openssl x509 -req -in jenkins.csr -CA ca.pem -CAkey ca.key -CAcreateserial -sha256 -days 30 \
  -extfile "$HERE/leaf.cnf" -extensions v3_leaf -out jenkins.pem
rm -f jenkins.csr
echo "--- CA";   openssl x509 -in ca.pem -noout -subject -enddate
echo "--- leaf"; openssl x509 -in jenkins.pem -noout -subject -enddate
echo "--- chain check"; openssl verify -CAfile ca.pem jenkins.pem
echo "keys are in $DIR (not in the repository)"
