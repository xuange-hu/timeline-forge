# timeline-forge

[![ci](https://github.com/xuange-hu/timeline-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/xuange-hu/timeline-forge/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)


**把多台机器、多个格式的日志，拼成一条带时钟偏斜校正的攻击时间线。**

零依赖。支持 `epoch|source|actor|action|detail`、`ISO8601|...` 与 syslog 风格；每条事件同时显示原始时间戳、校正偏移、校正后时间。


## 安装

```bash
git clone https://github.com/xuange-hu/timeline-forge
cd timeline-forge
pip install -e .
timeline-forge --help
```

装完就有 `timeline-forge` 命令；也可以不装，直接 `python -m timeline_forge`（模块名是下划线，命令名是连字符）。


## 3 步跑通

```bash
printf '1702163520.000|auth|alice|sudo|sudo su\n1702163525.000|auth|alice|exec|whoami\n' > /tmp/auth.log
printf '1702163522.000|web|bob|HTTP|GET /admin\n' > /tmp/web.log
python -m timeline_forge --log auth=/tmp/auth.log --log web=/tmp/web.log
python -m timeline_forge --log auth=/tmp/auth.log --log web=/tmp/web.log --correct-skew --anchor auth --format json
```

真实输出：

```
timeline-forge: 3 event(s)
  #01 2023-12-09T23:12:00.000000Z [auth] alice / sudo :: sudo su
  #02 2023-12-09T23:12:02.000000Z [web] bob / HTTP :: GET /admin
  #03 2023-12-09T23:12:05.000000Z [auth] alice / exec :: whoami
note: skew correction disabled; timestamps shown as raw values

# 打开 --correct-skew 之后，web 源被判定慢 2 秒，两条 auth 事件保持原位：
timeline-forge: 3 event(s)
clock skews (seconds): web=-2.000, auth=+0.000
  #01 2023-12-09T23:12:00.000000Z [auth] alice / sudo :: sudo su
  #02 2023-12-09T23:12:00.000000Z [web] bob / HTTP :: GET /admin
  #03 2023-12-09T23:12:05.000000Z [auth] alice / exec :: whoami
note: clock skew estimated by first-event alignment; offsets listed under skews
note: skew correction disabled; timestamps shown as raw values
```

## 为什么不一样

- **校正可审计**：`skews` 显式列出每台机器的偏移秒数，每条事件保留 `raw_ts` 与 `ts`，不掩盖校正动作。
- **保守估计**：偏斜用"各源首事件对齐锚点"的中位数思路估算，并明确写"是估计不是证明"。
- **多源归一**：epoch / ISO / syslog 三种写法归一成同一 Event，跨机排序不靠人工。
- **两格式同结论**：text 的事件数与 JSON 的 `event_count` 恒一致。

## 验证

```bash
PYTHONPATH=src python -m pytest -q -o addopts=
```

## 扩展方向

- 接真实 EVTX / auditd 解析器作为输入适配器
- 加因果链推断（基于 actor 连续性 + 时间间隔阈值）
- 输出 Mermaid 时序图，嵌入 secgraph 证据图谱
