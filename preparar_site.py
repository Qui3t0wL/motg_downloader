#!/usr/bin/env python3
"""
Cria o projeto Docker (Hugo + Pagefind + nginx) a partir da pasta blog_markdown/.

Uso:  python preparar_site.py
Resultado: pasta  blog_pessoal/  pronta a copiar para o servidor.
"""
import json, os, re, shutil, sys

ENTRADA = "blog_markdown"
SAIDA = "blog_pessoal"
TITULO_SITE = "MOTG (arquivo pessoal)"

HUGO_TOML = '''baseURL = "/"
languageCode = "pt-PT"
title = "''' + TITULO_SITE + '''"
disableKinds = ["taxonomy", "term", "RSS", "sitemap"]

[markup.goldmark.renderer]
unsafe = true
'''

BASEOF = '''<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{{ if .IsHome }}{{ site.Title }}{{ else }}{{ .Title }} · {{ site.Title }}{{ end }}</title>
<link rel="stylesheet" href="{{ "style.css" | relURL }}">
{{ block "head" . }}{{ end }}
</head>
<body>
<header><a href="{{ "/" | relURL }}">{{ site.Title }}</a></header>
<main>{{ block "main" . }}{{ end }}</main>
</body>
</html>
'''

INDEX = '''{{ define "head" }}
<link href="{{ "pagefind/pagefind-ui.css" | relURL }}" rel="stylesheet">
<script src="{{ "pagefind/pagefind-ui.js" | relURL }}"></script>
{{ end }}
{{ define "main" }}
<div id="pesquisa"></div>
<script>
  window.addEventListener('DOMContentLoaded', () => {
    new PagefindUI({
      element: "#pesquisa",
      showImages: false,
      showSubResults: true,
      pageSize: 10,
      translations: { placeholder: "Pesquisar em todos os posts e comentários..." }
    });
  });
</script>
<h2 class="titulo-lista">Todos os posts</h2>
{{ range (where site.RegularPages "Section" "posts").GroupByDate "2006" }}
<section class="ano">
<h3>{{ if ne .Key "0001" }}{{ .Key }}{{ else }}Sem data{{ end }}</h3>
<ul>
{{ range .Pages }}<li>{{ if not .Date.IsZero }}<time>{{ .Date.Format "2006-01-02" }}</time> {{ end }}<a href="{{ .RelPermalink }}">{{ .Title }}</a></li>
{{ end }}</ul>
</section>
{{ end }}
{{ end }}
'''

SINGLE = '''{{ define "main" }}
<article data-pagefind-body>
<h1>{{ .Title }}</h1>
<p class="meta">{{ if not .Date.IsZero }}{{ .Date.Format "2006-01-02" }}{{ end }}
{{ with .Params.original }} · <a href="{{ . }}" rel="noreferrer">endereço original</a>{{ end }}</p>
{{ .Content }}
</article>
<p><a href="{{ "/" | relURL }}">← Todos os posts / pesquisar</a></p>
{{ end }}
'''

LISTA = '''{{ define "main" }}<h1>{{ .Title }}</h1>
<ul>{{ range .Pages }}<li><a href="{{ .RelPermalink }}">{{ .Title }}</a></li>{{ end }}</ul>
{{ end }}
'''

CSS = '''
:root { color-scheme: light dark; }
body { font: 18px/1.65 Georgia, serif; max-width: 46rem; margin: 0 auto; padding: 1rem; }
header a { font: 700 1.1rem system-ui, sans-serif; text-decoration: none; }
header { border-bottom: 1px solid #8884; margin-bottom: 1.5rem; padding-bottom: .5rem; }
img { max-width: 100%; height: auto; }
ul { list-style: none; padding: 0; }
li { padding: .2rem 0; }
time, .meta { color: #888; font: .85rem system-ui, sans-serif; margin-right: .5rem; }
h1 { line-height: 1.25; }
hr { border: 0; border-top: 1px solid #8884; margin: 1.5rem 0; }
.titulo-lista { margin-top: 2.5rem; }
#pesquisa { margin-top: 1rem; }
@media (prefers-color-scheme: dark) {
  :root {
    --pagefind-ui-text: #ddd;
    --pagefind-ui-background: #1b1b1b;
    --pagefind-ui-border: #555;
    --pagefind-ui-tag: #333;
  }
}
'''

DOCKERFILE = '''# 1) constroi o site com Hugo
FROM hugomods/hugo:exts AS build
WORKDIR /src
COPY . .
RUN hugo --minify

# 2) cria o indice de pesquisa em texto integral com Pagefind
FROM node:22-alpine AS pesquisa
WORKDIR /site
COPY --from=build /src/public ./public
RUN npx --yes pagefind --site public

# 3) serve os ficheiros estaticos
FROM nginx:alpine
COPY --from=pesquisa /site/public /usr/share/nginx/html
EXPOSE 80
'''

COMPOSE = '''services:
  blog:
    build: .
    container_name: blog_pessoal
    restart: unless-stopped
    ports:
      - "8080:80"          # no NPM: Forward Hostname/IP = IP do servidor, porta 8080
    # --- Alternativa: se o NPM corre em Docker, partilha com ele a rede ---
    # (descomenta as linhas abaixo e troca "npm_default" pelo nome real da rede do teu
    #  NPM, ver com:  docker network ls ; depois podes apagar o bloco "ports" acima
    #  e no NPM usar Forward Hostname = blog_pessoal, porta 80)
    # networks:
    #   - npm
# networks:
#   npm:
#     external: true
#     name: npm_default
'''

DOCKERIGNORE = "public\nresources\n.hugo_build.lock\n"


def escrever(caminho, texto):
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def ler_md(caminho):
    t = open(caminho, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n+(.*)", t, re.S)
    if not m:
        return {}, t
    fm = {}
    for linha in m.group(1).splitlines():
        k, _, v = linha.partition(":")
        v = v.strip()
        if v.startswith('"') and v.endswith('"'):
            v = v[1:-1]
        fm[k.strip()] = v
    return fm, m.group(2)


def main():
    if not os.path.isdir(ENTRADA):
        sys.exit(f"Nao encontro {ENTRADA}/. Corre primeiro converter_para_markdown.py")
    if os.path.exists(SAIDA):
        shutil.rmtree(SAIDA)

    escrever(f"{SAIDA}/hugo.toml", HUGO_TOML)
    escrever(f"{SAIDA}/layouts/_default/baseof.html", BASEOF)
    escrever(f"{SAIDA}/layouts/index.html", INDEX)
    escrever(f"{SAIDA}/layouts/_default/single.html", SINGLE)
    escrever(f"{SAIDA}/layouts/_default/list.html", LISTA)
    escrever(f"{SAIDA}/static/style.css", CSS)
    escrever(f"{SAIDA}/static/robots.txt", "User-agent: *\nDisallow: /\n")
    escrever(f"{SAIDA}/Dockerfile", DOCKERFILE)
    escrever(f"{SAIDA}/docker-compose.yml", COMPOSE)
    escrever(f"{SAIDA}/.dockerignore", DOCKERIGNORE)

    total = 0
    for nome_ficheiro in sorted(os.listdir(ENTRADA)):
        if not nome_ficheiro.endswith(".md"):
            continue
        base = nome_ficheiro[:-3]
        fm, corpo = ler_md(os.path.join(ENTRADA, nome_ficheiro))
        # o titulo ja e mostrado pelo layout: remove o "# titulo" inicial
        corpo = re.sub(r"^\s*# .*\n+", "", corpo, count=1)
        # imagens: de imagens/<post>/fotoN.jpg para fotoN.jpg (page bundle)
        corpo = corpo.replace(f"imagens/{base}/", "")

        pasta = f"{SAIDA}/content/posts/{base}"
        os.makedirs(pasta, exist_ok=True)

        cab = ["---", f"title: {json.dumps(fm.get('title', base), ensure_ascii=False)}"]
        data = fm.get("date", "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", data) and not data.startswith("0000"):
            cab.append(f"date: {data}")
        if fm.get("original"):
            cab.append(f"original: {json.dumps(fm['original'])}")
        cab.append("---\n")
        escrever(f"{pasta}/index.md", "\n".join(cab) + "\n" + corpo)

        pasta_img = os.path.join(ENTRADA, "imagens", base)
        if os.path.isdir(pasta_img):
            for f in os.listdir(pasta_img):
                shutil.copy(os.path.join(pasta_img, f), pasta)
        total += 1

    escrever(f"{SAIDA}/content/posts/_index.md", '---\ntitle: "Posts"\n---\n')
    print(f"{total} posts preparados em {SAIDA}/")
    print("Copia a pasta para o servidor e corre:  docker compose up -d --build")


if __name__ == "__main__":
    main()
