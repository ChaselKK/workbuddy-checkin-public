#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WB_REFRESH_TOKEN 到期前微信提醒（GitHub Actions / 本地通用）。

逻辑：
  - 从 .github/token-expiry.txt 读取令牌预计到期日（YYYY-MM-DD）；
  - 每天北京时间 09:00 检查一次，只有距到期 14 / 7 / 3 / 1 天时推送；
  - 微信通道复用 SERVERCHAN_SENDKEY 等 Secrets（由 gen_notify_config.py 生成配置）；
  - --force 忽略日期，立即发送一条测试提醒（用于验证通道）。

安全：只打印渠道与响应码，绝不打印 SendKey / 任何密钥。
"""

import argparse
import datetime
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import workbuddy_checkin as wb  # noqa: E402

REMIND_DAYS = (14, 7, 3, 1)
CST = datetime.timezone(datetime.timedelta(hours=8))


def read_expiry():
    path = os.path.join(os.path.dirname(SCRIPT_DIR), ".github", "token-expiry.txt")
    with open(path, "r", encoding="utf-8") as f:
        return datetime.date.fromisoformat(f.read().strip())


def build_content(expiry, days_left):
    lines = [
        "### WorkBuddy 云端签到令牌即将到期",
        "",
        "你的长效令牌 `WB_REFRESH_TOKEN` 预计在 **%s** 到期（还有 **%d** 天）。" % (expiry.isoformat(), days_left),
        "",
        "**续期步骤（约 1 分钟）：**",
        "",
        "1. 打开本机 WorkBuddy 客户端，确认账号仍处于登录状态（若登录已失效请先重新登录）。",
        "2. 在 WorkBuddy 对话里对助手说：**「把 WorkBuddy 令牌重新同步到 ChaselKK/workbuddy-checkin-public」**，助手会重新导出长效令牌并覆盖 GitHub Secrets（全程不回显密钥）。",
        "3. 续期完成后无需其它操作；如果你已经续期，忽略本提醒即可。",
        "",
        "> 若到期仍未续期，云端签到会开始鉴权失败，并触发失败提醒。",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="WB_REFRESH_TOKEN 到期前微信提醒")
    ap.add_argument("--force", action="store_true", help="忽略日期，立即发送一条测试提醒")
    args = ap.parse_args()

    expiry = read_expiry()
    today = datetime.datetime.now(CST).date()
    days_left = (expiry - today).days

    if not args.force and days_left not in REMIND_DAYS:
        print("今日无需提醒（距到期 %d 天；提醒窗口：到期前 %s 天）"
              % (days_left, "/".join(str(d) for d in REMIND_DAYS)))
        return 0

    if args.force:
        title = "【测试】WorkBuddy 令牌到期提醒通道已生效"
    else:
        title = "🐻 WorkBuddy 令牌还有 %d 天到期，请及时续期" % days_left
    content = build_content(expiry, days_left)

    cfg = wb.load_notify_config()
    if not cfg:
        print("✗ 未找到通知配置：请先在仓库 Secrets 配置 SERVERCHAN_SENDKEY")
        return 1

    sendkey = (cfg.get("serverchan_sendkey") or "").strip()
    if not sendkey:
        print("✗ 未配置 Server酱 SendKey（SERVERCHAN_SENDKEY）")
        return 1

    try:
        status, body = wb.notify_via_serverchan(sendkey, title, content)
    except Exception as e:
        print("✗ Server酱推送异常：%s" % type(e).__name__)
        return 1

    code, message = None, ""
    try:
        resp = json.loads(body)
        code = resp.get("code")
        message = str(resp.get("message") or resp.get("msg") or "")
    except Exception:
        message = "non-json response"

    print("Server酱推送：HTTP %s，code=%s，message=%s" % (status, code, message[:120]))
    return 0 if (status == 200 and code == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
