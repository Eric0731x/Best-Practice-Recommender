# Best Practice Recommender Backend

个人可交付版“最佳实践参考器”后端 MVP。

## 功能范围

- FastAPI API：Idea 解析、推荐、反馈、案例上传、AI 查询、埋点。
- SQLite 数据库：用户、案例、反馈、Memory0 本地存储、事件埋点。
- TDD 测试：覆盖核心接口、数据库初始化、推荐评分、反馈闭环。
- 可替换适配层：AI、Memory0、向量检索先用本地实现，之后可换真实服务。

## 本地运行

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
uvicorn app.main:app --reload
```

默认数据库位置：`data/app.db`。测试使用临时数据库，不会污染本地数据。

## 关键 API

- `POST /api/idea/parse`
- `POST /api/recommend`
- `POST /api/feedback`
- `POST /api/case/upload`
- `POST /api/ai/query`
- `POST /api/events`
- `GET /health`

