# EMR Mutual Exclusion Detector

病历互斥逻辑缺陷检测引擎

## 核心功能

将病历质控互斥规则（诊断×医嘱、出院状态×在院医嘱、手术记录×计费、时间矛盾等）建模为确定性规则引擎，对输入病历 JSON 进行逻辑推导，输出矛盾清单和科室整改清单。

**核心模块：**
- 数据适配层（多格式病历读取）
- 互斥规则引擎（6种互斥规则）
- 矛盾检测器（按患者/严重程度分类）
- CLI 彩色报告生成器
- HTML 可打印整改清单

## 技术栈

- Python 3.8+
- 规则引擎（确定性逻辑，无 LLM 依赖）
- Rich（CLI 彩色输出）
- Jinja2（HTML 报告模板）
- pytest（单元测试）

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 单文件检测

```bash
python -m src.cli detect --emr data/emr_violation_diagnosis_001.json
```

### 批量检测

```bash
python -m src.cli detect --emr data/ --format all --output ./report
```

### 仅输出汇总

```bash
python -m src.cli detect --emr data/ --format cli --summary-only
```

### 按严重程度过滤

```bash
python -m src.cli detect --emr data/ --format cli --severity-filter critical
```

## 输出示例

### CLI 报告

```
╔══════════════════════════════════════════════════════════════╗
║          病历互斥逻辑缺陷检测报告                              ║
╚══════════════════════════════════════════════════════════════╝

汇总统计：
  总病历数：12
  违规总数：8
  - Critical: 3
  - Warning: 4
  - Info: 1

违规明细：
┏━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ 规则      ┃ 严重程度  ┃ 患者ID         ┃ 证据摘要             ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ Rule-001  │ Critical  │ P001          │ 诊断"未使用抗生素"... │
└───────────┴───────────┴───────────────┴──────────────────────┘
```

### HTML 报告

生成 A4 可打印的 HTML 整改清单，包含违规明细、整改建议，支持按严重程度筛选。

## 内置互斥规则

| 规则ID | 名称 | 说明 |
|--------|------|------|
| Rule-001 | 诊断与抗生素医嘱互斥 | 诊断含"未使用抗生素"且同时有抗生素医嘱 |
| Rule-002 | 诊断与手术操作互斥 | 诊断写着"未行手术"但有病历手术记录 |
| Rule-003 | 出院状态与在院医嘱互斥 | 出院时间早于某个 order 执行时间 |
| Rule-004 | 手术记录与计费互斥 | 有手术记录但无对应计费，或有计费但无手术记录 |
| Rule-005 | 输血量与反应记录互斥 | 输血量=0 但有输血反应记录 |
| Rule-006 | 病历书写时间矛盾 | 入院时间之前即有病历书写 |

## 规则扩展示例

在 `data/mutual_exclusion_rules.json` 中添加新规则：

```json
{
  "rule_id": "Rule-007",
  "name": "诊断与检验结果互斥",
  "description": "诊断写着'糖尿病'但 HbA1c 检验结果正常",
  "condition": {
    "type": "AND",
    "conditions": [
      {"field_path": "diagnosis.$[name contains 糖尿病]", "operator": "EXISTS"},
      {"field_path": "lab_results.$[name=糖化血红蛋白].value", "operator": "LESS_THAN", "value": 6.5}
    ]
  },
  "action": "flag",
  "severity": "warning"
}
```

## HTML 报告使用方法

生成 HTML 报告后，在浏览器中打开 `report/report.html` 即可查看可打印的整改清单。

**打印操作：**
- Chrome/Edge：按 `Ctrl+P` 打开打印对话框，选择「另存为 PDF」可导出 PDF
- 支持按严重程度筛选后打印：勾选页面上的「Critical」「Warning」「Info」复选框

## 输出字段说明

### 严重程度颜色

| 严重程度 | 颜色 | 含义 |
|----------|------|------|
| Critical | 红色 | 必须立即整改的互斥逻辑错误 |
| Warning | 黄色 | 需要关注的互斥逻辑问题 |
| Info | 蓝色 | 建议核查的异常情况 |

### Evidence 证据字段

每个违规记录的 `evidence` 字段包含以下关键信息：

| 字段 | 说明 |
|------|------|
| `patient_id` | 患者唯一标识 |
| `visit_id` | 住院号 |
| `rule_id` | 触发的规则编号 |
| `matched_fields` | 触发矛盾的具体字段路径与值 |
| `timestamp` | 违规检测时间 |

## 常见问题

**Q: 为什么 Rule-001 没有触发？**
A: 检查病历 JSON 中诊断名称是否包含"未使用抗生素"字样，以及是否存在类型为"antibiotic"的医嘱记录。

**Q: 如何添加自定义规则？**
A: 参考上文「规则扩展示例」，在 `data/mutual_exclusion_rules.json` 中按 Schema 添加新规则即可。

**Q: HTML 报告中的筛选功能不工作？**
A: 确保浏览器允许执行 JavaScript（现代浏览器默认允许）。刷新页面后重试。

**Q: 批量检测支持多大数据量？**
A: 规则引擎为确定性逻辑，实测 100 份病历可在 5 秒内完成检测。

**Q: 病历 JSON 字段名与示例不完全匹配怎么办？**
A: `data_adapter.py` 中的 `normalize()` 方法会自动映射常见字段别名。可参考 `data_adapter.py` 源码中的字段映射表进行扩展。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
