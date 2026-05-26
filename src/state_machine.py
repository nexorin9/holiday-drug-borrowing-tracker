"""
借药状态机引擎
使用 transitions 库实现借药状态流转：pending→borrowed→returned/overdue
节假日特殊逻辑：pharmacist_no 可为空，事后补确认
"""
import threading
import time
from datetime import datetime, timedelta
from typing import Optional, Callable, List

from transitions import Machine

from .models import BorrowRecord, ReturnStatus


class BorrowStateMachine:
    """
    借药状态机

    状态：
    - pending：待借药（已创建申请，等待药师确认）
    - borrowed：已借出（药师已确认，或节假日后补确认）
    - returned：已归还
    - overdue：已逾期（超时未还）

    事件：
    - borrow：确认借药（药师确认或节假日后补确认）
    - return_borrow：归还药品
    - expire：逾期（定时器触发）
    """

    states = [
        "pending",
        "borrowed",
        "returned",
        "overdue",
    ]

    def __init__(
        self,
        get_pending_records: Callable[[], List[BorrowRecord]],
        update_record: Callable[[BorrowRecord], None],
        timeout_hours: int = 48,
        check_interval_seconds: int = 300,
    ):
        """
        初始化状态机

        Args:
            get_pending_records: 获取所有 pending 状态记录的函数
            update_record: 更新记录的函数
            timeout_hours: 超时小时数（默认 48 小时）
            check_interval_seconds: 超时检测间隔（默认 5 分钟）
        """
        self.get_pending_records = get_pending_records
        self.update_record = update_record
        self.timeout_hours = timeout_hours
        self.check_interval_seconds = check_interval_seconds

        self._machine = Machine(
            model=self,
            states=BorrowStateMachine.states,
            initial="pending",
            auto_transitions=False,
        )

        # 定义转换：pending -> borrowed（借药确认）
        self._machine.add_transition(
            trigger="borrow",
            source="pending",
            dest="borrowed",
        )

        # 定义转换：borrowed -> returned（还药）
        self._machine.add_transition(
            trigger="return_borrow",
            source="borrowed",
            dest="returned",
        )

        # 定义转换：pending -> overdue（超时）
        self._machine.add_transition(
            trigger="expire",
            source="pending",
            dest="overdue",
        )

        # 启动超时检测定时器
        self._timer: Optional[threading.Timer] = None
        self._stop_timer = False
        self._start_timeout_timer()

    def _set_machine_state(self, state: str):
        """设置机器状态到指定状态"""
        self._machine.set_state(state)

    def trigger_borrow(self, record: BorrowRecord) -> bool:
        """
        触发借药事件

        Args:
            record: 借药记录

        Returns:
            是否成功转换状态
        """
        if record.return_status != ReturnStatus.PENDING:
            return False

        # 重置状态机到初始状态
        self._set_machine_state("pending")

        # 如果 pharmacist_no 为空，设置 needs_late_confirmation
        if not record.pharmacist_no:
            record.needs_late_confirmation = True

        # 状态转换
        try:
            self.borrow()
            record.return_status = ReturnStatus.BORROWED
            self.update_record(record)
            return True
        except Exception:
            return False

    def trigger_return(self, record: BorrowRecord) -> bool:
        """
        触发还药事件

        Args:
            record: 借药记录

        Returns:
            是否成功转换状态
        """
        if record.return_status != ReturnStatus.BORROWED:
            return False

        # 设置状态机到 borrowed 状态（因为是从 borrowed -> returned）
        self._set_machine_state("borrowed")

        try:
            self.return_borrow()
            record.return_status = ReturnStatus.RETURNED
            record.actual_return_time = datetime.now().isoformat()
            self.update_record(record)
            return True
        except Exception:
            return False

    def trigger_expire(self, record: BorrowRecord) -> bool:
        """
        触发逾期事件（定时器检测到超时）

        Args:
            record: 借药记录

        Returns:
            是否成功转换状态
        """
        if record.return_status != ReturnStatus.PENDING:
            return False

        # 重置状态机到 pending 状态（因为是从 pending -> overdue）
        self._set_machine_state("pending")

        try:
            self.expire()
            record.return_status = ReturnStatus.OVERDUE
            self.update_record(record)
            return True
        except Exception:
            return False

    def check_overdue(self) -> List[BorrowRecord]:
        """
        检测所有 pending 记录是否超时，将超时的记录转为 overdue

        Returns:
            新发现的 overdue 记录列表
        """
        new_overdue: List[BorrowRecord] = []
        pending_records = list(self.get_pending_records())  # 复制列表避免迭代中修改问题

        now = datetime.now()
        for record in pending_records:
            if not record.borrow_time:
                continue

            try:
                borrow_time = datetime.fromisoformat(record.borrow_time)
                elapsed = now - borrow_time
                if elapsed.total_seconds() >= self.timeout_hours * 3600:
                    if self.trigger_expire(record):
                        new_overdue.append(record)
            except (ValueError, TypeError):
                continue

        return new_overdue

    def _start_timeout_timer(self):
        """启动超时检测定时器"""
        def timer_loop():
            while not self._stop_timer:
                self.check_overdue()
                time.sleep(self.check_interval_seconds)

        self._timer = threading.Thread(target=timer_loop, daemon=True)
        self._timer.start()

    def stop_timer(self):
        """停止定时器"""
        self._stop_timer = True
        if self._timer:
            self._timer.join(timeout=5)


def create_state_machine(
    get_pending_records: Callable[[], List[BorrowRecord]],
    update_record: Callable[[BorrowRecord], None],
    timeout_hours: int = 48,
    check_interval_seconds: int = 300,
) -> BorrowStateMachine:
    """
    工厂函数：创建借药状态机实例

    Args:
        get_pending_records: 获取所有 pending 状态记录的函数
        update_record: 更新记录的函数
        timeout_hours: 超时小时数
        check_interval_seconds: 超时检测间隔

    Returns:
        BorrowStateMachine 实例
    """
    return BorrowStateMachine(
        get_pending_records=get_pending_records,
        update_record=update_record,
        timeout_hours=timeout_hours,
        check_interval_seconds=check_interval_seconds,
    )