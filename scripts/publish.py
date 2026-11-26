#!/usr/bin/env python3
"""Publica carrosséis no Instagram (Instagram API with Instagram Login).

Regras:
- Procura em posts/*/post.json os posts com status "agendado" e publishAt <= agora.
- Com --force ID, publica o post com esse nome de pasta agora (usado no teste).
- Status "manual" ou "publicado" nunca é publicado de novo.
- Depois de publicar, grava status "publicado" e o id do post no post.json.
- --dry-run só mostra o que faria.
Os segredos vêm de variáveis de ambiente (IG_TOKEN, IG_USER_ID), nunca do código.
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

HOST = os.environ.get("IG_API_HOST", "graph.facebook.com")  # tokens EAA... usam graph.facebook.com; tokens IGAA... usam graph.instagram.com
API = f"https://{HOST}/v25.0"
REPO = os.environ.get("GITHUB_REPOSITORY", "CarneiroGabriel/recredit-instagram")
BRANCH = os.environ.get("PUBLISH_BRANCH", "main")
ROOT = Path(__file__).resolve().parent.parent


def call(method, path, params):
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        # nunca imprimir o token
        body = body.replace(params.get("access_token", "x"), "***")
        sys.exit(f"Erro da API em {path}: HTTP {e.code} {body}")


def check(token, user_id):
    """Mostra validade e permissões do token, sem imprimir o token."""
    app_id, secret = os.environ.get("IG_APP_ID", "").strip(), os.environ.get("IG_APP_SECRET", "").strip()
    if app_id and secret:
        try:
            d = call("GET", "debug_token", {"input_token": token, "access_token": f"{app_id}|{secret}"}).get("data", {})
            exp = d.get("expires_at")
            quando = "nunca expira" if exp == 0 else datetime.fromtimestamp(exp, timezone.utc).isoformat()
            print(f"Tipo: {d.get('type')} | válido: {d.get('is_valid')} | expira: {quando}")
            print(f"Permissões: {', '.join(d.get('scopes', []))}")
        except SystemExit as e:
            print(f"Não consegui ver a validade (provavelmente App ID/Secret do Instagram em vez do app Meta). Seguindo. Detalhe: {e}")
    else:
        print("IG_APP_ID/IG_APP_SECRET ausentes: não consigo ver a validade.")
    r = call("GET", user_id, {"fields": "username", "access_token": token})
    print(f"Conta Instagram acessível: @{r.get('username')}")


def wait_ready(container, token):
    for _ in range(30):
        s = call("GET", container, {"fields": "status_code", "access_token": token})
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"Container {container} falhou: {s}")
        time.sleep(5)
    sys.exit(f"Container {container} não ficou pronto a tempo")


def publish(folder, post, token, user_id):
    imgs = sorted(folder.glob("*.jpg"), key=lambda p: int(p.stem))
    if not 2 <= len(imgs) <= 10:
        sys.exit(f"{folder.name}: carrossel precisa de 2 a 10 imagens, achei {len(imgs)}")
    children = []
    for img in imgs:
        url = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/posts/{folder.name}/{img.name}"
        r = call("POST", f"{user_id}/media",
                 {"image_url": url, "is_carousel_item": "true", "access_token": token})
        children.append(r["id"])
    for c in children:
        wait_ready(c, token)
    car = call("POST", f"{user_id}/media",
               {"media_type": "CAROUSEL", "children": ",".join(children),
                "caption": post["caption"], "access_token": token})
    wait_ready(car["id"], token)
    done = call("POST", f"{user_id}/media_publish", {"creation_id": car["id"], "access_token": token})
    return done["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", help="nome da pasta do post para publicar agora")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true", help="só checa o token e a conta")
    a = ap.parse_args()
    token = (os.environ.get("IG_TOKEN") or "").strip().strip("\"'")
    user_id = (os.environ.get("IG_USER_ID") or "").strip().strip("\"'")
    if token:
        # só tamanho e 4 primeiras letras: ajuda a achar erro de colagem sem expor o token
        print(f"Token lido: {len(token)} caracteres, começa com '{token[:4]}'. ID lido: {len(user_id)} caracteres.")
    if not a.dry_run and not (token and user_id):
        sys.exit("Faltam os segredos IG_TOKEN e IG_USER_ID")
    if a.check:
        check(token, user_id)
        return
    now = datetime.now(timezone.utc)
    todo = []
    for pj in sorted((ROOT / "posts").glob("*/post.json")):
        post = json.loads(pj.read_text(encoding="utf-8"))
        name = pj.parent.name
        if a.force:
            if name == a.force:
                todo.append((pj, post))
            continue
        if post.get("status") != "agendado":
            continue
        if datetime.fromisoformat(post["publishAt"]) <= now:
            todo.append((pj, post))
    if not todo:
        print("Nada para publicar agora.")
        return
    for pj, post in todo:
        print(f"Publicando: {pj.parent.name} ({post['titulo']})")
        if a.dry_run:
            continue
        mid = publish(pj.parent, post, token, user_id)
        post["status"] = "publicado" if not a.force else "teste-publicado"
        post["instagramMediaId"] = mid
        post["publicadoEm"] = datetime.now(timezone.utc).isoformat()
        pj.write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Publicado. Media id {mid}")


if __name__ == "__main__":
    main()
