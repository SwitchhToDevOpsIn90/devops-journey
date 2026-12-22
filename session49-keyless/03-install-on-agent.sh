#!/usr/bin/env bash
# Installs the pinned credential helper, the certificate and the ARN file into the builder agent.
set -euo pipefail
C="${AGENT:-jenkins-builder-1}"
DIR="${KEYLESS_DIR:-$HOME/jenkins-keyless}"
V=1.8.7
case "$(docker exec "$C" uname -m)" in
  aarch64|arm64) P=Aarch64; SHA=d2af61935d63be1b3d1d5cb17421b5d7e8ae4d40de01a257620846272cfb6bad ;;
  x86_64)        P=X86_64;  SHA=f11193c03ec71aec6f0f7523b734ba8d439f7c85dc09fa77011ea5e67ae33061 ;;
  *) echo "unknown architecture"; exit 1 ;;
esac
URL="https://rolesanywhere.amazonaws.com/releases/$V/$P/Linux/Amzn2023/aws_signing_helper"
docker exec -u root "$C" sh -c "curl -fsSL -o /usr/local/bin/aws_signing_helper '$URL' \
  && echo '$SHA  /usr/local/bin/aws_signing_helper' | sha256sum -c - \
  && chmod 755 /usr/local/bin/aws_signing_helper"
docker exec -u root "$C" mkdir -p /home/jenkins/keyless
for f in jenkins.pem jenkins.key keyless.env; do docker cp "$DIR/$f" "$C:/home/jenkins/keyless/$f"; done
docker exec -u root "$C" sh -c 'chown -R jenkins:jenkins /home/jenkins/keyless && chmod 700 /home/jenkins/keyless && chmod 600 /home/jenkins/keyless/*'
docker exec -u jenkins "$C" aws_signing_helper version
echo "installed in $C"
