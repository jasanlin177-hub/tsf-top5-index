# -*- coding: utf-8 -*-
"""
校正 data/universe_nav_history.csv 中誤存的 TISA 級別淨值。

背景：2025 年起部分基金新增 TISA 級別（10 元起跳），舊版去重規則誤選到它，
導致歷史庫有 9 筆與該基金原級別不連續，報酬率會嚴重失真。
下表的正確值取自公會 IN2106 各季末日的原級別淨值（2026/12/31 查詢）。

由 rebalance.yml 在評分前執行。可重複執行，校正過就不再變動。
"""
import os
import sys

import pandas as pd

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "data", "universe_nav_history.csv")

MEGA = ("01050148", "兆豐國民基金-A類別 ((基金之配息來源可能為收益平準金))")
CATHAY = ("88090934", "國泰台灣高股息傘型基金之台灣高股息基金-新台幣A(不配息)")
FIXES = {
    ("202506", MEGA): "42.43",
    ("202509", MEGA): "52.26",
    ("202512", MEGA): "62.23",
    ("202603", MEGA): "79.08",
    ("202606", MEGA): "122.99",
    ("202509", CATHAY): "38.63",
    ("202512", CATHAY): "44.89",
    ("202603", CATHAY): "53.12",
    ("202606", CATHAY): "82.68",
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    # 全部以字串讀寫，避免動到其他列
    df = pd.read_csv(PATH, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    changed = 0
    for (ym, (fid, name)), nav in FIXES.items():
        hit = ((df["年月"] == ym) & (df["基金統編"] == fid)
               & df["基金名稱"].str.contains("TISA"))
        for i in df.index[hit]:
            print(f"校正 {ym} {fid}：{df.at[i, '淨值']} → {nav}")
            df.at[i, "基金名稱"], df.at[i, "淨值"] = name, nav
            changed += 1

    left = df[df["基金名稱"].str.contains("TISA")]
    if len(left):
        sys.exit("✗ 歷史庫仍有未校正的 TISA 級別，停止評分：\n" + left.to_string())
    if changed:
        df.to_csv(PATH, index=False, encoding="utf-8-sig", lineterminator="\n")
    print(f"✅ TISA 校正完成，本次修改 {changed} 筆")


if __name__ == "__main__":
    main()
