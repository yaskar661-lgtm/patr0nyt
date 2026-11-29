import json
from pathlib import Path
import re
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

SEG_TS_PATTERN = re.compile(r"https://[^\s\"'<>]+?seg\.ts")
SQ_TAIL_PATTERN = re.compile(r"/sq/.*$")


def extract_param(pattern_name: str, text: str) -> str | None:
    match = re.search(rf"/{re.escape(pattern_name)}/([^/]+)", text)
    return match.group(1) if match else None


def build_googlevideo_m3u8_from_content(content: str) -> str | None:
    seg_match = SEG_TS_PATTERN.search(content)
    if not seg_match:
        return None

    seg_url = seg_match.group(0)
    final_m3u8_url = SQ_TAIL_PATTERN.sub("", seg_url)

    expire = extract_param("expire", final_m3u8_url)
    ei = extract_param("ei", final_m3u8_url)
    ip = extract_param("ip", final_m3u8_url)
    id_val = extract_param("id", final_m3u8_url)
    itag = extract_param("itag", final_m3u8_url)
    source = extract_param("source", final_m3u8_url)

    new_line_match = re.search(r"(/requiressl/.*?)(?=/playlist\.m3u8|$)", final_m3u8_url)
    new_line = new_line_match.group(1) if new_line_match else ""

    if not all([expire, ei, ip, id_val, itag, source]):
        return None

    return (
        f"https://manifest.googlevideo.com/api/manifest/hls_playlist/"
        f"expire/{expire}/ei/{ei}/ip/{ip}/id/{id_val}/itag/{itag}/source/{source}{new_line}"
    )


def resolve_m3u8_url(url: str) -> tuple[str | None, str]:
    last_content = ""

    response = requests.get(
        url,
        headers=HEADERS,
        allow_redirects=False,
        timeout=15,
    )
    try:
        location = response.headers.get("Location")
        if location:
            return urljoin(url, location), last_content

        content = response.text or ""
        if content:
            last_content = content
            from_body = build_googlevideo_m3u8_from_content(content)
            if from_body:
                return from_body, last_content
    finally:
        response.close()

    followed = requests.get(
        url,
        headers=HEADERS,
        allow_redirects=True,
        timeout=15,
    )
    try:
        if followed.url and followed.url != url:
            return followed.url, last_content

        body = followed.text or ""
        if body:
            last_content = body
            return build_googlevideo_m3u8_from_content(body), last_content

        return None, last_content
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
            m3u8_url, raw_content = resolve_m3u8_url(base_url)
            if not m3u8_url:
                print(f"[UYARI] {name}: URL veya seg.ts bulunamadı. Tam content:\n{raw_content}")
                continue

            playlist_content = build_playlist(m3u8_url)
            out_file = OUTPUT_DIR / f"{name}.m3u8"
            out_file.write_text(playlist_content, encoding="utf-8")
            print(f"[OK] {name} -> {out_file}")
        except requests.RequestException as exc:
            print(f"[HATA] {name}: {exc}")


if __name__ == "__main__":
    main()
