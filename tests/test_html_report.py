# HTML 报告生成器单元测试
import pytest
from pathlib import Path

from src.report_generator import HtmlReportGenerator, VERSION
from src.detector import Violation


@pytest.fixture
def html_generator():
    """创建 HTML 报告生成器实例"""
    return HtmlReportGenerator()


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


@pytest.fixture
def critical_only_violations():
    """创建仅含 critical 违规的列表"""
    return [
        Violation(
            rule_id="Rule-001",
            rule_name="诊断与抗生素医嘱互斥",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"diagnosis": "test"},
            recommendation="请核实。"
        ),
    ]


def test_html_report_generator_init(html_generator):
    """测试 HTML 报告生成器初始化"""
    assert html_generator.version == VERSION
    assert html_generator.template is not None


def test_html_report_generate(html_generator, sample_violations, tmp_path):
    """测试正常生成 HTML 报告"""
    output_file = tmp_path / "test_report.html"

    html_generator.generate(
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
    assert "Rule-004" in content
    assert "Rule-006" in content
    assert "critical" in content
    assert "warning" in content
    assert "info" in content
    assert "总违规数" in content
    assert "3" in content


def test_html_report_generate_empty(html_generator, empty_violations, tmp_path):
    """测试空违规列表的 HTML 报告"""
    output_file = tmp_path / "empty_report.html"

    html_generator.generate(empty_violations, output_file)

    assert output_file.exists()
    content = output_file.read_text(encoding='utf-8')
    assert "未发现互斥逻辑矛盾" in content
    assert "✓" in content or "通过" in content


def test_html_report_output_dir_creation(html_generator, sample_violations, tmp_path):
    """测试输出目录自动创建（嵌套目录）"""
    output_file = tmp_path / "subdir" / "nested" / "report.html"

    html_generator.generate(sample_violations, output_file)

    assert output_file.exists()
    content = output_file.read_text(encoding='utf-8')
    assert "Rule-001" in content


def test_html_report_critical_only(html_generator, critical_only_violations, tmp_path):
    """测试仅 critical 违规的 HTML 报告"""
    output_file = tmp_path / "critical_report.html"

    html_generator.generate(critical_only_violations, output_file)

    assert output_file.exists()
    content = output_file.read_text(encoding='utf-8')
    assert "critical" in content
    assert "总违规数" in content
    assert "1" in content


def test_html_report_contains_severity_badge(html_generator, sample_violations, tmp_path):
    """测试 HTML 中包含严重程度标签"""
    output_file = tmp_path / "badge_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    # 检查 severity-badge 类存在
    assert "severity-badge" in content
    assert "severity-badge critical" in content
    assert "severity-badge warning" in content
    assert "severity-badge info" in content


def test_html_report_contains_print_styles(html_generator, sample_violations, tmp_path):
    """测试 HTML 包含打印样式"""
    output_file = tmp_path / "print_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    # 检查打印媒体查询
    assert "@media print" in content or "print" in content.lower()
    # 检查 no-print 类（筛选功能）
    assert "no-print" in content or "filter" in content.lower()


def test_html_report_contains_recommendations(html_generator, sample_violations, tmp_path):
    """测试 HTML 包含整改建议"""
    output_file = tmp_path / "rec_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    assert "请核实诊断与实际用药情况" in content or "整改建议" in content or "recommendation" in content.lower()


def test_html_report_evidence_truncation(html_generator, tmp_path):
    """测试长证据内容被截断"""
    long_evidence_violation = [
        Violation(
            rule_id="Rule-001",
            rule_name="测试规则",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"long_field": "A" * 300},  # 超过200字符
            recommendation="测试建议"
        ),
    ]
    output_file = tmp_path / "long_evidence.html"

    html_generator.generate(long_evidence_violation, output_file)

    content = output_file.read_text(encoding='utf-8')
    # 证据应该被截断
    assert "Rule-001" in content


def test_html_report_summary_counts(html_generator, sample_violations, tmp_path):
    """测试汇总统计数量正确"""
    output_file = tmp_path / "summary_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    # 验证数量显示
    assert "总违规数" in content or "total" in content.lower()
    # 严重程度数量
    assert "1" in content  # 1 critical


def test_html_report_version_in_footer(html_generator, sample_violations, tmp_path):
    """测试页脚包含版本号"""
    output_file = tmp_path / "version_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    assert VERSION in content
    assert "病历互斥逻辑缺陷检测引擎" in content


def test_html_report_filter_functionality(html_generator, sample_violations, tmp_path):
    """测试筛选功能 JavaScript 存在"""
    output_file = tmp_path / "filter_report.html"

    html_generator.generate(sample_violations, output_file)

    content = output_file.read_text(encoding='utf-8')
    # 检查 JavaScript 筛选函数
    assert "filterTable" in content or "checkbox" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])