---
title: "使用深度學習對 miRNA 轉錄起始點進行預測（CnnTss）"
slug: "mirna-tss-cnn"
date: "2024-05-09"
category: "深度學習 × 生物資訊"
featured: true
order: 3
highlight: "AUC 0.9456 · 10 物種"
role: "碩士論文獨立研究（國立中興大學）"
demo_link: "https://etds.lib.nchu.edu.tw/thesis/detail/07d1be14a756f5339e28e8ce196945a9/"
demo_label: "中興大學碩士論文全文索引"
summary: "以 GoogLeNet Inception 平行卷積架構打造的 CnnTss 模型，僅依靠 601-bp 原始 DNA 序列即可跨 10 種物種預測轉錄起始點（TSS），在實驗驗證 miRNA 與 RSmiRT 資料庫上分別達到 89.48% 與 92.00% 準確率。"
tags:
  - Deep Learning
  - Python
  - TensorFlow
  - Keras
  - Bioinformatics
  - CNN
metrics:
  - label: "模型架構"
    value: "Inception CNN"
  - label: "跨物種資料"
    value: "10 物種基因體"
  - label: "人類驗證 AUC"
    value: "0.9456"
  - label: "RSmiRT 準確率"
    value: "92.00%"
---

> 本案例節錄自國立中興大學碩士論文研究，完整論文書目可參考 [中興大學學位論文系統](https://etds.lib.nchu.edu.tw/thesis/detail/07d1be14a756f5339e28e8ce196945a9/)。

## 研究背景與問題定義

小分子核醣核酸（microRNA, miRNA）是一段短片段的非編碼核醣核酸（non-coding RNA），主要透過與 mRNA 結合來調控基因轉錄後表現；然而 miRNA 本身的轉錄調控機制，在學界仍有許多尚未解開的環節。

過去文獻指出，miRNA 與蛋白質編碼基因（protein-coding genes, PCG）一樣多由 RNA Pol II 轉錄，因此假設兩者在轉錄起始點（Transcriptional Start Site, TSS）附近具有相似特徵。傳統尋找 miRNA TSS 的方法面臨兩個瓶頸：
1. **高度依賴昂貴實驗訊號**：例如 CAGE、H3K4me3、Pol II ChIP-seq 等數據，這些資料高度集中在模式生物，**非模式物種幾乎缺乏足夠實驗資料**。
2. **人工提取特徵跨物種泛用性不足**：傳統 SVM 模型需人工挑選 TATA box、CpG 含量或序列保守分數等特徵，但不同物種的轉錄保守結構可能不同，以人類為主設計的特徵套用到其他物種時效果會明顯下降。

**核心解方**：利用卷積神經網路（CNN）自動從原始序列中學習局部特徵的能力，僅輸入純 DNA 序列片段，建立能跨物種泛用的 miRNA TSS 預測模型 **`CnnTss`**。

---

## 資料集建置

### 蛋白質編碼基因（PCG）跨物種資料集
基因體參考序列與 GTF 基因註釋檔案下載自 Ensembl，涵蓋哺乳類、鳥類、兩棲類、魚類、植物、爬蟲類與無頷類共 **10 個物種**：

| Species | Assembly ID | Gene Annotation |
| :--- | :--- | :--- |
| Human（人類） | GRCh38 / hg38 | Ensembl 91 |
| Mouse（小鼠） | GRCm38 / mm10 | Ensembl 91 |
| Opossum（負鼠） | monDom5 | Ensembl 91 |
| Platypus（鴨嘴獸） | OANA5 / ornAna1 | Ensembl 91 |
| Chicken（雞） | Gallus_gallus-4.0 / galGal4 | Ensembl 85 |
| Xenopus（爪蟾） | JGI4.2 / xenTro3 | Ensembl 91 |
| Zebrafish（斑馬魚） | Zv9 / danRer7 | Ensembl 79 |
| Arabidopsis（阿拉伯芥） | TAIR10 / araTha1 | Ensembl Plants 38 |
| Lizard（蜥蜴） | AnoCar2.0 / anoCar2 | Ensembl 91 |
| Lamprey（八目鰻） | Petromyzon_marinus-7.0 / petMar2 | Ensembl 91 |

### 實驗驗證的 miRNA TSS 測試集
為了驗證以 PCG 訓練的模型能否準確遷移至 miRNA，我們從文獻蒐集經實驗驗證的 clustered miRNA TSS（人類、小鼠、斑馬魚），並針對不同基因體版本使用 Ensembl Assembly Converter（CrossMap）完成座標轉換；此外再引入整合 14 項研究的 **RSmiRT** 資料庫進行獨立外部驗證。

---

## 研究方法與模型架構

### 兩階段流程概述
研究分為兩大部分：第一部分利用蛋白質編碼基因 TSS（正向集）與背景序列（負向集）訓練 CNN 模型；第二部分將訓練完成的模型用於預測實驗驗證的 miRNA TSS 進行泛用性驗證。

<figure>
  <img src="/assets/mirna-tss/fig01.png" alt="CnnTss 研究兩階段整體流程圖" />
  <figcaption>圖 1：CnnTss 模型建構與 miRNA TSS 驗證整體研究流程</figcaption>
</figure>

### 序列前處理與 One-Hot Encoding
參考 Umarov 等人的研究設定，擷取 TSS 上游 200 bp 至下游 400 bp、總長 **601 bp** 的 DNA 序列。由於 A、T、C、G 四種鹼基屬於無序離散類別，不能直接映射為 1, 2, 3, 4（會誤導模型以為鹼基間有大小順序），因此採用 **獨熱編碼（One-Hot Encoding）** 轉換為類似影像多通道格式的矩陣輸入模型。

<figure>
  <img src="/assets/mirna-tss/fig02.png" alt="DNA 序列 One-Hot Encoding 示意圖" />
  <figcaption>圖 2：601-bp DNA 序列轉為 4 通道 One-Hot 編碼示意</figcaption>
</figure>

### 運算環境與訓練策略
- **硬體與環境**：Linux CentOS 6.9、Anaconda3、Python 3.6、TensorFlow-GPU 2.0（Keras API）、CUDA 10.0.130 / cuDNN 7.6.0、NVIDIA GTX 1660（6GB VRAM）。
- **樣本平衡與防過擬合**：
  - 負向集（BG）隨機取自非 PCG 區域且避開 pre-miRNA 上游 50 kb 內之位置。
  - 正負樣本以較少者進行下採樣（1:1 平衡），切分 **80% 訓練集／20% 測試集**，搭配 **Dropout** 與 **10-fold Cross-Validation** 挑選泛化能力最佳的模型。

<figure>
  <img src="/assets/mirna-tss/fig03.png" alt="資料切分與 10-fold 交叉驗證訓練流程" />
  <figcaption>圖 3：正負樣本平衡、10-fold 交叉驗證與獨立測試評估流程</figcaption>
</figure>

### Inception 平行卷積架構（CnnTss）
比較多種卷積架構後，最終參考 **GoogLeNet 的 Inception 平行多尺度卷積設計**進行改造，使模型能同時捕捉不同長度的 DNA Motif（短至數個鹼基的結合位點、長至數十個鹼基的啟動子區段）。

<figure>
  <img src="/assets/mirna-tss/fig04.png" alt="CnnTss Inception 平行卷積神經網路架構圖" />
  <figcaption>圖 4：參考 GoogLeNet Inception 改造的 CnnTss 神經網路架構</figcaption>
</figure>

---

## 模型效能評估與比較

在獨立測試集上以混淆矩陣指標（Precision、Recall、F1-score、Accuracy、MCC 與 ROC AUC）進行完整評鑑：
- **TP（真陽性）**：模型預測為 PCG，實際為 PCG
- **TN（真陰性）**：模型預測為 BG，實際為 BG
- **FP（偽陽性）**：模型預測為 PCG，實際為 BG
- **FN（偽陰性）**：模型預測為 BG，實際為 PCG

### 人類模型訓練收斂與 ROC 表現
所有訓練資料經過 30 個 Epoch 疊代收斂穩定，在人類測試集上取得 **AUC = 0.94557** 的優秀鑑別力：

<figure>
  <img src="/assets/mirna-tss/fig05.png" alt="30 Epochs 訓練曲線（Loss、AUC、Precision、Recall）" />
  <figcaption>圖 5：人類模型 30 次疊代過程中的 Loss、AUC、Precision 與 Recall 變化曲線</figcaption>
</figure>

<figure>
  <img src="/assets/mirna-tss/fig06.png" alt="人類測試集預測機率分布與混淆矩陣視覺化" />
  <figcaption>圖 6：人類測試集預測結果與實際狀態分佈</figcaption>
</figure>

<figure>
  <img src="/assets/mirna-tss/fig07.png" alt="ROC 曲線圖（AUC = 0.94557）" />
  <figcaption>圖 7：CnnTss 人類測試集 ROC 曲線（AUC = 0.94557）</figcaption>
</figure>

### 與其他 PCG TSS 預測模型比較
將 `CnnTss` 與早期版本（α version）、卷積特徵串接 SVM 的混合模型（`CSvmTss`）、實驗室既有 SVM 模型、`CNNProm` 及 `TSSW` 進行基準比較：

| 指標 | **CnnTss** | CnnTss (α) | CSvmTss | Lab SVM | CNNProm | TSSW |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| TP | 2,573 | 2,539 | 2,281 | 2,479 | 2,633 | 997 |
| FP | 222 | 351 | 26 | 192 | 1,243 | 231 |
| TN | 2,778 | 2,649 | 2,974 | 2,808 | 1,750 | 2,769 |
| FN | 427 | 461 | 719 | 521 | 367 | 2,003 |
| Recall | 0.851 | 0.846 | 0.760 | 0.826 | **0.878** | 0.332 |
| Precision | 0.925 | 0.878 | **0.988** | 0.927 | 0.679 | 0.812 |
| **F1-score** | **0.886** | 0.862 | 0.860 | 0.873 | 0.766 | 0.472 |

`CnnTss` 在 Recall 與 Precision 之間取得最佳平衡，整體 **F1-score（0.886）為所有比較模型中最高**。

---

## 跨物種泛用性比較（CnnTss vs. Lab SVM）

在 8 個跨物種測試集上，與實驗室既有人工特徵 SVM 模型對照：

### CnnTss 跨物種表現

| 指標 | Human | Mouse | Opossum | Platypus | Chicken | Xenopus | Zebrafish | Arabidopsis |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Test Data | 8,110 | 9,004 | 7,688 | 3,628 | 5,040 | 6,236 | 10,060 | 11,048 |
| Accuracy | **0.893** | **0.881** | **0.841** | **0.806** | **0.843** | **0.831** | **0.858** | **0.906** |
| Precision | 0.901 | 0.913 | 0.834 | 0.872 | 0.857 | 0.816 | 0.823 | 0.929 |
| Recall | 0.881 | 0.838 | 0.853 | 0.715 | 0.826 | 0.859 | 0.913 | 0.878 |
| F1-score | 0.889 | 0.870 | 0.840 | 0.780 | 0.837 | 0.834 | 0.862 | 0.900 |
| **MCC** | **0.787** | **0.765** | **0.684** | **0.623** | **0.685** | **0.660** | **0.720** | **0.813** |

### Lab SVM Model 跨物種表現（對照基準）

| 指標 | Human | Mouse | Opossum | Platypus | Chicken | Xenopus | Zebrafish | Arabidopsis |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Test Data | 6,000 | 6,000 | 6,000 | 6,000 | 6,000 | 6,000 | 6,000 | 6,000 |
| Accuracy | 0.880 | 0.832 | 0.813 | 0.783 | 0.813 | 0.735 | 0.778 | 0.795 |
| Precision | 0.927 | 0.908 | 0.861 | 0.810 | 0.850 | 0.745 | 0.791 | 0.785 |
| Recall | 0.826 | 0.740 | 0.746 | 0.738 | 0.760 | 0.716 | 0.756 | 0.814 |
| F1-score | 0.873 | 0.815 | 0.800 | 0.773 | 0.802 | 0.730 | 0.773 | 0.799 |
| MCC | 0.765 | 0.676 | 0.632 | 0.568 | 0.629 | 0.471 | 0.557 | 0.591 |

**關鍵發現**：`CnnTss` 在**全部 8 個物種的 Accuracy 與 MCC 均全面勝出**——特別是在距離人類較遠的物種（如爪蟾 Xenopus、斑馬魚 Zebrafish、阿拉伯芥 Arabidopsis）差距最明顯（MCC 提升 +0.16 至 +0.22）。這證實 CNN 透過誤差反向傳播自動學習物種專屬序列特徵，能有效克服人工特徵跨物種泛用性不足的瓶頸。

---

## 實驗驗證 miRNA TSS 與 RSmiRT 獨立測試

### 實驗驗證 clustered miRNA TSS（人類 / 小鼠 / 斑馬魚）
以等量背景序列搭配實驗驗證 miRNA TSS 進行測試（10-fold 交叉驗證）：

| 指標 | Human (n=172) | Mouse (n=50) | Zebrafish (n=152) |
| :--- | :---: | :---: | :---: |
| Accuracy | **91.28%** | 84.00% | 83.55% |
| Precision | 91.76% | 86.96% | 85.92% |
| Recall | 90.70% | 80.00% | 80.26% |
| **AUC** | **0.9571** | **0.8912** | **0.9190** |
| F1-score | 0.9123 | 0.8333 | 0.8299 |
| MCC | 0.8256 | 0.6822 | 0.6725 |
| 10-fold CV | **89.48% ± 1.46%** | **85.80% ± 1.08%** | **85.66% ± 2.01%** |

### RSmiRT 外部資料庫獨立驗證（Human, n=200）
使用整合 14 項研究的獨立高可信 miRNA TSS 資料庫 RSmiRT（100 筆基因間 miRNA TSS + 100 筆 BG）再次驗證：

| 指標 | 數值 |
| :--- | :---: |
| TP / FP / TN / FN | 90 / 6 / 94 / 10 |
| **Accuracy** | **92.00%** |
| Precision / Recall | 93.75% / 90.00% |
| **AUC** | **0.9440** |
| F1-score / MCC | 0.9184 / 0.8407 |
| 10-fold CV | **90.65% ± 1.00%** |

---

## 結論與展望

本研究證實**僅依靠原始 DNA 序列搭配 Inception 卷積架構（CnnTss）**，不需仰賴昂貴的實驗輔助訊號，即可在多種物種上準確預測 miRNA 轉錄起始點，大幅降低非模式生物建立 miRNA TSS 候選資料庫的門檻。未來可進一步透過特徵視覺化技術反向解析卷積核學到的序列 Motif，協助深化對 miRNA 轉錄調控機制的理解。
