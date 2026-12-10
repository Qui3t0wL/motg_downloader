#!/usr/bin/env python3
"""
Converte os posts descarregados por descarregar_blog_arquivo.py em Markdown
(texto, fotos e comentarios).

Passos:
  1) pip install beautifulsoup4 markdownify
  2) (ja feito) python descarregar_blog_arquivo.py
  3) python converter_para_markdown.py

Resultado, na pasta  blog_markdown/ :
  AAAA-MM-DD-titulo.md
  imagens/<nome-do-post>/foto1.jpg ...
"""
import os, re, shutil, sys, time, urllib.parse
from bs4 import BeautifulSoup
from markdownify import markdownify as md

# usa as funcoes do primeiro script (tem de estar na mesma pasta)
from descarregar_blog_arquivo import BLOG, DESTINO, caminho_local, pedir

SAIDA = "blog_markdown"

# Onde costuma estar o texto do post nos temas do SAPO Blogs (tenta por ordem)
SELETORES_POST = [
    "div.post", "div.entry", "article", "div.post-content",
    "div.entry-content", "div#content div.post", "div.blogpost",
]
# Paginas que NAO sao posts (arquivos, tags, paginacao, etc.)
NAO_POST = re.compile(r"(/tag/|/tags/|/arquivo|/archive|/page/|/pagina|/\d{4}/\d{2}/?$|"
                      r"/search|/feed|/rss|/comments?/|index\.html$)", re.I)

# Contentor dos comentarios: class/id do tipo "comments", "comentarios", "comment-list"...
RE_CONT_COMENT = re.compile(
    r"(^|[-_ ])(comments?|coment[aá]rios?)([-_ ]?(list|lista|wrapper|container|area))?$", re.I)
RE_SEM_COMENT = re.compile(r"(sem|nenhum|no)\s+coment|no\s+comments|seja o primeiro", re.I)


def e_post(url, soup):
    caminho = urllib.parse.urlparse(url).path
    if NAO_POST.search(caminho) or caminho.strip("/") == "":
        return False
    # os posts do SAPO Blogs costumam acabar em  -123456  ou ter data no URL
    return bool(re.search(r"-\d{3,}/?$", caminho) or re.search(r"/\d{4}/\d{2}/\d{2}/", caminho)
                or soup.find("article"))


def achar_corpo(soup):
    for sel in SELETORES_POST:
        el = soup.select_one(sel)
        if el and len(el.get_text(strip=True)) > 80:
            return el
    return soup.body


def achar_titulo(soup, corpo):
    for el in (corpo.find(["h1", "h2"]), soup.find("h1"), soup.find("title")):
        if el and el.get_text(strip=True):
            return el.get_text(" ", strip=True)
    return "sem-titulo"


def achar_data(soup, corpo, url):
    t = soup.find("time")
    if t:
        m = re.search(r"\d{4}-\d{2}-\d{2}", t.get("datetime", "") or t.get_text())
        if m:
            return m.group(0)
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", url)
    if m:
        return "-".join(m.groups())
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", corpo.get_text(" "))
    return m.group(0) if m else "0000-00-00"


def slug(texto, n=60):
    s = re.sub(r"[^\w\s-]", "", texto.lower(), flags=re.U)
    return re.sub(r"[\s_-]+", "-", s).strip("-")[:n] or "post"


# ---------------------------------------------------------------- comentarios
def _itens_do_contentor(cont):
    # se o contentor tiver uma unica lista, os comentarios sao os filhos dela
    filhos = [c for c in cont.find_all(recursive=False)]
    if len(filhos) == 1 and filhos[0].name in ("ul", "ol", "div"):
        sub = [c for c in filhos[0].find_all(recursive=False)]
        if len(sub) > 1:
            filhos = sub
    itens = []
    for c in filhos:
        txt = c.get_text(" ", strip=True)
        if len(txt) < 15 or c.find(["form", "textarea"]) or RE_SEM_COMENT.search(txt):
            continue
        if c.name in ("h1", "h2", "h3", "h4", "form"):
            continue
        itens.append(c)
    return itens


def extrair_comentarios(soup):
    """Devolve (lista de textos em markdown, contentor) e remove o contentor da pagina."""
    melhor, melhores_itens = None, []
    for el in soup.find_all(["div", "ol", "ul", "section"]):
        marcas = list(el.get("class", [])) + ([el["id"]] if el.get("id") else [])
        if not any(RE_CONT_COMENT.search(m) for m in marcas):
            continue
        itens = _itens_do_contentor(el)
        if len(itens) > len(melhores_itens):
            melhor, melhores_itens = el, itens
    if not melhores_itens:
        return []
    comentarios = []
    for item in melhores_itens:
        for lixo in item.find_all(["img", "script", "style"]):
            lixo.decompose()
        t = md(str(item), heading_style="ATX")
        t = re.sub(r"\n{3,}", "\n\n", t).strip()
        if t:
            comentarios.append(t)
    melhor.decompose()
    return comentarios


# --------------------------------------------------------------------- imagens
def obter_imagem(img_url, destino):
    """Copia a imagem da pasta local ou, se faltar, tenta o Arquivo.pt."""
    local = caminho_local(img_url)
    if os.path.exists(local):
        shutil.copy(local, destino)
        return True
    dados = pedir(f"https://arquivo.pt/wayback/20240101000000id_/{img_url}")
    if dados:
        with open(destino, "wb") as f:
            f.write(dados)
        time.sleep(0.3)
        return True
    return False


def converter(url, ficheiro):
    soup = BeautifulSoup(open(ficheiro, "rb").read(), "html.parser")
    if not e_post(url, soup):
        return None
    for lixo in soup(["script", "style", "noscript", "iframe", "form"]):
        lixo.decompose()

    # os comentarios saem primeiro, para nao ficarem duplicados no corpo do post
    comentarios = extrair_comentarios(soup)

    corpo = achar_corpo(soup)
    titulo = achar_titulo(soup, corpo)
    data = achar_data(soup, corpo, url)
    nome = f"{data}-{slug(titulo)}"

    pasta_img = os.path.join(SAIDA, "imagens", nome)
    for i, img in enumerate(corpo.find_all("img"), 1):
        src = img.get("src") or ""
        if not src or src.startswith("data:"):
            continue
        # se a imagem esta dentro de um link para a versao grande, usa essa
        pai = img.find_parent("a")
        if pai and re.search(r"\.(jpe?g|png|gif|webp)$", pai.get("href", ""), re.I):
            src = pai["href"]
        abs_url = urllib.parse.urljoin(url, src)
        ext = os.path.splitext(urllib.parse.urlparse(abs_url).path)[1] or ".jpg"
        os.makedirs(pasta_img, exist_ok=True)
        nome_img = f"foto{i}{ext}"
        if obter_imagem(abs_url, os.path.join(pasta_img, nome_img)):
            img["src"] = f"imagens/{nome}/{nome_img}"
        else:
            img["src"] = abs_url  # mantem o link original se nao a encontrar
        if pai and pai.get("href"):
            pai.replace_with(img)

    texto = md(str(corpo), heading_style="ATX")
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    if comentarios:
        texto += f"\n\n## Comentários ({len(comentarios)})\n\n"
        texto += "\n\n---\n\n".join(comentarios)
    cabecalho = (f"---\ntitle: \"{titulo.replace(chr(34), chr(39))}\"\n"
                 f"date: {data}\noriginal: {url}\n---\n\n# {titulo}\n\n")
    with open(os.path.join(SAIDA, nome + ".md"), "w", encoding="utf-8") as f:
        f.write(cabecalho + texto + "\n")
    return nome, len(comentarios)


def main():
    if not os.path.isdir(DESTINO):
        sys.exit(f"Pasta {DESTINO}/ nao existe. Corre primeiro descarregar_blog_arquivo.py")
    os.makedirs(SAIDA, exist_ok=True)
    total = com_coment = 0
    for raiz, _, nomes in os.walk(os.path.join(DESTINO, BLOG)):
        for n in nomes:
            if not n.lower().endswith((".html", ".htm")) or n.startswith("_"):
                continue
            ficheiro = os.path.join(raiz, n)
            rel = os.path.relpath(ficheiro, os.path.join(DESTINO, BLOG)).replace(os.sep, "/")
            url = f"https://{BLOG}/" + re.sub(r"index\.html$", "", rel)
            try:
                r = converter(url, ficheiro)
            except Exception as e:
                print("ERRO", url, e)
                continue
            if r:
                total += 1
                nome, nc = r
                com_coment += 1 if nc else 0
                print(f"ok  {nome}" + (f"  ({nc} comentarios)" if nc else ""))
    print(f"\n{total} posts convertidos para {SAIDA}/ ({com_coment} com comentarios)")
    if total == 0:
        print("Nenhum post detetado: envia-me um ficheiro .html de exemplo para ajustar.")
    elif com_coment == 0:
        print("Nenhum comentario detetado: se o blog tinha comentarios, envia-me um "
              "post .html de exemplo (ou diz-me que post os tem) para ajustar.")


if __name__ == "__main__":
    main()
