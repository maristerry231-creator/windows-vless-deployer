// Antigravity 禁用检测（Windows 双击运行版）
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"
)

const (
	tokenURL = "https://oauth2.googleapis.com/token"
	probeURL = "https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist"
)

var banHints = []string{"permission_denied", "terms of service", "tos_violation", "violat",
	"disabled", "suspended", "not eligible", "ineligible"}

var client = &http.Client{Timeout: 30 * time.Second}
var in = bufio.NewReader(os.Stdin)

func ask(prompt, def string) string {
	if def != "" {
		return def
	}
	for {
		fmt.Print(prompt)
		s, err := in.ReadString('\n')
		s = strings.TrimSpace(s)
		if s != "" || err != nil {
			return s
		}
	}
}

func cut(s string, n int) string {
	if len(s) > n {
		return s[:n] + "..."
	}
	return s
}

func check(rt, id, secret string) (string, string) {
	form := url.Values{"grant_type": {"refresh_token"}, "refresh_token": {rt},
		"client_id": {id}, "client_secret": {secret}}
	resp, err := client.PostForm(tokenURL, form)
	if err != nil {
		return "无法判断", "网络错误: " + err.Error()
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	var tok struct {
		AccessToken string `json:"access_token"`
		Error       string `json:"error"`
	}
	json.Unmarshal(body, &tok)
	if tok.AccessToken == "" {
		switch tok.Error {
		case "invalid_grant":
			return "无法判断", "refresh_token 已失效（被撤销 / 改密码 / Google 账号停用）"
		case "unauthorized_client", "invalid_client":
			return "无法判断", "client_id / client_secret 与该 refresh_token 不匹配"
		}
		return "无法判断", fmt.Sprintf("刷新 token 失败: HTTP %d %s", resp.StatusCode, cut(string(body), 200))
	}

	payload := `{"metadata":{"ideType":"ANTIGRAVITY","platform":"PLATFORM_UNSPECIFIED","pluginType":"GEMINI"}}`
	req, _ := http.NewRequest("POST", probeURL, strings.NewReader(payload))
	req.Header.Set("Authorization", "Bearer "+tok.AccessToken)
	req.Header.Set("Content-Type", "application/json")
	resp, err = client.Do(req)
	if err != nil {
		return "无法判断", "网络错误: " + err.Error()
	}
	body, _ = io.ReadAll(resp.Body)
	resp.Body.Close()
	text := string(body)
	low := strings.ToLower(text)

	if resp.StatusCode == 200 {
		var data struct {
			CurrentTier     json.RawMessage `json:"currentTier"`
			IneligibleTiers []struct {
				ReasonCode    string `json:"reasonCode"`
				ReasonMessage string `json:"reasonMessage"`
			} `json:"ineligibleTiers"`
		}
		json.Unmarshal(body, &data)
		if len(data.IneligibleTiers) > 0 && len(data.CurrentTier) == 0 {
			var rs []string
			for _, t := range data.IneligibleTiers {
				r := t.ReasonMessage
				if r == "" {
					r = t.ReasonCode
				}
				rs = append(rs, r)
			}
			return "已禁用", "账号不符合 Antigravity 使用资格: " + strings.Join(rs, "; ")
		}
		return "未禁用", "Antigravity 服务可正常访问"
	}
	if strings.Contains(low, "scope_insufficient") || strings.Contains(low, "insufficient authentication scopes") {
		return "无法判断", "该 refresh_token 没有 Antigravity 所需的授权范围（不是 Antigravity 登录得到的 RT）"
	}
	if resp.StatusCode == 403 {
		return "已禁用", fmt.Sprintf("服务拒绝访问 (HTTP 403): %s", cut(text, 300))
	}
	for _, h := range banHints {
		if strings.Contains(low, h) {
			return "已禁用", fmt.Sprintf("服务拒绝访问 (HTTP %d): %s", resp.StatusCode, cut(text, 300))
		}
	}
	return "无法判断", fmt.Sprintf("HTTP %d: %s", resp.StatusCode, cut(text, 300))
}

func main() {
	setupConsole()
	fmt.Println("===== Antigravity 禁用检测 =====")
	fmt.Println()
	id := ask("请输入 client_id: ", os.Getenv("AG_CLIENT_ID"))
	secret := ask("请输入 client_secret: ", os.Getenv("AG_CLIENT_SECRET"))
	for {
		rt := ask("请输入 refresh_token: ", "")
		if rt == "" {
			break
		}
		fmt.Println("\n检测中...")
		verdict, why := check(rt, id, secret)
		mark := map[string]string{"未禁用": "[OK]", "已禁用": "[X]"}[verdict]
		if mark == "" {
			mark = "[?]"
		}
		fmt.Printf("\n%s Antigravity %s\n    %s\n\n", mark, verdict, why)
		fmt.Print("直接回车退出，或输入 y 再查一个: ")
		s, _ := in.ReadString('\n')
		if strings.ToLower(strings.TrimSpace(s)) != "y" {
			break
		}
		fmt.Println()
	}
}
