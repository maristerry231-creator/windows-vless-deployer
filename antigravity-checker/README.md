# Antigravity 账号状态自检工具

用你自己的 Google 账号 + 对应的 `refresh_token`，检测该账号在 Antigravity / CloudCode 下当前的状态。

| 状态 | 含义 | 判定依据 |
|------|------|----------|
| ✅ 正常 | 接口可正常访问 | 探测端点返回 200 |
| ⚠️ 受限 | 额度耗尽 / 被限流 | HTTP 429 或返回含 quota / rate limit / resource_exhausted |
| ⛔ 禁用 | 账号被封或不符合资格 | HTTP 403 或返回含 PERMISSION_DENIED / TOS / disabled 等 |
| 🔁 RT失效 | refresh_token 已失效 | `invalid_grant`（被撤销 / 改密码 / 账号停用） |
| 🔑 凭据不符 | client 与 RT 不匹配 | `unauthorized_client` / `invalid_client` |

## 前提

刷新 token 必须使用**当初签发该 refresh_token 的那个 OAuth 客户端凭据**（client_id + client_secret）。
本工具不内置任何第三方客户端密钥，请自行传入：

```bash
export AG_CLIENT_ID=你的client_id.apps.googleusercontent.com
export AG_CLIENT_SECRET=你的client_secret
```

## 用法

```bash
# 检测单个账号
python3 ag_check.py -t "1//0Axxxxxxxx"

# 打印各接口原始返回（排查用）
python3 ag_check.py -t "1//0Axxxxxxxx" -v

# 结果写入 JSON
python3 ag_check.py -t "1//0Axxxxxxxx" --json result.json

# 也可用参数直接传凭据，不走环境变量
python3 ag_check.py -t "1//0Axxxxxxxx" --client-id xxx --client-secret yyy
```

退出码：`0` 正常 / `1` 受限 / `2` 禁用 / `3` RT失效 / `4` 其他，方便脚本判断。

## 说明

- 全部为**只读查询**：刷新 token、读取 userinfo、调用 `loadCodeAssist` 探测端点，
  不调用任何会修改账号状态的接口。
- 仅依赖 Python 标准库，无需 `pip install`。
- RT 和 client_secret 属于敏感凭据，请勿提交到仓库或分享给他人。
