# 科研知识库 RAG 问答助手

面向论文阅读、实验记录和技术文档管理场景，构建本地 RAG 知识库问答系统。支持 URL 和文件导入、文本切分、向量检索、基于文档的问答生成和来源追溯。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | FastAPI、Pydantic |
| LLM 编排 | LangChain |
| 本地大模型 | Ollama + qwen2.5:1.5b |
| 前端框架 | Vue 3、Vite、PrimeVue |
| 向量数据库 | Qdrant |
| Embedding | sentence-transformers / all-mpnet-base-v2 |
| 文本切分 | RecursiveCharacterTextSplitter (chunk_size=200, overlap=50) |
| 环境管理 | Conda |

## 系统架构

```
用户输入（URL / .txt / .md 文件 / 问题）
    ↓
┌─────────────────────────────────────────────┐
│  FastAPI 后端 (main.py, port 8001)          │
│                                             │
│  /inject  → WebBaseLoader → 文本切分 → 入库  │
│  /upload  → 文件读取 → 文本切分 → 入库       │
│  /ask     → Top-K 检索 → Prompt 拼接 → LLM  │
│  /search  → Top-K 检索 → 返回片段            │
└─────────────┬───────────────────────────────┘
              ↓
┌─────────────────────┐    ┌──────────────────┐
│  Qdrant (port 6333) │    │ Ollama (11434)   │
│  向量存储与检索       │    │ qwen2.5:1.5b    │
└─────────────────────┘    └──────────────────┘
```

## 核心功能

### 知识导入
- **URL 导入**：输入网页链接，自动加载、清洗、切分并写入 Qdrant
- **文件上传**：支持上传 .txt 和 .md 文件，读取内容后切分、向量化入库
- 每条知识来源在 metadata 中保存 source 字段，用于来源追溯

### 知识库问答
- 用户输入问题后，系统先从 Qdrant 执行 Top-K 语义检索（k=5）
- 检索片段拼接为上下文，结合科研问答 Prompt 调用 Ollama 生成回答
- Prompt 要求模型严格基于检索片段回答，不允许脱离知识库自由发挥
- 如果知识库无相关内容，明确返回"无法基于已有文档回答"

### 来源追溯
- 回答包含三个结构化区域：**回答内容**、**参考来源**、**相关片段**
- 参考来源列出所有引用文档的 source（自动去重）
- 相关片段展示每个检索片段的来源和前 200 字摘要

### 知识库管理
- 展示已导入文档列表及各文档 Chunk 数量
- 支持按来源删除文档向量数据
- 支持语义检索测试，输入关键词查看 Qdrant 检索结果

### 状态展示
- 显示当前 LLM 模型和 Embedding 模型名称
- 实时检测 Qdrant 和 Ollama 连接状态
- 显示最近一次问答的响应时间

## 本地启动方式

### 前置条件

- 已安装 Qdrant（本地 qdrant.exe，端口 6333）
- 已安装 Ollama，已拉取模型 `qwen2.5:1.5b`
- 已安装 Conda，创建环境 `ragapp`
- 已安装 Node.js 20+

### 启动步骤

**1. 启动 Qdrant**

```bash
.\qdrant.exe
# Qdrant HTTP listening on 6333
```

**2. 启动 Ollama**

```bash
ollama serve
# 或确认 Ollama 已在后台运行，端口 11434
```

**3. 安装后端依赖（首次）**

```bash
conda activate ragapp
cd llm_service
pip install -r requirements.txt
```

**4. 启动后端**

```bash
conda activate ragapp
cd llm_service
python main.py
# 服务运行在 http://localhost:8001
```

**5. 构建前端（如修改了 VUE 源码）**

```bash
cd VUE
npm install
npm run build
# 将 VUE/dist 下所有文件复制到 llm_service/dist
```

**6. 访问**

浏览器打开 http://localhost:8001

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/ask` | 知识库问答，返回回答 + 来源 + 片段摘要 |
| POST | `/search` | 语义检索测试 |
| POST | `/inject` | 导入 URL 到知识库 |
| POST | `/upload` | 上传 .txt/.md 文件到知识库 |
| POST | `/delete_by_metadata` | 按来源删除文档 |
| GET | `/metadata/counts` | 获取文档 Chunk 统计 |
| GET | `/api/config` | 获取模型配置 |
| GET | `/api/status` | 获取 Qdrant/Ollama 连接状态 |

## 项目结构

```
research-rag-assistant/
├── llm_service/              # 后端服务
│   ├── main.py               # FastAPI 入口，路由与 RAG 逻辑
│   ├── config.py             # 配置项（模型名、端口等）
│   ├── schemas.py            # Pydantic 数据模型
│   ├── vectordb.py           # Qdrant 向量数据库操作
│   ├── tools.py              # LangChain Retriever 工具
│   ├── graph.py              # LangGraph 工作流（备用）
│   ├── requirements.txt      # Python 依赖
│   └── dist/                 # 前端构建产物（静态文件）
├── VUE/                      # 前端源码
│   ├── src/
│   │   ├── App.vue           # 主页面组件
│   │   ├── main.js           # Vue 入口
│   │   └── assets/
│   │       └── main.css      # 全局样式
│   ├── index.html            # HTML 模板
│   ├── package.json          # 前端依赖
│   └── vite.config.js        # Vite 配置
├── qdrant.exe                # Qdrant 可执行文件（不提交）
├── README.md                 # 项目说明
└── LICENSE                   # MIT 许可证
```

## 后续优化

- 支持 PDF 文件上传与解析
- SSE 流式输出回答
- 用户登录与权限管理
- 多知识库管理
- 历史会话持久化
- Docker Compose 一键部署

## 注意事项

- 本项目依赖本地 Qdrant 和 Ollama，不依赖 Docker，适合本地开发与演示
- qdrant.exe 和 OllamaSetup.exe 不会提交到 Git，需自行下载安装
- 向量数据存储在 storage/ 目录，已通过 .gitignore 排除
- 前端构建产物位于 llm_service/dist/，修改前端源码后需重新构建
