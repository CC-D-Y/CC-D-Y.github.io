---
title: "從零打造本機 AI 助理：系統架構、設計思維與 12 個實戰踩坑紀錄"
slug: "local-ai-assistant-architecture"
date: "2026-12-03"
category: "架構與開發日誌"
summary: "完整拆解 Local AI Assistant 的架構演進：Adapter + DI + ReAct 護欄設計、訪客／群組產檔與單次提醒的安全隔離、閒置 AI 潤飾排程，以及實戰中踩過的 12 個經典除錯經驗。"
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
| `memory.py` | 資料庫層 | 操作 SQLite：對話歷史、長期記憶、KV 設定、排程與分帳資料表 |
| `split_bill.py` | 分帳引擎 | 整數餘額分攤、貪婪最少轉帳結算、快照還原、PIN 防冒名與 24h 刪除冷卻 |
| `split_web.py` | 分帳網頁 UI | 零外部套件 SPA（預設暖色深色模式、純 SVG 圓餅圖、小群組快捷選分母） |
| `scheduler.py` | 鬧鐘管家 | 用 `APScheduler` 管理單次／週期推播、閒置 AI 潤飾與 `scheduled_reminders.log` 對帳 |
| `temp_links.py` | 限時連結室 | 產生隨機 Token 支援 5 分鐘多次下載／線上閱讀，防通訊軟體預覽爬蟲扣次 |
| `archive.py` | 歸檔員 | 按平台／使用者／群組與日期（`YYYY-MM-DD.log`）靜默留存紀錄與多媒體 |
| `doc_reader.py` | 文件解析器 | 獨立純模組：將 PDF / Word / Excel / TXT 抽成乾淨文字 |
| `tools/__init__.py` | 工具註冊中心 | 生成 Ollama JSON Schema、解析參數、雙重驗證管理員權限 |
| `adapters/*.py` | 平台轉接頭 | 統一 LINE / Discord / Telegram / CLI 介面，與核心邏輯解耦 |

---

## 二、核心設計思維拆解（架構與護欄演進）

### 1. 轉接器模式（Adapter）＋ 依賴注入（DI）
LINE、Discord、Telegram 三個平台的 SDK 寫法截然不同。我把平台差異全部封裝在 `adapters/` 底下，核心 `AssistantAgent` 只認抽象介面。同時在 `app.py` 透過建構子把 `OllamaClient`、`MemoryStore`、`ToolRegistry` 注入進去——這讓我在 `tests/` 裡只要換成 `FakeOllama`，就能在**不開 GPU、不連網**的情況下數秒跑完 **43 個自動化測試**（包含 FastAPI `/split/*`、`/guide` 全流程 ASGI 整合測試）。

### 2. 縱深防禦（Defense in Depth）：權限與目錄雙重隔離
當機器人開放給朋友使用或加入群組時，千萬不能只在系統提示詞寫「請不要幫別人看電腦檔案」。專案採用**程式碼層多道防線**：
1. `ToolRegistry.schemas(is_admin=False)`：訪客與群組情境直接不提供高權限本機讀寫、日誌調閱與長期記憶工具，模型根本看不到它們。
2. `ToolRegistry.execute()`：執行前再次強制核對 `spec.admin_only and not ctx.is_admin`。
3. 群組隔離與限流：即使管理員本人在群組發話，也只拿到非管理員工具組；訪客／群組產檔強制導向獨立 `exports/` 目錄，單次純文字提醒則嚴格限制為每人 3 筆 `notify` 模式（禁 `run_as_agent_prompt` 與重複 `cron`），且清單與取消操作嚴格依 `(target_id, user_id)` 隔離。
4. 測試護身符：為方便管理員驗證訪客視角，設計僅存於記憶體、30 分鐘或重啟即自動復原的 `/guest` 切換指令（`/admin` 與 `/guest off` 永遠優先放行）。

### 3. 上下文視窗（Context Window）與速度的取捨
在 8GB VRAM 顯卡上跑 4B 模型（`qwen3-vl:4b`），回覆速度與準確度高度依賴上下文管理：
- 預設關閉思考模式（`OLLAMA_THINK=false`），一般對話回覆縮短至 1～2 秒。
- 執行 `/s` 連網搜尋時，給 AI 當輪閱讀的是完整新聞摘要，但**存進資料庫歷史紀錄的只有簡短 `/s 關鍵字`**，避免幾千字原始網頁塞爆下一輪對話視窗造成失憶或串題。
- 排程到點推播採「**閒置 AI 潤飾＋忙碌即時句庫**」混合設計：確認 GPU 無對話執行中時才在 22 秒內請模型現場寫關心附註，忙線或逾時立刻無縫切回貼心句庫。

### 4. 非同步併發安全（Per-Session `asyncio.Lock`）
如果同一個聊天室在 1 秒內連發兩句訊息，兩個協程同時讀寫對話歷史會互相覆蓋。透過 `self._get_lock(session_id)` 為每個聊天室配置獨立鎖，做到**同一聊天室依序處理、不同聊天室互不阻塞**。

### 5. 副作用通道（`pending_images` / `pending_links`）與確定性護欄
工具函式的標準回傳是給 LLM 讀的文字，但搜圖、GIF 與限時下載卡片都透過 `ToolContext` 副作用欄位由程式直接組成輸出——避免 4B 模型誤改、複述或自己編造網址／排程狀態。針對「假連結、假已設定提醒、誤報達上限、寫檔字數過短、重複呼叫排程」皆在 Python 迴圈層加入攔截與單次退回校正。

---

## 三、實戰踩坑與除錯紀錄（最值錢的 12 個經驗）

| # | 遇到的現象 | 真正原因 | 解法與學到的工程觀念 |
| :-: | :--- | :--- | :--- |
| 1 | `ddgs` 台灣搜尋無結果也不報錯 | 新版套件對 `region="tw-tzh"` 會拼出無效網址並靜默失敗 | 改 `region="tw-zh"` + 多源備援 + Google News RSS。**觀念**：外部依賴會變，一定要有 log 與 fallback |
| 2 | OpenCC 簡轉繁把「餐點項目」翻成「餐點專案」 | `s2twp` 會做詞彙替換，容易過度轉換 | 改用純字形轉換 `s2tw`。**觀念**：搞清楚工具參數邊界，不要盲選「最強模式」 |
| 3 | LINE 貼 `.gif` 圖片完全不會動 | LINE `ImageMessage` 規範僅支援靜態 JPEG/PNG，會把 GIF 壓成靜態圖 | 改用 Tenor MP4 搭配 LINE `VideoMessage` + 原圖連結。**觀念**：先查官方平台規格再動手 |
| 4 | 朋友拉機器人進群組，同一秒顯示「已退出群組」 | LINE 硬性限制**每個群組最多 1 隻官方帳號**；群內已有另一隻 Bot，LINE 伺服器當場秒踢第 2 隻 | 查 `assistant_runtime.err.log` 見同秒 `JOIN → LEAVE → 400`。**觀念**：遇事先查 Server Log 時間軸，不要猜測 |
| 5 | `pytest` 在受限沙盒裡跑 asyncio 卡死 | Windows 沙盒環境阻擋 loopback `socketpair` | 設定 `asyncio_default_fixture_loop_scope` 並區分測試執行環境。**觀念**：先分清是「程式 Bug」還是「環境限制」 |
| 6 | 重啟腳本時 ngrok 報 `ERR_NGROK_334` 或 4040 埠被擋 | Windows Hyper-V 保留埠佔用 4040；重複啟動會搶同一個固定網域 | 透過 `ngrok_noweb.yml` 關掉 inspector 並於腳本偵測既有進程。**觀念**：維運腳本要追求**冪等性（Idempotent）** |
| 7 | 電腦有多個 Python 版本，`.venv` 建到舊版 3.9 | 系統 `PATH` 排序舊版在前 | 顯式指定 Python 3.12 絕對路徑建立虛擬環境。**觀念**：永遠明確鎖定直譯器路徑 |
| 8 | 公開推送 GitHub 的敏感資訊防護 | `.env`、對話 `logs/`、`exports/`、個人網域與 User ID 不可外流 | 嚴格 `.gitignore` + 每次 push 前必跑 `git status` 與 `git diff` 關鍵字掃描 + noreply commit email |
| 9 | 4B 模型假裝呼叫工具（「假網址／假提醒／誤報額滿」） | 模型偷懶沒叫工具就自己編出 `404` 連結、假提醒 ID 或照抄歷史「已達上限」 | 在 `agent.py` 建立正則攔截退回機制、遮罩歷史 `/temp/` Token，並改由程式直接輸出 `pending_links` 與資料庫即時清單。**觀念**：小參數模型必配「確定性程式護欄」 |
| 10 | 限時下載連結點進去看一次就失效 | 通訊軟體預覽爬蟲（`line-poker` 等）先抓標題消耗次數，加上檔案預設同路徑會覆蓋原檔 | 針對預覽爬蟲放行不計次、提供 HTML 預覽引導頁，放寬 5 分鐘 5／20 次領取，寫檔一律自動加日期時間後綴保留原檔。**觀念**：設計真實手機端操作路徑要測實際瀏覽器流程 |
| 11 | Windows 重開機後 Port 8000 綁定失敗 | Hyper-V／WinNAT 會隨機動態保留 `7938-8037` 區段，導致 `WinError 10013` | 啟動腳本改用實際 `socket.bind()` 測試可用埠，被佔用自動改走 `18000+` 並動態生成 ngrok 轉發設定。**觀念**：Win32 端口可用性不能只看 `netstat` |
| 12 | 群組查詢提醒露出私訊排程、現場 AI 潤飾拉長排隊 | 清單只濾 `user_id` 會讓私訊任務出現在群組；推播若等忙線 GPU 會阻塞聊天 | 群組清單嚴格限定 `target_id == group_id`；推播僅在 GPU 閒置時跑 AI 潤飾，否則秒切貼心句庫並固定由程式寫入第一行標題與 ID。**觀念**：權限邊界與降級路徑必須寫死在程式邏輯裡 |
| 13 | LINE 免費灰盾帳號無法呼叫 `get_group_members_ids` | LINE 官方限制僅已驗證商業帳號（藍盾）或進階帳號可用；未驗證帳號會回 403 | 實作一次試探（403 即快取略過）搭配免費 `get_group_member_count` 人數核對，並從 Webhook `UserMentionee`（`@標記` 潛水友）、貼圖與影音事件補捉成員。**觀念**：設計須尊重免費平台權限邊界並提供降級補救 |
| 14 | Python `f"""..."""` 內嵌 JS 正則 `\n` 轉義造成整頁卡死 | `.split(/[,，、\n]+/)` 在非 raw Python 字串中被解析成實體換行，使瀏覽器報 JS `SyntaxError` | 雙重轉義為 `\\n` 並新增 `pytest` 檢查渲染後 `<script>` 無斷行正則與控制字元；後續 `guide_web.py` 改用 `r"""..."""`＋佔位符替換根除。**觀念**：跨語言字串嵌套必做生成物語法驗證 |

---

## 四、後續迭代方向

- [x] 完成 `v0.6.0` 文件重點整理、`Dockerfile` / `docker-compose.yml` 可攜部署與公開安全產檔／單次提醒功能並推送 GitHub。
- [x] 新增 `/額度`（`/quota`）指令整合 LINE Messaging API `/v2/bot/message/quota/consumption`，即時查看當月主動推播（Push）剩餘額度。
- [x] 擴充 FastAPI 團體旅遊分帳網頁系統（多幣別結算、轉帳通知與收款核銷／退回、4 碼 PIN ＋裝置碼防冒名、快照還原、小群組快選與群內潛水成員自動捕捉）。
- [x] 發佈 `v0.8.0` 與獨立訪客圖文教學靜態站（[Kitsune](https://cc-d-y.github.io/kitsune/)），採手機優先分頁式介面與預設深色主題。
- [ ] 持續以「小步提交＋單元測試＋護欄驗證」的方式打磨本機小模型使用體驗。
