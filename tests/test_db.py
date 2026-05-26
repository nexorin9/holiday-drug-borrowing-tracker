"""
数据库单元测试：覆盖 SQLite CRUD 操作
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.db import (
    init_db, get_connection, insert_borrow_record, query_borrow_records,
    get_borrow_by_id, update_borrow_return, insert_drug, get_drug_info,
    update_signature
)
from datetime import datetime


@pytest.fixture
def fresh_db(tmp_path):
    """创建临时数据库用于测试"""
    import src.db as db_module
    original_path = db_module.DB_PATH
    db_module.DB_PATH = tmp_path / "test.db"
    init_db()
    yield
    db_module.DB_PATH = original_path


def test_insert_and_query_borrow_record(fresh_db):
    """测试插入和查询借药记录"""
    record_data = {
        'borrow_id': 'TEST001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 3,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'pharmacist_no': 'P001',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'pending',
        'needs_late_confirmation': False
    }
    result = insert_borrow_record(record_data)
    assert result is True

    records, total = query_borrow_records()
    assert total == 1
    assert records[0]['borrow_id'] == 'TEST001'
    assert records[0]['drug_code'] == 'DRUG001'


def test_query_by_status(fresh_db):
    """测试按状态过滤查询"""
    for i in range(3):
        insert_borrow_record({
            'borrow_id': f'TEST{i:03d}',
            'drug_code': 'DRUG001',
            'drug_name': '测试药品',
            'quantity': 1,
            'borrower_dept': '内科',
            'borrower_no': 'N001',
            'borrow_time': datetime.now().isoformat(),
            'return_status': 'pending' if i < 2 else 'returned',
            'needs_late_confirmation': False
        })

    pending_records, total = query_borrow_records(status='pending')
    assert total == 2
    assert all(r['return_status'] == 'pending' for r in pending_records)


def test_query_by_dept(fresh_db):
    """测试按科室过滤查询"""
    insert_borrow_record({
        'borrow_id': 'DEPT001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'pending',
        'needs_late_confirmation': False
    })
    insert_borrow_record({
        'borrow_id': 'DEPT002',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '外科',
        'borrower_no': 'N002',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'pending',
        'needs_late_confirmation': False
    })

    dept_records, total = query_borrow_records(dept='内科')
    assert total == 1
    assert dept_records[0]['borrow_id'] == 'DEPT001'


def test_query_by_date_range(fresh_db):
    """测试按日期范围过滤查询"""
    insert_borrow_record({
        'borrow_id': 'DATE001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': '2026-01-01T00:00:00',
        'return_status': 'pending',
        'needs_late_confirmation': False
    })
    insert_borrow_record({
        'borrow_id': 'DATE002',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': '2026-06-01T00:00:00',
        'return_status': 'pending',
        'needs_late_confirmation': False
    })

    records, total = query_borrow_records(start_date='2026-01-01', end_date='2026-05-01')
    assert total == 1
    assert records[0]['borrow_id'] == 'DATE001'


def test_get_borrow_by_id(fresh_db):
    """测试通过 borrow_id 查询单条记录"""
    record_data = {
        'borrow_id': 'GETBY001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 2,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'borrowed',
        'needs_late_confirmation': False
    }
    insert_borrow_record(record_data)

    record = get_borrow_by_id('GETBY001')
    assert record is not None
    assert record['borrow_id'] == 'GETBY001'
    assert record['quantity'] == 2

    not_found = get_borrow_by_id('NOTEXIST')
    assert not_found is None


def test_update_borrow_return(fresh_db):
    """测试更新还药信息"""
    insert_borrow_record({
        'borrow_id': 'UPDATE001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'borrowed',
        'needs_late_confirmation': False
    })

    return_time = datetime.now().isoformat()
    update_borrow_return('UPDATE001', return_time, 'returned', 'sig_borrower')

    record = get_borrow_by_id('UPDATE001')
    assert record['return_status'] == 'returned'
    assert record['actual_return_time'] == return_time
    assert record['signature_borrower'] == 'sig_borrower'


def test_update_signature(fresh_db):
    """测试更新签名字段"""
    insert_borrow_record({
        'borrow_id': 'SIG001',
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'quantity': 1,
        'borrower_dept': '内科',
        'borrower_no': 'N001',
        'borrow_time': datetime.now().isoformat(),
        'return_status': 'borrowed',
        'needs_late_confirmation': False
    })

    update_signature('SIG001', 'borrower', 'base64signature123')
    record = get_borrow_by_id('SIG001')
    assert record['signature_borrower'] == 'base64signature123'

    update_signature('SIG001', 'pharmacist', 'pharmacistsig456')
    record = get_borrow_by_id('SIG001')
    assert record['signature_pharmacist'] == 'pharmacistsig456'


def test_insert_drug(fresh_db):
    """测试插入药品记录"""
    drug_data = {
        'drug_code': 'DRUG001',
        'drug_name': '测试药品',
        'spec': '10mg',
        'unit': '盒'
    }
    result = insert_drug(drug_data)
    assert result is True

    drug = get_drug_info('DRUG001')
    assert drug is not None
    assert drug['drug_name'] == '测试药品'
    assert drug['spec'] == '10mg'


def test_pagination(fresh_db):
    """测试分页查询"""
    for i in range(15):
        insert_borrow_record({
            'borrow_id': f'PAGE{i:03d}',
            'drug_code': 'DRUG001',
            'drug_name': '测试药品',
            'quantity': 1,
            'borrower_dept': '内科',
            'borrower_no': 'N001',
            'borrow_time': datetime.now().isoformat(),
            'return_status': 'pending',
            'needs_late_confirmation': False
        })

    page1, total = query_borrow_records(page=1, page_size=10)
    assert len(page1) == 10
    assert total == 15

    page2, _ = query_borrow_records(page=2, page_size=10)
    assert len(page2) == 5