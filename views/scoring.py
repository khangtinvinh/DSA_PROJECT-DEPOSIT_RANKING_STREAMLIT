import streamlit as st
import pandas as pd
from utils import train, score_profiles
from ui import page_header, inputs, download, table

page_header("Chấm điểm khách hàng", "Hồi quy logistic · 5 biến đầu vào")
single, batch = st.tabs(["Một hồ sơ", "Toàn bộ danh sách"])
with single:
    left, right = st.columns([1.4,1])
    with left.form("simulate"):
        st.subheader("Thông tin giả định")
        row = inputs()
        submit = st.form_submit_button("Tính điểm", type="primary")
    with right.container(border=True, key="glass_result"):
        st.subheader("Xác suất đăng ký")
        if submit:
            model, _, _ = train()
            st.session_state.last_score = score_profiles(model, pd.DataFrame([row])).score.iloc[0]

        average = st.session_state.scored.score.mean()
        if "last_score" in st.session_state:
            score = st.session_state.last_score
            st.metric("Lần tính gần nhất", f"{score:.2%}",
                      delta=f"{(score - average) * 100:+.2f} điểm % so với trung bình")
            st.progress(float(score))
            st.caption("Điểm ước lượng dùng để so sánh thứ tự ưu tiên. Hồ sơ giả định chỉ dùng để thử.")
        else:
            st.write("Nhập thông tin ở biểu mẫu rồi chọn Tính điểm.")
        st.divider()
        st.metric("Điểm trung bình của các hồ sơ trong phiên", f"{average:.2%}")
        st.caption("Mô hình gộp các kết quả thất bại, khác và chưa rõ vào nhóm chưa ghi nhận thành công.")
with batch:
    scored = st.session_state.scored.sort_values(["score", "record_id"], ascending=[False, True])
    st.caption("Điểm được cập nhật tự động từ tất cả hồ sơ trong phiên, kể cả hồ sơ đã liên hệ.")
    download(scored, "Tải bảng điểm", "diem.csv")
    table(scored)
