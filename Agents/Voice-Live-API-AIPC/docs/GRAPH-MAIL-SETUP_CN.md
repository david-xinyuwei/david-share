# Microsoft Graph 邮件配置指南

[English](GRAPH-MAIL-SETUP.md) · 返回 [中文 README](../README-CN.md) · [English README](../README.md)

本应用可以在用户明确发出请求、并在后续独立轮次精确确认同一操作后，通过 Microsoft Graph 发送真实邮件。收件人白名单是强制项。

## 应用注册

1. 注册一个 Microsoft Entra 应用。
2. 将其配置为 Public Client 并启用公共客户端流（public-client flows）。
3. 添加委托权限（delegated permission）Microsoft Graph `Mail.Send`。
4. 按组织策略完成租户或用户同意（consent）。
5. 仅将应用 ID 和 authority 填入本机 `.env`，不要提交 token cache。

```ini
MAIL_TRANSPORT=graph
GRAPH_CLIENT_ID=<your-public-client-application-id>
GRAPH_AUTHORITY=https://login.microsoftonline.com/<your-tenant-id>
MAIL_DEFAULT_RECIPIENT=user@example.com
MAIL_ALLOWED_RECIPIENTS=user@example.com
```

个人 Microsoft 账号可使用 `consumers` 作为 authority。运行一次性设备码登录：

```powershell
.\.venv\Scripts\python.exe -m scripts.graph_login
```

## Token 生命周期

MSAL 会获取短生命周期的 access token，并在可行时利用本机委托缓存静默刷新。出现以下情况时需要重新交互登录：授权同意被撤销、账号安全状态变化、长期未活动导致刷新授权失效，或 `.msal_token_cache.json` 被删除。

每次读取缓存前，代码都会先验证 Windows DACL 为非继承权限，且仅授予当前用户 SID 与 `SYSTEM` 完全控制（Full Control）。不安全的主缓存或旧位置回退缓存都会被拒绝。合法的旧位置缓存会先通过安全写入流程迁移，再重新校验权限后才反序列化。缓存更新时先写入临时文件、落盘刷新（flush）、设置 ACL，再原子替换旧缓存文件。

## 安全检查

- `MAIL_ALLOWED_RECIPIENTS` 为空时拒绝一切发信请求。
- 拒绝不在白名单内的收件人以及邮件头换行符。
- 调用任何传输层之前先强制校验主题与正文长度上限。
- 一次性确认 token 绑定精确的收件人、主题与正文，必须在后续新一轮明确确认；重放、过期、取消或参数变更一律拒绝。
- 该缓存等同于凭据，必须始终排除在 Git、支持诊断包、截图、日志和公开归档之外。
- 验证时请使用测试收件人与测试主题，不要公开邮件正文或账号标识。
