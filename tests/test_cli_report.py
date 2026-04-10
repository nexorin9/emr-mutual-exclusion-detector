# CLI 报告生成器测试
import pytest
from io import StringIO
from src.report_generator import CliReportGenerator, HtmlReportGenerator, VERSION
from src.detector import Violation


@pytest.fixture
def cli_generator():
    """创建 CLI 报告生成器实例"""
    return CliReportGenerator()


@pytest.fixture
def sample_violations():
    """创建示例违规记录"""
    return [
        Violation(
            rule_id="Rule-001",
            rule_name="诊断与抗生素医嘱互斥",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"diagnosis.0.name": ["肺炎 未使用抗生素"], "orders.$[type=antibiotic].drug_name": ["头孢呋辛"]},
            recommendation="请核实诊断与实际用药情况，如诊断书写有误请更正。"
        ),
        Violation(
            rule_id="Rule-004",
            rule_name="手术记录与计费互斥",
            severity="warning",
            patient_id="P001",
            visit_id="V001",
            evidence={"surgery_records": [{"surgery_name": "阑尾切除术"}], "billing": []},
            recommendation="请核查手术记录与计费是否一致。"
        ),
        Violation(
            rule_id="Rule-006",
            rule_name="病历书写时间矛盾",
            severity="info",
            patient_id="P002",
            visit_id="V002",
            evidence={"nursing_records.0.record_time": ["2024-01-15T08:00:00"], "admission_time": ["2024-01-20T10:00:00"]},
            recommendation="请检查病历书写时间是否早于入院时间。"
        ),
    ]


@pytest.fixture
def empty_violations():
    """创建空违规列表"""
    return []


def test_cli_report_print_banner(cli_generator, capsys):
    """测试打印横幅"""
    cli_generator.print_banner()
    captured = capsys.readouterr()
    assert "病历互斥逻辑缺陷检测引擎" in captured.out
    assert VERSION in captured.out


def test_cli_report_print_summary_with_violations(cli_generator, sample_violations, capsys):
    """测试有违规时的摘要打印"""
    cli_generator.print_summary(sample_violations)
    captured = capsys.readouterr()
    assert "总违规数：3" in captured.out
    assert "涉及患者数：2" in captured.out
    assert "critical" in captured.out.lower() or "严重" in captured.out


def test_cli_report_print_summary_empty(cli_generator, empty_violations, capsys):
    """测试无违规时的摘要打印"""
    cli_generator.print_summary(empty_violations)
    captured = capsys.readouterr()
    assert "未发现" in captured.out or "✓" in captured.out


def test_cli_report_print_violations_table(cli_generator, sample_violations, capsys):
    """测试违规详情表格打印"""
    cli_generator.print_violations_table(sample_violations, max_rows=10)
    captured = capsys.readouterr()
    assert "Rule-001" in captured.out
    assert "Rule-004" in captured.out
    assert "Rule-006" in captured.out


def test_cli_report_print_violations_table_truncation(cli_generator, sample_violations, capsys):
    """测试违规表格截断功能"""
    cli_generator.print_violations_table(sample_violations, max_rows=2)
    captured = capsys.readouterr()
    assert "还有" in captured.out or "条违规未显示" in captured.out


def test_cli_report_print_by_patient(cli_generator, sample_violations, capsys):
    """测试按患者分组显示"""
    cli_generator.print_by_patient(sample_violations)
    captured = capsys.readouterr()
    assert "P001" in captured.out
    assert "P002" in captured.out


def test_cli_report_print_recommendations(cli_generator, sample_violations, capsys):
    """测试整改建议打印"""
    cli_generator.print_recommendations(sample_violations)
    captured = capsys.readouterr()
    assert "Rule-001" in captured.out
    assert "整改建议" in captured.out


def test_cli_report_to_dict(cli_generator, sample_violations):
    """测试导出字典功能"""
    result = cli_generator.to_dict(sample_violations)
    assert isinstance(result, list)
    assert len(result) == 3
    assert result[0]["rule_id"] == "Rule-001"
    assert result[0]["patient_id"] == "P001"
    assert result[0]["severity"] == "critical"


def test_cli_report_to_dict_field_mapping(cli_generator, sample_violations):
    """测试 to_dict 导出字段与 Violation 数据类字段一一对应"""
    result = cli_generator.to_dict(sample_violations)

    # Violation 数据类字段：rule_id, rule_name, severity, patient_id, visit_id, evidence, recommendation
    expected_fields = {"rule_id", "rule_name", "severity", "patient_id", "visit_id", "evidence", "recommendation"}

    for i, violation_dict in enumerate(result):
        # 验证每条记录都包含所有必需字段
        assert set(violation_dict.keys()) == expected_fields, f"第{i+1}条记录的字段不匹配"

        # 验证字段类型
        assert isinstance(violation_dict["rule_id"], str)
        assert isinstance(violation_dict["rule_name"], str)
        assert isinstance(violation_dict["severity"], str)
        assert isinstance(violation_dict["patient_id"], str)
        assert isinstance(violation_dict["visit_id"], str)
        assert isinstance(violation_dict["evidence"], dict)
        assert isinstance(violation_dict["recommendation"], str)

        # 验证 severity 值为有效值
        assert violation_dict["severity"] in ("critical", "warning", "info")

        # 验证 recommendations 字段可以为空字符串
        assert isinstance(violation_dict["recommendation"], str)


def test_cli_report_print_summary_mixed_severity(cli_generator, sample_violations, capsys):
    """测试 print_summary 多种严重程度混合显示"""
    cli_generator.print_summary(sample_violations)
    captured = capsys.readouterr()

    # 验证包含 critical 数量
    assert "critical" in captured.out.lower() or "严重" in captured.out
    # 验证包含 warning 数量
    assert "warning" in captured.out.lower() or "警告" in captured.out
    # 验证包含 info 数量
    assert "info" in captured.out.lower() or "提示" in captured.out
    # 验证总违规数
    assert "3" in captured.out


def test_cli_report_print_summary_critical_only(cli_generator, capsys):
    """测试 print_summary 仅 critical 违规"""
    critical_violations = [
        Violation(
            rule_id="Rule-001",
            rule_name="测试规则",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"test": "value"},
            recommendation="测试建议"
        ),
    ]
    cli_generator.print_summary(critical_violations)
    captured = capsys.readouterr()

    # 验证红色边框或 critical 标识
    assert "critical" in captured.out.lower() or "严重" in captured.out


def test_cli_report_print_summary_warning_only(cli_generator, capsys):
    """测试 print_summary 仅 warning 违规"""
    warning_violations = [
        Violation(
            rule_id="Rule-002",
            rule_name="测试规则",
            severity="warning",
            patient_id="P002",
            visit_id="V002",
            evidence={"test": "value"},
            recommendation="测试建议"
        ),
    ]
    cli_generator.print_summary(warning_violations)
    captured = capsys.readouterr()

    # 验证黄色边框或 warning 标识
    assert "warning" in captured.out.lower() or "警告" in captured.out


def test_cli_report_print_summary_info_only(cli_generator, capsys):
    """测试 print_summary 仅 info 违规"""
    info_violations = [
        Violation(
            rule_id="Rule-003",
            rule_name="测试规则",
            severity="info",
            patient_id="P003",
            visit_id="V003",
            evidence={"test": "value"},
            recommendation="测试建议"
        ),
    ]
    cli_generator.print_summary(info_violations)
    captured = capsys.readouterr()

    # 验证蓝色边框或 info 标识
    assert "info" in captured.out.lower() or "提示" in captured.out


def test_cli_report_to_dict_empty(cli_generator, empty_violations):
    """测试空列表导出"""
    result = cli_generator.to_dict(empty_violations)
    assert isinstance(result, list)
    assert len(result) == 0


def test_html_report_generator_init():
    """测试 HTML 报告生成器初始化"""
    html_gen = HtmlReportGenerator()
    assert html_gen.version == VERSION
    assert html_gen.template is not None


def test_html_report_generate(tmp_path, sample_violations):
    """测试 HTML 报告生成"""
    html_gen = HtmlReportGenerator()
    output_file = tmp_path / "test_report.html"

    html_gen.generate(
        sample_violations,
        output_file,
        title="测试报告",
        department="测试科室"
    )

    assert output_file.exists()

    content = output_file.read_text(encoding='utf-8')
    assert "测试报告" in content
    assert "测试科室" in content
    assert "Rule-001" in content
    assert "critical" in content


def test_html_report_generate_empty(tmp_path, empty_violations):
    """测试空违规列表的 HTML 报告"""
    html_gen = HtmlReportGenerator()
    output_file = tmp_path / "empty_report.html"

    html_gen.generate(empty_violations, output_file)

    assert output_file.exists()
    content = output_file.read_text(encoding='utf-8')
    assert "未发现互斥逻辑矛盾" in content


def test_html_report_output_dir_creation(tmp_path, sample_violations):
    """测试输出目录自动创建"""
    html_gen = HtmlReportGenerator()
    output_file = tmp_path / "subdir" / "nested" / "report.html"

    html_gen.generate(sample_violations, output_file)

    assert output_file.exists()


def test_violation_to_dict():
    """测试 Violation 类的 to_dict 方法"""
    violation = Violation(
        rule_id="Rule-001",
        rule_name="测试规则",
        severity="critical",
        patient_id="P001",
        visit_id="V001",
        evidence={"test": "value"},
        recommendation="测试建议"
    )

    result = violation.to_dict()

    assert isinstance(result, dict)
    assert result["rule_id"] == "Rule-001"
    assert result["rule_name"] == "测试规则"
    assert result["severity"] == "critical"
    assert result["patient_id"] == "P001"
    assert result["visit_id"] == "V001"
    assert result["evidence"] == {"test": "value"}
    assert result["recommendation"] == "测试建议"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])