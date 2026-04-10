# 矛盾检测器单元测试
import json
import pytest
import tempfile
import os
from pathlib import Path

from src.detector import (
    Violation,
    MutualExclusionDetector,
)
from src.data_adapter import EmrDataAdapter


# 测试用病历数据
NORMAL_EMR = {
    "patient_id": "P001",
    "visit_id": "V001",
    "admission_time": "2024-01-15T08:30:00",
    "discharge_time": "2024-01-20T14:00:00",
    "diagnosis": [
        {"code": "J18.900", "name": "肺炎", "type": "主要诊断"}
    ],
    "orders": [
        {"order_id": "ORD001", "order_type": "medication", "drug_name": "阿莫西林胶囊",
         "start_time": "2024-01-15T09:00:00", "end_time": "2024-01-20T08:00:00",
         "status": "completed", "amount": "500mg"}
    ],
    "surgery_records": [],
    "billing": [],
    "blood_transfusion": {"amount": 0, "reactions": None},
    "nursing_records": []
}

VIOLATION_EMR_001 = {
    "patient_id": "P002",
    "visit_id": "V002",
    "admission_time": "2024-02-01T10:00:00",
    "discharge_time": "2024-02-05T15:00:00",
    "diagnosis": [
        {"code": "J18.900", "name": "社区获得性肺炎  未使用抗生素", "type": "主要诊断"}
    ],
    "orders": [
        {"order_id": "ORD101", "order_type": "antibiotic", "drug_name": "头孢呋辛酯片",
         "start_time": "2024-02-01T11:00:00", "end_time": "2024-02-05T10:00:00",
         "status": "completed", "amount": "0.5g"}
    ],
    "surgery_records": [],
    "billing": [],
    "blood_transfusion": {"amount": 0, "reactions": None},
    "nursing_records": []
}

VIOLATION_EMR_SURGERY_NO_BILLING = {
    "patient_id": "P003",
    "visit_id": "V003",
    "admission_time": "2024-03-01T08:00:00",
    "discharge_time": "2024-03-05T12:00:00",
    "diagnosis": [
        {"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}
    ],
    "orders": [],
    "surgery_records": [
        {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-03-02T10:00:00"}
    ],
    "billing": [],
    "blood_transfusion": {"amount": 0, "reactions": None},
    "nursing_records": []
}

VIOLATION_EMR_BILLING_NO_SURGERY = {
    "patient_id": "P004",
    "visit_id": "V004",
    "admission_time": "2024-03-01T08:00:00",
    "discharge_time": "2024-03-05T12:00:00",
    "diagnosis": [
        {"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}
    ],
    "orders": [],
    "surgery_records": [],
    "billing": [
        {"item_id": "BILL301", "type": "surgery", "item_name": "阑尾切除术", "amount": 3500.00}
    ],
    "blood_transfusion": {"amount": 0, "reactions": None},
    "nursing_records": []
}


class TestViolation:
    """测试 Violation 数据类"""

    def test_violation_creation(self):
        """测试 Violation 创建"""
        v = Violation(
            rule_id="Rule-001",
            rule_name="诊断与抗生素医嘱互斥",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"diagnosis": ["未使用抗生素"]},
            recommendation="请核实"
        )
        assert v.rule_id == "Rule-001"
        assert v.severity == "critical"
        assert v.patient_id == "P001"

    def test_violation_to_dict(self):
        """测试 Violation 转换为字典"""
        v = Violation(
            rule_id="Rule-001",
            rule_name="诊断与抗生素医嘱互斥",
            severity="critical",
            patient_id="P001",
            visit_id="V001",
            evidence={"diagnosis": ["未使用抗生素"]},
            recommendation="请核实"
        )
        d = v.to_dict()
        assert d["rule_id"] == "Rule-001"
        assert d["severity"] == "critical"
        assert d["evidence"] == {"diagnosis": ["未使用抗生素"]}


class TestMutualExclusionDetector:
    """测试 MutualExclusionDetector 类"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例"""
        return MutualExclusionDetector()

    @pytest.fixture
    def rules_file(self):
        """创建临时规则文件"""
        rules = {
            "rules": [
                {
                    "rule_id": "Rule-001",
                    "name": "诊断与抗生素医嘱互斥",
                    "description": "测试描述",
                    "condition": {
                        "type": "AND",
                        "conditions": [
                            {"field_path": "diagnosis.$[name contains 未使用抗生素].name", "operator": "EXISTS"},
                            {"field_path": "orders.$[order_type=antibiotic].order_id", "operator": "EXISTS"}
                        ]
                    },
                    "action": "flag",
                    "severity": "critical",
                    "recommendation": "请核实诊断与医嘱一致性"
                },
                {
                    "rule_id": "Rule-004",
                    "name": "手术记录与计费互斥",
                    "description": "手术但无计费",
                    "condition": {
                        "type": "OR",
                        "conditions": [
                            {
                                "type": "AND",
                                "conditions": [
                                    {"field_path": "surgery_records", "operator": "NOT_EQUALS", "value": None},
                                    {"field_path": "surgery_records", "operator": "NOT_EQUALS", "value": []},
                                    {"field_path": "billing.$[type=surgery].item_id", "operator": "NOT_EXISTS"}
                                ]
                            },
                            {
                                "type": "AND",
                                "conditions": [
                                    {"field_path": "billing.$[type=surgery].item_id", "operator": "EXISTS"},
                                    {"field_path": "surgery_records", "operator": "EQUALS", "value": []}
                                ]
                            }
                        ]
                    },
                    "action": "flag",
                    "severity": "warning",
                    "recommendation": "请核实手术与计费一致性"
                }
            ]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(rules, f)
            temp_path = f.name

        yield temp_path

        os.unlink(temp_path)

    def test_load_rules(self, detector, rules_file):
        """测试加载规则文件"""
        detector.load_rules(rules_file)
        assert len(detector.rules) == 2
        assert detector.rules[0].rule_id == "Rule-001"
        assert detector.rules[1].rule_id == "Rule-004"

    def test_load_rules_file_not_found(self, detector):
        """测试规则文件不存在"""
        with pytest.raises(FileNotFoundError):
            detector.load_rules("nonexistent_rules.json")

    def test_load_rules_invalid_json(self, detector):
        """测试规则文件为非法 JSON"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write("{ invalid json content }")
            temp_path = f.name
        try:
            with pytest.raises(json.JSONDecodeError):
                detector.load_rules(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_rules_missing_rules_field(self, detector):
        """测试规则文件缺少 'rules' 字段"""
        invalid_rules = {"version": "1.0", "description": "no rules field"}
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(invalid_rules, f)
            temp_path = f.name
        try:
            with pytest.raises(ValueError, match="缺少 'rules' 字段"):
                detector.load_rules(temp_path)
        finally:
            os.unlink(temp_path)

    def test_detect_single_no_violation(self, detector, rules_file):
        """测试单份正常病历检测（无违规）"""
        detector.load_rules(rules_file)
        violations = detector.detect_single(NORMAL_EMR)
        assert len(violations) == 0

    def test_detect_single_with_violation(self, detector, rules_file):
        """测试单份违规病历检测（Rule-001）"""
        detector.load_rules(rules_file)
        violations = detector.detect_single(VIOLATION_EMR_001)
        assert len(violations) == 1
        assert violations[0].rule_id == "Rule-001"
        assert violations[0].severity == "critical"
        assert violations[0].patient_id == "P002"

    def test_detect_single_multiple_violations(self, detector, rules_file):
        """测试单份病历触发多条规则"""
        detector.load_rules(rules_file)
        # 创建一个同时触发 Rule-001 和 Rule-004 的病历
        emr = {
            "patient_id": "P005",
            "visit_id": "V005",
            "admission_time": "2024-04-01T08:00:00",
            "discharge_time": "2024-04-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "社区获得性肺炎  未使用抗生素", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD501", "order_type": "antibiotic", "drug_name": "头孢呋辛",
                 "start_time": "2024-04-01T09:00:00", "end_time": "2024-04-05T08:00:00",
                 "status": "completed", "amount": "0.5g"}
            ],
            "surgery_records": [
                {"surgery_id": "SUR501", "surgery_name": "胸腔穿刺", "surgery_time": "2024-04-02T10:00:00"}
            ],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        assert len(violations) == 2
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" in rule_ids
        assert "Rule-004" in rule_ids

    def test_detect_batch(self, detector, rules_file):
        """测试批量病历检测"""
        detector.load_rules(rules_file)
        violations = detector.detect_batch([NORMAL_EMR, VIOLATION_EMR_001])
        assert len(violations) == 1
        assert violations[0].rule_id == "Rule-001"

    def test_detect_batch_multiple(self, detector, rules_file):
        """测试批量检测多份违规病历"""
        detector.load_rules(rules_file)
        violations = detector.detect_batch([
            VIOLATION_EMR_001,
            VIOLATION_EMR_SURGERY_NO_BILLING
        ])
        assert len(violations) == 2
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" in rule_ids
        assert "Rule-004" in rule_ids

    def test_detect_directory(self, detector, rules_file):
        """测试目录批量检测"""
        detector.load_rules(rules_file)

        # 创建临时目录和病历文件
        with tempfile.TemporaryDirectory() as tmpdir:
            # 写入正常病历
            with open(os.path.join(tmpdir, "normal.json"), 'w', encoding='utf-8') as f:
                json.dump(NORMAL_EMR, f)

            # 写入违规病历
            with open(os.path.join(tmpdir, "violation.json"), 'w', encoding='utf-8') as f:
                json.dump(VIOLATION_EMR_001, f)

            violations = detector.detect_directory(tmpdir)
            assert len(violations) == 1
            assert violations[0].rule_id == "Rule-001"

    def test_classify_by_severity(self, detector, rules_file):
        """测试按严重程度分类"""
        detector.load_rules(rules_file)
        violations = detector.detect_batch([
            VIOLATION_EMR_001,
            VIOLATION_EMR_SURGERY_NO_BILLING
        ])

        classified = detector.classify_by_severity(violations)
        assert "critical" in classified
        assert "warning" in classified
        assert len(classified["critical"]) == 1
        assert len(classified["warning"]) == 1

    def test_classify_by_severity_empty(self, detector):
        """测试空违规列表分类"""
        classified = detector.classify_by_severity([])
        assert classified["critical"] == []
        assert classified["warning"] == []
        assert classified["info"] == []

    def test_get_summary(self, detector, rules_file):
        """测试汇总统计生成"""
        detector.load_rules(rules_file)
        violations = detector.detect_batch([
            VIOLATION_EMR_001,
            VIOLATION_EMR_SURGERY_NO_BILLING,
            VIOLATION_EMR_001  # 同一患者第二次（测试用）
        ])

        summary = detector.get_summary(violations)
        assert summary["total_violations"] == 3
        assert summary["patients_with_violations"] == 2
        assert summary["by_severity"]["critical"] == 2
        assert summary["by_severity"]["warning"] == 1
        assert "Rule-001" in summary["by_rule"]
        assert "Rule-004" in summary["by_rule"]

    def test_get_summary_empty(self, detector):
        """测试空汇总统计"""
        summary = detector.get_summary([])
        assert summary["total_violations"] == 0
        assert summary["total_patients"] == 0
        assert summary["by_severity"]["critical"] == 0
        assert summary["by_severity"]["warning"] == 0
        assert summary["by_severity"]["info"] == 0

    def test_detect_with_custom_rules(self, detector, rules_file):
        """测试使用自定义规则列表"""
        detector.load_rules(rules_file)
        # 只使用 Rule-001
        violations = detector.detect_single(VIOLATION_EMR_001, rules=detector.rules[:1])
        assert len(violations) == 1
        assert violations[0].rule_id == "Rule-001"


class TestDetectorIntegration:
    """测试检测器集成功能（使用真实规则文件）"""

    @pytest.fixture
    def detector_with_real_rules(self):
        """创建加载真实规则文件的检测器"""
        detector = MutualExclusionDetector()
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        detector.load_rules(rules_path)
        return detector

    def test_real_rules_all_violation_types(self, detector_with_real_rules):
        """测试所有违规类型都能被检测"""
        # Rule-001: 诊断写着"未使用抗生素"但有抗生素医嘱
        violations = detector_with_real_rules.detect_single(VIOLATION_EMR_001)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" in rule_ids

        # Rule-004: 有手术记录但无计费
        violations = detector_with_real_rules.detect_single(VIOLATION_EMR_SURGERY_NO_BILLING)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

        # Rule-004: 有计费但无手术记录
        violations = detector_with_real_rules.detect_single(VIOLATION_EMR_BILLING_NO_SURGERY)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

    def test_normal_emr_no_violations(self, detector_with_real_rules):
        """测试正常病历无违规"""
        violations = detector_with_real_rules.detect_single(NORMAL_EMR)
        assert len(violations) == 0

    def test_detect_directory_integration(self, detector_with_real_rules):
        """测试使用真实数据目录进行集成测试"""
        data_dir = Path(__file__).parent.parent / "data"
        violations = detector_with_real_rules.detect_directory(data_dir)
        # 应该能检测出多个违规
        assert len(violations) > 0
        # 验证汇总统计正确
        summary = detector_with_real_rules.get_summary(violations)
        assert summary["total_violations"] == len(violations)
        assert summary["total_patients"] > 0
