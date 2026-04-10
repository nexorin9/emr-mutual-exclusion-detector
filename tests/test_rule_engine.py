# 规则引擎单元测试
import pytest
from src.rule_engine import (
    Condition,
    ConditionOperator,
    RuleCondition,
    MutualExclusionRule,
    RuleEvaluator,
    parse_field_path,
    evaluate_condition,
    evaluate_rule_condition,
)


class TestConditionOperator:
    """测试 ConditionOperator 枚举"""

    def test_all_operators_exist(self):
        """验证所有操作符都存在"""
        assert ConditionOperator.EQUALS.value == "EQUALS"
        assert ConditionOperator.NOT_EQUALS.value == "NOT_EQUALS"
        assert ConditionOperator.CONTAINS.value == "CONTAINS"
        assert ConditionOperator.NOT_CONTAINS.value == "NOT_CONTAINS"
        assert ConditionOperator.BEFORE.value == "BEFORE"
        assert ConditionOperator.AFTER.value == "AFTER"
        assert ConditionOperator.EXISTS.value == "EXISTS"
        assert ConditionOperator.NOT_EXISTS.value == "NOT_EXISTS"
        assert ConditionOperator.GREATER_THAN.value == "GREATER_THAN"
        assert ConditionOperator.LESS_THAN.value == "LESS_THAN"
        assert ConditionOperator.IN_LIST.value == "IN_LIST"
        assert ConditionOperator.NOT_IN_LIST.value == "NOT_IN_LIST"


class TestCondition:
    """测试 Condition 类"""

    def test_condition_creation(self):
        """测试条件创建"""
        cond = Condition("diagnosis.0.name", ConditionOperator.EQUALS, "肺炎")
        assert cond.field_path == "diagnosis.0.name"
        assert cond.operator == ConditionOperator.EQUALS
        assert cond.value == "肺炎"

    def test_condition_from_string_operator(self):
        """测试从字符串创建条件"""
        cond = Condition("orders.$[type=antibiotic].drug_name", "EXISTS")
        assert cond.operator == ConditionOperator.EXISTS


class TestRuleCondition:
    """测试 RuleCondition 类"""

    def test_rule_condition_from_dict_simple(self):
        """测试从字典创建单条件"""
        data = {
            "field_path": "diagnosis.0.name",
            "operator": "EQUALS",
            "value": "肺炎"
        }
        rc = RuleCondition.from_dict(data)
        assert rc.type == "condition"
        assert rc.field_path == "diagnosis.0.name"
        assert rc.operator == ConditionOperator.EQUALS
        assert rc.value == "肺炎"

    def test_rule_condition_from_dict_and(self):
        """测试从字典创建 AND 条件"""
        data = {
            "type": "AND",
            "conditions": [
                {"field_path": "diagnosis.0.name", "operator": "EXISTS", "value": None},
                {"field_path": "orders.$[type=antibiotic].order_id", "operator": "EXISTS", "value": None}
            ]
        }
        rc = RuleCondition.from_dict(data)
        assert rc.type == "AND"
        assert len(rc.conditions) == 2

    def test_rule_condition_from_dict_or(self):
        """测试从字典创建 OR 条件"""
        data = {
            "type": "OR",
            "conditions": [
                {"field_path": "surgery_records", "operator": "NOT_EQUALS", "value": []},
                {"field_path": "billing.$[type=surgery].item_id", "operator": "NOT_EXISTS", "value": None}
            ]
        }
        rc = RuleCondition.from_dict(data)
        assert rc.type == "OR"
        assert len(rc.conditions) == 2

    def test_rule_condition_from_dict_not(self):
        """测试从字典创建 NOT 条件"""
        data = {
            "type": "NOT",
            "condition": {
                "field_path": "diagnosis.0.name",
                "operator": "EQUALS",
                "value": "测试"
            }
        }
        rc = RuleCondition.from_dict(data)
        assert rc.type == "NOT"
        assert rc.condition.type == "condition"


class TestMutualExclusionRule:
    """测试 MutualExclusionRule 类"""

    def test_rule_from_dict(self):
        """测试从字典创建规则"""
        data = {
            "rule_id": "Rule-001",
            "name": "诊断与抗生素医嘱互斥",
            "description": "测试描述",
            "condition": {
                "type": "AND",
                "conditions": [
                    {"field_path": "diagnosis.0.name", "operator": "EXISTS", "value": None}
                ]
            },
            "action": "flag",
            "severity": "critical",
            "recommendation": "请核实"
        }
        rule = MutualExclusionRule.from_dict(data)
        assert rule.rule_id == "Rule-001"
        assert rule.name == "诊断与抗生素医嘱互斥"
        assert rule.severity == "critical"
        assert rule.condition.type == "AND"


class TestParseFieldPath:
    """测试字段路径解析"""

    def test_simple_field(self):
        """测试简单字段"""
        data = {"patient_id": "P001"}
        result = parse_field_path("patient_id", data)
        assert result == ["P001"]

    def test_nested_field(self):
        """测试嵌套字段"""
        data = {"diagnosis": [{"name": "肺炎", "code": "J18.900"}]}
        result = parse_field_path("diagnosis.0.name", data)
        assert result == ["肺炎"]

    def test_list_field(self):
        """测试列表字段"""
        data = {"orders": [{"order_id": "ORD001"}, {"order_id": "ORD002"}]}
        result = parse_field_path("orders", data)
        assert len(result) == 2

    def test_filter_equals(self):
        """测试相等过滤"""
        data = {
            "orders": [
                {"order_type": "antibiotic", "drug_name": "阿莫西林"},
                {"order_type": "lab", "drug_name": "血常规"}
            ]
        }
        result = parse_field_path("orders.$[order_type=antibiotic].drug_name", data)
        assert "阿莫西林" in result

    def test_filter_contains(self):
        """测试 CONTAINS 过滤"""
        data = {
            "diagnosis": [
                {"name": "未使用抗生素肺炎"},
                {"name": "细菌性肺炎"}
            ]
        }
        result = parse_field_path("diagnosis.$[name contains 未使用抗生素].name", data)
        assert "未使用抗生素肺炎" in result

    def test_missing_field(self):
        """测试缺失字段"""
        data = {"patient_id": "P001"}
        result = parse_field_path("nonexistent", data)
        assert result == []

    def test_empty_list(self):
        """测试空列表"""
        data = {"surgery_records": []}
        result = parse_field_path("surgery_records", data)
        assert result == []


class TestEvaluateCondition:
    """测试条件求值"""

    def test_equals_operator(self):
        """测试 EQUALS 操作符"""
        cond = Condition("patient_id", ConditionOperator.EQUALS, "P001")
        data = {"patient_id": "P001"}
        assert evaluate_condition(cond, data) is True

        data = {"patient_id": "P002"}
        assert evaluate_condition(cond, data) is False

    def test_not_equals_operator(self):
        """测试 NOT_EQUALS 操作符"""
        cond = Condition("patient_id", ConditionOperator.NOT_EQUALS, "P001")
        data = {"patient_id": "P002"}
        assert evaluate_condition(cond, data) is True

        data = {"patient_id": "P001"}
        assert evaluate_condition(cond, data) is False

    def test_contains_operator(self):
        """测试 CONTAINS 操作符"""
        cond = Condition("diagnosis.0.name", ConditionOperator.CONTAINS, "肺炎")
        data = {"diagnosis": [{"name": "细菌性肺炎"}]}
        assert evaluate_condition(cond, data) is True

        data = {"diagnosis": [{"name": "细菌性支气管炎"}]}
        assert evaluate_condition(cond, data) is False

    def test_not_contains_operator(self):
        """测试 NOT_CONTAINS 操作符"""
        cond = Condition("diagnosis.0.name", ConditionOperator.NOT_CONTAINS, "肺炎")
        data = {"diagnosis": [{"name": "细菌性支气管炎"}]}
        assert evaluate_condition(cond, data) is True

    def test_exists_operator(self):
        """测试 EXISTS 操作符"""
        cond = Condition("diagnosis.0.name", ConditionOperator.EXISTS, None)
        data = {"diagnosis": [{"name": "肺炎"}]}
        assert evaluate_condition(cond, data) is True

        data = {"diagnosis": []}
        assert evaluate_condition(cond, data) is False

    def test_not_exists_operator(self):
        """测试 NOT_EXISTS 操作符"""
        cond = Condition("nonexistent", ConditionOperator.NOT_EXISTS, None)
        data = {"patient_id": "P001"}
        assert evaluate_condition(cond, data) is True

        # Field exists but value is None
        cond2 = Condition("diagnosis.0.name", ConditionOperator.NOT_EXISTS, None)
        data = {"diagnosis": [{"name": None}]}
        assert evaluate_condition(cond2, data) is True  # name is None, so NOT_EXISTS is True

        # Field exists with non-null value
        cond3 = Condition("diagnosis.0.name", ConditionOperator.NOT_EXISTS, None)
        data = {"diagnosis": [{"name": "肺炎"}]}
        assert evaluate_condition(cond3, data) is False  # name exists with value, so NOT_EXISTS is False

    def test_greater_than_operator(self):
        """测试 GREATER_THAN 操作符"""
        cond = Condition("blood_transfusion.amount", ConditionOperator.GREATER_THAN, 0)
        data = {"blood_transfusion": {"amount": 5, "reactions": None}}
        assert evaluate_condition(cond, data) is True

        data = {"blood_transfusion": {"amount": 0, "reactions": None}}
        assert evaluate_condition(cond, data) is False

    def test_less_than_operator(self):
        """测试 LESS_THAN 操作符"""
        cond = Condition("blood_transfusion.amount", ConditionOperator.LESS_THAN, 1)
        data = {"blood_transfusion": {"amount": 0, "reactions": None}}
        assert evaluate_condition(cond, data) is True

        data = {"blood_transfusion": {"amount": 5, "reactions": None}}
        assert evaluate_condition(cond, data) is False

    def test_in_list_operator(self):
        """测试 IN_LIST 操作符"""
        cond = Condition("diagnosis.0.type", ConditionOperator.IN_LIST, ["主要诊断", "次要诊断"])
        data = {"diagnosis": [{"type": "主要诊断"}]}
        assert evaluate_condition(cond, data) is True

        data = {"diagnosis": [{"type": "其他"}]}
        assert evaluate_condition(cond, data) is False

    def test_before_operator(self):
        """测试 BEFORE 时间比较"""
        cond = Condition("admission_time", ConditionOperator.BEFORE, "2024-01-20T00:00:00")
        data = {"admission_time": "2024-01-15T08:30:00"}
        assert evaluate_condition(cond, data) is True

        data = {"admission_time": "2024-01-25T08:30:00"}
        assert evaluate_condition(cond, data) is False

    def test_after_operator(self):
        """测试 AFTER 时间比较"""
        cond = Condition("discharge_time", ConditionOperator.AFTER, "2024-01-15T00:00:00")
        data = {"discharge_time": "2024-01-20T14:00:00"}
        assert evaluate_condition(cond, data) is True

        data = {"discharge_time": "2024-01-10T14:00:00"}
        assert evaluate_condition(cond, data) is False


class TestEvaluateRuleCondition:
    """测试复合条件求值"""

    def test_and_condition(self):
        """测试 AND 条件"""
        rule_cond = RuleCondition(
            condition_type="AND",
            conditions=[
                RuleCondition(condition_type="condition", field_path="diagnosis.0.name", operator="EXISTS", value=None),
                RuleCondition(condition_type="condition", field_path="orders.$[type=antibiotic].order_id", operator="EXISTS", value=None)
            ]
        )
        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}]
        }
        assert evaluate_rule_condition(rule_cond, data) is True

        # 缺少抗生素医嘱
        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "lab", "order_id": "ORD002"}]
        }
        assert evaluate_rule_condition(rule_cond, data) is False

    def test_or_condition(self):
        """测试 OR 条件"""
        rule_cond = RuleCondition(
            condition_type="OR",
            conditions=[
                RuleCondition(condition_type="condition", field_path="surgery_records", operator="NOT_EQUALS", value=[]),
                RuleCondition(condition_type="condition", field_path="billing.$[type=surgery].item_id", operator="NOT_EXISTS", value=None)
            ]
        )
        # 有手术记录但无计费 - 触发规则
        data = {
            "surgery_records": [{"surgery_name": "阑尾切除术"}],
            "billing": []
        }
        assert evaluate_rule_condition(rule_cond, data) is True

        # 有计费但无手术记录 - 当前实现返回False（因为surgery_records为空列表时NOT_EQUALS返回False）
        # 注：此OR条件不能完全覆盖Rule-004语义（需要AND逻辑）
        data = {
            "surgery_records": [],
            "billing": [{"type": "surgery", "item_id": "BILL001"}]
        }
        assert evaluate_rule_condition(rule_cond, data) is False

        # 无手术记录且无计费 - billing filter为空时NOT_EXISTS返回True
        data = {
            "surgery_records": [],
            "billing": []
        }
        assert evaluate_rule_condition(rule_cond, data) is True

    def test_not_condition(self):
        """测试 NOT 条件"""
        rule_cond = RuleCondition(
            condition_type="NOT",
            condition=RuleCondition(condition_type="condition", field_path="diagnosis.0.name", operator="EQUALS", value="测试")
        )
        data = {"diagnosis": [{"name": "肺炎"}]}
        assert evaluate_rule_condition(rule_cond, data) is True

        data = {"diagnosis": [{"name": "测试"}]}
        assert evaluate_rule_condition(rule_cond, data) is False


class TestRuleEvaluator:
    """测试 RuleEvaluator 类"""

    def test_evaluate_rule(self):
        """测试规则评估"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-001",
            name="测试规则",
            description="测试",
            condition={
                "type": "AND",
                "conditions": [
                    {"field_path": "diagnosis.0.name", "operator": "EXISTS", "value": None}
                ]
            },
            severity="critical",
            recommendation="测试建议"
        )
        data = {"diagnosis": [{"name": "肺炎"}]}

        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True

    def test_evaluate_all_rules(self):
        """测试批量规则评估"""
        evaluator = RuleEvaluator()
        rules = [
            MutualExclusionRule(
                rule_id="Rule-001",
                name="规则1",
                description="",
                condition={"field_path": "diagnosis.0.name", "operator": "EXISTS", "value": None},
                severity="critical"
            ),
            MutualExclusionRule(
                rule_id="Rule-002",
                name="规则2",
                description="",
                condition={"field_path": "nonexistent", "operator": "EXISTS", "value": None},
                severity="warning"
            )
        ]
        data = {"diagnosis": [{"name": "肺炎"}]}

        results = evaluator.evaluate_all_rules(rules, data)
        assert len(results) == 1
        assert results[0]["rule_id"] == "Rule-001"


# =============================================================================
# 补充测试：覆盖 rule_engine.py 中未被现有测试覆盖的代码路径
# =============================================================================

class TestConditionRepr:
    """测试 Condition.__repr__"""

    def test_repr_simple(self):
        """测试简单条件的 repr"""
        cond = Condition("patient_id", ConditionOperator.EQUALS, "P001")
        r = repr(cond)
        assert "patient_id" in r
        assert "EQUALS" in r
        assert "P001" in r


class TestRuleConditionRepr:
    """测试 RuleCondition.__repr__"""

    def test_repr_single_condition(self):
        """测试单条件的 repr"""
        rc = RuleCondition(
            condition_type="condition",
            field_path="diagnosis.0.name",
            operator=ConditionOperator.EQUALS,
            value="肺炎"
        )
        r = repr(rc)
        assert "diagnosis" in r
        assert "EQUALS" in r

    def test_repr_and_condition(self):
        """测试 AND 条件的 repr"""
        rc = RuleCondition(
            condition_type="AND",
            conditions=[
                RuleCondition(condition_type="condition", field_path="a", operator="EXISTS", value=None),
                RuleCondition(condition_type="condition", field_path="b", operator="EXISTS", value=None)
            ]
        )
        r = repr(rc)
        assert "AND" in r

    def test_repr_not_condition(self):
        """测试 NOT 条件的 repr"""
        rc = RuleCondition(
            condition_type="NOT",
            condition=RuleCondition(condition_type="condition", field_path="a", operator="EXISTS", value=None)
        )
        r = repr(rc)
        assert "NOT" in r


class TestMutualExclusionRuleRepr:
    """测试 MutualExclusionRule.__repr__"""

    def test_repr(self):
        """测试规则的 repr"""
        rule = MutualExclusionRule(
            rule_id="Rule-001",
            name="测试规则",
            description="测试",
            condition={"field_path": "diagnosis", "operator": "EXISTS", "value": None},
            severity="critical"
        )
        r = repr(rule)
        assert "Rule-001" in r
        assert "测试规则" in r
        assert "critical" in r

    def test_rule_with_rule_condition_object(self):
        """测试使用 RuleCondition 对象而非字典创建规则（覆盖 line 175）"""
        rc = RuleCondition(
            condition_type="condition",
            field_path="diagnosis.0.name",
            operator=ConditionOperator.EQUALS,
            value="肺炎"
        )
        rule = MutualExclusionRule(
            rule_id="Rule-001",
            name="测试规则",
            description="测试",
            condition=rc,  # 直接传入 RuleCondition 对象
            severity="critical"
        )
        assert rule.condition == rc
        assert rule.condition.type == "condition"
        assert rule.condition.field_path == "diagnosis.0.name"


class TestRuleConditionFromDictEdgeCases:
    """测试 RuleCondition.from_dict 边界情况"""

    def test_from_dict_unknown_type_treated_as_condition(self):
        """测试未知 type 被当作单条件处理"""
        # 当 type 既不是 AND/OR/NOT 也不在已知列表中时
        data = {
            "type": "UNKNOWN_TYPE",
            "field_path": "diagnosis.0.name",
            "operator": "EQUALS",
            "value": "肺炎"
        }
        rc = RuleCondition.from_dict(data)
        assert rc.type == "condition"
        assert rc.field_path == "diagnosis.0.name"
        assert rc.operator == ConditionOperator.EQUALS

    def test_from_dict_missing_field_path_raises(self):
        """测试缺少 field_path 时抛出异常"""
        data = {
            "operator": "EQUALS",
            "value": "肺炎"
        }
        with pytest.raises(ValueError, match="缺少 field_path"):
            RuleCondition.from_dict(data)

    def test_from_dict_missing_operator_raises(self):
        """测试缺少 operator 时抛出异常"""
        data = {
            "field_path": "diagnosis.0.name"
        }
        with pytest.raises(ValueError, match="缺少 operator"):
            RuleCondition.from_dict(data)

    def test_from_dict_unknown_type_missing_field_path_raises(self):
        """测试未知 type 但缺少 field_path 时抛出异常（覆盖 line 130）"""
        data = {
            "type": "UNKNOWN_TYPE"
            # 没有 field_path
        }
        with pytest.raises(ValueError, match="缺少 field_path"):
            RuleCondition.from_dict(data)

    def test_from_dict_unknown_type_missing_operator_raises(self):
        """测试未知 type 但缺少 operator 时抛出异常（覆盖 line 132）"""
        data = {
            "type": "UNKNOWN_TYPE",
            "field_path": "diagnosis.0.name"
            # 没有 operator
        }
        with pytest.raises(ValueError, match="缺少 operator"):
            RuleCondition.from_dict(data)

    def test_from_dict_and_without_conditions_raises(self):
        """测试 AND 类型缺少 conditions 字段时抛出异常"""
        data = {
            "type": "AND"
        }
        with pytest.raises(ValueError, match="缺少 conditions"):
            RuleCondition.from_dict(data)

    def test_from_dict_or_without_conditions_raises(self):
        """测试 OR 类型缺少 conditions 字段时抛出异常"""
        data = {
            "type": "OR"
        }
        with pytest.raises(ValueError, match="缺少 conditions"):
            RuleCondition.from_dict(data)

    def test_from_dict_not_without_condition_raises(self):
        """测试 NOT 类型缺少 condition 字段时抛出异常"""
        data = {
            "type": "NOT"
        }
        with pytest.raises(ValueError, match="缺少 condition"):
            RuleCondition.from_dict(data)


class TestParseFieldPathHasFilterBranches:
    """测试 parse_field_path 中 has_filter 分支的边界情况"""

    def test_filter_on_non_dict_field(self):
        """测试对非字典字段应用过滤（触发 line 295-315 覆盖）"""
        # 当字段存在但不是 dict 时
        data = {"patient_name": "张三"}  # 字符串，不是 dict
        result = parse_field_path("patient_name.$[type=x].value", data)
        assert result == []

    def test_filter_on_missing_dict_field(self):
        """测试对不存在的字典字段应用过滤"""
        data = {"orders": []}
        result = parse_field_path("nonexistent_field.$[type=x].value", data)
        assert result == []

    def test_filter_rest_continues_into_dict(self):
        """测试过滤后继续解析嵌套路径"""
        data = {
            "items": [
                {"type": "A", "details": {"color": "红"}},
                {"type": "B", "details": {"color": "蓝"}}
            ]
        }
        result = parse_field_path("items.$[type=A].details.color", data)
        assert "红" in result

    def test_numeric_index_with_filter(self):
        """测试数字索引后跟过滤表达式"""
        data = {
            "visits": [
                {"orders": [{"type": "med", "drug_name": "阿莫西林"}]},
                {"orders": [{"type": "lab", "drug_name": "血常规"}]}
            ]
        }
        result = parse_field_path("visits.1.orders.$[type=lab].drug_name", data)
        assert "血常规" in result

    def test_list_without_filter_continues(self):
        """测试列表字段不带过滤继续解析"""
        data = {
            "departments": [
                {"name": "内科", "doctors": [{"name": "张医生"}]},
                {"name": "外科", "doctors": [{"name": "李医生"}]}
            ]
        }
        result = parse_field_path("departments.0.doctors.0.name", data)
        assert "张医生" in result

    def test_empty_list_returns_empty(self):
        """测试空列表返回空"""
        data = {"items": []}
        result = parse_field_path("items.0.name", data)
        assert result == []


class TestGetNestedValueAdditional:
    """补充测试 get_nested_value"""

    def test_nested_value_returns_none_for_non_dict_item(self):
        """测试列表中包含非字典项时返回 None"""
        from src.rule_engine import get_nested_value
        data = {"items": ["not_a_dict", {"name": "item"}]}
        # 第一个项是字符串，会返回 None
        result = get_nested_value(data, "items.name")
        # 只返回有效的
        assert result is None or "item" in str(result)


class TestParseTimeAdditional:
    """补充测试 parse_time"""

    def test_parse_time_non_datetime_input(self):
        """测试非字符串时间输入"""
        from src.rule_engine import parse_time
        from datetime import datetime
        dt = datetime(2024, 1, 15, 8, 30, 0)
        result = parse_time(dt)
        assert result is not None
        assert result.year == 2024


class TestEvaluateConditionAdditional:
    """补充测试 evaluate_condition 边界"""

    def test_evaluate_condition_empty_string_equals(self):
        """测试空字符串比较"""
        cond = Condition("field", ConditionOperator.EQUALS, "")
        data = {"field": ""}
        result = evaluate_condition(cond, data)
        assert result is True

        data = {"field": "value"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_none_equals(self):
        """测试 None 值比较"""
        cond = Condition("field", ConditionOperator.EQUALS, None)
        data = {"field": None}
        # 字段值为 None 时，比较结果是 False（因为 convert to string）
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_less_than_boundary(self):
        """测试 LESS_THAN 边界"""
        cond = Condition("amount", ConditionOperator.LESS_THAN, 1)
        data = {"amount": 0}
        assert evaluate_condition(cond, data) is True
        data = {"amount": 1}
        assert evaluate_condition(cond, data) is False
        data = {"amount": -1}
        assert evaluate_condition(cond, data) is True

    def test_evaluate_condition_greater_than_boundary(self):
        """测试 GREATER_THAN 边界"""
        cond = Condition("amount", ConditionOperator.GREATER_THAN, 0)
        data = {"amount": 1}
        assert evaluate_condition(cond, data) is True
        data = {"amount": 0}
        assert evaluate_condition(cond, data) is False
        data = {"amount": -1}
        assert evaluate_condition(cond, data) is False


class TestRuleEvaluatorEvidenceAdditional:
    """补充测试 RuleEvaluator._extract_evidence"""

    def test_extract_evidence_with_nested_or(self):
        """测试 OR 条件嵌套时的证据提取"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试规则",
            description="",
            condition={
                "type": "OR",
                "conditions": [
                    {"field_path": "diagnosis.0.name", "operator": "EQUALS", "value": "肺炎"},
                    {"field_path": "orders.$[order_type=antibiotic].drug_name", "operator": "EXISTS", "value": None}
                ]
            },
            severity="critical"
        )
        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "antibiotic", "drug_name": "阿莫西林"}]
        }
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True
        # 两个字段都应该被提取
        assert "diagnosis.0.name" in evidence
        assert "orders.$[order_type=antibiotic].drug_name" in evidence


class TestParseFieldPathEdgeCases:
    """测试 parse_field_path 边界情况"""

    def test_empty_field_path(self):
        """测试空字段路径"""
        data = {"patient_id": "P001"}
        result = parse_field_path("", data)
        # 空路径返回空列表（实现如此）
        assert result == []

    def test_none_data(self):
        """测试 None 数据"""
        result = parse_field_path("patient_id", None)
        assert result == []

    def test_filter_with_after(self):
        """测试 time-after 过滤表达式"""
        # 注意：实现中的 time after/before 过滤只支持比较两个时间字段，
        # 不支持直接与字符串时间比较。此处验证实现行为。
        data = {
            "orders": [
                {"start_time": "2024-06-01T10:00:00", "end_time": "2024-06-01T12:00:00", "drug_name": "阿莫西林"},
                {"start_time": "2024-06-05T10:00:00", "end_time": "2024-06-05T12:00:00", "drug_name": "头孢"}
            ]
        }
        # 过滤表达式验证：使用 reference 时间字段比较
        # orders.$[start_time after discharge_time] 需要 data 中有 discharge_time
        data_with_ref = {**data, "discharge_time": "2024-06-03T00:00:00"}
        result = parse_field_path("orders.$[start_time after discharge_time].drug_name", data_with_ref)
        assert "头孢" in result

    def test_filter_with_before(self):
        """测试 time-before 过滤表达式"""
        data = {
            "orders": [
                {"start_time": "2024-06-01T10:00:00", "end_time": "2024-06-01T12:00:00", "drug_name": "阿莫西林"},
                {"start_time": "2024-06-05T10:00:00", "end_time": "2024-06-05T12:00:00", "drug_name": "头孢"}
            ]
        }
        data_with_ref = {**data, "discharge_time": "2024-06-03T00:00:00"}
        result = parse_field_path("orders.$[start_time before discharge_time].drug_name", data_with_ref)
        assert "阿莫西林" in result

    def test_numeric_index_at_end_of_list(self):
        """测试列表末尾的数字索引"""
        data = {"diagnosis": [{"name": "肺炎"}, {"name": "支气管炎"}]}
        result = parse_field_path("diagnosis.1.name", data)
        assert result == ["支气管炎"]

    def test_numeric_index_out_of_range(self):
        """测试数字索引超出范围"""
        data = {"diagnosis": [{"name": "肺炎"}]}
        result = parse_field_path("diagnosis.5.name", data)
        assert result == []

    def test_filter_on_non_list(self):
        """测试对非列表字段应用过滤表达式"""
        data = {"patient_id": "P001"}
        result = parse_field_path("patient_id.$[type=x].name", data)
        assert result == []

    def test_nested_list_with_rest(self):
        """测试嵌套列表并继续解析"""
        data = {
            "visits": [
                {
                    "visit_id": "V001",
                    "diagnosis": [{"name": "肺炎"}]
                },
                {
                    "visit_id": "V002",
                    "diagnosis": [{"name": "支气管炎"}]
                }
            ]
        }
        result = parse_field_path("visits.0.diagnosis.0.name", data)
        assert result == ["肺炎"]

    def test_field_name_with_filter_expression(self):
        """测试字段名后面直接跟过滤表达式（无点号分隔）"""
        data = {
            "orders": [
                {"order_type": "antibiotic", "drug_name": "阿莫西林"},
                {"order_type": "lab", "drug_name": "血常规"}
            ]
        }
        result = parse_field_path("orders.$[order_type=antibiotic]", data)
        assert len(result) == 1
        assert result[0]["drug_name"] == "阿莫西林"


class TestGetNestedValue:
    """测试 get_nested_value 函数"""

    def test_get_nested_value_simple(self):
        """测试简单嵌套"""
        from src.rule_engine import get_nested_value
        data = {"patient_id": "P001"}
        result = get_nested_value(data, "patient_id")
        assert result == "P001"

    def test_get_nested_value_missing_key(self):
        """测试缺失的键"""
        from src.rule_engine import get_nested_value
        data = {"patient_id": "P001"}
        result = get_nested_value(data, "nonexistent")
        assert result is None

    def test_get_nested_value_deeply_nested(self):
        """测试深度嵌套"""
        from src.rule_engine import get_nested_value
        data = {
            "level1": {
                "level2": {
                    "level3": "value"
                }
            }
        }
        result = get_nested_value(data, "level1.level2.level3")
        assert result == "value"

    def test_get_nested_value_with_list(self):
        """测试列表中的嵌套值"""
        from src.rule_engine import get_nested_value
        data = {
            "items": [
                {"name": "item1"},
                {"name": "item2"}
            ]
        }
        result = get_nested_value(data, "items.name")
        assert result == ["item1", "item2"]


class TestCompareTimes:
    """测试 compare_times 函数"""

    def test_compare_times_invalid_format(self):
        """测试无效时间格式"""
        from src.rule_engine import compare_times
        # 无效时间格式应返回 False
        result = compare_times("not-a-time", "2024-01-01", "after")
        assert result is False

    def test_compare_times_none_values(self):
        """测试 None 时间值"""
        from src.rule_engine import compare_times
        result = compare_times(None, "2024-01-01", "after")
        assert result is False

    def test_compare_times_invalid_operator(self):
        """测试无效比较操作符"""
        from src.rule_engine import compare_times
        result = compare_times("2024-01-02", "2024-01-01", "invalid")
        assert result is False


class TestParseTime:
    """测试 parse_time 函数"""

    def test_parse_time_various_formats(self):
        """测试各种时间格式解析"""
        from src.rule_engine import parse_time
        # ISO 格式
        t = parse_time("2024-01-15T08:30:00")
        assert t is not None
        assert t.year == 2024
        assert t.month == 1
        assert t.day == 15

        # 带空格的格式
        t = parse_time("2024-01-15 08:30:00")
        assert t is not None

        # 斜杠格式
        t = parse_time("2024/01/15 08:30:00")
        assert t is not None

        # 仅日期
        t = parse_time("2024-01-15")
        assert t is not None

        # 仅日期斜杠
        t = parse_time("2024/01/15")
        assert t is not None

    def test_parse_time_invalid_format(self):
        """测试无效时间格式"""
        from src.rule_engine import parse_time
        result = parse_time("not-a-date")
        assert result is None

    def test_parse_time_none(self):
        """测试 None 输入"""
        from src.rule_engine import parse_time
        result = parse_time(None)
        assert result is None

    def test_parse_time_empty_string(self):
        """测试空字符串"""
        from src.rule_engine import parse_time
        result = parse_time("")
        assert result is None

    def test_parse_time_whitespace(self):
        """测试空白字符串"""
        from src.rule_engine import parse_time
        result = parse_time("   ")
        assert result is None


class TestEvaluateConditionEdgeCases:
    """测试 evaluate_condition 边界情况"""

    def test_evaluate_condition_field_value_none(self):
        """测试字段值为 None 的情况"""
        cond = Condition("some_field", ConditionOperator.EQUALS, "value")
        data = {"some_field": None}
        # 当字段存在但值为 None 时，某些操作符应返回 False
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_field_missing(self):
        """测试字段缺失的情况"""
        cond = Condition("missing_field", ConditionOperator.EQUALS, "value")
        data = {"other_field": "something"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_exists_on_none_value(self):
        """测试 EXISTS 对 None 值字段（字段存在但值为None时，EXISTS返回False）"""
        cond = Condition("some_field", ConditionOperator.EXISTS, None)
        data = {"some_field": None}
        # 字段存在但值为 None，EXISTS 返回 False（值是None，不是字段不存在）
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_exists_on_actual_value(self):
        """测试 EXISTS 对有实际值的字段"""
        cond = Condition("some_field", ConditionOperator.EXISTS, None)
        data = {"some_field": "some_value"}
        result = evaluate_condition(cond, data)
        assert result is True

    def test_evaluate_condition_not_exists_on_none_value(self):
        """测试 NOT_EXISTS 对 None 值字段（字段存在但值为None时，NOT_EXISTS返回True）"""
        cond = Condition("some_field", ConditionOperator.NOT_EXISTS, None)
        data = {"some_field": None}
        # 字段存在但值为 None，NOT_EXISTS 返回 True
        result = evaluate_condition(cond, data)
        assert result is True

    def test_evaluate_condition_not_exists_on_present_value(self):
        """测试 NOT_EXISTS 对有值的字段"""
        cond = Condition("some_field", ConditionOperator.NOT_EXISTS, None)
        data = {"some_field": "some_value"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_before_invalid_expected(self):
        """测试 BEFORE 操作符期望值为非字符串"""
        cond = Condition("admission_time", ConditionOperator.BEFORE, 123)  # 期望字符串
        data = {"admission_time": "2024-01-15T08:00:00"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_after_invalid_expected(self):
        """测试 AFTER 操作符期望值为非字符串"""
        cond = Condition("admission_time", ConditionOperator.AFTER, None)
        data = {"admission_time": "2024-01-15T08:00:00"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_greater_than_non_numeric(self):
        """测试 GREATER_THAN 操作符处理非数值"""
        cond = Condition("amount", ConditionOperator.GREATER_THAN, 5)
        data = {"amount": "not_a_number"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_less_than_non_numeric(self):
        """测试 LESS_THAN 操作符处理非数值"""
        cond = Condition("amount", ConditionOperator.LESS_THAN, 5)
        data = {"amount": "not_a_number"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_not_equals_with_empty_list(self):
        """测试 NOT_EQUALS 操作符与空列表比较"""
        cond = Condition("orders", ConditionOperator.NOT_EQUALS, [])
        data = {"orders": []}
        # 空列表 == 空列表，NOT_EQUALS 应返回 False
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_not_equals_different(self):
        """测试 NOT_EQUALS 操作符不同值"""
        cond = Condition("patient_id", ConditionOperator.NOT_EQUALS, "P001")
        data = {"patient_id": "P002"}
        result = evaluate_condition(cond, data)
        assert result is True

    def test_evaluate_condition_in_list(self):
        """测试 IN_LIST 操作符"""
        cond = Condition("status", ConditionOperator.IN_LIST, ["active", "pending"])
        data = {"status": "active"}
        result = evaluate_condition(cond, data)
        assert result is True

        data = {"status": "unknown"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_not_in_list(self):
        """测试 NOT_IN_LIST 操作符"""
        cond = Condition("status", ConditionOperator.NOT_IN_LIST, ["active", "pending"])
        data = {"status": "completed"}
        result = evaluate_condition(cond, data)
        assert result is True

        data = {"status": "active"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_before_with_valid_times(self):
        """测试 BEFORE 操作符有效时间比较"""
        cond = Condition("admission_time", ConditionOperator.BEFORE, "2024-01-20T00:00:00")
        data = {"admission_time": "2024-01-15T08:30:00"}
        result = evaluate_condition(cond, data)
        assert result is True

        data = {"admission_time": "2024-01-25T08:30:00"}
        result = evaluate_condition(cond, data)
        assert result is False

    def test_evaluate_condition_after_with_valid_times(self):
        """测试 AFTER 操作符有效时间比较"""
        cond = Condition("discharge_time", ConditionOperator.AFTER, "2024-01-10T00:00:00")
        data = {"discharge_time": "2024-01-15T14:00:00"}
        result = evaluate_condition(cond, data)
        assert result is True

        data = {"discharge_time": "2024-01-05T14:00:00"}
        result = evaluate_condition(cond, data)
        assert result is False


class TestEvaluateRuleConditionMixedLogic:
    """测试 AND+OR+NOT 混合表达式"""

    def test_mixed_and_or_condition(self):
        """测试 AND 内含 OR 的混合表达式"""
        rule_cond = RuleCondition(
            condition_type="AND",
            conditions=[
                RuleCondition(
                    condition_type="OR",
                    conditions=[
                        RuleCondition(condition_type="condition", field_path="diagnosis.0.name", operator="EQUALS", value="肺炎"),
                        RuleCondition(condition_type="condition", field_path="diagnosis.0.name", operator="EQUALS", value="支气管炎")
                    ]
                ),
                RuleCondition(condition_type="condition", field_path="orders.$[order_type=antibiotic].order_id", operator="EXISTS", value=None)
            ]
        )
        data = {
            "diagnosis": [{"name": "感冒"}],  # 既不是肺炎也不是支气管炎
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}]
        }
        # 外层 AND：OR条件不满足（感冒不是肺炎也不是支气管炎）
        assert evaluate_rule_condition(rule_cond, data) is False

        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "lab", "order_id": "ORD002"}]  # 无抗生素
        }
        # 外层 AND：OR满足但抗生素不存在
        assert evaluate_rule_condition(rule_cond, data) is False

        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}]
        }
        # 外层 AND：两者都满足
        assert evaluate_rule_condition(rule_cond, data) is True

    def test_mixed_or_and_not_condition(self):
        """测试 OR 内含 AND 和 NOT 的混合表达式"""
        rule_cond = RuleCondition(
            condition_type="OR",
            conditions=[
                RuleCondition(
                    condition_type="AND",
                    conditions=[
                        RuleCondition(condition_type="condition", field_path="diagnosis.0.name", operator="EQUALS", value="肺炎"),
                        RuleCondition(condition_type="condition", field_path="orders.$[order_type=antibiotic].order_id", operator="EXISTS", value=None)
                    ]
                ),
                RuleCondition(
                    condition_type="NOT",
                    condition=RuleCondition(condition_type="condition", field_path="surgery_records", operator="EQUALS", value=[])
                )
            ]
        )
        # 场景1：有肺炎+抗生素，OR第一个条件满足
        data1 = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}],
            "surgery_records": [{"surgery_name": "手术"}]  # 有手术
        }
        assert evaluate_rule_condition(rule_cond, data1) is True

        # 场景2：无肺炎+抗生素，但有手术记录（NOT条件满足）
        data2 = {
            "diagnosis": [{"name": "感冒"}],
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}],
            "surgery_records": [{"surgery_name": "手术"}]
        }
        assert evaluate_rule_condition(rule_cond, data2) is True

        # 场景3：无肺炎+抗生素，无手术（两个条件都不满足）
        data3 = {
            "diagnosis": [{"name": "感冒"}],
            "orders": [{"order_type": "antibiotic", "order_id": "ORD001"}],
            "surgery_records": []
        }
        assert evaluate_rule_condition(rule_cond, data3) is False

    def test_triple_nested_not_and_or(self):
        """测试三层嵌套：NOT(AND(OR))"""
        rule_cond = RuleCondition(
            condition_type="NOT",
            condition=RuleCondition(
                condition_type="AND",
                conditions=[
                    RuleCondition(
                        condition_type="OR",
                        conditions=[
                            RuleCondition(condition_type="condition", field_path="a", operator="EQUALS", value="x"),
                            RuleCondition(condition_type="condition", field_path="b", operator="EQUALS", value="y")
                        ]
                    ),
                    RuleCondition(condition_type="condition", field_path="c", operator="EQUALS", value="z")
                ]
            )
        )
        # 满足 AND 条件 → NOT 返回 False
        data = {"a": "x", "b": "n", "c": "z"}
        assert evaluate_rule_condition(rule_cond, data) is False

        # 不满足 AND 条件 → NOT 返回 True
        data = {"a": "other", "b": "other", "c": "z"}
        assert evaluate_rule_condition(rule_cond, data) is True


class TestRuleEvaluatorExtractEvidence:
    """测试 RuleEvaluator._extract_evidence"""

    def test_extract_evidence_simple(self):
        """测试简单条件的证据提取"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试规则",
            description="",
            condition={"field_path": "diagnosis.0.name", "operator": "EQUALS", "value": "肺炎"},
            severity="critical"
        )
        data = {"diagnosis": [{"name": "肺炎"}]}
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True
        assert "diagnosis.0.name" in evidence

    def test_extract_evidence_complex_condition(self):
        """测试复合条件的证据提取"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试规则",
            description="",
            condition={
                "type": "AND",
                "conditions": [
                    {"field_path": "diagnosis.0.name", "operator": "EQUALS", "value": "肺炎"},
                    {"field_path": "orders.$[order_type=antibiotic].drug_name", "operator": "EXISTS", "value": None}
                ]
            },
            severity="critical"
        )
        data = {
            "diagnosis": [{"name": "肺炎"}],
            "orders": [{"order_type": "antibiotic", "drug_name": "阿莫西林"}]
        }
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True
        assert "diagnosis.0.name" in evidence
        assert "orders.$[order_type=antibiotic].drug_name" in evidence

    def test_extract_evidence_not_condition(self):
        """测试 NOT 条件的证据提取"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试规则",
            description="",
            condition={
                "type": "NOT",
                "condition": {"field_path": "diagnosis.0.name", "operator": "EQUALS", "value": "测试"}
            },
            severity="critical"
        )
        data = {"diagnosis": [{"name": "肺炎"}]}
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True  # NOT "测试" = True
        assert "diagnosis.0.name" in evidence

    def test_extract_evidence_no_match(self):
        """测试条件不匹配时无证据"""
        evaluator = RuleEvaluator()
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试规则",
            description="",
            condition={"field_path": "diagnosis.0.name", "operator": "EQUALS", "value": "肺炎"},
            severity="critical"
        )
        data = {"diagnosis": [{"name": "支气管炎"}]}
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is False
        assert evidence == {}


class TestParseFieldPathFilterEdge:
    """测试 parse_field_path 过滤表达式边界情况（补充覆盖率）"""

    def test_filter_no_matching_pattern(self):
        """测试过滤表达式无匹配模式（line 236）"""
        # 当过滤表达式不包含 contains/after/before/= 时，filter_condition 为 None
        # 此时所有项都会 matched=True
        data = {
            "items": [
                {"type": "A", "name": "item1"},
                {"type": "B", "name": "item2"}
            ]
        }
        # 使用一个无意义的过滤表达式（既不是 contains/after/before 也不是 key=value）
        # 在 parse_filter 中，else 分支返回 (expr.strip(), None)
        result = parse_field_path("items.$[xyz].name", data)
        # xyz 不匹配任何已知模式，所以 filter_condition=None，所有项都 matched=True
        assert len(result) == 2

    def test_filter_on_non_dict_list_item(self):
        """测试列表包含非字典项时的过滤（line 248-266）"""
        # 当列表项不是 dict 时，matched 保持 False（不会进入 elif 分支）
        data = {
            "values": [1, 2, 3, "string", {"name": "obj"}]
        }
        result = parse_field_path("values.$[type=x]", data)
        # 非字典项不会匹配任何过滤条件
        assert result == []

    def test_filter_time_after_with_invalid_ref_time(self):
        """测试 time-after 过滤但参照时间无效（line 254-260）"""
        data = {
            "orders": [
                {"start_time": "2024-06-01T10:00:00"},
                {"start_time": "2024-06-05T10:00:00"}
            ],
            "discharge_time": None  # 无效的参照时间
        }
        result = parse_field_path("orders.$[start_time after discharge_time].start_time", data)
        # 参照时间为 None，compare_times 返回 False
        assert result == []

    def test_filter_time_before_with_invalid_ref_time(self):
        """测试 time-before 过滤但参照时间无效"""
        data = {
            "orders": [
                {"start_time": "2024-06-01T10:00:00"}
            ],
            "discharge_time": "invalid-time"
        }
        result = parse_field_path("orders.$[start_time before discharge_time].start_time", data)
        assert result == []

    def test_numeric_index_followed_by_nested_path(self):
        """测试数字索引后跟嵌套路径（line 317-324）"""
        # 当 rest 不以 $ 或数字开头时，数字被当作字段名处理
        # 正确用法：diagnosis.0.name（先用数字索引，再用.name嵌套）
        data = {"diagnosis": [{"name": "肺炎"}, {"name": "支气管炎"}]}
        result = parse_field_path("diagnosis.0.name", data)
        assert result == ["肺炎"]

    def test_numeric_index_direct_list_access(self):
        """测试数字索引直接访问列表元素（line 317-324）"""
        # 访问嵌套在 dict 内部的列表
        data = {
            "visits": [
                {"visit_id": "V001", "diagnosis": [{"name": "肺炎"}]},
                {"visit_id": "V002", "diagnosis": [{"name": "支气管炎"}]}
            ]
        }
        result = parse_field_path("visits.0.diagnosis.0.name", data)
        assert result == ["肺炎"]

    def test_list_field_rest_not_filter_or_digit(self):
        """测试列表字段后跟非过滤/数字路径（line 339-343）"""
        data = {
            "departments": [
                {"name": "内科", "doctors": [{"name": "张医生"}, {"name": "王医生"}]},
                {"name": "外科", "doctors": [{"name": "李医生"}]}
            ]
        }
        # rest="doctors.name" 不是以 $[ 或数字开头，所以走 for 循环
        result = parse_field_path("departments.doctors.name", data)
        assert "张医生" in result
        assert "王医生" in result
        assert "李医生" in result

    def test_field_path_current_not_dict(self):
        """测试字段存在但对应值不是字典（line 344）"""
        data = {"patient_name": "张三", "age": 30}
        # patient_name 是字符串，不能继续解析 "name"
        result = parse_field_path("patient_name.name", data)
        assert result == []

    def test_has_filter_field_not_list(self):
        """测试 has_filter 分支但字段值不是列表（line 295-315）"""
        data = {"count": 5, "tags": "not_a_list"}
        # tags 是字符串不是列表
        result = parse_field_path("tags.$[type=x].name", data)
        assert result == []


class TestGetNestedValueScalar:
    """测试 get_nested_value 处理标量值（line 388）"""

    def test_nested_value_on_scalar(self):
        """测试在标量值上继续嵌套查询（line 388）"""
        from src.rule_engine import get_nested_value
        data = {"level1": "scalar_value"}
        # 尝试在字符串上继续查询 level2
        result = get_nested_value(data, "level1.level2")
        assert result is None

    def test_nested_value_list_non_dict_item(self):
        """测试列表中包含非字典项（line 373-383）"""
        from src.rule_engine import get_nested_value
        data = {"items": ["string", 123, {"name": "obj"}]}
        result = get_nested_value(data, "items.name")
        # 只应返回 "obj" 的 name
        assert result is None or "obj" in str(result)


class TestEvaluateConditionEmptyListBranch:
    """测试 evaluate_condition 空列表分支（line 507）"""

    def test_empty_list_with_unknown_operator(self):
        """测试字段为空列表且操作符不是 EQUALS/NOT_EQUALS（line 507）"""
        cond = Condition("orders", ConditionOperator.EXISTS, None)
        data = {"orders": []}
        # orders 是空列表，EXISTS 返回 False
        result = evaluate_condition(cond, data)
        assert result is False

    def test_empty_list_CONTAINS(self):
        """测试空列表字段使用 CONTAINS"""
        cond = Condition("orders", ConditionOperator.CONTAINS, "test")
        data = {"orders": []}
        result = evaluate_condition(cond, data)
        assert result is False


class TestEvaluateConditionBeforeAfterException:
    """测试 BEFORE/AFTER 异常处理（line 523-524, 532-533）"""

    def test_before_parse_time_exception(self):
        """测试 BEFORE 操作符 parse_time 抛出异常"""
        # 当 parse_time 内部抛出异常时，except 分支返回 False
        # 这通过无效时间格式已经覆盖，但再加一个边界
        cond = Condition("admission_time", ConditionOperator.BEFORE, "2024-01-20")
        data = {"admission_time": "valid-date"}
        result = evaluate_condition(cond, data)
        # 字段值不是有效时间格式，parse_time 返回 None，比较结果 False
        assert result is False

    def test_after_parse_time_exception(self):
        """测试 AFTER 操作符 parse_time 抛出异常"""
        cond = Condition("discharge_time", ConditionOperator.AFTER, "2024-01-20")
        data = {"discharge_time": "also-valid"}
        result = evaluate_condition(cond, data)
        assert result is False


class TestRuleEvaluatorEvidenceRuleConditionType:
    """测试 RuleEvaluator._extract_evidence 的 isinstance 分支（line 616-619）"""

    def test_extract_evidence_with_rule_condition_instance(self):
        """验证 rule.condition 始终是 RuleCondition 实例（line 616）"""
        # MutualExclusionRule 构造时 condition 会被转换为 RuleCondition
        # 因此 isinstance 检查始终为 True
        evaluator = RuleEvaluator()
        rc = RuleCondition(
            condition_type="condition",
            field_path="diagnosis.0.name",
            operator=ConditionOperator.EQUALS,
            value="肺炎"
        )
        rule = MutualExclusionRule(
            rule_id="Rule-TEST",
            name="测试",
            description="",
            condition=rc,
            severity="critical"
        )
        data = {"diagnosis": [{"name": "肺炎"}]}
        matched, evidence = evaluator.evaluate_rule(rule, data)
        assert matched is True
        # isinstance(rule.condition, RuleCondition) 为 True，证据被提取
        assert "diagnosis.0.name" in evidence


class TestEvaluateAllRulesEdgeCases:
    """测试 evaluate_all_rules 边界情况"""

    def test_evaluate_all_rules_empty_rules(self):
        """测试空规则列表"""
        evaluator = RuleEvaluator()
        data = {"diagnosis": [{"name": "肺炎"}]}
        results = evaluator.evaluate_all_rules([], data)
        assert results == []

    def test_evaluate_all_rules_no_match(self):
        """测试所有规则都不匹配"""
        evaluator = RuleEvaluator()
        rules = [
            MutualExclusionRule(
                rule_id="Rule-001",
                name="规则1",
                description="",
                condition={"field_path": "nonexistent1", "operator": "EXISTS", "value": None},
                severity="critical"
            ),
            MutualExclusionRule(
                rule_id="Rule-002",
                name="规则2",
                description="",
                condition={"field_path": "nonexistent2", "operator": "EXISTS", "value": None},
                severity="warning"
            )
        ]
        data = {"diagnosis": [{"name": "肺炎"}]}
        results = evaluator.evaluate_all_rules(rules, data)
        assert results == []

    def test_evaluate_all_rules_partial_match(self):
        """测试部分规则匹配"""
        evaluator = RuleEvaluator()
        rules = [
            MutualExclusionRule(
                rule_id="Rule-001",
                name="规则1",
                description="",
                condition={"field_path": "diagnosis.0.name", "operator": "EXISTS", "value": None},
                severity="critical"
            ),
            MutualExclusionRule(
                rule_id="Rule-002",
                name="规则2",
                description="",
                condition={"field_path": "nonexistent", "operator": "EXISTS", "value": None},
                severity="warning"
            )
        ]
        data = {"diagnosis": [{"name": "肺炎"}]}
        results = evaluator.evaluate_all_rules(rules, data)
        assert len(results) == 1
        assert results[0]["rule_id"] == "Rule-001"
        assert results[0]["recommendation"] == ""  # 默认值
