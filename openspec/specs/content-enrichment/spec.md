# content-enrichment Specification

## Purpose
为 AI4S Hot 的新摘要补充可读取的公开正文，并记录可追溯的摘要依据。公开网页无法提取时，使用已采集的来源摘录继续生成摘要。

## Requirements

### Requirement: Public HTML evidence

The system SHALL 在配置开启时为新增摘要提取长度受限的公开 HTML。提取失败时 SHALL 使用来源摘录继续运行。

#### Scenario: Public HTML available

- **WHEN** 公开 HTML 通过来源和响应验证并可提取
- **THEN** 摘要使用正文片段，公开归档标记 `public_html` 依据

#### Scenario: Public HTML unavailable

- **WHEN** 正文请求或提取失败
- **THEN** 摘要使用原公开摘录，运行记录回退次数

### Requirement: Temporary evidence boundary

The system SHALL 使用公开标题、摘录及可读取的正文片段生成摘要。公开归档写入短摘要和依据字段。

#### Scenario: Store a summary

- **WHEN** 带有公开正文依据的摘要生成成功
- **THEN** 公开条目存储摘要，以及正文依据类型、网址、哈希和字符数

### Requirement: Configurable extraction bounds

The system SHALL 支持从本地 YAML 设置公开正文提取开关、条目上限、字符数和超时。

#### Scenario: Disabled or already summarized

- **WHEN** 公开正文提取关闭或条目已有摘要
- **THEN** 直接使用现有公开内容和已有摘要

### Requirement: Historical archive compatibility

The system SHALL 支持读取带有已知历史摘要依据类型的公开快照。

#### Scenario: Build from a historical snapshot

- **WHEN** 使用包含旧摘要依据类型的历史归档构建公开页面
- **THEN** 通过历史依据校验并继续构建
