# Media News Radar · 全球政经财经与科技要闻雷达

> **Companion project to [Agentic AI Radar](https://github.com/vicfeelingz/agentic-ai-radar).**
> Curated **official public RSS feeds** (headlines & lead summaries only) from globally influential politics, finance, business, tech, and AI media outlets — paired with curated browser bookmarks and a zero-dependency Python 3 fetcher.

---

## What's Inside (100% Official Public RSS · Zero Lock-In)

| File / Path | What It Is |
| :--- | :--- |
| **[`media-news.opml`](./media-news.opml)** | **38 live-verified official RSS feeds** from **17 Tier-1 outlets**, grouped into 5 folders: `01 AI` (8) · `02 Tech` (7) · `03 Business & Markets` (9) · `04 US & Geopolitics` (9) · `05 China & Asia` (5) |
| **[`media-bookmarks.html`](./media-bookmarks.html)** | Clean browser bookmark pack (root folder: `Media`, 5 subfolders, **31 curated homepages & AI sections**, including Caixin CN / Caixin Global / LatePost / Nikkei Asia / Stratechery / Reuters / Barron's) |
| **[`media_digest.py`](./media_digest.py)** | Zero-dependency Python 3 standard-library RSS fetcher & health checker with retry & `--check-out` Markdown export (**no API key, no model lock-in**) |

---

## Covered Media Outlets (Tier-1 Global Signal Only)

- **Global Finance & Markets**: Financial Times (FT) · Wall Street Journal (WSJ) · Bloomberg · The Economist · Barron's *(bookmark)* · Reuters *(bookmark)* · CNBC *(bookmark)*
- **US & Geopolitics**: New York Times (NYT) · Washington Post · Foreign Affairs · Foreign Policy · Semafor
- **China & Asia**: Caixin 中文 *(bookmark)* · Caixin Global *(bookmark)* · 晚点 LatePost *(bookmark)* · Nikkei Asia *(bookmark)* · South China Morning Post (SCMP) · Rest of World *(bookmark)*
- **Tech & AI Industry**: The Information · Stratechery *(bookmark)* · MIT Technology Review (AI) · WIRED (AI) · TechCrunch (AI) · The Verge (AI) · Ars Technica · The Decoder · VentureBeat AI *(bookmark)*

> *Note: Official RSS feeds from subscription publishers legitimately syndicate public headlines, lead summaries, timestamps, and links. Reading full articles on publisher websites requires your own subscription.*

---

## Quickstart

### 1. Import Bookmarks & RSS
- **Browser Bookmarks**: Download [`media-bookmarks.html`](./media-bookmarks.html) → Bookmark Manager → Import Bookmarks (creates an isolated `Media` folder).
- **RSS Reader**: Download [`media-news.opml`](./media-news.opml) → Import OPML into Folo / NetNewsWire / Inoreader / Feedly / FreshRSS (grouped under `Media News / ...`).

### 2. Fetch Recent Headlines & Check Feed Health (Local Any-AI Mode)
```bash
python media_digest.py --days 1
python media_digest.py --days 7
python media_digest.py --check --check-out digests/health-check.md
```
The fetched Markdown file under `digests/` can be dropped into **any AI** (Gemini, ChatGPT, Claude, DeepSeek, Kimi, etc.) for custom synthesis.
