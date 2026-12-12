# Antigravity 禁用检测

用你自己的 Google 账号的 `refresh_token`，检查 Antigravity 服务有没有被禁用。

```bash
export AG_CLIENT_ID=你的client_id.apps.googleusercontent.com
export AG_CLIENT_SECRET=你的client_secret
python3 ag_check.py -t "你的refresh_token"
```

输出只有三种：

- `✅ Antigravity 未禁用`
- `⛔ Antigravity 已禁用`（HTTP 403 / TOS 违规 / 不符合资格），会附上 Google 返回的原因
- `❓ Antigravity 无法判断`（RT 失效、client 凭据不匹配、网络错误）

加 `-v` 打印接口原始返回。退出码：`0` 未禁用，`2` 已禁用，`3` 无法判断。

说明：
- `client_id` / `client_secret` 必须是签发这个 refresh_token 的那个 OAuth 客户端。
- 只做只读请求（刷新 token + `loadCodeAssist`），不会改变账号状态。
- 只用 Python 标准库，不需要 `pip install`。

## Windows exe 版

直接下载 `AntigravityCheck.exe` 双击运行，按提示依次输入 client_id、client_secret、refresh_token 即可，
结果显示后按回车退出（输入 y 可继续查下一个）。也可以预先设置环境变量 `AG_CLIENT_ID` / `AG_CLIENT_SECRET` 跳过前两步。

源码在 `exe/`，重新编译：

```bash
cd exe && GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o ../AntigravityCheck.exe .
```
