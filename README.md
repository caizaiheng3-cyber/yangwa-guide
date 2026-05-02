# 智慧父母 - 亲子教育AI助手

🌟 针对每个孩子具体情况的AI教育顾问

## 产品定位

家长输入具体教育场景（如"孩子不写作业怎么办"），AI基于孩子的年龄、性格特点给出定制化、可执行的教育建议，而不是泛泛的育儿理论。

## 核心功能

- **场景化问答**：描述具体问题 → 得到个性化建议
- **孩子档案**：记住孩子的年龄、性格、兴趣，建议越来越准
- **AI自动提取档案**：从对话中自动分析孩子的特点
- **专业教育理论**：结合发展心理学和儿童教育理论

## 快速启动

```bash
# 1. 安装依赖
pip install fastapi uvicorn httpx openai

# 2. 设置API Key（使用DeepSeek）
export DEEPSEEK_API_KEY="你的DeepSeek API Key"

# 3. 启动服务
python main.py

# 4. 打开浏览器
open http://localhost:8000
```

## 部署到Railway

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/xxx)

1. 点击上方按钮
2. 连接GitHub仓库
3. 设置环境变量 `DEEPSEEK_API_KEY`
4. 部署完成

## 部署到Zeabur

1. 将项目推送到GitHub
2. 在 zeabur.com 导入仓库
3. 设置环境变量 `DEEPSEEK_API_KEY`
4. 部署

## 技术栈

- 后端：FastAPI (Python)
- 前端：原生HTML/CSS/JS（单页应用）
- AI：DeepSeek API
- 数据：本地JSON文件（无数据库依赖）

## 项目结构

```
parenting-ai/
├── main.py              # FastAPI服务 + 前端页面
├── backend/
│   └── parenting_agent.py  # AI对话核心逻辑
├── data/                # 会话数据（自动创建）
├── Dockerfile           # 容器化部署
├── railway.toml         # Railway配置
└── README.md
```

## API

- `GET /` — 前端页面
- `POST /api/chat` — AI对话
- `POST /api/child_profile` — 更新孩子档案
- `GET /api/session/{id}` — 获取会话信息
- `GET /api/health` — 健康检查
