import streamlit as st

from valuation import (
    DEFAULT_MILEAGE_JOD_PER_10K,
    estimate_value,
    find_reference,
    load_data,
    verdict,
)

st.set_page_config(page_title="تقدير قيمة السيارة", page_icon="🚗")
st.title("تقدير قيمة السيارة (نسخة تجريبية)")
st.caption(
    "مبني على إعلانات OpenSooq فقط. الأسعار هون أسعار معروضة للبيع، "
    "مش أسعار بيع فعلية، والتقدير مؤشر وليس قيمة نهائية."
)

df = load_data()

# ---------- الإعدادات الجانبية (افتراضات قابلة للتعديل) ----------
with st.sidebar:
    st.header("الافتراضات")
    mileage_rate = st.slider(
        "خسارة السعر لكل 10,000 كم (دينار)",
        min_value=0, max_value=500, value=DEFAULT_MILEAGE_JOD_PER_10K, step=10,
    )

# ---------- مدخلات المستخدم ----------
makes = sorted(df["make"].unique())
default_make = makes.index("byd") if "byd" in makes else 0
make = st.selectbox("الماركة", makes, index=default_make)

models = sorted(df[df["make"] == make]["base_model"].unique())
base_model = st.selectbox("الموديل", models)

col1, col2 = st.columns(2)
with col1:
    year = st.number_input("السنة", min_value=2000, max_value=2027, value=2025, step=1)
with col2:
    condition = st.radio("الحالة", ["جديدة", "مستعملة"], horizontal=True)

is_new = condition == "جديدة"
km = None
if not is_new:
    km = st.number_input("الكيلومترات", min_value=0, max_value=1_000_000, value=50000, step=1000)

amount = st.number_input("المبلغ اللي بدك تدخله (دينار)", min_value=0, value=20000, step=500)

if st.button("احسب", type="primary"):
    ref, match_note = find_reference(df, make, base_model, int(year))
    if ref is None:
        st.warning(match_note)
    else:
        est = estimate_value(
            ref, km=km, is_new=is_new,
            mileage_rate=mileage_rate,
        )
        st.subheader("النتيجة")
        st.caption(f"مستوى التطابق: {match_note} · عدد الإعلانات المرجعية: {est['n']}")

        c1, c2, c3 = st.columns(3)
        c1.metric("الحد الأدنى المقدّر", f"{est['low']:,.0f} JOD")
        c2.metric("الوسيط المقدّر", f"{est['median']:,.0f} JOD")
        c3.metric("الحد الأعلى المقدّر", f"{est['high']:,.0f} JOD")

        text, color = verdict(amount, est["median"])
        if color == "green":
            st.success(text)
        elif color == "orange":
            st.warning(text)
        elif color == "red":
            st.error(text)
        else:
            st.info(text)

        with st.expander("تفاصيل الحساب"):
            st.write(f"تعديل الكيلومترات: {est['km_adjustment']:,.0f} JOD")
            listings = ref[["base_model", "year", "price_jod", "mileage_km", "is_new", "trim"]]
            st.dataframe(listings.sort_values("price_jod"))
