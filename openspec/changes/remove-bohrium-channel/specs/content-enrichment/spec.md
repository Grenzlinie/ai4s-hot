## ADDED Requirements

### Requirement: Summary enrichment runs without Bohrium
新摘要 SHALL 仅使用公开 HTML 或来源摘录作为正文补充，不调用 Bohrium。旧摘要的来源 SHALL 保持可读取。

#### Scenario: Legacy optional configuration
- **WHEN** 部署 YAML 尚含旧渠道配置，且公开正文提取失败
- **THEN** 忽略旧字段并沿用来源摘录，不安装 CLI、不预留预算、不发起渠道请求。
