# CLI 入口
import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from src.data_adapter import EmrDataAdapter, DataValidationError
from src.detector import MutualExclusionDetector
from src.report_generator import (
    CliReportGenerator,
    HtmlReportGenerator,
    VERSION,
    generate_report
)


def get_version() -> str:
    """返回版本号"""
    return VERSION


def detect_command(args) -> int:
    """执行病历互斥规则检测

    Args:
        args: 解析后的命令行参数

    Returns:
        退出码：0 成功，1 失败
    """
    # 确定规则文件路径
    if args.rules:
        rules_path = Path(args.rules)
    else:
        # 默认规则文件路径：相对于项目根目录
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"

    # 确定输出目录
    output_dir = Path(args.output) if args.output else Path("./output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 初始化组件
    data_adapter = EmrDataAdapter()
    detector = MutualExclusionDetector()
    cli_report = CliReportGenerator()

    # 加载规则
    try:
        detector.load_rules(rules_path)
    except FileNotFoundError as e:
        print(f"错误: 规则文件不存在 - {e}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as e:
        print(f"错误: 规则文件 JSON 格式错误 - {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"错误: 规则文件格式错误 - {e}", file=sys.stderr)
        return 1

    # 加载病历数据
    emr_path = Path(args.emr)
    try:
        if emr_path.is_file():
            emr_data_list = [data_adapter.load_file(emr_path)]
        elif emr_path.is_dir():
            emr_data_list = data_adapter.load_directory(emr_path)
        else:
            print(f"错误: 病历路径不存在 - {emr_path}", file=sys.stderr)
            return 1
    except DataValidationError as e:
        print(f"错误: 病历数据校验失败 - {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"错误: 加载病历数据失败 - {e}", file=sys.stderr)
        return 1

    # 执行检测
    violations = detector.detect_batch(emr_data_list)

    # 按严重程度筛选
    if args.severity_filter:
        severity_filters = set(args.severity_filter)
        violations = [v for v in violations if v.severity in severity_filters]

    # 输出报告
    output_format = args.format if hasattr(args, 'format') else 'all'

    if output_format in ('cli', 'all'):
        cli_report.print_banner()

        if args.summary_only:
            cli_report.print_summary(violations)
        else:
            cli_report.print_summary(violations)
            cli_report.print_violations_table(violations)
            cli_report.print_recommendations(violations)

    if output_format in ('html', 'all'):
        html_output_path = output_dir / "report.html"
        html_gen = HtmlReportGenerator()
        try:
            html_gen.generate(
                violations,
                html_output_path,
                title="病历互斥逻辑缺陷整改清单",
                department="医务科"
            )
            if output_format == 'all':
                print(f"\n[HTML 报告已生成: {html_output_path}]")
        except Exception as e:
            print(f"警告: 生成 HTML 报告失败 - {e}", file=sys.stderr)

    # 如果是 all 格式且非 summary-only，生成汇总 JSON
    if output_format == 'all' and not args.summary_only:
        summary = detector.get_summary(violations)
        summary_path = output_dir / "summary.json"
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"[汇总 JSON 已生成: {summary_path}]")

    return 0


def main():
    """CLI 主入口"""
    parser = argparse.ArgumentParser(
        prog="emr-mutual-exclusion-detector",
        description="病历互斥逻辑缺陷检测引擎",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.cli detect --emr data/emr_violation_diagnosis_001.json
  python -m src.cli detect --emr data/ --format all --output ./report
  python -m src.cli detect --emr data/ --severity-filter critical --summary-only
        """
    )

    # 全局参数
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {get_version()}"
    )

    # 子命令：detect
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    detect_parser = subparsers.add_parser(
        "detect",
        help="检测病历中的互斥逻辑缺陷",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # detect 子命令参数
    detect_parser.add_argument(
        "--emr",
        required=True,
        help="病历文件路径或包含病历 JSON 的目录路径"
    )

    detect_parser.add_argument(
        "--rules",
        default=None,
        help="互斥规则 JSON 文件路径 (默认: data/mutual_exclusion_rules.json)"
    )

    detect_parser.add_argument(
        "--output",
        default="./output",
        help="输出目录路径 (默认: ./output)"
    )

    detect_parser.add_argument(
        "--format",
        choices=["cli", "html", "all"],
        default="all",
        help="输出格式: cli=仅命令行彩色报告, html=仅HTML报告, all=两者都生成 (默认: all)"
    )

    detect_parser.add_argument(
        "--summary-only",
        action="store_true",
        help="仅输出汇总统计，不显示详细违规列表"
    )

    detect_parser.add_argument(
        "--severity-filter",
        nargs="+",
        choices=["critical", "warning", "info"],
        help="按严重程度筛选违规记录 (可多选)"
    )

    # 解析参数
    args = parser.parse_args()

    # 如果没有子命令，显示帮助
    if args.command is None:
        parser.print_help()
        return 0

    # 执行 detect 命令
    if args.command == "detect":
        return detect_command(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())