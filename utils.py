"""Xử lý hồ sơ và xếp hạng theo đúng mô hình trong notebook nhóm 5."""
from heapq import nsmallest
from io import BytesIO
from pathlib import Path
from timeit import timeit
import pandas as pd
import streamlit as st
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).parent
feature_columns = ["balance", "previous", "poutcome", "housing", "loan"]
columns = ["record_id", *feature_columns, "contact_status"]
statuses = {"not_contacted": "Chưa liên hệ", "contacted": "Đã liên hệ", "declined": "Từ chối"}
outcomes = {"unknown": "Chưa rõ", "success": "Thành công", "failure": "Thất bại", "other": "Khác"}
loans = {"no": "Không", "yes": "Có"}

def split_data(data):
    # Chia phân tầng theo nhãn đăng ký như notebook của nhóm.
    training, remaining = train_test_split(
        data, test_size=0.30, random_state=42, stratify=data["subscribed"]
    )
    validation, test = train_test_split(
        remaining, test_size=0.50, random_state=42, stratify=remaining["subscribed"]
    )
    # Chỉ khôi phục thứ tự nguồn trong tập kiểm thử để đối chiếu Top-K.
    return training, validation, test.sort_index()


def prepare_features(data):
    # Giữ nguyên hai cột số và mã hóa kết quả chiến dịch trước.
    features = data[["balance", "previous"]].copy()
    features["previous_success"] = data["poutcome"].eq("success").astype(int)

    # Mỗi loại khoản vay tạo một cột 0/1. map() trả giá trị thiếu nếu gặp mã lạ.
    loan_codes = {"yes": 1, "no": 0}
    housing_loan = data["housing"].map(loan_codes)
    personal_loan = data["loan"].map(loan_codes)
    if housing_loan.isna().any() or personal_loan.isna().any():
        raise ValueError("Hai cột housing và loan phải có giá trị yes hoặc no.")

    features["has_housing_loan"] = housing_loan
    features["has_personal_loan"] = personal_loan
    return features 

def score_profiles(model, profiles):
    scored = profiles.copy()
    # Mã hóa lại theo đúng quy tắc đã dùng khi huấn luyện.
    if scored.empty:
        scored["score"] = []
    else:
        features = prepare_features(scored)
        scored["score"] = model.predict_proba(features)[:, 1]
    return scored 

def linear_search(customers, record_id):
    # Duyệt lần lượt; trả về hồ sơ đầu tiên có mã đúng.
    for customer in customers:
        if customer["record_id"] == record_id:
            return customer
    return None 

def update_status(store, record_id, status):
    # Kiểm tra mã và trạng thái trước khi cập nhật để giữ hồ sơ hợp lệ.
    if status not in {"not_contacted", "contacted", "declined"}:
        raise ValueError("Trạng thái không hợp lệ.")
    if record_id not in store:
        return False
    store[record_id]["contact_status"] = status
    return True 

def filter_customers(customers):
    # Chỉ giữ khách hàng đủ điều kiện cho lượt gọi tiếp theo.
    return [customer for customer in customers
            if customer["contact_status"] == "not_contacted"] 

def ranking_key(customer):
    return (-customer["score"], customer["record_id"]) 

def top_k_sort(customers, k):
    # K phải là số nguyên không âm. K=0 cho danh sách rỗng.
    if not isinstance(k, int) or k < 0:
        raise ValueError("K phải là số nguyên không âm.")
    return sorted(customers, key=ranking_key)[:k] 

def top_k_heap(customers, k):
    if not isinstance(k, int) or k < 0:
        raise ValueError("K phải là số nguyên không âm.")
    # nsmallest dùng khóa nhỏ nhất, tương ứng điểm cao nhất.
    # Nếu K vượt số ứng viên, trả toàn bộ ứng viên theo thứ tự.
    return nsmallest(k, customers, key=ranking_key) 

def precision_at_k(selected, labels_by_id):
    # selected là danh sách đã chọn; nhãn thật lấy bằng mã hồ sơ.
    if not selected:
        return 0.0
    return sum(labels_by_id[item["record_id"]] for item in selected) / len(selected) 


@st.cache_resource(show_spinner=False)
def train():
    # Chỉ học từ 70% hồ sơ được chọn phân tầng. Hai phần còn lại dùng để mô phỏng và đánh giá.
    raw = pd.read_csv(ROOT / "data/bank-full.csv", sep=";", usecols=feature_columns + ["y"])
    raw["record_id"] = [f"KH{i:05d}" for i in range(1, len(raw) + 1)]
    raw["subscribed"] = raw.pop("y").map({"yes": 1, "no": 0})
    training, validation, test = split_data(raw)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(prepare_features(training), training["subscribed"])
    return model, validation, test


def demo_store(validation):
    # Trạng thái mô phỏng, độc lập với kết quả đăng ký trong quá khứ.
    demo = validation.iloc[:500].copy()
    demo["contact_status"] = "not_contacted"
    demo.loc[demo.index[::5], "contact_status"] = "contacted"
    demo.loc[demo.index[::17], "contact_status"] = "declined"
    return {row["record_id"]: row for row in demo[columns].to_dict("records")}


def validate(frame):
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError("Thiếu cột " + ", ".join(sorted(missing)))
    data = frame[columns].copy()
    if data.empty or len(data) > 50000:
        raise ValueError("Cần từ 1 đến 50.000 hồ sơ.")
    ids = data["record_id"].str.strip().str.upper()
    if not ids.str.fullmatch("[A-Z0-9][A-Z0-9_-]{0,39}").all() or ids.duplicated().any():
        raise ValueError("Mã phải duy nhất, tối đa 40 ký tự, bắt đầu bằng chữ hoặc số. Cho phép _ và - ở giữa.")
    data["record_id"] = ids
    for field in ["balance", "previous"]:
        values = pd.to_numeric(data[field], errors="coerce")
        if not (values.between(-1e12, 1e12) & values.mod(1).eq(0)).all():
            raise ValueError(f"{field} cần là số nguyên trong phạm vi ±10¹².")
        data[field] = values.astype("int64")
    if data.previous.min() < 0:
        raise ValueError("Số lần liên hệ phải từ 0 trở lên.")
    for field, choices in [("housing", loans), ("loan", loans), ("poutcome", outcomes), ("contact_status", statuses)]:
        data[field] = data[field].str.strip().str.lower()
        if not data[field].isin(choices).all():
            raise ValueError(f"{field} chỉ nhận " + ", ".join(choices))
    return data


def read_profiles(content):
    if len(content) > 5_000_000:
        raise ValueError("Tệp vượt quá 5 MB.")
    sep = ";" if b";" in content.split(b"\n")[0] else ","
    frame = pd.read_csv(BytesIO(content), sep=sep, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if "contact_status" not in frame:
        frame["contact_status"] = "not_contacted"
    return validate(frame)


def csv_bytes(frame):
    return frame.to_csv(index=False).encode("utf-8-sig")


def priority(scored, k, method="Heap"):
    eligible = filter_customers(scored.to_dict("records"))
    select = top_k_heap if method == "Heap" else top_k_sort
    result = pd.DataFrame(select(eligible, k), columns=scored.columns)
    result.insert(0, "rank", range(1, len(result) + 1))
    return result


@st.cache_data(show_spinner="Đang đánh giá mô hình và đo thời gian xếp hạng…")
def evaluate():
    model, validation, test = train()
    labels = test.set_index("record_id")["subscribed"].to_dict()
    candidates = score_profiles(model, test)[["record_id", "score"]].to_dict("records")
    sample = score_profiles(model, validation)[["record_id", "score"]].to_dict("records")
    random_rate = 100 * test["subscribed"].mean()
    rows = []
    for k in [100, 300, 500]:
        selected = top_k_heap(candidates, k)
        assert top_k_heap(sample, k) == top_k_sort(sample, k)
        rows.append({"K": k, "Logistic": 100 * precision_at_k(selected, labels),
                     "Thứ tự nguồn": 100 * precision_at_k(candidates[:k], labels),
                     "Ngẫu nhiên kỳ vọng": random_rate,
                     "Heap": timeit(lambda: top_k_heap(sample, k), number=10) * 100,
                     "Sorting": timeit(lambda: top_k_sort(sample, k), number=10) * 100})
    return pd.DataFrame(rows)
