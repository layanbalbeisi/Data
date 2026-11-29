"""
منطق التقدير (بدون واجهة). الواجهة في app.py.
كل الافتراضات موجودة بوضوح هون، وبتقدر تغيرها.
"""

import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "data", "opensooq_clean.csv")

MIN_LISTINGS = 3              # أقل عدد إعلانات نعتمد عليه
YEAR_TOLERANCES = [(0, "نفس السنة"), (1, "سنة قريبة (±1)"), (3, "سنة قريبة (±3)")]

# افتراضات (مش من الداتا إلا إذا مذكور غير هيك)
DEFAULT_MILEAGE_JOD_PER_10K = 150   # تقريب من الداتا (وسيط تأثير الكيلومترات)
DEFAULT_ACCIDENT_DISCOUNTS = {       # افتراضات، مش من الداتا
    "سليمة": 0.00,
    "حادث بسيط": 0.05,
    "حادث كبير": 0.15,
}
DEFAULT_TOLERANCE_OK = 0.10          # ضمن 10% = مناسب
DEFAULT_TOLERANCE_NOTE = 0.20        # بين 10% و20% = مقبول مع ملاحظة


def load_data(path=DATA_PATH):
    df = pd.read_csv(path)
    df["make"] = df["make"].str.lower()
    df["base_model"] = df["base_model"].str.upper()
    df["mileage_km"] = pd.to_numeric(df["mileage_km"], errors="coerce")
    df["is_new"] = df["is_new"].astype(int)
    return df


def find_reference(df, make, base_model, year):
    """يرجع (الإعلانات المرجعية، وصف مستوى التطابق) أو (None، سبب)."""
    same_model = df[(df["make"] == make.lower()) & (df["base_model"] == base_model.upper())]
    for tol, label in YEAR_TOLERANCES:
        ref = same_model[(same_model["year"] - year).abs() <= tol]
        if len(ref) >= MIN_LISTINGS:
            return ref, label
    return None, f"ما في داتا كافية لهالموديل (أقل من {MIN_LISTINGS} إعلانات)"


def estimate_value(ref, km=None, is_new=True,
                   mileage_rate=DEFAULT_MILEAGE_JOD_PER_10K,
                   accident="سليمة", accident_discounts=None):
    """يرجع قاموس فيه الحد الأدنى والوسيط والحد الأعلى بعد تعديل الكيلومترات والحادث."""
    accident_discounts = accident_discounts or DEFAULT_ACCIDENT_DISCOUNTS

    p25, median, p75 = ref["price_jod"].quantile([0.25, 0.5, 0.75])

    # تعديل الكيلومترات: كل 10,000 كم زيادة عن وسيط المستعمل بتنقص السعر
    km_adj = 0.0
    if not is_new and km is not None:
        used = ref[ref["is_new"] == 0]["mileage_km"].dropna()
        if len(used) > 0:
            ref_km = used.median()
            km_adj = -((km - ref_km) / 10000) * mileage_rate

    accident_factor = 1 - accident_discounts.get(accident, 0.0)

    def adjust(v):
        return max(0, (v + km_adj) * accident_factor)

    return {
        "low": adjust(p25),
        "median": adjust(median),
        "high": adjust(p75),
        "n": len(ref),
        "km_adjustment": km_adj,
        "accident_factor": accident_factor,
    }


def verdict(amount, estimated_median,
            ok=DEFAULT_TOLERANCE_OK, note=DEFAULT_TOLERANCE_NOTE):
    """يقيّم المبلغ اللي المستخدم بيدخله مقابل الوسيط."""
    if estimated_median <= 0:
        return "ما قدرنا نقيّم", "gray"
    diff = (amount - estimated_median) / estimated_median
    direction = "أعلى" if diff > 0 else "أقل"
    pct = abs(diff) * 100
    if abs(diff) <= ok:
        return f"مناسب: أقل من 10% فرق ({direction} بـ {pct:.0f}%)", "green"
    if abs(diff) <= note:
        return f"مقبول مع ملاحظة: {direction} بـ {pct:.0f}% من السعر المقدّر", "orange"
    return f"بعيد عن السوق: {direction} بـ {pct:.0f}% من السعر المقدّر", "red"
