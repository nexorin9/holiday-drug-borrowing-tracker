# 样例数据说明

## 概述

本目录包含系统的样例数据，用于测试和演示目的。所有数据均为脱敏模拟数据，不代表真实患者或药品。

## 样例数据库

- `data/sample.db` - SQLite 数据库文件

## 药品目录（drugs 表）

| drug_code | drug_name | spec | unit |
|-----------|-----------|------|------|
| EXAMPLE_DRUG_001 | 阿莫西林胶囊 | 0.5g*24粒 | 盒 |
| EXAMPLE_DRUG_002 | 头孢克肟分散片 | 0.1g*6片 | 盒 |
| EXAMPLE_DRUG_003 | 布洛芬缓释胶囊 | 0.3g*20粒 | 盒 |
| EXAMPLE_DRUG_004 | 硫酸沙丁胺醇吸入气雾剂 | 100ug*200揿 | 支 |
| EXAMPLE_DRUG_005 | 奥美拉唑肠溶胶囊 | 20mg*14粒 | 盒 |
| EXAMPLE_DRUG_006 | 复方氨酚烷胺片 | 12片 | 盒 |
| EXAMPLE_DRUG_007 | 蒙脱石散 | 3g*10袋 | 盒 |
| EXAMPLE_DRUG_008 | 盐酸二甲双胍片 | 0.25g*48片 | 盒 |
| EXAMPLE_DRUG_009 | 氯雷他定片 | 10mg*12片 | 盒 |
| EXAMPLE_DRUG_010 | 维生素C片 | 0.1g*100片 | 瓶 |

## 借药记录（borrow_records 表）

| 状态 | 科室 | 药品 | 节假日标志 | 说明 |
|------|------|------|------------|------|
| pending | ICU | 阿莫西林胶囊 | 是（pharmacist_no=null） | 节假日护士借用，药师不在岗 |
| borrowed | 心内科 | 头孢克肟分散片 | 否 | 正常借药，已确认 |
| returned | 呼吸科 | 布洛芬缓释胶囊 | 否 | 已正常归还，双人已签名 |
| overdue | 急诊科 | 硫酸沙丁胺醇吸入气雾剂 | 否 | 超时未还（>48小时） |
| borrowed | 消化内科 | 奥美拉唑肠溶胶囊 | 是（pharmacist_no=null） | 节假日借用，需补确认 |

## 使用说明

样例数据在系统初始化时已自动加载。可以通过以下方式查询：

```bash
# 通过 CLI 查询
python -m src.cli list --status overdue

# 通过 API 查询
curl http://127.0.0.1:8000/overdue
```