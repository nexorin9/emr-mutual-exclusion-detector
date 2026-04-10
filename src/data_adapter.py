# 病历 JSON 数据适配层
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class DataValidationError(Exception):
    """病历数据校验异常"""
    pass


class EmrDataAdapter:
    """病历 JSON 数据适配器

    负责加载、校验和标准化病历 JSON 数据。
    """

    # 必需字段列表
    REQUIRED_FIELDS = [
        "patient_id",
        "visit_id",
        "admission_time",
    ]

    # 时间字段列表（需转换为 ISO8601）
    TIME_FIELDS = [
        "admission_time",
        "discharge_time",
    ]

    def __init__(self):
        pass

    def load_file(self, filepath: Union[str, Path]) -> Dict[str, Any]:
        """读取单个病历 JSON 文件

        Args:
            filepath: 病历 JSON 文件路径

        Returns:
            标准化后的病历数据字典

        Raises:
            DataValidationError: 文件不存在、JSON 解析失败或缺少必需字段
        """
        filepath = Path(filepath)

        if not filepath.exists():
            raise DataValidationError(f"病历文件不存在: {filepath}")

        if not filepath.suffix.lower() == '.json':
            raise DataValidationError(f"病历文件必须是 JSON 格式: {filepath}")

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
        except json.JSONDecodeError as e:
            raise DataValidationError(f"病历 JSON 解析失败: {filepath}, 错误: {e}")

        # 验证必需字段
        self.validate_schema(raw_data)

        # 标准化处理
        normalized = self.normalize(raw_data)

        return normalized

    def load_directory(self, dirpath: Union[str, Path]) -> List[Dict[str, Any]]:
        """递归读取目录下所有病历 JSON 文件

        Args:
            dirpath: 病历目录路径

        Returns:
            标准化后的病历数据字典列表

        Raises:
            DataValidationError: 目录不存在或无 JSON 文件
        """
        dirpath = Path(dirpath)

        if not dirpath.exists():
            raise DataValidationError(f"病历目录不存在: {dirpath}")

        if not dirpath.is_dir():
            raise DataValidationError(f"路径不是目录: {dirpath}")

        json_files = list(dirpath.rglob("*.json"))

        if not json_files:
            raise DataValidationError(f"目录下没有找到 JSON 文件: {dirpath}")

        results = []
        errors = []

        for json_file in json_files:
            try:
                emr_data = self.load_file(json_file)
                results.append(emr_data)
            except DataValidationError as e:
                errors.append(str(e))

        if not results and errors:
            raise DataValidationError(f"所有病历文件加载失败: {'; '.join(errors)}")

        return results

    def normalize(self, raw_emr: Dict[str, Any]) -> Dict[str, Any]:
        """将病历数据转换为标准化内部结构

        统一时间格式为 ISO8601。

        Args:
            raw_emr: 原始病历数据

        Returns:
            标准化后的病历数据
        """
        normalized = dict(raw_emr)

        # 标准化时间字段
        for time_field in self.TIME_FIELDS:
            if time_field in normalized and normalized[time_field]:
                normalized[time_field] = self._normalize_time(normalized[time_field])

        # 标准化诊断列表
        if "diagnosis" in normalized and isinstance(normalized["diagnosis"], list):
            normalized["diagnosis"] = [
                dict(d) for d in normalized["diagnosis"]
            ]

        # 标准化医嘱列表
        if "orders" in normalized and isinstance(normalized["orders"], list):
            for order in normalized["orders"]:
                for time_field in ["start_time", "end_time"]:
                    if time_field in order and order[time_field]:
                        order[time_field] = self._normalize_time(order[time_field])

        # 标准化手术记录列表
        if "surgery_records" in normalized and isinstance(normalized["surgery_records"], list):
            normalized["surgery_records"] = [
                dict(sr) for sr in normalized["surgery_records"]
            ]
            for sr in normalized["surgery_records"]:
                if "surgery_time" in sr and sr["surgery_time"]:
                    sr["surgery_time"] = self._normalize_time(sr["surgery_time"])

        # 标准化计费列表
        if "billing" in normalized and isinstance(normalized["billing"], list):
            normalized["billing"] = [
                dict(b) for b in normalized["billing"]
            ]

        # 标准化输血记录
        if "blood_transfusion" in normalized and isinstance(normalized["blood_transfusion"], dict):
            normalized["blood_transfusion"] = dict(normalized["blood_transfusion"])

        # 标准化护理记录列表
        if "nursing_records" in normalized and isinstance(normalized["nursing_records"], list):
            for nr in normalized["nursing_records"]:
                if "record_time" in nr and nr["record_time"]:
                    nr["record_time"] = self._normalize_time(nr["record_time"])

        return normalized

    def validate_schema(self, data: Dict[str, Any]) -> None:
        """校验病历数据格式

        Args:
            data: 病历数据字典

        Raises:
            DataValidationError: 缺少必需字段或字段类型错误
        """
        if not isinstance(data, dict):
            raise DataValidationError("病历数据必须是字典类型")

        # 检查必需字段
        missing_fields = []
        for field in self.REQUIRED_FIELDS:
            if field not in data:
                missing_fields.append(field)

        if missing_fields:
            raise DataValidationError(f"缺少必需字段: {', '.join(missing_fields)}")

        # 校验字段类型
        if "diagnosis" in data and data["diagnosis"] is not None:
            if not isinstance(data["diagnosis"], list):
                raise DataValidationError("diagnosis 必须是列表类型")

        if "orders" in data and data["orders"] is not None:
            if not isinstance(data["orders"], list):
                raise DataValidationError("orders 必须是列表类型")

        if "surgery_records" in data and data["surgery_records"] is not None:
            if not isinstance(data["surgery_records"], list):
                raise DataValidationError("surgery_records 必须是列表类型")

        if "billing" in data and data["billing"] is not None:
            if not isinstance(data["billing"], list):
                raise DataValidationError("billing 必须是列表类型")

        if "blood_transfusion" in data and data["blood_transfusion"] is not None:
            if not isinstance(data["blood_transfusion"], dict):
                raise DataValidationError("blood_transfusion 必须是字典类型")

        if "nursing_records" in data and data["nursing_records"] is not None:
            if not isinstance(data["nursing_records"], list):
                raise DataValidationError("nursing_records 必须是列表类型")

    def _normalize_time(self, time_value: Any) -> str:
        """将时间值转换为 ISO8601 格式字符串

        Args:
            time_value: 原始时间值（字符串或 datetime）

        Returns:
            ISO8601 格式时间字符串
        """
        if time_value is None:
            return None

        if isinstance(time_value, datetime):
            return time_value.isoformat()

        if isinstance(time_value, str):
            # 已经是字符串，尝试解析并重新格式化为标准 ISO8601
            time_value = time_value.strip()
            if not time_value:
                return None

            # 尝试多种常见时间格式
            formats = [
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S",
                "%Y/%m/%d %H:%M:%S",
                "%Y-%m-%d",
                "%Y/%m/%d",
            ]

            for fmt in formats:
                try:
                    dt = datetime.strptime(time_value, fmt)
                    return dt.isoformat()
                except ValueError:
                    continue

            # 如果已经是 ISO8601 格式，直接返回
            if "T" in time_value or time_value.count("-") >= 3:
                return time_value

            # 无法解析，返回原值
            return time_value

        return str(time_value)
