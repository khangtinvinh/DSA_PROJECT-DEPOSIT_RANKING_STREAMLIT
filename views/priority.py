import streamlit as st
from utils import priority, update_status
from ui import page_header, table, download

state = st.session_state
count = int(state.scored.contact_status.eq("not_contacted").sum())
page_header("Danh sách ưu tiên", f"{count:,} hồ sơ chưa liên hệ · Khi bằng điểm, mã nhỏ hơn được ưu tiên.")
if not count:
    st.info("Đã hết hồ sơ đủ điều kiện.")
    st.stop()
with st.container(border=True, key="glass_selection"):
    a, b = st.columns(2)
    k = a.number_input("Số lượt gọi (K)", 1, 50000, 10, key="limit")
    method = b.radio("Giải thuật", ["Heap", "Sorting"], horizontal=True)
    selected = priority(state.scored, k, method)
    if k > count:
        st.caption(f"Chỉ còn {count} hồ sơ đủ điều kiện nên danh sách có {count} dòng.")
    a, b, c = st.columns(3)
    a.metric("Được chọn", len(selected))
    b.metric("Điểm trung bình", f"{selected.score.mean():.2%}")
    c.metric("Điểm thấp nhất", f"{selected.score.min():.2%}")
with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.html('<h2 class="chart-title">Thứ tự liên hệ</h2>', width="content")
    download(selected, "Xuất danh sách ưu tiên", "top_k.csv")
table(selected)
with st.form("call"):
    st.subheader("Ghi nhận kết quả liên hệ")
    left, right = st.columns(2)
    code = left.selectbox("Mã trong danh sách", selected.record_id.tolist())
    result = right.selectbox("Kết quả", ["Đã liên hệ", "Từ chối"])
    if st.form_submit_button("Cập nhật và xếp lại", type="primary"):
        update_status(state.store, code, "contacted" if result == "Đã liên hệ" else "declined")
        state.notice = f"Đã cập nhật {code}"
        st.rerun()
