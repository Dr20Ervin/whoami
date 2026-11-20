FROM nginx/nginx-unprivileged:stable-alpine-slim

LABEL org.opencontainers.image.source="https://github.com/Dr20Ervin/whoami" \
      org.opencontainers.image.url="https://me.205hlab.com" \
      org.opencontainers.image.title="whoami" \
      org.opencontainers.image.description="Personal portfolio website for Vajda Ervin-Olivér (me.205hlab.com)" \
      org.opencontainers.image.authors="Vajda Ervin-Olivér" \
      org.opencontainers.image.licenses="LicenseRef-AllRightsReserved"

USER root

RUN apk upgrade --no-cache && \
    rm -rf /usr/share/nginx/html/*

COPY --chown=root:root --chmod=0644 nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --chown=root:root site/ /usr/share/nginx/html/

RUN find /usr/share/nginx/html -type d -exec chmod 0755 {} + && \
    find /usr/share/nginx/html -type f -exec chmod 0644 {} +

USER 101:101

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
