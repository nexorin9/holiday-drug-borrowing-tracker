"""
状态机单元测试
覆盖所有状态转换路径和节假日特殊逻辑
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from src.state_machine import BorrowStateMachine, create_state_machine
from src.models import BorrowRecord, ReturnStatus


def create_mock_record(
    borrow_id: str,
    status: ReturnStatus = ReturnStatus.PENDING,
    pharmacist_no: str = "P001",
    borrow_time: str = None,
) -> BorrowRecord:
    """创建测试用 BorrowRecord"""
    if borrow_time is None:
        borrow_time = datetime.now().isoformat()
    return BorrowRecord(
        borrow_id=borrow_id,
        drug_code="EXAMPLE_DRUG_001",
        drug_name="测试药品",
        quantity=1,
        borrower_dept="内科",
        borrower_no="N001",
        pharmacist_no=pharmacist_no,
        borrow_time=borrow_time,
        expected_return_time=(datetime.now() + timedelta(hours=48)).isoformat(),
        return_status=status,
    )


class TestBorrowStateMachine:
    """测试 BorrowStateMachine"""

    def setup_method(self):
        """每个测试方法前初始化状态机"""
        self.records_store: list[BorrowRecord] = []
        self.updated_records: list[BorrowRecord] = []

        def get_pending_records():
            return [r for r in self.records_store if r.return_status == ReturnStatus.PENDING]

        def update_record(record: BorrowRecord):
            # 更新 store 中的记录
            for i, r in enumerate(self.records_store):
                if r.borrow_id == record.borrow_id:
                    self.records_store[i] = record
                    break
            # 记录更新
            self.updated_records.append(record)

        self.sm = create_state_machine(
            get_pending_records=get_pending_records,
            update_record=update_record,
            timeout_hours=48,
            check_interval_seconds=300,
        )

    def test_pending_to_borrowed_transition(self):
        """测试 pending → borrowed 转换"""
        record = create_mock_record("TEST001")
        self.records_store.append(record)

        result = self.sm.trigger_borrow(record)

        assert result is True
        assert record.return_status == ReturnStatus.BORROWED
        assert any(r.borrow_id == "TEST001" and r.return_status == ReturnStatus.BORROWED for r in self.updated_records)

    def test_borrowed_to_returned_transition(self):
        """测试 borrowed → returned 转换"""
        record = create_mock_record("TEST002", status=ReturnStatus.BORROWED)
        self.records_store.append(record)

        result = self.sm.trigger_return(record)

        assert result is True
        assert record.return_status == ReturnStatus.RETURNED
        assert record.actual_return_time is not None

    def test_pending_to_overdue_by_timer(self):
        """测试 pending 超时 → overdue 转换（定时器模拟）"""
        # 创建一个 49 小时前的 borrow_time，触发超时
        old_time = datetime.now() - timedelta(hours=49)
        record = create_mock_record("TEST003", borrow_time=old_time.isoformat())
        self.records_store.append(record)

        new_overdue = self.sm.check_overdue()

        assert len(new_overdue) == 1
        assert new_overdue[0].borrow_id == "TEST003"
        assert new_overdue[0].return_status == ReturnStatus.OVERDUE

    def test_holiday_no_pharmacist_borrow(self):
        """测试节假日 pharmacist_no 为空的借还流程"""
        # pharmacist_no 为 None，模拟节假日场景
        record = create_mock_record("TEST004", pharmacist_no=None)
        self.records_store.append(record)

        result = self.sm.trigger_borrow(record)

        assert result is True
        assert record.return_status == ReturnStatus.BORROWED
        assert record.needs_late_confirmation is True

    def test_holiday_no_pharmacist_return(self):
        """测试节假日药师为空时还药（事后补确认）"""
        # 创建 borrowed 状态且 pharmacist_no 为 None 的记录
        record = create_mock_record("TEST005", status=ReturnStatus.BORROWED, pharmacist_no=None)
        self.records_store.append(record)

        result = self.sm.trigger_return(record)

        assert result is True
        assert record.return_status == ReturnStatus.RETURNED
        assert record.actual_return_time is not None

    def test_double_return_error(self):
        """测试重复还药（状态已为 returned）报错"""
        record = create_mock_record("TEST006", status=ReturnStatus.RETURNED)
        self.records_store.append(record)

        result = self.sm.trigger_return(record)

        assert result is False

    def test_borrow_wrong_state(self):
        """测试非法状态转换（borrowed 状态再次 borrow）"""
        record = create_mock_record("TEST007", status=ReturnStatus.BORROWED)
        self.records_store.append(record)

        result = self.sm.trigger_borrow(record)

        assert result is False

    def test_expire_wrong_state(self):
        """测试非法状态转换（borrowed 状态 expire）"""
        record = create_mock_record("TEST008", status=ReturnStatus.BORROWED)
        self.records_store.append(record)

        result = self.sm.trigger_expire(record)

        assert result is False

    def test_check_overdue_no_overdue(self):
        """测试无逾期记录时 check_overdue 返回空列表"""
        # 所有记录都是刚创建的，不超过 48 小时
        for i in range(3):
            record = create_mock_record(f"TEST_NO_OVERDUE_{i}")
            self.records_store.append(record)

        new_overdue = self.sm.check_overdue()

        assert len(new_overdue) == 0

    def test_check_overdue_multiple(self):
        """测试多个 pending 记录中有部分超时时"""
        # 2 个超时的，1 个正常的
        old_time = datetime.now() - timedelta(hours=50)
        record1 = create_mock_record("TEST_OVERDUE_1", borrow_time=old_time.isoformat())
        record2 = create_mock_record("TEST_OVERDUE_2", borrow_time=old_time.isoformat())
        record3 = create_mock_record("TEST_NORMAL")

        self.records_store.extend([record1, record2, record3])

        new_overdue = self.sm.check_overdue()

        assert len(new_overdue) == 2
        overdue_ids = {r.borrow_id for r in new_overdue}
        assert "TEST_OVERDUE_1" in overdue_ids
        assert "TEST_OVERDUE_2" in overdue_ids
        assert "TEST_NORMAL" not in overdue_ids

    def test_state_machine_factory(self):
        """测试工厂函数 create_state_machine"""
        mock_get = MagicMock(return_value=[])
        mock_update = MagicMock()

        sm = create_state_machine(
            get_pending_records=mock_get,
            update_record=mock_update,
            timeout_hours=24,
            check_interval_seconds=60,
        )

        assert sm.timeout_hours == 24
        assert sm.check_interval_seconds == 60