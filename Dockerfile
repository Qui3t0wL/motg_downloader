# 1) constroi o site com Hugo
FROM hugomods/hugo:exts AS build
WORKDIR /src
COPY . .
RUN hugo --minify

# 2) cria o indice de pesquisa em texto integral com Pagefind
FROM node:22-slim AS pesquisa
WORKDIR /site
COPY --from=build /src/public ./public
#RUN npm install -g --no-audit --no-fund pagefind && pagefind --version && pagefind --site public

# 3) serve os ficheiros estaticos
FROM nginx:alpine
COPY --from=pesquisa /site/public /usr/share/nginx/html
EXPOSE 80
