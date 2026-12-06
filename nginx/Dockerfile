# syntax=docker/dockerfile:1

FROM nginx/nginx-unprivileged:1.31.9-alpine

COPY --chown=nginx:nginx default.conf /etc/nginx/conf.d/default.conf

USER nginx

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/ || exit 1
