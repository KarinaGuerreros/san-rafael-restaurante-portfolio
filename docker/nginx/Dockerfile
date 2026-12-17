FROM almalinux:9@sha256:02df05719ef287ebd0df0a1eedb9172a00bd70703aed7b25660e426b8e0d6047 AS server
RUN rpm --import https://nginx.org/keys/nginx_signing.key \
    && dnf -y --setopt=localpkg_gpgcheck=1 --setopt=install_weak_deps=False install https://nginx.org/packages/rhel/9/x86_64/RPMS/nginx-1.30.9-1.el9.ngx.x86_64.rpm \
    && dnf clean all

FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS assets
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM server
COPY docker/nginx/nginx.conf /etc/nginx/nginx.conf
COPY --from=assets /app/dist/ /srv/web/
CMD ["nginx", "-g", "daemon off;"]
