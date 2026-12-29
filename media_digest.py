#!/usr/bin/env python3
"""
Media News Radar - Official RSS Fetcher & Health Checker (Zero-Dependency Python 3)

Usage:
  python media_digest.py --days 1     # Fetch last 24h headlines & leads -> digests/media-raw-1d-YYYY-MM-DD.md
  python media_digest.py --days 7     # Fetch last 7d headlines & leads
  python media_digest.py --check      # Check HTTP status & latest update date of all 38 feeds
  python media_digest.py --check --check-out digests/health-check.md
                                      # Export feed health report as Markdown
"""

from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import gzip
import html
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
OPML_PATH = ROOT / "media-news.opml"
DIGEST_DIR = ROOT / "digests"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
}


def load_opml_feeds() -> list[tuple[str, str, str]]:
    tree = ET.parse(OPML_PATH)
    body = tree.getroot().find("body")
    feeds: list[tuple[str, str, str]] = []
    if body is None:
        return feeds
    for folder in body.findall("outline"):
        folder_name = folder.attrib.get("text") or folder.attrib.get("title") or "Uncategorized"
        for item in folder.findall("outline"):
            xml_url = item.attrib.get("xmlUrl")
            title = item.attrib.get("text") or item.attrib.get("title") or xml_url or ""
            if xml_url:
                feeds.append((folder_name, title, xml_url))
    return feeds


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_date(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    s = raw.strip()
    try:
        parsed = email.utils.parsedate_to_datetime(s)
        if parsed is not None:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            return parsed.astimezone(dt.timezone.utc)
    except Exception:
        pass
    try:
        parsed = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except Exception:
        pass
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            return dt.datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        except Exception:
            pass
    return None


def local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1].lower()


def parse_entries(xml_bytes: bytes) -> list[dict]:
    cleaned = xml_bytes.lstrip(b"\xef\xbb\xbf \t\r\n")
    try:
        root = ET.fromstring(cleaned)
    except ET.ParseError:
        text = cleaned.decode("utf-8", errors="ignore")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
        root = ET.fromstring(text.encode("utf-8"))

    entries: list[dict] = []
    channel_el = root.find("channel")
    if local_tag(root.tag) == "rss" or channel_el is not None:
        channel = channel_el if channel_el is not None else root
        for item in channel.findall("item"):
            title = strip_html(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            pub = item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")
            desc = item.findtext("description") or ""
            entries.append({
                "title": title,
                "link": link,
                "date": parse_date(pub),
                "summary": strip_html(desc)[:240],
            })
    else:
        for entry in root:
            if local_tag(entry.tag) != "entry":
                continue
            title = link = desc = ""
            pub = None
            for child in entry:
                t = local_tag(child.tag)
                if t == "title" and child.text:
                    title = strip_html(child.text)
                elif t == "link":
                    href = child.attrib.get("href", "")
                    if href and (not link or child.attrib.get("rel", "alternate") == "alternate"):
                        link = href
                elif t in ("published", "updated") and child.text:
                    if pub is None or t == "published":
                        pub = child.text.strip()
                elif t in ("summary", "content") and child.text and not desc:
                    desc = strip_html(child.text)[:240]
            entries.append({"title": title, "link": link, "date": parse_date(pub), "summary": desc})
    return entries


def fetch_feed(task: tuple[str, str, str], retries: int = 1, retry_delay: float = 1.5) -> dict:
    folder, title, url = task
    last_error = ""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read(20_000_000)
                if resp.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
            entries = parse_entries(raw)
            latest = max((e["date"] for e in entries if e["date"]), default=None)
            return {
                "ok": True,
                "folder": folder,
                "title": title,
                "url": url,
                "entries": entries,
                "latest": latest,
                "error": None,
                "attempts": attempt + 1,
            }
        except urllib.error.HTTPError as e:
            last_error = f"HTTP {e.code}"
        except Exception as e:
            last_error = f"{type(e).__name__}: {e}"
        if attempt < retries:
            time.sleep(retry_delay)

    return {
        "ok": False,
        "folder": folder,
        "title": title,
        "url": url,
        "entries": [],
        "latest": None,
        "error": last_error,
        "attempts": retries + 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Media News Radar RSS fetcher & health checker")
    parser.add_argument("--days", type=int, default=1, help="Lookback window in days (default: 1 for daily brief)")
    parser.add_argument("--check", action="store_true", help="Check health & recency of all media feeds")
    parser.add_argument("--check-out", type=Path, default=None, help="Export --check results to a Markdown file")
    parser.add_argument("--out", type=Path, default=None, help="Output markdown path")
    args = parser.parse_args()

    feeds = load_opml_feeds()
    with ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(fetch_feed, feeds))

    now = dt.datetime.now(dt.timezone.utc)
    if args.check:
        ok_cnt = 0
        failed_rows = []
        inactive_rows = []
        for r in results:
            if r["ok"]:
                ok_cnt += 1
                d_str = r["latest"].strftime("%Y-%m-%d") if r["latest"] else "unknown"
                age_days = (now - r["latest"]).days if r["latest"] else None
                stale = ""
                if age_days is not None and age_days > 30:
                    stale = f"  <-- INACTIVE ({age_days}d)"
                    inactive_rows.append((r, age_days))
                print(f"  [OK]   [{r['folder']:36}] {r['title']:34} latest={d_str} ({len(r['entries'])} items){stale}")
            else:
                failed_rows.append(r)
                print(f"  [FAIL] [{r['folder']:36}] {r['title']:34} -> {r['error']}")
        print(f"\nMedia RSS Health: {ok_cnt}/{len(results)} OK, {len(failed_rows)} failed, {len(inactive_rows)} inactive (>30d).")

        if args.check_out is not None:
            md_lines = [
                "# Media News Radar — Official RSS Health Check",
                "",
                f"> Checked at: `{now.strftime('%Y-%m-%d %H:%M UTC')}` | Total RSS: **{len(results)}** | OK: **{ok_cnt}** | Failed: **{len(failed_rows)}** | Inactive (>30d): **{len(inactive_rows)}**",
                "",
            ]
            if failed_rows:
                md_lines.extend([
                    "## Failed Media RSS Feeds (Fallback to Web Search)",
                    "",
                    "| Folder | Feed | Error | URL |",
                    "| :--- | :--- | :--- | :--- |",
                ])
                for r in failed_rows:
                    md_lines.append(f"| {r['folder']} | {r['title']} | `{r['error']}` | {r['url']} |")
                md_lines.append("")

            if inactive_rows:
                md_lines.extend([
                    "## Inactive Feeds (> 30 Days)",
                    "",
                    "| Folder | Feed | Latest | Age (Days) |",
                    "| :--- | :--- | :---: | :---: |",
                ])
                for r, age_days in sorted(inactive_rows, key=lambda x: x[1] or 0, reverse=True):
                    d_str = r["latest"].strftime("%Y-%m-%d") if r["latest"] else "unknown"
                    md_lines.append(f"| {r['folder']} | {r['title']} | `{d_str}` | **{age_days}d** |")
                md_lines.append("")

            md_lines.extend([
                "## All 38 Media RSS Feeds Status",
                "",
                "| Status | Folder | Feed | Latest | Age | Items |",
                "| :---: | :--- | :--- | :---: | :---: | :---: |",
            ])
            for r in results:
                if not r["ok"]:
                    md_lines.append(f"| FAIL | {r['folder']} | {r['title']} | — | `{r['error']}` | 0 |")
                else:
                    age_days = (now - r["latest"]).days if r["latest"] else None
                    d_str = r["latest"].strftime("%Y-%m-%d") if r["latest"] else "unknown"
                    age_str = f"{age_days}d" if age_days is not None else "N/A"
                    status_tag = "INACTIVE" if (age_days is not None and age_days > 30) else "OK"
                    md_lines.append(f"| {status_tag} | {r['folder']} | {r['title']} | `{d_str}` | {age_str} | {len(r['entries'])} |")
            md_lines.append("")

            args.check_out.parent.mkdir(parents=True, exist_ok=True)
            args.check_out.write_text("\n".join(md_lines), encoding="utf-8")
            print(f"Saved health check report -> {args.check_out}")
        return

    cutoff = now - dt.timedelta(days=args.days)
    today = dt.datetime.now().strftime("%Y-%m-%d")
    out_path = args.out or (DIGEST_DIR / f"media-raw-{args.days}d-{today}.md")

    lines = [
        f"# 全球顶级媒体原始头版汇总（近 {args.days} 天 · {today}）",
        "",
        f"> 生成时间：{now.strftime('%Y-%m-%d %H:%M UTC')} | 订阅媒体源：{len(feeds)} 个（覆盖 17 家顶级全球政经财经与科技/AI 媒体）",
        "> 提示：可将本文件发给任意 AI 进行筛选与摘要（如需覆盖无官方 RSS 媒体，可顺手补充财新网中文、Caixin Global、晚点 LatePost 与 Nikkei Asia 公开首页头版）。",
        "",
    ]

    grouped: dict[str, list[tuple[str, dict]]] = {}
    total = 0
    failed = []
    for r in results:
        if not r["ok"]:
            failed.append(r)
            continue
        recent = [e for e in r["entries"] if e["date"] and e["date"] >= cutoff]
        recent.sort(key=lambda x: x["date"], reverse=True)
        for e in recent:
            grouped.setdefault(r["folder"], []).append((r["title"], e))
            total += 1

    lines.append(f"**本期共抓到 {total} 条官方标题与导语**（抓取失败 {len(failed)} 源）。\n")
    for folder, pairs in grouped.items():
        lines.append(f"## {folder}（{len(pairs)} 条）\n")
        for src, e in pairs:
            d_str = e["date"].strftime("%m-%d %H:%M") if e["date"] else "N/A"
            lines.append(f"- **[{e['title']}]({e['link']})** — *{src}* · `{d_str}`")
            if e["summary"]:
                lines.append(f"  > {e['summary']}")
        lines.append("")

    if failed:
        lines.append("## 抓取失败源\n")
        for r in failed:
            lines.append(f"- {r['title']} (`{r['url']}`): `{r['error']}`")
        lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved {total} recent headlines -> {out_path}")


if __name__ == "__main__":
    main()
