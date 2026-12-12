#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检测你自己的 Google 账号的 Antigravity 服务是否被禁用（仅标准库，只读）。

用法:
  export AG_CLIENT_ID=xxx.apps.googleusercontent.com
  export AG_CLIENT_SECRET=xxx
  python ag_check.py -t "你的refresh_token"
  python ag_check.py -t "你的refresh_token" -v     # 打印接口原始返回

client_id / client_secret 必须是签发该 refresh_token 的那个 OAuth 客户端。

退出码: 0 未禁用 / 2 已禁用 / 3 无法判断（RT失效、凭据不符、网络错误等）
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
PROBE_URL = "https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist"
BAN_HINTS = ("permission_denied", "terms of service", "tos_violation", "violat",
             "disabled", "suspended", "not eligible", "ineligible")


def request(url, *, headers=None, form=None, body=None):
    headers = dict(headers or {})
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.getcode(), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except urllib.error.URLError as e:
        return 0, f"网络错误: {e.reason}"


def check(rt, client_id, client_secret, verbose=False):
    """返回 (结论, 说明)。结论为 '未禁用' / '已禁用' / '无法判断'。"""
    code, text = request(TOKEN_URL, form={
        "grant_type": "refresh_token", "refresh_token": rt,
        "client_id": client_id, "client_secret": client_secret,
    })
    if verbose:
        print(f"[token] HTTP {code}\n{text}\n")
    try:
        tok = json.loads(text)
    except json.JSONDecodeError:
        tok = {}
    if not tok.get("access_token"):
        err = tok.get("error", "")
        if err == "invalid_grant":
            return "无法判断", "refresh_token 已失效（被撤销 / 改密码 / Google 账号停用）"
        if err in ("unauthorized_client", "invalid_client"):
            return "无法判断", "client_id/client_secret 与该 refresh_token 不匹配"
        return "无法判断", f"刷新 token 失败: HTTP {code} {text[:200]}"

    code, text = request(PROBE_URL,
                         headers={"Authorization": f"Bearer {tok['access_token']}"},
                         body={"metadata": {"ideType": "ANTIGRAVITY",
                                            "platform": "PLATFORM_UNSPECIFIED",
                                            "pluginType": "GEMINI"}})
    if verbose:
        print(f"[antigravity] HTTP {code}\n{text}\n")
    low = text.lower()

    if code == 200:
        # 200 但带有不符合资格的标记，同样视为被禁用
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        inel = data.get("ineligibleTiers") or []
        if inel and not data.get("currentTier"):
            reasons = "; ".join(t.get("reasonMessage") or t.get("reasonCode", "") for t in inel)
            return "已禁用", f"账号不符合 Antigravity 使用资格: {reasons}"
        return "未禁用", "Antigravity 服务可正常访问"
    if "scope_insufficient" in low or "insufficient authentication scopes" in low:
        return "无法判断", "该 refresh_token 没有 Antigravity 所需的授权范围（不是 Antigravity 登录得到的 RT）"
    if code == 403 or any(h in low for h in BAN_HINTS):
        return "已禁用", f"服务拒绝访问 (HTTP {code}): {text[:300]}"
    if code == 0:
        return "无法判断", text
    return "无法判断", f"HTTP {code}: {text[:300]}"


def main():
    ap = argparse.ArgumentParser(description="检测 Antigravity 服务是否被禁用")
    ap.add_argument("-t", "--refresh-token", required=True, help="你的 refresh_token")
    ap.add_argument("--client-id", default=os.environ.get("AG_CLIENT_ID"))
    ap.add_argument("--client-secret", default=os.environ.get("AG_CLIENT_SECRET"))
    ap.add_argument("-v", "--verbose", action="store_true", help="打印接口原始返回")
    a = ap.parse_args()

    if not a.client_id or not a.client_secret:
        sys.exit("缺少 client_id / client_secret：请用参数传入或设置 AG_CLIENT_ID / AG_CLIENT_SECRET")

    verdict, why = check(a.refresh_token, a.client_id, a.client_secret, a.verbose)
    icon = {"未禁用": "✅", "已禁用": "⛔"}.get(verdict, "❓")
    print(f"{icon} Antigravity {verdict}\n   {why}")
    sys.exit({"未禁用": 0, "已禁用": 2}.get(verdict, 3))


if __name__ == "__main__":
    main()
