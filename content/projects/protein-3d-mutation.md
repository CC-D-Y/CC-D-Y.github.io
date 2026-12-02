---
title: "人類連鎖錯義突變對在蛋白質三維結構上的相關性分析"
slug: "protein-3d-mutation"
date: "2024-05-08"
category: "生資資料分析 · 結構生物學"
featured: true
order: 5
highlight: "CYS-CYS 5.414× O/E"
role: "106 年度科技部大專學生研究計畫"
summary: "整合 1000 Genomes（2,504 樣本）、UCSC hg19 與 1,834 筆人類 PDB 蛋白質三維結構，分析超過 107 億組胺基酸配對的空間距離與原子交互作用，驗證雙硫鍵（CYS-S6–CYS-S6）在短距離交互作用中的顯著富集現象。"
tags:
  - Bioinformatics
  - MATLAB
  - Data Analysis
  - Protein 3D Structure
metrics:
  - label: "SNP 樣本數"
    value: "2,504 人 (1000G)"
  - label: "蛋白質結構"
    value: "1,834 筆人類 PDB"
  - label: "胺基酸配對總數"
    value: "107.8 億對"
  - label: "CYS-CYS 短距倍數"
    value: "5.414× (O/E)"
---

> 本研究為 **106 年度科技部（現國科會）大專學生研究計畫**成果整理。

## 研究背景與假說

單核苷酸多型性（Single Nucleotide Polymorphism, SNP）普遍存在於人類染色體 DNA 中，其中會改變對應胺基酸序列的變異稱為**錯義突變（Missense SNP）**；而傾向於一起遺傳的基因組變異分組則稱為**單套體（Haplotype）**。

本研究提出的核心問題為：**位於同一個基因內、傾向成對一起出現的連鎖錯義 SNP（Linked Missense SNP Pairs），是否在蛋白質摺疊後的 3D 立體結構上彼此接近或具有空間交互作用？**

---

## 資料來源與分析流程

本實驗整合三大公開生物資料庫進行跨層次分析：
- **[1000 Genomes Project](https://www.internationalgenome.org/data/)**：取得 2,504 名受試者之人類 SNP 變異資料。
- **[UCSC GoldenPath (hg19)](https://hgdownload.cse.ucsc.edu/goldenPath/hg19/database/)**：取得人類 `RefGene` 外顯子（Exon）註釋區域。
- **[Protein Data Bank (RCSB PDB)](https://www.rcsb.org/#Category-download)**：取得人類與古生菌蛋白質三維結構座標檔。

```mermaid
flowchart LR
    A["1000 Genomes<br/>2,504 人 SNP 資料"] --> B["UCSC GoldenPath hg19<br/>篩選 Exon + MAF > 0.05<br/>+ Missense SNP"]
    B --> C["以基因為單位計算<br/>兩兩連鎖係數 R²"]
    C --> D["對應 RCSB PDB<br/>MATLAB 建構 3D 結構與<br/>計算空間距離"]
    D --> E["全人類 1,834 筆 PDB<br/>胺基酸對與原子對<br/>統計顯著性檢定 (O/E)"]
```

### 篩選與 3D 模擬步驟
1. 從 1000 Genomes 2,504 筆受試者資料出發，對照 UCSC GoldenPath 人類基因註釋篩出位於 **Exon（外顯子）** 的 SNP。
2. 為降低罕見變異造成的偽陽性，設定 **MAF（Minor Allele Frequency）> 0.05**，並保留會改變胺基酸種類的 **Missense SNP**。
3. 以單一基因為單位計算 Missense SNP 兩兩之間的連鎖不平衡係數（R²），挑出顯著連鎖配對。
4. 使用 **MATLAB** 讀取 PDB 原子三維座標進行結構對應與距離計算（下圖為 `CEACAM1` 基因連鎖 Missense SNP 對應至蛋白質 3D 結構之視覺化範例）。

<figure>
  <img src="/assets/protein-3d/fig01.png" alt="CEACAM1 基因連鎖錯義突變對應至蛋白質 3D 結構模擬圖" />
  <figcaption>圖 1：使用 MATLAB 以 PDB 座標視覺化 CEACAM1 基因連鎖 Missense SNP 之三維空間位置</figcaption>
</figure>

---

## 研究結果

### 1. 連鎖 SNP 配對在蛋白質 3D 結構上的距離分析
分析 2,504 人資料後共篩出 **198 對**連鎖 Missense SNP 配對；受限於 PDB 中完整人類蛋白質結晶結構覆蓋率，共有 **19 筆**可對應至現有 PDB 進行三維距離量測。

其中空間距離最接近的案例為 **`ACP5` 基因（PDB ID: `2BQ8`）**：其第 126 與第 180 號胺基酸在人群中呈現高度連鎖的兩種組合——**非 `Val–Val` 即 `Met–Met`**，兩殘基在三維結構上的空間距離為 **11.731 Å**。

<figure>
  <img src="/assets/protein-3d/fig02.png" alt="19 筆可對應 PDB 的連鎖 Missense SNP 空間距離分析結果表" />
  <figcaption>圖 2：19 筆成功對應至 PDB 結構的連鎖 Missense SNP 空間距離統計表</figcaption>
</figure>

### 2. 全人類 1,834 筆 PDB 的胺基酸對短距離統計（< 5 Å）
為了進一步建立背景分布基準，我們從 PDB 挑選 **1,834 個人類基因**的代表結構，窮舉計算所有胺基酸兩兩配對（20 × 20 = 400 種組合），總計分析 **10,788,979,374（約 107.8 億）對胺基酸**，其中共有 **884,258 對**空間距離小於 **5 Å**。

若僅看絕對次數，`LEU–LEU`（40,270 次）出現次數最高，但這也受到不同胺基酸在蛋白質中原本出現頻率的影響。因此我們計算 **觀察值／理論期望值比值（O/E Ratio）** 來消除組成比例偏差：
- 絕大多數胺基酸對的短距離 O/E 比值皆落在 **1～2** 之間；
- 唯獨 **`CYS–CYS`（半胱胺酸對）高達理論值的 5.414 倍**，呈現極度顯著的短距離富集！

<figure>
  <img src="/assets/protein-3d/fig03.png" alt="距離小於 5 Å 之胺基酸對出現次數統計圖" />
  <figcaption>圖 3：1,834 筆人類蛋白質中，距離小於 5 Å 之胺基酸配對出現次數分布</figcaption>
</figure>

<figure>
  <img src="/assets/protein-3d/fig04.png" alt="胺基酸對短距離觀察值/期望值（O/E）比值分布圖" />
  <figcaption>圖 4：校正胺基酸出現頻率後的 O/E 比值分布（CYS–CYS 高達 5.414×）</figcaption>
</figure>

### 3. 原子層級交互作用分析（雙硫鍵驗證）
進一步檢查短距離（< 5 Å）`CYS–CYS` 殘基對中「彼此距離最近的原子對」分布，結果顯示 **`CYS-S6 – CYS-S6` 佔了高達 62.45%**，為所有原子組合中比例最高者，直接印證了該短距離富集來自蛋白質結構中穩定摺疊的**雙硫鍵（Disulfide Bond, S–S）**。

<figure>
  <img src="/assets/protein-3d/fig05.png" alt="胺基酸對中特定原子對比例統計表" />
  <figcaption>圖 5：短距離胺基酸配對中特定原子對占比分析（CYS-S6–CYS-S6 達 62.45%）</figcaption>
</figure>

---

## 討論與跨物種延伸

### 連鎖 SNP 與蛋白質功能之關聯
雖然 `ACP5`（`2BQ8`）上的 `VV / MM` 連鎖變異空間距離為 11.731 Å，未達直接接觸（< 5 Å）的強結構接觸門檻，但這種「僅保留 `VV` 與 `MM`、缺乏交叉組合」的遺傳連鎖現象，推測可能與蛋白質活性位或局部構型穩定度有關。未來可透過分子動力學模擬檢驗不存在於自然界的交叉突變組合是否會造成蛋白質失能，並擴展至小鼠、水稻等模式物種驗證演化保守性。

### 跨物種原子對比較（人類 vs. 古生菌）
針對 `CYS–CYS` 雙硫鍵與其他原子對特性，我們也同步完成了**古生菌（Archaea）** PDB 結構的原子對計算作為跨物種對照：

<figure>
  <img src="/assets/protein-3d/fig06.png" alt="人類與古生菌短距離原子對比例對照表" />
  <figcaption>圖 6：短距離 CYS-S6–CYS-S6 雙硫鍵與跨物種原子對統計比較</figcaption>
</figure>

結果顯示古生菌與人類同樣以 **`CYS-S6 – CYS-S6` 雙硫鍵比例最高**，但其他非雙硫鍵原子對的排序則與人類呈現差異——暗示了極端環境生物與人類在蛋白質微觀穩定機制上的演化分化。若將距離門檻進一步收緊（小於 5 Å），特定共價與非共價鍵結原子對的顯著性預期將會更為突出。
