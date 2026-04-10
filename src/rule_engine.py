# 规则引擎核心类
import re
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union


class ConditionOperator(Enum):
    """条件操作符枚举"""
    EQUALS = "EQUALS"
    NOT_EQUALS = "NOT_EQUALS"
    CONTAINS = "CONTAINS"
    NOT_CONTAINS = "NOT_CONTAINS"
    BEFORE = "BEFORE"
    AFTER = "AFTER"
    EXISTS = "EXISTS"
    NOT_EXISTS = "NOT_EXISTS"
    GREATER_THAN = "GREATER_THAN"
    LESS_THAN = "LESS_THAN"
    IN_LIST = "IN_LIST"
    NOT_IN_LIST = "NOT_IN_LIST"


class Condition:
    """单条件定义

    Attributes:
        field_path: 字段路径，支持嵌套和过滤表达式
                   如 diagnosis.0.name 或 orders.$[type=antibiotic].drug_name
        operator: 条件操作符
        value: 比较值
    """

    def __init__(
        self,
        field_path: str,
        operator: Union[str, ConditionOperator],
        value: Any = None
    ):
        self.field_path = field_path
        self.operator = ConditionOperator(operator) if isinstance(operator, str) else operator
        self.value = value

    def __repr__(self) -> str:
        return f"Condition(field_path={self.field_path!r}, operator={self.operator.value}, value={self.value!r})"


class RuleCondition:
    """复合条件节点，支持 AND/OR/NOT 逻辑组合

    支持三种类型:
    - 单条件: 直接包含 field_path, operator, value
    - AND/OR: 包含 type (AND/OR) 和 conditions 列表
    - NOT: 包含 type (NOT) 和单个 condition
    """

    def __init__(
        self,
        condition_type: str,
        conditions: Optional[List["RuleCondition"]] = None,
        condition: Optional["RuleCondition"] = None,
        field_path: Optional[str] = None,
        operator: Optional[Union[str, ConditionOperator]] = None,
        value: Any = None
    ):
        self.type = condition_type  # "AND", "OR", "NOT", or "condition"

        if condition_type in ("AND", "OR"):
            self.conditions = conditions or []
        elif condition_type == "NOT":
            self.condition = condition
        else:
            # 单条件
            self.field_path = field_path
            self.operator = ConditionOperator(operator) if isinstance(operator, str) else operator
            self.value = value
            self.conditions = None
            self.condition = None

    def __repr__(self) -> str:
        if self.type in ("AND", "OR"):
            return f"RuleCondition(type={self.type}, conditions={self.conditions!r})"
        elif self.type == "NOT":
            return f"RuleCondition(type=NOT, condition={self.condition!r})"
        else:
            return f"RuleCondition(field_path={self.field_path!r}, operator={self.operator.value if self.operator else None}, value={self.value!r})"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RuleCondition":
        """从字典创建 RuleCondition

        Args:
            data: 规则条件字典

        Returns:
            RuleCondition 实例
        """
        # 如果没有 type 字段，说明是单条件
        if "type" not in data:
            if "field_path" not in data:
                raise ValueError("条件缺少 field_path 字段")
            if "operator" not in data:
                raise ValueError("条件缺少 operator 字段")
            return cls(
                condition_type="condition",
                field_path=data["field_path"],
                operator=data["operator"],
                value=data.get("value")
            )

        condition_type = data["type"]

        if condition_type in ("AND", "OR"):
            if "conditions" not in data:
                raise ValueError(f"{condition_type} 条件缺少 conditions 字段")
            return cls(
                condition_type=condition_type,
                conditions=[cls.from_dict(c) for c in data["conditions"]]
            )
        elif condition_type == "NOT":
            if "condition" not in data:
                raise ValueError("NOT 条件缺少 condition 字段")
            return cls(
                condition_type=condition_type,
                condition=cls.from_dict(data["condition"])
            )
        else:
            # 未知 type，尝试作为单条件处理
            if "field_path" not in data:
                raise ValueError(f"未知条件类型: {condition_type}，缺少 field_path")
            if "operator" not in data:
                raise ValueError(f"未知条件类型: {condition_type}，缺少 operator")
            return cls(
                condition_type="condition",
                field_path=data["field_path"],
                operator=data["operator"],
                value=data.get("value")
            )


class MutualExclusionRule:
    """互斥规则定义

    Attributes:
        rule_id: 规则唯一标识，格式：Rule-XXX
        name: 规则名称
        description: 规则描述
        condition: 规则条件（RuleCondition）
        action: 触发动作：flag, block, warn
        severity: 严重程度：critical, warning, info
        recommendation: 整改建议
    """

    def __init__(
        self,
        rule_id: str,
        name: str,
        description: str,
        condition: Union[Dict, RuleCondition],
        action: str = "flag",
        severity: str = "warning",
        recommendation: str = ""
    ):
        self.rule_id = rule_id
        self.name = name
        self.description = description
        self.action = action
        self.severity = severity
        self.recommendation = recommendation

        # 处理条件：可以是字典或 RuleCondition 实例
        if isinstance(condition, dict):
            self.condition = RuleCondition.from_dict(condition)
        else:
            self.condition = condition

    def __repr__(self) -> str:
        return f"MutualExclusionRule(rule_id={self.rule_id!r}, name={self.name!r}, severity={self.severity!r})"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MutualExclusionRule":
        """从字典创建 MutualExclusionRule

        Args:
            data: 规则字典

        Returns:
            MutualExclusionRule 实例
        """
        return cls(
            rule_id=data["rule_id"],
            name=data["name"],
            description=data["description"],
            condition=data["condition"],
            action=data.get("action", "flag"),
            severity=data.get("severity", "warning"),
            recommendation=data.get("recommendation", "")
        )


def parse_field_path(field_path: str, data: Dict[str, Any]) -> List[Any]:
    """解析字段路径，支持嵌套路径和过滤表达式

    支持的路径语法:
    - 简单嵌套: diagnosis.0.name
    - 过滤表达式: orders.$[type=antibiotic].drug_name
    - 条件过滤: orders.$[order_type=antibiotic]
    - 时间比较过滤: orders.$[start_time after discharge_time]

    Args:
        field_path: 字段路径字符串
        data: 病历数据字典

    Returns:
        匹配的值列表
    """
    if not field_path or not data:
        return []

    # 辅助函数：解析过滤表达式
    def parse_filter(expr: str) -> Tuple[Optional[str], Optional[Tuple[str, str]]]:
        """解析过滤表达式，返回 (base_field, (filter_type, filter_value))"""
        if " contains " in expr:
            parts = expr.split(" contains ", 1)
            return parts[0].strip(), ("contains", parts[1].strip())
        elif " after " in expr:
            parts = expr.split(" after ", 1)
            return parts[0].strip(), ("after", parts[1].strip())
        elif " before " in expr:
            parts = expr.split(" before ", 1)
            return parts[0].strip(), ("before", parts[1].strip())
        elif "=" in expr:
            parts = expr.split("=", 1)
            return parts[0].strip(), ("equals", parts[1].strip())
        else:
            return expr.strip(), None

    # 辅助函数：处理过滤表达式
    def handle_filter(base_list: List, filter_expr: str, rest: Optional[str]) -> List[Any]:
        """处理过滤表达式，返回匹配的结果"""
        base_field, filter_condition = parse_filter(filter_expr)

        results = []
        for item in base_list:
            matched = False
            if filter_condition is None:
                matched = True
            elif isinstance(item, dict):
                ftype, fval = filter_condition
                if ftype == "equals":
                    matched = any(str(item.get(k)) == fval for k in item.keys())
                elif ftype == "contains":
                    matched = any(fval in str(v) for v in item.values())
                elif ftype in ("after", "before"):
                    time_keys = [k for k in item.keys() if "time" in k.lower()]
                    if time_keys:
                        item_time = item.get(time_keys[0])
                        ref_time = get_field_value(fval, data)
                        if item_time and ref_time:
                            matched = compare_times(item_time, ref_time, ftype)

            if matched:
                if not rest:
                    results.append(item)
                elif isinstance(item, dict):
                    results.extend(parse_field_path(rest, item))
        return results

    # 递归解析路径
    def _parse(path: str, current_data: Any) -> List[Any]:
        if not path:
            return [current_data] if current_data is not None else []

        # 找到下一个 "." 的位置
        dot_pos = path.find(".")
        if dot_pos == -1:
            dot_pos = len(path)

        part = path[:dot_pos]
        rest = path[dot_pos + 1:] if dot_pos < len(path) else None

        # 检查是否有过滤表达式
        has_filter = "$[" in part

        # 处理过滤表达式
        if part.startswith("$[") and "]" in part:
            bracket_end = part.index("]")
            filter_expr = part[2:bracket_end]
            if isinstance(current_data, list):
                return handle_filter(current_data, filter_expr, rest)
            return []

        # 处理字段名（可能是字段+过滤表达式的组合）
        if has_filter:
            filter_start = part.index("$[")
            field_name = part[:filter_start]
            filter_part = part[filter_start:]
            bracket_end = filter_part.index("]")
            filter_expr = filter_part[2:bracket_end]
            rest_with_field = filter_part[bracket_end + 1:]
            if rest_with_field.startswith("."):
                rest_with_field = rest_with_field[1:]
            # 合并 rest
            if rest_with_field and rest:
                new_rest = rest_with_field + "." + rest
            elif rest_with_field:
                new_rest = rest_with_field
            else:
                new_rest = rest

            if isinstance(current_data, dict) and field_name in current_data:
                field_value = current_data[field_name]
                if isinstance(field_value, list):
                    return handle_filter(field_value, filter_expr, new_rest)
            return []

        # 处理数字索引
        if part.isdigit():
            idx = int(part)
            if isinstance(current_data, list) and 0 <= idx < len(current_data):
                if rest:
                    return _parse(rest, current_data[idx])
                return [current_data[idx]]
            return []

        # 处理普通字段名
        if isinstance(current_data, dict) and part in current_data:
            current = current_data[part]
            if not rest:
                return [current] if not isinstance(current, list) else current
            if isinstance(current, list):
                # 检查 rest 是否以过滤表达式或数字索引开头
                rest_dot = rest.find(".") if rest else -1
                first_rest = rest[:rest_dot] if rest_dot != -1 else rest
                if rest.startswith("$[") or (rest_dot != -1 and first_rest.isdigit()):
                    # 直接对整个列表应用 rest
                    return _parse(rest, current)
                # 否则对每个元素应用 rest
                results = []
                for item in current:
                    if isinstance(item, dict):
                        results.extend(_parse(rest, item))
                return results
            return _parse(rest, current) if isinstance(current, dict) else []

        return []

    return _parse(field_path, data)


def get_nested_value(data: Dict[str, Any], path: str) -> Any:
    """获取嵌套字段值

    Args:
        data: 数据字典
        path: 字段路径

    Returns:
        字段值
    """
    parts = path.split(".", 1)
    current = parts[0]
    remaining = parts[1] if len(parts) > 1 else None

    if current not in data:
        return None

    value = data[current]

    if remaining is None:
        return value

    if isinstance(value, list):
        results = []
        for item in value:
            if isinstance(item, dict):
                result = get_nested_value(item, remaining)
                if result is not None:
                    if isinstance(result, list):
                        results.extend(result)
                    else:
                        results.append(result)
        return results if results else None

    if isinstance(value, dict):
        return get_nested_value(value, remaining)

    return None


def get_field_value(field_path: str, data: Dict[str, Any]) -> Any:
    """获取单个字段值（不返回列表）

    Args:
        field_path: 字段路径
        data: 数据字典

    Returns:
        字段值或 None
    """
    values = parse_field_path(field_path, data)
    return values[0] if values else None


def compare_times(time1_str: str, time2_str: str, operator: str) -> bool:
    """比较两个时间字符串

    Args:
        time1_str: 第一个时间字符串
        time2_str: 第二个时间字符串
        operator: 比较操作符 "after" 或 "before"

    Returns:
        比较结果
    """
    try:
        # 尝试解析 ISO8601 格式
        t1 = parse_time(time1_str)
        t2 = parse_time(time2_str)

        if t1 is None or t2 is None:
            return False

        if operator == "after":
            return t1 > t2
        elif operator == "before":
            return t1 < t2
    except Exception:
        return False
    return False


def parse_time(time_str: Union[str, datetime]) -> Optional[datetime]:
    """解析时间字符串为 datetime

    Args:
        time_str: 时间字符串

    Returns:
        datetime 对象或 None
    """
    if isinstance(time_str, datetime):
        return time_str

    if not isinstance(time_str, str):
        return None

    time_str = time_str.strip()
    if not time_str:
        return None

    formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d",
        "%Y/%m/%d",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(time_str, fmt)
        except ValueError:
            continue

    return None


def evaluate_condition(condition: Condition, emr_data: Dict[str, Any]) -> bool:
    """求值单条件

    Args:
        condition: 条件对象
        emr_data: 病历数据

    Returns:
        条件是否匹配
    """
    field_values = parse_field_path(condition.field_path, emr_data)
    op = condition.operator
    expected_value = condition.value

    # 处理 EXISTS 和 NOT_EXISTS
    if op == ConditionOperator.EXISTS:
        return len(field_values) > 0 and field_values[0] is not None
    elif op == ConditionOperator.NOT_EXISTS:
        return len(field_values) == 0 or field_values[0] is None

    # 如果字段不存在或为None
    if field_values is None or (len(field_values) == 1 and field_values[0] is None):
        if op == ConditionOperator.NOT_EQUALS:
            return expected_value is not None and expected_value != []
        return False

    # 获取第一个值进行比较
    field_value = field_values[0] if field_values else None

    # 如果字段存在但为空列表
    if field_value is None and field_values == []:
        # 字段存在且值为空列表（field_values == [] 表示返回了空列表）
        if op == ConditionOperator.EQUALS:
            # 空列表 == 空列表
            return expected_value == [] or expected_value is None
        elif op == ConditionOperator.NOT_EQUALS:
            # 空列表 != 非空列表
            return expected_value != [] and expected_value is not None
        return False

    # 处理列表操作
    if op == ConditionOperator.IN_LIST:
        return field_value in expected_value
    elif op == ConditionOperator.NOT_IN_LIST:
        return field_value not in expected_value

    # 处理 BEFORE 和 AFTER（时间比较）
    if op == ConditionOperator.BEFORE:
        if not isinstance(expected_value, str):
            return False
        try:
            t1 = parse_time(field_value)
            t2 = parse_time(expected_value)
            return t1 is not None and t2 is not None and t1 < t2
        except Exception:
            return False
    elif op == ConditionOperator.AFTER:
        if not isinstance(expected_value, str):
            return False
        try:
            t1 = parse_time(field_value)
            t2 = parse_time(expected_value)
            return t1 is not None and t2 is not None and t1 > t2
        except Exception:
            return False

    # 处理数值比较
    if op == ConditionOperator.GREATER_THAN:
        try:
            num_field = float(field_value) if field_value is not None else None
            num_expected = float(expected_value) if expected_value is not None else None
            return num_field is not None and num_expected is not None and num_field > num_expected
        except (ValueError, TypeError):
            return False
    elif op == ConditionOperator.LESS_THAN:
        try:
            num_field = float(field_value) if field_value is not None else None
            num_expected = float(expected_value) if expected_value is not None else None
            return num_field is not None and num_expected is not None and num_field < num_expected
        except (ValueError, TypeError):
            return False

    # 处理字符串比较
    field_str = str(field_value) if field_value is not None else ""
    expected_str = str(expected_value) if expected_value is not None else ""

    if op == ConditionOperator.EQUALS:
        return field_str == expected_str
    elif op == ConditionOperator.NOT_EQUALS:
        return field_str != expected_str
    elif op == ConditionOperator.CONTAINS:
        return expected_str in field_str
    elif op == ConditionOperator.NOT_CONTAINS:
        return expected_str not in field_str

    return False


def evaluate_rule_condition(rule_condition: RuleCondition, emr_data: Dict[str, Any]) -> bool:
    """求值复合条件

    Args:
        rule_condition: 复合条件节点
        emr_data: 病历数据

    Returns:
        条件是否匹配
    """
    if rule_condition.type in ("AND", "OR"):
        results = [evaluate_rule_condition(c, emr_data) for c in rule_condition.conditions]
        if rule_condition.type == "AND":
            return all(results)
        else:  # OR
            return any(results)
    elif rule_condition.type == "NOT":
        return not evaluate_rule_condition(rule_condition.condition, emr_data)
    else:
        # 单条件
        condition = Condition(
            field_path=rule_condition.field_path,
            operator=rule_condition.operator,
            value=rule_condition.value
        )
        return evaluate_condition(condition, emr_data)


class RuleEvaluator:
    """规则求值器"""

    def __init__(self):
        pass

    def evaluate_rule(self, rule: MutualExclusionRule, emr_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """评估单条规则

        Args:
            rule: 互斥规则
            emr_data: 病历数据

        Returns:
            (matched, evidence): 匹配结果和证据字典
        """
        matched = evaluate_rule_condition(rule.condition, emr_data)

        evidence = {}
        if matched:
            # 提取矛盾相关的原始字段值用于报告
            if isinstance(rule.condition, RuleCondition):
                evidence = self._extract_evidence(rule.condition, emr_data)

        return matched, evidence

    def _extract_evidence(self, rule_condition: RuleCondition, emr_data: Dict[str, Any]) -> Dict[str, Any]:
        """提取规则条件的证据

        Args:
            rule_condition: 规则条件
            emr_data: 病历数据

        Returns:
            证据字典
        """
        evidence = {}

        def collect(condition: RuleCondition):
            if condition.type in ("AND", "OR"):
                for c in condition.conditions:
                    collect(c)
            elif condition.type == "NOT":
                collect(condition.condition)
            else:
                # 单条件
                values = parse_field_path(condition.field_path, emr_data)
                if values:
                    evidence[condition.field_path] = values

        collect(rule_condition)
        return evidence

    def evaluate_all_rules(
        self,
        rules: List[MutualExclusionRule],
        emr_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """对单份病历执行全部规则

        Args:
            rules: 规则列表
            emr_data: 病历数据

        Returns:
            匹配结果列表，每项包含 rule_id, matched, evidence
        """
        results = []
        for rule in rules:
            matched, evidence = self.evaluate_rule(rule, emr_data)
            if matched:
                results.append({
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "severity": rule.severity,
                    "matched": matched,
                    "evidence": evidence,
                    "recommendation": rule.recommendation
                })
        return results
