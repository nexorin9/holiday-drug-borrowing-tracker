"""
数据模型：BorrowRecord（借药记录）、DrugInfo（药品信息）
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class ReturnStatus(str, Enum):
    PENDING = "pending"
    BORROWED = "borrowed"
    RETURNED = "returned"
    OVERDUE = "overdue"


@dataclass
class DrugInfo:
    """药品信息模型"""
    drug_code: str
    drug_name: str
    spec: str
    unit: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BorrowRecord:
    """
    借药记录模型
    字段：borrow_id、drug_code、drug_name、quantity、borrower_dept、borrower_no、
          pharmacist_no（节假日可为空）、borrow_time、expected_return_time、
          actual_return_time、return_status、signature_borrower、signature_pharmacist
    """
    borrow_id: str
    drug_code: str
    drug_name: str
    quantity: int
    borrower_dept: str
    borrower_no: str
    pharmacist_no: Optional[str] = None
    borrow_time: Optional[str] = None
    expected_return_time: Optional[str] = None
    actual_return_time: Optional[str] = None
    return_status: ReturnStatus = ReturnStatus.PENDING
    signature_borrower: Optional[str] = None
    signature_pharmacist: Optional[str] = None
    needs_late_confirmation: bool = False

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["return_status"] = self.return_status.value if isinstance(self.return_status, ReturnStatus) else self.return_status
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BorrowRecord":
        if "return_status" in data and isinstance(data["return_status"], str):
            data["return_status"] = ReturnStatus(data["return_status"])
        return cls(**data)

    def validate(self) -> bool:
        """校验必填字段"""
        required = ["borrow_id", "drug_code", "borrower_dept", "borrower_no", "borrow_time"]
        for field_name in required:
            value = getattr(self, field_name, None)
            if value is None or (isinstance(value, str) and not value.strip()):
                raise ValueError(f"Missing required field: {field_name}")
        if self.quantity is None or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        return True

    def is_signature_complete(self) -> bool:
        """检查签名是否完整（双人签名）"""
        return bool(self.signature_borrower and self.signature_pharmacist)