# 矛盾检测器
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.data_adapter import EmrDataAdapter
from src.rule_engine import MutualExclusionRule, RuleEvaluator


@dataclass
class Violation:
    """互斥规则违规记录

    Attributes:
        rule_id: 规则唯一标识，格式：Rule-XXX
        rule_name: 规则名称
        severity: 严重程度：critical, warning, info
        patient_id: 患者ID
        visit_id: 住院号/门诊号
        evidence: 矛盾相关的原始字段值字典
        recommendation: 整改建议
    """
    rule_id: str
    rule_name: str
    severity: str
    patient_id: str
    visit_id: str
    evidence: Dict[str, Any] = field(default_factory=dict)
    recommendation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


class MutualExclusionDetector:
    """病历互斥逻辑缺陷检测器

    加载互斥规则，对病历数据执行规则检测，收集并分类矛盾结果。
    """

    def __init__(self):
        self.rules: List[MutualExclusionRule] = []
        self.rule_evaluator = RuleEvaluator()
        self.data_adapter = EmrDataAdapter()

    def load_rules(self, rules_path: Union[str, Path]) -> None:
        """加载并解析 JSON 规则文件

        Args:
            rules_path: 规则 JSON 文件路径

        Raises:
            FileNotFoundError: 规则文件不存在
            json.JSONDecodeError: JSON 解析失败
            ValueError: 规则格式错误
        """
        rules_path = Path(rules_path)

        if not rules_path.exists():
            raise FileNotFoundError(f"规则文件不存在: {rules_path}")

        with open(rules_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if "rules" not in data:
            raise ValueError("规则文件缺少 'rules' 字段")

        self.rules = []
        for rule_data in data["rules"]:
            rule = MutualExclusionRule.from_dict(rule_data)
            self.rules.append(rule)

    def detect_single(
        self,
        emr_data: Dict[str, Any],
        rules: Optional[List[MutualExclusionRule]] = None
    ) -> List[Violation]:
        """对单份病历执行互斥规则检测

        Args:
            emr_data: 标准化后的病历数据
            rules: 规则列表，默认使用已加载的规则

        Returns:
            违规记录列表
        """
        if rules is None:
            rules = self.rules

        violations = []
        results = self.rule_evaluator.evaluate_all_rules(rules, emr_data)

        for result in results:
            violation = Violation(
                rule_id=result["rule_id"],
                rule_name=result["rule_name"],
                severity=result["severity"],
                patient_id=emr_data.get("patient_id", ""),
                visit_id=emr_data.get("visit_id", ""),
                evidence=result.get("evidence", {}),
                recommendation=result.get("recommendation", "")
            )
            violations.append(violation)

        return violations

    def detect_batch(
        self,
        emr_data_list: List[Dict[str, Any]]
    ) -> List[Violation]:
        """对批量病历执行互斥规则检测

        Args:
            emr_data_list: 病历数据列表

        Returns:
            所有病历的违规记录列表
        """
        all_violations = []
        for emr_data in emr_data_list:
            violations = self.detect_single(emr_data)
            all_violations.extend(violations)
        return all_violations

    def detect_directory(
        self,
        dirpath: Union[str, Path]
    ) -> List[Violation]:
        """对目录下所有病历 JSON 文件执行检测

        Args:
            dirpath: 病历目录路径

        Returns:
            所有病历的违规记录列表
        """
        emr_data_list = self.data_adapter.load_directory(dirpath)
        return self.detect_batch(emr_data_list)

    def classify_by_severity(
        self,
        violations: List[Violation]
    ) -> Dict[str, List[Violation]]:
        """按严重程度分类违规记录

        Args:
            violations: 违规记录列表

        Returns:
            按严重程度分类的字典，键为 severity，值为违规列表
        """
        classified = {
            "critical": [],
            "warning": [],
            "info": []
        }

        for v in violations:
            if v.severity in classified:
                classified[v.severity].append(v)

        return classified

    def get_summary(
        self,
        violations: List[Violation]
    ) -> Dict[str, Any]:
        """生成违规汇总统计

        Args:
            violations: 违规记录列表

        Returns:
            汇总统计字典
        """
        if not violations:
            return {
                "total_violations": 0,
                "total_patients": 0,
                "by_severity": {
                    "critical": 0,
                    "warning": 0,
                    "info": 0
                },
                "by_rule": {},
                "patients_with_violations": 0
            }

        # 按患者统计
        patients_with_violations = set()
        for v in violations:
            patients_with_violations.add(v.patient_id)

        # 按规则统计
        by_rule = {}
        for v in violations:
            if v.rule_id not in by_rule:
                by_rule[v.rule_id] = {
                    "rule_name": v.rule_name,
                    "count": 0
                }
            by_rule[v.rule_id]["count"] += 1

        # 按严重程度统计
        by_severity = {"critical": 0, "warning": 0, "info": 0}
        for v in violations:
            if v.severity in by_severity:
                by_severity[v.severity] += 1

        return {
            "total_violations": len(violations),
            "total_patients": len(patients_with_violations),
            "by_severity": by_severity,
            "by_rule": by_rule,
            "patients_with_violations": len(patients_with_violations)
        }
