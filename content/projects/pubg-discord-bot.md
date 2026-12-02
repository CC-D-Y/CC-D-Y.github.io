---
title: "PUBG: BATTLEGROUNDS 戰績查詢 Discord Bot"
slug: "pubg-discord-bot"
date: "2024-05-08"
category: "Side Project · API 整合"
featured: true
order: 4
highlight: "API 請求減半 · 避開限流"
role: "個人獨立開發"
summary: "以 Python、discord.py 與 PUBG 官方 Developer API 打造的即時戰績查詢機器人。除完成欄位中文化與 KD／場均傷害排版外，更透過設計本地 account.ID 快取層將 API 請求數直接砍半，解決免費額度 10 次/分鐘的限流瓶頸。"
tags:
  - Python
  - Discord Bot
  - REST API
  - Caching
metrics:
  - label: "串接介面"
    value: "discord.py + PUBG API"
  - label: "核心指令"
    value: "!KD [ID] [模式] [賽季]"
  - label: "API 請求優化"
    value: "-50% (本地 ID 快取)"
  - label: "限流瓶頸"
    value: "10 req / min 克服"
---

## 開發動機

「大吉大利，今晚吃雞！」這是在研究所期間利用空檔做的小專案。當時常和一群朋友在 Discord 語音一起玩 *PUBG: BATTLEGROUNDS*，每次想看自己或隊友的 KD、場均傷害與賽季勝率，都得特地開遊戲或切去戰績網站查，覺得很麻煩，便決定親手寫一個能在 Discord 聊天室直接下指令查詢的機器人。

這也是我**第一次串接外部第三方 REST API**，並實際在朋友群組上線營運、面對真實限流問題並動手優化的工程練習。

---

## 前置準備與串接架構

1. 在 **Discord Developer Portal** 建立 Bot 應用程式，取得機器人邀請連結與控制用 Token。

<figure class="dark-shot">
  <img src="/assets/pubg-bot/fig02.png" alt="Discord Developer Portal 設定介面" />
  <figcaption>圖 1：於 Discord Developer Portal 建立 Bot 並配置權限</figcaption>
</figure>

2. 安裝 [discord.py](https://github.com/Rapptz/discord.py) 套件，讓 Python 程式能透過 WebSocket／REST API 與 Discord 伺服器溝通：

```bash
python3 -m pip install -U discord.py
```

3. 向 [PUBG Developer Portal](https://developer.pubg.com/) 申請開發者帳號與專屬 API Key。

<figure class="dark-shot">
  <img src="/assets/pubg-bot/fig03.png" alt="PUBG Developer Portal API Key 申請介面" />
  <figcaption>圖 2：申請 PUBG 官方 Developer API Key</figcaption>
</figure>

---

## 初版實作與資料清理

### 基本指令流程
使用者在 Discord 頻道輸入：

```text
!KD [遊戲ID] [遊戲模式] [遊戲賽季(可選)]
```

初版機器人會依序發出兩次 API 請求：先以遊戲 ID 換取 PUBG 內部 `account.ID`，再拿 `account.ID` 查詢該玩家在指定模式與賽季的詳細戰績。

<figure class="dark-shot">
  <img src="/assets/pubg-bot/fig04.png" alt="初版機器人原始 JSON 輸出畫面" />
  <figcaption>圖 3：初版測試成功取得 PUBG API 回傳資料（尚未整理與中文化）</figcaption>
</figure>

### 欄位中文化與衍生指標計算
PUBG API 回傳的 JSON 包含大量英文縮寫欄位（例如 `dBNOs`、`damageDealt`、`longestKill`）。我逐一比對遊戲內實際統計畫面，建立了一張對照字典 `pubg_api_list` 統一翻譯，並額外計算玩家最關心的 **KD 值（擊殺／死亡比）**、**場均傷害** 與 **勝率**，重新整理成乾淨易讀的排版：

```python
pubg_api_list = {
    "assists": "助攻",
    "boosts": "使用能量物品",
    "dBNOs": "擊倒",
    "dailyKills": "最近一天擊殺",
    "dailyWins": "最近一天獲勝",
    "damageDealt": "造成的總傷害",
    "days": "遊戲天數",
    "headshotKills": "爆頭擊殺",
    "heals": "使用治療物品",
    "kills": "擊殺數",
    "longestKill": "最遠擊殺距離(m)",
    "longestTimeSurvived": "單場比賽中生存時間",
    "losses": "死亡數",
    "maxKillStreaks": "最高連殺",
    "revives": "復活隊友",
    "rideDistance": "載具行駛距離",
    "roadKills": "載具擊殺",
    "roundMostKills": "單場最高擊殺",
    "roundsPlayed": "總遊戲場次",
    "suicides": "自殺次數",
    "swimDistance": "總游泳距離(m)",
    "teamKills": "擊殺隊友",
    "timeSurvived": "總生存時間",
    "top10s": "進入前 10 名次數",
    "vehicleDestroys": "破壞載具數",
    "walkDistance": "總步行距離(m)",
    "weaponsAcquired": "撿起武器次數",
    "weeklyKills": "最近一週擊殺數",
    "weeklyWins": "最近一週獲勝數",
    "wins": "獲勝場數",
}
```

<figure class="dark-shot">
  <img src="/assets/pubg-bot/fig05.png" alt="中文化與重新排版後的 Discord 戰績卡片" />
  <figcaption>圖 4：中文化並加入 KD、場均傷害與勝率計算後的簡潔輸出</figcaption>
</figure>

---

## 工程優化：突破 10 req/min API 限流

把機器人放進朋友遊戲群組試用後，很快遇到真實流量問題：PUBG 免費開發者方案的速率上限只有 **每分鐘 10 次請求（10 req/min）**。因為原本每次查詢都要打 **2 次 API**（先查 `account.ID`，再查戰績），只要群組裡 5 個人同時互查戰績就會立刻撞牆失敗。

觀察後發現，玩家的 `遊戲 ID → account.ID` 幾乎是固定不變的！因此我在查詢前加上一層**本地資料庫快取（Local Cache）**：

```mermaid
flowchart LR
    U["!KD 玩家ID"] --> C{"本地資料庫有<br/>account.ID 快取？"}
    C -- "有 (Cache Hit)" --> S["僅呼叫 1 次 API<br/>取得最新戰績"]
    C -- "沒有 (Cache Miss)" --> A["呼叫 API 取得 account.ID<br/>並寫入本地快取"]
    A --> S
    S --> D["計算 KD / 勝率並回傳 Discord"]
```

### 優化成果
- **API 流量直接減少 50%**：常用玩家查詢從 2 次請求降為 1 次，同一分鐘內可服務人數翻倍。
- **回應速度顯著提升**：少掉一次外部網路往返延遲，群組實際使用幾乎不再觸發限流。

---

## 後續擴充與收穫

後續又陸續補上 **Ranked 天梯牌位與積分細節**，朋友們不用開遊戲就能在語音房裡隨時「稽查」彼此戰績，互動效果非常好：

<figure class="dark-shot">
  <img src="/assets/pubg-bot/fig06.png" alt="加入 Ranked 天梯牌位後的進階查詢畫面" />
  <figcaption>圖 5：後續擴充天梯牌位與進階統計查詢的實際成果</figcaption>
</figure>

這次開發讓我第一次深刻體會到：寫程式不只是把 API 接通而已——**讀懂原始 JSON 資料、站在使用者角度重新排版、以及針對外部服務限制設計快取層**，才是讓工具從「能跑」變成「好用」的關鍵。
