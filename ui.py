import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from utils import outcomes, loans, statuses, columns, csv_bytes

blue, teal, ice = "#245fd6", "#099b91", "#eea356"


def plot(fig, height=235):
    fig.update_layout(height=height, margin=dict(l=46 if fig.layout.showlegend else 34, r=14, b=72 if fig.layout.showlegend else 30, t=16) if fig.data[0].type=="bar" else dict(l=0,r=0,b=0,t=8),
                      font=dict(color="#425672", size=12), showlegend=bool(fig.layout.showlegend),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "scrollZoom": False})


def inputs():
    # Tên cột dữ liệu giữ theo UCI, nhãn hiển thị bằng tiếng Việt.
    left, right = st.columns(2)
    balance = left.number_input("Số dư bình quân năm (€)", value=1500, step=100)
    previous = right.number_input("Số lần liên hệ trước", min_value=0, value=1)
    outcome = st.selectbox("Kết quả chiến dịch trước", outcomes.keys(), format_func=outcomes.get)
    left, right = st.columns(2)
    housing = left.radio("Vay mua nhà", loans.keys(), format_func=loans.get, horizontal=True)
    loan = right.radio("Vay cá nhân", loans.keys(), format_func=loans.get, horizontal=True)
    return dict(zip(columns[1:6], [balance, previous, outcome, housing, loan]))


def table(frame, compact=False):
    if compact:
        preview_table(frame)
        return
    data = frame.copy()
    for field, mapping in [("poutcome", outcomes), ("contact_status", statuses),
                           ("housing", loans), ("loan", loans)]:
        data[field] = data[field].map(mapping)
    data["score"] = data.score * 100
    order = ["record_id", "score", "balance", "poutcome", "contact_status"]
    if "rank" in data:
        order.insert(0, "rank")
    order.extend(["previous", "housing", "loan"])
    st.dataframe(data[order], hide_index=True, width="stretch", height=min(520, 40 + 42 * len(data)), row_height=42,
                 column_config={"rank": "Hạng", "record_id": "Mã KH", "balance": "Số dư (€)",
                                "previous": "Lần liên hệ trước", "housing": "Vay mua nhà",
                                "loan": "Vay cá nhân", "poutcome": "Chiến dịch trước",
                                "contact_status": "Trạng thái",
                                "score": st.column_config.ProgressColumn("Điểm tiềm năng", format="%.2f%%",
                                                                         min_value=0, max_value=100, width="medium")})


def download(frame, label, filename):
    st.download_button(label, csv_bytes(frame), filename, "text/csv", icon=":material/download:")


def page_header(title, subtitle):
    from html import escape
    origin = escape(st.session_state.origin)
    st.html(f'<div class="page-head"><div><h1>{escape(title)}</h1>'
            f'<p>{escape(subtitle)}</p></div><span>{origin}</span></div>')


def summary_strip(data):
    """Đếm hồ sơ theo tình trạng hiện tại của chiến dịch."""
    counts = data.contact_status.value_counts()
    metrics = [("Tổng hồ sơ", len(data))]
    metrics.extend((label, counts.get(key, 0)) for key, label in statuses.items())
    blocks = "".join(
        f'<div><span>{label}</span><strong>{count:,}</strong></div>'
        for label, count in metrics
    )
    st.html(f'<div class="totals">{blocks}</div>')


def preview_table(frame):
    """Bảng ngắn cho trang tổng quan. Mã đầu vào đã qua kiểm tra và được thoát HTML."""
    from html import escape

    rows = []
    for row in frame.itertuples():
        rows.append(f"""
            <tr><td>{row.rank:02d}</td><td><b>{escape(row.record_id)}</b></td>
            <td><div class="score-bar"><strong>{row.score:.2%}</strong>
            <meter min="0" max="1" value="{row.score}"></meter></div></td>
            <td>{row.balance:,} €</td><td>{outcomes[row.poutcome]}</td>
            <td><span class="pending">Chưa liên hệ</span></td></tr>""")
    st.html(f"""
        <div class="short-list"><table><thead><tr>
        <th>Hạng</th><th>Mã khách hàng</th><th>Điểm tiềm năng</th><th>Số dư</th>
        <th>Chiến dịch trước</th><th>Trạng thái</th></tr></thead>
        <tbody>{''.join(rows)}</tbody></table></div>""")
