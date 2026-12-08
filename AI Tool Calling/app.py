"""Streamlit UI for the Tool-Calling Chat Assistant lab."""

from __future__ import annotations

import json

import streamlit as st

from config import APP_CAPTION, APP_TITLE, OLLAMA_BASE_URL, OLLAMA_MODEL
from llm_service import run_assistant
from tool_registry import build_default_registry


st.set_page_config(page_title=APP_TITLE, page_icon="🛠️", layout="wide")

st.title("🛠️ Tool-Calling Chat Assistant")
st.caption(APP_CAPTION)

registry = build_default_registry()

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

prompt = st.chat_input("Ask a question or request a tool...")

if prompt:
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

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking and checking whether a tool is needed..."):
            result = run_assistant(prompt, registry)

        st.markdown(result.final_answer)

        if result.tool_used:
            with st.expander("Tool call details", expanded=True):
                st.write(f"**Tool used:** `{result.tool_used}`")
                st.write("**Arguments**")
                st.json(result.tool_arguments or {})
                st.write("**Result**")
                st.json(result.tool_result or {})
                st.write("**Raw model decision**")
                st.json(result.raw_tool_decision or {})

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

with st.expander("Example prompts"):
    st.markdown(
        """
- `What is 25% of 120?`
- `Calculate (45 + 15) * 3`
- `What is the weather in Dallas?`
- `Draft an email to Alex saying the meeting moved to 3 PM.`
- `First calculate 18 * 4, then draft a message to Priya saying that is the final count.`

Note: This Section 7 lab teaches basic tool calling. Multi-step tool chaining is demonstrated conversationally, but strict multi-step execution is not enforced.
"""
    )