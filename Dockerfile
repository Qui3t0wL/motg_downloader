# 1) descarrega o tema PaperMod e constroi o site com Hugo
FROM debian:bookworm-slim AS build
ARG HUGO_VERSION=0.158.0
ADD https://github.com/gohugoio/hugo/releases/download/v${HUGO_VERSION}/hugo_extended_${HUGO_VERSION}_linux-amd64.tar.gz /tmp/hugo.tar.gz
RUN tar -xzf /tmp/hugo.tar.gz -C /usr/local/bin hugo && hugo version
WORKDIR /src
ADD https://github.com/adityatelange/hugo-PaperMod/archive/refs/heads/master.tar.gz /tmp/papermod.tar.gz
RUN mkdir -p themes/PaperMod && tar -xzf /tmp/papermod.tar.gz -C themes/PaperMod --strip-components=1
COPY . .
RUN hugo --minify

# 2) cria o indice de pesquisa em texto integral com Pagefind
FROM node:22-slim AS pesquisa
WORKDIR /site
COPY --from=build /src/public ./public
RUN npm install -g pagefind@1 --no-audit --no-fund  && pagefind --site public --verbose

# 3) serve os ficheiros estaticos
FROM nginx:alpine
COPY --from=pesquisa /site/public /usr/share/nginx/html
EXPOSE 80
