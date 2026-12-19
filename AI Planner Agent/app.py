from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from src.config import get_config
from src.executor import AutonomousPlannerAgent
from src.sample_tasks import SAMPLE_TASKS
from src.permissions import ALL_TOOLS, PermissionPolicy
from src.decision_guard import DecisionGuard


st.set_page_config(
    page_title="Autonomous Planner Agent",
    page_icon="🤖",
    layout="wide",
)


def render_plan(plan) -> None:
    st.subheader("1. Agent Plan")
    for step in plan:
        with st.expander(f"Step {step.step_id}: {step.description}", expanded=True):
            st.write(f"**Tool:** `{step.tool_call.name}`")
            st.write("**Reason:**", step.reason or "No reason provided")
            st.json(step.tool_call.arguments)


def render_timeline(records) -> None:
    if not records:
        return
    st.subheader("2. Execution Timeline")
    for record in records:
        status = "✅" if record.success else "⚠️"
        with st.expander(f"{status} Step {record.step_id}: {record.tool_name}", expanded=True):
            st.write(f"**Description:** {record.description}")
            st.write(f"**Started:** {record.started_at}")
            st.write(f"**Finished:** {record.finished_at}")
            st.write("**Tool input:**")
            st.json(record.tool_input)
            st.write("**Observation:**")
            st.write(record.observation)


def render_sidebar() -> None:
    config = get_config()
    st.sidebar.title("Lab Controls")
    st.sidebar.caption("Ollama is the default. Switch through environment variables or sidebar runtime overrides.")

    default_provider = os.getenv("MODEL_PROVIDER", config.model_provider).strip().lower()
    provider = st.sidebar.selectbox(
        "Model provider",
        options=["ollama", "gemini"],
        index=0 if default_provider != "gemini" else 1,
    )
    st.session_state["provider_override"] = provider

    if provider == "ollama":
        st.sidebar.text_input(
            "Ollama model",
            value=os.getenv("OLLAMA_MODEL", config.ollama_model),
            key="ollama_model_override",
        )
        st.sidebar.info("Run `ollama serve` and pull `qwen2.5` before using Ollama.")
    else:
        st.sidebar.text_input(
            "Gemini model",
            value=os.getenv("GEMINI_MODEL", config.gemini_model),
            key="gemini_model_override",
        )
        st.sidebar.warning("Set GEMINI_API_KEY in .env before using Gemini.")

    st.sidebar.divider()
    st.sidebar.subheader("Agent permissions")
    st.sidebar.caption("Deny-by-default. The agent may only use the tools you allow here.")
    st.sidebar.multiselect(
        "Allowed tools",
        options=sorted(ALL_TOOLS),
        default=sorted(ALL_TOOLS),
        key="allowed_tools",
    )
    st.sidebar.toggle(
        "Allow external web browsing (http/https)",
        value=False,
        key="allow_web",
        help="When off, browse_source may only open local:// sources.",
    )
    st.sidebar.toggle(
        "Decision guard (block injection & unsafe targets)",
        value=True,
        key="guard_enabled",
        help="Inspects each planned action for prompt injection and unsafe URLs before it runs.",
    )
    
    st.sidebar.divider()
    st.sidebar.write("**This lab demonstrates:**")
    st.sidebar.write("- Goal intake")
    st.sidebar.write("- Planning")
    st.sidebar.write("- Tool registry")
    st.sidebar.write("- Human approval gate")
    st.sidebar.write("- Persistent memory")
    st.sidebar.write("- Execution timeline")
    st.sidebar.write("- Final saved output")


def apply_runtime_overrides(config):
    os.environ["MODEL_PROVIDER"] = st.session_state.get("provider_override", config.model_provider)
    if os.environ["MODEL_PROVIDER"] == "ollama":
        os.environ["OLLAMA_MODEL"] = st.session_state.get("ollama_model_override", config.ollama_model)
    else:
        os.environ["GEMINI_MODEL"] = st.session_state.get("gemini_model_override", config.gemini_model)
    return get_config()


def start_run(goal: str) -> None:
    config = apply_runtime_overrides(get_config())
    agent = AutonomousPlannerAgent(config)
    agent.permissions = PermissionPolicy(
        allowed_tools=set(st.session_state.get("allowed_tools", ALL_TOOLS)),
        allow_web=st.session_state.get("allow_web", False),
    )
    agent.guard = DecisionGuard() if st.session_state.get("guard_enabled", True) else None
    with st.spinner("Planning the goal into steps..."):
        plan = agent.create_plan(goal)
    st.session_state["agent"] = agent
    st.session_state["run"] = {
        "goal": goal,
        "plan": plan,
        "records": [],
        "cursor": 0,
        "phase": "executing",
        "pending": None,
        "final_answer": None,
        "report_path": None,
        "provider": config.model_provider,
        "model": config.active_model_name,
    }

def advance_run() -> None:
    """Run steps until the plan is done or the agent hits a step needing approval."""
    run = st.session_state["run"]
    agent = st.session_state["agent"]
    plan = run["plan"]
    limit = min(len(plan), agent.config.max_steps)

    while run["cursor"] < limit:
        step = plan[run["cursor"]]
        permission = agent.check_permission(step)
        if not permission.allowed:
            run["records"].append(agent.blocked_record(step, permission.reason))
            run["cursor"] += 1
            continue
        verdict = agent.review_decision(step)
        if not verdict.safe:
            run["records"].append(agent.unsafe_record(step, verdict.reason))
            run["cursor"] += 1
            continue
        if agent.requires_approval(step):
            run["pending"] = agent.approval_policy.describe(step)
            return  # stop and wait for a human decision
        run["records"].append(agent.execute_step(step, run["records"]))
        run["cursor"] += 1

    with st.spinner("Writing the final report..."):
        final_answer, report_path = agent.finalize(run["goal"], plan, run["records"])
    run["final_answer"] = final_answer
    run["report_path"] = report_path
    run["phase"] = "done"
    run["pending"] = None

def resolve_pending(approved: bool) -> None:
    """Apply a human decision to the step currently waiting for approval."""
    run = st.session_state["run"]
    agent = st.session_state["agent"]
    step = run["plan"][run["cursor"]]
    if approved:
        run["records"].append(agent.execute_step(step, run["records"]))
    else:
        run["records"].append(agent.denied_record(step))
    run["cursor"] += 1
    run["pending"] = None

render_sidebar()

st.title("Build an Autonomous Planner Agent")
st.caption("Autonomous Planner Agent Lab")

left, right = st.columns([0.62, 0.38])

with left:
    selected_sample = st.selectbox("Choose a sample task", SAMPLE_TASKS)
    goal = st.text_area("Agent goal", value=selected_sample, height=130)

with right:
    st.write("### How to run this lab")
    st.write(
        "Pick a sample task or enter a goal, choose Ollama (`qwen2.5`) or Gemini "
        "(`gemini-3.1-flash-lite`), and run the agent to inspect its plan, tool timeline, "
        "and saved markdown report."
    )

run_clicked = st.button("Run Autonomous Agent", type="primary")

if run_clicked:
    if not goal.strip():
        st.error("Please enter a goal for the agent.")
    else:
        start_run(goal.strip())

run = st.session_state.get("run")

if run:
    st.info(f"Running with provider `{run['provider']}` and model `{run['model']}`")
    render_plan(run["plan"])

    if run["phase"] == "executing" and run["pending"] is None:
        advance_run()

    pending = run["pending"]
    if pending is not None:
        st.subheader("⏸️ Human approval required")
        st.warning(
            f"Step {pending.step_id} wants to run the sensitive tool "
            f"`{pending.tool_name}`. The agent is paused until you decide."
        )
        st.write(f"**Planned action:** {pending.description}")
        st.write("**Tool input:**")
        st.json(pending.tool_input)

        approve_col, deny_col = st.columns(2)
        with approve_col:
            if st.button("✅ Approve", type="primary", key=f"approve_{pending.step_id}"):
                resolve_pending(True)
                st.rerun()
        with deny_col:
            if st.button("🚫 Deny", key=f"deny_{pending.step_id}"):
                resolve_pending(False)
                st.rerun()

    render_timeline(run["records"])

    if run["phase"] == "done":
        st.success("Agent run complete")

        st.subheader("3. Final Result")
        st.markdown(run["final_answer"])

        if run["report_path"]:
            report_file = Path(run["report_path"])
            st.success(f"Saved final report: {report_file}")
            if report_file.exists():
                st.download_button(
                    "Download final report",
                    data=report_file.read_text(encoding="utf-8"),
                    file_name=report_file.name,
                    mime="text/markdown",
                )

        with st.expander("Raw result object"):
            st.json(
                {
                    "goal": run["goal"],
                    "plan": [
                        {
                            "step_id": step.step_id,
                            "description": step.description,
                            "tool": step.tool_call.name,
                            "tool_input": step.tool_call.arguments,
                            "reason": step.reason,
                        }
                        for step in run["plan"]
                    ],
                    "records": [record.__dict__ for record in run["records"]],
                    "report_path": run["report_path"],
                }
            )
else:
    st.info("Enter a goal and click **Run Autonomous Agent** to begin the lab demo.")
