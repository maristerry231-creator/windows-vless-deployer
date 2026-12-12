#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Antigravity 账号状态自检工具（仅标准库）

用途：用你自己的 Google 账号 + 对应的 refresh_token，检测该账号在
Antigravity / CloudCode 下当前处于哪种状态：

    正常      —— 接口可正常访问
    受限      —— 额度耗尽 / 被限流（429 / quota / rate limit）
    禁用      —— 账号被封或不符合资格（403 PERMISSION_DENIED / TOS 等）
    RT失效    —— refresh_token 已失效（被撤销 / 改密码 / 账号停用）
    凭据不符  —— client_id / client_secret 和这个 RT 不匹配

说明：
  * 刷新 token 必须使用当初签发该 refresh_token 的 OAuth 客户端凭据。
    请通过 --client-id / --client-secret 传入，或设置环境变量
    AG_CLIENT_ID / AG_CLIENT_SECRET。本工具不内置任何第三方客户端密钥。
  * 全部为只读查询（刷新 token、userinfo、loadCodeAssist），
    不调用任何会修改账号状态的接口。

用法:
  export AG_CLIENT_ID=xxx.apps.googleusercontent.com
  export AG_CLIENT_SECRET=xxx
  python ag_check.py -t "1//0Axxxxxxxx"
  python ag_check.py -t "1//0Axxxxxxxx" -v            # 打印原始返回
  python ag_check.py -t "1//0Axxxxxxxx" --json out.json
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
# CloudCode / Antigravity 的只读探测端点。
CLOUDCODE_BASE = "https://cloudcode-pa.googleapis.com"
LOADCODEASSIST_PATH = "/v1internal:loadCodeAssist"

OK = "正常"
LIMITED = "受限"
BANNED = "禁用"
RT_INVALID = "RT失效"
CRED_MISMATCH = "凭据不符"
ERROR = "错误"

BAN_HINTS = [
    "permission_denied", "terms of service", "tos", "violat", "disabled",
    "suspended", "not eligible", "ineligible", "abuse", "forbidden",
]
LIMIT_HINTS = [
    "quota", "rate limit", "ratelimit", "resource_exhausted",
    "too many requests", "exceeded",
]


class Resp:
    def __init__(self, status, text):
        self.status = status
        self.text = text
        try:
            self.body = json.loads(text) if text else {}
        except json.JSONDecodeError:
            self.body = {}


def _request(method, url, *, headers=None, data=None, json_body=None, timeout=30):
    hdrs = dict(headers or {})
    payload = None
    if json_body is not None:
        payload = json.dumps(json_body).encode()
        hdrs["Content-Type"] = "application/json"
    elif data is not None:
        payload = urllib.parse.urlencode(data).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=payload, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return Resp(r.getcode(), r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return Resp(e.code, e.read().decode("utf-8", "replace"))
    except urllib.error.URLError as e:
        return Resp(0, f"__neterr__:{e.reason}")


def refresh_access_token(refresh_token, client_id, client_secret, verbose=False):
    """用 RT 换取 access_token。返回 (access_token, status, detail, raw)。"""
    r = _request("POST", TOKEN_URL, data={
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
        "client_secret": client_secret,
    })
    if verbose:
        print(f"[token] HTTP {r.status}\n{r.text}\n")
    if r.status == 0:
        return None, ERROR, r.text, r.body
    if r.status == 200 and r.body.get("access_token"):
        return r.body["access_token"], OK, "", r.body
    err = (r.body.get("error") or "").lower()
    desc = (r.body.get("error_description") or r.text or "").lower()
    if err == "invalid_grant":
        return None, RT_INVALID, "refresh_token 已失效（被撤销 / 改密码 / 账号停用）", r.body
    if err in ("unauthorized_client", "invalid_client"):
        return None, CRED_MISMATCH, "client_id/client_secret 与该 RT 不匹配", r.body
    if "disabled" in desc or "suspend" in desc:
        return None, BANNED, "账号疑似被停用", r.body
    return None, ERROR, f"{err or 'unknown'}: {desc[:200]}", r.body


def get_userinfo(access_token, verbose=False):
    r = _request("GET", USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
    if verbose:
        print(f"[userinfo] HTTP {r.status}\n{r.text}\n")
    if r.status == 200:
        return r.body
    return {}


def probe_cloudcode(access_token, base, verbose=False):
    """只读探测 CloudCode/Antigravity，返回 (status, detail, raw)。"""
    url = base + LOADCODEASSIST_PATH
    r = _request("POST", url,
                 headers={"Authorization": f"Bearer {access_token}"},
                 json_body={"metadata": {"ideType": "IDE_UNSPECIFIED", "platform": "PLATFORM_UNSPECIFIED"}})
    if verbose:
        print(f"[cloudcode] HTTP {r.status}\n{r.text}\n")
    text = r.text.lower()
    if r.status == 200:
        return OK, "接口可正常访问", r.body
    if r.status == 429 or any(h in text for h in LIMIT_HINTS):
        return LIMITED, "额度耗尽或被限流", r.body
    if r.status == 403 or any(h in text for h in BAN_HINTS):
        return BANNED, "访问被拒绝（封禁 / TOS / 不符合资格）", r.body
    if r.status == 401:
        return RT_INVALID, "access_token 被拒（授权失效）", r.body
    if r.status == 404:
        # 端点不存在时不代表账号异常，交给调用方判断
        return OK, "探测端点返回 404（账号授权本身正常）", r.body
    if r.status == 0:
        return ERROR, f"网络错误: {r.text}", r.body
    return ERROR, f"HTTP {r.status}: {r.text[:200]}", r.body


def check_account(refresh_token, client_id, client_secret, verbose=False):
    result = {"status": None, "email": None, "detail": "", "steps": {}}

    access_token, status, detail, raw = refresh_access_token(
        refresh_token, client_id, client_secret, verbose=verbose)
    result["steps"]["token"] = {"status": status, "detail": detail}
    if access_token is None:
        result["status"] = status
        result["detail"] = detail
        return result

    info = get_userinfo(access_token, verbose=verbose)
    result["email"] = info.get("email")
    result["steps"]["userinfo"] = {"email": info.get("email"), "id": info.get("id")}

    cc_status, cc_detail, cc_raw = probe_cloudcode(access_token, CLOUDCODE_BASE, verbose=verbose)
    result["steps"]["cloudcode"] = {"status": cc_status, "detail": cc_detail}
    result["status"] = cc_status
    result["detail"] = cc_detail
    return result


def main():
    ap = argparse.ArgumentParser(
        description="检测你自己的 Google 账号在 Antigravity/CloudCode 下是否受限或被禁用")
    ap.add_argument("-t", "--refresh-token", required=True, help="你的 refresh_token (RT)")
    ap.add_argument("-e", "--email", help="可选，仅用于显示；实际身份以 userinfo 为准")
    ap.add_argument("--client-id", default=os.environ.get("AG_CLIENT_ID"),
                    help="签发该 RT 的 OAuth client_id（或设 AG_CLIENT_ID）")
    ap.add_argument("--client-secret", default=os.environ.get("AG_CLIENT_SECRET"),
                    help="对应的 client_secret（或设 AG_CLIENT_SECRET）")
    ap.add_argument("--json", help="把结果写入 JSON 文件")
    ap.add_argument("-v", "--verbose", action="store_true", help="打印各接口原始返回")
    args = ap.parse_args()

    if not args.client_id or not args.client_secret:
        print("错误：缺少 client_id / client_secret。\n"
              "  请用 --client-id/--client-secret 传入，或设置环境变量 "
              "AG_CLIENT_ID / AG_CLIENT_SECRET。\n"
              "  （这组凭据必须是当初签发你这个 refresh_token 的那个 OAuth 客户端。）",
              file=sys.stderr)
        sys.exit(2)

    res = check_account(args.refresh_token, args.client_id, args.client_secret,
                        verbose=args.verbose)

    icon = {OK: "✅", LIMITED: "⚠️", BANNED: "⛔", RT_INVALID: "🔁",
            CRED_MISMATCH: "🔑", ERROR: "❓"}.get(res["status"], "❓")
    email = res.get("email") or args.email or "(未知)"
    print("=" * 48)
    print(f"账号: {email}")
    print(f"状态: {icon} {res['status']}")
    if res["detail"]:
        print(f"说明: {res['detail']}")
    print("=" * 48)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"结果已写入 {args.json}")

    # 退出码便于脚本判断: 0 正常, 1 受限, 2 禁用, 3 RT失效, 4 其他
    code = {OK: 0, LIMITED: 1, BANNED: 2, RT_INVALID: 3}.get(res["status"], 4)
    sys.exit(code)


if __name__ == "__main__":
    main()
