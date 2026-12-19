"""めんたるIGにリールを1本投稿する（手動実行用）。
使い方: python3 post_reel.py reels/<名前>.mp4 reels/<名前>.txt [--check]
動画は Instagram の「再開可能アップロード」で直接送る（公開URLを渡さない方式）。"""
import json, os, sys, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode

TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
UID = os.environ.get("IG_USER_ID", "")
API = "https://graph.instagram.com/v22.0" if TOKEN.startswith("IGAA") else "https://graph.facebook.com/v22.0"


def api(method, path, **params):
    params["access_token"] = TOKEN
    data = urlencode(params).encode()
    url = f"{API}/{path}"
    req = Request(url if method == "POST" else f"{url}?{data.decode()}", data=data if method == "POST" else None, method=method)
    try:
        with urlopen(req, timeout=120) as r:
            return json.load(r)
    except HTTPError as e:
        raise RuntimeError(f"{path}: {json.load(e).get('error', {}).get('message', str(e))}") from None


def main():
    video, cap = Path(sys.argv[1]), Path(sys.argv[2])
    caption = cap.read_text(encoding="utf-8").strip()
    if not TOKEN or not UID:
        raise SystemExit("[ERROR] IG_ACCESS_TOKEN / IG_USER_ID が未設定")
    me = api("GET", UID, fields="username")
    print("アカウント:", me.get("username"), "/ 動画:", video.name, f"{video.stat().st_size/1e6:.1f}MB / キャプション {len(caption)}文字")
    if "--check" in sys.argv:
        return
    tags = [t.strip().lstrip("@") for t in os.environ.get("IG_USER_TAGS", "").split(",") if t.strip()]
    extra = {"user_tags": json.dumps([{"username": t} for t in tags])} if tags else {}
    print("タグ付け:", tags or "なし")
    c = api("POST", f"{UID}/media", media_type="REELS", upload_type="resumable", caption=caption, share_to_feed="true", **extra)
    cid, uri = c["id"], c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v22.0/{c['id']}"
    body = video.read_bytes()
    req = Request(uri, data=body, method="POST", headers={"Authorization": f"OAuth {TOKEN}", "offset": "0", "file_size": str(len(body))})
    try:
        with urlopen(req, timeout=600) as r:
            print("アップロード:", json.load(r))
    except HTTPError as e:
        raise RuntimeError(f"upload: {e.read().decode()[:300]}") from None
    for i in range(60):
        st = api("GET", cid, fields="status_code,status")
        print("処理状況:", st.get("status_code"))
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"処理エラー: {st.get('status')}")
        time.sleep(10)
    else:
        raise RuntimeError("処理が終わらない（10分）")
    mid = api("POST", f"{UID}/media_publish", creation_id=cid)["id"]
    link = api("GET", mid, fields="permalink").get("permalink")
    print("投稿完了:", mid, link)


if __name__ == "__main__":
    main()
