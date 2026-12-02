---
title: "本機 Ollama Discord AI 聊天機器人（V1 原型）"
slug: "discord-ollama-bot-v1"
date: "2025-04-20"
category: "AI 應用原型 · 非同步記憶"
featured: true
order: 2
highlight: "串流回覆 · 背景記憶壓縮"
role: "個人獨立開發（Local AI Assistant 前身）"
summary: "以 Python、discord.py 與本機 Ollama 打造的單檔多模態 Discord 聊天機器人。實作 3 秒節流串流打字機回覆、背景非同步長短期記憶壓縮（40 句自動摘要）、Pillow 圖片壓縮看圖與跨日日誌歸檔，為後續 V2 跨平台架構重構奠定基礎。"
tags:
  - Python
  - Ollama
  - Discord Bot
  - asyncio
  - Multimodal
metrics:
  - label: "記憶機制"
    value: "長短期分層自動壓縮"
  - label: "輸出體驗"
    value: "Stream 3 秒節流更新"
  - label: "多模態前處理"
    value: "Pillow 壓縮 ≤ 1MB"
  - label: "後續演進"
    value: "重構為 V2 跨平台系統"
---

## 開發動機

繼之前寫完 PUBG 戰績查詢機器人後，我想進一步把**本機端大語言模型（Ollama）**直接接進平常跟朋友聊天的 Discord 伺服器，打造一個「真的記得大家聊過什麼、還能一起看圖吐槽」的常駐 AI 夥伴。

這個專案最初以 600 餘行的單檔 Python 原型快速迭代，重點探索本機 LLM 在真實多人群聊情境下的三大技術難題：**長對話上下文爆炸、生成等待延遲、以及圖片多模態推論成本**。

---

## 核心技術實作

### 1. 背景非同步「長短期分層記憶壓縮」
若直接把全部聊天紀錄無上限塞進模型，不但推論速度越來越慢，很快也會超出 Context Window 上限。我為每個私訊（`user_<id>`）與伺服器頻道（`channel_<id>`）設計了雙層 JSON 記憶結構（`summary` 長期摘要 + `messages` 短期對話陣列）：

```mermaid
flowchart LR
    M["新對話寫入<br/>messages 陣列"] --> C{"messages >= 40 句？"}
    C -- "否" --> E["維持原狀<br/>寫入 JSON 持久化"]
    C -- "是" --> BG["asyncio.create_task()<br/>背景觸發摘要（不卡聊天室）"]
    BG --> LLM["取出最舊 20 句 + 舊 summary<br/>交由本機 LLM 融合成 ≤200 字新摘要"]
    LLM --> TRIM["更新 summary<br/>裁切已壓縮的 20 句並存檔"]
```

- **不阻塞前台互動**：透過 `asyncio.create_task()` 在回覆送出後才於背景執行壓縮，使用者完全感受不到卡頓。
- **異常容錯（Graceful Degradation）**：若背景摘要呼叫失敗，自動裁切最舊 10 筆防止記憶體無限膨脹；同時兼容舊版純 list 格式 JSON 自動無痛升級。

### 2. 串流回覆與防限流節流機制（Streaming + Debounce）
本機模型在思考或生成長文時需要數秒至數十秒。為了改善「乾等」體驗，程式啟用 Ollama `stream=True` 逐塊接收輸出，但**並非每個字都呼叫 Discord API**（會立刻觸發 Discord HTTP 429 Rate Limit），而是以 `time.time() - last_edit_time > 3` 每 3 秒批次編輯一次原訊息，並自動處理 Discord 單則訊息 2,000 字上限的自動分段送出。

### 3. Pillow 圖片壓縮前處理與多模態看圖
Discord 使用者上傳的截圖或照片動輒數 MB，直接送給本機視覺模型會大幅拖慢推論並撐爆顯存。程式在送出前先以 `Pillow` 自動完成前處理管線：
1. 統一轉換色彩模式為 `RGB`（避免 PNG 透明通道報錯）。
2. 以高品質 `LANCZOS` 演算法縮圖並以 JPEG 品質壓縮，驗證大小控制在 **1 MB 以內**。
3. 轉為 Base64 編碼，連同該頻道的長期記憶摘要與使用者提問一起送進 Ollama 視覺推論。

### 4. 群組對話上下文感知與跨日日誌系統
- **引用回覆感知**：偵測 Discord `message.reference`，當使用者「回覆」某則訊息並標記機器人時，會自動撈取被回覆的原文一併注入提示詞，讓 AI 準確接梗。
- **跨日自動歸檔與三軌日誌**：實作跨日檢查函式，換日時自動關閉舊檔句柄、將歷史紀錄移入 `logs/YYYY.MM.DD/` 資料夾，並將紀錄細分為系統總覽（`chat_log`）、易讀對話（`conversation`）與模型思考鏈（`think_log`）三份檔案方便除錯。
- **基本資安意識**：Bot Token 統一透過環境變數 `DISCORD_TOKEN` 注入，避免敏感憑證寫死於原始碼中。

---

## 從 V1 原型走向 V2 系統重構的反思

在實際上線給朋友群組使用一段時間後，單檔原型的維護瓶頸也逐漸浮現——這些真實痛點直接促成了後續 **[Local AI Assistant（V2）](/projects/local-ai-assistant/)** 的完整重構：

| 面向 | V1 原型（本專案） | V2 正式重構（Local AI Assistant） |
| :--- | :--- | :--- |
| **程式架構** | 單一檔案 600+ 行，平台與邏輯耦合 | Adapter 轉接器模式 + 依賴注入，解耦核心與平台 |
| **支援平台** | 僅 Discord | 同時支援 LINE / Discord / Telegram / CLI |
| **資料儲存** | 檔案系統 JSON + 磁碟路徑寫死 | SQLite 關聯式資料庫 + Pydantic `.env` 設定管理 |
| **擴充能力** | 純聊天與看圖 | ReAct 工具呼叫（連網新聞、搜圖/GIF、讀 PDF/Office、定時排程） |
| **權限與測試** | 無管理員／訪客隔離、無自動化測試 | 三層權限與群組隔離 + 22 項 `pytest` 自動化測試 |

回頭看這個 V1 原型，它讓我累積了對非同步程式、串流節流與本機模型資源限制的第一手體感，也讓我在設計 V2 架構時更清楚每一個抽象層為什麼而存在。
