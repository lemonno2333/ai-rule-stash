# ai-rule-stash

自用精简、防风控的 AI 分流规则仓库（专为 iOS **Stash** 优化），每日通过 GitHub Actions 自动同步上游 [`VPSDance/ai-proxy-rules`](https://github.com/VPSDance/ai-proxy-rules)，并叠加个人白名单补充与脏规则黑名单过滤。

## 特性

- **按服务拆分**：独立维护 `claude`、`openai`、`gemini` 三份规则集，方便为 Claude 单独锁定高纯净度节点。
- **剔除误伤与过宽规则**：自动过滤上游中的 `PROCESS-NAME`、`DOMAIN-REGEX`、`DOMAIN-KEYWORD,sift/sentry/datadog/openai`、通用 `auth0.com`、`storage.googleapis.com`、`ai.com`、`identrust.com` 等。
- **补全关键风控/认证域名**：自动保留 `withpersona.com`、`frompersona.com`、`sift.com`、`siftscience.com`、`openai.auth0.com`、`livekit.cloud` 等。
- **自动去重**：合并后自动剔除重复条目及被同组宽 `DOMAIN-SUFFIX` 覆盖的子域名。

## Stash 接入示例

> 注意：**`claude` 规则建议排在 `openai` 之前**；`rule-providers` 更新周期设为 `86400` 秒即可。

```yaml
rule-providers:
  ai-claude:
    type: http
    behavior: classical
    format: text
    url: 'https://raw.githubusercontent.com/lemonno2333/ai-rule-stash/main/rules/stash/claude.list'
    path: ./ruleset/ai-claude.list
    interval: 86400
  ai-openai:
    type: http
    behavior: classical
    format: text
    url: 'https://raw.githubusercontent.com/lemonno2333/ai-rule-stash/main/rules/stash/openai.list'
    path: ./ruleset/ai-openai.list
    interval: 86400
  ai-gemini:
    type: http
    behavior: classical
    format: text
    url: 'https://raw.githubusercontent.com/lemonno2333/ai-rule-stash/main/rules/stash/gemini.list'
    path: ./ruleset/ai-gemini.list
    interval: 86400

rules:
  - RULE-SET,ai-claude,Claude
  - RULE-SET,ai-openai,OpenAI
  - RULE-SET,ai-gemini,Gemini
```

如需免代理拉取，也可将 `raw.githubusercontent.com/lemonno2333/ai-rule-stash/main` 替换为 jsDelivr 镜像：`cdn.jsdelivr.net/gh/lemonno2333/ai-rule-stash@main`。

## 剔除的规则与考量（为什么删掉这些？）

上游 `VPSDance/ai-proxy-rules` 覆盖很全，但为了适配 **iOS Stash** 並避免高纯净度 AI 节点被无关流量污染或发生策略冲突，本项目在 `config/*.yaml` 中主动剔除了以下规则，并在必要时用精确域名补回：

### 全局规则类型剔除（`claude` / `openai` / `gemini` 均生效）
- **`PROCESS-NAME`**：iOS 端由于系统沙盒限制，Network Extension 无法稳定识别大多数 App 进程名（仅桌面端有效），在 iOS Stash 上属于冗余条目。
- **`DOMAIN-REGEX`**：Stash 不支持正则域名规则（上游 `stash/*.list` 已剔除，这里作为双重保险拦截）。

### Claude（`config/claude.yaml`）
| 剔除规则 | 剔除原因 | 替代处理 |
| --- | --- | --- |
| `DOMAIN-KEYWORD,datadog` | 关键词过宽，会把其他使用 Datadog 监控的无关 App/网页流量拖进 Claude 纯净节点 | 保留上游已有 `browser-intake-us5-datadoghq.com`，并在 `include` 精确补回 `http-intake.logs.us5.datadoghq.com` |
| `DOMAIN-KEYWORD,sentry` | 关键词过宽，全网大量网站和 App 都在使用 Sentry 错误上报 | 保留精确的 `DOMAIN-SUFFIX,sentry.io` |
| `DOMAIN-KEYWORD,sift` | 4 字母关键词过宽，容易误匹配无关域名 | 在 `include` 中替换为精确的 `sift.com` 与 `siftscience.com` |
| `DOMAIN,storage.googleapis.com` | Google Cloud Storage 公共存储域名，全网大量非 Anthropic 服务共用，会污染出口并浪费节点流量 | 不做全局绑定（如需可在主代理组放行） |

### OpenAI（`config/openai.yaml`）
| 剔除规则 | 剔除原因 | 替代处理 |
| --- | --- | --- |
| `DOMAIN-SUFFIX,ai.com` | 已不再跳转到 OpenAI，现为独立第三方站点 | 移除 |
| `DOMAIN-SUFFIX,identrust.com` | 全球知名 CA 证书机构（含 Let's Encrypt 根证书与银行/政企证书），属于上游误收 | 移除 |
| `DOMAIN-SUFFIX,observeit.net` | 实测无 DNS 解析记录的遗留死域 | 移除 |
| `DOMAIN-SUFFIX,auth0.com` | 范围过宽——会直接劫持排在后面的 `anthropic.auth0.com` 等其他服务的 Auth0 登录，导致 Claude IP 分裂触发风控 | 在 `include` 改为精确的 `openai.auth0.com` 与 `cdn.auth0.com` |
| `DOMAIN-SUFFIX,algolia.net`、`launchdarkly.com`、`segment.io`、`DOMAIN,static.cloudflareinsights.com` | 通用第三方 SaaS（搜索、特性开关、埋点、CF 统计），全网大量网站共用，会污染 OpenAI 节点 | 移除 |
| `DOMAIN-KEYWORD,openai` | 关键词过宽，容易误命中名称里含 `openai` 的第三方博客或镜像站点 | 在 `include` 中补回明确的 `DOMAIN-SUFFIX,openai.azure.com` |

### Gemini（`config/gemini.yaml`）
- 上游 `google-ai.list` 本身非常干净，除全局剔除 `PROCESS-NAME` 与 `DOMAIN-REGEX` 外，**未剔除任何域名**；仅在 `include` 中额外补全了 `signaler-pa.clients6.google.com` 与 `waa-pa.clients6.google.com`。

## 自定义与本地构建

编辑 `config/*.yaml` 中的 `exclude` / `include` 列表后运行：

```bash
pip install -r requirements.txt
python3 scripts/build.py
```
