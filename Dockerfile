# syntax=docker/dockerfile:1.7

FROM alpine:3.21 AS assets
WORKDIR /work

COPY site/ ./site/

# Inject styles.css content hash into HTML and pre-compress non-HTML text/SVG assets for gzip_static
RUN <<'EOF'
set -eux
CSS_HASH="$(sha256sum site/styles.css | cut -c1-8)"
for f in site/*.html; do
    sed -i -E "s|(href=[\"']/?styles\.css)(\?v=[a-f0-9]+)?([\"'])|\1?v=${CSS_HASH}\3|g" "$f"
done
find site -type f \( \
    -name '*.css' -o -name '*.svg' \
    -o -name '*.xml' -o -name '*.txt' \
\) -size +256c -exec sh -c 'for f; do gzip -9 -c "$f" > "$f.gz"; done' _ {} +
EOF

FROM nginx/nginx-unprivileged:stable-alpine-slim

LABEL org.opencontainers.image.source="https://github.com/Dr20Ervin/whoami" \
      org.opencontainers.image.url="https://me.205hlab.com" \
      org.opencontainers.image.title="whoami" \
      org.opencontainers.image.description="Personal portfolio website for Vajda Ervin-Olivér (me.205hlab.com)" \
      org.opencontainers.image.authors="Vajda Ervin-Olivér" \
      org.opencontainers.image.licenses="LicenseRef-AllRightsReserved"

USER root

RUN apk upgrade --no-cache && \
    rm -rf /usr/share/nginx/html/* /etc/nginx/conf.d/*

COPY --chown=root:root --chmod=0555 nginx/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY --chown=root:root --chmod=0444 nginx/nginx.conf /etc/nginx/nginx.conf
COPY --chown=root:root --chmod=0444 nginx/snippets/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --chown=root:root --chmod=0444 nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=assets --chown=root:root /work/site/ /usr/share/nginx/html/

RUN chmod 0555 /etc/nginx/snippets && \
    find /usr/share/nginx/html -type d -exec chmod 0555 {} + && \
    find /usr/share/nginx/html -type f -exec chmod 0444 {} +

USER 101:101

EXPOSE 8080

STOPSIGNAL SIGQUIT

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]
