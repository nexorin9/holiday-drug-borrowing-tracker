# MVP 演示路径

## 环境准备

```bash
cd holiday-drug-borrowing-tracker
pip install -r requirements.txt
```

## 启动 API 服务

```bash
uvicorn src.api:app --reload --port 8000
```

API 文档：http://127.0.0.1:8000/docs

## 演示路径 1：护士发起借药（CLI）

```bash
# 正常借药
python -m src.cli borrow --drug-code EXAMPLE_DRUG_001 --quantity 2 --dept ICU --borrower-no N001 --pharmacist-no P001

# 节假日借药（药师不在）
python -m src.cli borrow --drug-code EXAMPLE_DRUG_002 --quantity 1 --dept 呼吸科 --borrower-no N002
```

## 演示路径 2：还药确认（CLI）

```bash
# 假设 borrow_id 为 <UUID>，从借药成功输出中获取
python -m src.cli return --borrow-id <BORROW_ID> --signature dGVzdF9zaWduYXR1cmU=
```

## 演示路径 3：查询待还记录（CLI）

```bash
# 查询所有 pending 状态的记录
python -m src.cli list --status pending

# 查询某个科室的记录
python -m src.cli list --dept ICU

# 查询超时的记录
python -m src.cli list --status overdue
```

## 演示路径 4：导出联单 PDF（CLI）

```bash
# 导出为 HTML
python -m src.cli export --borrow-id <BORROW_ID> --format html

# 导出为 PDF
python -m src.cli export --borrow-id <BORROW_ID> --format pdf --output slip.pdf
```

## 演示路径 5：签名状态查询（API）

```bash
# 健康检查
curl http://127.0.0.1:8000/health

# 获取版本
curl http://127.0.0.1:8000/version

# 查询签名状态
curl http://127.0.0.1:8000/signature/<BORROW_ID>

# 查看逾期提醒
curl http://127.0.0.1:8000/reminders

# 触发超时检测
curl -X POST http://127.0.0.1:8000/overdue/check
```

## 演示路径 6：Web UI 查看联单

启动服务后，在浏览器打开：
- http://127.0.0.1:8000/export/<BORROW_ID>?format=html

可查看双联打印样式，点击"打印联单"按钮可调用浏览器打印功能导出 PDF。

## 完整流程演示

```bash
# 1. 启动服务
uvicorn src.api:app --reload --port 8000 &

# 2. 发起借药（节假日模式）
python -m src.cli borrow --drug-code EXAMPLE_DRUG_001 --quantity 2 --dept ICU --borrower-no N001

# 3. 查询借药记录
python -m src.cli list --status borrowed

# 4. 还药确认
python -m src.cli return --borrow-id <BORROW_ID> --signature dGVzdF9zaWduYXR1cmU=

# 5. 导出联单
python -m src.cli export --borrow-id <BORROW_ID> --format pdf --output my_slip.pdf

# 6. 查看签名状态
curl http://127.0.0.1:8000/signature/<BORROW_ID>
```