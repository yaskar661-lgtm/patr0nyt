import json
from pathlib import Path
import requests

CHANNELS_FILE = Path("yt_channels.json")
OUTPUT_DIR = Path("playlists")
BASE_URL = f"http://87.121.104.29:1071/{name}/stream.m3u8?token=7eddfe4b18212e2de6994d3167fe69da"
HEADERS = {
    "User-Agent": "Mozilla/5.0"
}


def get_redirect_location(url: str) -> str | None:
    response = requests.get(url, headers=HEADERS, allow_redirects=False, timeout=15)
    if response.status_code in (301, 302, 303, 307, 308):
        return response.headers.get("Location")
    return None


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
        target_url = BASE_URL.format(name=name)

        try:
            redirected_url = get_redirect_location(target_url)
            if not redirected_url:
                print(f"[UYARI] {name}: Location başlığı dönmedi.")
                continue

            playlist_content = build_playlist(redirected_url)
            out_file = OUTPUT_DIR / f"{name}.m3u8"
            out_file.write_text(playlist_content, encoding="utf-8")
            print(f"[OK] {name} -> {out_file}")
        except requests.RequestException as exc:
            print(f"[HATA] {name}: {exc}")


if __name__ == "__main__":
    main()
