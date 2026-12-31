# run_daily_update.py
"""
每日更新主程式（GitHub Actions 用）。

日期判斷：
    GitHub 排程常延遲數小時甚至跨日，且主機是 UTC 時間，
    所以不能拿「執行當下的日期」當計算日。改為：
      1. 以台灣時間推算「最近一個應已公布淨值的日期」（17:30 前算前一天）
      2. 回頭檢查近 14 天歷史檔缺了哪些平日，一併補算（自動補漏）

手動補更早的缺漏：
    Actions → Daily Index Update → Run workflow → backfill_from 填起始日（YYYYMMDD）
"""
import glob
import json
import os
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

from core.config import HISTORY_FILE, INDEX_CONFIG_FILE, REBALANCE_ARCHIVE_DIR
from core.scraper import SitcaScraper

TW = timezone(timedelta(hours=8))
PUBLISH_HHMM = (17, 30)      # 公會淨值公布時間（台灣）
LOOKBACK_DAYS = 14           # 每次自動檢查的天數
TIME_BUDGET_SEC = 40 * 60    # 補算時間上限，避免公會無回應時整個 job 卡死


def latest_due_date(now=None):
    """最近一個「淨值應已公布」的日期（台灣時間）。"""
    now = (now or datetime.now(TW)).astimezone(TW)
    d = now.date()
    if (now.hour, now.minute) < PUBLISH_HHMM:
        d -= timedelta(days=1)
    return d


def load_period_configs():
    """讀現行 config 與歸檔的舊期 config，依 base_date 由舊到新排序。"""
    paths = glob.glob(os.path.join(REBALANCE_ARCHIVE_DIR, "config_*.json"))
    configs = []
    for path in paths + [INDEX_CONFIG_FILE]:
        with open(path, "r", encoding="utf-8") as f:
            configs.append(json.load(f))
    return sorted(configs, key=lambda c: str(c["base_date"]))


def config_for(date_str, configs):
    """挑出該日期所屬期別的 config（跨換股日補算時不可用錯成分股）。"""
    valid = [c for c in configs if str(c["base_date"]) <= date_str]
    return valid[-1] if valid else None


def missing_weekdays(have, start, end):
    """start～end 之間歷史檔沒有的平日，由新到舊。"""
    out, d = [], end
    while d >= start:
        s = d.strftime("%Y%m%d")
        if d.weekday() < 5 and s not in have:
            out.append(s)
        d -= timedelta(days=1)
    return out


def load_history():
    # 以字串讀寫，避免既有數值的小數尾數被改動
    return pd.read_csv(HISTORY_FILE, dtype=str)


def save_index(date_str, value):
    """寫入一筆並依日期排序（補算的日期會插回正確位置）。"""
    df = load_history()
    if date_str in set(df["date"]):
        return
    df.loc[len(df)] = [date_str, repr(float(value))]
    df.sort_values("date").to_csv(HISTORY_FILE, index=False, lineterminator="\n")


def compute_index(date_str, config, scraper):
    """計算單日指數。回傳 (指數值或 None, 說明)。"""
    cons = config["constituents"]
    navs = scraper.fetch_data(date_str, targets={n: d["統編"] for n, d in cons.items()})
    if not navs:
        return None, "查無淨值（休市、尚未公布或連線失敗，詳見上方訊息）"
    lack = [n for n in cons if n not in navs]
    if lack:
        return None, f"成分股缺淨值：{'、'.join(lack)}，不寫入"
    cap = sum(d["units"] * navs[n] for n, d in cons.items())
    return cap / config["base_market_cap"] * 100, "OK"


def main():
    print("🤖 GitHub Action 機器人啟動...")
    end = latest_due_date()
    configs = load_period_configs()

    raw = os.environ.get("BACKFILL_FROM", "").strip()
    if raw:
        start = datetime.strptime(raw, "%Y%m%d").date()   # 格式錯誤就直接報錯
    else:
        start = end - timedelta(days=LOOKBACK_DAYS)

    targets = missing_weekdays(set(load_history()["date"]), start, end)
    print(f"📅 檢查區間 {start:%Y%m%d}～{end:%Y%m%d}，缺 {len(targets)} 個平日：{targets}")

    scraper = SitcaScraper()
    t0, done, skipped = time.time(), [], []
    for i, day in enumerate(targets):
        if time.time() - t0 > TIME_BUDGET_SEC:
            print(f"::warning::補算超過時間上限，剩餘 {targets[i:]} 留待下次")
            break
        config = config_for(day, configs)
        if config is None:
            skipped.append(day)
            print(f"⚠️ {day}：早於指數基期，略過")
            continue
        value, msg = compute_index(day, config, scraper)
        if value is None:
            skipped.append(day)
            print(f"⚠️ {day}：{msg}")
        else:
            save_index(day, value)
            done.append(day)
            print(f"✅ {day}（{config.get('period', '')}）指數 {value:.2f}")

    print(f"— 寫入 {len(done)} 筆：{sorted(done)}；無資料 {len(skipped)} 筆：{sorted(skipped)}")
    due = end.strftime("%Y%m%d")
    if due in skipped:
        print(f"::warning::{due} 沒有寫入；若當天有開市，下次執行會自動再補")

    # 更新基準指數對比資料（0050／大盤 TRI）；失敗不影響指數更新
    try:
        from core.benchmark import update_benchmark_history
        update_benchmark_history()
    except Exception as e:
        print(f"⚠️ benchmark 更新失敗（略過，不影響指數）: {e}")


if __name__ == "__main__":
    main()
