"""
CLI 集成测试：使用 Click 的 CliRunner 覆盖 CLI 子命令
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from click.testing import CliRunner

from src.cli import cli, borrow, return_drug, list_records, export_slip, list_overdue


@pytest.fixture
def runner():
    """创建 Click CliRunner"""
    return CliRunner()


@pytest.fixture
def mock_api_response():
    """模拟 API 响应"""
    def _mock_response(data, status_code=200):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps(data).encode("utf-8")
        mock_resp.code = status_code
        return mock_resp
    return _mock_response


class TestBorrowCommand:
    """测试 borrow 子命令"""

    def test_borrow_success(self, runner, mock_api_response):
        """测试正常借药"""
        mock_result = {
            "borrow_id": "test-uuid-123",
            "drug_code": "DRUG001",
            "drug_name": "阿莫西林",
            "quantity": 2,
            "borrower_dept": "ICU",
            "borrower_no": "N001",
            "borrow_time": "2026-05-26T10:00:00",
            "expected_return_time": "2026-05-27T10:00:00",
            "return_status": "pending",
            "needs_late_confirmation": False,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(borrow, [
                "--drug-code", "DRUG001",
                "--quantity", "2",
                "--dept", "ICU",
                "--borrower-no", "N001",
            ])

            assert result.exit_code == 0
            assert "借药申请成功" in result.output
            assert "test-uuid-123" in result.output
            assert "阿莫西林" in result.output

    def test_borrow_holiday_mode(self, runner):
        """测试节假日药师为空的借药"""
        mock_result = {
            "borrow_id": "test-uuid-456",
            "drug_code": "DRUG002",
            "drug_name": "布洛芬",
            "quantity": 1,
            "borrower_dept": "心内科",
            "borrower_no": "N002",
            "borrow_time": "2026-05-26T10:00:00",
            "expected_return_time": "2026-05-27T10:00:00",
            "return_status": "pending",
            "needs_late_confirmation": True,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(borrow, [
                "--drug-code", "DRUG002",
                "--quantity", "1",
                "--dept", "心内科",
                "--borrower-no", "N002",
                # 不传 --pharmacist-no，模拟节假日模式
            ])

            assert result.exit_code == 0
            assert "借药申请成功" in result.output
            assert "节假日模式" in result.output

    def test_borrow_invalid_quantity(self, runner):
        """测试借药数量无效"""
        result = runner.invoke(borrow, [
            "--drug-code", "DRUG001",
            "--quantity", "0",
            "--dept", "ICU",
            "--borrower-no", "N001",
        ])

        assert result.exit_code == 1
        assert "错误" in result.output
        assert "正整数" in result.output

    def test_borrow_missing_required(self, runner):
        """测试缺少必填参数"""
        result = runner.invoke(borrow, [
            "--drug-code", "DRUG001",
            # 缺少 --quantity, --dept, --borrower-no
        ])

        assert result.exit_code != 0


class TestReturnCommand:
    """测试 return 子命令"""

    def test_return_success(self, runner):
        """测试成功还药"""
        mock_result = {
            "borrow_id": "test-uuid-123",
            "actual_return_time": "2026-05-26T12:00:00",
            "return_status": "returned",
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(return_drug, [
                "--borrow-id", "test-uuid-123",
                "--signature", "SGVsbG8gV29ybGQ=",  # Hello World in base64
            ])

            assert result.exit_code == 0
            assert "还药确认成功" in result.output
            assert "returned" in result.output

    def test_return_invalid_signature(self, runner):
        """测试无效签名格式"""
        result = runner.invoke(return_drug, [
            "--borrow-id", "test-uuid-123",
            "--signature", "not-valid-base64!!!",
        ])

        assert result.exit_code == 1
        assert "错误" in result.output
        assert "Base64" in result.output

    def test_return_missing_borrow_id(self, runner):
        """测试缺少借药ID"""
        result = runner.invoke(return_drug, [
            "--signature", "SGVsbG8gV29ybGQ=",
        ])

        assert result.exit_code != 0


class TestListCommand:
    """测试 list 子命令"""

    def test_list_all_records(self, runner):
        """测试查询所有记录"""
        mock_result = {
            "records": [
                {
                    "borrow_id": "uuid-1",
                    "return_status": "pending",
                    "borrower_dept": "ICU",
                    "drug_name": "阿莫西林",
                    "quantity": 2,
                    "borrow_time": "2026-05-26T10:00:00",
                },
                {
                    "borrow_id": "uuid-2",
                    "return_status": "borrowed",
                    "borrower_dept": "心内科",
                    "drug_name": "布洛芬",
                    "quantity": 1,
                    "borrow_time": "2026-05-25T10:00:00",
                },
            ],
            "total": 2,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_records, [])

            assert result.exit_code == 0
            assert "共 2 条记录" in result.output
            assert "uuid-1" in result.output
            assert "uuid-2" in result.output

    def test_list_filter_by_status(self, runner):
        """测试按状态过滤"""
        mock_result = {
            "records": [
                {
                    "borrow_id": "uuid-1",
                    "return_status": "overdue",
                    "borrower_dept": "ICU",
                    "drug_name": "阿莫西林",
                    "quantity": 2,
                    "borrow_time": "2026-05-20T10:00:00",
                },
            ],
            "total": 1,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_records, ["--status", "overdue"])

            assert result.exit_code == 0
            assert "overdue" in result.output

    def test_list_filter_by_dept(self, runner):
        """测试按科室过滤"""
        mock_result = {
            "records": [],
            "total": 0,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_records, ["--dept", "ICU"])

            assert result.exit_code == 0
            assert "（无记录）" in result.output

    def test_list_empty_result(self, runner):
        """测试无记录"""
        mock_result = {
            "records": [],
            "total": 0,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_records, [])

            assert result.exit_code == 0
            assert "（无记录）" in result.output

    def test_list_with_pagination(self, runner):
        """测试分页查询"""
        mock_result = {
            "records": [
                {
                    "borrow_id": "uuid-page2",
                    "return_status": "pending",
                    "borrower_dept": "ICU",
                    "drug_name": "阿莫西林",
                    "quantity": 1,
                    "borrow_time": "2026-05-26T10:00:00",
                },
            ],
            "total": 10,
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_records, ["--page", "2", "--page-size", "5"])

            assert result.exit_code == 0
            assert "第 2 页" in result.output


class TestExportCommand:
    """测试 export 子命令"""

    def test_export_html(self, runner):
        """测试导出 HTML 联单"""
        mock_result = {
            "html": "<html><body>联单内容</body></html>",
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(export_slip, [
                "--borrow-id", "test-uuid-123",
                "--format", "html",
            ])

            assert result.exit_code == 0

    def test_export_pdf(self, runner):
        """测试导出 PDF（TODO 提示）"""
        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = {}
            result = runner.invoke(export_slip, [
                "--borrow-id", "test-uuid-123",
                "--format", "pdf",
            ])

            # PDF 导出显示 TODO 提示
            assert "PDF" in result.output


class TestOverdueCommand:
    """测试 overdue 子命令"""

    def test_list_overdue_records(self, runner):
        """测试查询超时记录"""
        mock_result = {
            "overdue_records": [
                {
                    "borrow_id": "uuid-overdue-1",
                    "borrower_dept": "ICU",
                    "drug_name": "阿莫西林",
                    "overdue_hours": 72.5,
                },
            ],
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_overdue, [])

            assert result.exit_code == 0
            assert "1 条超时记录" in result.output
            assert "72.5" in result.output

    def test_trigger_overdue_check(self, runner):
        """测试手动触发超时检测"""
        mock_result = {
            "new_overdue_count": 2,
            "new_overdue_ids": ["uuid-1", "uuid-2"],
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_overdue, ["--check"])

            assert result.exit_code == 0
            assert "2 条新超时记录" in result.output
            assert "uuid-1" in result.output
            assert "uuid-2" in result.output

    def test_no_overdue_records(self, runner):
        """测试无超时记录"""
        mock_result = {
            "overdue_records": [],
        }

        with patch("src.cli.call_api") as mock_call:
            mock_call.return_value = mock_result
            result = runner.invoke(list_overdue, [])

            assert result.exit_code == 0
            assert "（无超时记录）" in result.output


class TestCliHelp:
    """测试 CLI 帮助信息"""

    def test_main_help(self, runner):
        """测试主命令帮助"""
        result = runner.invoke(cli, ["--help"])

        assert result.exit_code == 0
        assert "节假日借药追踪 CLI" in result.output
        assert "borrow" in result.output
        assert "return" in result.output
        assert "list" in result.output
        assert "export" in result.output
        assert "overdue" in result.output

    def test_borrow_help(self, runner):
        """测试 borrow 子命令帮助"""
        result = runner.invoke(borrow, ["--help"])

        assert result.exit_code == 0
        assert "--drug-code" in result.output
        assert "--quantity" in result.output
        assert "--dept" in result.output
        assert "--borrower-no" in result.output

    def test_return_help(self, runner):
        """测试 return 子命令帮助"""
        result = runner.invoke(return_drug, ["--help"])

        assert result.exit_code == 0
        assert "--borrow-id" in result.output
        assert "--signature" in result.output

    def test_list_help(self, runner):
        """测试 list 子命令帮助"""
        result = runner.invoke(list_records, ["--help"])

        assert result.exit_code == 0
        assert "--status" in result.output
        assert "--dept" in result.output
        assert "--page" in result.output