import json
from pathlib import Path
import re
from urllib.parse import parse_qs, quote, unquote, urlparse
import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

urllib3.disable_warnings(InsecureRequestWarning)

CHANNELS_FILE = Path("yt_channels.json")
OUTPUT_DIR = Path("playlists")
PROXY_BASE = "https://palxlendimgaliba1010.mywire.org/proxy.php?url="
TOKEN_SOURCE_TARGET = "https://link.testworkery0.workers.dev/patron.m3u"
TOKEN_SOURCE_URL = f"{PROXY_BASE}{quote(TOKEN_SOURCE_TARGET, safe='')}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}

ASKINEVAYT_TOKEN_URL_PATTERN = re.compile(
    r"http://87\.121\.104\.29:1071/askinevayt/stream\.m3u8\?token=[^\s\"'<>\\&]+"
)
SEG_TS_PATTERN = re.compile(r"https://[^\s\"'<>\\]+?seg\.ts")
SQ_TAIL_PATTERN = re.compile(r"/sq/.*$")


def fetch_latest_token() -> str | None:
    response = requests.get(TOKEN_SOURCE_URL, headers=HEADERS, timeout=20, verify=False)
    try:
        content = unquote(response.text or "")
        match = ASKINEVAYT_TOKEN_URL_PATTERN.search(content)
        if not match:
            return None

        matched_url = match.group(0)
        parsed = urlparse(matched_url)
        token_values = parse_qs(parsed.query).get("token")
        if token_values and token_values[0]:
            return token_values[0]

        fallback_match = re.search(r"[?&]token=([^&\s\"'<>]+)", matched_url)
        return fallback_match.group(1) if fallback_match else None
    finally:
        response.close()


def extract_param(pattern_name: str, text: str) -> str | None:
    match = re.search(rf"/{re.escape(pattern_name)}/([^/]+)", text)
    return match.group(1) if match else None


def build_googlevideo_m3u8_from_content(raw_content: str) -> str | None:
    decoded = unquote(raw_content).replace("\\/", "/")

    seg_match = SEG_TS_PATTERN.search(decoded)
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


def fetch_via_proxy(base_url: str) -> tuple[str | None, str]:
    proxy_url = f"{PROXY_BASE}{quote(base_url, safe='')}"
    response = requests.get(proxy_url, headers=HEADERS, timeout=20, verify=False)
    try:
        raw_content = response.text or ""
        if not raw_content:
            return None, ""
        m3u8_url = build_googlevideo_m3u8_from_content(raw_content)
        return m3u8_url, raw_content
    finally:
        response.close()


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

    token = fetch_latest_token()
    if not token:
        raise RuntimeError("Güncel token patron.m3u içeriğinde bulunamadı.")

    print(f"[INFO] Güncel token alındı: {token}")

    channels = json.loads(CHANNELS_FILE.read_text(encoding="utf-8"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for entry in channels:
        name = entry["name"] if isinstance(entry, dict) else str(entry)
        base_url = f"http://87.121.104.29:1071/{name}/stream.m3u8?token={token}"

        try:
            m3u8_url, raw_content = fetch_via_proxy(base_url)
            if not m3u8_url:
                print(f"[UYARI] {name}: m3u8 oluşturulamadı. Tam content:\n{raw_content}")
                continue

            playlist_content = build_playlist(m3u8_url)
            out_file = OUTPUT_DIR / f"{name}.m3u8"
            out_file.write_text(playlist_content, encoding="utf-8")
            print(f"[OK] {name} -> {out_file}")
        except requests.RequestException as exc:
            print(f"[HATA] {name}: {exc}")


if __name__ == "__main__":
    main()
