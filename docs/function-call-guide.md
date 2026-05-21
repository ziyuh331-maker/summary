# Function Call (Tool Calls) 完整指南

> 本文档梳理 LLM API 中 Function Call / Tool Calls 的完整逻辑

---

## 一、核心概念

### 1.1 什么是 Function Call
å
Function Call（现在更常称为 Tool Calls）是 LLM 与外部世界交互的机制：

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│   传统 LLM：只能生成文本                                              │
│   ┌─────────┐                      ┌─────────┐                      │
│   │  输入   │ ────────────────────► │  文本   │                      │
│   └─────────┘                      └─────────┘                      │
│                                                                     │
│   带 Tool Calls 的 LLM：可以"指挥"服务端执行操作                       │
│   ┌─────────┐                      ┌─────────────────┐              │
│   │  输入   │ ────────────────────► │  文本           │              │
│   │ + tools │                      │  或              │              │
│   └─────────┘                      │  tool_calls 指令 │              │
│                                    └─────────────────┘              │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.2 核心角色定位

| 角色 | 职责 | 能力 |
|-----|------|-----|
| **LLM** | 决策者/指挥官 | 分析输入、判断需要什么工具、下达指令 |
| **tool_calls** | 命令/指令 | LLM 输出的结构化指令 |
| **服务端** | 执行者 | 解析指令、执行工具、返回结果 |
| **tool message** | 执行报告 | 工具执行后的结果反馈 |

**关键理解**：
- ✅ `tool_calls` 是 LLM 给服务端的**命令/指令**
- ❌ 不是"请求"（暗示可以拒绝）
- ❌ 不是 LLM 自己执行（LLM 只能生成文本，不能执行代码）

---

## 二、LLM 的两种回复方式

当请求中包含 `tools` 定义时，LLM 可以选择两种回复方式：

```
┌────────────────────────────────────────────────────────────────────┐
│                      LLM 的回复选择                                  │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│   请求 (带 tools 定义)                                              │
│         │                                                          │
│         ▼                                                          │
│   ┌─────────────────────────────────────────────────────────────┐ │
│   │                        LLM 判断                              │ │
│   │   "我能直接回答？还是需要先调用工具获取信息/执行操作？"            │ │
│   └─────────────────────┬───────────────────────────────────────┘ │
│                         │                                          │
│           ┌─────────────┴─────────────┐                           │
│           ▼                           ▼                           │
│   ┌───────────────────┐     ┌───────────────────┐                 │
│   │  方式A: 直接回答   │     │  方式B: 调用工具   │                 │
│   │                   │     │                   │                 │
│   │  {                │     │  {                │                 │
│   │    role: "asst",  │     │    role: "asst",  │                 │
│   │    content: "..." │     │    content: null, │                 │
│   │  }                │     │    tool_calls: [  │                 │
│   │                   │     │      {...}        │                 │
│   │                   │     │    ]              │                 │
│   │                   │     │  }                │                 │
│   └───────────────────┘     └───────────────────┘                 │
│                                                                    │
│   content 和 tool_calls 互斥（通常情况）                             │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

### 2.1 方式 A：直接回答

```json
{
  "role": "assistant",
  "content": "这是我的回答..."
}
```

### 2.2 方式 B：调用工具

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_abc123",
      "type": "function",
      "function": {
        "name": "select_templates",
        "arguments": "{\"strategy_ids\":[\"0\",\"1\"],\"reason\":\"多人讨论场景\"}"
      }
    }
  ]
}
```

---

## 三、消息结构详解

### 3.1 四种消息角色

| role | 发送方 | 内容 |
|------|-------|-----|
| `system` | 开发者 | 系统提示词，定义角色和规则 |
| `user` | 用户/开发者 | 用户输入或任务指令 |
| `assistant` | LLM | 文本回复 或 tool_calls 指令 |
| `tool` | 服务端 | 工具执行结果 |

### 3.2 tool_calls 结构

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_abc123",        // 唯一标识，用于配对 tool 消息
      "type": "function",         // 固定值
      "function": {
        "name": "select_templates",           // 工具名称
        "arguments": "{\"strategy_ids\":[\"0\",\"1\"]}"  // JSON 字符串
      }
    }
  ]
}
```

**字段说明**：

| 字段 | 类型 | 说明 |
|-----|------|-----|
| `id` | string | 本次调用的唯一 ID，由 LLM 生成 |
| `type` | string | 固定为 `"function"` |
| `function.name` | string | 要调用的工具名称 |
| `function.arguments` | string | 参数的 JSON 字符串（注意是字符串，需要 parse） |

### 3.3 tool 消息结构

```json
{
  "role": "tool",
  "tool_call_id": "call_abc123",   // 必须与 tool_calls 中的 id 配对
  "content": "工具执行结果..."
}
```

**字段说明**：

| 字段 | 类型 | 说明 |
|-----|------|-----|
| `tool_call_id` | string | 必须与对应 tool_call 的 id 完全匹配 |
| `content` | string | 工具执行的结果（文本） |

---

## 四、工具定义（Tools Definition）

### 4.1 基本结构

```json
{
  "type": "function",
  "function": {
    "name": "工具名称",
    "description": "工具描述，告诉 LLM 什么时候使用这个工具",
    "parameters": {
      "type": "object",
      "properties": {
        "参数1": {
          "type": "string",
          "description": "参数1的描述"
        },
        "参数2": {
          "type": "array",
          "items": { "type": "string" },
          "description": "参数2的描述"
        }
      },
      "required": ["参数1"]
    }
  }
}
```

### 4.2 实际示例

```json
{
  "type": "function",
  "function": {
    "name": "select_templates",
    "description": "分析转写内容的场景特征（说话人数量、对话结构、专业领域），选择 1-3 个最匹配的提取策略。调用此工具会返回选中策略的场景化提取规则。",
    "parameters": {
      "type": "object",
      "properties": {
        "strategy_ids": {
          "type": "array",
          "description": "选择 1-3 个最匹配的策略 ID",
          "items": {
            "type": "string",
            "enum": ["0", "1", "2", "3", "4", "5"]
          }
        },
        "reason": {
          "type": "string",
          "description": "选择理由：简述内容的场景特征和选择依据（2-3句话）"
        }
      },
      "required": ["strategy_ids", "reason"]
    }
  }
}
```

### 4.3 tool_choice 参数

控制 LLM 是否必须调用工具：

| 值 | 行为 |
|---|------|
| `"auto"` | LLM 自行决定是否调用工具（默认） |
| `"required"` | 强制必须调用工具 |
| `"none"` | 禁止调用工具，只能文本回复 |
| `{"type": "function", "function": {"name": "xxx"}}` | 强制调用指定工具 |

---

## 五、完整工作流程

### 5.1 单轮调用流程

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         单轮 Tool Call 流程                                    │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   客户端/服务端                       LLM API                                 │
│        │                               │                                     │
│        │   1. 发送请求                  │                                     │
│        │   messages + tools            │                                     │
│        │──────────────────────────────►│                                     │
│        │                               │                                     │
│        │   2. 返回 tool_calls          │                                     │
│        │◄──────────────────────────────│                                     │
│        │                               │                                     │
│        │                                                                     │
│        ▼                                                                     │
│   ┌─────────────────────────────────────────┐                               │
│   │  3. 服务端解析 tool_calls               │                               │
│   │     - 提取 function.name               │                               │
│   │     - 解析 function.arguments (JSON)    │                               │
│   │     - 执行对应的本地函数                 │                               │
│   │     - 获取执行结果                       │                               │
│   └─────────────────────────────────────────┘                               │
│        │                                                                     │
│        │   4. 发送第二轮请求                 │                                │
│        │   原 messages                      │                                │
│        │   + assistant(tool_calls)         │                                │
│        │   + tool(结果)                     │                                │
│        │──────────────────────────────────►│                                │
│        │                               │                                     │
│        │   5. 返回最终结果               │                                    │
│        │◄──────────────────────────────│                                     │
│        │                               │                                     │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 多轮对话消息序列

```
═══════════════════════ Round 1 请求 ═══════════════════════

messages = [
  { role: "system",    content: "你是录音分析助手..." },
  { role: "user",      content: "请分析这段转写..." }
]
tools = [select_templates 定义]
tool_choice = "required"

                        │
                        ▼

═══════════════════════ Round 1 响应 ═══════════════════════

{
  role: "assistant",
  content: null,
  tool_calls: [{
    id: "call_abc123",
    type: "function",
    function: {
      name: "select_templates",
      arguments: "{\"strategy_ids\":[\"0\",\"1\"],\"reason\":\"多人讨论\"}"
    }
  }]
}

                        │
                        ▼

═══════════════════════ 服务端执行 ═══════════════════════

解析 arguments → 执行 get_strategy_rules(["0","1"]) → 得到策略规则文本

                        │
                        ▼

═══════════════════════ Round 2 请求 ═══════════════════════

messages = [
  { role: "system",    content: "你是录音分析助手..." },      // 原样保留
  { role: "user",      content: "请分析这段转写..." },        // 原样保留
  { role: "assistant", content: null, tool_calls: [...] },   // 👈 必须带上
  { role: "tool",      tool_call_id: "call_abc123",          // 👈 ID 配对
                       content: "策略规则文本..." },
  { role: "user",      content: "请生成总结和待办" }          // 可选：启动消息
]

                        │
                        ▼

═══════════════════════ Round 2 响应 ═══════════════════════

{
  role: "assistant",
  content: "<summary>...</summary><todo>...</todo>"
}
```

---

## 六、关键规则

### 6.1 消息配对规则

```
┌─────────────────────────────────────────────────────────────────────┐
│                     消息配对规则                                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   assistant 消息中的每个 tool_call 必须有对应的 tool 消息              │
│                                                                     │
│   assistant: {                                                      │
│     tool_calls: [                                                   │
│       { id: "call_001", ... },  ──────┐                            │
│       { id: "call_002", ... },  ──────┼──┐                         │
│     ]                                 │  │                         │
│   }                                   │  │                         │
│                                       │  │                         │
│   tool: { tool_call_id: "call_001" } ◄┘  │  ✅ 必须一一对应         │
│   tool: { tool_call_id: "call_002" } ◄───┘                         │
│                                                                     │
│   ❌ 错误：tool_call_id 不匹配                                       │
│   ❌ 错误：缺少 tool 消息                                            │
│   ❌ 错误：tool 消息多于 tool_calls                                  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 6.2 为什么必须带上 assistant(tool_calls)

```
┌─────────────────────────────────────────────────────────────────────┐
│                     上下文连贯性                                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ❌ 错误做法 - 不带 assistant(tool_calls)：                          │
│                                                                     │
│  messages = [                                                       │
│    system: "你是录音分析助手..."                                      │
│    user:   "请分析这段转写..."                                        │
│    tool:   "策略规则文本..."        ← LLM 困惑：这是什么？从哪来的？    │
│  ]                                                                  │
│                                                                     │
│  问题：                                                              │
│  - LLM 不知道 tool 消息的来源                                        │
│  - 上下文断裂，无法理解对话历史                                        │
│  - API 可能直接报错                                                  │
│                                                                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ✅ 正确做法 - 带上 assistant(tool_calls)：                          │
│                                                                     │
│  messages = [                                                       │
│    system:    "你是录音分析助手..."                                   │
│    user:      "请分析这段转写..."                                     │
│    assistant: { tool_calls: [...] }      ← 我之前下达了这个指令       │
│    tool:      { tool_call_id: "...", content: "..." }  ← 这是结果   │
│  ]                                                                  │
│                                                                     │
│  LLM 理解：                                                          │
│  "哦，我之前请求了工具，现在拿到了结果，可以继续工作了"                   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 6.3 arguments 是 JSON 字符串

```python
# ❌ 错误理解
arguments = {"strategy_ids": ["0", "1"]}  # 这是 dict

# ✅ 正确理解
arguments = '{"strategy_ids": ["0", "1"]}'  # 这是 string

# 使用时需要解析
import json
args = json.loads(tool_call.function.arguments)
strategy_ids = args["strategy_ids"]
```

---

## 七、代码实现示例

### 7.1 Python 完整示例

```python
import json
from openai import OpenAI

client = OpenAI()

# ========== 工具定义 ==========
tools = [{
    "type": "function",
    "function": {
        "name": "select_templates",
        "description": "分析转写内容的场景特征，选择最匹配的提取策略",
        "parameters": {
            "type": "object",
            "properties": {
                "strategy_ids": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["0","1","2","3","4","5"]}
                },
                "reason": {"type": "string"}
            },
            "required": ["strategy_ids", "reason"]
        }
    }
}]

# ========== 工具执行函数 ==========
STRATEGY_RULES = {
    "0": "【通用内容提取规则】...",
    "1": "【多方讨论提取规则】...",
    # ...
}

def execute_tool(tool_call):
    """执行工具，返回结果"""
    name = tool_call.function.name
    args = json.loads(tool_call.function.arguments)
    
    if name == "select_templates":
        strategy_ids = args["strategy_ids"]
        rules = [STRATEGY_RULES[sid] for sid in strategy_ids if sid in STRATEGY_RULES]
        return f"已选择策略：{strategy_ids}\n\n" + "\n\n---\n\n".join(rules)
    
    return "未知工具"

# ========== 主流程 ==========
def process_transcript(transcript, date, title):
    # Round 1: 策略选择
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"请分析转写内容...\n\n当前日期：{date}\n标题：{title}\n\n{transcript}"}
    ]
    
    response1 = client.chat.completions.create(
        model="gpt-4",
        messages=messages,
        tools=tools,
        tool_choice="required"
    )
    
    assistant_message = response1.choices[0].message
    
    # 检查是否有 tool_calls
    if not assistant_message.tool_calls:
        return assistant_message.content
    
    # 执行工具
    tool_call = assistant_message.tool_calls[0]
    tool_result = execute_tool(tool_call)
    
    # Round 2: 内容生成
    messages.append({
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": tool_call.id,
                "type": "function",
                "function": {
                    "name": tool_call.function.name,
                    "arguments": tool_call.function.arguments
                }
            }
        ]
    })
    
    messages.append({
        "role": "tool",
        "tool_call_id": tool_call.id,
        "content": tool_result
    })
    
    messages.append({
        "role": "user",
        "content": "请根据上述策略规则，生成总结和待办。"
    })
    
    response2 = client.chat.completions.create(
        model="gpt-4",
        messages=messages
    )
    
    return response2.choices[0].message.content
```

### 7.2 消息序列调试输出

```python
def debug_messages(messages):
    """打印消息序列用于调试"""
    print("=" * 60)
    print("消息序列：")
    print("=" * 60)
    for i, msg in enumerate(messages):
        print(f"\n[{i+1}] role: {msg['role']}")
        if msg.get('content'):
            print(f"    content: {msg['content'][:100]}...")
        if msg.get('tool_calls'):
            for tc in msg['tool_calls']:
                print(f"    tool_call: {tc['function']['name']}")
                print(f"    arguments: {tc['function']['arguments']}")
        if msg.get('tool_call_id'):
            print(f"    tool_call_id: {msg['tool_call_id']}")
    print("=" * 60)
```

---

## 八、常见错误与解决

### 8.1 错误：tool_call_id 不匹配

```
Error: tool_call_id "call_xxx" does not match any tool_call
```

**原因**：tool 消息的 `tool_call_id` 与 assistant 消息中的 `tool_calls[].id` 不匹配

**解决**：确保 ID 完全相同

```python
# ✅ 正确
messages.append({
    "role": "tool",
    "tool_call_id": assistant_message.tool_calls[0].id,  # 使用原始 ID
    "content": result
})
```

### 8.2 错误：缺少 assistant 消息

```
Error: Expected assistant message before tool message
```

**原因**：tool 消息之前没有对应的 assistant(tool_calls) 消息

**解决**：确保消息顺序正确

```python
# ✅ 正确顺序
messages.append({"role": "assistant", "content": None, "tool_calls": [...]})
messages.append({"role": "tool", "tool_call_id": "...", "content": "..."})
```

### 8.3 错误：arguments 解析失败

```
json.JSONDecodeError: Expecting value
```

**原因**：`function.arguments` 是 JSON 字符串，需要解析

**解决**：

```python
# ✅ 正确
args = json.loads(tool_call.function.arguments)

# ❌ 错误
args = tool_call.function.arguments  # 这是字符串，不是 dict
```

---

## 九、总结

### 9.1 核心要点

1. **tool_calls 是 LLM 的命令/指令**，不是请求，服务端负责执行
2. **LLM 不能执行工具**，只能生成 tool_calls 指令
3. **消息必须配对**：每个 tool_call 必须有对应的 tool 消息
4. **ID 必须匹配**：tool_call_id 必须与 tool_calls[].id 完全相同
5. **上下文连贯**：第二轮请求必须带上 assistant(tool_calls) 消息

### 9.2 流程图

```
用户输入
    │
    ▼
┌─────────────────┐
│ Round 1 请求     │ messages + tools + tool_choice
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ LLM 返回         │ tool_calls: [{id, name, arguments}]
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ 服务端执行工具   │ 解析 arguments → 执行函数 → 获取结果
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Round 2 请求     │ 原 messages + assistant(tool_calls) + tool(结果)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ LLM 返回         │ 最终结果（文本）
└─────────────────┘
```

### 9.3 关键代码模式

```python
# 1. 发送请求，获取 tool_calls
response = client.chat.completions.create(messages=messages, tools=tools)
tool_call = response.choices[0].message.tool_calls[0]

# 2. 执行工具
result = execute_tool(tool_call)

# 3. 构建下一轮消息
messages.append({"role": "assistant", "content": None, "tool_calls": [...]})
messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": result})

# 4. 发送第二轮请求
response2 = client.chat.completions.create(messages=messages)
final_result = response2.choices[0].message.content
```
