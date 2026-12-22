FROM jenkins/inbound-agent@sha256:0c5908a376ff73381f3617c8277b77559a9c8916fe0c22efd9b9e9ef326aeb27
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv python3-pip zip unzip curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:29-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
RUN curl -sSfL "https://awscli.amazonaws.com/awscli-exe-linux-$(uname -m).zip" -o /tmp/awscliv2.zip \
 && unzip -q /tmp/awscliv2.zip -d /tmp && /tmp/aws/install \
 && rm -rf /tmp/aws /tmp/awscliv2.zip
# IAM Roles Anywhere credential helper (keyless AWS identity for Jenkins), pinned and checksum-verified
ARG ROLESANYWHERE_HELPER_VERSION=1.8.7
RUN case "$(uname -m)" in \
      aarch64) P=Aarch64; SHA=d2af61935d63be1b3d1d5cb17421b5d7e8ae4d40de01a257620846272cfb6bad ;; \
      x86_64)  P=X86_64;  SHA=f11193c03ec71aec6f0f7523b734ba8d439f7c85dc09fa77011ea5e67ae33061 ;; \
      *) echo "unsupported architecture"; exit 1 ;; esac \
 && curl -fsSL -o /usr/local/bin/aws_signing_helper "https://rolesanywhere.amazonaws.com/releases/${ROLESANYWHERE_HELPER_VERSION}/${P}/Linux/Amzn2023/aws_signing_helper" \
 && echo "${SHA}  /usr/local/bin/aws_signing_helper" | sha256sum -c - \
 && chmod 755 /usr/local/bin/aws_signing_helper
USER jenkins
