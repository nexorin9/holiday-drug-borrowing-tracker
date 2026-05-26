"""
联单打印模板渲染模块
使用 Jinja2 生成 HTML 联单，支持 PDF 导出和浏览器打印视图
"""
import os
from datetime import datetime
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape


# 获取模板目录
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "buymeacoffee.png")


def get_jinja_env() -> Environment:
    """获取 Jinja2 环境"""
    return Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html", "xml"]),
    )


def render_slip(borrow_record: dict) -> str:
    """
    渲染借药联单 HTML

    Args:
        borrow_record: 借药记录字典

    Returns:
        渲染后的 HTML 字符串
    """
    env = get_jinja_env()
    template = env.get_template("borrowing_slip.html")

    # 格式化时间
    borrow_time = borrow_record.get("borrow_time", "")
    expected_return = borrow_record.get("expected_return_time", "")
    actual_return = borrow_record.get("actual_return_time", "")
    signature_time = borrow_record.get("signature_time", "")

    # 状态显示
    status_display = {
        "pending": "待借药",
        "borrowed": "已借出",
        "returned": "已归还",
        "overdue": "已逾期",
    }
    status_text = status_display.get(borrow_record.get("return_status", ""), "未知")

    context = {
        "borrow_id": borrow_record.get("borrow_id", ""),
        "drug_code": borrow_record.get("drug_code", ""),
        "drug_name": borrow_record.get("drug_name", ""),
        "quantity": borrow_record.get("quantity", 0),
        "borrower_dept": borrow_record.get("borrower_dept", ""),
        "borrower_no": borrow_record.get("borrower_no", ""),
        "pharmacist_no": borrow_record.get("pharmacist_no", "") or "（节假日后补）",
        "borrow_time": borrow_time,
        "expected_return_time": expected_return,
        "actual_return_time": actual_return or "（待归还）",
        "return_status": status_text,
        "signature_borrower": _format_signature(borrow_record.get("signature_borrower")),
        "signature_pharmacist": _format_signature(borrow_record.get("signature_pharmacist")),
        "signature_time": signature_time or "（待签名）",
        "needs_late_confirmation": borrow_record.get("needs_late_confirmation", False),
        "print_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    return template.render(**context)


def _format_signature(sig: Optional[str]) -> str:
    """格式化签名为显示形式"""
    if not sig:
        return "（未签名）"
    if len(sig) > 20:
        return sig[:20] + "..."
    return sig


def html_to_pdf(html_content: str, output_path: str) -> bool:
    """
    将 HTML 内容转换为 PDF

    Args:
        html_content: HTML 字符串
        output_path: 输出 PDF 文件路径

    Returns:
        是否成功
    """
    try:
        from weasyprint import HTML
        HTML(string=html_content).write_pdf(output_path)
        return True
    except ImportError:
        # weasyprint 不可用，尝试使用其他方法
        return _html_to_pdf_fallback(html_content, output_path)
    except Exception:
        return False


def _html_to_pdf_fallback(html_content: str, output_path: str) -> bool:
    """
    HTML 转 PDF 的降级方案
    保存 HTML 文件供手动打印
    """
    try:
        pdf_html_path = output_path.replace(".pdf", "_print.html")
        with open(pdf_html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        # 返回 False 表示未能真正生成 PDF，但 HTML 已保存
        return False
    except Exception:
        return False