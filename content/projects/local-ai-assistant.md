---
title: "Local AI Assistant — 自架跨平台本機 AI 助理系統"
slug: "local-ai-assistant"
date: "2026-12-03"
category: "AI 系統工程"
featured: true
order: 1
highlight: "Ollama + LINE / Discord / TG"
role: "系統架構設計 & 全端實作"
github: "https://github.com/CC-D-Y/local-ai-assistant"
demo_link: "https://cc-d-y.github.io/kitsune/"
demo_label: "訪客使用手冊"
summary: "以本機 Ollama 視覺語言模型為核心打造的私有 AI 助理，支援 LINE、Discord 與 Telegram。具備工具呼叫護欄、極速搜圖與即時新聞、看圖與檔案整理、訪客隔離匯出（exports/）、群組單次混合式提醒、AI × Web 團體旅遊分帳網頁系統、訪客分頁教學站、Docker 部署與 43 項 pytest 自動化測試。"
tags:
  - Python
  - Ollama
  - FastAPI
  - LINE Bot
  - SQLite
  - Docker
  - pytest
metrics:
  - label: "推論引擎"
    value: "Ollama (本機 GPU)"
  - label: "支援平台"
    value: "LINE / Discord / TG"
  - label: "多模態能力"
    value: "看圖 + PDF/Office"
  - label: "自動化測試"
    value: "43 pytest 全數通過"
---

## 背景與痛點

雲端 AI 訂閱服務雖然方便，但在日常使用與私密資料整理上仍有兩個痛點：一是長期月費與 API 呼叫計費成本，二是把個人筆記、工作文件與群組對話全部送上第三方雲端有隱私疑慮。

因此我利用自己電腦上的消費級顯卡（8GB VRAM）與 **Ollama**，從零設計並實作了一套**完全自架、可透過手機 LINE／Discord／Telegram 隨時呼叫的本機 AI 助理**，同時針對真實多人使用情境補齊了權限隔離、群組互動與系統維運機制。

---

## 系統整體架構

為了讓同一套 AI 核心能夠無痛接上不同通訊軟體，系統採用 **轉接器模式（Adapter Pattern）** 與 **依賴注入（Dependency Injection）** 設計，將「平台收發」與「AI 思考決策」完全解耦：

```mermaid
flowchart TD
    U["手機 LINE / Discord / Telegram"] --> A["Platform Adapters<br/>(line_bot / discord_bot / telegram_bot)"]
    A --> AR["ChatArchiver<br/>按日歸檔對話、媒體與對帳日誌"]
    A --> AG["AssistantAgent (核心大腦)<br/>權限分級 · 斜線指令 · ReAct 護欄迴圈"]
    AG --> OL["OllamaClient (/api/chat)<br/>qwen3-vl:4b 本機多模態推論"]
    AG <--> TR["ToolRegistry (工具箱)<br/>新聞檢索 · 搜圖/GIF · workspace · exports · 排程"]
    AG <--> DB["MemoryStore (SQLite)<br/>對話歷史 · 長期記憶 · 排程設定"]
    TL["TempLinkStore (/temp/file/*)<br/>限時多次下載與線上檢視"] --> A
    SP["SplitBillService + split_web.py<br/>/split/{token} 團體分帳 Web App"] <--> A
    SP <--> DB
    TR <--> SP
    SC["TaskScheduler (APScheduler)<br/>閒置 AI 潤飾 + 忙碌句庫備援"] --> DB
    SC --> A
```

---

## 核心工程設計亮點

### 1. ReAct 工具呼叫迴圈與「小模型確定性護欄（Guardrails）」
本機 4B 模型本身無法連網或操作檔案，且容易出現偷工減料或口頭幻覺。我在 `tools/__init__.py` 與 `agent.py` 建立 `ToolRegistry` 並加上多道確定性護欄：
- **台灣即時新聞與網頁搜尋**：整合 Google News 台灣繁中 RSS（按發布時間新到舊排序與近 3～7 天時效篩選）搭配多源搜尋備援，並強制附上真實新聞日期與原文網址（`/source`）。
- **圖片與會動的 GIF 搜尋**：驗證 HTTPS 圖片可用性後原生貼圖；針對 LINE `ImageMessage` 不支援 GIF 動畫的平台限制，自動改用 Tenor MP4 搭配 LINE `VideoMessage` 與原圖連結。
- **沙盒工作區與獨立匯出目錄**：管理員工作區（`workspace/`）預設採「撞名自動加日期時間新檔」不覆蓋原檔；對訪客與群組僅開放隔離的 `exports/` 目錄（`export_text_file`），搭配 `Path.resolve()` 與 `is_relative_to()` 阻擋路徑穿越，並在指定字數（如「五百字」）未達標時自動退回要求擴寫，建立完成後回傳 **5 分鐘限時多次下載／線上閱讀連結**（私訊 5 次、群組 20 次，並忽略通訊軟體預覽爬蟲扣次）。
- **防假連結與防假排程攔截**：若模型未真正呼叫下載連結或排程工具，卻在回覆裡捏造 `/temp/file/` 網址、假稱「提醒已設定」或誤報已達上限，系統會立刻退回強制重試並遮罩歷史紀錄中的暫存 Token；設定成功則改由程式直接輸出資料庫即時清單以供核對。

### 2. 縱深防禦：管理員、訪客預覽與群組三層權限隔離
為了放心分享給朋友或拉進群組同時避免管理員自己踩雷，系統在**程式碼層級**實作完整隔離：
- **Schema 層與執行層雙重攔截**：`ToolRegistry.schemas(is_admin=False)` 直接隱藏本機讀寫、日誌調閱、終端機與長期記憶工具；`ToolRegistry.execute()` 再次核對 `admin_only`。
- **安全開放「群組／訪客單次提醒」**：非管理員僅能建立純文字單次提醒（`notify` 模式、每人上限 3 筆，支援 `50 分鐘後`、`HH:MM` 與純日期預設），嚴格封鎖 `run_as_agent_prompt` 與重複 `cron` 防止權限提升與 Push 額度濫用；群組查詢 `/提醒` 與 `/取消 編號` 嚴格限定目前群組，絕不曝光管理員私訊排程。
- **管理員 `/guest` 防呆預覽模式**：管理員在 1 對 1 私訊可輸入 `/guest on` 暫時切換訪客視角測試，採純記憶體計時（預設 30 分鐘或重啟自動復原，並永遠優先放行 `/guest off` 與 `/admin`），保證不會把自己鎖在門外。

### 3. 多模態看圖、文件整理與「閒置 AI 潤飾」混合推播
- **視覺與文件摘要（`doc_reader.py`）**：支援 `.pdf`、`docx`、`xlsx` 與 UTF-8／Big5 純文字檔；整合本機視覺模型（如 `qwen3-vl:4b`）於 8GB VRAM 流暢執行，並支援透過 `OLLAMA_KEEP_ALIVE` 自訂熱駐時間與自動釋放顯存。
- **有溫度的混合式排程通知**：到點推播時若本機 GPU 閒置且在安全時限（22 秒）內，會交由模型依當下時段與事項現場撰寫 1～2 句貼心關心話；若模型忙線或逾時則毫秒切換為「關鍵字＋時段」不重複貼心句庫，第一行固定由程式標註 `⏰ [時間] 【定時提醒】事項（ID）` 確保鎖屏通知一目了然。

### 4. 針對台灣繁中與 LINE 體驗的細節打磨
- **LINE 純文字淨化器（`format_for_line`）**：保留 Discord／Telegram 原生 Markdown，同時在 LINE 轉接層自動轉換 `**`、`###`、程式碼區塊與連結為手機最易讀的純文字排版。
- **繁體中文雙向一致**：透過 OpenCC（`s2tw`）統一將聊天回覆與寫出／匯出的 `.txt`／`.md`／`.csv`／`.html` 檔案轉為台灣繁體中文，並過濾連續重複顏文字。
- **智慧群組互動與名單探索**：平時不插嘴，靜默記錄最近 16 則帶發言者暱稱的群組上下文；僅在被 `@標記`、開頭喊喚醒詞或輸入指令（如 `/提醒`、`/取消 1`）時回覆，並內建冷卻與 `/quiet`、`/wake`、`/leave` 控制。針對 LINE 免費灰盾帳號無法使用 `get_group_members_ids` 的限制，另結合 Webhook `UserMentionee`（`@標記` 潛水友）、貼圖／位置／影音傳送者記錄與免費 `get_group_member_count` 人數核對，自動帶入群友並提示缺漏。
- **獨立訪客使用手冊（[Kitsune](https://cc-d-y.github.io/kitsune/)）**：透過 `/guide` 與 GitHub Pages 託管的手機優先分頁靜態站提供圖文教學與操作示範，同時精簡聊天室 `/help` 並附上連結。

### 5. AI 對話 × 互動式 Web App 混合架構：團體旅遊分帳系統
除了純文字對話，我也為群組出遊場景在同一個 FastAPI 服務與 SQLite 上打造了免登入的互動分帳網頁系統（`split_bill.py`、`split_web.py`、`tools/ledger_tools.py`）：
- **零 GPU 指令與自然語言雙入口**：在 LINE 輸入 `/帳本`、`/結算` 或 `/開新帳本` 可直接秒開專屬手機網頁；也能直接在群組對話用自然語言由 `add_split_expense`（`admin_only=False`）寫入同一份資料庫。
- **精準演算法與收款核銷流程**：支援均分、指定金額與 `0.5 / 1.5` 等小數比例份數並保留結算小數精度，透過貪婪演算法簡化最少轉帳路徑；提供 `⚙️` 個人收款帳號設定（銀行代碼／LINE Pay／街口等）與頁內「我已轉帳」通知橫幅，並於前後端強制**僅限收款方本人確認核銷或退回（「還沒收到」）**。
- **多幣別、圓餅圖與協作防誤刪**：內建預設暖色暗黑介面（可日夜切換）、零外部 CDN 的純 SVG 消費圓餅圖（含單一成員篩選）、TWD／JPY／USD／EUR／KRW／THB／HKD 與自訂幣別匯率自動記憶、**「成員小群組」（如一車／二車）一鍵選分母仍可微調**，以及超過 10 人大群組持久名單、逗號／換行批次新增與 `logs/split_ledgers/*.log` 可讀文字對帳快照；結合 **瀏覽器裝置代碼（`#xxxx`）＋ 4 碼 PIN 鎖定**、**快照還原**、**24 小時刪除冷卻**與 CSV／JSON 下載落地頁。

<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:16px; margin:20px 0;">
  <figure class="dark-shot" style="margin:0;">
    <img src="/assets/local-ai-assistant/split-add.png" alt="旅遊分帳網頁手機版記帳介面與一車二車小群組快選" style="max-height:520px; width:auto;" />
    <figcaption>圖 1：暖色暗黑手機介面 — 支援外幣記帳、「一車／二車」小群組一鍵帶入分母與自由微調</figcaption>
  </figure>
  <figure class="dark-shot" style="margin:0;">
    <img src="/assets/local-ai-assistant/split-settle.png" alt="旅遊分帳結算畫面、收款確認與 SVG 消費圓餅圖" style="max-height:520px; width:auto;" />
    <figcaption>圖 2：最少轉帳結算（僅限收款方本人確認核銷）、SVG 消費圓餅圖與 CSV／JSON 離線備份</figcaption>
  </figure>
</div>

### 6. 自動化測試、可攜式容器與維運對帳
- 利用依賴注入替換假物件（Fake Ollama / Temp SQLite），撰寫 **43 項 `pytest` 單元與 FastAPI ASGI 整合測試**，涵蓋護欄攔截、沙盒與 `exports/` 隔離、`/guest` 切換、LINE 排版、排程生命週期、分帳演算法、PIN 驗證、轉帳通知與收款核銷、大群組 `@標記`／人數提示、`guest_guide` 與免思考極速搜圖，不需 GPU 即可在數秒內完成驗證。
- 提供 `Dockerfile` 與 `docker-compose.yml` 支援跨機部署；在 Windows 端提供自動閃避 Hyper-V 保留埠（如 Port 8000 被保留時自動改用 18000+）與同步 ngrok 通道的冪等啟動腳本，並將所有生效排程與觸發紀錄即時同步至人名／群組名可讀的 `logs/scheduled_reminders.log` 方便除錯對帳。

---

## 延伸學習紀錄

這個專案是由前代 600 行單檔原型重構而來，你可以對照查看前身架構與完整踩坑紀錄：

- 🌱 **[前身原型：本機 Ollama Discord AI 聊天機器人（V1） →](/projects/discord-ollama-bot-v1/)**
- 📘 **[開發日誌：從零打造本機 AI 助理的架構設計與 12 個實戰踩坑 →](/devlog/local-ai-assistant-architecture/)**
