"""
Prompt Tester — 提示词测试台
调用 AI 网关 http://ai-gateway.wps.cn/api/v2/llm/chat。
支持多轮对话、Function Call（工具调用）、参数调节。
Token 从环境变量 AI_GATEWAY_TOKEN 读取。
"""
from __future__ import annotations

import json
import os
import time
import uuid

import requests
import streamlit as st

# ---------------------------------------------------------------------------
# 预设模板
# ---------------------------------------------------------------------------
_TOOL_TEST_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的实时天气信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，例如：北京、上海、深圳",
                    },
                    "date": {
                        "type": "string",
                        "description": "日期，格式 YYYY-MM-DD，不传则为今天",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_calendar_event",
            "description": "在日历中创建一个新事件",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "事件标题"},
                    "date": {"type": "string", "description": "日期 YYYY-MM-DD"},
                    "time": {"type": "string", "description": "时间 HH:MM"},
                    "duration_minutes": {
                        "type": "integer",
                        "description": "持续时长（分钟）",
                    },
                    "participants": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "参与人列表",
                    },
                    "location": {"type": "string", "description": "地点"},
                },
                "required": ["title", "date", "time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "搜索内部知识库/文档系统中的相关文档",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "doc_type": {
                        "type": "string",
                        "enum": ["all", "meeting_notes", "tech_doc", "policy"],
                        "description": "文档类型过滤",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回结果数量上限，默认5",
                    },
                },
                "required": ["query"],
            },
        },
    },
]

PRESETS: dict[str, dict] = {
    "空白": {"system": "", "user": "", "tools": ""},
    "Tool 调用测试（推荐）": {
        "system": (
            "你是一个智能工作助手，可以帮用户查天气、创建日历事件、搜索文档。\n"
            "你必须通过调用工具来获取真实数据，绝对不要编造数据。\n"
            "如果用户的请求涉及多个步骤，先调用需要的工具获取信息，再根据结果决定下一步。"
        ),
        "user": "帮我查一下明天北京的天气，如果适合户外活动，就帮我创建一个下午2点的团建活动，地点在奥林匹克公园，参与人有张三、李四、王五，时长2小时。",
        "tools": json.dumps(_TOOL_TEST_TOOLS, ensure_ascii=False, indent=2),
    },
    "转写修正": {
        "system": (
            "你是一个专业的语音转写文本修正助手。\n"
            "请对用户提供的语音转写文本进行修正，修复错别字、语序和标点。"
        ),
        "user": "[S001] 示例转写文本，今天我们来讨论一下项目进度...",
        "tools": "",
    },
    "会议总结（带工具调用）": {
        "system": (
            "你是一个专业的会议助手，根据转写内容生成会议总结和待办事项。\n"
            "你可以调用 select_templates 工具来选择合适的总结模板。"
        ),
        "user": "[S001] 大家好今天开会讨论产品上线排期...",
        "tools": json.dumps(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "select_templates",
                        "description": "根据转写内容选择合适的总结模板",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "ids": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                    "description": "选中的模板 ID 列表",
                                }
                            },
                            "required": ["ids"],
                        },
                    },
                }
            ],
            ensure_ascii=False,
            indent=2,
        ),
    },
}

# ---------------------------------------------------------------------------
# 网关调用
# ---------------------------------------------------------------------------


GATEWAY_URL = "http://ai-gateway.wps.cn/api/v2/llm/chat"


def get_token() -> str:
    token = os.environ.get("AI_GATEWAY_TOKEN", "")
    if not token:
        st.error("未设置环境变量 AI_GATEWAY_TOKEN，请先设置后重启应用。")
        st.stop()
    return token


def log(msg: str):
    """同时打印到终端，方便调试。"""
    print(f"[prompt-tester] {msg}", flush=True)


def call_gateway(
    token: str,
    headers_cfg: dict,
    provider: str,
    model: str,
    messages: list[dict],
    tools: list[dict] | None,
    tool_choice: dict | str | None,
    temperature: float,
    top_p: float,
    max_tokens: int,
) -> dict:
    """调用 AI 网关，返回解析后的 choice 结果。"""
    action_id = uuid.uuid4().hex
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "AI-Gateway-Uid": headers_cfg["user_id"],
        "AI-Gateway-Product-Name": headers_cfg["product_name"],
        "AI-Gateway-Intention-Code": headers_cfg["intention_code"],
        "X-Action-Id": action_id,
        "Client-Request-Id": action_id,
    }

    base_llm_args: dict = {}
    if temperature > 0:
        base_llm_args["temperature"] = temperature
    if top_p > 0:
        base_llm_args["top_p"] = top_p
    if max_tokens > 0:
        base_llm_args["max_tokens"] = max_tokens

    body: dict = {
        "stream": False,
        "provider": provider,
        "model": model,
        "messages": messages,
        "sec_text": {
            "from": headers_cfg.get("sec_text_from", ""),
            "scene": headers_cfg.get("sec_text_scene", ""),
            "extra_text": [],
        },
    }
    if base_llm_args:
        body["base_llm_arguments"] = base_llm_args
    if tools:
        body["tools"] = tools
        if tool_choice is not None:
            body["tool_choice"] = tool_choice

    log(f">>> POST {GATEWAY_URL}")
    safe_headers = {
        k: (v[:8] + "***" if k == "Authorization" else v)
        for k, v in headers.items()
    }
    log(f">>> headers: {json.dumps(safe_headers, ensure_ascii=False)}")
    log(f">>> provider={provider}, model={model}, messages={len(messages)}条, "
        f"tools={'有' if tools else '无'}")
    if tools:
        log(f">>> tools: {json.dumps(tools, ensure_ascii=False)}")
    log(f">>> messages: {json.dumps(messages, ensure_ascii=False)[:3000]}")

    resp = requests.post(
        GATEWAY_URL,
        headers=headers,
        json=body,
        timeout=120,
    )

    log(f"<<< status={resp.status_code}")
    if resp.status_code != 200:
        resp_text = resp.text[:2000]
        log(f"<<< response: {resp_text}")
        resp.raise_for_status()

    data = resp.json()
    log(f"<<< FULL RESPONSE:\n{json.dumps(data, ensure_ascii=False, indent=2)}")
    log(f"<<< code={data.get('code')}, task_id={data.get('task_id', '')}")

    code = data.get("code", "")
    if code != "Success":
        err_msg = (
            f"网关返回错误: code={code}, message={data.get('message', '')}, "
            f"task_id={data.get('task_id', '')}"
        )
        log(f"<<< ERROR: {err_msg}")
        raise Exception(err_msg)

    choice = data.get("choices", [{}])[0]
    result = {
        "text": choice.get("text", ""),
        "tool_calls": choice.get("tool_calls", []),
        "finish_reason": choice.get("finish_reason", ""),
        "usage": data.get("usage", {}),
        "task_id": data.get("task_id", ""),
    }

    if result["tool_calls"]:
        log(f"<<< tool_calls: {json.dumps(result['tool_calls'], ensure_ascii=False)[:1000]}")
    if result["text"]:
        log(f"<<< text: {result['text'][:500]}")
    log(f"<<< usage: {result['usage']}")

    return result


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

_MOCK_RESULTS: dict[str, str] = {
    "get_weather": json.dumps(
        {"city": "北京", "date": "2026-04-01", "weather": "晴",
         "temperature": "12~23°C", "wind": "北风2级",
         "humidity": "35%", "suggestion": "适合户外活动"},
        ensure_ascii=False, indent=2,
    ),
    "create_calendar_event": json.dumps(
        {"event_id": "evt_20260401_001", "status": "created",
         "message": "日历事件创建成功"},
        ensure_ascii=False, indent=2,
    ),
    "search_documents": json.dumps(
        {"total": 2, "documents": [
            {"id": "doc_001", "title": "2026-Q1 项目排期表", "type": "meeting_notes",
             "snippet": "产品上线时间定在4月15日..."},
            {"id": "doc_002", "title": "团队OKR文档", "type": "policy",
             "snippet": "Q2目标：完成核心功能重构..."},
        ]},
        ensure_ascii=False, indent=2,
    ),
    "select_templates": (
        "## 策略 1: 多方讨论\n\n"
        "<strategy>\n"
        "1. 决策追踪：识别所有已确认的决策，标注决策依据和影响范围\n"
        "2. 观点对比：当多人对同一议题持不同观点时，按人区分陈述，不合并为单一结论\n"
        "3. 分歧标注：明确标记未达成共识的议题，列出各方立场\n"
        "4. 议题权重：按讨论时长和决策重要性排序 block，而非按发言时间顺序\n"
        "5. 承诺捕获：关注\"我来做\"\"我负责\"\"下周给你\"等承诺性表述，映射到待办\n"
        "</strategy>"
    ),
}


def _generate_mock_result(fn_name: str, fn_args: str) -> str:
    """根据工具名生成预填的模拟返回结果。"""
    if fn_name in _MOCK_RESULTS:
        return _MOCK_RESULTS[fn_name]
    return json.dumps({"status": "ok", "message": f"{fn_name} 执行成功"},
                      ensure_ascii=False, indent=2)


def parse_tools_json(tools_text: str) -> list[dict] | None:
    text = tools_text.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if not isinstance(parsed, list):
            st.error("Tools 必须是 JSON 数组格式（以 [ 开头）。")
            return None
        return parsed
    except json.JSONDecodeError as e:
        st.error(f"Tools JSON 解析失败：{e}")
        return None


def format_tool_calls(tool_calls: list[dict]) -> str:
    parts = []
    for tc in tool_calls:
        fn = tc.get("function", {})
        name = fn.get("name", "unknown")
        args = fn.get("arguments", "{}")
        try:
            args_pretty = json.dumps(json.loads(args), ensure_ascii=False, indent=2)
        except (json.JSONDecodeError, TypeError):
            args_pretty = args
        parts.append(f"**{name}**\n```json\n{args_pretty}\n```")
    return "\n\n".join(parts)


def render_message(msg: dict):
    """渲染一条对话消息。"""
    role = msg.get("role", "")

    if role == "user":
        with st.chat_message("user"):
            st.markdown(msg["content"])

    elif role == "assistant":
        with st.chat_message("assistant"):
            if msg.get("tool_calls"):
                st.markdown("**Tool Call:**")
                st.markdown(format_tool_calls(msg["tool_calls"]))
            if msg.get("content"):
                st.markdown(msg["content"])

    elif role == "tool":
        with st.chat_message("assistant", avatar="🔧"):
            tc_id = msg.get("tool_call_id", "")
            st.caption(f"工具返回 (id: {tc_id})")
            try:
                pretty = json.dumps(json.loads(msg["content"]), ensure_ascii=False, indent=2)
                st.code(pretty, language="json")
            except (json.JSONDecodeError, TypeError):
                st.code(msg["content"])


def do_request(system_prompt: str, tools_text: str):
    """发送当前 messages 到网关并处理响应。"""
    token = get_token()
    tools_raw = tools_text.strip()
    tools = parse_tools_json(tools_text)
    if tools_raw and tools is None:
        st.session_state.last_error = "Tools JSON 格式有误，请修正后重试。"
        return False
    headers_cfg = {
        "user_id": st.session_state.cfg_user_id,
        "product_name": st.session_state.cfg_product_name,
        "intention_code": st.session_state.cfg_intention_code,
        "sec_text_from": st.session_state.cfg_sec_from,
        "sec_text_scene": st.session_state.cfg_sec_scene,
    }

    msgs = [{"role": "system", "content": system_prompt}] + st.session_state.messages

    tc_mode = st.session_state.get("cfg_tool_choice_mode", "auto")
    has_tool_result = any(m.get("role") == "tool" for m in st.session_state.messages)

    if tc_mode == "首轮强制，后续auto":
        if has_tool_result:
            tool_choice = "auto"
        else:
            fn_name = st.session_state.get("cfg_tool_choice_fn", "").strip()
            tool_choice = {"type": "function", "function": {"name": fn_name}} if fn_name else "required"
    elif tc_mode == "auto":
        tool_choice = "auto"
    elif tc_mode == "none":
        tool_choice = "none"
    elif tc_mode == "required":
        tool_choice = "required"
    elif tc_mode == "指定函数名":
        fn_name = st.session_state.get("cfg_tool_choice_fn", "").strip()
        tool_choice = {"type": "function", "function": {"name": fn_name}} if fn_name else "auto"
    else:
        tool_choice = "auto"

    if not tools:
        tool_choice = None

    log(f">>> tool_choice={tool_choice} (mode={tc_mode}, has_tool_result={has_tool_result})")

    start = time.time()
    try:
        result = call_gateway(
            token=token,
            headers_cfg=headers_cfg,
            provider=st.session_state.cfg_provider,
            model=st.session_state.cfg_model,
            messages=msgs,
            tools=tools,
            tool_choice=tool_choice,
            temperature=st.session_state.cfg_temperature,
            top_p=st.session_state.cfg_top_p,
            max_tokens=st.session_state.cfg_max_tokens,
        )
    except requests.HTTPError as e:
        err = f"网关 HTTP 错误：{e}"
        log(f"FAIL: {err}")
        st.session_state.last_error = err
        return False
    except Exception as e:
        err = f"请求异常：{e}"
        log(f"FAIL: {err}")
        st.session_state.last_error = err
        return False
    elapsed = int((time.time() - start) * 1000)

    st.session_state.last_error = ""
    st.session_state.total_time_ms += elapsed
    st.session_state.call_count += 1
    usage = result.get("usage", {})
    st.session_state.total_prompt_tokens += usage.get("prompt_tokens", 0)
    st.session_state.total_completion_tokens += usage.get("completion_tokens", 0)

    assistant_msg: dict = {"role": "assistant", "content": result.get("text", "")}

    if result.get("tool_calls"):
        assistant_msg["tool_calls"] = result["tool_calls"]
        st.session_state.pending_tool_calls = result["tool_calls"]
        st.session_state.waiting_tool_result = True
        st.session_state.tool_call_count += len(result["tool_calls"])
    else:
        st.session_state.waiting_tool_result = False
        st.session_state.pending_tool_calls = []

    st.session_state.messages.append(assistant_msg)
    log(f"OK: elapsed={elapsed}ms, finish_reason={result.get('finish_reason')}")
    return True


# ---------------------------------------------------------------------------
# 页面配置
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Prompt Tester", page_icon="🧪", layout="wide")
st.title("🧪 提示词测试台")

# ---------------------------------------------------------------------------
# Session state 初始化
# ---------------------------------------------------------------------------
defaults = {
    "messages": [],
    "waiting_tool_result": False,
    "pending_tool_calls": [],
    "total_time_ms": 0,
    "call_count": 0,
    "tool_call_count": 0,
    "total_prompt_tokens": 0,
    "total_completion_tokens": 0,
    "last_error": "",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# ---------------------------------------------------------------------------
# 侧边栏
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("网关配置")
    st.caption(f"网关地址：`{GATEWAY_URL}`")
    st.caption("Token 从环境变量 `AI_GATEWAY_TOKEN` 读取")
    st.text_input("User ID", value="284956205", key="cfg_user_id")
    st.text_input("Product Name", value="kdocs-ainote-web", key="cfg_product_name")
    st.text_input("Intention Code", value="kdocs_ainote_audio_summary", key="cfg_intention_code")

    with st.expander("SecText 安全审核", expanded=False):
        st.text_input("From", value="AI_WPS_NOTES", key="cfg_sec_from")
        st.text_input("Scene", value="recording_summary", key="cfg_sec_scene")

    st.divider()
    st.header("模型参数")
    st.text_input("Provider", value="moonshot", key="cfg_provider",
                  help="模型厂商：ali / moonshot / zhipu / baidu / google 等")
    st.text_input("Model", value="kimi-k2-turbo-enterprise", key="cfg_model")
    st.slider("Temperature", 0.0, 2.0, 0.7, 0.05, key="cfg_temperature")
    st.slider("Top-P", 0.0, 1.0, 0.9, 0.05, key="cfg_top_p")
    st.number_input("Max Tokens", min_value=1, max_value=128000, value=4096, step=256, key="cfg_max_tokens")
    st.selectbox(
        "Tool Choice",
        ["首轮强制，后续auto", "auto", "none", "required", "指定函数名"],
        key="cfg_tool_choice_mode",
        help="首轮强制=第一轮强制调用指定函数，提交工具结果后自动切回auto | auto=模型自行决定 | required=必须调用某个工具 | 指定函数名=每轮都强制调用",
    )
    if st.session_state.get("cfg_tool_choice_mode") in ("首轮强制，后续auto", "指定函数名"):
        st.text_input("函数名", value="select_templates", key="cfg_tool_choice_fn",
                      help="强制模型调用此函数")

    st.divider()
    st.header("预设模板")
    preset_name = st.selectbox("选择预设", list(PRESETS.keys()))
    if st.button("加载预设"):
        preset = PRESETS[preset_name]
        st.session_state["preset_system"] = preset["system"]
        st.session_state["preset_user"] = preset["user"]
        st.session_state["preset_tools"] = preset["tools"]
        st.rerun()

    st.divider()
    if st.button("🗑️ 清空对话", type="secondary"):
        for k, v in defaults.items():
            st.session_state[k] = v if not isinstance(v, list) else []
        st.rerun()

# ---------------------------------------------------------------------------
# 主区域 — 输入
# ---------------------------------------------------------------------------
system_prompt = st.text_area(
    "System Prompt",
    value=st.session_state.get("preset_system", ""),
    height=200,
    placeholder="输入系统提示词...",
)

col_user, col_tools = st.columns([1, 1])

with col_user:
    initial_user_msg = st.text_area(
        "User Message（首条消息）",
        value=st.session_state.get("preset_user", ""),
        height=150,
        placeholder="输入用户消息...",
        disabled=len(st.session_state.messages) > 0,
    )

with col_tools:
    with st.expander("Tools 定义（JSON，可选）", expanded=False):
        tools_text = st.text_area(
            "Tools JSON",
            value=st.session_state.get("preset_tools", ""),
            height=150,
            placeholder='[{"type":"function","function":{...}}]',
            label_visibility="collapsed",
        )

# ---------------------------------------------------------------------------
# 显示上次错误（持久化，不会被 rerun 冲掉）
# ---------------------------------------------------------------------------
if st.session_state.get("last_error"):
    st.error(st.session_state.last_error)

# ---------------------------------------------------------------------------
# 运行按钮（首条消息）
# ---------------------------------------------------------------------------
if len(st.session_state.messages) == 0:
    if st.button("▶️ 运行", type="primary"):
        if not initial_user_msg.strip():
            st.warning("请输入 User Message。")
        else:
            st.session_state.messages.append(
                {"role": "user", "content": initial_user_msg.strip()}
            )
            with st.spinner("正在请求 AI 网关..."):
                ok = do_request(system_prompt, tools_text)
            if not ok:
                st.session_state.messages.pop()
            else:
                st.rerun()

# ---------------------------------------------------------------------------
# 对话历史展示
# ---------------------------------------------------------------------------
if st.session_state.messages:
    st.divider()
    st.subheader("对话过程")
    for msg in st.session_state.messages:
        render_message(msg)

# ---------------------------------------------------------------------------
# Tool Call 结果输入
# ---------------------------------------------------------------------------
if st.session_state.waiting_tool_result and st.session_state.pending_tool_calls:
    st.divider()
    st.info("模型请求了工具调用，请为每个调用填写模拟返回结果（已预填示例，可直接提交或修改）：")

    tool_results_input = {}
    for tc in st.session_state.pending_tool_calls:
        tc_id = tc.get("id", "unknown")
        fn = tc.get("function", {})
        fn_name = fn.get("name", "unknown")
        fn_args = fn.get("arguments", "{}")

        default_result = _generate_mock_result(fn_name, fn_args)

        tool_results_input[tc_id] = st.text_area(
            f"工具返回结果 — {fn_name} (id: {tc_id})",
            value=default_result,
            height=120,
            key=f"tool_result_{tc_id}",
        )

    if st.button("📨 提交工具结果并继续", type="primary"):
        for tc in st.session_state.pending_tool_calls:
            tc_id = tc.get("id", "unknown")
            content = tool_results_input.get(tc_id, "").strip() or "{}"
            st.session_state.messages.append(
                {"role": "tool", "tool_call_id": tc_id, "content": content}
            )

        st.session_state.waiting_tool_result = False
        st.session_state.pending_tool_calls = []
        with st.spinner("正在请求 AI 网关..."):
            ok = do_request(system_prompt, tools_text)
        if ok:
            st.rerun()

# ---------------------------------------------------------------------------
# 多轮追问
# ---------------------------------------------------------------------------
if st.session_state.messages and not st.session_state.waiting_tool_result:
    st.divider()
    follow_up = st.text_input(
        "继续提问...", key="follow_up_input", placeholder="输入追问内容，按回车发送"
    )

    if st.button("📩 发送", type="primary") and follow_up.strip():
        st.session_state.messages.append({"role": "user", "content": follow_up.strip()})
        with st.spinner("正在请求 AI 网关..."):
            ok = do_request(system_prompt, tools_text)
        if not ok:
            st.session_state.messages.pop()
        else:
            st.rerun()

# ---------------------------------------------------------------------------
# 统计信息
# ---------------------------------------------------------------------------
if st.session_state.call_count > 0:
    st.divider()
    cols = st.columns(5)
    cols[0].metric("Provider / Model", f"{st.session_state.cfg_provider} / {st.session_state.cfg_model}")
    cols[1].metric("请求次数", st.session_state.call_count)
    cols[2].metric("工具调用", st.session_state.tool_call_count)
    cols[3].metric("累计耗时", f"{st.session_state.total_time_ms} ms")
    total_tokens = st.session_state.total_prompt_tokens + st.session_state.total_completion_tokens
    cols[4].metric("Tokens", f"{total_tokens} (P:{st.session_state.total_prompt_tokens} C:{st.session_state.total_completion_tokens})")
