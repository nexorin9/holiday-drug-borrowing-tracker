"""
API 集成测试：使用 httpx TestClient 覆盖所有 API 端点
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "holiday-drug-borrowing-tracker"))

from fastapi.testclient import TestClient
from src.api import app, BorrowRequest, ReturnRequest, SignatureRequest
from src.db import init_db, get_connection


def create_mock_state_machine():
    """工厂函数：创建模拟状态机"""
    mock_sm = MagicMock()
    mock_sm.trigger_borrow.return_value = True
    mock_sm.trigger_return.return_value = True
    mock_sm.check_overdue.return_value = []
    return mock_sm


@pytest.fixture
def client():
    """创建测试客户端，每次测试前初始化数据库并重置状态机"""
    import src.api as api_module
    api_module._state_machine = None

    with TestClient(app) as c:
        yield c

    # 清理全局状态
    api_module._state_machine = None


@pytest.fixture
def setup_db():
    """初始化测试数据库"""
    init_db()
    # 清理每条记录前先清空旧数据保证隔离
    conn = get_connection()
    conn.execute("DELETE FROM borrow_records")
    conn.commit()
    conn.close()
    yield
    # 清理
    conn = get_connection()
    conn.execute("DELETE FROM borrow_records")
    conn.commit()
    conn.close()


def test_post_borrow_success(client, setup_db):
    """测试 POST /borrow 成功（含节假日药师为空）"""
    # 正常借药
    response = client.post("/borrow", json={
        "drug_code": "DRUG001",
        "drug_name": "阿莫西林胶囊",
        "quantity": 10,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })
    assert response.status_code == 200
    data = response.json()
    assert "borrow_id" in data
    assert data["drug_code"] == "DRUG001"
    assert data["quantity"] == 10
    assert data["return_status"] in ("pending", "borrowed")


def test_post_borrow_holiday_mode(client, setup_db):
    """测试节假日药师为空的借药流程"""
    response = client.post("/borrow", json={
        "drug_code": "DRUG002",
        "drug_name": "布洛芬片",
        "quantity": 5,
        "borrower_dept": "急诊科",
        "borrower_no": "NURSE002",
        "pharmacist_no": None,  # 节假日为空
        "expected_return_hours": 48,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["needs_late_confirmation"] is True
    assert data["pharmacist_no"] is None


def test_post_borrow_missing_required_fields(client, setup_db):
    """测试 POST /borrow 缺少必填字段报错"""
    response = client.post("/borrow", json={
        "drug_code": "DRUG001",
        # 缺少 drug_name, quantity, borrower_dept, borrower_no
    })
    assert response.status_code == 422  # Pydantic 验证错误


def test_post_return_success(client, setup_db):
    """测试 POST /return 成功"""
    # 先创建借药记录
    borrow_response = client.post("/borrow", json={
        "drug_code": "DRUG003",
        "drug_name": "维生素C",
        "quantity": 20,
        "borrower_dept": "内分泌科",
        "borrower_no": "NURSE003",
        "pharmacist_no": "PHA002",
        "expected_return_hours": 24,
    })
    borrow_data = borrow_response.json()
    borrow_id = borrow_data["borrow_id"]

    # 还药
    import base64
    sig = base64.b64encode(b"test_signature").decode()
    response = client.post("/return", json={
        "borrow_id": borrow_id,
        "signature_borrower": sig,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["return_status"] == "returned"
    assert data["actual_return_time"] is not None


def test_post_return_borrow_id_not_found(client, setup_db):
    """测试 POST /return borrow_id 不存在报错"""
    import base64
    sig = base64.b64encode(b"test_signature").decode()
    response = client.post("/return", json={
        "borrow_id": "non_existent_id",
        "signature_borrower": sig,
    })
    assert response.status_code == 404


def test_get_records_filter_and_pagination(client, setup_db):
    """测试 GET /records 过滤和分页"""
    # 创建几条借药记录
    for i in range(3):
        client.post("/borrow", json={
            "drug_code": f"DRUG00{i}",
            "drug_name": f"药品{i}",
            "quantity": 10,
            "borrower_dept": "测试科室",
            "borrower_no": f"NURSE{i:03d}",
            "pharmacist_no": "PHA001",
            "expected_return_hours": 24,
        })

    # 测试分页
    response = client.get("/records?page=1&page_size=2")
    assert response.status_code == 200
    data = response.json()
    assert "records" in data
    assert "total" in data
    assert data["page"] == 1
    assert data["page_size"] == 2


def test_get_records_filter_by_status(client, setup_db):
    """测试 GET /records 按状态过滤"""
    # 创建 pending 状态记录（节假日模式，pharmacist_no 为空，状态保持 pending）
    client.post("/borrow", json={
        "drug_code": "DRUG001",
        "drug_name": "药品A",
        "quantity": 5,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": None,  # 节假日模式
        "expected_return_hours": 24,
    })
    # 创建另一条记录
    client.post("/borrow", json={
        "drug_code": "DRUG002",
        "drug_name": "药品B",
        "quantity": 10,
        "borrower_dept": "神经科",
        "borrower_no": "NURSE002",
        "pharmacist_no": None,  # 节假日模式
        "expected_return_hours": 24,
    })

    # 按状态过滤 - pending
    response = client.get("/records?status=pending")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2
    for record in data["records"]:
        assert record["return_status"] == "pending"


def test_get_records_filter_by_dept(client, setup_db):
    """测试 GET /records 按科室过滤"""
    # 创建不同科室记录
    client.post("/borrow", json={
        "drug_code": "DRUG001",
        "drug_name": "药品A",
        "quantity": 5,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })
    client.post("/borrow", json={
        "drug_code": "DRUG002",
        "drug_name": "药品B",
        "quantity": 10,
        "borrower_dept": "神经科",
        "borrower_no": "NURSE002",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })

    # 按科室过滤
    response = client.get("/records?dept=心内科")
    assert response.status_code == 200
    data = response.json()
    for record in data["records"]:
        assert record["borrower_dept"] == "心内科"


def test_get_records_filter_by_drug_code(client, setup_db):
    """测试 GET /records 按药品编码过滤"""
    client.post("/borrow", json={
        "drug_code": "DRUG_SPECIFIC",
        "drug_name": "特定药品",
        "quantity": 5,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })
    client.post("/borrow", json={
        "drug_code": "DRUG_OTHER",
        "drug_name": "其他药品",
        "quantity": 10,
        "borrower_dept": "神经科",
        "borrower_no": "NURSE002",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })

    # 按药品编码过滤
    response = client.get("/records?drug_code=DRUG_SPECIFIC")
    assert response.status_code == 200
    data = response.json()
    for record in data["records"]:
        assert record["drug_code"] == "DRUG_SPECIFIC"


def test_get_records_filter_by_date_range(client, setup_db):
    """测试 GET /records 按日期范围过滤"""
    client.post("/borrow", json={
        "drug_code": "DRUG001",
        "drug_name": "药品A",
        "quantity": 5,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })

    # 日期过滤（使用 ISO 格式）
    from datetime import datetime
    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now().replace(hour=23, minute=59, second=59)).strftime("%Y-%m-%d")

    response = client.get(f"/records?start_date={today}&end_date={tomorrow}")
    assert response.status_code == 200
    data = response.json()
    assert "records" in data
    assert "total" in data


def test_get_records_combined_filters(client, setup_db):
    """测试 GET /records 组合过滤"""
    # 创建多条不同条件的记录
    client.post("/borrow", json={
        "drug_code": "DRUG001",
        "drug_name": "药品A",
        "quantity": 5,
        "borrower_dept": "心内科",
        "borrower_no": "NURSE001",
        "pharmacist_no": "PHA001",
        "expected_return_hours": 24,
    })

    # 组合过滤：科室 + 状态
    response = client.get("/records?dept=心内科&status=pending")
    assert response.status_code == 200
    data = response.json()
    for record in data["records"]:
        assert record["borrower_dept"] == "心内科"
        assert record["return_status"] == "pending"


def test_get_records_pagination(client, setup_db):
    """测试 GET /records 分页边界"""
    # 创建5条记录
    for i in range(5):
        client.post("/borrow", json={
            "drug_code": f"DRUG{i:03d}",
            "drug_name": f"药品{i}",
            "quantity": 5,
            "borrower_dept": "测试科室",
            "borrower_no": f"NURSE{i:03d}",
            "pharmacist_no": "PHA001",
            "expected_return_hours": 24,
        })

    # 测试第一页
    response = client.get("/records?page=1&page_size=2")
    data = response.json()
    assert data["total"] == 5
    assert len(data["records"]) == 2
    assert data["page"] == 1
    assert data["page_size"] == 2

    # 测试第二页
    response = client.get("/records?page=2&page_size=2")
    data = response.json()
    assert len(data["records"]) == 2
    assert data["page"] == 2

    # 测试最后一页
    response = client.get("/records?page=3&page_size=2")
    data = response.json()
    assert len(data["records"]) == 1
    assert data["page"] == 3


def test_get_overdue_and_post_check(client, setup_db):
    """测试 GET /overdue 和 POST /overdue/check"""
    response = client.get("/overdue")
    assert response.status_code == 200
    data = response.json()
    assert "overdue_records" in data

    response = client.post("/overdue/check")
    assert response.status_code == 200
    data = response.json()
    assert "new_overdue_count" in data
    assert "new_overdue_ids" in data


def test_post_signature_upload_and_get(client, setup_db):
    """测试 POST /signature/{borrow_id} 上传签名"""
    # 先创建借药记录
    borrow_response = client.post("/borrow", json={
        "drug_code": "DRUG010",
        "drug_name": "测试药品",
        "quantity": 5,
        "borrower_dept": "测试科室",
        "borrower_no": "NURSE010",
        "pharmacist_no": "PHA010",
        "expected_return_hours": 24,
    })
    borrow_id = borrow_response.json()["borrow_id"]

    # 上传签名
    import base64
    sig = base64.b64encode(b"test_signature_data").decode()
    response = client.post(f"/signature/{borrow_id}", json={
        "signature_data": sig,
    })
    assert response.status_code == 200

    # 查询签名状态
    response = client.get(f"/signature/{borrow_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["borrow_id"] == borrow_id
    assert "signature_borrower" in data
    assert "signature_pharmacist" in data


def test_health_and_version(client):
    """测试健康检查和版本端点"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    response = client.get("/version")
    assert response.status_code == 200
    assert "version" in response.json()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])