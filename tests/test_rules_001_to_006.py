# 规则 001-006 单元测试
# 用模拟病历验证每条互斥规则的触发逻辑
import json
import pytest
from pathlib import Path

from src.detector import MutualExclusionDetector
from src.rule_engine import (
    MutualExclusionRule,
    RuleEvaluator,
    evaluate_rule_condition,
    RuleCondition,
)


# =============================================================================
# 测试数据：Rule-001 诊断与抗生素医嘱互斥
# =============================================================================

class TestRule001DiagnosisAntibiotic:
    """Rule-001：诊断含'未使用抗生素'但同时有抗生素医嘱"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule001_triggered_when_diagnosis_says_no_antibiotic_but_has_antibiotic_order(self, detector):
        """触发条件：诊断写着'未使用抗生素'且有抗生素医嘱"""
        emr = {
            "patient_id": "P_TEST_001",
            "visit_id": "V_TEST_001",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "社区获得性肺炎  未使用抗生素", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD001", "order_type": "antibiotic", "drug_name": "阿莫西林",
                 "start_time": "2024-06-01T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" in rule_ids

    def test_rule001_not_triggered_when_no_antibiotic_diagnosis(self, detector):
        """不触发：诊断无'未使用抗生素'表述"""
        emr = {
            "patient_id": "P_TEST_001B",
            "visit_id": "V_TEST_001B",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "社区获得性肺炎", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD001", "order_type": "antibiotic", "drug_name": "阿莫西林",
                 "start_time": "2024-06-01T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" not in rule_ids

    def test_rule001_not_triggered_when_has_diagnosis_but_no_antibiotic_order(self, detector):
        """不触发：有'未使用抗生素'诊断但无抗生素医嘱"""
        emr = {
            "patient_id": "P_TEST_001C",
            "visit_id": "V_TEST_001C",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "社区获得性肺炎  未使用抗生素", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD001", "order_type": "lab", "drug_name": "血常规",
                 "start_time": "2024-06-01T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" not in rule_ids

    def test_rule001_evidence_contains_diagnosis_and_drug(self, detector):
        """证据提取：应包含诊断名和药品名"""
        emr = {
            "patient_id": "P_TEST_001D",
            "visit_id": "V_TEST_001D",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "支气管肺炎  未使用抗生素", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD001", "order_type": "antibiotic", "drug_name": "头孢曲松",
                 "start_time": "2024-06-01T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule001_violations = [v for v in violations if v.rule_id == "Rule-001"]
        assert len(rule001_violations) == 1
        # 证据应包含诊断相关字段
        evidence = rule001_violations[0].evidence
        assert any("diagnosis" in k or "name" in k.lower() for k in evidence.keys())


# =============================================================================
# 测试数据：Rule-002 诊断与手术操作互斥
# =============================================================================

class TestRule002DiagnosisSurgery:
    """Rule-002：诊断写着'未行手术治疗'但有病历手术记录"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule002_triggered_when_diagnosis_says_no_surgery_but_has_surgery_record(self, detector):
        """触发条件：诊断写着'未行手术治疗'且有手术记录"""
        emr = {
            "patient_id": "P_TEST_002",
            "visit_id": "V_TEST_002",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "K35.900", "name": "急性阑尾炎  未行手术治疗", "type": "主要诊断"}
            ],
            "orders": [],
            "surgery_records": [
                {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-06-02T10:00:00"}
            ],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-002" in rule_ids

    def test_rule002_not_triggered_when_no_surgery_record(self, detector):
        """不触发：诊断写着'未行手术治疗'但无手术记录"""
        emr = {
            "patient_id": "P_TEST_002B",
            "visit_id": "V_TEST_002B",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "K35.900", "name": "急性阑尾炎  未行手术治疗", "type": "主要诊断"}
            ],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-002" not in rule_ids

    def test_rule002_not_triggered_when_diagnosis_normal(self, detector):
        """不触发：诊断无'未行手术'表述"""
        emr = {
            "patient_id": "P_TEST_002C",
            "visit_id": "V_TEST_002C",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}
            ],
            "orders": [],
            "surgery_records": [
                {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-06-02T10:00:00"}
            ],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-002" not in rule_ids


# =============================================================================
# 测试数据：Rule-003 出院状态与在院医嘱互斥
# =============================================================================

class TestRule003DischargeOrder:
    """Rule-003：患者已出院但有执行时间晚于出院时间的医嘱"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule003_triggered_when_order_after_discharge(self, detector):
        """触发条件：医嘱 start_time 在 discharge_time 之后"""
        emr = {
            "patient_id": "P_TEST_003",
            "visit_id": "V_TEST_003",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T14:00:00",
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [
                {"order_id": "ORD001", "order_type": "medication", "drug_name": "阿莫西林",
                 "start_time": "2024-06-06T09:00:00", "end_time": "2024-06-06T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-003" in rule_ids

    def test_rule003_not_triggered_when_all_orders_before_discharge(self, detector):
        """不触发：所有医嘱都在出院前完成"""
        emr = {
            "patient_id": "P_TEST_003B",
            "visit_id": "V_TEST_003B",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T14:00:00",
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [
                {"order_id": "ORD001", "order_type": "medication", "drug_name": "阿莫西林",
                 "start_time": "2024-06-01T09:00:00", "end_time": "2024-06-05T08:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-003" not in rule_ids

    def test_rule003_not_triggered_when_no_discharge_time(self, detector):
        """不触发：患者未出院（无 discharge_time）"""
        emr = {
            "patient_id": "P_TEST_003C",
            "visit_id": "V_TEST_003C",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": None,
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [
                {"order_id": "ORD001", "order_type": "medication", "drug_name": "阿莫西林",
                 "start_time": "2024-06-10T09:00:00", "end_time": "2024-06-10T09:00:00", "status": "ongoing"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-003" not in rule_ids


# =============================================================================
# 测试数据：Rule-004 手术记录与计费互斥
# =============================================================================

class TestRule004SurgeryBilling:
    """Rule-004：手术记录与计费不匹配"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule004_triggered_when_surgery_no_billing(self, detector):
        """触发条件：有手术记录但无计费"""
        emr = {
            "patient_id": "P_TEST_004A",
            "visit_id": "V_TEST_004A",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [
                {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-06-02T10:00:00"}
            ],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

    def test_rule004_triggered_when_billing_no_surgery(self, detector):
        """触发条件：有计费但无手术记录"""
        emr = {
            "patient_id": "P_TEST_004B",
            "visit_id": "V_TEST_004B",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [
                {"item_id": "BILL001", "type": "surgery", "item_name": "阑尾切除术", "amount": 8500.00}
            ],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

    def test_rule004_not_triggered_when_surgery_and_billing_match(self, detector):
        """不触发：手术记录和计费都有"""
        emr = {
            "patient_id": "P_TEST_004C",
            "visit_id": "V_TEST_004C",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "K35.900", "name": "急性阑尾炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [
                {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-06-02T10:00:00"}
            ],
            "billing": [
                {"item_id": "BILL001", "type": "surgery", "item_name": "阑尾切除术", "amount": 8500.00}
            ],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" not in rule_ids


# =============================================================================
# 测试数据：Rule-005 输血量与反应记录互斥
# =============================================================================

class TestRule005TransfusionReactions:
    """Rule-005：输血量为0但有输血反应记录"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule005_triggered_when_amount_zero_but_has_reactions(self, detector):
        """触发条件：输血量=0 且有输血反应"""
        emr = {
            "patient_id": "P_TEST_005A",
            "visit_id": "V_TEST_005A",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "D69.000", "name": "过敏性紫癜", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {
                "amount": 0,
                "reactions": [
                    {"reaction_id": "RXN001", "reaction_type": "发热", "description": "体温38.5°C"}
                ]
            },
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-005" in rule_ids

    def test_rule005_not_triggered_when_amount_positive_with_reactions(self, detector):
        """不触发：输血量>0 且有输血反应（正常情况）"""
        emr = {
            "patient_id": "P_TEST_005B",
            "visit_id": "V_TEST_005B",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "D69.000", "name": "过敏性紫癜", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {
                "amount": 2,
                "reactions": [
                    {"reaction_id": "RXN001", "reaction_type": "发热", "description": "体温38.5°C"}
                ]
            },
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-005" not in rule_ids

    def test_rule005_not_triggered_when_amount_zero_no_reactions(self, detector):
        """不触发：输血量=0 且无输血反应"""
        emr = {
            "patient_id": "P_TEST_005C",
            "visit_id": "V_TEST_005C",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "D69.000", "name": "过敏性紫癜", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {
                "amount": 0,
                "reactions": None
            },
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-005" not in rule_ids


# =============================================================================
# 测试数据：Rule-006 病历书写时间早于事件时间
# =============================================================================

class TestRule006RecordTimeBeforeEvent:
    """Rule-006：病历书写时间早于入院时间"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule006_triggered_when_nursing_record_before_admission(self, detector):
        """触发条件：护理记录时间在入院时间之前"""
        emr = {
            "patient_id": "P_TEST_006A",
            "visit_id": "V_TEST_006A",
            "admission_time": "2024-06-01T10:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": [
                {"record_id": "NR001", "record_time": "2024-05-28T14:00:00",
                 "content": "患者门诊就诊，计划入院"},
                {"record_id": "NR002", "record_time": "2024-06-01T10:00:00",
                 "content": "患者入院"}
            ]
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-006" in rule_ids

    def test_rule006_not_triggered_when_all_records_after_admission(self, detector):
        """不触发：所有护理记录都在入院时间之后"""
        emr = {
            "patient_id": "P_TEST_006B",
            "visit_id": "V_TEST_006B",
            "admission_time": "2024-06-01T10:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": [
                {"record_id": "NR001", "record_time": "2024-06-01T10:30:00",
                 "content": "患者入院，测量生命体征"},
                {"record_id": "NR002", "record_time": "2024-06-01T11:00:00",
                 "content": "开立医嘱"}
            ]
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-006" not in rule_ids

    def test_rule006_not_triggered_when_no_nursing_records(self, detector):
        """不触发：无护理记录"""
        emr = {
            "patient_id": "P_TEST_006C",
            "visit_id": "V_TEST_006C",
            "admission_time": "2024-06-01T10:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "J18.900", "name": "肺炎", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-006" not in rule_ids


# =============================================================================
# 集成测试：用真实数据文件验证所有规则
# =============================================================================

class TestRulesWithRealDataFiles:
    """使用 data/ 目录下的真实模拟病历文件进行集成测试"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    @pytest.fixture
    def data_dir(self):
        return Path(__file__).parent.parent / "data"

    def test_real_file_violation_diagnosis_001_triggers_rule001(self, detector, data_dir):
        """data/emr_violation_diagnosis_001.json 应触发 Rule-001"""
        import json
        with open(data_dir / "emr_violation_diagnosis_001.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-001" in rule_ids

    def test_real_file_violation_diagnosis_002_triggers_rule002(self, detector, data_dir):
        """data/emr_violation_diagnosis_002.json 应触发 Rule-002"""
        import json
        with open(data_dir / "emr_violation_diagnosis_002.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-002" in rule_ids

    def test_real_file_violation_surgery_001_triggers_rule004(self, detector, data_dir):
        """data/emr_violation_surgery_001.json 应触发 Rule-004（有手术无计费）"""
        import json
        with open(data_dir / "emr_violation_surgery_001.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

    def test_real_file_violation_surgery_002_triggers_rule004(self, detector, data_dir):
        """data/emr_violation_surgery_002.json 应触发 Rule-004（有计费无手术）"""
        import json
        with open(data_dir / "emr_violation_surgery_002.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-004" in rule_ids

    def test_real_file_violation_time_001_triggers_rule006(self, detector, data_dir):
        """data/emr_violation_time_001.json 应触发 Rule-006"""
        import json
        with open(data_dir / "emr_violation_time_001.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        assert "Rule-006" in rule_ids

    def test_real_file_normal_no_violations(self, detector, data_dir):
        """data/emr_normal_001.json 应无违规"""
        import json
        with open(data_dir / "emr_normal_001.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        assert len(violations) == 0

    def test_multi_violation_file_triggers_multiple_rules(self, detector, data_dir):
        """data/emr_multi_violation_001.json 应同时触发多条规则"""
        import json
        with open(data_dir / "emr_multi_violation_001.json", encoding='utf-8') as f:
            emr = json.load(f)
        violations = detector.detect_single(emr)
        # 至少触发 Rule-001 和 Rule-004
        rule_ids = {v.rule_id for v in violations}
        assert len(rule_ids) >= 2


# =============================================================================
# 边界测试：测试各规则的边界条件
# =============================================================================

class TestRuleEdgeCases:
    """测试各规则的边界条件"""

    @pytest.fixture
    def rules_file(self):
        rules_path = Path(__file__).parent.parent / "data" / "mutual_exclusion_rules.json"
        return str(rules_path)

    @pytest.fixture
    def detector(self, rules_file):
        det = MutualExclusionDetector()
        det.load_rules(rules_file)
        return det

    def test_rule001_partial_keyword_match(self, detector):
        """测试'未使用抗生素'部分匹配"""
        # 诊断中有'未使用'但不是'未使用抗生素'
        emr = {
            "patient_id": "P_TEST_EDGE_001",
            "visit_id": "V_TEST_EDGE_001",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "J18.900", "name": "肺炎  未行抗病毒治疗", "type": "主要诊断"}
            ],
            "orders": [
                {"order_id": "ORD001", "order_type": "antibiotic", "drug_name": "阿莫西林",
                 "start_time": "2024-06-01T09:00:00", "status": "completed"}
            ],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        # Rule-001 要求"未使用抗生素"，"未行抗病毒治疗"不应触发
        assert "Rule-001" not in rule_ids

    def test_rule002_partial_keyword_match(self, detector):
        """测试'未行手术'部分匹配"""
        emr = {
            "patient_id": "P_TEST_EDGE_002",
            "visit_id": "V_TEST_EDGE_002",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [
                {"code": "K35.900", "name": "急性阑尾炎  未行保守治疗", "type": "主要诊断"}
            ],
            "orders": [],
            "surgery_records": [
                {"surgery_id": "SUR001", "surgery_name": "阑尾切除术", "surgery_time": "2024-06-02T10:00:00"}
            ],
            "billing": [],
            "blood_transfusion": {"amount": 0, "reactions": None},
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        # Rule-002 要求"未行手术治疗"，"未行保守治疗"不应触发
        assert "Rule-002" not in rule_ids

    def test_rule005_empty_reactions_list(self, detector):
        """测试输血反应为空列表"""
        emr = {
            "patient_id": "P_TEST_EDGE_005",
            "visit_id": "V_TEST_EDGE_005",
            "admission_time": "2024-06-01T08:00:00",
            "discharge_time": "2024-06-05T12:00:00",
            "diagnosis": [{"code": "D69.000", "name": "过敏性紫癜", "type": "主要诊断"}],
            "orders": [],
            "surgery_records": [],
            "billing": [],
            "blood_transfusion": {
                "amount": 0,
                "reactions": []
            },
            "nursing_records": []
        }
        violations = detector.detect_single(emr)
        rule_ids = {v.rule_id for v in violations}
        # 空列表不应触发
        assert "Rule-005" not in rule_ids
