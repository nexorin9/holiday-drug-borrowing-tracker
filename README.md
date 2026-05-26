# holiday-drug-borrowing-tracker

节假日住院药房借药追踪系统 —— 支持电子签名会签与状态机驱动的多端追踪工具。

## 项目背景

住院药房在节假日/夜班时段常面临「护士急需用药但药师不在岗」的场景。本系统提供一套完整的借药-还药闭环追踪方案，覆盖 CLI、Web API、联单打印三种交付形态，支持双人电子签名会签，适用于信息科/护理部/药房主任多角色审计追溯。

## 核心功能

- **状态机驱动**：pending → borrowed → returned / overdue，含节假日特殊逻辑（药师可为空，事后补确认）
- **REST API**：FastAPI 实现借药/还药/查询/导出/签名验证等全部接口
- **CLI 客户端**：命令行发起借药、扫码还药、查询记录、导出 PDF
- **联单打印**：Jinja2 模板生成双联打印视图，支持浏览器 print-to-PDF
- **电子签名**：Base64 签名字段录入与验证，支持双人签名会签闭环
- **超时预警**：定时检测逾期记录，药师可查询待跟进列表

## 技术栈

- Python（状态机 + FastAPI + CLI）
- SQLite（本地模拟 HIS 药品流转表）
- transitions 库（状态机）
- Click（CLI）
- Jinja2 + weasyprint（打印模板与 PDF）

## 快速演示

### 环境准备

```bash
cd holiday-drug-borrowing-tracker
pip install -r requirements.txt
```

### 启动 API 服务

```bash
cd holiday-drug-borrowing-tracker
uvicorn src.api:app --reload --port 8000
```

API 文档：http://127.0.0.1:8000/docs

### 发起借药（CLI）

```bash
python -m src.cli borrow --drug-code DRUG001 --quantity 2 --dept 呼吸科 --borrower-no N001
```

### 还药确认（CLI）

```bash
python -m src.cli return --borrow-id <borrow_id> --signature <base64_signature>
```

### 查询记录（CLI）

```bash
python -m src.cli list --status pending
```

### 导出联单 PDF（CLI）

```bash
python -m src.cli export --borrow-id <borrow_id> --output ./output.pdf --format pdf
```

## API 接口一览

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /borrow | 发起借药申请 |
| POST | /return | 还药确认 |
| GET | /records | 查询借药记录 |
| GET | /overdue | 查询逾期记录 |
| POST | /overdue/check | 手动触发超时检测 |
| POST | /signature/{borrow_id} | 上传签名 |
| GET | /signature/{borrow_id} | 查询签名状态 |
| GET | /export/{borrow_id} | 导出联单（HTML/PDF） |
| GET | /stats | 借药统计面板 |
| GET | /reminders | 逾期提醒列表 |
| GET | /health | 健康检查 |
| GET | /version | 版本信息 |

## 目录结构

```
holiday-drug-borrowing-tracker/
├── src/
│   ├── __init__.py
│   ├── api.py          # FastAPI 应用
│   ├── cli.py          # CLI 客户端
│   ├── models.py       # 数据模型
│   ├── db.py           # SQLite 数据库操作
│   ├── state_machine.py # 状态机引擎
│   ├── signature.py    # 电子签名模块
│   └── print_template.py # 联单模板渲染
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_db.py
│   ├── test_state_machine.py
│   ├── test_api.py
│   └── test_cli.py
├── templates/
│   └── borrowing_slip.html
├── data/
│   └── sample.db       # 样例数据库
├── docs/
│   ├── SAMPLE_DATA.md
│   └── MVP_DEMO.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
└── README.md
```

## 最小数据契约

| 字段 | 说明 |
|------|------|
| borrow_id | 唯一借药编号（UUID） |
| drug_code | 药品编码 |
| drug_name | 药品名称 |
| quantity | 借药数量 |
| borrower_dept | 借药科室 |
| borrower_no | 护士工号 |
| pharmacist_no | 药师工号（节假日可为空） |
| borrow_time | 借药时间 |
| expected_return_time | 预计还药时间 |
| actual_return_time | 实际还药时间 |
| return_status | pending / borrowed / returned / overdue |
| signature_borrower | 护士签名（Base64） |
| signature_pharmacist | 药师签名（Base64） |

## 适用岗位

- **住院药房药师**（节假日值班）
- **临床护士**（借用/还药操作）
- **药房主任**（审计追溯）

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |