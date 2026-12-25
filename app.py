"""N5 DSA · Ứng dụng Streamlit sử dụng data/bank-full.csv và assets/team.webp."""
from base64 import b64encode
import plotly.graph_objects as go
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


# Giao diện chung
NAVY_CSS = r"""

:root {
    --pad: max(4vw, (100vw - 1280px) / 2);
    --accent:#c91430;
    --bevel:0 2px 5px #0c203e07;
    --button-edge:inset 0 1px 1px #ffffff36,0 2px 4px #10264214;
}
[data-testid="stApp"],.startup {background:#f3f6fb}
[data-testid="stMainBlockContainer"] {max-width:100%;padding:0 var(--pad) 3rem}
[data-testid="stHeader"] {display:none}
.st-key-topbar {
    --nav-height:78px;
    background:#0c203e;
    backdrop-filter:blur(22px) saturate(155%);
    color:#ffffff;
    padding:0 var(--pad);
    margin:0 calc(0px - var(--pad));
    width:calc(100% + 2 * var(--pad))!important;
    max-width:none!important;
    box-sizing:border-box;
    gap:clamp(12px,1.6vw,28px)!important;
    border-radius:0;
    box-shadow:var(--bevel);
}
.st-key-topbar .brand {
    display:flex;
    align-items:center;
    gap:11px;
    white-space:nowrap;
    font:700 17px/1.2 "Segoe UI",sans-serif;
    letter-spacing:1.3px;
    color:#ffffff;
}
.brand img {
    width:44px;
    height:44px;
    object-fit:cover;
    border-radius:50%;
    border:2px solid white;
    box-shadow:0 0 0 1px #7c9bc2;
}
.st-key-topbar > div:has(.st-key-navigation) {
    min-width:0!important;
    overflow-x:auto;
    overflow-y:hidden;
    scrollbar-width:none;
}
.st-key-topbar > div:has(.st-key-navigation)::-webkit-scrollbar {display:none}
.st-key-navigation {
    position:relative;
    isolation:isolate;
    display:grid!important;
    grid-template-columns:NAV_GRID;
    min-height:var(--nav-height)!important;
    min-width:790px!important;
    max-width:970px!important;
    margin-inline:auto;
    gap:0!important;
}
.st-key-navigation > div {min-width:0!important;width:100%!important;z-index:1}

.st-key-navigation::before {
    content:"";
    position:absolute;
    pointer-events:none;
    bottom:0;
    left:calc(var(--start) + 18px);
    width:calc(var(--span) - 36px);
    height:3px;
    background:var(--accent);
}
.st-key-navigation a[data-testid] {
    height:40px!important;
    justify-content:center!important;
    padding:0 5px!important;
    white-space:nowrap;
    color:#dfebff!important;
    background:transparent!important;
    border-radius:10px!important;
    transition:background-color .16s ease;
}
.st-key-navigation a span,.st-key-navigation a p {color:inherit!important}
.st-key-navigation a p {font-size:14px;line-height:20px}
.st-key-navigation a [data-testid="stIconMaterial"] {font-size:19px}
.st-key-navigation a[data-testid]:hover {background-color:#ffffff14!important;color:#ffffff!important}
.st-key-navigation a:focus-visible {outline:2px solid #9bceff;outline-offset:-4px}
.st-key-navigation > div:nth-child(ACTIVE_INDEX) a[data-testid] {
    color:#ffffff!important;
    background:transparent!important;
}
.st-key-navigation > div:nth-child(ACTIVE_INDEX) a [data-testid="stIconMaterial"] {color:#9bceff!important}
.st-key-snow {
    white-space:nowrap;
    border-left:1px solid #ffffff35;
    padding-left:clamp(12px,1.6vw,24px);
}
.st-key-snow p {color:#dfebff!important;font-size:13px}
.st-key-snow label {margin:0!important}
@media(max-width:1140px) {
    .st-key-topbar {--nav-height:50px; padding:10px 3vw 4px; border-radius:0;gap:4px!important;justify-content:space-between}
    .st-key-topbar > div:has(.st-key-navigation) {order:3;flex:1 0 100%!important;width:100%!important;max-width:100%!important}
    .st-key-snow {margin-left:auto;border:0}
    .brand img {width:38px;height:38px}
    .st-key-navigation {justify-content:start}
}
[data-testid="stMain"] .page-head h1 {padding:0 0 4px!important;margin:0!important}
[data-testid="stElementContainer"]:has(.st-key-snow_scene) {height:0!important;margin:0!important;position:absolute}
[data-testid="stMain"] h3 { font-size:18px; letter-spacing:-.3px; padding:0 0 .3rem }
[data-testid="stMetricValue"] { font-weight:650; font-size:32px; font-variant-numeric:tabular-nums }
[data-testid="stMetricLabel"] { color:#526682 }
[data-testid="stMain"] [data-testid="stForm"],[data-testid="stMain"] [data-testid="stVerticalBlock"][style*="border:"] { background:transparent }
[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"] p { color:#526682!important }
@media(max-width:760px) {
    .page-head { align-items:start; flex-direction:column; gap:4px }
    .page-head p { font-size:14px }

}


[class*="st-key-glass_"],[data-testid="stMain"] [data-testid="stForm"] {
    border-radius:8px!important;
    border:1px solid #dce4ef!important;
    background:white!important;
    padding:20px 22px!important;
    box-shadow:var(--bevel);
}
[data-testid="stMain"] [data-testid="stForm"] {padding:22px!important}
[data-testid="stMain"] :is([data-baseweb="input"],[data-baseweb="select"]>div) {
    background:#f8fafd;border-color:#d4dfec;transition:border-color .18s,box-shadow .18s;
}
[data-testid="stMain"] :is([data-baseweb="input"],[data-baseweb="select"]>div):focus-within {
    border-color:#3975db;box-shadow:0 0 0 3px #3975db1f;
}
button[kind] {font-weight:600}
button:is([kind="primary"],[kind="primaryFormSubmit"]):enabled {
    background:var(--accent);border-color:#c91430;color:white;box-shadow:var(--button-edge)
}
button:is([kind="primary"],[kind="primaryFormSubmit"]):enabled:hover {background:#ac1129}
.st-key-snow label:has(input:not(:checked)) > div:first-of-type {background:#576e8c!important}
.st-key-snow label:has(input:checked) > div:first-of-type {background:#ce1330}
/* Ảnh dùng chung, vùng tối bên trái giữ chữ rõ trên màn hình hẹp. */
.st-key-topbar {background:white;color:#101d32;box-shadow:none}
.st-key-topbar .brand {color:#101d32;font-size:20px;letter-spacing:.8px}
.st-key-navigation a[data-testid],.st-key-snow p {color:#23334b!important}
.st-key-navigation a p {font-weight:600}
.st-key-navigation a[data-testid]:hover,
.st-key-navigation > div:nth-child(ACTIVE_INDEX) a[data-testid],
.st-key-navigation > div:nth-child(ACTIVE_INDEX) a [data-testid="stIconMaterial"] {color:var(--accent)!important}
.st-key-snow {border-color:#dfe3ea}
[class*="st-key-view_"] > div {position:relative}
.st-key-banner {
    position:relative;isolation:isolate;overflow:hidden;
    width:calc(100% + 2 * var(--pad))!important;max-width:none!important;
    margin:-2rem calc(-1 * var(--pad)) -52px;
    padding:32px var(--pad) 94px!important;
    background:#0b1d33;gap:20px!important;
}
.st-key-banner::before {
    content:"";position:absolute;inset:0;z-index:-1;
    background:linear-gradient(90deg,#061426f5,#0c2037cd 33%,#13284028 83%),url("COVER_URL") center 46%/cover;
}
.st-key-view_3 [data-testid="stTabs"] [role="tablist"] {background:white;padding-inline:18px;border-radius:8px 8px 0 0}
.st-key-view_1 .st-key-banner {padding-block:46px 116px!important;margin-bottom:-78px}
.page-head span {display:flex;align-items:center;gap:12px;color:white;text-transform:uppercase;font-size:12px;font-weight:650;letter-spacing:2px;margin-bottom:12px}
.page-head span::before {content:"";height:3px;width:36px;background:#ff334a}
.page-head h1 {font-size:clamp(28px,3vw,44px);color:white;line-height:1.1;letter-spacing:-1px;font-weight:750}
.st-key-view_1 .page-head h1 {font-size:clamp(40px,4.7vw,74px);letter-spacing:-.035em;line-height:1.04}
.page-head h1::after {content:".";color:#ff334a}
.page-head p {color:#edf2f8;font-size:16px;margin:10px 0 0;max-width:650px}
.st-key-banner a[data-testid] {background:#d31130!important;color:white!important;padding:13px 20px!important;border-radius:5px!important;flex-direction:row-reverse;gap:15px!important}
.st-key-banner a[data-testid]:hover {background:#b81028!important;transform:translateY(-2px)}
.st-key-banner a :is(p,span) {color:white!important;font-weight:600}
@media(prefers-reduced-motion:no-preference) {
    .st-key-banner::before {animation:pan 14s ease-out both}
}
@keyframes pan {to {transform:scale(1.05)}}
.totals {
    position:relative;display:grid;grid-template-columns:repeat(4,1fr);
    background:white;color:#0b2038;border-radius:8px;padding:24px 0;
    box-shadow:0 8px 24px #13243a12;margin-bottom:6px
}
.totals>div {padding:0 3vw;border-left:1px solid #dfe5eb}
.totals>div:first-child {border:0}
.totals span {display:flex;align-items:center;gap:9px;font-size:15px;color:#394a62;font-weight:500}
.totals span::before,.legend i,.pending::before {
    content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#cf1630
}
.totals>div:nth-child(2) span::before {background:#153963}
.totals>div:nth-child(3) span::before {background:#098479}
.totals>div:nth-child(4) span::before {background:#df8534}
@media(max-width:760px) {
    .st-key-banner::before {background-position:65% center;opacity:.75}
    .st-key-view_1 .st-key-banner {padding-block:32px 106px!important}
    .page-head p {font-size:14px}
    .st-key-topbar {padding-bottom:0}
}
.totals strong {display:block;font:600 clamp(34px,3.15vw,50px)/1.1 "Segoe UI",sans-serif;letter-spacing:-1px;margin-top:7px}
[data-testid="stMain"] .chart-title {font-size:19px;font-weight:650;letter-spacing:-.45px;margin:0;padding:0;line-height:1.35;color:#112945}
.chart-note {font-size:14px;color:#596e88;margin-top:3px}
.breakdown {height:196px;display:flex;align-items:center;gap:7%;justify-content:space-around}
.ring {width:min(42%,174px);aspect-ratio:1;border-radius:50%;display:grid;place-items:center}
.ring div {display:grid;place-content:center;background:white;border-radius:50%;width:77%;height:77%;text-align:center;font-size:13px;color:#536885}
.ring strong {color:#112945;font-size:31px;line-height:1.15}
.legend {flex:auto;max-width:285px}
.legend div {display:flex;align-items:center;gap:9px;padding:13px 0;font-size:14px}
.legend div+div {border-top:1px solid #e4eaf3}
.legend b {margin-left:auto;font-variant-numeric:tabular-nums}
.st-key-glass_next a p {color:#c91430;font-weight:600;font-size:14px}
.short-list {overflow-x:auto}
.short-list table {width:100%;white-space:nowrap;text-align:left;font-size:14px;border:0;border-collapse:collapse;font-variant-numeric:tabular-nums}
.short-list :is(th,td) {padding:11px 14px;border:0;text-align:left}
.short-list th {background:#f2f6fc;color:#536782;font-size:13px;font-weight:600}
.short-list td {border-bottom:1px solid #e6ecf4}
.short-list tr:hover td {background:#f7faff}
.short-list tr:last-child td {border:0}
.pending {display:flex;gap:8px;align-items:center}
.pending::before {background:#153963}
.score-bar {display:flex;align-items:center;gap:12px}
.score-bar strong {min-width:58px;color:#c91430}
 .track {display:block;width:clamp(72px,9vw,160px);height:7px;background:#e4ecfa;border-radius:7px;overflow:hidden}
.score-bar .track span {display:block;height:100%;background:#153963;border-radius:7px}
.short-list {width:100%}
.short-list table {min-width:790px}
.short-list td:nth-child(4), .short-list th:nth-child(4) {text-align:right;padding-right:3vw}
.pending {background:#eef5ff;color:#214f96;width:fit-content;padding:4px 10px;border-radius:20px;font-size:13px}

.st-key-glass_result {border-top:4px solid #153963!important;background:linear-gradient(160deg,#fff,#eaf2ff)!important}
.st-key-glass_result [data-testid="stMetricValue"] {font-size:46px;color:#c91430}
.st-key-glass_selection [data-testid="stMetric"] {background:#f2f6fc;border-radius:9px;padding:12px 18px}
[data-testid="stMain"] [data-testid="stDataFrame"] {border-radius:10px}
@media (max-width:1030px) {
    .legend div {font-size:12px;gap:4px}
    .breakdown {gap:4%}
}
@media (max-width:760px) {
    .totals {grid-template-columns:1fr 1fr;row-gap:22px;padding:20px 0}
    .totals>div {padding:0 16px}
    .totals>div:nth-child(3) {border:0}
    .totals span {font-size:13px}
    .page-head span {margin-top:4px}
    [class*="st-key-glass_"] {padding:16px!important}
    .breakdown {height:auto;min-height:160px}
}
.startup {
    position:fixed; inset:0; z-index:1001; display:flex; flex-direction:column;
    justify-content:center; align-items:center; gap:11px; text-align:center;
    color:#264464; padding:24px;
}
.loading-orbit {
    display:grid; place-items:center; width:112px; height:112px; border-radius:50%;
    position:relative; background:#e2edff; box-shadow:var(--bevel); margin-bottom:9px;
}
.loading-orbit::before {
    content:""; position:absolute; inset:-3px; border-radius:50%;
    background:conic-gradient(transparent 35%,#ce1330 75%,#fff 99%,transparent);
    mask:radial-gradient(closest-side,transparent 93%,black 95%);
}
.loading-orbit img {width:88px;height:88px;border-radius:50%;border:2px solid white}
.startup strong {font-weight:700;letter-spacing:3px;font-size:25px;color:#152d4b}
.startup span {font-size:14px}
.loading-track {height:4px;width:min(230px,70vw);background:#bbd6f2;border-radius:8px;overflow:hidden;margin-top:7px}
.loading-track::after {content:"";display:block;height:100%;width:50%;border-radius:8px;background:linear-gradient(90deg,#77abff,#ce1330,#cfebfc)}
@keyframes orbit {to {transform:rotate(360deg)}}
@keyframes drift {from {transform:translateX(-105%)} to {transform:translateX(205%)}}
@keyframes arrive {from {opacity:0;transform:translateY(7px) scale(.995)} to {opacity:1;transform:none}}
@keyframes reveal {from {opacity:.15;transform:scale(.92)} to {opacity:1;transform:none}}
@keyframes fill-score {from {transform:scaleX(0)} to {transform:scaleX(1)}}

@media (prefers-reduced-motion:no-preference) {
    .loading-orbit {animation:reveal .44s ease-out}
    .loading-orbit::before {animation:orbit 1.45s linear infinite}
    .startup strong,.startup span {animation:arrive .38s ease-out both}
    .startup span {animation-delay:.08s}
    .loading-track::after {animation:drift 1.25s ease-in-out infinite}

    [class*="st-key-glass_"],[data-testid="stMain"] [data-testid="stForm"] {animation:arrive .32s ease-out}
    [role="dialog"] [data-testid="stForm"],[data-testid="stToast"],[data-testid="stMetricValue"] {animation:arrive .23s ease-out}
    [data-testid="stProgress"] [role="progressbar"] {transform-origin:left;animation:fill-score .52s cubic-bezier(.16,1,.3,1)}
    .st-key-navigation a,button[kind] {
        transition:background-color .18s,border-color .18s,box-shadow .18s,transform .16s;
    }
    :is([data-testid="stButton"],[data-testid="stFormSubmitButton"],[data-testid="stDownloadButton"]) button:enabled:hover {
        transform:translateY(-2px); box-shadow:0 5px 12px #254e8321;
    }
    .st-key-navigation a:active,button[kind]:enabled:active {transform:scale(.97);box-shadow:inset 0 1px 4px #254e831c}
}

/* Cắt theo chiều mở để danh sách giữ nguyên cỡ chữ và vị trí cuộn. */
[data-testid="stSelectboxVirtualDropdown"] {
    --closed:inset(0 0 100% 0 round 16px);
    border-radius:16px;
    box-shadow:0 12px 30px #254e831c,0 1px 4px #254e8314;
}
[data-testid="stSelectboxVirtualDropdown"][data-placement^="top"] {
    --closed:inset(100% 0 0 0 round 16px);
}
[data-testid="stSelectboxVirtualDropdown"] [role="listbox"] {
    background:linear-gradient(150deg,#f8fbfff5,#eef8ffed)!important;
    backdrop-filter:blur(20px);
    border-radius:16px;
}
@keyframes open-list {
    from {clip-path:var(--closed);opacity:.35}
    to {clip-path:inset(0 0 0 0 round 16px);opacity:1}
}
@media (prefers-reduced-motion:no-preference) {
    .st-key-navigation::before {
        transition:left .42s cubic-bezier(.22,.8,.2,1),width .36s cubic-bezier(.22,.8,.2,1);
    }
    [data-testid="stSelectboxVirtualDropdown"] [role="listbox"] {
        animation:open-list .28s cubic-bezier(.2,.75,.25,1) both;
    }
    [data-testid="stSelectbox"] svg {transition:rotate .24s ease}
    [data-testid="stSelectbox"]:has([aria-expanded="true"]) svg:last-child {rotate:180deg}
    [data-testid="stSelectboxVirtualDropdown"] [role="option"] {transition:background-color .13s ease}
}

/* Đường sáng chạy khi tải, sau đó thu nhẹ khi nội dung đã hiện. */
.page-loading {
    position:fixed; top:0; left:0; width:100%; height:3px;
    pointer-events:none; z-index:999; overflow:hidden; color:transparent;
    background:#cfebfc;
}
.page-loading::after {
    content:""; display:block; position:absolute; inset:0; width:50%;
    background:linear-gradient(90deg,transparent,#ce1330,#cfebfc,transparent);
}
@keyframes page-in {
    from {opacity:.3; transform:translateY(9px)}
    to {opacity:1; transform:none}
}
@keyframes finish-line {
    from {opacity:0;transform:scaleX(.08)}
    40% {opacity:1}
    to {opacity:0;transform:scaleX(1)}
}
@media (prefers-reduced-motion:no-preference) {
    .page-loading::after {animation:drift 1s ease-in-out infinite}
    [class*="st-key-view_"],[role="tabpanel"]:not([hidden]) {
        animation:page-in .36s cubic-bezier(.2,.75,.25,1);
        position:relative;
    }
    [class*="st-key-view_"]::before {
        content:"";position:absolute;top:-8px;left:0;right:0;height:3px;
        background:linear-gradient(90deg,transparent,#ce1330,#cfebfc,#ce1330,transparent);
        transform-origin:left; pointer-events:none; opacity:0;
        animation:finish-line .58s ease-out;
    }
}

"""

blue, teal, ice = "#153963", "#098479", "#df8534"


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


def page_header(title, subtitle, *, overview=False):
    from html import escape

    heading = escape(title)
    if overview:
        heading = heading.replace("Chiến dịch ", "Chiến dịch<br>")
    with st.container(key="banner"):
        st.html(f'<div class="page-head"><span>{escape(st.session_state.origin)}</span>'
                f'<h1>{heading}</h1><p>{escape(subtitle)}</p></div>')
        if overview:
            st.page_link(pages[3], label="Xem danh sách ưu tiên",
                         icon=":material/arrow_forward:", width="content")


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
            <span class="track" aria-hidden="true"><span style="width:{row.score:.3%}"></span></span></div></td>
            <td>{row.balance:,} €</td><td>{outcomes[row.poutcome]}</td>
            <td><span class="pending">Chưa liên hệ</span></td></tr>""")
    st.html(f"""
        <div class="short-list"><table><thead><tr>
        <th>Hạng</th><th>Mã khách hàng</th><th>Điểm tiềm năng</th><th>Số dư</th>
        <th>Chiến dịch trước</th><th>Trạng thái</th></tr></thead>
        <tbody>{''.join(rows)}</tbody></table></div>""")


def show_dashboard():
    data = st.session_state.scored
    counts = data.contact_status.value_counts().reindex(list(statuses), fill_value=0)
    available = counts["not_contacted"]
    page_header("Chiến dịch tiền gửi kỳ hạn", f"{available:,} khách hàng đang chờ liên hệ.", overview=True)
    summary_strip(data)

    left, right = st.columns([1.35, 1], gap="medium")
    with left.container(border=True, key="glass_distribution"):
        st.html('<h2 class="chart-title">Phân bố điểm tiềm năng</h2><div class="chart-note">Số hồ sơ theo khoảng xác suất đăng ký</div>')
        edges = [0, 2, 4, 6, 8, 10, 20, 100]
        bins = pd.cut(data.score * 100, edges, include_lowest=True).value_counts(sort=False)
        labels = [f"{a}–{b}%" for a,b in zip(edges,edges[1:])]
        bars = go.Figure(go.Bar(x=labels, y=bins.tolist(), text=bins.tolist(),
                                textposition="outside", cliponaxis=False,
                                marker_color=["#ce1330" if n == bins.max() else "#adc0d5" for n in bins],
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
            st.page_link(pages[3], label="Xem danh sách →", width="content")
        if available:
            table(priority(data, 5), compact=True)
        else:
            st.info("Đã xử lý tất cả hồ sơ.")


def show_customers():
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


def show_scoring():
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


def show_priority():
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


def show_evaluation():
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


# Khởi động ứng dụng
st.set_page_config(page_title="N5 DSA • Tiền gửi kỳ hạn", page_icon=":material/account_balance:",
                   layout="wide", initial_sidebar_state="collapsed")
image = b64encode((ROOT / "assets/team.webp").read_bytes()).decode()


pages = [
    st.Page(show_dashboard, url_path="dashboard", title="Tổng quan", icon=":material/dashboard:"),
    st.Page(show_customers, url_path="customers", title="Hồ sơ khách hàng", icon=":material/group:"),
    st.Page(show_scoring, url_path="scoring", title="Chấm điểm", icon=":material/calculate:"),
    st.Page(show_priority, url_path="priority", title="Danh sách ưu tiên", icon=":material/format_list_numbered:"),
    st.Page(show_evaluation, url_path="evaluation", title="Đánh giá mô hình", icon=":material/monitoring:"),
]
page = st.navigation(pages, position="hidden")
# Xác định trang đang mở bằng đường dẫn của Streamlit.
active_index = next(i for i, item in enumerate(pages, 1) if item.url_path == page.url_path)
@st.cache_data
def cover_url():
    photo = (ROOT / "assets/skyline.webp").read_bytes()
    return "data:image/webp;base64," + b64encode(photo).decode()


style = NAVY_CSS.replace("COVER_URL", cover_url())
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
    snow_script = r"""
// Chỉ dùng một lớp tuyết cho cả phiên Streamlit, kể cả khi chuyển trang.
export default function snow({parentElement, data}) {
  const previous = parentElement.winter;
  if (previous) {
    clearTimeout(previous.timer);
    previous.select(data);
    return previous.cleanup;
  }
  const layer = document.createElement("div");
  layer.id = "n5-winter";
  layer.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:990;overflow:hidden";
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  canvas.style.cssText = "display:block;width:100%;height:100%";
  const ball = document.createElement("button");
  ball.type = "button";
  ball.id = "n5-snowball";
  ball.title = "Rê ngang để gom tuyết · Nhấn đúp để thu nhỏ";
  ball.setAttribute("aria-label", "Quả cầu tuyết. Dùng phím trái, phải để lăn. Nhấn Enter để thu nhỏ.");
  ball.style.cssText = "position:absolute;pointer-events:auto;touch-action:none;border:0;border-radius:50%;background:transparent;cursor:ew-resize;padding:0;user-select:none";
  const strip = document.createElement("div");
  strip.id = "n5-snow-strip";
  strip.title = "Rê chậm để lăn tuyết · Quét nhanh để tung tuyết";
  strip.style.cssText = "position:absolute;pointer-events:auto;height:24px;cursor:ew-resize;touch-action:pan-y;user-select:none";
  layer.append(canvas, strip, ball);
  document.body.append(layer);
  const ctx = canvas.getContext("2d");
  const events = new AbortController();
  const listen = (node, type, fn) => node.addEventListener(type, fn, {signal:events.signal});
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = (x, low, high) => Math.min(high, Math.max(low, x));
  // Tọa độ hạt tuyết theo cửa sổ, tọa độ quả cầu theo khối nội dung.
  const targets = {
    1: ".totals",
    2: ".st-key-glass_filters",
    3: '[role="tablist"], [data-testid="stTabs"]',
    4: '.st-key-glass_selection, [data-testid="stAlert"]',
    5: '[data-testid="stHorizontalBlock"]'
  };
  let page = data, anchor, left = 0, top = 0, width = 0;
  const step = 4;
  let w, h, limit, maxRadius, flakes, depth, frame, lastTime = 0;
  let x, y, radius = 0, angle = 0, velocity = 0, active = null;
  let offset, lastMove, startX, lastTap = 0, lastX = 0;
  let fall = null, sweeping = false, distance = 0;
  const dust = [];
  const banks = new Map();
  const mouse = {x:-500, y:-500};
  const fastSpeed = 760;
  const hideTrack = hidden => {
    strip.hidden = hidden;
    ball.hidden = hidden || !radius || !!fall || sweeping;
  };
  const indexAt = px => clamp(Math.round(px / step), 0, depth.length-1);
  const heightAt = px => depth[indexAt(px)];

  function flake(initial) {
    const size = 0.8 + 1.6 * Math.random();
    return {x:Math.random()*w, y:initial ? Math.random()*h : -5,
            size, speed:28+size*25, phase:Math.random()*6.28};
  }

  // Đo lại sau khi chuyển trang, cuộn hoặc thay đổi chiều rộng.
  function position() {
    if (!anchor?.isConnected) {
      const view = document.querySelector(".st-key-view_"+page);
      anchor = view?.querySelector(targets[page]);
    }
    const rect = anchor?.getBoundingClientRect();
    if (!rect || rect.width < 70) {
      hideTrack(true);
      return false;
    }
    const inset = page === 3 ? 0 : 9;
    left = rect.left + inset;
    top = rect.top + (page === 3 ? 0 : 2);
    const span = Math.round(rect.width - 2*inset);
    if (width !== span) {
      const old = depth;
      const fraction = width ? x/width : (banks.get(page)?.fraction ?? 0.73);
      width = span;
      x = clamp(fraction*width,radius,width-radius);
      const count = Math.ceil(width/step)+1;
      depth = Array.from({length:count}, (_,i) => {
        if (old) return old[Math.round(i*(old.length-1)/(count-1))];
        return 7 + 1.8*Math.sin(i/11) + 1.2*Math.sin(i/5);
      });
    }
    const hidden = top <= 0 || top > h + 65;
    hideTrack(hidden);
    strip.style.left = left+"px";
    strip.style.width = width+"px";
    strip.style.top = (top-24)+"px";
    return !hidden;
  }

  function resize() {
    w = layer.clientWidth;
    h = layer.clientHeight;
    if (!w || !h) return;
    const ratio = Math.min(devicePixelRatio, 1.5);
    canvas.width = Math.round(w*ratio);
    canvas.height = Math.round(h*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    limit = 16;
    maxRadius = 23;
    flakes = Array.from({length:clamp(Math.round(w*h/11000),35,165)},()=>flake(true));
    paint();
  }

  // Hạt chạm bề mặt sẽ bồi thêm tuyết ở điểm rơi và hai bên.
  function land(f) {
    const center = indexAt(f.x-left);
    for (let i=Math.max(0,center-6); i<=Math.min(depth.length-1,center+6); i++) {
      const gain = f.size * 1.3 * Math.exp(-((i-center)**2)/10);
      depth[i] += gain * Math.max(0,1-depth[i]/limit);
    }
    // Các hạt ở dưới khối tiếp tục rơi qua phần còn lại của trang.
    if (Math.random()<0.65) f.y = top+f.size+1;
    else Object.assign(f,flake(false));
  }

  // Chỉ tạo bụi ở nơi còn tuyết, giới hạn số hạt cho màn hình nhỏ.
  function scatter(px, amount, direction) {
    if (reduced.matches || amount < 1) return;
    const count = Math.min(3,Math.ceil(amount/7));
    for (let i=0; i<count && dust.length<320; i++) {
      dust.push({x:px, y:-amount, vx:direction*(35+Math.random()*115),
                 vy:-45-Math.random()*155, size:0.9+Math.random()*1.9,
                 age:0, life:0.32+Math.random()*0.42});
    }
  }

  function sweep(from, to) {
    const direction = Math.sign(to-from);
    const start = indexAt(Math.min(from,to)-6);
    const end = indexAt(Math.max(from,to)+6);
    for (let i=start; i<=end; i++) {
      scatter(i*step,depth[i]-1,direction);
      depth[i] = Math.min(depth[i],0.7);
    }
  }

  function roll(target) {
    if (fall) return;
    const next = clamp(target,0,width);
    const delta = next-x;
    if (!delta) return;
    // Chỉ tạo quả cầu khi có chuyển động và có tuyết để gom.
    if (!radius) {
      if (heightAt(x)<=2 && heightAt(next)<=2) {
        x = next;
        return;
      }
      radius = 3;
      angle = 0;
    }
    angle += delta/radius;
    // Quét cả quãng đường để kéo nhanh vẫn tạo một vệt liên tục.
    const start = indexAt(Math.min(x,next));
    const end = indexAt(Math.max(x,next));
    for (let i=start; i<=end; i++) {
      const picked = Math.max(0,depth[i]-2)*0.85;
      depth[i] -= picked;
      radius = Math.min(maxRadius,Math.sqrt(radius*radius + picked*step/Math.PI));
    }
    x = next;
    if (x === 0 || x === width) {
      const side = x ? 1 : -1;
      velocity = 0;
      fall = {side, age:0, startY:-radius-heightAt(x)+2};
      if (active!==null && layer.hasPointerCapture(active)) layer.releasePointerCapture(active);
      active = null;
      strip.style.cursor = ball.style.cursor = "ew-resize";
      if (reduced.matches) reset();
    }
  }

  function bank(shift, fill) {
    ctx.beginPath();
    ctx.moveTo(0,0);
    for (let i=0; i<depth.length; i++) {
      const px = Math.min(i*step,width);
      const taper = Math.min(1,px/12,(width-px)/12);
      const py = Math.min(0,shift-depth[i])*taper;
      ctx.lineTo(px,py);
    }
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
  }

  function paint(visible = position()) {
    ctx.clearRect(0,0,w,h);
    if (!reduced.matches) {
      for (const f of flakes) {
        ctx.beginPath();
        ctx.arc(f.x,f.y,f.size,0,2*Math.PI);
        ctx.fillStyle = "rgba(255,255,255,.88)";
        ctx.strokeStyle = "rgba(64,122,188,.27)";
        ctx.lineWidth = 0.9;
        ctx.fill();
        ctx.stroke();
      }
    }
    if (!visible) return;
    ctx.save();
    ctx.translate(left,top);
    const frost = ctx.createLinearGradient(0,-limit,0,0);
    frost.addColorStop(0,"#ffffff");
    frost.addColorStop(1,"#c4dcf6");
    bank(-1.2,"#a4c4e5");
    bank(0,"white");
    bank(3,frost);
    for (const p of dust) {
      const alpha = 1-p.age/p.life;
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(p.x,p.y,p.size*Math.sqrt(alpha),0,2*Math.PI);
      ctx.fillStyle = "#ffffff";
      ctx.strokeStyle = "#9ab9de";
      ctx.lineWidth = 0.8;
      ctx.fill();
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    if (sweeping || !radius) {
      ctx.restore();
      return;
    }
    y = -radius-heightAt(x)+2;
    if (fall) {
      // Lăn vượt góc rồi rơi theo gia tốc, tan dần trước khi tái xuất.
      const t = fall.age;
      y = fall.startY + 880*t*t;
      ctx.translate(fall.side*95*t,0);
      ctx.globalAlpha = clamp((0.62-t)/0.28,0,1);
    }
    const r = radius;
    ctx.save();
    ctx.translate(x,y);
    const light = ctx.createRadialGradient(-r*.32,-r*.38,r*.1,0,0,r);
    light.addColorStop(0,"white");
    light.addColorStop(.65,"#f1f8ff");
    light.addColorStop(1,"#bed9f5");
    ctx.fillStyle = light;
    ctx.shadowColor = "rgba(30,70,130,.32)";
    ctx.shadowBlur = 6;
    ctx.shadowOffsetY = 2;
    ctx.beginPath();
    ctx.arc(0,0,r,0,2*Math.PI);
    ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.rotate(angle);
    ctx.fillStyle = "rgba(125,170,211,.4)";
    for (let i=0; i<13; i++) {
      ctx.rotate(2.4);
      ctx.beginPath();
      ctx.arc(r*(.2+.047*i),0,.6+i%3*.23,0,2*Math.PI);
      ctx.fill();
    }
    ctx.restore();
    ctx.restore();
    const size = 2*r;
    ball.style.width = ball.style.height = size+"px";
    ball.style.transform = "translate("+(left+x-size/2)+"px,"+(top+y-size/2)+"px)";
    ball.style.top = ball.style.left = "0";
  }

  function tick(now) {
    frame = 0;
    if (document.hidden) return;
    if (now-lastTime>=30) {
      const dt = Math.min(.06,(now-lastTime)/1000);
      lastTime = now;
      const visible = position();
      for (const f of flakes) {
        f.x = (f.x+w+dt*(8+15*Math.sin(now/1350+f.phase)))%w;
        // Lực hút giảm dần theo khoảng cách. Hạt luôn tiếp tục rơi.
        const dx = mouse.x-f.x, dy = mouse.y-f.y;
        const influence = Math.max(0,1-(dx*dx+dy*dy)/14400);
        f.x += dx*0.72*influence*dt;
        const before = f.y+f.size;
        f.y += (f.speed+dy*0.19*influence)*dt;
        if (visible && f.x>=left && f.x<=left+width) {
          const surface = top-heightAt(f.x-left);
          if (before < surface && f.y+f.size >= surface) land(f);
        }
        if (f.y > h+5) Object.assign(f,flake(false));
      }
      for (let i=dust.length-1;i>=0;i--) {
        const p = dust[i];
        p.age += dt;
        p.x += p.vx*dt;
        p.y += p.vy*dt;
        p.vy += 420*dt;
        if (p.age>=p.life) dust.splice(i,1);
      }
      if (fall) {
        fall.age += dt;
        angle += fall.side*dt*5;
        if (fall.age >= 0.62) reset();
      }
      paint(visible);
    }
    frame = requestAnimationFrame(tick);
  }

  function resume() {
    cancelAnimationFrame(frame);
    if (reduced.matches) {
      dust.length = 0;
      if (fall) reset();
    }
    velocity = 0;
    paint();
    if (!document.hidden && !reduced.matches) frame = requestAnimationFrame(tick);
  }

  function reset() {
    fall = null;
    radius = 0;
    velocity = angle = 0;
    paint();
  }

  // Chuột chỉ cần rê ngang, màn hình cảm ứng vẫn dùng thao tác vuốt.
  let hoverStart = null;
  let hovering = false;
  let idleTimer;
  function stopHover() {
    clearTimeout(idleTimer);
    hoverStart = null;
    if (!hovering) return;
    hovering = false;
    velocity = 0;
    sweeping = false;
    if (!fall) reset();
  }

  function hover(e) {
    if (active!==null || fall || strip.hidden || e.buttons) {
      stopHover();
      return;
    }
    const px = e.clientX-left;
    const py = e.clientY-top;
    const onBall = radius > 0 && !sweeping && Math.hypot(px-x,py-y)<=radius+2;
    const overSnow = py>=-24 && py<=2;
    if (!onBall && !overSnow) {
      stopHover();
      return;
    }
    if (!hoverStart || (!hovering && e.timeStamp-hoverStart.time>420)) {
      if (px<0 || px>width) return;
      hoverStart = {x:e.clientX, time:e.timeStamp, onBall};
      return;
    }
    if (!hovering) {
      // Bỏ qua chuyển động dọc và rung nhẹ khi người dùng đi qua dải tuyết.
      if (Math.abs(e.clientX-hoverStart.x)<3) return;
      hovering = true;
      lastX = hoverStart.x;
      lastMove = hoverStart.time;
      distance = velocity = offset = 0;
      if (!hoverStart.onBall) {
        x = clamp(lastX-left,1,width-1);
        radius = 0;
      }
    }
    moveSnow(e);
    clearTimeout(idleTimer);
    idleTimer = setTimeout(stopHover,420);
    if (px<=0 || px>=width) stopHover();
  }

  listen(document,"pointermove",e=>{
    if (e.pointerType !== "touch") {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      if (e.pointerType==="mouse") hover(e);
    }
  });
  listen(document,"pointerleave",()=>{mouse.x = mouse.y = -500; stopHover();});

  function begin(e) {
    if (!e.isPrimary || e.button!==0 || fall || active!==null) return;
    stopHover();
    active = e.pointerId;
    startX = lastX = e.clientX;
    if (e.currentTarget===strip) {
      x = clamp(startX-left,1,width-1);
      radius = 0;
    }
    offset = startX-left-x;
    velocity = distance = 0;
    lastMove = e.timeStamp;
    layer.setPointerCapture(active);
    strip.style.cursor = ball.style.cursor = "grabbing";
    paint();
  }

  listen(strip,"pointerdown",begin);
  listen(ball,"pointerdown",begin);
  listen(layer,"pointermove",e=>{
    if (e.pointerId!==active || fall) return;
    moveSnow(e);
  });
  function moveSnow(e) {
    const target = clamp(e.clientX-left-offset,0,width);
    if (!hovering && distance===0 && Math.abs(e.clientX-startX)<3) return;
    const elapsed = Math.max(5,e.timeStamp-lastMove);
    const dx = e.clientX-lastX;
    distance += Math.abs(dx);
    // Lọc rung tay khi bắt đầu kéo và giảm dao động giữa hai chế độ.
    const speed = dx*1000/elapsed;
    velocity = 0.48*velocity + 0.52*clamp(speed,-3000,3000);
    if (hovering && sweeping && Math.abs(velocity)<fastSpeed*0.50) {
      sweeping = false;
      radius = 0;
    }
    if (!sweeping && distance>12 && Math.abs(velocity)>fastSpeed) {
      sweeping = true;
      scatter(x,radius,Math.sign(dx));
    }
    lastX = e.clientX;
    lastMove = e.timeStamp;
    if (sweeping) {
      sweep(x,target);
      x = target;
    } else {
      roll(target);
    }
    paint();
  }
  listen(layer,"lostpointercapture",e=>{
    if (active!==e.pointerId) return;
    active = null;
    if (sweeping) {
      sweeping = false;
      x = clamp(x,16,width-16);
      reset();
    }
    if (!fall) reset();
    strip.style.cursor = ball.style.cursor = "ew-resize";
  });
  listen(layer,"pointerup",e=>{
    if (e.pointerId !== active) return;
    if (distance>5 || fall) {
      lastTap = 0;
      return;
    }
    if (lastTap && e.timeStamp-lastTap < 420) reset();
    lastTap = e.timeStamp;
  });
  listen(ball,"dblclick",reset);
  listen(ball,"click",e=>{
    if (e.detail===0) reset();
  });
  listen(ball,"keydown",e=>{
    if (e.key!=="ArrowLeft" && e.key!=="ArrowRight") return;
    e.preventDefault();
    velocity=0;
    roll(x+(e.key==="ArrowRight"?28:-28));
    paint();
  });
  listen(window,"blur",stopHover);
  listen(window,"resize",()=>{stopHover();resize();});
  document.addEventListener("scroll",()=>{stopHover();paint();},{capture:true,passive:true,signal:events.signal});
  const layout = new ResizeObserver(()=>paint());
  const changes = new MutationObserver(()=>{
    if (!anchor?.isConnected) paint();
  });
  const main = document.querySelector('[data-testid="stMainBlockContainer"]');
  if (main) {
    layout.observe(main);
    changes.observe(main,{childList:true,subtree:true});
  }
  listen(document,"visibilitychange",resume);
  listen(reduced,"change",resume);
  // Streamlit có thể dựng lại cùng thành phần khi đổi trang.
  // Chỉ hủy khi nó thực sự rời giao diện.
  const winter = {
    select(newPage) {
      if (page !== newPage) {
        stopHover();
        if (width) banks.set(page, {depth, fraction:x/width});
        page = newPage;
        anchor = null;
        const saved = banks.get(page);
        width = 0;
        depth = saved?.depth;
        radius = 0;
        angle = 0;
        fall = null;
        dust.length = 0;
        sweeping = false;
        if (active!==null && layer.hasPointerCapture(active)) layer.releasePointerCapture(active);
        active = null;
        velocity = 0;
      }
      paint();
    },
    cleanup() {
      winter.timer = setTimeout(() => {
        cancelAnimationFrame(frame);
        clearTimeout(idleTimer);
        layout.disconnect();
        changes.disconnect();
        events.abort();
        layer.remove();
        delete parentElement.winter;
      }, 60);
    }
  };
  parentElement.winter = winter;
  resize();
  resume();
  return winter.cleanup;
}
"""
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
