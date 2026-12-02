# C.C. — Portfolio & Dev Log

個人作品集與開發學習日誌靜態網站，部署於 **`https://cc-d-y.github.io/`**。

採用極簡、零黑箱的 **純 Python 靜態網站生成器**（`build.py` + Jinja2 + Markdown + Pygments + Mermaid.js），只需要寫 Markdown 檔，推上 GitHub 就會透過 GitHub Actions 全自動套用設計排版並上線。

---

## 日常新增內容超簡單

### 新增一篇開發日誌
在 `content/devlog/` 放一個新的 `.md` 檔，例如 `content/devlog/2026-12-10-my-note.md`：

```markdown
---
title: "文章標題"
slug: "my-note"
date: "2026-12-10"
category: "學習筆記"
summary: "一句話簡介這篇文章的重點。"
tags:
  - Python
  - Notes
---

## 正文開始
直接寫 Markdown，程式碼與 Mermaid 流程圖都會自動套好排版！
```

### 新增一個作品案例
在 `content/projects/` 放一個 `.md` 檔（可加上 `featured: true`、`order: 1`、`highlight`、`github`、`metrics`），圖片放在 `content/assets/<專案名>/` 即可。

---

## 本機預覽

```powershell
# 第一次使用建立虛擬環境
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 建置並開啟本機預覽（http://127.0.0.1:8765）
.\.venv\Scripts\python.exe build.py --serve
```

## 自動部署流程

推送至 GitHub `main` 分支後，`.github/workflows/deploy.yml` 會自動執行 `python build.py` 並發布 `dist/` 至 GitHub Pages。
