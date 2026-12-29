import streamlit as st
import requests
import json
import csv
from datetime import datetime
from io import BytesIO, StringIO

API_URL = "http://localhost:8000"

def init_session_state():
    defaults = {
        "token": None,
        "user": None,
        "role": None,
        "step": "upload",
        "document_id": None,
        "query_id": None,
        "sql_query": None,
        "extracted_terms": None,
        "calculation_id": None,
        "proof_data": None,
        "validation_status": None,
        "cost_breakdowns": None
    }
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value

def api_call(method, endpoint, data=None, files=None):
    headers = {}
    if st.session_state.token:
        headers["Authorization"] = f"Bearer {st.session_state.token}"

    url = f"{API_URL}{endpoint}"

    try:
        if method == "GET":
            response = requests.get(url, headers=headers)
        elif method == "POST":
            if files:
                response = requests.post(url, headers=headers, data=data, files=files)
            else:
                response = requests.post(url, headers=headers, json=data)
        return response
    except Exception as e:
        st.error(f"API Error: {str(e)}")
        return None

def reset_wizard():
    st.session_state.step = "upload"
    st.session_state.document_id = None
    st.session_state.query_id = None
    st.session_state.sql_query = None
    st.session_state.extracted_terms = None
    st.session_state.calculation_id = None
    st.session_state.proof_data = None
    st.session_state.validation_status = None
    st.session_state.cost_breakdowns = None

def render_stepper():
    steps = ["Upload", "Validate", "Review", "Proof"]
    step_index = {"upload": 0, "validate": 1, "review": 2, "proof": 3}.get(st.session_state.step, 0)

    col_widths = [2, 1, 2, 1, 2, 1, 2]
    cols = st.columns(col_widths)

    colors = {
        "done": "✅",
        "current": "▶️",
        "upcoming": "⭕"
    }

    for i, step in enumerate(steps):
        if i < step_index:
            status = colors["done"]
        elif i == step_index:
            status = colors["current"]
        else:
            status = colors["upcoming"]

        with cols[i * 2]:
            st.markdown(f"<h3 style='text-align: center;'>{status}<br>{step}</h3>", unsafe_allow_html=True)

def login_page():

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.markdown("# 🔐 SLA Recovery Audit System")
        st.markdown("---")

        with st.container(border=True):
            st.markdown("### Login")
            username = st.text_input("Username", placeholder="admin")
            password = st.text_input("Password", type="password", placeholder="admin123")

            if st.button("Login", type="primary", width="stretch"):
                response = api_call("POST", "/api/auth/login", {
                    "username": username,
                    "password": password
                })

                if response and response.status_code == 200:
                    data = response.json()
                    st.session_state.token = data["access_token"]
                    st.session_state.user = username

                    me_response = api_call("GET", "/api/auth/me", None)
                    if me_response and me_response.status_code == 200:
                        me_data = me_response.json()
                        st.session_state.role = me_data.get("role", "reviewer")

                    st.success("Login successful!")
                    st.rerun()
                else:
                    st.error("Invalid credentials. Try admin/admin123")

        st.markdown("---")
        with st.expander("ℹ️ Demo Credentials"):
            st.markdown("**Username:** `admin`\n**Password:** `admin123`")

def step_upload():
    st.markdown("### 📤 Step 1: Upload & Parse")
    st.markdown("Upload your SLA document and billing data to get started.")

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.markdown("#### Documents")
            sla_doc = st.file_uploader("📄 SLA Document (PDF/TXT)", type=["pdf", "txt"], key="sla_uploader")
            data_csv = st.file_uploader("📊 Billing Data (CSV)", type=["csv"], key="csv_uploader")

            if data_csv:
                try:
                    csv_content = StringIO(data_csv.getvalue().decode('utf-8'))
                    reader = csv.reader(csv_content)
                    headers = next(reader)
                    st.success(f"✅ CSV loaded ({len(headers)} columns)")
                    with st.expander("📊 Show CSV Columns"):
                        st.write("**Available columns for SQL query:**")
                        for i, header in enumerate(headers, 1):
                            st.caption(f"{i}. `{header}`")
                except:
                    st.warning("⚠️ Could not read CSV headers")

    with col2:
        with st.container(border=True):
            st.markdown("#### Options")
            use_custom_prompt = st.checkbox("Use Custom Prompt")
            if use_custom_prompt:
                custom_prompt = st.text_area("Custom Prompt", height=120, placeholder="Enter your custom prompt...")
            else:
                custom_prompt = None
                st.info("📝 Using default SLA parsing prompt")

    if st.button("Upload & Parse", type="primary", width="stretch", key="upload_btn"):
        if not sla_doc or not data_csv:
            st.error("❌ Please upload both documents")
            return

        with st.spinner("Uploading documents..."):
            files = {
                "document": (sla_doc.name, sla_doc.getvalue(), "application/octet-stream"),
                "data_csv": (data_csv.name, data_csv.getvalue(), "text/csv")
            }

            data = {}
            if custom_prompt:
                data["custom_prompt"] = custom_prompt

            response = api_call("POST", "/api/documents/upload", data, files)

            if response and response.status_code == 200:
                doc = response.json()
                st.session_state.document_id = doc['id']
                st.success(f"✅ Document uploaded (ID: {doc['id']})")

                with st.spinner("Parsing document with LLM..."):
                    parse_response = api_call("POST", f"/api/documents/{doc['id']}/parse", {})
                    if parse_response and parse_response.status_code == 200:
                        parse_data = parse_response.json()
                        st.session_state.query_id = parse_data.get('query_id')
                        st.session_state.sql_query = parse_data.get('sql_query')
                        st.session_state.extracted_terms = parse_data.get('extracted_terms')
                        st.success("✅ Document parsed successfully!")
                        st.session_state.step = "validate"
                        st.rerun()
                    else:
                        st.error(f"❌ Parse failed: {parse_response.text if parse_response else 'Unknown error'}")
            else:
                st.error(f"❌ Upload failed: {response.text if response else 'Unknown error'}")

def step_validate():
    st.markdown("### ✅ Step 2: Query Verification")
    st.markdown("Review the generated SQL query before validation.")

    if not st.session_state.query_id:
        st.error("❌ No query found. Please upload a document first.")
        if st.button("← Go Back"):
            reset_wizard()
            st.rerun()
        return

    # Display in expandable sections (one line each)
    with st.expander("📝 Generated SQL Query", expanded=True):
        if st.session_state.sql_query:
            st.code(st.session_state.sql_query, language="sql")
        else:
            st.warning("No SQL query generated")

    with st.expander("📋 Extracted Terms & Clauses", expanded=True):
        if st.session_state.extracted_terms:
            if isinstance(st.session_state.extracted_terms, str):
                st.info(st.session_state.extracted_terms)
            else:
                st.write(st.session_state.extracted_terms)
        else:
            st.warning("No terms extracted")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("✅ Confirm & Validate", type="primary", width="stretch"):
            with st.spinner("Validating query..."):
                response = api_call("POST", f"/api/calculations/{st.session_state.query_id}/validate", {})

                if response and response.status_code == 200:
                    calc_data = response.json()
                    st.session_state.calculation_id = calc_data['calculation_id']
                    st.session_state.validation_status = calc_data['status']
                    st.session_state.cost_breakdowns = calc_data['cost_breakdowns']
                    st.success("✅ Validation passed!")
                    st.session_state.step = "review"
                    st.rerun()
                else:
                    error_text = response.text if response else 'Unknown error'
                    st.error(f"❌ Validation failed")
                    with st.expander("📋 Error Details (Click to expand)"):
                        st.code(error_text, language="json")
                    st.markdown("**Troubleshooting:**")
                    st.markdown("- Check if CSV column names match the SQL query")
                    st.markdown("- Verify the SLA document mentions the columns you have")
                    st.markdown("- The SQL above shows what columns it's trying to use")

    with col2:
        if st.button("← Back to Upload", width="stretch"):
            reset_wizard()
            st.rerun()

def render_plain_summary(summary):
    """Clear panel: benchmark vs. what happened vs. deduction, in plain words."""
    if not summary:
        return
    if summary.get("error"):
        st.warning(f"⚠️ The plain-language summary could not be generated: {summary['error']}")
        return

    total = str(summary.get("total_deduction") or "None").strip()
    no_deduction = total.lower() in ("", "none", "0", "0.0", "0.00")

    with st.container(border=True):
        st.markdown("#### 🧾 Audit Summary")
        headline = summary.get("headline", "")
        if no_deduction:
            st.success(headline or "No deduction applies. The SLA was met.")
        else:
            st.error(headline or f"Deduction applies: {total}")

        st.metric("Total deduction", total)

        items = summary.get("items") or []
        if items:
            st.table([
                {
                    "Period": item.get("period", ""),
                    "Benchmark (SLA target)": item.get("benchmark", ""),
                    "What actually happened": item.get("what_happened", ""),
                    "Deduction": item.get("deduction", ""),
                }
                for item in items
            ])

        if summary.get("notes"):
            st.caption(f"Notes: {summary['notes']}")

def step_review():
    st.markdown("### 📊 Step 3: Cost Review & Approval")
    st.markdown("Review the calculated costs and provide your approval decision.")

    if not st.session_state.calculation_id:
        st.error("❌ No calculation found. Please validate a query first.")
        if st.button("← Go Back"):
            reset_wizard()
            st.rerun()
        return

    response = api_call("GET", f"/api/calculations/{st.session_state.calculation_id}", None)

    if not response or response.status_code != 200:
        st.error("❌ Failed to load calculation")
        return

    calc = response.json()

    decision_response = api_call("GET", f"/api/approvals/{st.session_state.calculation_id}", None)
    decision = decision_response.json() if decision_response and decision_response.status_code == 200 else {"status": "pending"}
    status_labels = {
        "pending": "⏳ Pending review",
        "on_hold": "⏸ On hold (review later)",
        "approved": "✅ Approved",
        "rejected": "❌ Rejected",
    }
    banner = f"**Decision status:** {status_labels.get(decision['status'], decision['status'])}"
    if decision.get("decided_by"):
        banner += f" · by {decision['decided_by']}"
    if decision.get("comment"):
        banner += f"  \n**Comment:** {decision['comment']}"
    st.info(banner)

    with st.spinner("Preparing the audit summary..."):
        summary_response = api_call("GET", f"/api/calculations/{st.session_state.calculation_id}/summary", None)
    if summary_response and summary_response.status_code == 200:
        render_plain_summary(summary_response.json())
    elif summary_response is not None:
        st.warning(f"⚠️ Summary not available: {summary_response.text}")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Validation Status", calc['validation_status'].upper())
    with col2:
        st.metric("Cost Types", len(calc['cost_breakdowns']))
    with col3:
        # Format total cost based on primary cost type (if any)
        total_cost = sum([bd['calculated_value'] for bd in calc['cost_breakdowns']])
        primary_currency = calc['cost_breakdowns'][0].get('currency') if calc['cost_breakdowns'] else None
        if primary_currency:
            total_label = f"{primary_currency} {total_cost:,.2f}"
        else:
            total_label = f"{total_cost:,.2f}"
        st.metric("Total", total_label)

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.markdown("#### Cost Breakdown")
            breakdown_data = []
            for bd in calc['cost_breakdowns']:
                currency = bd.get('currency')
                value = bd['calculated_value']
                # Format value with currency if present
                if currency:
                    formatted_value = f"{currency} {value:,.2f}"
                else:
                    # For non-monetary types, show value with unit label
                    formatted_value = f"{value:,.0f} {bd['cost_type']}"

                breakdown_data.append({
                    "Type": bd['cost_type'],
                    "Total": formatted_value
                })
            st.table(breakdown_data)

    with col2:
        with st.container(border=True):
            st.markdown("#### Cost Chart")
            import plotly.graph_objects as go

            cost_types = [bd['cost_type'] for bd in calc['cost_breakdowns']]
            calculated_values = [bd['calculated_value'] for bd in calc['cost_breakdowns']]

            fig = go.Figure(data=[
                go.Bar(x=cost_types, y=calculated_values, marker_color='#0066cc')
            ])
            fig.update_layout(
                title="Costs by Type",
                xaxis_title="Cost Type",
                yaxis_title="Amount ($)",
                height=350,
                showlegend=False
            )
            st.plotly_chart(fig, width="stretch")

    st.divider()

    if st.session_state.role in ["approver", "admin"]:
        with st.container(border=True):
            st.markdown("#### Approval Decision")

            col1, col2 = st.columns([2, 1])
            with col1:
                comment = st.text_area("Comments", placeholder="Enter approval decision comments...", height=100)

            with col2:
                st.write("**Status:**")
                status = st.radio("Select", ["approved", "rejected"], label_visibility="collapsed")

            col1, col2, col3 = st.columns(3)
            with col3:
                if st.button("⏸ Review later", width="stretch"):
                    response = api_call("POST", f"/api/approvals/{st.session_state.calculation_id}/approve", {
                        "status": "on_hold",
                        "comment": comment
                    })
                    if response and response.status_code == 200:
                        st.success("⏸ Saved as on hold. Open the Review Queue to decide later.")
                    else:
                        st.error(f"❌ Could not save: {response.text if response else 'Unknown error'}")

            with col1:
                if st.button("✅ Approve", type="primary", width="stretch"):
                    response = api_call("POST", f"/api/approvals/{st.session_state.calculation_id}/approve", {
                        "status": "approved",
                        "comment": comment
                    })
                    if response and response.status_code == 200:
                        st.success("✅ Calculation approved!")

                        proof_response = api_call("GET", f"/api/proofs/by-calculation/{st.session_state.calculation_id}", None)
                        if proof_response and proof_response.status_code == 200:
                            st.session_state.proof_data = proof_response.json().get('proof_data')
                            st.session_state.step = "proof"
                            st.rerun()
                    else:
                        st.error(f"❌ Approval failed: {response.text if response else 'Unknown error'}")

            with col2:
                if st.button("❌ Reject", width="stretch"):
                    response = api_call("POST", f"/api/approvals/{st.session_state.calculation_id}/approve", {
                        "status": "rejected",
                        "comment": comment
                    })
                    if response and response.status_code == 200:
                        st.warning("⚠️ Calculation rejected and returned for revision.")
                        reset_wizard()
                        st.rerun()
                    else:
                        st.error(f"❌ Rejection failed: {response.text if response else 'Unknown error'}")

    else:
        with st.container(border=True):
            st.info("⏳ Waiting for approver review... Your role is 'reviewer'. Ask an approver to review this calculation.")

def step_proof():
    st.markdown("### 📋 Step 4: Audit Proof Generated")
    st.markdown("Your SLA audit proof has been successfully generated.")

    if not st.session_state.proof_data:
        st.error("❌ No proof data found.")
        if st.button("← Go Back"):
            reset_wizard()
            st.rerun()
        return

    proof_data = st.session_state.proof_data if isinstance(st.session_state.proof_data, dict) else json.loads(st.session_state.proof_data)
    render_plain_summary(proof_data.get("plain_summary"))

    col1, col2 = st.columns([2, 1])

    with col1:
        with st.container(border=True):
            st.markdown("#### Proof Summary")
            st.markdown(f"**Generated:** {proof_data.get('generated_at', 'N/A')}")
            st.markdown(f"**Approver:** {proof_data.get('approver', 'N/A')}")
            st.markdown(f"**Status:** ✅ Approved")

    with col2:
        with st.container(border=True):
            st.markdown("#### Download")
            proof_json = json.dumps(proof_data, indent=2)
            st.download_button(
                label="📥 Download JSON",
                data=proof_json,
                file_name=f"proof_{st.session_state.calculation_id}.json",
                mime="application/json",
                width="stretch"
            )

    with st.expander("📄 View Full Proof"):
        st.json(proof_data)

    st.divider()

    if st.button("🔄 Start New Submission", type="primary", width="stretch"):
        reset_wizard()
        st.rerun()

def step_queue():
    st.markdown("### 📋 Review Queue")
    st.markdown("Validated calculations waiting for a decision, put on hold for later review, or already decided.")

    response = api_call("GET", "/api/approvals/queue", None)
    if not response or response.status_code != 200:
        st.error("❌ Failed to load the review queue")
        return

    items = response.json()
    if not items:
        st.info("No validated calculations yet. Upload and validate a document first.")
        return

    labels = {
        "pending": "⏳ Pending",
        "on_hold": "⏸ On hold",
        "approved": "✅ Approved",
        "rejected": "❌ Rejected",
    }
    view = st.radio("Show", ["Open (pending + on hold)", "All"], horizontal=True)
    shown = [i for i in items if view == "All" or i["status"] in ("pending", "on_hold")]
    if not shown:
        st.info("Nothing open in the queue.")
        return

    for item in shown:
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 2, 1])
            with col1:
                st.markdown(f"**{item['document_name']}** · calculation #{item['calculation_id']}")
                st.caption(f"Created {item['created_at']}")
                if item.get("comment"):
                    st.caption(f"Comment: {item['comment']}")
            with col2:
                st.markdown(labels.get(item["status"], item["status"]))
                if item.get("decided_by"):
                    st.caption(f"by {item['decided_by']}")
            with col3:
                if st.button("Open", key=f"open_{item['calculation_id']}", width="stretch"):
                    st.session_state.calculation_id = item["calculation_id"]
                    if item["status"] == "approved":
                        proof_response = api_call("GET", f"/api/proofs/by-calculation/{item['calculation_id']}", None)
                        if proof_response and proof_response.status_code == 200:
                            st.session_state.proof_data = proof_response.json().get("proof_data")
                            st.session_state.step = "proof"
                            st.rerun()
                        st.error("❌ Could not load the proof for this calculation")
                    else:
                        st.session_state.step = "review"
                        st.rerun()

def main():
    init_session_state()

    if not st.session_state.token:
        login_page()
    else:
        with st.sidebar:
            st.markdown("# 📋 SLA Audit System")
            st.divider()

            st.markdown(f"**User:** {st.session_state.user}")
            st.markdown(f"**Role:** {st.session_state.role or 'unknown'}")
            st.divider()

            st.markdown("### Progress")
            steps = ["Upload", "Validate", "Review", "Proof"]
            step_map = {"upload": 0, "validate": 1, "review": 2, "proof": 3}
            current_step_index = step_map.get(st.session_state.step, -1)

            for i, step in enumerate(steps):
                if i < current_step_index:
                    st.markdown(f"✅ {step}")
                elif i == current_step_index:
                    st.markdown(f"▶️ **{step}** (current)")
                else:
                    st.markdown(f"⭕ {step}")

            st.divider()

            if st.button("📋 Review Queue", width="stretch"):
                st.session_state.step = "queue"
                st.rerun()

            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔄 New", width="stretch"):
                    reset_wizard()
                    st.rerun()

            with col2:
                if st.button("🚪 Logout", width="stretch"):
                    st.session_state.token = None
                    st.session_state.user = None
                    st.session_state.role = None
                    reset_wizard()
                    st.rerun()

        if st.session_state.step == "upload":
            step_upload()
        elif st.session_state.step == "validate":
            step_validate()
        elif st.session_state.step == "review":
            step_review()
        elif st.session_state.step == "proof":
            step_proof()
        elif st.session_state.step == "queue":
            step_queue()

if __name__ == "__main__":
    st.set_page_config(
        page_title="SLA Recovery Audit System",
        page_icon="📋",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    main()
