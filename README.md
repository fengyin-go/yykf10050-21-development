# 合同审查台

本地NLP模型根据合同条款段落判断风险级别与缺失条款，展示判断依据并将模糊条款交给人工复核。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 合同登记 | `contract` | 合同 | 合同编号、合同名称、签约主体 |
| 条款抽取 | `clause` | 条款 | 条款编号、条款内容、条款分类 |
| 风险模型 | `risk_model` | 风险模型 | 模型版本、训练样本、准确率值 |
| 风险评估 | `risk_result` | 风险评估 | 评估编号、条款编号、风险等级 |
| 人工复核 | `review` | 人工复核 | 复核编号、原评估结果、复核意见 |
| 条款模板 | `template` | 条款模板 | 模板名称、条款分类、标准表述 |
| 缺失条款 | `gap` | 缺失条款 | 合同编号、缺失类型、影响程度 |
| 签约主体 | `party` | 签约主体 | 主体名称、信用等级、历史纠纷 |
| 期限管理 | `deadline` | 期限 | 期限编号、起算日期、截止日期 |
| 修订记录 | `amendment` | 修订记录 | 修订编号、修订内容、修订原因 |
| 关键词库 | `keyword` | 关键词 | 关键词、风险权重、匹配模式 |
| 训练样本 | `train_data` | 训练样本 | 样本编号、条款原文、标注结果 |
| 版本比对 | `compare` | 版本比对 | 比对编号、源版本号、目标版本 |
| 法规库 | `statute` | 法规 | 法规编号、法规名称、发布单位 |
| 纠错反馈 | `feedback` | 纠错 | 纠错编号、原预测项、正确结果 |
| 义务矩阵 | `obligation` | 义务矩阵 | 义务编号、责任主体、义务内容 |
| 违约金条款 | `penalty` | 违约金 | 条款编号、触发条件、计算方式 |
| 历史合同 | `history` | 历史合同 | 合同编号、合同摘要、履行状态 |
| 批量审核 | `batch` | 批量审核 | 批次编号、合同数量、审核进度 |
| 审核报告 | `report` | 审核报告 | 报告编号、合同编号、风险汇总 |

## 补正工作台（rectify）

缺失条款按「风险理由 + 责任主体」定位到可补正义务，形成各合同的补正对象，
支撑经办人从审核报告勾选合同/义务、签发补正通知的完整流程。前端入口在侧栏
「补正工作台」（路由 `/rectify`），后端为独立服务 `app/services/rectify.py`
与路由 `app/routers/rectify.py`（固定前缀 `/api/rectify`，先于通用
`/api/{module}` 注册）。

核心规则：

- **筛选定位**：按合同编号、模板义务编号、责任主体、义务编号筛选补正对象；
  按责任主体（如乙方）筛选时其他主体义务不会混入。
- **附件与补齐分开**：附件提交后为「待审批」，目标仍显示需办及审批原因；
  获批后转为「已确认补齐」，该义务不再发通知，驳回则回到需办。
- **待签发清单**：勾选义务组成补正申请，确认范围后进入待签发；范围变化可重开，
  重开时保留各责任主体原有的选择及原因。
- **逐项核实与去重**：签发时逐项核实资格，已补齐、未选事项不发通知；同一补正
  对象至多一张通知，整批重送或范围重开都不会重复发出，另一项仍可沿原选择办理。
- **凭据留痕与回查**：通知保留签发当时的义务编号、模板义务与原证据；
  可从审核报告（`/api/rectify/reports/{报告编号}`）核对所选合同、义务、曾查证据
  及每项是已签发还是已补齐未发。

主要接口：`GET /api/rectify/targets`、
`POST /api/rectify/targets/{id}/attachments|approve|reject`、
`GET/POST /api/rectify/applications`、
`POST /api/rectify/applications/{id}/confirm|reopen|issue`、
`GET /api/rectify/notices`、`GET /api/rectify/reports/{报告编号}`。
端到端验收脚本见 `dev-scripts/verify_rectify.py`（需先在 8000 端口起后端）。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
