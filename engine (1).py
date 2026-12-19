"""
محرك بحوث العمليات للنموذج الأولي.

هذا الملف هو "العقل الحسابي": يستقبل أرقاماً ويعيد حلولاً مثلى.
لا يوجد فيه أي ذكاء اصطناعي، وكل نتيجة يمكن التحقق منها رياضياً.

الوحدات:
  1) solve_product_mix       برمجة خطية: مزيج المنتجات وتخصيص الموارد
  2) price_scenarios ...     مقارنة سيناريوهات التسعير (مع مرونة الطلب)
     allocate_marketing      برمجة خطية: توزيع ميزانية التسويق
  3) evaluate_investments    برمجة ثنائية + القيمة المتوقعة (EMV) + قيمة المعلومة الكاملة
"""
from __future__ import annotations

import itertools
import math

import pulp

TOL = 1e-6


# ----------------------------------------------------------------------
# أدوات مساعدة
# ----------------------------------------------------------------------
def _cbc():
    return pulp.PULP_CBC_CMD(msg=False)


def _clean(v):
    """يحول القيم الشبه صفرية الناتجة عن الحساب إلى صفر."""
    if v is None:
        return 0.0
    return 0.0 if abs(v) < 1e-9 else float(v)


# ----------------------------------------------------------------------
# 1) مزيج المنتجات وتخصيص الموارد (LP)
# ----------------------------------------------------------------------
def _product_mix_lp(products, resources, coeffs, sense, profit_floor=None):
    prob = pulp.LpProblem("product_mix", sense)
    x = []
    for i, p in enumerate(products):
        lo = p.get("min") or 0.0
        hi = p.get("max")
        x.append(pulp.LpVariable(f"x{i}", lo, hi))
    prob += pulp.lpSum(coeffs[i] * x[i] for i in range(len(x)))
    for r, avail in resources.items():
        prob += (
            pulp.lpSum(p["use"].get(r, 0.0) * x[i] for i, p in enumerate(products))
            <= avail
        )
    if profit_floor is not None:
        prob += pulp.lpSum(p["profit"] * x[i] for i, p in enumerate(products)) >= profit_floor
    prob.solve(_cbc())
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        return status, None, None
    return status, [_clean(v.value()) for v in x], _clean(pulp.value(prob.objective))


def solve_product_mix(products, resources):
    """
    products : قائمة قواميس {name, profit, min, max, use:{اسم المورد: الكمية للوحدة}}
               min و max اختياريان (max=None يعني بلا سقف)
    resources: قاموس {اسم المورد: المتاح}
    """
    if not products:
        return {"status": "Invalid", "message": "أضف منتجاً واحداً على الأقل."}
    names = [p["name"] for p in products]
    if len(set(names)) != len(names):
        return {"status": "Invalid", "message": "أسماء المنتجات يجب ألا تتكرر."}

    profits = [p["profit"] for p in products]
    status, qty, obj = _product_mix_lp(products, resources, profits, pulp.LpMaximize)

    if status == "Infeasible":
        return {
            "status": status,
            "message": "لا توجد خطة تحقق كل الشروط معاً. غالباً الحدود الدنيا للمنتجات تحتاج موارد أكثر من المتاح. "
                       "خفّض الحدود الدنيا أو زد الموارد.",
        }
    if status == "Unbounded":
        return {
            "status": status,
            "message": "الربح يزداد بلا نهاية: يوجد منتج لا يستهلك أي مورد محدود ولا سقف لكميته. "
                       "أضف الموارد التي يستهلكها أو حدّد له سقفاً.",
        }
    if status != "Optimal":
        return {"status": status, "message": "تعذر إيجاد حل. راجع الأرقام المدخلة."}

    # استهلاك الموارد
    usage = []
    for r, avail in resources.items():
        used = sum(p["use"].get(r, 0.0) * qty[i] for i, p in enumerate(products))
        slack = avail - used
        binding = slack <= 1e-6 * max(1.0, abs(avail))
        # أثر زيادة وحدة واحدة من المورد (إعادة حل حقيقية، لا تقدير)
        bumped = dict(resources)
        bumped[r] = avail + 1.0
        _, _, obj2 = _product_mix_lp(products, bumped, profits, pulp.LpMaximize)
        gain = max(0.0, _clean((obj2 or obj) - obj))
        usage.append(
            {
                "resource": r,
                "available": avail,
                "used": _clean(used),
                "slack": _clean(max(0.0, slack)),
                "binding": bool(binding),
                "gain_per_unit": gain,
            }
        )

    # هل يوجد أكثر من حل أمثل؟ نبحث عن أصغر وأكبر كمية لكل منتج مع بقاء الربح الأقصى
    floor = obj - 1e-7 * max(1.0, abs(obj))
    ranges = {}
    alternative = False
    for i, p in enumerate(products):
        unit = [1.0 if j == i else 0.0 for j in range(len(products))]
        _, lo_sol, _ = _product_mix_lp(products, resources, unit, pulp.LpMinimize, floor)
        _, hi_sol, _ = _product_mix_lp(products, resources, unit, pulp.LpMaximize, floor)
        if lo_sol is None or hi_sol is None:
            continue
        lo, hi = lo_sol[i], hi_sol[i]
        ranges[p["name"]] = (lo, hi)
        if hi - lo > max(1e-2, 1e-4 * abs(hi)):
            alternative = True

    return {
        "status": "Optimal",
        "plan": {p["name"]: qty[i] for i, p in enumerate(products)},
        "profit": obj,
        "usage": usage,
        "alternative_optima": alternative,
        "ranges": ranges,
    }


# ----------------------------------------------------------------------
# 2أ) التسعير
# ----------------------------------------------------------------------
def demand_by_elasticity(base_price, base_demand, elasticity, new_price):
    """طلب بمرونة ثابتة: الطلب الجديد = الطلب الحالي × (السعر الجديد ÷ الحالي)^المرونة."""
    return base_demand * (new_price / base_price) ** elasticity


def price_scenarios(unit_cost, scenarios):
    """
    scenarios: قائمة {label, price, demand}
    يعيد الصفوف مع هامش الوحدة وإجمالي المساهمة، ويحدد الأفضل.
    """
    rows = []
    for s in scenarios:
        margin = s["price"] - unit_cost
        rows.append(
            {
                "label": s["label"],
                "price": s["price"],
                "demand": s["demand"],
                "unit_margin": margin,
                "contribution": margin * s["demand"],
            }
        )
    best = max(range(len(rows)), key=lambda i: rows[i]["contribution"]) if rows else None
    return {"rows": rows, "best_index": best}


def price_grid(base_price, base_demand, unit_cost, elasticity, span=0.30, step=0.05):
    """يولد سيناريوهات من -span إلى +span بخطوة step حول السعر الحالي بمرونة ثابتة."""
    n = int(round(span / step))
    scenarios = []
    for k in range(-n, n + 1):
        pct = k * step
        price = base_price * (1 + pct)
        scenarios.append(
            {
                "label": f"{pct * 100:+.0f}%",
                "price": price,
                "demand": demand_by_elasticity(base_price, base_demand, elasticity, price),
            }
        )
    return price_scenarios(unit_cost, scenarios)


# ----------------------------------------------------------------------
# 2ب) توزيع ميزانية التسويق (LP)
# ----------------------------------------------------------------------
def allocate_marketing(channels, budget, margin_per_customer):
    """
    channels: قائمة {name, cac, min, max}  (cac = تكلفة اكتساب العميل الواحد)
    الهدف: تعظيم (العملاء × هامش العميل − الإنفاق) بشرط ألا يتجاوز الإنفاق الميزانية.
    افتراض مهم: العائد خطي (لا يتناقص مع زيادة الإنفاق على القناة).
    """
    if not channels:
        return {"status": "Invalid", "message": "أضف قناة واحدة على الأقل."}
    prob = pulp.LpProblem("marketing", pulp.LpMaximize)
    s = []
    for i, c in enumerate(channels):
        s.append(
            pulp.LpVariable(f"s{i}", c.get("min") or 0.0, c.get("max"))
        )
    prob += pulp.lpSum((margin_per_customer / c["cac"] - 1.0) * s[i] for i, c in enumerate(channels))
    prob += pulp.lpSum(s) <= budget
    prob.solve(_cbc())
    status = pulp.LpStatus[prob.status]
    if status == "Infeasible":
        return {
            "status": status,
            "message": "مجموع الحدود الدنيا للقنوات أكبر من الميزانية. خفّض الحدود الدنيا أو زد الميزانية.",
        }
    if status != "Optimal":
        return {"status": status, "message": "تعذر إيجاد حل. راجع الأرقام المدخلة."}

    rows = []
    total_spend = total_customers = 0.0
    for i, c in enumerate(channels):
        spend = _clean(s[i].value())
        customers = spend / c["cac"]
        gross = customers * margin_per_customer
        rows.append(
            {
                "name": c["name"],
                "spend": spend,
                "customers": customers,
                "gross": gross,
                "net": gross - spend,
                "roi": (gross / spend) if spend > 1e-9 else None,
            }
        )
        total_spend += spend
        total_customers += customers
    net = sum(r["net"] for r in rows)
    return {
        "status": "Optimal",
        "rows": rows,
        "total_spend": total_spend,
        "unspent": max(0.0, budget - total_spend),
        "total_customers": total_customers,
        "net_profit": net,
    }


# ----------------------------------------------------------------------
# 3) القرار الاستثماري تحت عدم التأكد (برمجة ثنائية + EMV + EVPI)
# ----------------------------------------------------------------------
def _best_subset(values, costs, budget):
    """اختيار 0/1 لتعظيم مجموع القيم ضمن الميزانية. يعيد (القيمة، قائمة الاختيارات)."""
    prob = pulp.LpProblem("invest", pulp.LpMaximize)
    y = [pulp.LpVariable(f"y{i}", 0, 1, cat="Integer") for i in range(len(values))]
    prob += pulp.lpSum(values[i] * y[i] for i in range(len(values)))
    prob += pulp.lpSum(costs[i] * y[i] for i in range(len(values))) <= budget
    prob.solve(_cbc())
    chosen = [int(round(v.value() or 0)) for v in y]
    return sum(values[i] * chosen[i] for i in range(len(values))), chosen


def evaluate_investments(options, scenario_names, probs, budget):
    """
    options: قائمة {name, cost, payoffs:[عائد كل حالة سوقية]}   (العائد قبل خصم التكلفة، لسنة واحدة)
    probs  : احتمالات الحالات (يجب أن يكون مجموعها 1)
    """
    if not options:
        return {"status": "Invalid", "message": "أضف خياراً استثمارياً واحداً على الأقل."}
    if abs(sum(probs) - 1.0) > 1e-6:
        return {
            "status": "Invalid",
            "message": f"مجموع الاحتمالات يجب أن يساوي 100% (الحالي {sum(probs) * 100:.1f}%).",
        }
    k = len(probs)
    for o in options:
        if len(o["payoffs"]) != k:
            return {"status": "Invalid", "message": f"الخيار {o['name']} ينقصه عائد في إحدى الحالات."}

    costs = [o["cost"] for o in options]
    net = [[o["payoffs"][s] - o["cost"] for s in range(k)] for o in options]  # صافي كل خيار في كل حالة
    emv = [sum(probs[s] * net[i][s] for s in range(k)) for i in range(len(options))]

    _, chosen = _best_subset(emv, costs, budget)
    idx = [i for i, c in enumerate(chosen) if c]

    per_option = []
    for i, o in enumerate(options):
        per_option.append(
            {
                "name": o["name"],
                "cost": o["cost"],
                "emv": emv[i],
                "roi": (emv[i] / o["cost"]) if o["cost"] > 0 else None,
                "worst": min(net[i]),
                "best": max(net[i]),
                "chosen": bool(chosen[i]),
            }
        )

    scen_totals = [sum(net[i][s] for i in idx) for s in range(k)]
    total_emv = sum(probs[s] * scen_totals[s] for s in range(k))
    prob_loss = sum(probs[s] for s in range(k) if scen_totals[s] < 0)

    # قيمة المعلومة الكاملة: لو عرفنا الحالة مسبقاً، نختار أفضل حزمة لكل حالة
    perfect = []
    for s in range(k):
        v, _ = _best_subset([net[i][s] for i in range(len(options))], costs, budget)
        perfect.append(max(0.0, v))  # الخيار الدائم: عدم الاستثمار (صفر)
    expected_perfect = sum(probs[s] * perfect[s] for s in range(k))
    evpi = max(0.0, expected_perfect - max(total_emv, 0.0))

    return {
        "status": "Optimal",
        "chosen": [options[i]["name"] for i in idx],
        "total_cost": sum(costs[i] for i in idx),
        "total_emv": total_emv,
        "scenario_names": scenario_names,
        "scenario_totals": scen_totals,
        "worst": min(scen_totals) if scen_totals else 0.0,
        "best": max(scen_totals) if scen_totals else 0.0,
        "prob_loss": prob_loss,
        "per_option": per_option,
        "evpi": evpi,
        "invest_nothing_better": len(idx) == 0,
    }
