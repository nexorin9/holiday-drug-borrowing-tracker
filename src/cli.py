"""
CLI 客户端：借药管理命令行工具
支持发起借药、还药确认、查询记录、导出联单等操作
"""
import base64
import json
import sys
import urllib.request
import urllib.error
from typing import Optional

import click


# API 基础 URL（默认本地）
API_BASE_URL = "http://127.0.0.1:8000"


def call_api(endpoint: str, method: str = "GET", data: dict = None) -> dict:
    """调用 API 接口"""
    url = f"{API_BASE_URL}{endpoint}"

    try:
        if method == "GET":
            req = urllib.request.Request(url)
        else:
            req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"))
            req.add_header("Content-Type", "application/json")
            req.get_method = lambda: method

        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else "{}"
        try:
            error_detail = json.loads(error_body).get("detail", error_body)
        except Exception:
            error_detail = error_body
        click.echo(f"API 错误 [{e.code}]: {error_detail}", err=True)
        sys.exit(1)
    except urllib.error.URLError as e:
        click.echo(f"连接失败: {e.reason}", err=True)
        click.echo("提示: 请确保 API 服务已启动（python -m src.api 或 uvicorn）", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"请求异常: {e}", err=True)
        sys.exit(1)


@click.group()
@click.version_option(version="1.0.0")
@click.pass_context
def cli(ctx):
    """节假日借药追踪 CLI 客户端

    支持借药申请、还药确认、记录查询、联单导出等功能。
    默认连接本地 API（http://127.0.0.1:8000），可通过环境变量 API_BASE_URL 覆盖。
    """
    global API_BASE_URL
    env_url = "API_BASE_URL"
    if env_url in dir(__import__("os")):
        import os
        API_BASE_URL = os.environ.get("API_BASE_URL", API_BASE_URL)


@cli.command("borrow")
@click.option("--drug-code", required=True, help="药品编码")
@click.option("--quantity", required=True, type=int, help="借药数量（正整数）")
@click.option("--dept", required=True, help="借药科室")
@click.option("--borrower-no", required=True, help="借药人工号")
@click.option("--pharmacist-no", default=None, help="药师工号（节假日可为空）")
@click.option("--drug-name", default=None, help="药品名称（可选，自动从药品目录补全）")
@click.option("--expected-hours", default=24, type=int, help="预计归还小时数（默认24）")
@click.pass_context
def borrow(ctx, drug_code, quantity, dept, borrower_no, pharmacist_no, drug_name, expected_hours):
    """发起借药申请

    示例：
        python -m src.cli borrow --drug-code DRUG001 --quantity 2 --dept ICU --borrower-no N001
        python -m src.cli borrow --drug-code DRUG001 --quantity 2 --dept ICU --borrower-no N001 --pharmacist-no P001
    """
    # 校验
    if quantity <= 0:
        click.echo("错误: 借药数量必须为正整数", err=True)
        sys.exit(1)

    # 构造请求数据
    request_data = {
        "drug_code": drug_code,
        "drug_name": drug_name or drug_code,  # 如果未提供名称，用编码代替
        "quantity": quantity,
        "borrower_dept": dept,
        "borrower_no": borrower_no,
        "pharmacist_no": pharmacist_no,
        "expected_return_hours": expected_hours,
    }

    click.echo(f"正在提交借药申请...")
    click.echo(f"  药品编码: {drug_code}")
    click.echo(f"  数量: {quantity}")
    click.echo(f"  科室: {dept}")
    click.echo(f"  借药人: {borrower_no}")
    if pharmacist_no:
        click.echo(f"  药师: {pharmacist_no}")
    else:
        click.echo(f"  药师: <节假日模式，无需填写>")

    # 调用 API
    result = call_api("/borrow", method="POST", data=request_data)

    # 展示结果
    click.echo("\n" + "=" * 50)
    click.secho("借药申请成功", fg="green")
    click.echo("=" * 50)
    click.echo(f"借药 ID: {result.get('borrow_id')}")
    click.echo(f"药品: {result.get('drug_name')} ({result.get('drug_code')})")
    click.echo(f"数量: {result.get('quantity')}")
    click.echo(f"科室: {result.get('borrower_dept')}")
    click.echo(f"借药人: {result.get('borrower_no')}")
    click.echo(f"借药时间: {result.get('borrow_time')}")
    click.echo(f"预计归还: {result.get('expected_return_time')}")
    status = result.get("return_status", "pending")
    click.echo(f"状态: {status}")
    if result.get("needs_late_confirmation"):
        click.echo("备注: 节假日模式，需后续补确认")
    click.echo("=" * 50)

    # 返回 0 表示成功
    ctx.exit(0)


@cli.command("return")
@click.option("--borrow-id", required=True, help="借药记录ID")
@click.option("--signature", required=True, help="还药人签名（Base64 字符串）")
@click.pass_context
def return_drug(ctx, borrow_id, signature):
    """确认还药

    示例：
        python -m src.cli return --borrow-id <UUID> --signature <BASE64>
    """
    # 验证签名格式（简单 Base64 校验）
    try:
        base64.b64decode(signature)
    except Exception:
        click.echo("错误: 签名必须是有效的 Base64 字符串", err=True)
        sys.exit(1)

    request_data = {
        "borrow_id": borrow_id,
        "signature_borrower": signature,
    }

    click.echo(f"正在提交还药确认...")
    click.echo(f"  借药 ID: {borrow_id}")

    result = call_api("/return", method="POST", data=request_data)

    click.echo("\n" + "=" * 50)
    click.echo("还药确认成功")
    click.echo("=" * 50)
    click.echo(f"借药 ID: {result.get('borrow_id')}")
    click.echo(f"实际归还时间: {result.get('actual_return_time')}")
    click.echo(f"状态: {result.get('return_status')}")
    click.echo("=" * 50)

    ctx.exit(0)


@cli.command("list")
@click.option("--status", default=None, help="按状态过滤（pending/borrowed/returned/overdue）")
@click.option("--dept", default=None, help="按科室过滤")
@click.option("--start-date", default=None, help="开始日期（ISO 格式）")
@click.option("--end-date", default=None, help="结束日期（ISO 格式）")
@click.option("--drug-code", default=None, help="按药品编码过滤")
@click.option("--page", default=1, type=int, help="页码（默认1）")
@click.option("--page-size", default=20, type=int, help="每页数量（默认20）")
@click.pass_context
def list_records(ctx, status, dept, start_date, end_date, drug_code, page, page_size):
    """查询借药记录

    示例：
        python -m src.cli list --status pending
        python -m src.cli list --dept ICU --page 2
        python -m src.cli list --status overdue
    """
    params = []
    if status:
        params.append(f"status={status}")
    if dept:
        params.append(f"dept={dept}")
    if start_date:
        params.append(f"start_date={start_date}")
    if end_date:
        params.append(f"end_date={end_date}")
    if drug_code:
        params.append(f"drug_code={drug_code}")
    params.append(f"page={page}")
    params.append(f"page_size={page_size}")

    query_string = "&".join(params)
    result = call_api(f"/records?{query_string}")

    records = result.get("records", [])
    total = result.get("total", 0)

    click.echo(f"\n查询结果: 共 {total} 条记录（第 {page} 页，每页 {page_size} 条）\n")

    if not records:
        click.echo("（无记录）")
        ctx.exit(0)

    # 表格表头
    header = f"{'借药ID':<36} {'状态':<10} {'科室':<10} {'药品':<15} {'数量':<5} {'借药时间':<20}"
    click.echo(header)
    click.echo("-" * 110)

    for r in records:
        borrow_id = r.get("borrow_id", "")[:36]
        status_val = r.get("return_status", "")[:10]
        dept_val = r.get("borrower_dept", "")[:10]
        drug_name = r.get("drug_name", "")[:15]
        qty = r.get("quantity", "")
        borrow_time = r.get("borrow_time", "")[:20] if r.get("borrow_time") else ""
        click.echo(f"{borrow_id:<36} {status_val:<10} {dept_val:<10} {drug_name:<15} {qty:<5} {borrow_time:<20}")

    click.echo("-" * 110)

    ctx.exit(0)


@cli.command("export")
@click.option("--borrow-id", required=True, help="借药记录ID")
@click.option("--format", default="html", type=click.Choice(["html", "pdf"]), help="导出格式（html/pdf，默认html）")
@click.option("--output", default=None, help="输出文件路径（默认打开浏览器打印视图）")
@click.pass_context
def export_slip(ctx, borrow_id, format, output):
    """导出联单

    示例：
        python -m src.cli export --borrow-id <UUID> --format html
        python -m src.cli export --borrow-id <UUID> --format pdf --output slip.pdf
    """
    from urllib.parse import quote

    if format == "html":
        endpoint = f"/export/{borrow_id}?format=html"
        result = call_api(endpoint)
        # HTML 直接输出
        html_content = result.get("html", result.get("content", ""))
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(html_content)
            click.echo(f"HTML 联单已保存到: {output}")
        else:
            click.echo("HTML 联单内容:")
            click.echo(html_content)
    else:
        # PDF 导出
        endpoint = f"/export/{borrow_id}?format=pdf"
        click.echo(f"正在导出 PDF 联单...")

        # 直接下载 PDF 文件
        url = f"{API_BASE_URL}{endpoint}"
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=30) as response:
                content_type = response.headers.get("Content-Type", "")
                if "pdf" in content_type or "octet-stream" in content_type:
                    pdf_data = response.read()
                    if output:
                        with open(output, "wb") as f:
                            f.write(pdf_data)
                        click.echo(f"PDF 联单已保存到: {output}")
                    else:
                        click.echo("PDF 数据已获取（未指定输出文件）")
                        ctx.exit(0)
                else:
                    # API 返回了 HTML 或其他格式，降级处理
                    result = json.loads(response.read().decode("utf-8"))
                    html_content = result.get("html", result.get("content", ""))
                    click.echo("API 不支持 PDF，直接生成...")
                    if html_content:
                        import io
                        try:
                            from weasyprint import HTML
                            pdf_io = io.BytesIO()
                            HTML(string=html_content).write_pdf(pdf_io)
                            pdf_data = pdf_io.getvalue()
                            if output:
                                with open(output, "wb") as f:
                                    f.write(pdf_data)
                                click.echo(f"PDF 联单已保存到: {output}")
                            else:
                                click.echo("PDF 生成成功（未指定输出文件）")
                        except ImportError:
                            click.echo("错误: weasyprint 不可用，无法生成 PDF", err=True)
                            sys.exit(1)
        except urllib.error.HTTPError as e:
            click.echo(f"API 错误 [{e.code}]: 无法获取 PDF", err=True)
            sys.exit(1)
        except Exception as e:
            click.echo(f"导出失败: {e}", err=True)
            sys.exit(1)


@cli.command("overdue")
@click.option("--check", is_flag=True, help="手动触发超时检测")
@click.pass_context
def list_overdue(ctx, check):
    """查询或检测超时记录

    示例：
        python -m src.cli overdue                  # 查询现有超时记录
        python -m src.cli overdue --check          # 触发超时检测
    """
    if check:
        click.echo("正在触发超时检测...")
        result = call_api("/overdue/check", method="POST")
        click.echo(f"本次检测到 {result.get('new_overdue_count', 0)} 条新超时记录")
        for oid in result.get("new_overdue_ids", []):
            click.echo(f"  - {oid}")
    else:
        result = call_api("/overdue")
        records = result.get("overdue_records", [])

        click.echo(f"\n当前共有 {len(records)} 条超时记录:\n")

        if not records:
            click.echo("（无超时记录）")
            ctx.exit(0)

        header = f"{'借药ID':<36} {'科室':<10} {'药品':<15} {'超时时长(小时)':<15}"
        click.echo(header)
        click.echo("-" * 80)

        for r in records:
            borrow_id = r.get("borrow_id", "")[:36]
            dept = r.get("borrower_dept", "")[:10]
            drug = r.get("drug_name", "")[:15]
            hours = r.get("overdue_hours", 0)
            click.echo(f"{borrow_id:<36} {dept:<10} {drug:<15} {hours:<15.1f}")

        click.echo("-" * 80)

    ctx.exit(0)


if __name__ == "__main__":
    cli()