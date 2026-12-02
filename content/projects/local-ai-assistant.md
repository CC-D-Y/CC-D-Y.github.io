---
title: "Local AI Assistant — 自架跨平台本機 AI 助理系統"
slug: "local-ai-assistant"
date: "2026-12-02"
category: "AI 系統工程"
featured: true
order: 1
highlight: "Ollama + LINE / Discord / TG"
role: "系統架構設計 & 全端實作"
github: "https://github.com/CC-D-Y/local-ai-assistant"
summary: "以本機 Ollama 視覺語言模型為核心打造的私有 AI 助理，支援 LINE、Discord 與 Telegram。具備工具呼叫迴圈、即時新聞檢索、看圖與檔案重點整理、群組隱私隔離、定時推播與 22 項 pytest 自動化測試。"
tags:
  - Python
  - Ollama
  - FastAPI
  - LINE Bot
  - SQLite
  - pytest
metrics:
  - label: "推論引擎"
    value: "Ollama (本機 GPU)"
  - label: "支援平台"
    value: "LINE / Discord / TG"
  - label: "多模態能力"
    value: "看圖 + PDF/Office"
  - label: "自動化測試"
    value: "22 pytest 全數通過"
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
    A --> AR["ChatArchiver<br/>按日歸檔對話、動作與媒體"]
    A --> AG["AssistantAgent (核心大腦)<br/>權限分級 · 斜線指令 · ReAct 迴圈"]
    AG --> OL["OllamaClient (/api/chat)<br/>qwen3-vl:4b 本機多模態推論"]
    AG <--> TR["ToolRegistry (工具箱)<br/>新聞檢索 · 搜圖/GIF · 工作區檔案 · 排程"]
    AG <--> DB["MemoryStore (SQLite)<br/>對話歷史 · 長期記憶 · 排程設定"]
    SC["TaskScheduler (APScheduler)"] --> DB
    SC --> A
```

---

## 核心工程設計亮點

### 1. ReAct 工具呼叫迴圈（Tool Calling Loop）
本機 LLM 本身無法連網或操作檔案。我在 `tools/__init__.py` 設計了統一的 `ToolRegistry`，將所有 Python 函式轉換為標準 JSON Schema 交給 Ollama。當模型回覆 `tool_calls` 時，核心引擎會執行對應工具並將結果送回下一輪推論，最多支援多步串聯思考，讓使用者用自然語言就能自動完成：
- **台灣即時新聞與網頁搜尋**：整合 Google News 台灣繁中 RSS（按發布時間新到舊排序與近 3～7 天時效篩選）搭配多源搜尋備援，並強制在回覆底部附上真實新聞日期與標題供查證（`/source`）。
- **圖片與會動的 GIF 搜尋**：驗證 HTTPS 圖片可用性後原生貼圖；針對 LINE `ImageMessage` 不支援 GIF 動畫的平台限制，自動改用 Tenor MP4 搭配 LINE `VideoMessage` 與原圖連結。
- **沙盒工作區檔案讀寫**：透過 `Path.resolve()` 與 `is_relative_to()` 嚴格阻擋 `../` 路徑穿越攻擊，確保所有讀寫限定於指定工作區目錄。

### 2. 縱深防禦：管理員、訪客與群組三層權限隔離
為了放心分享給朋友測試或拉進聊天群組，權限控制絕不只寫在系統提示詞裡，而是在**程式碼層級多層攔截**：
- **Schema 層隱藏**：訪客呼叫模型時，`ToolRegistry.schemas(is_admin=False)` 直接不傳入本機檔案、終端機指令、個人長期記憶與排程工具。
- **執行層再驗證**：`ToolRegistry.execute()` 再次核對 `admin_only` 與角色權限。
- **群組最小權限原則**：即使管理員本人在群組中說話，也強制停用個人記憶與本機電腦工具，避免私人資訊誤傳到公開群組。

### 3. 多模態看圖與文件重點整理
- **視覺理解**：整合本機視覺模型（如 `qwen3-vl:4b`），在 8GB VRAM 顯卡上可 100% GPU 流暢執行，並設定 `keep_alive=5m` 在閒置時自動釋放顯存。
- **文件重點摘要（`doc_reader.py`）**：將文件解析抽成獨立純模組，支援 `.pdf`（`pypdf`）、`.docx`（段落與表格）、`.xlsx`（多工作表）及 UTF-8／Big5 自動偵測純文字檔。私訊上傳即自動條列重點；群組內則靜默歸檔，輸入 `/read` 才整理避免洗版。

### 4. 針對台灣繁中與 LINE 體驗的細節打磨
- **LINE 純文字淨化器（`format_for_line`）**：保留 Discord／Telegram 原生 Markdown，同時在 LINE 轉接層自動轉換 `**`、`###`、程式碼區塊與連結為手機最易讀的純文字排版。
- **繁體中文與語氣控管**：透過 OpenCC（`s2tw`）統一將偶發簡體字轉為台灣繁體，並設計滑動視窗過濾連續重複出現的顏文字口頭禪。
- **智慧群組互動**：平時不插嘴，靜默記錄最近 16 則帶發言者暱稱的群組上下文；僅在被 `@標記`、開頭喊喚醒詞或輸入指令時回覆，並內建非管理員防洗版冷卻與管理員 `/quiet`、`/wake`、`/leave` 控制。

### 5. 自動化測試與 Windows 背景維運
- 利用依賴注入替換假物件（Fake Ollama / Temp SQLite），撰寫 **22 項 `pytest` 單元與整合測試**，涵蓋權限攔截、群組觸發、文件解析、LINE 排版淨化與排程，完全不需啟動 GPU 即可在數秒內完成回歸驗證。
- 撰寫 PowerShell 背景常駐與開機自啟腳本，搭配 ngrok 固定網域與冪等式重啟檢查，讓本機電腦開機即自動提供穩定服務。

---

## 延伸學習紀錄

這個專案是由前代 600 行單檔原型重構而來，你可以對照查看前身架構與完整踩坑紀錄：

- 🌱 **[前身原型：本機 Ollama Discord AI 聊天機器人（V1） →](/projects/discord-ollama-bot-v1/)**
- 📘 **[開發日誌：從零打造本機 AI 助理的架構設計與 8 個實戰踩坑 →](/devlog/local-ai-assistant-architecture/)**
