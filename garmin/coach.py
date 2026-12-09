"""毎朝の実行口(GitHub Actions の garmin-coach から)。Garmin から取る → 分析 → Discord に送る。

環境変数:
  GARMIN_TOKENS          … setup_token.py で作ったログイン情報(JSON)。2段階認証があってもこれで入れる
  GARMIN_EMAIL / GARMIN_PASSWORD … GARMIN_TOKENS が無い・切れたときの予備(2段階認証が無い場合だけ使える)
  GARMIN_DISCORD_WEBHOOK … 送り先。無ければ送らない
  GARMIN_PRINT=1         … 手元のパソコンで試すとき、結果を画面に出す(公開のログでは使わない)

このリポジトリは公開なので、Actions のログには健康データを出さない。
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from analyze import analyze, format_report
from fetch import fetch_all

TZ = ZoneInfo(os.environ.get("GARMIN_TZ", "Asia/Tokyo"))


def send_discord(url: str, text: str) -> None:
    req = urllib.request.Request(
        url,
        data=json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "garmin-coach"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        if res.status >= 300:
            raise RuntimeError(f"Discord HTTP {res.status}")


def login():
    from garminconnect import Garmin

    tokens = os.environ.get("GARMIN_TOKENS", "").strip()
    email, password = os.environ.get("GARMIN_EMAIL"), os.environ.get("GARMIN_PASSWORD")
    api = Garmin(email or None, password or None)
    api.login(tokens or None)
    return api


def main() -> int:
    webhook = os.environ.get("GARMIN_DISCORD_WEBHOOK", "").strip()
    show = os.environ.get("GARMIN_PRINT") == "1"
    if not webhook and not show:
        print("::warning::GARMIN_DISCORD_WEBHOOK が未設定なので送り先がありません(garmin/README.md 参照)")
        return 0

    try:
        api = login()
    except Exception as e:
        # 例外の文にアカウント情報が入ることがあるので、種類だけ出す
        msg = (
            f"⚠️ Garmin にログインできませんでした({type(e).__name__})。"
            "garmin/README.md の手順で setup_token.py をもう一度動かし、GARMIN_TOKENS を更新してください"
        )
        print(f"::error::Garmin にログインできませんでした({type(e).__name__})")
        if webhook:
            send_discord(webhook, msg)
        return 1

    today = datetime.now(TZ).date()
    activities, days = fetch_all(api, today)
    report = format_report(analyze(activities, days, today))
    if show:
        print(report)
    if webhook:
        send_discord(webhook, report)
        print(f"Discord に送りました(活動 {len(activities)} 件・日 {len(days)} 日分)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
