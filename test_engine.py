"""
اختبار دقة المحرك: نقارن نتائجه بحلول مرجعية مستقلة (scipy وبالتجربة الشاملة).
التشغيل:  python test_engine.py
هذا الاختبار يصلح كدليل "دقة الحلول" في الفصل الرابع من الرسالة.
"""
import itertools

import numpy as np
from scipy.optimize import linprog

import engine as E


def check(name, cond, detail=""):
    print(("نجح   " if cond else "فشل   ") + name + (f"  {detail}" if detail else ""))
    assert cond, name


# ---------- 1) مزيج المنتجات مقابل scipy ----------
def ref_product_mix(products, resources):
    c = [-p["profit"] for p in products]
    A = [[p["use"].get(r, 0) for p in products] for r in resources]
    b = list(resources.values())
    bounds = [(p.get("min") or 0, p.get("max")) for p in products]
    res = linprog(c, A_ub=A, b_ub=b, bounds=bounds, method="highs")
    return -res.fun, res.x


products = [
    {"name": "قهوة", "profit": 18, "min": 100, "max": None, "use": {"ساعات": 0.5, "مواد": 25}},
    {"name": "مخبوزات", "profit": 6, "min": 300, "max": None, "use": {"ساعات": 0.2, "مواد": 4}},
    {"name": "حلويات", "profit": 12, "min": 0, "max": 400, "use": {"ساعات": 0.4, "مواد": 9}},
]
resources = {"ساعات": 400, "مواد": 6000}
out = E.solve_product_mix(products, resources)
ref_obj, ref_x = ref_product_mix(products, resources)
check("مزيج المنتجات: الربح يطابق scipy", abs(out["profit"] - ref_obj) < 1e-4, f"{out['profit']:.4f} مقابل {ref_obj:.4f}")
for u in out["usage"]:
    check(f"المورد {u['resource']} لا يتجاوز المتاح", u["used"] <= u["available"] + 1e-6)
for p in products:
    q = out["plan"][p["name"]]
    check(f"الحد الأدنى محترم: {p['name']}", q >= (p["min"] or 0) - 1e-6)
    if p["max"]:
        check(f"الحد الأقصى محترم: {p['name']}", q <= p["max"] + 1e-6)

# أثر زيادة وحدة من مورد = فرق الربح الحقيقي عند إعادة الحل بمرجع scipy
for u in out["usage"]:
    bumped = dict(resources)
    bumped[u["resource"]] += 1
    ref2, _ = ref_product_mix(products, bumped)
    check(f"أثر وحدة إضافية من {u['resource']}", abs(u["gain_per_unit"] - (ref2 - ref_obj)) < 1e-4,
          f"{u['gain_per_unit']:.4f} مقابل {ref2 - ref_obj:.4f}")

# حالة تعادل (حلول مثلى متعددة): نسبة الربح للمواد متساوية
tie = [
    {"name": "A", "profit": 40, "min": 10, "max": None, "use": {"ساعات": 2, "مواد": 20}},
    {"name": "B", "profit": 30, "min": 15, "max": None, "use": {"ساعات": 1, "مواد": 15}},
]
tie_out = E.solve_product_mix(tie, {"ساعات": 100, "مواد": 1200})
check("حالة التعادل: الربح الأقصى 2400", abs(tie_out["profit"] - 2400) < 1e-4)
check("حالة التعادل: يكشف تعدد الحلول المثلى", tie_out["alternative_optima"] is True)
lo, hi = tie_out["ranges"]["A"]
check("حالة التعادل: نطاق A من 10 إلى 30", abs(lo - 10) < 1e-3 and abs(hi - 30) < 1e-3, f"{lo:.2f} إلى {hi:.2f}")

# تغيير ربح B إلى 28 يلغي التعادل
tie[1]["profit"] = 28
no_tie = E.solve_product_mix(tie, {"ساعات": 100, "مواد": 1200})
check("بدون تعادل: حل وحيد", no_tie["alternative_optima"] is False)

# حالة غير ممكنة
bad = E.solve_product_mix(
    [{"name": "A", "profit": 5, "min": 1000, "max": None, "use": {"ساعات": 1}}], {"ساعات": 10}
)
check("غير ممكن: رسالة واضحة", bad["status"] == "Infeasible" and "message" in bad)

# بلا حدود
unb = E.solve_product_mix([{"name": "A", "profit": 5, "min": 0, "max": None, "use": {}}], {"ساعات": 10})
check("بلا حد: يُكشف", unb["status"] == "Unbounded")

# ---------- 2) التسعير ----------
# بمرونة -2 وتكلفة 50: السعر الأمثل النظري = c*e/(1+e) = 100
g = E.price_grid(base_price=80, base_demand=1000, unit_cost=50, elasticity=-2.0, span=0.30, step=0.05)
best = g["rows"][g["best_index"]]
check("التسعير: السعر الأمثل النظري 100", abs(best["price"] - 100) < 1e-9, f"{best['price']:.2f}")

# ---------- 3) توزيع التسويق مقابل scipy ----------
channels = [
    {"name": "تواصل", "cac": 40, "min": 500, "max": 6000},
    {"name": "مؤثرون", "cac": 70, "min": 0, "max": 4000},
    {"name": "بحث", "cac": 55, "min": 0, "max": 5000},
]
m, budget = 120, 10000
mk = E.allocate_marketing(channels, budget, m)
c = [-(m / ch["cac"] - 1) for ch in channels]
ref = linprog(c, A_ub=[[1, 1, 1]], b_ub=[budget], bounds=[(ch["min"], ch["max"]) for ch in channels], method="highs")
check("التسويق: الربح الصافي يطابق scipy", abs(mk["net_profit"] + ref.fun) < 1e-4, f"{mk['net_profit']:.2f} مقابل {-ref.fun:.2f}")
check("التسويق: الإنفاق ضمن الميزانية", mk["total_spend"] <= budget + 1e-6)
infe = E.allocate_marketing([{"name": "x", "cac": 10, "min": 500, "max": None}], 100, 50)
check("التسويق: ميزانية لا تكفي الحدود الدنيا", infe["status"] == "Infeasible")

# ---------- 4) الاستثمار مقابل التجربة الشاملة ----------
opts = [
    {"name": "فرع جديد", "cost": 200000, "payoffs": [420000, 260000, 90000]},
    {"name": "خط إلكتروني", "cost": 120000, "payoffs": [260000, 170000, 80000]},
    {"name": "منتج جديد", "cost": 90000, "payoffs": [190000, 120000, 40000]},
]
probs = [0.5, 0.3, 0.2]
budget = 300000
inv = E.evaluate_investments(opts, ["مرتفع", "متوسط", "منخفض"], probs, budget)

best_val, best_set = -1e18, ()
for r in range(len(opts) + 1):
    for sub in itertools.combinations(range(len(opts)), r):
        if sum(opts[i]["cost"] for i in sub) <= budget:
            v = sum(probs[s] * (opts[i]["payoffs"][s] - opts[i]["cost"]) for i in sub for s in range(3))
            if v > best_val:
                best_val, best_set = v, sub
check("الاستثمار: القيمة المتوقعة تطابق التجربة الشاملة", abs(inv["total_emv"] - best_val) < 1e-3, f"{inv['total_emv']:.0f} مقابل {best_val:.0f}")
check("الاستثمار: الحزمة المختارة تطابق", sorted(inv["chosen"]) == sorted(opts[i]["name"] for i in best_set), str(inv["chosen"]))
check("الاستثمار: لا تتجاوز الميزانية", inv["total_cost"] <= budget)

# قيمة المعلومة الكاملة بالتجربة الشاملة
exp_perfect = 0
for s in range(3):
    vbest = 0
    for r in range(len(opts) + 1):
        for sub in itertools.combinations(range(len(opts)), r):
            if sum(opts[i]["cost"] for i in sub) <= budget:
                vbest = max(vbest, sum(opts[i]["payoffs"][s] - opts[i]["cost"] for i in sub))
    exp_perfect += probs[s] * vbest
check("الاستثمار: قيمة المعلومة الكاملة", abs(inv["evpi"] - (exp_perfect - max(best_val, 0))) < 1e-3, f"{inv['evpi']:.0f}")

bad_p = E.evaluate_investments(opts, ["أ", "ب", "ج"], [0.5, 0.3, 0.3], budget)
check("الاستثمار: يرفض احتمالات لا تساوي 100%", bad_p["status"] == "Invalid")

# كل الخيارات خاسرة: الأفضل عدم الاستثمار
losing = [{"name": "سيئ", "cost": 100, "payoffs": [50, 40, 30]}]
lo_out = E.evaluate_investments(losing, ["أ", "ب", "ج"], [0.4, 0.3, 0.3], 1000)
check("الاستثمار: لا يختار خياراً خاسراً", lo_out["chosen"] == [] and lo_out["invest_nothing_better"])

print("\nكل الاختبارات نجحت.")
