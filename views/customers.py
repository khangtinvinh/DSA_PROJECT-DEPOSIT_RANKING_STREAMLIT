import pandas as pd
import streamlit as st
from ui import page_header, table, download, inputs
from utils import columns, statuses, read_profiles, validate, update_status, linear_search

state = st.session_state
data = state.scored
page_header("Hồ sơ khách hàng", f"{len(state.store):,} hồ sơ trong phiên · Xuất CSV để lưu các thay đổi.")


def finish(message):
    state.notice = message
    st.rerun()


@st.dialog("Thêm hồ sơ")
def add():
    with st.form("add"):
        code = st.text_input("Mã khách hàng", placeholder="KH90001")
        row = inputs()
        if st.form_submit_button("Lưu hồ sơ", type="primary"):
            try:
                row.update(record_id=code, contact_status="not_contacted")
                customer = validate(pd.DataFrame([row])).to_dict("records")[0]
                key = customer["record_id"]
                if key in state.store:
                    raise ValueError("Mã này đã có trong danh sách.")
                state.store[key] = customer
                finish(f"Đã thêm {key}")
            except ValueError as error:
                st.error(str(error))


@st.dialog("Nhập danh sách từ CSV")
def upload():
    st.write("Dùng tệp UTF-8, phân cách bằng dấu phẩy hoặc chấm phẩy. Tối đa 5 MB.")
    st.caption("Nếu thiếu contact_status, các hồ sơ sẽ được đánh dấu chưa liên hệ.")
    download(data[columns].head(3), "Tải mẫu 3 dòng", "mau_ho_so.csv")
    file = st.file_uploader("Chọn CSV", type="csv")
    if file:
        try:
            frame = read_profiles(file.getvalue())
        except (ValueError, pd.errors.ParserError) as error:
            st.error(f"Không thể nhập tệp. {error}")
            return
        st.write(f"{len(frame)} hồ sơ hợp lệ")
        st.dataframe(frame.head(3), hide_index=True)
        confirm = st.checkbox("Thay thế toàn bộ danh sách trong phiên", key=f"confirm_{file.file_id}")
        if st.button("Nhập hồ sơ", disabled=not confirm, type="primary"):
            state.store = {row["record_id"]: row for row in frame.to_dict("records")}
            state.origin = "CSV đã nhập"
            finish("Đã nhập danh sách mới")


@st.dialog("Cập nhật liên hệ")
def change(ids):
    code = st.selectbox("Mã khách hàng", ids)
    current = state.store[code]["contact_status"]
    choice = st.radio("Trạng thái", list(statuses), index=list(statuses).index(current),
                      format_func=statuses.get, key="status_" + code)
    if st.button("Lưu trạng thái", type="primary"):
        update_status(state.store, code, choice)
        finish(f"{code} · {statuses[choice]}")


with st.container(border=True, key="glass_filters"):
    a, b, c = st.columns([1,1,1])
    query = a.text_input("Tìm theo mã", icon=":material/search:", placeholder=f"VD: {next(iter(state.store), 'KH00001')}").strip().upper()
    status = b.selectbox("Trạng thái", ["Tất cả", *statuses.values()])
    sort = c.selectbox("Sắp xếp", ["Theo thứ tự nhập", "Điểm cao nhất", "Số dư cao nhất", "Số dư thấp nhất"])
    if query:
        match = linear_search(state.store.values(), query)
        data = data[data.record_id == query] if match else data[data.record_id.str.contains(query, regex=False)]
    if status != "Tất cả":
        data = data[data.contact_status.map(statuses) == status]
    if sort != "Theo thứ tự nhập":
        field = "score" if sort == "Điểm cao nhất" else "balance"
        data = data.sort_values([field, "record_id"], ascending=[sort == "Số dư thấp nhất", True])
    with st.container(horizontal=True):
        if st.button("Thêm hồ sơ", type="primary", icon=":material/add:"):
            add()
        if st.button("Cập nhật liên hệ", icon=":material/phone_in_talk:", disabled=data.empty):
            change(data.record_id.tolist())
        if st.button("Nhập CSV", icon=":material/upload:"):
            upload()
        download(state.scored[columns], "Xuất toàn bộ CSV", "ho_so.csv")
st.caption(f"Hiển thị {len(data):,} / {len(state.store):,} hồ sơ")
if data.empty:
    st.info("Không tìm thấy hồ sơ phù hợp.")
else:
    table(data)
