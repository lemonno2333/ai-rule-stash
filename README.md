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

## 自定义与本地构建

编辑 `config/*.yaml` 中的 `exclude` / `include` 列表后运行：

```bash
pip install -r requirements.txt
python3 scripts/build.py
```
