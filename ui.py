"""Local interactive runner for the repair confirmation simulation."""
import json
import streamlit as st
from app import Case, execute, load_json, TECHS, CAPACITY, ROOT

st.set_page_config(page_title="Repair visit confirmation", page_icon="🔧", layout="wide")
st.title("Repair visit confirmation")
st.caption("Try a mock customer call in English or Hindi. Each run starts with the original bookings.")
fixture = load_json("fixtures.json")
examples = load_json("cases.json")
with st.expander("Inspect mock bookings and waiting list"):
    st.write("Ten appointments occupy the available technician slots. Four customers are waiting for suitable times.")
    st.dataframe([{"Booking": v["id"], "Customer": v["customer"], "Technician": TECHS[v["tech"]], "Time": v["slot"]} for v in fixture["visits"]], hide_index=True)
    st.dataframe([{"Customer": row["customer"], "Accepted times": ", ".join(row["slots"])} for row in fixture["waitlist"]], hide_index=True)
    st.caption("Queue order determines priority among waiting customers who accept an available time.")
labels = {c["id"]: f'{c["id"]} — {c["reply"] or ("No answer" if c["key"] is None else "Key " + c["key"])}' for c in examples}
mode = st.radio("Simulation", ["Try a customer response", "Run all assignment cases"], horizontal=True)
if mode == "Try a customer response":
    example_id = st.selectbox("Start from an example", list(labels), format_func=labels.get)
    example = next(c for c in examples if c["id"] == example_id)
    with st.form("call"):
        visit_id = st.selectbox("Booking", [v["id"] for v in fixture["visits"]],
            index=[v["id"] for v in fixture["visits"]].index(example["visit_id"]),
            format_func=lambda ident: next(f'{v["id"]} · {v["customer"]} · {TECHS[v["tech"]]} · {v["slot"]}' for v in fixture["visits"] if v["id"] == ident))
        no_answer = st.checkbox("Customer does not answer", value=example["key"] is None)
        key = st.text_input("Phone key — 1 confirm, 2 cancel, 3 reschedule", value=example["key"] or "")
        reply = st.text_area("Customer reply", value=example["reply"], height=120)
        st.caption("Local parser example: Problem: fridge is warm; Landmark: Oak School; Slot: 11:00")
        submitted = st.form_submit_button("Run call", type="primary")
    inputs = [Case(id=example_id, visit_id=visit_id, key=None if no_answer else key, reply=reply)] if submitted else []
else:
    submitted = st.button("Run all 10 mock calls", type="primary")
    inputs = [Case.model_validate(c) for c in examples] if submitted else []

if submitted:
    try:
        states, schedule, traces = execute(inputs)
        st.session_state["trace_spans"] = [{"name": r.name, "trace_id": str(r.trace_id), "error": r.error} for r in traces]
        st.session_state["result"] = (states, schedule)
    except Exception as error:
        st.error(f"Run failed: {error}")
        st.stop()
if "result" in st.session_state:
    states, schedule = st.session_state["result"]
    st.subheader("Agent results")
    for state in states:
        with st.expander(f'{state["case"]["id"]} · {state["action"]}', expanded=len(states) == 1):
            st.write(state["reason"])
            st.caption("Submitted customer response")
            st.json({"booking": state["case"]["visit_id"], "key": state["case"]["key"], "reply": state["case"]["reply"]})
            st.caption("Agent conversation")
            for message in state["messages"]:
                st.info(message)
            if state.get("handoff"):
                st.warning(f'Human review · {state["handoff"]["priority"]}')
            st.caption("Structured detail extraction")
            st.json(state.get("details") or {})
            if state.get("faq"):
                st.caption("FAQ retrieval evidence")
                st.json(state["faq"])
            st.caption("Final decision and handoff")
            st.json({"call_outcome": state["call_outcome"], "action": state["action"], "reason": state["reason"], "handoff": state.get("handoff")})
            spans = [row for row in st.session_state.get("trace_spans", []) if row["trace_id"] == state["trace_id"]]
            if spans:
                st.caption("Recorded workflow spans")
                st.dataframe([{"Step": row["name"], "Error": row["error"] or ""} for row in spans], hide_index=True)
    st.subheader("Technician schedule")
    confirmed = sum(row["status"] == "confirmed" for row in schedule)
    offers = sum(row["status"] == "waitlist_offer" for row in schedule)
    held = sum(row["status"] == "held" for row in schedule)
    a, b, c = st.columns(3)
    a.metric("Confirmed", confirmed)
    b.metric("Waiting list offers", offers)
    c.metric("Held for follow-up", held)
    st.caption("Confirmed visits are agreed. Waiting list offers need acceptance. Held reservations block their time until follow-up.")
    st.dataframe([{"Technician": TECHS[row["tech"]], "Time": row["slot"], "Customer": row["customer"], "Status": row["status"], "Reason": row["reason"]} for row in schedule], hide_index=True, width="stretch")
    st.download_button("Download results", json.dumps({"cases": states, "schedule": schedule}, ensure_ascii=False, indent=2),
        file_name="simulation-results.json", mime="application/json")
st.caption("Text simulation with mock bookings. Enter English or Hindi replies, or run all assignment cases.")

with st.expander("Inspect workflow and database design"):
    st.write("LangGraph routes each reply through calling, detail extraction and decision nodes. Exceptions go through a human handoff. A batch allocation pass then resolves moves and waiting list offers.")
    st.code("call -> detail -> decide -> handoff when needed\nbatch allocation -> technician schedule", language="text")
    st.write("This website runs the local parser. The command-line model option uses LangChain structured output. FAQ replies come from a curated LangChain retriever.")
    st.write("PostgreSQL owns related booking records and slot uniqueness. MongoDB holds conversation documents and decision logs. The examples below show the supplied schema and sample evidence.")
    st.code((ROOT / "tomorrow.sql").read_text(encoding="utf-8"), language="sql")
    schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
    schedule_schema = schema.split("CREATE TABLE IF NOT EXISTS final_schedule")[1].split("CREATE TABLE IF NOT EXISTS mongo_outbox")[0]
    st.code("CREATE TABLE IF NOT EXISTS final_schedule" + schedule_schema, language="sql")
    st.caption("Sample MongoDB document from the recorded simulation")
    st.json(__import__("json").loads((ROOT / "evidence/mongo-document.json").read_text(encoding="utf-8")))
    st.caption("Database services and hosted LangSmith are configured separately. This demonstration uses local trace exports.")
