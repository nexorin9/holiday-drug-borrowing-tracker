"""
FastAPI 应用：借药管理 REST API
"""
import uuid
from datetime import datetime, timedelta
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from .db import (
    init_db,
    insert_borrow_record,
    update_borrow_return,
    query_borrow_records,
    get_borrow_by_id,
    update_signature,
    get_drug_info,
    get_cursor,
)
from .models import BorrowRecord, ReturnStatus
from .state_machine import BorrowStateMachine
from .print_template import render_slip


# Pydantic 请求模型
class BorrowRequest(BaseModel):
    drug_code: str = Field(..., description="药品编码")
    drug_name: str = Field(..., description="药品名称")
    quantity: int = Field(..., gt=0, description="借药数量")
    borrower_dept: str = Field(..., description="借药科室")
    borrower_no: str = Field(..., description="借药人工号")
    pharmacist_no: Optional[str] = Field(None, description="药师工号（节假日可为空）")
    expected_return_hours: int = Field(24, description="预计归还小时数")


class ReturnRequest(BaseModel):
    borrow_id: str = Field(..., description="借药记录ID")
    signature_borrower: str = Field(..., description="还药人签名（Base64）")


class SignatureRequest(BaseModel):
    signature_data: str = Field(..., description="签名的 Base64 数据")


# 全局状态机实例
_state_machine: Optional[BorrowStateMachine] = None


def get_state_machine() -> BorrowStateMachine:
    """获取或创建状态机实例"""
    global _state_machine
    if _state_machine is None:
        def get_pending_records():
            records, _ = query_borrow_records(status="pending")
            return [BorrowRecord.from_dict(r) for r in records]

        def update_record(record: BorrowRecord):
            data = record.to_dict()
            data["return_status"] = data["return_status"].value if isinstance(data["return_status"], ReturnStatus) else data["return_status"]
            # 使用 UPDATE 而不是 INSERT
            with get_cursor() as cursor:
                cursor.execute("""
                    UPDATE borrow_records SET
                        drug_code = ?, drug_name = ?, quantity = ?, borrower_dept = ?,
                        borrower_no = ?, pharmacist_no = ?, borrow_time = ?,
                        expected_return_time = ?, actual_return_time = ?,
                        return_status = ?, signature_borrower = ?, signature_pharmacist = ?,
                        needs_late_confirmation = ?
                    WHERE borrow_id = ?
                """, (
                    data["drug_code"], data["drug_name"], data["quantity"], data["borrower_dept"],
                    data["borrower_no"], data.get("pharmacist_no"), data.get("borrow_time"),
                    data.get("expected_return_time"), data.get("actual_return_time"),
                    data["return_status"], data.get("signature_borrower"), data.get("signature_pharmacist"),
                    1 if data.get("needs_late_confirmation") else 0,
                    data["borrow_id"],
                ))

        _state_machine = BorrowStateMachine(
            get_pending_records=get_pending_records,
            update_record=update_record,
            timeout_hours=48,
            check_interval_seconds=300,
        )
    return _state_machine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    init_db()
    yield


app = FastAPI(
    title="Holiday Drug Borrowing Tracker API",
    description="节假日借药追踪 API，支持借药/还药/查询/导出/签名验证",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    """健康检查"""
    return {"status": "ok"}


@app.get("/version")
def get_version():
    """获取版本号"""
    return {"version": "1.0.0"}


@app.post("/borrow")
def create_borrow(request: BorrowRequest):
    """
    借药申请 API

    创建借药记录，生成 borrow_id，自动状态 pending。
    节假日药师为空时允许通过但记录 needs_late_confirmation。
    """
    # 生成唯一 borrow_id
    borrow_id = str(uuid.uuid4())

    # 当前时间
    now = datetime.now()
    borrow_time = now.isoformat()
    expected_return_time = (now + timedelta(hours=request.expected_return_hours)).isoformat()

    # 判断是否节假日模式（pharmacist_no 为空）
    needs_late_confirmation = request.pharmacist_no is None or request.pharmacist_no.strip() == ""

    # 构造借药记录数据
    record_data = {
        "borrow_id": borrow_id,
        "drug_code": request.drug_code,
        "drug_name": request.drug_name,
        "quantity": request.quantity,
        "borrower_dept": request.borrower_dept,
        "borrower_no": request.borrower_no,
        "pharmacist_no": request.pharmacist_no,
        "borrow_time": borrow_time,
        "expected_return_time": expected_return_time,
        "return_status": "pending",
        "needs_late_confirmation": needs_late_confirmation,
    }

    # 插入数据库
    insert_borrow_record(record_data)

    # 获取状态机并触发状态转换
    sm = get_state_machine()
    record = BorrowRecord.from_dict(record_data)

    # 如果有 drug_code，先查药品信息补全
    drug = get_drug_info(request.drug_code)
    if drug:
        record.drug_name = drug.get("drug_name", request.drug_name)

    # 触发借药状态转换（pending -> borrowed）
    if not needs_late_confirmation:
        sm.trigger_borrow(record)
        # 更新数据库中的状态（trigger_borrow 已经更新了数据库）

    # 返回联单数据
    return {
        "borrow_id": borrow_id,
        "drug_code": request.drug_code,
        "drug_name": record.drug_name,
        "quantity": request.quantity,
        "borrower_dept": request.borrower_dept,
        "borrower_no": request.borrower_no,
        "pharmacist_no": request.pharmacist_no,
        "borrow_time": borrow_time,
        "expected_return_time": expected_return_time,
        "return_status": record.return_status.value if isinstance(record.return_status, ReturnStatus) else record.return_status,
        "needs_late_confirmation": needs_late_confirmation,
    }


@app.post("/return")
def return_drug(request: ReturnRequest):
    """
    还药确认 API

    输入 borrow_id，验证签名（Base64），更新 actual_return_time，状态→returned
    """
    # 查询借药记录
    record_data = get_borrow_by_id(request.borrow_id)
    if not record_data:
        raise HTTPException(status_code=404, detail=f"借药记录 {request.borrow_id} 不存在")

    # 验证签名字段（Base64 格式简单校验）
    import base64
    try:
        if request.signature_borrower:
            base64.b64decode(request.signature_borrower)
    except Exception:
        raise HTTPException(status_code=400, detail="签名 Base64 格式无效")

    # 检查状态
    if record_data.get("return_status") not in ("borrowed",):
        raise HTTPException(status_code=400, detail=f"当前状态为 {record_data.get('return_status')}，无法还药")

    # 更新还药信息
    actual_return_time = datetime.now().isoformat()
    update_borrow_return(
        borrow_id=request.borrow_id,
        actual_return_time=actual_return_time,
        return_status="returned",
        signature_borrower=request.signature_borrower,
        signature_pharmacist=record_data.get("pharmacist_no"),  # 若药师为空则记录原值
    )

    # 获取更新后的记录
    updated = get_borrow_by_id(request.borrow_id)
    return updated


@app.get("/records")
def list_records(
    status: Optional[str] = Query(None, description="按状态过滤"),
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    dept: Optional[str] = Query(None, description="科室"),
    drug_code: Optional[str] = Query(None, description="药品编码"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """
    查询 API

    支持按 return_status、时间范围、borrower_dept、drug_code 过滤
    """
    records, total = query_borrow_records(
        status=status,
        start_date=start_date,
        end_date=end_date,
        dept=dept,
        drug_code=drug_code,
        page=page,
        page_size=page_size,
    )

    # 计算超时时长（针对 overdue 状态）
    now = datetime.now()
    for record in records:
        if record.get("return_status") == "overdue" and record.get("borrow_time"):
            try:
                borrow_time = datetime.fromisoformat(record["borrow_time"])
                overdue_hours = (now - borrow_time).total_seconds() / 3600
                record["overdue_hours"] = round(overdue_hours, 1)
            except (ValueError, TypeError):
                record["overdue_hours"] = None

    return {
        "records": records,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/overdue")
def list_overdue():
    """
    超时预警 API

    返回所有 overdue 状态记录
    """
    records, _ = query_borrow_records(status="overdue")
    now = datetime.now()

    for record in records:
        if record.get("borrow_time"):
            try:
                borrow_time = datetime.fromisoformat(record["borrow_time"])
                overdue_hours = (now - borrow_time).total_seconds() / 3600
                record["overdue_hours"] = round(overdue_hours, 1)
            except (ValueError, TypeError):
                record["overdue_hours"] = None

    return {"overdue_records": records}


@app.post("/overdue/check")
def check_overdue():
    """
    手动触发超时检测

    重新扫描 pending → overdue 转换
    """
    sm = get_state_machine()
    new_overdue = sm.check_overdue()
    return {
        "new_overdue_count": len(new_overdue),
        "new_overdue_ids": [r.borrow_id for r in new_overdue],
    }


@app.post("/signature/{borrow_id}")
def upload_signature(borrow_id: str, request: SignatureRequest):
    """
    上传签名 API

    上传 base64 签名字段到指定借药记录
    """
    # 验证 borrow_id 存在
    record = get_borrow_by_id(borrow_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"借药记录 {borrow_id} 不存在")

    # 验证签名字段格式
    import base64
    try:
        base64.b64decode(request.signature_data)
    except Exception:
        raise HTTPException(status_code=400, detail="签名 Base64 格式无效")

    # 判断是护士签名还是药师签名（优先更新空的）
    if not record.get("signature_borrower"):
        update_signature(borrow_id, "borrower", request.signature_data)
    elif not record.get("signature_pharmacist"):
        update_signature(borrow_id, "pharmacist", request.signature_data)
    else:
        raise HTTPException(status_code=400, detail="签名已完整，无需再更新")

    updated = get_borrow_by_id(borrow_id)
    return updated


@app.get("/signature/{borrow_id}")
def get_signature_status(borrow_id: str):
    """
    查询签名状态 API

    返回签名状态和签名时间
    """
    record = get_borrow_by_id(borrow_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"借药记录 {borrow_id} 不存在")

    return {
        "borrow_id": borrow_id,
        "signature_borrower": record.get("signature_borrower"),
        "signature_pharmacist": record.get("signature_pharmacist"),
        "signature_complete": bool(record.get("signature_borrower") and record.get("signature_pharmacist")),
    }


@app.get("/export/{borrow_id}")
def export_slip(
    borrow_id: str,
    format: str = Query("html", description="导出格式（html/pdf）"),
):
    """
    联单导出 API

    返回联单 HTML 或触发 PDF 下载
    """
    # 查询借药记录
    record = get_borrow_by_id(borrow_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"借药记录 {borrow_id} 不存在")

    if format == "html":
        # 返回 HTML 联单
        html_content = render_slip(record)
        return HTMLResponse(content=html_content, media_type="text/html")
    elif format == "pdf":
        # 返回 PDF 文件
        html_content = render_slip(record)
        try:
            import io
            from weasyprint import HTML
            pdf_io = io.BytesIO()
            HTML(string=html_content).write_pdf(pdf_io)
            pdf_data = pdf_io.getvalue()

            from fastapi.responses import Response
            return Response(
                content=pdf_data,
                media_type="application/pdf",
                headers={
                    "Content-Disposition": f'attachment; filename="borrow_{borrow_id}.pdf"'
                }
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF 生成失败: {e}")
    else:
        raise HTTPException(status_code=400, detail=f"不支持的格式: {format}，仅支持 html/pdf")


# ---------------------------------------------------------------
# 以下为尚未完全实现的 API（占位，后续任务扩展）
# ---------------------------------------------------------------

@app.get("/reminders")
def list_reminders():
    """待跟进逾期列表 API（定时检查逾期记录）"""
    sm = get_state_machine()
    overdue_records = sm.check_overdue()

    # 补充超时时长
    now = datetime.now()
    result = []
    for record in overdue_records:
        r = record.to_dict()
        if r.get("borrow_time"):
            try:
                borrow_time = datetime.fromisoformat(r["borrow_time"])
                overdue_hours = (now - borrow_time).total_seconds() / 3600
                r["overdue_hours"] = round(overdue_hours, 1)
            except (ValueError, TypeError):
                r["overdue_hours"] = None
        result.append(r)

    return {"reminders": result}


@app.get("/stats")
def get_stats():
    """
    统计 dashboard API

    返回借药统计：各状态数量、超时率、平均借药时长、科室分布
    """
    with get_cursor() as cursor:
        # 各状态数量
        cursor.execute("""
            SELECT return_status, COUNT(*) as count
            FROM borrow_records
            GROUP BY return_status
        """)
        status_counts = {row[0]: row[1] for row in cursor.fetchall()}

        # 总数
        result = cursor.execute("SELECT COUNT(*) FROM borrow_records").fetchone()
        total = result[0] if result else 0
        overdue_count = status_counts.get("overdue", 0)
        overdue_rate = (overdue_count / total * 100) if total > 0 else 0

        # 平均借药时长（对于已归还的记录）
        result = cursor.execute("""
            SELECT AVG(
                julianday(actual_return_time) - julianday(borrow_time)
            ) * 24 as avg_hours
            FROM borrow_records
            WHERE actual_return_time IS NOT NULL
            AND actual_return_time != ''
        """).fetchone()
        avg_borrow_hours = round(result[0], 1) if result and result[0] else 0

        # 科室分布
        cursor.execute("""
            SELECT borrower_dept, COUNT(*) as count
            FROM borrow_records
            GROUP BY borrower_dept
            ORDER BY count DESC
        """)
        dept_distribution = [{"dept": row[0], "count": row[1]} for row in cursor.fetchall()]

        # 药品分布
        cursor.execute("""
            SELECT drug_code, drug_name, COUNT(*) as count
            FROM borrow_records
            GROUP BY drug_code, drug_name
            ORDER BY count DESC
            LIMIT 10
        """)
        drug_distribution = [
            {"drug_code": row[0], "drug_name": row[1], "count": row[2]}
            for row in cursor.fetchall()
        ]

    return {
        "status_counts": status_counts,
        "total": total,
        "overdue_count": overdue_count,
        "overdue_rate": round(overdue_rate, 2),
        "avg_borrow_hours": avg_borrow_hours,
        "dept_distribution": dept_distribution,
        "drug_distribution": drug_distribution,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)