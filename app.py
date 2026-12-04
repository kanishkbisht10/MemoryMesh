"""Day 5: Streamlit UI for MemoryMesh — Graph, Timeline, Contradiction Log, As-Of Slider & Benchmark."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from memorymesh.config import (
    CACHE_PATH,
    CONSTRAINTS_PATH,
    DB_PATH,
    EVAL_RESULTS_PATH,
    QUESTIONS_PATH,
    SCENARIO_PATH,
    SOURCE_RELIABILITY,
)
from memorymesh.constraints import SUPPORTED_COMPARATORS, SUPPORTED_OPS
from memorymesh.diffing import diff_to_csv, diff_to_markdown
from memorymesh.schema import MemoryNode, parse_iso
from memorymesh.service import MemoryService

st.set_page_config(
    page_title="MemoryMesh — Conflict-Aware Long-Term AI Memory",
    page_icon="🧠",
    layout="wide",
)

STATUS_COLORS = {
    "current": "#10b981",     # Emerald
    "historical": "#64748b",  # Slate
    "disputed": "#f59e0b",    # Amber
    "rejected": "#ef4444",    # Red
}

EDGE_COLORS = {
    "supersedes": "#3b82f6",
    "contradicts": "#ef4444",
    "depends_on": "#a855f7",
}


@st.cache_resource
def get_service() -> MemoryService:
    return MemoryService(
        db_path=DB_PATH,
        cache_path=CACHE_PATH,
        enable_nli=True,
        use_live_api=True,
    )


def ensure_precomputed(service: MemoryService) -> None:
    if not service.list_memories() and SCENARIO_PATH.exists():
        if CONSTRAINTS_PATH.exists():
            service.load_constraints(CONSTRAINTS_PATH)
        messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
        service.ingest_scenario(messages, reset=True)
        service.run_benchmark(messages, QUESTIONS_PATH, EVAL_RESULTS_PATH)


def build_pyvis_html(
    nodes: list[MemoryNode],
    edges: list[dict],
    as_of_iso: str | None,
) -> str:
    net = Network(height="540px", width="100%", directed=True, bgcolor="#0f172a", font_color="#e2e8f0")
    net.barnes_hut(gravity=-3200, central_gravity=0.25, spring_length=150)

    visible_ids = set()
    as_of_dt = parse_iso(as_of_iso) if as_of_iso else None

    for node in nodes:
        start_dt = parse_iso(node.valid_from)
        if as_of_dt and start_dt > as_of_dt:
            continue

        # Determine effective status as of slider date
        eff_status = node.status
        if as_of_dt:
            if node.valid_to and parse_iso(node.valid_to) <= as_of_dt:
                eff_status = "historical"
            elif node.status == "historical" and (not node.valid_to or parse_iso(node.valid_to) > as_of_dt):
                eff_status = "current"

        color = STATUS_COLORS.get(eff_status, "#94a3b8")
        border_color = "#ef4444" if node.needs_review else color
        border_width = 4 if node.needs_review else 2

        label = f"{node.subject}.{node.attribute}\n= {node.value}"
        if node.context != "global":
            label += f" [{node.context}]"
        title = (
            f"<b>{node.id}</b> ({eff_status})<br>"
            f"<b>{node.subject}.{node.attribute}</b> = {node.value}<br>"
            f"Context: {node.context}<br>"
            f"Source: {node.source} (rel={node.source_reliability:.2f})<br>"
            f"Confidence: {node.confidence:.2f}<br>"
            f"Valid: {node.valid_from} -> {node.valid_to or 'present'}<br>"
            f"Needs Review: {node.needs_review}"
        )
        if node.review_reason:
            title += f"<br>Review Reason: {node.review_reason}"

        net.add_node(
            node.id,
            label=label,
            title=title,
            color={"background": color, "border": border_color},
            borderWidth=border_width,
            shape="box",
        )
        visible_ids.add(node.id)

    for edge in edges:
        if edge["source_id"] in visible_ids and edge["target_id"] in visible_ids:
            etype = edge["edge_type"]
            net.add_edge(
                edge["source_id"],
                edge["target_id"],
                label=etype,
                title=edge.get("reason", ""),
                color=EDGE_COLORS.get(etype, "#94a3b8"),
                dashes=(etype == "contradicts"),
                arrows="to",
            )

    return net.generate_html()


def main() -> None:
    service = get_service()
    ensure_precomputed(service)

    st.title("🧠 MemoryMesh: Conflict-Aware Long-Term AI Memory")
    st.caption(
        "Every claim is extracted, normalized, compared via hybrid rules + local NLI, and resolved via "
        "REPLACE / MODIFY / COEXIST / REJECT / DISPUTED with full temporal provenance."
    )

    all_memories = service.list_memories()
    all_decisions = service.list_decisions()
    all_edges = service.list_edges()

    # Sidebar controls
    st.sidebar.header("⏱️ Time-Travel & Filters")
    use_time_travel = st.sidebar.checkbox("Enable 'As-Of' Time Travel", value=False)

    as_of_iso: str | None = None
    if all_memories:
        dates = sorted({m.valid_from[:10] for m in all_memories})
        min_d = datetime.strptime(dates[0], "%Y-%m-%d").date()
        max_d = datetime.strptime(dates[-1], "%Y-%m-%d").date()
        if use_time_travel:
            chosen_date = st.sidebar.slider(
                "As-Of Date",
                min_value=min_d,
                max_value=max_d,
                value=max_d,
                format="YYYY-MM-DD",
            )
            as_of_iso = f"{chosen_date.isoformat()}T23:59:59"
            st.sidebar.info(f"Viewing memory state as of **{chosen_date.isoformat()}**")

    ctx_filter = st.sidebar.selectbox("Context Filter", ["all", "global", "prod", "staging", "dev"])

    if st.sidebar.button("🔄 Rebuild Precomputed Demo", width="stretch"):
        if SCENARIO_PATH.exists():
            service.store.reset(preserve_constraints=False)
            if CONSTRAINTS_PATH.exists():
                service.load_constraints(CONSTRAINTS_PATH)
            messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
            service.ingest_scenario(messages, reset=True)
            service.run_benchmark(messages, QUESTIONS_PATH, EVAL_RESULTS_PATH)
            st.rerun()

    # Top KPI strip
    current_cnt = sum(1 for m in all_memories if m.status == "current")
    hist_cnt = sum(1 for m in all_memories if m.status == "historical")
    disp_cnt = sum(1 for m in all_memories if m.status == "disputed")
    rej_cnt = sum(1 for d in all_decisions if d.decision == "REJECT")
    rev_cnt = sum(1 for m in all_memories if m.needs_review)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Current Facts", current_cnt)
    c2.metric("Historical Facts", hist_cnt)
    c3.metric("Disputed Facts", disp_cnt)
    c4.metric("Rejected Claims", rej_cnt)
    c5.metric("Needs Review Flags", rev_cnt)

    filtered_memories = [
        m for m in all_memories if ctx_filter == "all" or m.context == ctx_filter
    ]

    tab_ask, tab_graph, tab_timeline, tab_log, tab_review, tab_diff, tab_constraints, tab_query, tab_bench, tab_eval = st.tabs(
        [
            "💬 Ask",
            "🕸️ Memory Graph",
            "📅 Validity Timeline",
            "⚠️ Contradiction & Decision Log",
            "🧑‍⚖️ Review Queue",
            "🔀 Compare Dates",
            "🛡️ Constraints",
            "🔍 As-Of Query & Live Ingest",
            "📊 30-Question Benchmark",
            "📈 Evaluation",
        ]
    )

    with tab_ask:
        st.subheader("Grounded Answer Synthesis with Uncertainty & Citations")
        ask_col1, ask_col2 = st.columns([3, 1])
        ask_q = ask_col1.text_input(
            "Ask MemoryMesh",
            value="What Python version does ServerA use right now?",
            key="ask_tab_input",
        )
        ask_ctx = ask_col2.selectbox("Context Filter", ["auto", "global", "prod", "staging"], key="ask_tab_ctx")
        if ask_q.strip():
            ans = service.answer_question(
                question=ask_q.strip(),
                as_of=as_of_iso,
                context=None if ask_ctx == "auto" else ask_ctx,
                top_k=5,
            )
            status_badge = {
                "current": "🟢 CURRENT",
                "historical": "⚫ HISTORICAL",
                "disputed": "🟠 DISPUTED",
                "unknown": "⚪ UNKNOWN",
            }.get(ans.status, ans.status.upper())
            m1, m2, m3 = st.columns(3)
            m1.metric("Status", status_badge)
            m2.metric("Confidence", f"{ans.confidence:.2f}")
            m3.metric("Needs Review", "Yes" if ans.needs_review else "No")
            if ans.status == "disputed":
                st.warning(ans.answer_text)
            elif ans.status == "unknown":
                st.info(ans.answer_text)
            else:
                st.success(ans.answer_text)
            if ans.citations:
                st.markdown("#### Citations & Provenance")
                cite_rows = [
                    {
                        "Node ID": c.node_id,
                        "Fact": f"{c.subject}.{c.attribute} = {c.value}",
                        "Context": c.context,
                        "Status": c.status,
                        "Source": c.source,
                        "Confidence": round(c.confidence, 2),
                        "Valid Window": f"{c.valid_from} -> {c.valid_to or 'present'}",
                    }
                    for c in ans.citations
                ]
                st.dataframe(pd.DataFrame(cite_rows), width="stretch", hide_index=True)

    with tab_graph:
        st.subheader("Interactive Provenance & Conflict Graph")
        g_col1, g_col2 = st.columns([3, 1])
        g_col1.markdown(
            "🟢 **Current** &nbsp;|&nbsp; ⚫ **Historical** &nbsp;|&nbsp; 🟠 **Disputed** "
            "&nbsp;|&nbsp; 🔴 **Border = Needs Review** &nbsp;|&nbsp; "
            "Edges: `supersedes` (blue), `contradicts` (red dashed), `depends_on` (purple)"
        )
        show_consolidated = g_col2.checkbox("Show consolidated nodes", value=False)
        graph_memories = (
            filtered_memories
            if show_consolidated
            else [m for m in filtered_memories if m.consolidated_into is None]
        )
        html = build_pyvis_html(graph_memories, all_edges, as_of_iso)
        if hasattr(st, "iframe"):
            st.iframe(html, height=560)
        else:
            components.html(html, height=560, scrolling=True)

        with st.expander("🩺 Graph Health & Historical Consolidation", expanded=False):
            health = service.get_graph_health()
            h1, h2, h3 = st.columns(3)
            h1.metric("Dependency Cycles", health["cycle_count"])
            h2.metric("Graph Nodes / Edges", f"{health['nodes_count']} / {health['edges_count']}")
            h3.metric("Epoch Summaries", health["epoch_summaries_count"])

            con1, con2 = st.columns(2)
            if con1.button("🔍 Preview Consolidation (Dry Run)"):
                preview = service.consolidate(dry_run=True)
                st.info(f"Dry run found **{preview['candidates_count']}** eligible historical chain(s):")
                for s in preview["summaries"]:
                    st.write(f"- {s['summary_text']} *(nodes: {len(s['node_ids'])})*")
            if con2.button("🗜️ Apply Consolidation"):
                applied = service.consolidate(dry_run=False)
                st.success(f"Consolidated **{applied['consolidated_count']}** historical chain(s) non-destructively.")
                st.rerun()

            summaries = service.list_epoch_summaries()
            if summaries:
                st.markdown("#### Epoch Summaries")
                for es in summaries:
                    st.write(f"- **`{es['id']}`**: {es['summary_text']} *(recoverable nodes: `{', '.join(es['node_ids'])}`)*")

    with tab_timeline:
        st.subheader("Temporal Validity Intervals")
        if filtered_memories:
            max_ts = max(m.valid_from for m in all_memories)
            end_horizon = (parse_iso(max_ts).replace(day=min(28, parse_iso(max_ts).day + 5))).isoformat()
            tl_rows = []
            for m in filtered_memories:
                tl_rows.append(
                    {
                        "Fact": f"{m.subject}.{m.attribute} [{m.context}]",
                        "Value": m.value,
                        "Start": m.valid_from,
                        "Finish": m.valid_to or end_horizon,
                        "Status": m.status,
                        "Source": m.source,
                        "Confidence": m.confidence,
                    }
                )
            df_tl = pd.DataFrame(tl_rows)
            fig = px.timeline(
                df_tl,
                x_start="Start",
                x_end="Finish",
                y="Fact",
                color="Status",
                hover_data=["Value", "Source", "Confidence"],
                color_discrete_map=STATUS_COLORS,
                height=max(420, 28 * df_tl["Fact"].nunique()),
            )
            fig.update_yaxes(autorange="reversed")
            if as_of_iso:
                fig.add_vline(x=as_of_iso, line_dash="dash", line_color="#38bdf8")
            st.plotly_chart(fig, width="stretch")

    with tab_log:
        st.subheader("Dependency Review Alerts")
        flagged_nodes = [m for m in all_memories if m.needs_review]
        open_rev_cnt = len(service.list_review_items(status="open"))
        if open_rev_cnt:
            st.info(
                f"There are **{open_rev_cnt} open item(s)** awaiting human adjudication in the **🧑‍⚖️ Review Queue** tab."
            )
        if flagged_nodes:
            for fn in flagged_nodes:
                st.warning(
                    f"**{fn.subject}.{fn.attribute}** = `{fn.value}` (`{fn.id}`) — {fn.review_reason}"
                )
        else:
            st.success("No dependent memories currently flagged for review.")

        st.subheader("Decision & Contradiction Log")
        dec_types = st.multiselect(
            "Filter by decision",
            [
                "CREATE",
                "REPLACE",
                "MODIFY",
                "COEXIST",
                "DISPUTED",
                "REJECT",
                "HUMAN_RESOLVE",
                "HUMAN_VERIFY",
                "HUMAN_REANCHOR",
                "CONSTRAINT_ALERT",
                "CYCLE_REJECTED",
            ],
            default=[
                "REPLACE",
                "MODIFY",
                "COEXIST",
                "DISPUTED",
                "REJECT",
                "HUMAN_RESOLVE",
                "HUMAN_VERIFY",
                "HUMAN_REANCHOR",
                "CONSTRAINT_ALERT",
            ],
        )
        log_rows = [
            {
                "Timestamp": d.timestamp,
                "Decision": d.decision,
                "Relation": d.relation,
                "Source": d.source,
                "Claim": d.claim_summary,
                "Explanation": d.explanation,
                "Flagged Dependents": ", ".join(d.flagged_dependents) if d.flagged_dependents else "-",
            }
            for d in all_decisions
            if d.decision in dec_types
        ]
        st.dataframe(pd.DataFrame(log_rows), width="stretch", hide_index=True)

    with tab_review:
        st.subheader("Human-in-the-Loop Review Queue")
        show_resolved = st.checkbox("Show resolved review items", value=False)
        items = service.list_review_items(status=None if show_resolved else "open")
        if not items:
            st.success("Review queue is clear — no open disputes or flagged dependencies.")
        for item in items:
            badge = "🟡 OPEN" if item.status == "open" else "🟢 RESOLVED"
            with st.expander(f"{badge} | `{item.item_type}` | {item.summary}", expanded=(item.status == "open")):
                if item.item_type == "dispute":
                    nodes = [n for nid in item.node_ids if (n := service.get_memory(nid)) is not None]
                    if nodes:
                        cols = st.columns(len(nodes))
                        for col, nd in zip(cols, nodes):
                            with col:
                                st.markdown(f"**`{nd.id}`** (`{nd.status}`)")
                                st.write(f"**Value:** `{nd.value}`")
                                st.write(f"**Source:** `{nd.source}` (rel `{nd.source_reliability:.2f}`)")
                                st.write(f"**Confidence:** `{nd.confidence:.2f}` | **Valid from:** `{nd.valid_from}`")
                    if item.status == "open" and nodes:
                        with st.form(f"resolve_{item.id}"):
                            winner_id = st.selectbox(
                                "Select Winning Fact",
                                [n.id for n in nodes],
                                format_func=lambda nid: next(
                                    f"{n.value} ({n.source}, {n.id})" for n in nodes if n.id == nid
                                ),
                            )
                            r_col1, r_col2 = st.columns(2)
                            reviewer = r_col1.text_input("Reviewer", value="oncall-eng", key=f"rev_{item.id}")
                            note = r_col2.text_input("Resolution Note", value="Confirmed canonical owner", key=f"note_{item.id}")
                            if st.form_submit_button("Resolve Dispute"):
                                service.resolve_dispute(item.id, winner_id, reviewer, note)
                                st.rerun()
                elif item.item_type == "needs_review" and item.node_ids:
                    dep_node = service.get_memory(item.node_ids[0])
                    if dep_node:
                        st.write(
                            f"**Dependent Fact:** `{dep_node.subject}.{dep_node.attribute}` = `{dep_node.value}` "
                            f"(`{dep_node.id}`, state=`{dep_node.review_state}`)"
                        )
                        st.write(f"**Reason:** {dep_node.review_reason}")
                        if item.status == "open":
                            c_ver, c_rean = st.columns(2)
                            with c_ver:
                                with st.form(f"verify_{item.id}"):
                                    v_rev = st.text_input("Reviewer", value="oncall-eng", key=f"vrev_{item.id}")
                                    v_note = st.text_input("Verification Note", value="Tested compatible with new upstream", key=f"vnote_{item.id}")
                                    if st.form_submit_button("✅ Verify (Keep Fact)"):
                                        service.verify_node(dep_node.id, v_rev, v_note)
                                        st.rerun()
                            with c_rean:
                                current_upstreams = [m for m in service.list_memories(statuses=["current"]) if m.id != dep_node.id]
                                with st.form(f"reanchor_{item.id}"):
                                    target_up = st.selectbox(
                                        "New Upstream Memory",
                                        [m.id for m in current_upstreams],
                                        format_func=lambda mid: next(
                                            f"{m.subject}.{m.attribute}={m.value} ({m.id})" for m in current_upstreams if m.id == mid
                                        ),
                                        key=f"up_{item.id}",
                                    )
                                    ra_rev = st.text_input("Reviewer", value="oncall-eng", key=f"rarev_{item.id}")
                                    ra_note = st.text_input("Re-anchor Note", value="Re-anchored to latest upstream", key=f"ranote_{item.id}")
                                    if st.form_submit_button("🔗 Re-anchor Dependency"):
                                        service.reanchor_dependency(dep_node.id, target_up, ra_rev, ra_note)
                                        st.rerun()
                if item.status == "resolved":
                    st.caption(f"Resolved by `{item.reviewer}` at `{item.resolved_at}` — {item.note}")

        st.divider()
        st.subheader("Source Reliability Learning (Beta Posteriors)")
        rel_col1, rel_col2 = st.columns([4, 1])
        rel_col1.caption("Tracks Beta(alpha, beta) reliability updates from human adjudications & confirmations.")
        if rel_col2.button("Reset Reliability Priors"):
            service.reset_reliability_stats()
            st.rerun()
        rel_stats = service.get_source_reliabilities()
        if rel_stats:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Source": r["source_key"],
                            "Prior": r["prior_score"],
                            "Learned Effective": r["effective_score"],
                            "Posterior Mean": r["posterior_score"],
                            "Updates": r["updates_count"],
                            "Updated At": r["updated_at"],
                        }
                        for r in rel_stats
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
        rel_hist = service.get_reliability_history()
        if rel_hist:
            hist_df = pd.DataFrame(rel_hist)
            fig_rel = px.line(
                hist_df,
                x="timestamp",
                y="new_score",
                color="source_key",
                markers=True,
                title="Source Reliability History",
            )
            st.plotly_chart(fig_rel, width="stretch")

    with tab_diff:
        st.subheader("Two-Point Time-Diff Audit View")
        if all_memories:
            dates = sorted({m.valid_from[:10] for m in all_memories})
            d_min = datetime.strptime(dates[0], "%Y-%m-%d").date()
            d_max = datetime.strptime(dates[-1], "%Y-%m-%d").date()
            dc1, dc2 = st.columns(2)
            date_a = dc1.date_input("Date A (Start)", value=d_min, min_value=d_min, max_value=d_max)
            date_b = dc2.date_input("Date B (End)", value=d_max, min_value=d_min, max_value=d_max)

            fc1, fc2 = st.columns(2)
            all_entities = sorted({m.subject for m in all_memories})
            sel_entities = fc1.multiselect("Filter by Entity", all_entities, default=[])
            sel_decisions = fc2.multiselect(
                "Filter by Decision Type",
                ["CREATE", "COEXIST", "REPLACE", "MODIFY", "DISPUTED", "REJECT", "HUMAN_RESOLVE", "HUMAN_VERIFY", "HUMAN_REANCHOR"],
                default=[],
            )
            diff_res = service.diff_between(
                date_a.isoformat(),
                date_b.isoformat(),
                filters={
                    "entities": sel_entities,
                    "decision_types": sel_decisions,
                    "context": None if ctx_filter == "all" else ctx_filter,
                },
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Decisions in Range", diff_res["total_entries"])
            m2.metric("Snapshot A Facts", len(diff_res["snapshot_a"]))
            m3.metric("Snapshot B Facts", len(diff_res["snapshot_b"]))
            delta_cnt = (
                len(diff_res["snapshot_delta"]["added"])
                + len(diff_res["snapshot_delta"]["changed"])
                + len(diff_res["snapshot_delta"]["removed"])
            )
            m4.metric("Net Snapshot Changes", delta_cnt)

            if diff_res["entries"]:
                st.dataframe(pd.DataFrame(diff_res["entries"]), width="stretch", hide_index=True)
            else:
                st.info("No changes recorded between the selected dates.")

            ex1, ex2 = st.columns(2)
            ex1.download_button(
                "⬇️ Export Changelog (CSV)",
                data=diff_to_csv(diff_res),
                file_name=f"memorymesh_diff_{date_a}_{date_b}.csv",
                mime="text/csv",
            )
            ex2.download_button(
                "⬇️ Export Changelog (Markdown)",
                data=diff_to_markdown(diff_res),
                file_name=f"memorymesh_diff_{date_a}_{date_b}.md",
                mime="text/markdown",
            )

    with tab_constraints:
        st.subheader("Cross-Entity Compatibility Constraints")
        alerts_all = service.list_constraint_alerts(status=None)
        open_alerts = [a for a in alerts_all if a.status == "open"]
        resolved_alerts = [a for a in alerts_all if a.status == "resolved"]

        ca1, ca2 = st.columns(2)
        ca1.metric("Open Constraint Alerts", len(open_alerts))
        ca2.metric("Auto-Cleared Alerts", len(resolved_alerts))

        if open_alerts:
            st.markdown("#### 🚨 Active Violations")
            for al in open_alerts:
                st.error(f"**`{al.constraint_id}`** — {al.message} *(triggered {al.created_at})*")
        if resolved_alerts:
            st.markdown("#### ✅ Auto-Cleared Alerts")
            for al in resolved_alerts:
                st.success(f"**`{al.constraint_id}`** — {al.message} *(opened {al.created_at}, cleared {al.resolved_at})*")

        st.markdown("#### 📜 Configured Rules")
        rules = service.list_constraints(enabled_only=False)
        for rule in rules:
            rc1, rc2 = st.columns([4, 1])
            rc1.write(
                f"**`{rule.id}`** (`{rule.severity}`): `{rule.left_subject}.{rule.left_attribute}` "
                f"**`{rule.op}`** `{rule.right_subject}.{rule.right_attribute}` *(comparator={rule.comparator})* — {rule.message}"
            )
            btn_label = "Disable" if rule.enabled else "Enable"
            if rc2.button(btn_label, key=f"tog_{rule.id}"):
                service.toggle_constraint(rule.id, not rule.enabled)
                st.rerun()

        with st.expander("➕ Add / Update Constraint Rule"):
            with st.form("add_constraint_form"):
                c_id = st.text_input("Rule ID", value="custom-rule-1")
                cc1, cc2, cc3 = st.columns(3)
                ls = cc1.text_input("Left Subject", value="BillingAPI")
                la = cc2.text_input("Left Attribute", value="supported_python")
                op = cc3.selectbox("Operator", sorted(SUPPORTED_OPS), index=0)
                cc4, cc5, cc6 = st.columns(3)
                rs = cc4.text_input("Right Subject", value="ServerA")
                ra = cc5.text_input("Right Attribute", value="python_version")
                comp = cc6.selectbox("Comparator", sorted(SUPPORTED_COMPARATORS), index=3)
                sev = st.selectbox("Severity", ["high", "medium", "low"], index=0)
                msg = st.text_input("Message", value="Left must satisfy constraint against Right")
                if st.form_submit_button("Save Constraint"):
                    service.add_constraint(
                        {
                            "id": c_id.strip(),
                            "left": {"subject": ls.strip(), "attribute": la.strip()},
                            "op": op,
                            "right": {"subject": rs.strip(), "attribute": ra.strip()},
                            "comparator": comp,
                            "severity": sev,
                            "message": msg.strip(),
                        }
                    )
                    st.rerun()

    with tab_query:
        st.subheader("Time-Travel Query: MemoryMesh vs Naive RAG")
        q_col1, q_col2 = st.columns([3, 1])
        query_text = q_col1.text_input(
            "Ask a memory question",
            value="What Python version did ServerA use in March 2026?",
        )
        query_ctx = q_col2.selectbox("Query Context", ["auto", "global", "prod", "staging"])

        if query_text.strip():
            mm_res = service.retrieve(
                query=query_text,
                as_of=as_of_iso,
                context=None if query_ctx == "auto" else query_ctx,
                top_k=3,
            )
            col_mm, col_rag = st.columns(2)
            with col_mm:
                st.markdown("#### 🧠 MemoryMesh (Conflict-Aware + As-Of)")
                if mm_res:
                    for hit in mm_res:
                        st.info(
                            f"**{hit.node.subject}.{hit.node.attribute}** = `{hit.node.value}` "
                            f"[{hit.node.context}]\n\n"
                            f"Score: `{hit.score:.3f}` | Status: `{hit.node.status}` | "
                            f"Source: `{hit.node.source}` (conf `{hit.temporal_confidence:.2f}`)\n\n"
                            f"Valid: `{hit.node.valid_from}` → `{hit.node.valid_to or 'present'}`"
                        )
                else:
                    st.write("No matching active memories for the selected date/context.")

            with col_rag:
                st.markdown("#### 📄 Naive Append-Only RAG Baseline")
                if SCENARIO_PATH.exists():
                    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
                    for doc, sim in service.baseline_retrieve(messages, query_text, top_k=3):
                        st.error(f"`[{doc.timestamp}] ({doc.source})` sim=`{sim:.3f}`\n\n{doc.text}")

        st.divider()
        st.subheader("➕ Ingest New Statement Live")
        with st.form("ingest_form"):
            new_text = st.text_input("Statement", placeholder="e.g. ServerA upgraded to Python 3.13 in global infrastructure.")
            f1, f2 = st.columns(2)
            new_source = f1.selectbox("Source", list(SOURCE_RELIABILITY.keys()), index=0)
            new_ts = f2.text_input("Timestamp (ISO-8601)", value="2026-06-01T10:00:00")
            submitted = st.form_submit_button("Run 6-Step MemoryMesh Pipeline")
            if submitted and new_text.strip():
                recs = service.ingest_message(
                    text=new_text.strip(),
                    source=new_source,
                    timestamp=new_ts.strip(),
                    reference_time=new_ts.strip(),
                )
                for r in recs:
                    st.success(f"**{r.decision}** ({r.relation}) — {r.explanation}")
                st.rerun()

    with tab_bench:
        st.subheader("30-Question Benchmark: MemoryMesh vs Naive Append-Only RAG")
        eval_data = None
        if EVAL_RESULTS_PATH.exists():
            eval_data = json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))
        if st.button("▶️ Re-Run 30-Question Benchmark"):
            messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
            eval_data = service.run_benchmark(messages, QUESTIONS_PATH, EVAL_RESULTS_PATH)

        if eval_data:
            b1, b2, b3 = st.columns(3)
            b1.metric("MemoryMesh Score", f"{eval_data['memorymesh_correct']}/{eval_data['total']} ({eval_data['memorymesh_accuracy']}%)")
            b2.metric("Naive RAG Score", f"{eval_data['naive_rag_correct']}/{eval_data['total']} ({eval_data['naive_rag_accuracy']}%)")
            delta = eval_data["memorymesh_correct"] - eval_data["naive_rag_correct"]
            b3.metric("Accuracy Gain", f"+{delta} questions")

            cat_rows = [
                {
                    "Category": cat,
                    "Total": vals["total"],
                    "MemoryMesh": f"{vals['memorymesh']}/{vals['total']}",
                    "Naive RAG": f"{vals['naive_rag']}/{vals['total']}",
                }
                for cat, vals in eval_data["by_category"].items()
            ]
            st.markdown("#### Breakdown by Category")
            st.dataframe(pd.DataFrame(cat_rows), width="stretch", hide_index=True)

            st.markdown("#### Per-Question Results")
            st.dataframe(pd.DataFrame(eval_data["details"]), width="stretch", hide_index=True)

    with tab_eval:
        st.subheader("MemoryMesh v3.1 Evaluation Dashboard & Ablation Reports")
        reports_dir = Path(__file__).resolve().parent / "eval" / "reports"
        v3_test_path = reports_dir / "benchmark_v3_test_comparison.json"
        v2_test_path = reports_dir / "benchmark_v2_test_comparison.json"
        v3_ablation_path = reports_dir / "ablations_benchmark_v3_dev.json"
        v2_ablation_path = reports_dir / "ablations_benchmark_v2_dev.json"
        public_path = reports_dir / "longmemeval_public_subset.json"

        test_comp_path = v3_test_path if v3_test_path.exists() else v2_test_path
        ablation_path = v3_ablation_path if v3_ablation_path.exists() else v2_ablation_path

        if test_comp_path.exists():
            if test_comp_path == v3_test_path:
                st.markdown("#### Locked `benchmark_v3/test` Split Results (15 Categories, 200 Unseen Questions, 5 Worlds)")
            else:
                st.markdown("#### Locked `benchmark_v2/test` Split Results (14 Categories, 70 Questions)")
            test_reps = json.loads(test_comp_path.read_text(encoding="utf-8"))
            summary_rows = []
            for r in test_reps:
                ci = r["metrics"].get("qa_ci_95")
                if isinstance(ci, (list, tuple)) and len(ci) == 2:
                    ci_str = f"[{ci[0] * 100:.1f}–{ci[1] * 100:.1f}%]"
                elif isinstance(ci, dict):
                    ci_str = f"[{ci['low'] * 100:.1f}–{ci['high'] * 100:.1f}%]"
                else:
                    ci_str = ""
                summary_rows.append(
                    {
                        "System": r["system"],
                        "QA Correct": f"{r['metrics']['qa_correct']}/{r['metrics']['total_questions']}",
                        "QA Accuracy (%)": round(r["metrics"]["qa_accuracy"] * 100.0, 1),
                        "95% CI": ci_str,
                        "Abstention (%)": round((r["metrics"].get("abstention_accuracy") or 0.0) * 100.0, 1),
                        "Staleness (%)": round(r["metrics"]["staleness_error"] * 100.0, 1),
                        "Hit@5 (%)": round(r["metrics"]["retrieval"]["hit@5"] * 100.0, 1),
                        "MRR": round(r["metrics"]["retrieval"]["mrr"], 3),
                        "Extraction F1": round((r["metrics"].get("extraction") or {}).get("f1", 0.0), 3),
                        "Decision Acc (%)": round(((r["metrics"].get("decision") or {}).get("accuracy", 0.0)) * 100.0, 1),
                        "Median (ms)": round(r["metrics"]["latency"]["median_ms"], 2),
                    }
                )
            st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

            cat_chart_rows = []
            for r in test_reps:
                for cat, vals in r["metrics"]["by_category"].items():
                    cat_chart_rows.append(
                        {
                            "System": r["system"],
                            "Category": cat,
                            "Accuracy (%)": round(vals["accuracy"] * 100.0, 1),
                        }
                    )
            if cat_chart_rows:
                fig_cat = px.bar(
                    pd.DataFrame(cat_chart_rows),
                    x="Category",
                    y="Accuracy (%)",
                    color="System",
                    barmode="group",
                    title="Locked Test Split Accuracy by Category",
                )
                fig_cat.update_layout(height=420, xaxis_tickangle=-35)
                st.plotly_chart(fig_cat, width="stretch")
        else:
            st.info("No locked test comparison saved yet in `eval/reports/benchmark_v3_test_comparison.json`.")

        if ablation_path.exists():
            st.markdown(f"#### Ablation Study (`{'benchmark_v3/dev' if ablation_path == v3_ablation_path else 'benchmark_v2/dev'}`)")
            abl_rows = json.loads(ablation_path.read_text(encoding="utf-8"))
            base_acc = abl_rows[0]["qa_accuracy"] * 100.0 if abl_rows else 0.0
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Variant": a["variant"],
                            "QA Correct": f"{a['qa_correct']}/{a['total_questions']}",
                            "QA Acc (%)": round(a["qa_accuracy"] * 100.0, 1),
                            "Delta (%)": f"{round((a['qa_accuracy'] * 100.0) - base_acc, 1):+.1f}%",
                            "Abstention (%)": round((a.get("abstention_accuracy") or 0.0) * 100.0, 1),
                            "Staleness (%)": round(a["staleness_error"] * 100.0, 1),
                            "Hit@5 (%)": round(a["hit_at_5"] * 100.0, 1),
                            "MRR": round(a["mrr"], 3),
                            "Extraction F1": round(a["extraction_f1"], 3),
                            "Decision Acc (%)": round(a["decision_accuracy"] * 100.0, 1),
                        }
                        for a in abl_rows
                    ]
                ),
                width="stretch",
                hide_index=True,
            )

        if public_path.exists():
            pub = json.loads(public_path.read_text(encoding="utf-8"))
            n_pub = pub.get("total_questions", pub.get("reports", [{}])[0].get("total_questions", 50))
            st.markdown(f"#### Public Subset: LongMemEval ({n_pub} Instances: `knowledge-update` & `temporal-reasoning`)")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "System": r["system"],
                            "QA Correct": f"{r['qa_correct']}/{r['total_questions']}",
                            "QA Accuracy (%)": round(r["qa_accuracy"] * 100.0, 1),
                            "Abstention Rate (%)": round(r["abstention_rate"] * 100.0, 1),
                            "Median (ms)": round(r["latency"]["median_ms"], 2),
                        }
                        for r in pub.get("reports", [])
                    ]
                ),
                width="stretch",
                hide_index=True,
            )


if __name__ == "__main__":
    main()
