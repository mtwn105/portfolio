# Minimal static image for Coolify / any Docker host
FROM nginx:1.27-alpine

# Custom server config: gzip, caching, security headers, SPA fallback
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Site files
COPY index.html favicon.svg og-image.png /usr/share/nginx/html/
COPY styles.css script.js /usr/share/nginx/html/
COPY assets /usr/share/nginx/html/assets

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
