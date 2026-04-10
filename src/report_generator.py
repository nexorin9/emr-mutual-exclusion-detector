# 报告生成器
# 包含 CLI 彩色报告和 HTML 可打印整改清单生成器
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.progress import Progress
from jinja2 import Environment, FileSystemLoader, Template

from src.detector import Violation


VERSION = "1.0.0"


class CliReportGenerator:
    """CLI 彩色报告生成器

    使用 rich 库输出彩色报告，包括摘要统计、违规列表、建议整改说明。
    """

    def __init__(self):
        self.console = Console()

    def print_banner(self) -> None:
        """打印工具名称和版本信息"""
        banner_text = Text()
        banner_text.append("病历互斥逻辑缺陷检测引擎", style="bold cyan")
        banner_text.append(f"\n版本 {VERSION}", style="dim")
        banner_text.append("\nEMR Mutual Exclusion Detector", style="dim")
        self.console.print(Panel(banner_text, title="欢迎", border_style="cyan"))
        self.console.print()

    def print_summary(self, violations: List[Violation]) -> None:
        """打印汇总统计（Rich Panel）

        Args:
            violations: 违规记录列表
        """
        if not violations:
            # 无违规时显示成功信息
            success_text = Text()
            success_text.append("✓ 未发现互斥逻辑矛盾", style="bold green")
            success_text.append("\n\n所有病历均通过互斥规则检测", style="dim")
            self.console.print(Panel(success_text, title="检测结果", border_style="green"))
            return

        # 统计各严重程度数量
        critical_count = sum(1 for v in violations if v.severity == "critical")
        warning_count = sum(1 for v in violations if v.severity == "warning")
        info_count = sum(1 for v in violations if v.severity == "info")

        # 按患者统计
        patients_with_violations = set(v.patient_id for v in violations)

        # 按规则统计
        rule_counts: Dict[str, int] = {}
        rule_names: Dict[str, str] = {}
        for v in violations:
            if v.rule_id not in rule_counts:
                rule_counts[v.rule_id] = 0
                rule_names[v.rule_id] = v.rule_name
            rule_counts[v.rule_id] += 1

        # 构建汇总文本
        summary_text = Text()
        summary_text.append(f"总违规数：{len(violations)}", style="bold")
        summary_text.append(f"\n涉及患者数：{len(patients_with_violations)}", style="")
        summary_text.append("\n")
        summary_text.append("\n按严重程度：", style="bold yellow")
        summary_text.append(f"\n  ● 严重 (critical)：{critical_count}", style="bold red")
        summary_text.append(f"\n  ● 警告 (warning)：{warning_count}", style="bold yellow")
        summary_text.append(f"\n  ● 提示 (info)：{info_count}", style="bold blue")
        summary_text.append("\n")
        summary_text.append("\n按规则分布：", style="bold yellow")
        for rule_id, count in sorted(rule_counts.items()):
            rule_name = rule_names.get(rule_id, rule_id)
            summary_text.append(f"\n  {rule_id} ({rule_name})：{count} 条", style="")

        # 确定边框颜色
        if critical_count > 0:
            border_style = "red"
            title = "检测结果 - 发现严重问题"
        elif warning_count > 0:
            border_style = "yellow"
            title = "检测结果 - 发现警告"
        else:
            border_style = "blue"
            title = "检测结果"

        self.console.print(Panel(summary_text, title=title, border_style=border_style))

    def print_violations_table(
        self,
        violations: List[Violation],
        max_rows: int = 50
    ) -> None:
        """打印违规详情表格

        Args:
            violations: 违规记录列表
            max_rows: 最大显示行数
        """
        if not violations:
            return

        table = Table(title="违规详情列表", show_lines=True)

        # 添加表格列
        table.add_column("规则ID", style="cyan", no_wrap=True)
        table.add_column("规则名称", style="white")
        table.add_column("严重程度", style="white", no_wrap=True)
        table.add_column("患者ID", style="magenta")
        table.add_column("住院号", style="magenta")
        table.add_column("证据摘要", style="dim")

        # 按严重程度排序：critical > warning > info
        severity_order = {"critical": 0, "warning": 1, "info": 2}
        sorted_violations = sorted(
            violations,
            key=lambda v: severity_order.get(v.severity, 3)
        )

        # 截断显示
        display_violations = sorted_violations[:max_rows]

        for v in display_violations:
            # 严重程度颜色
            severity_style = {
                "critical": "bold red",
                "warning": "bold yellow",
                "info": "bold blue"
            }.get(v.severity, "")

            # 证据摘要（截取前30个字符）
            evidence_str = str(v.evidence) if v.evidence else ""
            if len(evidence_str) > 40:
                evidence_str = evidence_str[:40] + "..."

            table.add_row(
                v.rule_id,
                v.rule_name,
                f"[{severity_style}]{v.severity}[/{severity_style}]" if severity_style else v.severity,
                v.patient_id,
                v.visit_id,
                evidence_str
            )

        self.console.print(table)

        if len(sorted_violations) > max_rows:
            self.console.print(
                f"\n[dim]... 还有 {len(sorted_violations) - max_rows} 条违规未显示[/dim]"
            )

    def print_by_patient(
        self,
        violations: List[Violation],
        emr_data_map: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> None:
        """按患者分组显示违规

        Args:
            violations: 违规记录列表
            emr_data_map: 病历数据映射（可选，用于获取更多信息）
        """
        if not violations:
            return

        # 按患者分组
        by_patient: Dict[str, List[Violation]] = {}
        for v in violations:
            if v.patient_id not in by_patient:
                by_patient[v.patient_id] = []
            by_patient[v.patient_id].append(v)

        # 为每个患者创建一个分组面板
        for patient_id, patient_violations in sorted(by_patient.items()):
            severity_order = {"critical": 0, "warning": 1, "info": 2}
            sorted_v = sorted(
                patient_violations,
                key=lambda v: severity_order.get(v.severity, 3)
            )

            patient_text = Text()
            patient_text.append(f"患者ID: {patient_id}", style="bold magenta")
            if sorted_v[0].visit_id:
                patient_text.append(f"  住院号: {sorted_v[0].visit_id}", style="dim")
            patient_text.append(f"\n违规数: {len(sorted_v)}", style="")

            # 显示该患者的所有违规
            for v in sorted_v:
                severity_emoji = {
                    "critical": "●",
                    "warning": "●",
                    "info": "●"
                }.get(v.severity, "○")
                severity_color = {
                    "critical": "red",
                    "warning": "yellow",
                    "info": "blue"
                }.get(v.severity, "white")

                patient_text.append(
                    f"\n  {severity_emoji} [{v.rule_id}] {v.rule_name}",
                    style=severity_color
                )
                if v.evidence:
                    evidence_preview = str(v.evidence)[:60]
                    patient_text.append(f"\n      证据: {evidence_preview}...", style="dim")

            border_style = "red" if any(v.severity == "critical" for v in sorted_v) else \
                           "yellow" if any(v.severity == "warning" for v in sorted_v) else "blue"

            self.console.print(Panel(
                patient_text,
                title=f"患者 {patient_id}",
                border_style=border_style
            ))

    def print_recommendations(self, violations: List[Violation]) -> None:
        """打印每条规则的整改建议

        Args:
            violations: 违规记录列表
        """
        if not violations:
            return

        # 按规则分组去重建议
        recommendations: Dict[str, Dict[str, str]] = {}
        for v in violations:
            if v.rule_id not in recommendations:
                recommendations[v.rule_id] = {
                    "rule_name": v.rule_name,
                    "recommendation": v.recommendation or "请核查相关记录，确认信息准确性。"
                }

        rec_text = Text()
        rec_text.append("整改建议汇总\n", style="bold yellow")
        rec_text.append("=" * 50 + "\n", style="dim")

        for rule_id, info in sorted(recommendations.items()):
            rec_text.append(f"\n{rule_id} - {info['rule_name']}", style="bold cyan")
            rec_text.append(f"\n建议: {info['recommendation']}", style="white")
            rec_text.append("\n")

        self.console.print(Panel(rec_text, title="整改建议", border_style="yellow"))

    def to_dict(self, violations: List[Violation]) -> List[Dict[str, Any]]:
        """导出结构化字典（供 JSON 输出）

        Args:
            violations: 违规记录列表

        Returns:
            字典列表
        """
        return [v.to_dict() for v in violations]


class HtmlReportGenerator:
    """HTML 可打印整改清单生成器

    使用 Jinja2 模板生成科室可打印的 HTML 整改清单。
    """

    REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <style>
        @media print {
            .no-print { display: none !important; }
            .page-break { page-break-before: always; }
        }
        body {
            font-family: "Microsoft YaHei", "SimHei", Arial, sans-serif;
            font-size: 14px;
            line-height: 1.6;
            color: #333;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        .header {
            text-align: center;
            border-bottom: 2px solid #333;
            padding-bottom: 15px;
            margin-bottom: 20px;
        }
        .header h1 {
            margin: 0;
            color: #2c3e50;
        }
        .header .meta {
            color: #666;
            font-size: 12px;
            margin-top: 5px;
        }
        .summary {
            background: #f8f9fa;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 15px;
            margin-bottom: 20px;
        }
        .summary h2 {
            margin-top: 0;
            color: #2c3e50;
        }
        .summary-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
        }
        .summary-item {
            text-align: center;
            padding: 10px;
            background: white;
            border-radius: 5px;
            border: 1px solid #eee;
        }
        .summary-item .number {
            font-size: 24px;
            font-weight: bold;
        }
        .summary-item.critical .number { color: #e74c3c; }
        .summary-item.warning .number { color: #f39c12; }
        .summary-item.info .number { color: #3498db; }
        .severity-legend {
            display: flex;
            gap: 20px;
            margin-top: 10px;
            font-size: 12px;
        }
        .severity-legend span { display: flex; align-items: center; gap: 5px; }
        .severity-dot {
            width: 12px;
            height: 12px;
            border-radius: 50%;
        }
        .severity-dot.critical { background: #e74c3c; }
        .severity-dot.warning { background: #f39c12; }
        .severity-dot.info { background: #3498db; }
        .filters {
            background: #f8f9fa;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 15px;
            margin-bottom: 20px;
        }
        .filters h3 {
            margin-top: 0;
            font-size: 14px;
        }
        .filter-group {
            display: flex;
            gap: 15px;
        }
        .filter-group label {
            display: flex;
            align-items: center;
            gap: 5px;
            cursor: pointer;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
        }
        th, td {
            border: 1px solid #ddd;
            padding: 10px 8px;
            text-align: left;
        }
        th {
            background: #2c3e50;
            color: white;
            font-weight: bold;
        }
        tr:nth-child(even) { background: #f9f9f9; }
        tr:hover { background: #f5f5f5; }
        .severity-badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: bold;
        }
        .severity-badge.critical { background: #e74c3c; color: white; }
        .severity-badge.warning { background: #f39c12; color: white; }
        .severity-badge.info { background: #3498db; color: white; }
        .evidence {
            font-size: 12px;
            color: #666;
            max-width: 300px;
            word-break: break-all;
        }
        .recommendation {
            font-size: 12px;
            color: #555;
        }
        .footer {
            text-align: center;
            margin-top: 30px;
            padding-top: 15px;
            border-top: 1px solid #ddd;
            color: #666;
            font-size: 12px;
        }
        .empty-state {
            text-align: center;
            padding: 40px;
            color: #27ae60;
        }
        .empty-state h2 { color: #27ae60; }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ title }}</h1>
        <div class="meta">
            生成时间: {{ generate_time }} | 科室: {{ department }}
        </div>
    </div>

    {% if violations %}
    <div class="summary">
        <h2>汇总统计</h2>
        <div class="summary-grid">
            <div class="summary-item">
                <div class="number">{{ summary.total }}</div>
                <div>总违规数</div>
            </div>
            <div class="summary-item critical">
                <div class="number">{{ summary.critical }}</div>
                <div>严重</div>
            </div>
            <div class="summary-item warning">
                <div class="number">{{ summary.warning }}</div>
                <div>警告</div>
            </div>
            <div class="summary-item info">
                <div class="number">{{ summary.info }}</div>
                <div>提示</div>
            </div>
        </div>
        <div class="severity-legend">
            <span><span class="severity-dot critical"></span> 严重 (critical)</span>
            <span><span class="severity-dot warning"></span> 警告 (warning)</span>
            <span><span class="severity-dot info"></span> 提示 (info)</span>
        </div>
    </div>

    <div class="filters no-print">
        <h3>筛选违规类型</h3>
        <div class="filter-group">
            <label><input type="checkbox" checked onchange="filterTable('critical')"> 严重</label>
            <label><input type="checkbox" checked onchange="filterTable('warning')"> 警告</label>
            <label><input type="checkbox" checked onchange="filterTable('info')"> 提示</label>
            <button onclick="window.print()" style="margin-left: auto;">打印整改清单</button>
        </div>
    </div>

    <table id="violations-table">
        <thead>
            <tr>
                <th>规则ID</th>
                <th>规则名称</th>
                <th>严重程度</th>
                <th>患者ID</th>
                <th>住院号</th>
                <th>证据</th>
                <th>整改建议</th>
            </tr>
        </thead>
        <tbody>
            {% for v in violations %}
            <tr data-severity="{{ v.severity }}">
                <td>{{ v.rule_id }}</td>
                <td>{{ v.rule_name }}</td>
                <td><span class="severity-badge {{ v.severity }}">{{ v.severity }}</span></td>
                <td>{{ v.patient_id }}</td>
                <td>{{ v.visit_id }}</td>
                <td class="evidence">{{ v.evidence_str }}</td>
                <td class="recommendation">{{ v.recommendation }}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    {% else %}
    <div class="empty-state">
        <h2>✓ 未发现互斥逻辑矛盾</h2>
        <p>所有病历均通过互斥规则检测</p>
    </div>
    {% endif %}

    <div class="footer">
        <p>病历互斥逻辑缺陷检测引擎 v{{ version }}</p>
    </div>

    <script>
        function filterTable(severity) {
            var checkbox = event.target;
            var rows = document.querySelectorAll('#violations-table tbody tr[data-severity="' + severity + '"]');
            rows.forEach(function(row) {
                row.style.display = checkbox.checked ? '' : 'none';
            });
        }
    </script>
</body>
</html>
"""

    def __init__(self, template_dir: str = None):
        if template_dir is None:
            template_dir = Path(__file__).parent.parent / "templates"
        env = Environment(loader=FileSystemLoader(str(template_dir)))
        self.template = env.get_template("report_template.html")
        self.version = VERSION

    def generate(
        self,
        violations: List[Violation],
        output_path: Union[str, Path],
        title: str = "病历互斥逻辑缺陷整改清单",
        department: str = "医务科"
    ) -> None:
        """生成 HTML 报告

        Args:
            violations: 违规记录列表
            output_path: 输出文件路径
            title: 报告标题
            department: 科室名称
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 准备数据
        violations_data = []
        for v in violations:
            evidence_str = str(v.evidence) if v.evidence else ""
            violations_data.append({
                "rule_id": v.rule_id,
                "rule_name": v.rule_name,
                "severity": v.severity,
                "patient_id": v.patient_id,
                "visit_id": v.visit_id,
                "evidence_str": evidence_str[:200] + "..." if len(evidence_str) > 200 else evidence_str,
                "recommendation": v.recommendation or "请核查相关记录，确认信息准确性。"
            })

        # 汇总统计
        summary = {
            "total": len(violations),
            "critical": sum(1 for v in violations if v.severity == "critical"),
            "warning": sum(1 for v in violations if v.severity == "warning"),
            "info": sum(1 for v in violations if v.severity == "info")
        }

        # 渲染模板
        html_content = self.template.render(
            title=title,
            department=department,
            generate_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            violations=violations_data,
            summary=summary,
            version=self.version
        )

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)


def generate_report(
    violations: List[Violation],
    output_format: str = "cli",
    output_path: Optional[Union[str, Path]] = None,
    emr_data_map: Optional[Dict[str, Dict[str, Any]]] = None,
    console: Optional[Console] = None
) -> None:
    """生成报告的便捷函数

    Args:
        violations: 违规记录列表
        output_format: 输出格式 "cli", "html", 或 "all"
        output_path: HTML 输出路径（当 format 为 html 或 all 时需要）
        emr_data_map: 病历数据映射（用于按患者分组显示）
        console: Rich Console 实例
    """
    if output_format in ("cli", "all"):
        cli_gen = CliReportGenerator()
        if console:
            cli_gen.console = console
        cli_gen.print_summary(violations)
        cli_gen.print_violations_table(violations)
        cli_gen.print_recommendations(violations)

    if output_format in ("html", "all"):
        if not output_path:
            output_path = Path("./output/report.html")
        html_gen = HtmlReportGenerator()
        html_gen.generate(violations, output_path)