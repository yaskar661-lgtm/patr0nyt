import json
from pathlib import Path
from urllib.parse import urljoin
import requests

CHANNELS_FILE = Path("yt_channels.json")
OUTPUT_DIR = Path("playlists")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}


def get_redirected_url(url: str) -> str | None:
    response = requests.get(
        url,
        headers=HEADERS,
        allow_redirects=False,
        stream=True,
        timeout=15,
    )
    try:
        location = response.headers.get("Location")
        if location:
            return urljoin(url, location)
    finally:
        response.close()

    followed = requests.get(
        url,
        headers=HEADERS,
        allow_redirects=True,
        stream=True,
        timeout=15,
    )
    try:
        if followed.url and followed.url != url:
            return followed.url
        return None
    finally:
        followed.close()


def build_playlist(m3u8_url: str) -> str:
    return (
        "#EXTM3U\n"
        "#EXT-X-VERSION:3\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=1280000,RESOLUTION=1280x720\n"
        f"{m3u8_url}\n"
    )


def main() -> None:
    if not CHANNELS_FILE.exists():
        raise FileNotFoundError(f"{CHANNELS_FILE} bulunamadı.")

    channels = json.loads(CHANNELS_FILE.read_text(encoding="utf-8"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for entry in channels:
        name = entry["name"] if isinstance(entry, dict) else str(entry)
        base_url = f"http://87.121.104.29:1071/{name}/stream.m3u8?token=7eddfe4b18212e2de6994d3167fe69da"

        try:
            m3u8_url = get_redirected_url(base_url)
            if not m3u8_url:
                print(f"[UYARI] {name}: Yönlenen URL bulunamadı.")
                continue

            playlist_content = build_playlist(m3u8_url)
            out_file = OUTPUT_DIR / f"{name}.m3u8"
            out_file.write_text(playlist_content, encoding="utf-8")
            print(f"[OK] {name} -> {out_file}")
        except requests.RequestException as exc:
            print(f"[HATA] {name}: {exc}")


if __name__ == "__main__":
    main()
