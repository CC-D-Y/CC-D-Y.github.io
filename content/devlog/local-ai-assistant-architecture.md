---
title: "從零打造本機 AI 助理：系統架構、設計思維與 8 個實戰踩坑紀錄"
slug: "local-ai-assistant-architecture"
date: "2026-12-02"
category: "架構與開發日誌"
summary: "完整拆解 Local AI Assistant 從 v0.1 到 v0.6 的演進過程：為什麼採用 Adapter + DI + ReAct 架構、如何在程式碼層級做到管理員／訪客／群組三層安全隔離，以及實戰中踩過的 8 個經典除錯經驗。"
tags:
  - Architecture
  - Python
  - Ollama
  - LINE Bot
  - Debugging
---

> **為什麼寫這篇日誌？**
> 在 AI 輔助開發速度越來越快的時代，如果不刻意停下來整理「為什麼這樣設計」與「每個模組在幹嘛」，專案很快就會變成連自己都不敢改的黑箱。這篇日誌把 `local-ai-assistant` 的整套設計邏輯、資料流與真實踩坑一次講清楚，當作自己的架構複盤筆記。

---

## 一、全局地圖：一句話是怎麼跑完整個系統的？

當手機 LINE 傳出一句「**今天台北天氣如何？**」到最後收到整理好的回覆，背後會依序經過這條產線：

```mermaid
flowchart TD
    A["手機 LINE 傳訊息"] --> B["ngrok 固定網域通道<br/>(公網 HTTPS → 本機 localhost:8000)"]
    B --> C["adapters/line_bot.py<br/>1. 驗證 LINE 簽章<br/>2. 判斷私訊或群組觸發規則<br/>3. 靜默寫入 archive.py 日誌"]
    C --> D["agent.py (核心大腦)<br/>1. 檢查權限 (Admin / Guest)<br/>2. 處理 /斜線指令 或載入對話歷史<br/>3. 附上可用工具清單 (Tools Schema)"]
    D --> E["ollama_client.py<br/>呼叫本機 Ollama API (/api/chat)"]
    E --> F{"AI 決定要呼叫工具嗎？"}
    F -- "要！例如 web_search" --> G["tools/__init__.py (ToolRegistry)<br/>1. 再驗一次權限<br/>2. 執行 web_tools.py 查新聞/網頁<br/>3. 把結果回傳給 AI 繼續整理"]
    G --> E
    F -- "不需要，直接回答" --> H["後處理 (agent.py)<br/>1. 去除思考標籤 & 重複顏文字<br/>2. OpenCC 簡轉繁 (s2tw)<br/>3. 存入 memory.py (SQLite)"]
    H --> I["adapters/utils.py<br/>format_for_line() Markdown → 純文字"]
    I --> J["LINE reply_message / push_message<br/>回到手機畫面"]
```

### 模組職責速查表

| 檔案路徑 | 扮演角色 | 核心職責（一句話） |
| :--- | :--- | :--- |
| `run.py` | 入口點 | 解析 `--check`、`--cli` 或啟動多平台 Bot 伺服器 |
| `config.py` | 設定總管 | 用 `pydantic-settings` 讀 `.env`、驗證型別與 `user_role()` 判斷 |
| `app.py` | 組裝工廠 | 建立資料庫、歸檔器、Ollama、排程器、工具箱與 Agent 並接線 |
| `agent.py` | 核心大腦 | 對話排隊鎖、斜線指令、ReAct 工具呼叫迴圈、權限與輸出後處理 |
| `ollama_client.py` | 模型客戶端 | 非同步呼叫本機 Ollama `/api/chat`，處理逾時與相容降級 |
| `memory.py` | 資料庫層 | 操作 SQLite：對話歷史、長期記憶、KV 設定與排程任務 |
| `scheduler.py` | 鬧鐘管家 | 用 `APScheduler` 管理一次性／每日／Cron 推播 |
| `archive.py` | 歸檔員 | 按平台／使用者／群組與日期（`YYYY-MM-DD.log`）靜默留存紀錄 |
| `doc_reader.py` | 文件解析器 | 獨立純模組：將 PDF / Word / Excel / TXT 抽成乾淨文字 |
| `tools/__init__.py` | 工具註冊中心 | 生成 Ollama JSON Schema、解析參數、雙重驗證管理員權限 |
| `adapters/*.py` | 平台轉接頭 | 統一 LINE / Discord / Telegram / CLI 介面，與核心邏輯解耦 |

---

## 二、核心設計思維拆解（從 v0.1 到 v0.6）

### 1. 轉接器模式（Adapter）＋ 依賴注入（DI）
LINE、Discord、Telegram 三個平台的 SDK 寫法截然不同。我把平台差異全部封裝在 `adapters/` 底下，核心 `AssistantAgent` 只認抽象介面。同時在 `app.py` 透過建構子把 `OllamaClient`、`MemoryStore`、`ToolRegistry` 注入進去——這讓我在 `tests/` 裡只要換成 `FakeOllama`，就能在**不開 GPU、不連網**的情況下 1 秒跑完 22 個自動化測試。

### 2. 縱深防禦（Defense in Depth）：權限絕不只靠 Prompt
當機器人開放給朋友使用或加入群組時，千萬不能只在系統提示詞寫「請不要幫別人看電腦檔案」。專案採用**程式碼層三道防線**：
1. `ToolRegistry.schemas(is_admin=False)`：訪客與群組情境直接不提供高權限工具清單，模型根本看不到它們。
2. `ToolRegistry.execute()`：執行前再次強制核對 `spec.admin_only and not ctx.is_admin`。
3. 群組隔離：即使管理員本人在群組裡發話，也會關閉個人記憶與本機檔案工具，避免私人資料外洩到群組。

### 3. 上下文視窗（Context Window）與速度的取捨
在 8GB VRAM 顯卡上跑 4B 模型（`qwen3-vl:4b`），回覆速度與準確度高度依賴上下文管理：
- 預設關閉思考模式（`OLLAMA_THINK=false`），一般對話回覆從十幾秒縮短至 1～2 秒。
- 執行 `/s` 連網搜尋時，給 AI 當輪閱讀的是完整新聞摘要，但**存進資料庫歷史紀錄的只有簡短 `/s 關鍵字`**，避免幾千字原始網頁塞爆下一輪對話視窗造成失憶或串題。
- 設定 `OLLAMA_KEEP_ALIVE=5m`：聊天時熱駐 GPU 享受秒回，閒置 5 分鐘自動釋放 VRAM。

### 4. 非同步併發安全（Per-Session `asyncio.Lock`）
如果同一個聊天室在 1 秒內連發兩句訊息，兩個協程同時讀寫對話歷史會互相覆蓋。透過 `self._get_lock(session_id)` 為每個聊天室配置獨立鎖，做到**同一聊天室依序處理、不同聊天室互不阻塞**。

### 5. 工具的「副作用資料通道」（Side-channel in `ToolContext`）
工具函式的標準回傳是給 LLM 讀的文字，但「搜圖／搜 GIF」需要把驗證過的安全圖片網址交給 LINE 發送原生圖片或影片。因此在 `ToolContext` 上設計了 `pending_images` 與 `pending_gifs` 清單，讓工具把 URL 暫存進去，待整輪對話結束後由平台 Adapter 統一送出。

---

## 三、實戰踩坑與除錯紀錄（最值錢的 8 個經驗）

| # | 遇到的現象 | 真正原因 | 解法與學到的工程觀念 |
| :-: | :--- | :--- | :--- |
| 1 | `ddgs` 台灣搜尋無結果也不報錯 | 新版套件對 `region="tw-tzh"` 會拼出無效網址並靜默失敗 | 改 `region="tw-zh"` + 多源備援 + Google News RSS。**觀念**：外部依賴會變，一定要有 log 與 fallback |
| 2 | OpenCC 簡轉繁把「餐點項目」翻成「餐點專案」 | `s2twp` 會做詞彙替換，容易過度轉換 | 改用純字形轉換 `s2tw`。**觀念**：搞清楚工具參數邊界，不要盲選「最強模式」 |
| 3 | LINE 貼 `.gif` 圖片完全不會動 | LINE `ImageMessage` 規範僅支援靜態 JPEG/PNG，會把 GIF 壓成靜態圖 | 改用 Tenor MP4 搭配 LINE `VideoMessage` + 原圖連結。**觀念**：先查官方平台規格再動手 |
| 4 | 朋友拉機器人進群組，同一秒顯示「已退出群組」 | LINE 硬性限制**每個群組最多 1 隻官方帳號**；群內已有另一隻 Bot，LINE 伺服器當場秒踢第 2 隻 | 查 `assistant_runtime.err.log` 見同秒 `JOIN → LEAVE → 400`。**觀念**：遇事先查 Server Log 時間軸，不要猜測 |
| 5 | `pytest` 在受限沙盒裡跑 asyncio 卡死 | Windows 沙盒環境阻擋 loopback `socketpair` | 設定 `asyncio_default_fixture_loop_scope` 並區分測試執行環境。**觀念**：先分清是「程式 Bug」還是「環境限制」 |
| 6 | 重啟腳本時 ngrok 報 `ERR_NGROK_334` 或 4040 埠被擋 | Windows Hyper-V 保留埠佔用 4040；重複啟動會搶同一個固定網域 | 透過 `ngrok_noweb.yml` 關掉 inspector 並於腳本偵測既有進程。**觀念**：維運腳本要追求**冪等性（Idempotent）** |
| 7 | 電腦有多個 Python 版本，`.venv` 建到舊版 3.9 | 系統 `PATH` 排序舊版在前 | 顯式指定 Python 3.12 絕對路徑建立虛擬環境。**觀念**：永遠明確鎖定直譯器路徑 |
| 8 | 公開推送 GitHub 的敏感資訊防護 | `.env`、對話 `logs/`、個人網域與 User ID 不可外流 | 嚴格 `.gitignore` + 每次 push 前必跑 `git status` 與 `git diff --cached` 掃描 + noreply commit email |

---

## 四、後續迭代方向

- [ ] 在 `/status` 整合 LINE Messaging API `/v2/bot/message/quota/consumption`，即時查看當月主動推播（Push）剩餘額度。
- [ ] 將 `v0.6.0` 文件重點整理功能完成版本標記並發布至 GitHub。
- [ ] 持續以「小步提交＋單元測試＋架構複盤」的方式迭代每個新功能。
