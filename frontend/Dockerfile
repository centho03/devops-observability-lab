# Stage 1: build the React app
FROM node:24.23.0-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 2: serve it with nginx.
# Docker Hub's nginx:1.28.3-alpine still contains Alpine nginx 1.28.3-r1.
# Its extra modules are locked to that revision and this image does not load
# them. Remove the modules, then upgrade to the newest 1.28.x revision, which has
# the critical fixes. The series is pinned with ~= (not one exact revision)
# because Alpine deletes old revisions: the old 1.28.3-r10 pin stopped installing
# once r11 was published.
# That package uses Alpine's layout: site files live in http.d, and nginx
# writes its pid to /run/nginx. The Hub image's conf.d directory is gone after
# the upgrade, which is why the old start command exited and the load balancer
# answered 502.
FROM nginx:1.28.3-alpine
RUN apk del \
      nginx-module-acme \
      nginx-module-geoip \
      nginx-module-image-filter \
      nginx-module-njs \
      nginx-module-xslt \
    && apk upgrade --no-cache \
    && apk add --no-cache --upgrade 'nginx~=1.28' 'brotli-libs>=1.2.1' \
    && mkdir -p /etc/nginx/http.d /etc/nginx/conf.d
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/nginx.conf.template

EXPOSE 80

CMD ["/bin/sh", "-c", "mkdir -p /run/nginx /etc/nginx/http.d && envsubst '${WEB_SERVER_NAME} ${BACKEND_HOST}' < /etc/nginx/templates/nginx.conf.template > /etc/nginx/http.d/default.conf && nginx -g 'daemon off;'"]
