# load_tests 重複檔案清理紀錄（Phase 5）

本檔記錄 2026-11-06 第五階段目錄精簡的動作。機讀版本見 `CLEANUP_RECORD.json`。

## 授權依據

- `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §5：`results/archive/` 為「歷史保存層」、`results/v2/` 為「工作層」。
- `results/latest/COMPARISON.md`、`results/v2/*` 各報告實際引用 `../v2/manufacturer-*.out`（工作層）。
- `README.md` 與 `results/v2/manufacturer-agent-investigation.md`、`manufacturer-agent-v2-final-report.md` 引用 root `manufacturer-history-test.js`。

## 移除原則

- 僅移除經 SHA256 確認的 1:1 完全重複副本。
- 保留 git 追蹤、且被文件引用的權威來源。
- 未移除任何唯一原始測試輸出、JSON、腳本。
- **只刪除 git 未追蹤的複製副本**；git 已追蹤的重複不單邊 `rm`（避免留下未暫存刪除、污染 git 狀態，且本階段禁止 git 寫入），改為保留並標記。

## 移除清單（10 筆 OUT，皆為 git 未追蹤複製）

| # | 移除路徑（原始 SHA256） | 保留權威路徑 | 原因 |
|---|---|---|---|
| 1 | `results/archive/before/manufacturer-before-vu10.out`（974eed5f） | `results/v2/manufacturer-before-vu10.out` | git 未追蹤 1:1 複製；v2 為 git 追蹤工作層 |
| 2 | `results/archive/before/manufacturer-before-vu50.out`（206a1298） | `results/v2/manufacturer-before-vu50.out` | 同上 |
| 3 | `results/archive/before/manufacturer-before-vu100.out`（4921cf1e） | `results/v2/manufacturer-before-vu100.out` | 同上 |
| 4 | `results/archive/phase1/manufacturer-after-phase1-vu10.out`（affdcf2c） | `results/v2/manufacturer-after-phase1-vu10.out` | 同上 |
| 5 | `results/archive/phase1/manufacturer-after-phase1-vu50.out`（b82c683a） | `results/v2/manufacturer-after-phase1-vu50.out` | 同上 |
| 6 | `results/archive/phase1/manufacturer-after-phase1-vu100.out`（b3a33e2f） | `results/v2/manufacturer-after-phase1-vu100.out` | 同上 |
| 7 | `results/archive/phase2/manufacturer-after-phase2-vu10.out`（534660c2） | `results/v2/manufacturer-after-phase2-vu10.out` | 同上 |
| 8 | `results/archive/phase2/manufacturer-after-phase2-vu50.out`（3487906c） | `results/v2/manufacturer-after-phase2-vu50.out` | 同上 |
| 9 | `results/archive/phase2/manufacturer-after-phase2-vu100.out`（61ab4b6f） | `results/v2/manufacturer-after-phase2-vu100.out` | 同上 |
| 10 | `results/archive/phase2/manufacturer-after-phase2-soak30.out`（9281c89f） | `results/v2/manufacturer-after-phase2-soak30.out` | 同上 |

移除後 `results/archive/` 全空，該空目錄樹一併 `rmdir`。

## 保留並標記（1 組 JS，git 已追蹤，留待 git 決策）

| 保留路徑 | 說明 |
|---|---|
| `scripts/manufacturer-history-test.js` ↔ `manufacturer-history-test.js`（root） | 兩份 SHA256 完全相同，但**皆為 git 追蹤**。本階段禁止 git 寫入，若單邊 `rm` 會留下未暫存刪除、污染 git 狀態，故**保留兩份**並標記為重複；待使用者於 git 層級（commit）決定何者為權威。root 版被 `README.md` 與調查報告引用，傾向為主要。 |

> 完整 64-bit SHA256 見 `CLEANUP_RECORD.json`。所有被移除的 10 組 OUT 移除前皆已驗證「移除路徑 SHA256 == 保留路徑 SHA256」。

## 保留未動（不同輪次，不可合併）

- `baseline_soak30.out`（152.6MB）、`retest_soak30.out`（278KB）、`results/latest/soak/soak-50vu-30m.txt`（213KB）
  —— 三者為不同測試目標/輪次，依規則保留原檔，**未**複製或合併。

## Manifest 對應

- `SHA256_MANIFEST.json`：**歷史基準（67 筆，2026-11-06 清理前）**，保留不改。
- `SHA256_MANIFEST_CURRENT.json`：**目前目錄（58 檔）**，清理後基準。
- 兩者差異 = 上述 11 筆移除。
