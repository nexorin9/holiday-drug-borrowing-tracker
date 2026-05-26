"""
数据模型单元测试：覆盖 BorrowRecord 模型序列化与校验
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models import BorrowRecord, DrugInfo, ReturnStatus
from datetime import datetime


def test_borrow_record_to_dict():
    """测试 BorrowRecord 序列化为字典"""
    record = BorrowRecord(
        borrow_id="TEST001",
        drug_code="DRUG001",
        drug_name="测试药品",
        quantity=3,
        borrower_dept="内科",
        borrower_no="N001",
        pharmacist_no="P001",
        borrow_time="2026-01-01T10:00:00",
        return_status=ReturnStatus.PENDING,
        needs_late_confirmation=False
    )
    d = record.to_dict()
    assert d["borrow_id"] == "TEST001"
    assert d["drug_code"] == "DRUG001"
    assert d["return_status"] == "pending"
    assert d["quantity"] == 3


def test_borrow_record_from_dict():
    """测试 BorrowRecord 从字典反序列化"""
    data = {
        "borrow_id": "TEST002",
        "drug_code": "DRUG002",
        "drug_name": "测试药品2",
        "quantity": 2,
        "borrower_dept": "外科",
        "borrower_no": "N002",
        "pharmacist_no": "P002",
        "borrow_time": "2026-01-02T10:00:00",
        "return_status": "borrowed",
        "needs_late_confirmation": False
    }
    record = BorrowRecord.from_dict(data)
    assert record.borrow_id == "TEST002"
    assert record.return_status == ReturnStatus.BORROWED
    assert record.quantity == 2


def test_borrow_record_from_dict_with_string_status():
    """测试 from_dict 能处理字符串状态的 status 字段"""
    data = {
        "borrow_id": "TEST003",
        "drug_code": "DRUG003",
        "drug_name": "测试药品3",
        "quantity": 1,
        "borrower_dept": "内科",
        "borrower_no": "N003",
        "borrow_time": "2026-01-03T10:00:00",
        "return_status": "returned"
    }
    record = BorrowRecord.from_dict(data)
    assert record.return_status == ReturnStatus.RETURNED


def test_borrow_record_validate_required_fields():
    """测试 BorrowRecord 必填字段校验"""
    # 缺少必填字段应抛出 ValueError
    record = BorrowRecord(
        borrow_id="TEST004",
        drug_code="DRUG004",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N004",
        borrow_time="2026-01-04T10:00:00"
    )
    assert record.validate() is True


def test_borrow_record_validate_missing_borrow_id():
    """测试缺少 borrow_id 时报错"""
    record = BorrowRecord(
        borrow_id="",
        drug_code="DRUG005",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N005",
        borrow_time="2026-01-05T10:00:00"
    )
    with pytest.raises(ValueError, match="Missing required field: borrow_id"):
        record.validate()


def test_borrow_record_validate_missing_drug_code():
    """测试缺少 drug_code 时报错"""
    record = BorrowRecord(
        borrow_id="TEST006",
        drug_code="",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N006",
        borrow_time="2026-01-06T10:00:00"
    )
    with pytest.raises(ValueError, match="Missing required field: drug_code"):
        record.validate()


def test_borrow_record_validate_invalid_quantity():
    """测试 quantity 无效时报错"""
    record = BorrowRecord(
        borrow_id="TEST007",
        drug_code="DRUG007",
        drug_name="测试药品",
        quantity=0,
        borrower_dept="内科",
        borrower_no="N007",
        borrow_time="2026-01-07T10:00:00"
    )
    with pytest.raises(ValueError, match="quantity must be a positive integer"):
        record.validate()


def test_borrow_record_validate_negative_quantity():
    """测试负数 quantity 时报错"""
    record = BorrowRecord(
        borrow_id="TEST008",
        drug_code="DRUG008",
        drug_name="测试药品",
        quantity=-1,
        borrower_dept="内科",
        borrower_no="N008",
        borrow_time="2026-01-08T10:00:00"
    )
    with pytest.raises(ValueError, match="quantity must be a positive integer"):
        record.validate()


def test_borrow_record_validate_missing_borrower_dept():
    """测试缺少 borrower_dept 时报错"""
    record = BorrowRecord(
        borrow_id="TEST009",
        drug_code="DRUG009",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="",
        borrower_no="N009",
        borrow_time="2026-01-09T10:00:00"
    )
    with pytest.raises(ValueError, match="Missing required field: borrower_dept"):
        record.validate()


def test_return_status_enum_values():
    """测试 ReturnStatus 枚举值"""
    assert ReturnStatus.PENDING.value == "pending"
    assert ReturnStatus.BORROWED.value == "borrowed"
    assert ReturnStatus.RETURNED.value == "returned"
    assert ReturnStatus.OVERDUE.value == "overdue"


def test_is_signature_complete_false():
    """测试签名未完整时返回 False"""
    record = BorrowRecord(
        borrow_id="TEST010",
        drug_code="DRUG010",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N010",
        borrow_time="2026-01-10T10:00:00",
        signature_borrower=None,
        signature_pharmacist=None
    )
    assert record.is_signature_complete() is False


def test_is_signature_complete_partial():
    """测试仅有借方签名时返回 False"""
    record = BorrowRecord(
        borrow_id="TEST011",
        drug_code="DRUG011",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N011",
        borrow_time="2026-01-11T10:00:00",
        signature_borrower="sig_borrower",
        signature_pharmacist=None
    )
    assert record.is_signature_complete() is False


def test_is_signature_complete_full():
    """测试双人签名完整时返回 True"""
    record = BorrowRecord(
        borrow_id="TEST012",
        drug_code="DRUG012",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N012",
        borrow_time="2026-01-12T10:00:00",
        signature_borrower="sig_borrower",
        signature_pharmacist="sig_pharmacist"
    )
    assert record.is_signature_complete() is True


def test_drug_info_to_dict():
    """测试 DrugInfo 序列化为字典"""
    drug = DrugInfo(
        drug_code="DRUG001",
        drug_name="测试药品",
        spec="10mg",
        unit="盒"
    )
    d = drug.to_dict()
    assert d["drug_code"] == "DRUG001"
    assert d["drug_name"] == "测试药品"
    assert d["spec"] == "10mg"
    assert d["unit"] == "盒"


def test_borrow_record_optional_pharmacist():
    """测试 pharmacist_no 可为空（节假日场景）"""
    record = BorrowRecord(
        borrow_id="TEST013",
        drug_code="DRUG013",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N013",
        pharmacist_no=None,
        borrow_time="2026-01-13T10:00:00",
        needs_late_confirmation=True
    )
    assert record.pharmacist_no is None
    assert record.needs_late_confirmation is True
    assert record.validate() is True


def test_borrow_record_to_dict_roundtrip():
    """测试 to_dict -> from_dict 往返一致性"""
    original = BorrowRecord(
        borrow_id="TEST014",
        drug_code="DRUG014",
        drug_name="测试药品",
        quantity=5,
        borrower_dept="外科",
        borrower_no="N014",
        pharmacist_no="P014",
        borrow_time="2026-01-14T10:00:00",
        return_status=ReturnStatus.BORROWED,
        needs_late_confirmation=False,
        signature_borrower="sig"
    )
    d = original.to_dict()
    restored = BorrowRecord.from_dict(d)
    assert restored.borrow_id == original.borrow_id
    assert restored.drug_code == original.drug_code
    assert restored.quantity == original.quantity
    assert restored.return_status == original.return_status