import streamlit as st
import plotly.graph_objects as go
from utils import evaluate
from ui import page_header, plot, blue, teal

page_header("Đánh giá mô hình", "Chia ngẫu nhiên phân tầng · 70% huấn luyện, 15% xác thực, 15% kiểm thử")
results = evaluate()
random_rate = results["Ngẫu nhiên kỳ vọng"].iloc[0]
left, right = st.columns(2)
for panel, fields, title, note, unit in [
    (left, ["Logistic", "Thứ tự nguồn"], "Tỷ lệ đăng ký trong Top-K", f"6.782 hồ sơ kiểm thử · Đường đỏ là mức kỳ vọng khi chọn ngẫu nhiên ({random_rate:.2f}%)", "%"),
    (right, ["Heap", "Sorting"], "Thời gian chọn Top-K", "6.782 hồ sơ xác thực · Trung bình 10 lần chạy", " ms"),
]:
    with panel.container(border=True, key=f"glass_{fields[0]}"):
        st.subheader(title)
        st.caption(note)
        fig = go.Figure()
        for field, color in zip(fields, [blue, teal]):
            fig.add_bar(x=["Top " + str(k) for k in results.K], y=results[field].tolist(),
                        name=field, marker_color=color, text=[f"{v:.2f}{unit}" for v in results[field]])
        if unit == "%":
            fig.add_hline(y=random_rate, line_dash="dash", line_color="#b64040", line_width=1.6)
            fig.update_yaxes(range=[0, 100])
        fig.update_yaxes(ticksuffix=unit, gridcolor="#E2EBF1", rangemode="tozero")
        fig.update_layout(showlegend=True, legend=dict(orientation="h", y=-.15))
        plot(fig, 310)
sample = results.iloc[0]
gap = sample["Logistic"] - random_rate
st.subheader("So sánh theo quy mô danh sách")
st.write(f'Với {int(sample.K)} hồ sơ đầu tiên, tỷ lệ đăng ký khi xếp theo điểm là '
         f'{sample["Logistic"]:.2f}%, chênh lệch {gap:+.2f} điểm phần trăm so với mức kỳ vọng khi chọn ngẫu nhiên.')
st.dataframe(results.rename(columns={"Logistic":"Logistic (%)","Thứ tự nguồn":"Thứ tự nguồn (%)",
                                    "Ngẫu nhiên kỳ vọng": "Ngẫu nhiên kỳ vọng (%)",
                                    "Heap":"Heap (ms)","Sorting":"Sorting (ms)"}).round({"Logistic (%)": 2, "Thứ tự nguồn (%)": 2, "Ngẫu nhiên kỳ vọng (%)": 2,
                                              "Heap (ms)": 3, "Sorting (ms)": 3}), hide_index=True)
st.write("Precision@K là tỷ lệ hồ sơ thực sự đăng ký trong K hồ sơ được chọn. Thứ tự nguồn lấy K hồ sơ đầu sau khi sắp tập kiểm thử theo chỉ mục gốc. Mức kỳ vọng khi chọn ngẫu nhiên bằng tỷ lệ đăng ký của cả tập kiểm thử.")
st.caption("Hai thuật toán được đối chiếu để bảo đảm cùng kết quả. Thời gian phụ thuộc máy chủ. Dữ liệu nhập trong phiên chỉ phục vụ mô phỏng chiến dịch.")
st.markdown("[Bank Marketing · UCI](https://doi.org/10.24432/C5K306) · Moro, Rita & Cortez (2014) · CC BY 4.0")
