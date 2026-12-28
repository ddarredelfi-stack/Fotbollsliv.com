FROM node:22-alpine AS build

WORKDIR /app
COPY package.json yarn.lock ./
RUN yarn install --frozen-lockfile
COPY . .
# The address of the site, for search engines and pictures of shared links. It becomes a part of the pages.
ARG EXPO_PUBLIC_SITE_URL
RUN npx expo export --platform web

FROM nginx:stable-alpine

# The nginx image fills in the variables in the template when it starts. The last one gives it NGINX_LOCAL_RESOLVERS.
ENV PORT=80 BACKEND_URL=http://backend:8001 NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
