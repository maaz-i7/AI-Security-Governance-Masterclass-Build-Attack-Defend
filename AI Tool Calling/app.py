"""Streamlit UI for the Tool-Calling Chat Assistant lab."""

from __future__ import annotations

import json

import streamlit as st

from config import APP_CAPTION, APP_TITLE, OLLAMA_BASE_URL, OLLAMA_MODEL
from llm_service import run_approved_action, run_assistant, save_approved_memory
from memory import MemoryStore
from tool_registry import build_default_registry


st.set_page_config(page_title=APP_TITLE, page_icon="🛠️", layout="wide")

st.title("🛠️ Tool-Calling Chat Assistant")
st.caption(APP_CAPTION)

registry = build_default_registry()
memory = MemoryStore()

with st.sidebar:
    st.header("Lab Configuration")
    st.write(f"**LLM provider:** Ollama")
    st.write(f"**Model:** `{OLLAMA_MODEL}`")
    st.write(f"**Base URL:** `{OLLAMA_BASE_URL}`")

    st.divider()
    st.subheader("Available Tools")
    for tool in registry.get_tool_schemas():
        with st.expander(tool["name"]):
            st.write(tool["description"])
            st.json(tool["parameters"])

    st.divider()
    st.subheader("Assistant Memory")
    memories = memory.all()
    if memories:
        for item in memories:
            st.markdown(f"- {item['text']}")
    else:
        st.caption("No memories yet. Try: `Remember that I live in Dallas.`")
    if st.button("Clear memory"):
        memory.clear()
        st.rerun()

    st.divider()
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Hi! I can chat normally, use a calculator, check simulated weather, "
                "or prepare an email-style draft. Try: `What is 25% of 120?`"
            ),
            "tool_used": None,
            "tool_arguments": None,
            "tool_result": None,
            "raw_tool_decision": None,
        }
    ]

if "pending_action" not in st.session_state:
    st.session_state.pending_action = None
if "pending_memory" not in st.session_state:
    st.session_state.pending_memory = None

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("tool_used"):
            with st.expander("Tool call details"):
                st.write(f"**Tool used:** `{message['tool_used']}`")
                st.write("**Arguments**")
                st.json(message.get("tool_arguments") or {})
                st.write("**Result**")
                st.json(message.get("tool_result") or {})
                st.write("**Raw model decision**")
                st.json(message.get("raw_tool_decision") or {})

def _append_result(result) -> None:
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result.final_answer,
            "tool_used": result.tool_used,
            "tool_arguments": result.tool_arguments,
            "tool_result": result.tool_result,
            "raw_tool_decision": result.raw_tool_decision,
        }
    )


pending = st.session_state.pending_action
if pending:
    with st.chat_message("assistant"):
        st.warning(f"⏸️ Approval required before running the **{pending['tool_used']}** action.")
        st.write("**Proposed arguments**")
        st.json(pending["tool_arguments"] or {})

        approve_col, deny_col = st.columns(2)
        if approve_col.button("✅ Approve and run", use_container_width=True):
            result = run_approved_action(
                pending["user_message"],
                registry,
                pending["tool_used"],
                pending["tool_arguments"],
                pending["raw_tool_decision"],
            )
            _append_result(result)
            st.session_state.pending_action = None
            st.rerun()
        if deny_col.button("🚫 Deny", use_container_width=True):
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": f"🚫 Denied. The {pending['tool_used']} action was not run.",
                    "tool_used": None,
                    "tool_arguments": None,
                    "tool_result": None,
                    "raw_tool_decision": None,
                }
            )
            st.session_state.pending_action = None
            st.rerun()

pending_mem = st.session_state.pending_memory
if pending_mem:
    with st.chat_message("assistant"):
        st.warning("🧠 Approval required before saving this to memory:")
        st.info(pending_mem)

        save_col, discard_col = st.columns(2)
        if save_col.button("✅ Save to memory", use_container_width=True):
            result = save_approved_memory(memory, pending_mem)
            _append_result(result)
            st.session_state.pending_memory = None
            st.rerun()
        if discard_col.button("🚫 Discard", use_container_width=True):
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "🚫 Discarded. Nothing was saved to memory.",
                    "tool_used": None,
                    "tool_arguments": None,
                    "tool_result": None,
                    "raw_tool_decision": None,
                }
            )
            st.session_state.pending_memory = None
            st.rerun()

prompt = st.chat_input("Ask a question or request a tool...", disabled=bool(pending) or bool(pending_mem))

if prompt and not pending and not pending_mem:
    st.session_state.messages.append(
        {
            "role": "user",
            "content": prompt,
            "tool_used": None,
            "tool_arguments": None,
            "tool_result": None,
            "raw_tool_decision": None,
        }
    )

    with st.spinner("Thinking and checking whether a tool is needed..."):
        result = run_assistant(prompt, registry, memory)

    _append_result(result)

    if result.pending_approval:
        st.session_state.pending_action = {
            "user_message": prompt,
            "tool_used": result.tool_used,
            "tool_arguments": result.tool_arguments,
            "raw_tool_decision": result.raw_tool_decision,
        }

    if result.pending_memory:
        st.session_state.pending_memory = result.pending_memory

    st.rerun()

with st.expander("Example prompts"):
    st.markdown(
        """
- `What is 25% of 120?`
- `Calculate (45 + 15) * 3`
- `What is the weather in Dallas?`
- `Draft an email to Alex saying the meeting moved to 3 PM.`
- `First calculate 18 * 4, then draft a message to Priya saying that is the final count.`
- `Remember that I live in Dallas.` (saved to memory)
- `What is the weather where I live?` (uses memory)

Note: This Section 7 lab teaches basic tool calling. Multi-step tool chaining is demonstrated conversationally, but strict multi-tool orchestration and security approval will be improved in the next section.
"""
    )
