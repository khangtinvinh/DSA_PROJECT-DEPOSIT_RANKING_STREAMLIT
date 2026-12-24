from base64 import b64encode
import streamlit as st
from pathlib import Path

ROOT = Path(__file__).parent

st.set_page_config(page_title="N5 DSA • Tiền gửi kỳ hạn", page_icon=":material/account_balance:",
                   layout="wide", initial_sidebar_state="collapsed")
image = b64encode((ROOT / "assets/team.webp").read_bytes()).decode()


pages = [
    st.Page("views/dashboard.py", title="Tổng quan", icon=":material/dashboard:"),
    st.Page("views/customers.py", title="Hồ sơ khách hàng", icon=":material/group:"),
    st.Page("views/scoring.py", title="Chấm điểm", icon=":material/calculate:"),
    st.Page("views/priority.py", title="Danh sách ưu tiên", icon=":material/format_list_numbered:"),
    st.Page("views/evaluation.py", title="Đánh giá mô hình", icon=":material/monitoring:"),
]
page = st.navigation(pages, position="hidden")
# Xác định trang đang mở bằng đường dẫn của Streamlit.
active_index = next(i for i, item in enumerate(pages, 1) if item.url_path == page.url_path)
style = (ROOT / "assets/style.css").read_text(encoding="utf-8")
# Mỗi mục có độ rộng theo độ dài nhãn. Cùng một tỉ lệ cho cột và nền kính.
nav_sizes = [16, 23, 17, 22, 22]
start = sum(nav_sizes[:active_index - 1])
span = nav_sizes[active_index - 1]
grid = " ".join(f"{size}%" for size in nav_sizes)
style = style.replace("ACTIVE_INDEX", str(active_index)).replace("NAV_GRID", grid)
st.html(f"<style>{style} .st-key-navigation {{ --start:{start}%; --span:{span}%; }}</style>")
state = st.session_state
# Hiển thị ngay trước khi nạp thư viện và mô hình lần đầu.
loader = st.empty()
if "store" not in state:
    loader.html(f"""
        <div class="startup" role="status" aria-live="polite">
            <div class="loading-orbit"><img src="data:image/webp;base64,{image}" alt="Nhóm 5"></div>
            <strong>N5 DSA</strong>
            <span>Đang nạp dữ liệu và mô hình…</span>
            <div class="loading-track"></div>
        </div>
    """)
try:
    import pandas as pd
    from utils import train, demo_store, score_profiles, columns

    model, validation, _ = train()
    if "store" not in state:
        state.store = demo_store(validation)
        state.origin = "Dữ liệu minh họa"
    # Kho riêng theo phiên. Luôn tính lại điểm từ hồ sơ hiện tại để tránh danh sách cũ.
    state.scored = score_profiles(model, pd.DataFrame(state.store.values(), columns=columns))
finally:
    # Gỡ màn hình chờ cả khi có lỗi để người dùng thấy thông báo.
    loader.empty()

# Điều hướng dùng page_link để giữ kho hồ sơ khi chuyển trang.
with st.container(key="topbar", horizontal=True, vertical_alignment="center"):
    st.html(f'<div class="brand"><img src="data:image/webp;base64,{image}" alt="Nhóm 5">N5 DSA</div>', width="content")
    with st.container(key="navigation", horizontal=True, vertical_alignment="center", gap="small"):
        for item in pages:
            st.page_link(item, width="stretch")
    snow_enabled = st.toggle("Tuyết rơi", value=True, key="snow")

# Chỉ chạy mã hiệu ứng cục bộ. Thao tác kéo diễn ra ngay trong trình duyệt.
if snow_enabled:
    snow_script = (ROOT / "assets/snow.js").read_text(encoding="utf-8")
    winter = st.components.v2.component("n5_winter", js=snow_script)
    winter(key="snow_scene", data=active_index, height=1)

# Thanh sáng chỉ xuất hiện khi đổi trang, không lặp lại khi lọc hồ sơ.
transition = st.empty()
if state.get("last_page", active_index) != active_index:
    transition.html(f'<div class="page-loading" role="status">Đang mở {page.title}…</div>')
state.last_page = active_index

if "notice" in state:
    st.toast(state.pop("notice"), icon=":material/check_circle:")
# Khóa theo trang để chỉ chạy hiệu ứng khi chuyển mục.
try:
    with st.container(key=f"view_{active_index}"):
        page.run()
finally:
    transition.empty()
