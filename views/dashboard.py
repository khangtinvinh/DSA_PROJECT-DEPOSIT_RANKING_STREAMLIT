import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from utils import statuses, priority
from ui import page_header, plot, table, blue, teal, ice, summary_strip

data = st.session_state.scored
counts = data.contact_status.value_counts().reindex(list(statuses), fill_value=0)
available = counts["not_contacted"]
page_header("Chiến dịch tiền gửi kỳ hạn", "Tổng quan hoạt động liên hệ khách hàng")
summary_strip(data)

left, right = st.columns([1.35, 1], gap="medium")
with left.container(border=True, key="glass_distribution"):
    st.html('<h2 class="chart-title">Phân bố điểm tiềm năng</h2><div class="chart-note">Số hồ sơ theo khoảng xác suất đăng ký</div>')
    edges = [0, 2, 4, 6, 8, 10, 20, 100]
    bins = pd.cut(data.score * 100, edges, include_lowest=True).value_counts(sort=False)
    labels = [f"{a}–{b}%" for a,b in zip(edges,edges[1:])]
    bars = go.Figure(go.Bar(x=labels, y=bins.tolist(), text=bins.tolist(),
                            textposition="outside", cliponaxis=False,
                            marker_color=[blue if n == bins.max() else "#97baf4" for n in bins],
                            hovertemplate="%{x} · %{y} hồ sơ<extra></extra>"))
    bars.update_layout(bargap=.37, barcornerradius=5)
    bars.update_yaxes(gridcolor="#e6ecf5", range=[0, bins.max()*1.24], nticks=5,
                      tickformat=",.0f", dtick=1 if bins.max()<5 else None)
    bars.update_xaxes(automargin=True, tickfont_size=11)
    plot(bars, 196)

with right.container(border=True, key="glass_status"):
    st.html('<h2 class="chart-title">Trạng thái liên hệ</h2><div class="chart-note">Tỷ trọng trên tổng số hồ sơ</div>')
    # Vòng tròn và chú giải lấy dữ liệu từ cùng một bảng đếm.
    shares = counts / len(data) * 100
    first, second = shares.cumsum().iloc[:2]
    items = "".join(
        f'<div><i style="background:{color}"></i>{label}<b>{share:.1f}%</b></div>'
        for color, label, share in zip([blue, teal, ice], statuses.values(), shares)
    )
    st.html(f"""
        <div class="breakdown">
          <div class="ring" style="background:conic-gradient({blue} {first}%,{teal} 0 {second}%,{ice} 0)">
             <div><strong>{available:,}</strong>Chờ gọi</div>
          </div>
          <div class="legend">{items}</div>
        </div>
    """)

with st.container(border=True, key="glass_next"):
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html('<h2 class="chart-title">Hồ sơ ưu tiên tiếp theo</h2>',width="content")
        st.page_link("views/priority.py", label="Xem danh sách →", width="content")
    if available:
        table(priority(data, 5), compact=True)
    else:
        st.info("Đã xử lý tất cả hồ sơ.")
