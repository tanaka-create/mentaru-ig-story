"""めんたるIGにリールを1本投稿する（手動実行用）。
使い方: python3 post_reel.py reels/<名前>.mp4 reels/<名前>.txt [--check]
動画は公開リポジトリの raw URL（コミット固定）を Instagram に取り込ませる（再開可能アップロードは ProcessingFailedError で失敗したため 2026-12-19 変更）。"""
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
    req = Request(url if method == "POST" else f"{url}?{data.decode()}", data=data if method == "POST" else None, method=method)  # GET/DELETE はクエリで送る
    try:
        with urlopen(req, timeout=120) as r:
            return json.load(r)
    except HTTPError as e:
        raise RuntimeError(f"{path}: {json.load(e).get('error', {}).get('message', str(e))}") from None


def main():
    if sys.argv[1] == "--delete":
        mid = sys.argv[2]
        print("削除する投稿:", api("GET", mid, fields="permalink,timestamp"))
        print("削除結果:", api("DELETE", mid))
        return
    video, cap = Path(sys.argv[1]), Path(sys.argv[2])
    caption = cap.read_text(encoding="utf-8").strip()
    if not TOKEN or not UID:
        raise SystemExit("[ERROR] IG_ACCESS_TOKEN / IG_USER_ID が未設定")
    me = api("GET", UID, fields="username")
    print("アカウント:", me.get("username"), "/ 動画:", video.name, f"{video.stat().st_size/1e6:.1f}MB / キャプション {len(caption)}文字")
    if "--check" in sys.argv:
        for m in api("GET", f"{UID}/media", fields="id,media_type,timestamp,permalink", limit=4).get("data", []):
            print("最近の投稿:", m.get("id"), m.get("media_type"), m.get("timestamp"), m.get("permalink"))
        return
    tags = [t.strip().lstrip("@") for t in os.environ.get("IG_USER_TAGS", "").split(",") if t.strip()]
    extra = {"user_tags": json.dumps([{"username": t} for t in tags])} if tags else {}
    print("タグ付け:", tags or "なし")
    sha = os.environ.get("GITHUB_SHA", "main")
    url = f"https://raw.githubusercontent.com/tanaka-create/mentaru-ig-story/{sha}/{video.as_posix()}"
    print("動画URL:", url)
    c = api("POST", f"{UID}/media", media_type="REELS", video_url=url, caption=caption, share_to_feed="true", **extra)
    cid = c["id"]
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
