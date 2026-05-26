"""
数据库模块：SQLite 建表、初始化、CRUD 操作
"""
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from contextlib import contextmanager

DB_PATH = Path(__file__).parent.parent / "data" / "sample.db"


def get_connection() -> sqlite3.Connection:
    """获取数据库连接"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_cursor():
    """上下文管理器：自动提交/回滚"""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """创建表"""
    with get_cursor() as cursor:
        # 借药记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS borrow_records (
                borrow_id TEXT PRIMARY KEY,
                drug_code TEXT NOT NULL,
                drug_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                borrower_dept TEXT NOT NULL,
                borrower_no TEXT NOT NULL,
                pharmacist_no TEXT,
                borrow_time TEXT NOT NULL,
                expected_return_time TEXT,
                actual_return_time TEXT,
                return_status TEXT DEFAULT 'pending',
                signature_borrower TEXT,
                signature_pharmacist TEXT,
                needs_late_confirmation INTEGER DEFAULT 0
            )
        """)
        # 药品目录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS drugs (
                drug_code TEXT PRIMARY KEY,
                drug_name TEXT NOT NULL,
                spec TEXT,
                unit TEXT
            )
        """)
        # 创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_borrow_status ON borrow_records(return_status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_borrow_dept ON borrow_records(borrower_dept)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_borrow_time ON borrow_records(borrow_time)")


def insert_borrow_record(record_data: Dict[str, Any]) -> bool:
    """插入借药记录"""
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO borrow_records (
                borrow_id, drug_code, drug_name, quantity, borrower_dept, borrower_no,
                pharmacist_no, borrow_time, expected_return_time, actual_return_time,
                return_status, signature_borrower, signature_pharmacist, needs_late_confirmation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record_data["borrow_id"],
            record_data["drug_code"],
            record_data["drug_name"],
            record_data["quantity"],
            record_data["borrower_dept"],
            record_data["borrower_no"],
            record_data.get("pharmacist_no"),
            record_data["borrow_time"],
            record_data.get("expected_return_time"),
            record_data.get("actual_return_time"),
            record_data.get("return_status", "pending"),
            record_data.get("signature_borrower"),
            record_data.get("signature_pharmacist"),
            1 if record_data.get("needs_late_confirmation") else 0,
        ))
    return True


def update_borrow_return(borrow_id: str, actual_return_time: str, return_status: str,
                         signature_borrower: Optional[str] = None,
                         signature_pharmacist: Optional[str] = None) -> bool:
    """更新还药信息"""
    with get_cursor() as cursor:
        updates = ["actual_return_time = ?", "return_status = ?"]
        params = [actual_return_time, return_status]
        if signature_borrower:
            updates.append("signature_borrower = ?")
            params.append(signature_borrower)
        if signature_pharmacist:
            updates.append("signature_pharmacist = ?")
            params.append(signature_pharmacist)
        params.append(borrow_id)
        cursor.execute(f"UPDATE borrow_records SET {', '.join(updates)} WHERE borrow_id = ?", params)
    return True


def query_borrow_records(
    status: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    dept: Optional[str] = None,
    drug_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 20
) -> tuple[List[Dict[str, Any]], int]:
    """查询借药记录（支持多条件过滤和分页）"""
    with get_cursor() as cursor:
        conditions = []
        params = []
        if status:
            conditions.append("return_status = ?")
            params.append(status)
        if start_date:
            conditions.append("borrow_time >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("borrow_time <= ?")
            params.append(end_date)
        if dept:
            conditions.append("borrower_dept = ?")
            params.append(dept)
        if drug_code:
            conditions.append("drug_code = ?")
            params.append(drug_code)

        where_clause = " AND ".join(conditions) if conditions else "1=1"

        # 总数
        cursor.execute(f"SELECT COUNT(*) FROM borrow_records WHERE {where_clause}", params)
        total = cursor.fetchone()[0]

        # 分页查询
        offset = (page - 1) * page_size
        cursor.execute(f"""
            SELECT * FROM borrow_records
            WHERE {where_clause}
            ORDER BY borrow_time DESC
            LIMIT ? OFFSET ?
        """, (*params, page_size, offset))
        rows = [dict(row) for row in cursor.fetchall()]
        return rows, total


def get_drug_info(drug_code: str) -> Optional[Dict[str, Any]]:
    """查询药品信息"""
    with get_cursor() as cursor:
        cursor.execute("SELECT * FROM drugs WHERE drug_code = ?", (drug_code,))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_borrow_by_id(borrow_id: str) -> Optional[Dict[str, Any]]:
    """通过 borrow_id 查询单条记录"""
    with get_cursor() as cursor:
        cursor.execute("SELECT * FROM borrow_records WHERE borrow_id = ?", (borrow_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def update_signature(borrow_id: str, signature_type: str, signature_data: str) -> bool:
    """更新签名字段"""
    field_map = {
        "borrower": "signature_borrower",
        "pharmacist": "signature_pharmacist"
    }
    if signature_type not in field_map:
        raise ValueError(f"Invalid signature type: {signature_type}")
    with get_cursor() as cursor:
        cursor.execute(
            f"UPDATE borrow_records SET {field_map[signature_type]} = ? WHERE borrow_id = ?",
            (signature_data, borrow_id)
        )
    return True


def insert_drug(drug_data: Dict[str, Any]) -> bool:
    """插入药品记录"""
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT OR IGNORE INTO drugs (drug_code, drug_name, spec, unit)
            VALUES (?, ?, ?, ?)
        """, (
            drug_data["drug_code"],
            drug_data["drug_name"],
            drug_data.get("spec", ""),
            drug_data.get("unit", "")
        ))
    return True