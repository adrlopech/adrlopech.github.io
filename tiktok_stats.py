"""Pide a TikTok el último vídeo de cada cuenta y escribe tiktok.json (sin tokens),
que GitHub Pages publica en https://adrlopech.github.io/tiktok.json.

Lee todo de variables de entorno (secretos de GitHub):
  TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET
  TIKTOK_REFRESH_SILICONVERDICT, TIKTOK_REFRESH_CHRONICLESOFHISTORYTV
Si TikTok devuelve un refresh token nuevo, lo escribe en new_tokens.env
para que el workflow actualice el secreto (ese archivo nunca se sube al repo).
"""
import json, os, time, urllib.parse, urllib.request

ACCOUNTS = ["siliconverdict", "chroniclesofhistorytv"]
OUT = "tiktok.json"


def post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def access_token(account, new_tokens):
    env_name = "TIKTOK_REFRESH_" + account.upper()
    refresh = os.environ[env_name]
    body = urllib.parse.urlencode({
        "client_key": os.environ["TIKTOK_CLIENT_KEY"],
        "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token",
        "refresh_token": refresh,
    }).encode()
    j = post("https://open.tiktokapis.com/v2/oauth/token/", body,
             {"Content-Type": "application/x-www-form-urlencoded"})
    if "access_token" not in j:
        raise RuntimeError(f"No se pudo renovar el token de {account}: {j.get('error_description') or j.get('error')}")
    if j.get("refresh_token") and j["refresh_token"] != refresh:
        new_tokens[env_name] = j["refresh_token"]
    return j["access_token"]


def latest_video(account, new_tokens):
    token = access_token(account, new_tokens)
    url = "https://open.tiktokapis.com/v2/video/list/?fields=id,title,view_count,like_count,create_time,share_url"
    j = post(url, json.dumps({"max_count": 1}).encode(),
             {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    err = j.get("error", {})
    if err.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok respondió para {account}: {err.get('message')}")
    videos = (j.get("data") or {}).get("videos") or []
    if not videos:
        return None
    v = videos[0]
    return {
        "id": v.get("id"),
        "title": v.get("title") or "",
        "views": v.get("view_count"),
        "likes": v.get("like_count"),
        "created": v.get("create_time"),
        "url": v.get("share_url") or f"https://www.tiktok.com/@{account}/video/{v.get('id')}",
    }


def main():
    try:
        with open(OUT) as f:
            old = json.load(f)
    except Exception:
        old = {}
    out, new_tokens, ok = {"at": int(time.time() * 1000)}, {}, 0
    for a in ACCOUNTS:
        try:
            out[a] = latest_video(a, new_tokens)
            ok += 1
        except Exception as e:
            print("ERROR", a, e)
            out[a] = old.get(a)  # conserva el último dato bueno
    if ok:
        with open(OUT, "w") as f:
            json.dump(out, f, ensure_ascii=False)
    if new_tokens:
        with open("new_tokens.env", "w") as f:
            for k, v in new_tokens.items():
                f.write(f"{k}={v}\n")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
