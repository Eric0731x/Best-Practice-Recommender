# 后端与数据库设计

## MVP 边界

当前实现优先保证个人项目可本地运行、可测试、可继续扩展：

- 后端框架：FastAPI。
- 数据库：SQLite，JSON 字段以 TEXT 存储。
- 推荐排序：本地规则评分，保留 `semantic_match`、`skill_match`、`memory_match`、`feedback_score` 四类分数。
- AI：`LocalIntentParser` 作为确定性本地适配器，之后可替换为 OpenAI、Anthropic 或自定义 API。
- Memory0：`memory_store` 表模拟短期会话、长期偏好、反馈记忆和偏好记忆。
- FAISS：当前未引入重型依赖，推荐服务已预留语义分接口；接入真实 embedding/FAISS 时替换 semantic scoring 即可。

## 目录结构

```text
app/
  config.py          # 运行配置
  database.py        # SQLite 连接、初始化、JSON 编解码
  main.py            # FastAPI 路由
  repositories.py    # 数据访问层
  schemas.py         # 请求/响应模型
  services.py        # 意图解析、记忆、推荐评分
tests/
  test_api.py        # API 行为测试
  test_database.py   # 数据库结构测试
```

## 数据表

### users

存储用户基础信息和偏好 JSON。MVP 支持匿名用户，API 首次使用 `user_id` 时会自动创建默认用户，降低前端接入成本。

### cases

存储案例标题、链接、来源、技能标签、Markdown 摘要、媒体列表、元数据和预留 embedding 字段。

### feedback

记录用户对案例的 0-100 评分和备注，并作为后续推荐加权信号。

### memory_store

本地 Memory0 兼容结构：

- `short_term_session`：当前会话上下文。
- `long_term_profile`：长期用户画像预留。
- `feedback_memory`：历史反馈摘要。
- `preference_memory`：从意图和反馈沉淀出的搜索加权偏好。

### events

统一埋点表，记录 idea 输入、推荐请求、AI 调用、案例上传、反馈等事件。

## 推荐评分

`RecommendationService` 输出四项评分：

- `semantic_match`：当前为意图关键词与案例元数据重叠度。
- `skill_match`：意图技能与案例技能重叠度。
- `memory_match`：用户记忆偏好与案例标签重叠度。
- `feedback_score`：用户对同案例的历史平均反馈，无反馈时默认为 50。

最终分数：

```text
semantic_match * 0.4
+ skill_match * 0.25
+ memory_match * 0.2
+ feedback_score * 0.15
```

## TDD 流程

已覆盖的行为：

- 健康检查。
- Idea 解析，并写入 Memory0 本地记忆。
- 案例上传。
- 推荐 Top-N 排序。
- 用户反馈写入并更新反馈记忆。
- AI 查询在无 API Key 时使用本地适配器。
- 数据库初始化创建必需表。

运行：

```bash
pytest
```

## 后续接入点

### 真实 AI 服务

在 `app/services.py` 中新增 `OpenAIIntentParser` 或 `AnthropicIntentParser`，保持返回 `ParsedIntent`。`/api/ai/query` 可根据请求中的 `api_url`、`api_key`、`model` 选择适配器。

### FAISS 向量检索

新增 embedding 生成服务，将向量写入 `cases.semantic_vector`，并在推荐前用 FAISS 召回候选案例，再交给 `RecommendationService.rank()` 做混合排序。

### 真实 Memory0

将 `MemoryService` 的读写从 SQLite JSON 替换为 Memory0 SDK；API 和推荐服务无需大改，因为它们只依赖统一 memory dict。

