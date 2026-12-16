## Why

公开摘要与 RSS 摘录可能缺少方法和结果的上下文。公开 HTML 已能为部分文章补充正文。第三方图谱凭据失效后，摘要补充收敛到可读取的公开正文和来源摘录，以便定时采集继续运行。

## What Changes

- 从公开 HTML 提取长度受限的正文。网页无法读取时，使用来源摘录生成摘要。
- 退役第三方图谱 CLI、凭据同步与每日额度账本。
- 为新生成的正文摘要记录公开依据。恢复历史快照时仍可读取已知的历史依据类型。

## Capabilities

### New Capabilities

- `content-enrichment` 提供公开 HTML 摘要补充及来源记录。

### Modified Capabilities

- `classification-recovery` 明确期刊候选回补使用可核验的公开元数据。

## Impact

涉及摘要采集、归档读取、YAML 配置、凭据同步和 GitHub Actions。退役前的验收见历史记录。
