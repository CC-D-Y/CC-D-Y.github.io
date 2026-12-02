"""
C.C. Portfolio & Dev Log — 輕量級純 Python 靜態網站生成器

使用方式：
  python build.py            # 建置靜態網站到 dist/
  python build.py --serve    # 建置並在 http://127.0.0.1:8080 啟動本機預覽伺服器

新增內容超簡單：
  - 新增作品：在 content/projects/ 放入一個 .md 檔
  - 新增開發日誌：在 content/devlog/ 放入一個 .md 檔
  - 推上 GitHub 後，GitHub Actions 會自動執行本腳本並部署到 https://cc-d-y.github.io/
"""

from __future__ import annotations

import argparse
import html
import http.server
import math
import os
import re
import shutil
import socketserver
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
DIST_DIR = ROOT / "dist"

SITE_CONFIG: dict[str, Any] = {
    "name": "C.C.",
    "title": "C.C. — Portfolio & Dev Log",
    "description": "結合生物資訊研究底子與 AI 應用開發的工程筆記與作品集",
    "url": "https://cc-d-y.github.io",
    "github": "https://github.com/CC-D-Y",
    "year": datetime.now().year,
}


@dataclass
class Entry:
    slug: str
    section: str  # "projects" | "devlog"
    title: str
    date: str
    summary: str
    tags: list[str]
    html_content: str
    toc_html: str
    reading_minutes: int
    featured: bool = False
    order: int = 99
    highlight: str = ""
    role: str = ""
    github: str = ""
    demo_link: str = ""
    demo_label: str = ""
    cover: str = ""
    category: str = ""
    metrics: list[dict[str, str]] = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"/{self.section}/{self.slug}/"


def parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """解析 Markdown 檔案頂部的 YAML frontmatter。"""
    text = raw_text.lstrip("\ufeff")
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            meta = yaml.safe_load(parts[1]) or {}
            body = parts[2].lstrip("\r\n")
            return meta, body
    return {}, text


def extract_mermaid_blocks(md_text: str) -> tuple[str, dict[str, str]]:
    """先抽離 ```mermaid 區塊，避免 Markdown 解析器動到箭頭與換行。"""
    pattern = re.compile(r"```mermaid\s*\r?\n(.*?)\r?\n```", re.DOTALL)
    placeholders: dict[str, str] = {}

    def _replace(match: re.Match[str]) -> str:
        token = f"MERMAID_PLACEHOLDER_{len(placeholders)}"
        placeholders[token] = match.group(1).strip()
        return f"\n\n<p>{token}</p>\n\n"

    return pattern.sub(_replace, md_text), placeholders


def ensure_blank_line_before_lists(md_text: str) -> str:
    """確保清單項目（- / * / 1.）緊接在一般段落後時自動補上空行，讓 Python-Markdown 正確轉成清單。"""
    lines = md_text.splitlines()
    out: list[str] = []
    in_fence = False
    list_re = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        if (
            not in_fence
            and out
            and list_re.match(line)
            and out[-1].strip() != ""
            and not list_re.match(out[-1])
            and not out[-1].lstrip().startswith(("#", ">", "|", "<"))
        ):
            out.append("")
        out.append(line)
    return "\n".join(out)


def estimate_reading_minutes(text: str) -> int:
    """估算中英文混合文章的閱讀時間（分鐘）。"""
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_words = len(re.findall(r"[A-Za-z0-9_]+", text))
    minutes = (cjk_chars / 350.0) + (en_words / 200.0)
    return max(1, math.ceil(minutes))


def render_markdown(md_text: str) -> tuple[str, str]:
    """把 Markdown 轉為 HTML 與側邊目錄（TOC）。"""
    prepped, mermaid_map = extract_mermaid_blocks(md_text)
    prepped = ensure_blank_line_before_lists(prepped)
    md = markdown.Markdown(
        extensions=[
            "fenced_code",
            "codehilite",
            "tables",
            "toc",
            "attr_list",
            "md_in_html",
            "sane_lists",
        ],
        extension_configs={
            "codehilite": {
                "css_class": "highlight",
                "guess_lang": False,
                "noclasses": False,
            },
            "toc": {
                "permalink": False,
                "toc_depth": "2-3",
            },
        },
    )
    html_out = md.convert(prepped)
    for token, diagram_code in mermaid_map.items():
        escaped = html.escape(diagram_code)
        block_html = f'<div class="mermaid-wrap"><pre class="mermaid">{escaped}</pre></div>'
        html_out = html_out.replace(f"<p>{token}</p>", block_html)
    toc_out = getattr(md, "toc", "")
    # 如果沒有任何標題就不顯示空目錄
    if "<li>" not in toc_out:
        toc_out = ""
    return html_out, toc_out


def load_section(section: str) -> list[Entry]:
    """讀取 content/<section>/*.md 並依 order（作品）或日期（日誌）排序。"""
    folder = CONTENT_DIR / section
    if not folder.exists():
        return []

    entries: list[Entry] = []
    for path in sorted(folder.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        if meta.get("draft", False):
            continue

        html_content, toc_html = render_markdown(body)
        date_val = meta.get("date", "")
        date_str = date_val.strftime("%Y-%m-%d") if hasattr(date_val, "strftime") else str(date_val)

        entries.append(
            Entry(
                slug=str(meta.get("slug") or path.stem),
                section=section,
                title=str(meta.get("title") or path.stem),
                date=date_str,
                summary=str(meta.get("summary") or ""),
                tags=[str(t) for t in (meta.get("tags") or [])],
                html_content=html_content,
                toc_html=toc_html,
                reading_minutes=estimate_reading_minutes(body),
                featured=bool(meta.get("featured", False)),
                order=int(meta.get("order", 99)),
                highlight=str(meta.get("highlight") or ""),
                role=str(meta.get("role") or ""),
                github=str(meta.get("github") or ""),
                demo_link=str(meta.get("demo_link") or ""),
                demo_label=str(meta.get("demo_label") or ""),
                cover=str(meta.get("cover") or ""),
                category=str(meta.get("category") or ""),
                metrics=list(meta.get("metrics") or []),
            )
        )

    if section == "projects":
        entries.sort(key=lambda e: (e.order, e.date), reverse=False)
    else:
        entries.sort(key=lambda e: e.date, reverse=True)
    return entries


def collect_all_tags(entries: list[Entry]) -> list[str]:
    seen: dict[str, int] = {}
    for entry in entries:
        for tag in entry.tags:
            seen[tag] = seen.get(tag, 0) + 1
    return [tag for tag, _ in sorted(seen.items(), key=lambda kv: (-kv[1], kv[0].lower()))]


def write_html(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def generate_pygments_css() -> str:
    """為深色與淺色模式分別產生 Pygments 程式碼高亮樣式。"""
    dark_css = HtmlFormatter(style="monokai").get_style_defs(".highlight")
    light_css = HtmlFormatter(style="friendly").get_style_defs('[data-theme="light"] .highlight')
    return f"/* Auto-generated Pygments themes */\n{dark_css}\n\n{light_css}\n"


def build_site() -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # 複製靜態檔案（CSS / JS）與文章圖片資產
    shutil.copytree(STATIC_DIR, DIST_DIR / "static")
    (DIST_DIR / "static" / "pygments.css").write_text(generate_pygments_css(), encoding="utf-8")
    assets_src = CONTENT_DIR / "assets"
    if assets_src.exists():
        shutil.copytree(assets_src, DIST_DIR / "assets")
    # 告訴 GitHub Pages 不要用 Jekyll 處理底線目錄
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )

    projects = load_section("projects")
    devlogs = load_section("devlog")
    project_tags = collect_all_tags(projects)
    devlog_tags = collect_all_tags(devlogs)

    # 1. 首頁
    write_html(
        DIST_DIR / "index.html",
        env.get_template("index.html").render(
            site=SITE_CONFIG,
            active_nav="home",
            page_title=SITE_CONFIG["title"],
            page_description=SITE_CONFIG["description"],
            projects=projects,
            featured_projects=[p for p in projects if p.featured] or projects[:4],
            recent_devlogs=devlogs[:4],
        ),
    )

    # 2. 作品集總覽
    write_html(
        DIST_DIR / "projects" / "index.html",
        env.get_template("projects.html").render(
            site=SITE_CONFIG,
            active_nav="projects",
            page_title=f"精選作品 — {SITE_CONFIG['name']}",
            page_description="AI 助理系統、深度學習研究、機器人與生資分析專案作品集",
            projects=projects,
            all_tags=project_tags,
        ),
    )

    # 3. 開發日誌列表
    write_html(
        DIST_DIR / "devlog" / "index.html",
        env.get_template("devlog.html").render(
            site=SITE_CONFIG,
            active_nav="devlog",
            page_title=f"開發日誌 — {SITE_CONFIG['name']}",
            page_description="記錄系統設計思維、除錯踩坑與程式學習筆記",
            devlogs=devlogs,
            all_tags=devlog_tags,
        ),
    )

    # 4. 關於我
    write_html(
        DIST_DIR / "about" / "index.html",
        env.get_template("about.html").render(
            site=SITE_CONFIG,
            active_nav="about",
            page_title=f"關於我 — {SITE_CONFIG['name']}",
            page_description="關於 C.C. 的技術背景、學習歷程與聯絡方式",
            project_count=len(projects),
            devlog_count=len(devlogs),
        ),
    )

    # 5. 個別作品頁 & 個別開發日誌頁
    article_tpl = env.get_template("article.html")
    for section, items in (("projects", projects), ("devlog", devlogs)):
        for idx, entry in enumerate(items):
            prev_entry = items[idx - 1] if idx > 0 else None
            next_entry = items[idx + 1] if idx + 1 < len(items) else None
            write_html(
                DIST_DIR / section / entry.slug / "index.html",
                article_tpl.render(
                    site=SITE_CONFIG,
                    active_nav=section,
                    page_title=f"{entry.title} — {SITE_CONFIG['name']}",
                    page_description=entry.summary or SITE_CONFIG["description"],
                    entry=entry,
                    prev_entry=prev_entry,
                    next_entry=next_entry,
                ),
            )

    print(
        f"[OK] Built site -> {DIST_DIR} "
        f"({len(projects)} projects, {len(devlogs)} devlog entries)"
    )


def serve_dist(port: int) -> None:
    os.chdir(DIST_DIR)
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"[SERVE] Local preview running at http://127.0.0.1:{port}/ (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build C.C. static portfolio & dev log site.")
    parser.add_argument("--serve", action="store_true", help="Build and start a local preview server.")
    parser.add_argument("--port", type=int, default=8765, help="Port for --serve (default: 8765).")
    args = parser.parse_args()

    build_site()
    if args.serve:
        serve_dist(args.port)


if __name__ == "__main__":
    main()
