#!/usr/bin/env python3
"""
Descarrega do Arquivo.pt a copia de um blog (textos, HTML e imagens).
Uso:  python descarregar_blog_arquivo.py
Requer apenas Python 3.8+ (sem instalar nada).
Os ficheiros ficam na pasta  motg_blog_copia/
"""
import hashlib, json, os, re, time, urllib.parse, urllib.request, urllib.error

BLOG = "motg.blogs.sapo.pt"
DESTINO = "motg_blog_copia"
PAUSA = 0.4  # segundos entre pedidos (para nao sobrecarregar o servico)
UA = {"User-Agent": "Mozilla/5.0 (copia pessoal de blog arquivado)"}


def pedir(url, tentativas=4):
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def listar_capturas():
    """Pergunta ao indice (CDX) do Arquivo.pt tudo o que existe do blog."""
    q = urllib.parse.urlencode({
        "url": BLOG + "/*",
        "output": "json",
        "fields": "url,timestamp,mime,status",
        "filter": "status:200",
        "limit": 100000,
    })
    dados = pedir("https://arquivo.pt/wayback/cdx?" + q)
    if not dados:
        raise SystemExit("Nao consegui contactar o indice do Arquivo.pt.")
    ultimas = {}  # url -> (timestamp, mime) ; fica a captura mais recente
    for linha in dados.decode("utf-8", "ignore").splitlines():
        try:
            r = json.loads(linha)
        except ValueError:
            continue
        u = r.get("url")
        ts = r.get("timestamp")
        if not u or not ts:
            continue
        if u not in ultimas or ts > ultimas[u][0]:
            ultimas[u] = (ts, r.get("mime", ""))
    return ultimas


def caminho_local(url):
    p = urllib.parse.urlparse(url)
    caminho = urllib.parse.unquote(p.path)
    if caminho.endswith("/") or caminho == "":
        caminho += "index.html"
    elif "." not in os.path.basename(caminho):
        caminho += ".html"
    if p.query:
        base, ext = os.path.splitext(caminho)
        caminho = f"{base}__{hashlib.md5(p.query.encode()).hexdigest()[:8]}{ext}"
    caminho = re.sub(r'[<>:"|?*]', "_", caminho)
    return os.path.join(DESTINO, p.netloc, caminho.lstrip("/"))


def guardar(url, ts):
    destino = caminho_local(url)
    if os.path.exists(destino):
        return destino, None
    # "id_" = conteudo original, sem a moldura/barra do arquivo
    conteudo = pedir(f"https://arquivo.pt/wayback/{ts}id_/{url}")
    if conteudo is None:
        return None, None
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "wb") as f:
        f.write(conteudo)
    time.sleep(PAUSA)
    return destino, conteudo


def imagens_em(html, base):
    achadas = set()
    for m in re.finditer(r'(?:src|href)=["\']([^"\']+\.(?:jpe?g|png|gif|webp|bmp))["\']',
                         html, re.I):
        achadas.add(urllib.parse.urljoin(base, m.group(1)))
    return achadas


def main():
    os.makedirs(DESTINO, exist_ok=True)
    print("A listar o que o Arquivo.pt tem guardado...")
    capturas = listar_capturas()
    print(f"{len(capturas)} enderecos encontrados.\n")

    paginas, extras = [], {}
    for i, (url, (ts, mime)) in enumerate(sorted(capturas.items()), 1):
        destino, conteudo = guardar(url, ts)
        estado = "ok" if destino else "FALHOU"
        print(f"[{i}/{len(capturas)}] {estado}  {url}")
        if destino and "html" in mime.lower():
            paginas.append((url, destino))
            if conteudo is None:
                conteudo = open(destino, "rb").read()
            for img in imagens_em(conteudo.decode("utf-8", "ignore"), url):
                if img not in capturas:
                    extras[img] = ts

    print(f"\nA procurar {len(extras)} imagens alojadas noutros enderecos...")
    for j, (img, ts) in enumerate(sorted(extras.items()), 1):
        d, _ = guardar(img, ts)
        print(f"[{j}/{len(extras)}] {'ok' if d else 'nao encontrada'}  {img}")

    # indice simples para navegar offline
    with open(os.path.join(DESTINO, "_indice.html"), "w", encoding="utf-8") as f:
        f.write("<meta charset='utf-8'><h1>Copia de " + BLOG + "</h1><ul>")
        for url, destino in paginas:
            rel = os.path.relpath(destino, DESTINO).replace(os.sep, "/")
            f.write(f"<li><a href='{urllib.parse.quote(rel)}'>{url}</a></li>")
        f.write("</ul>")
    print(f"\nConcluido. Abre {DESTINO}/_indice.html no browser.")


if __name__ == "__main__":
    main()
