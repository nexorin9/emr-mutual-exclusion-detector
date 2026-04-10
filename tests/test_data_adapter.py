# 数据适配层单元测试
import json
import os
import tempfile
from pathlib import Path

import pytest

from src.data_adapter import DataValidationError, EmrDataAdapter


class TestEmrDataAdapter:
    """EmrDataAdapter 单元测试"""

    @pytest.fixture
    def adapter(self):
        """创建 EmrDataAdapter 实例"""
        return EmrDataAdapter()

    @pytest.fixture
    def valid_emr_data(self):
        """合法病历数据"""
        return {
            "patient_id": "P001",
            "visit_id": "V001",
            "admission_time": "2024-01-15T08:30:00",
            "discharge_time": "2024-01-20T14:00:00",
            "diagnosis": [
                {
                    "code": "J18.900",
                    "name": "肺炎",
                    "type": "主要诊断"
                }
            ],
            "orders": [
                {
                    "order_id": "ORD001",
                    "order_type": "medication",
                    "drug_name": "阿莫西林胶囊",
                    "start_time": "2024-01-15T09:00:00",
                    "end_time": "2024-01-20T08:00:00",
                    "status": "completed",
                    "amount": "500mg"
                }
            ],
            "surgery_records": [],
            "billing": [
                {
                    "item_id": "BILL001",
                    "type": "medication",
                    "item_name": "阿莫西林胶囊",
                    "amount": 35.50
                }
            ],
            "blood_transfusion": {
                "amount": 0,
                "reactions": None
            },
            "nursing_records": [
                {
                    "record_id": "NR001",
                    "record_time": "2024-01-15T09:00:00",
                    "content": "患者入院"
                }
            ]
        }

    def test_load_file_valid(self, adapter, valid_emr_data):
        """测试加载合法病历文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(valid_emr_data, f)
            temp_path = f.name

        try:
            result = adapter.load_file(temp_path)

            assert result["patient_id"] == "P001"
            assert result["visit_id"] == "V001"
            assert result["admission_time"] == "2024-01-15T08:30:00"
            assert len(result["diagnosis"]) == 1
            assert result["diagnosis"][0]["code"] == "J18.900"
        finally:
            os.unlink(temp_path)

    def test_load_file_nonexistent(self, adapter):
        """测试加载不存在的文件"""
        with pytest.raises(DataValidationError) as exc_info:
            adapter.load_file("/nonexistent/path/emr.json")

        assert "不存在" in str(exc_info.value)

    def test_load_file_invalid_json(self, adapter):
        """测试加载非法 JSON 文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            f.write("{ invalid json }")
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "解析失败" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_file_missing_patient_id(self, adapter):
        """测试加载缺少 patient_id 的病历"""
        invalid_data = {
            "visit_id": "V001",
            "admission_time": "2024-01-15T08:30:00",
        }

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "patient_id" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_file_missing_visit_id(self, adapter, valid_emr_data):
        """测试加载缺少 visit_id 的病历"""
        del valid_emr_data["visit_id"]

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(valid_emr_data, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "visit_id" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_file_missing_admission_time(self, adapter, valid_emr_data):
        """测试加载缺少 admission_time 的病历"""
        del valid_emr_data["admission_time"]

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(valid_emr_data, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "admission_time" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_file_invalid_diagnosis_type(self, adapter, valid_emr_data):
        """测试 diagnosis 字段类型错误（应为列表但传入字符串）"""
        valid_emr_data["diagnosis"] = "肺炎"  # 错误：应该是列表

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(valid_emr_data, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "diagnosis" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_file_invalid_orders_type(self, adapter, valid_emr_data):
        """测试 orders 字段类型错误（应为列表但传入字符串）"""
        valid_emr_data["orders"] = "medication"  # 错误：应该是列表

        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            json.dump(valid_emr_data, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "orders" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_load_directory(self, adapter, valid_emr_data):
        """测试加载目录中所有 JSON 文件"""
        with tempfile.TemporaryDirectory() as temp_dir:
            # 创建两个病历文件
            for i in range(2):
                emr = dict(valid_emr_data)
                emr["patient_id"] = f"P00{i+1}"
                emr["visit_id"] = f"V00{i+1}"

                file_path = Path(temp_dir) / f"emr_{i+1}.json"
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(emr, f)

            # 添加一个非 JSON 文件（应被忽略）
            txt_path = Path(temp_dir) / "readme.txt"
            txt_path.write_text("not a json file")

            results = adapter.load_directory(temp_dir)

            assert len(results) == 2
            patient_ids = [r["patient_id"] for r in results]
            assert "P001" in patient_ids
            assert "P002" in patient_ids

    def test_load_directory_nonexistent(self, adapter):
        """测试加载不存在的目录"""
        with pytest.raises(DataValidationError) as exc_info:
            adapter.load_directory("/nonexistent/directory")

        assert "不存在" in str(exc_info.value)

    def test_normalize_time_iso8601(self, adapter):
        """测试 ISO8601 时间格式标准化"""
        result = adapter._normalize_time("2024-01-15T08:30:00")
        assert result == "2024-01-15T08:30:00"

    def test_normalize_time_chinese_format(self, adapter):
        """测试中文时间格式（空格分隔）标准化"""
        result = adapter._normalize_time("2024-01-15 08:30:00")
        assert result == "2024-01-15T08:30:00"

    def test_normalize_time_slash_format(self, adapter):
        """测试斜杠分隔日期格式标准化"""
        result = adapter._normalize_time("2024/01/15 08:30:00")
        assert result == "2024-01-15T08:30:00"

    def test_normalize_time_date_only(self, adapter):
        """测试仅日期格式标准化"""
        result = adapter._normalize_time("2024-01-15")
        assert result == "2024-01-15T00:00:00"

    def test_normalize_time_none(self, adapter):
        """测试 None 时间值"""
        result = adapter._normalize_time(None)
        assert result is None

    def test_normalize_time_empty_string(self, adapter):
        """测试空字符串时间值"""
        result = adapter._normalize_time("")
        assert result is None

    def test_normalize_time_already_normalized(self, adapter):
        """测试已经是标准格式的时间"""
        result = adapter._normalize_time("2024-01-15T08:30:00")
        assert result == "2024-01-15T08:30:00"

    def test_normalize_valid_emr(self, adapter, valid_emr_data):
        """测试标准化合法病历数据"""
        result = adapter.normalize(valid_emr_data)

        assert result["admission_time"] == "2024-01-15T08:30:00"
        assert result["discharge_time"] == "2024-01-20T14:00:00"
        assert result["orders"][0]["start_time"] == "2024-01-15T09:00:00"
        assert result["orders"][0]["end_time"] == "2024-01-20T08:00:00"
        assert result["nursing_records"][0]["record_time"] == "2024-01-15T09:00:00"

    def test_normalize_orders_time_fields(self, adapter):
        """测试医嘱时间字段标准化"""
        raw_emr = {
            "patient_id": "P001",
            "visit_id": "V001",
            "admission_time": "2024-01-15 08:30:00",
            "orders": [
                {
                    "order_id": "ORD001",
                    "start_time": "2024-01-15 09:00:00",
                    "end_time": "2024-01-20 08:00:00",
                }
            ]
        }

        result = adapter.normalize(raw_emr)

        assert result["orders"][0]["start_time"] == "2024-01-15T09:00:00"
        assert result["orders"][0]["end_time"] == "2024-01-20T08:00:00"

    def test_normalize_nursing_records_time(self, adapter):
        """测试护理记录时间字段标准化"""
        raw_emr = {
            "patient_id": "P001",
            "visit_id": "V001",
            "admission_time": "2024-01-15T08:30:00",
            "nursing_records": [
                {
                    "record_id": "NR001",
                    "record_time": "2024-01-15 09:00:00",
                    "content": "患者入院"
                }
            ]
        }

        result = adapter.normalize(raw_emr)

        assert result["nursing_records"][0]["record_time"] == "2024-01-15T09:00:00"

    def test_validate_schema_success(self, adapter, valid_emr_data):
        """测试校验合法病历（无异常）"""
        # 不应抛出异常
        adapter.validate_schema(valid_emr_data)

    def test_validate_schema_missing_required_field(self, adapter):
        """测试校验缺少必需字段"""
        invalid_data = {
            "patient_id": "P001",
            # 缺少 visit_id 和 admission_time
        }

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(invalid_data)

        assert "visit_id" in str(exc_info.value)
        assert "admission_time" in str(exc_info.value)

    def test_validate_schema_invalid_type_dict(self, adapter):
        """测试校验数据类型错误（传入非字典）"""
        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema("not a dict")

        assert "字典类型" in str(exc_info.value)

    def test_validate_schema_invalid_diagnosis_type(self, adapter, valid_emr_data):
        """测试校验 diagnosis 类型错误"""
        valid_emr_data["diagnosis"] = "肺炎"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "diagnosis" in str(exc_info.value)

    def test_validate_schema_invalid_orders_type(self, adapter, valid_emr_data):
        """测试校验 orders 类型错误"""
        valid_emr_data["orders"] = "medication"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "orders" in str(exc_info.value)

    def test_validate_schema_invalid_surgery_records_type(self, adapter, valid_emr_data):
        """测试校验 surgery_records 类型错误"""
        valid_emr_data["surgery_records"] = "no surgery"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "surgery_records" in str(exc_info.value)

    def test_validate_schema_invalid_billing_type(self, adapter, valid_emr_data):
        """测试校验 billing 类型错误"""
        valid_emr_data["billing"] = "no billing"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "billing" in str(exc_info.value)

    def test_validate_schema_invalid_blood_transfusion_type(self, adapter, valid_emr_data):
        """测试校验 blood_transfusion 类型错误"""
        valid_emr_data["blood_transfusion"] = "no transfusion"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "blood_transfusion" in str(exc_info.value)

    def test_validate_schema_invalid_nursing_records_type(self, adapter, valid_emr_data):
        """测试校验 nursing_records 类型错误"""
        valid_emr_data["nursing_records"] = "no nursing"

        with pytest.raises(DataValidationError) as exc_info:
            adapter.validate_schema(valid_emr_data)

        assert "nursing_records" in str(exc_info.value)

    def test_load_file_non_json_extension(self, adapter):
        """测试加载非 JSON 扩展名文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            json.dump({"patient_id": "P001", "visit_id": "V001", "admission_time": "2024-01-15"}, f)
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "JSON 格式" in str(exc_info.value)
        finally:
            os.unlink(temp_path)

    def test_empty_file(self, adapter):
        """测试加载空文件"""
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.json', delete=False, encoding='utf-8'
        ) as f:
            f.write("")
            temp_path = f.name

        try:
            with pytest.raises(DataValidationError) as exc_info:
                adapter.load_file(temp_path)

            assert "解析失败" in str(exc_info.value)
        finally:
            os.unlink(temp_path)
