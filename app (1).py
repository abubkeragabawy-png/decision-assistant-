"""
مساعد القرار الذكي: نموذج أولي بحثي.
الواجهة (Streamlit) فقط. كل الحسابات في engine.py.
التشغيل محلياً:  streamlit run app.py
"""
import pandas as pd
import streamlit as st

import engine as E

st.set_page_config(page_title="مساعد القرار", page_icon="📊", layout="wide")

st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {direction: rtl; text-align: right;}
    [data-testid="stDataFrame"], [data-testid="stDataEditor"] {direction: ltr;}
    h1, h2, h3, p, label, li {text-align: right;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------
# أدوات مساعدة
# ----------------------------------------------------------------------
def fmt(x, d=0):
    return f"{x:,.{d}f}"


def num(v, default=0.0):
    """يحول خانة الجدول إلى رقم، والخانة الفارغة إلى القيمة الافتراضية."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def text(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    return str(v).strip()


# ----------------------------------------------------------------------
# الشريط الجانبي
# ----------------------------------------------------------------------
with st.sidebar:
    st.header("عن هذا النموذج")
    st.write(
        "نموذج أولي بحثي لاختبار فكرة: مساعد يحوّل أرقامك إلى قرار مدروس "
        "بالاعتماد على بحوث العمليات."
    )
    st.write(
        "الأرقام الظاهرة في الجداول **أمثلة افتراضية** فقط. غيّرها إلى أرقام مشروعك."
    )
    st.info(
        "الحسابات يقوم بها محرك رياضي يمكن التحقق منه. "
        "الشرح المكتوب هنا مبني على قواعد ثابتة، وفي النسخة القادمة يتولاه الذكاء الاصطناعي "
        "دون أن يلمس الأرقام."
    )
    st.caption("النتائج أداة مساعدة للقرار وليست بديلاً عن حكمك الشخصي.")

st.title("📊 مساعد القرار")
st.caption("أدخل أرقام مشروعك في الجداول، ثم اضغط زر الحساب في كل شاشة.")

tab1, tab2, tab3 = st.tabs(
    ["1️⃣ ماذا أنتج؟ (الموارد والمنتجات)", "2️⃣ بكم أبيع وأين أعلن؟", "3️⃣ أين أستثمر؟"]
)

# ======================================================================
# الشاشة 1: مزيج المنتجات
# ======================================================================
with tab1:
    st.subheader("ماذا أنتج هذا الشهر لأحقق أعلى ربح؟")
    st.write("حدّد مواردك (ما تملكه من وقت ومال)، ثم منتجاتك وما يستهلكه كل منتج.")

    st.markdown("**أولاً: مواردك المتاحة**")
    defaults_res = [("ساعات العمل", 400.0), ("ميزانية المواد الخام (ريال)", 6000.0), ("", 0.0)]
    res_cols = st.columns(3)
    res_names, res_avail = [], []
    for i, col in enumerate(res_cols):
        with col:
            n = st.text_input(f"المورد {i + 1}" + (" (اختياري)" if i == 2 else ""), value=defaults_res[i][0], key=f"rn{i}")
            a = st.number_input("المتاح منه", min_value=0.0, value=defaults_res[i][1], step=10.0, key=f"ra{i}")
            res_names.append(n.strip())
            res_avail.append(a)

    active = [i for i, n in enumerate(res_names) if n]
    rkeys = ["r1", "r2", "r3"]

    st.markdown("**ثانياً: منتجاتك** (يمكنك إضافة صفوف بالضغط على الصف الأخير)")
    default_df = pd.DataFrame(
        {
            "المنتج": ["قهوة مختصة", "مخبوزات", "حلويات"],
            "ربح الوحدة (ريال)": [18.0, 6.0, 12.0],
            "r1": [0.5, 0.2, 0.4],
            "r2": [25.0, 4.0, 9.0],
            "r3": [0.0, 0.0, 0.0],
            "الحد الأدنى": [100.0, 300.0, 0.0],
            "الحد الأقصى": [None, None, 400.0],
        }
    )
    col_config = {
        "المنتج": st.column_config.TextColumn("المنتج"),
        "ربح الوحدة (ريال)": st.column_config.NumberColumn("ربح الوحدة (ريال)"),
        "الحد الأدنى": st.column_config.NumberColumn("الحد الأدنى (التزام)", min_value=0.0, help="أقل كمية يجب إنتاجها"),
        "الحد الأقصى": st.column_config.NumberColumn("الحد الأقصى (اختياري)", min_value=0.0, help="اتركه فارغاً إن لم يكن هناك سقف"),
    }
    for i in range(3):
        label = f"{res_names[i]} لكل وحدة" if res_names[i] else f"المورد {i + 1}"
        col_config[rkeys[i]] = st.column_config.NumberColumn(label, min_value=0.0)
    order = ["المنتج", "ربح الوحدة (ريال)"] + [rkeys[i] for i in active] + ["الحد الأدنى", "الحد الأقصى"]
    edited = st.data_editor(
        default_df,
        column_config=col_config,
        column_order=order,
        num_rows="dynamic",
        width="stretch",
        key="pm_editor",
    )

    if st.button("🚀 احسب الخطة المثلى", type="primary", width="stretch", key="btn_pm"):
        errors = []
        if len(set(res_names[i] for i in active)) != len(active):
            errors.append("أسماء الموارد يجب ألا تتكرر.")
        if not active:
            errors.append("أدخل مورداً واحداً على الأقل.")
        resources = {res_names[i]: res_avail[i] for i in active}
        products = []
        for _, row in edited.iterrows():
            name = text(row.get("المنتج"))
            if not name:
                continue
            use = {res_names[i]: num(row.get(rkeys[i])) for i in active}
            mx = num(row.get("الحد الأقصى"), 0.0)
            mn = num(row.get("الحد الأدنى"))
            if any(v < 0 for v in use.values()) or mn < 0 or mx < 0:
                errors.append(f"«{name}»: لا تُدخل أرقاماً سالبة في الاستهلاك أو الحدود.")
            if mx and mx < mn:
                errors.append(f"«{name}»: الحد الأقصى أقل من الحد الأدنى.")
            products.append(
                {"name": name, "profit": num(row.get("ربح الوحدة (ريال)")), "min": mn, "max": (mx or None), "use": use}
            )
        if errors:
            for e in errors:
                st.error(e)
            st.session_state.pop("pm", None)
        else:
            st.session_state["pm"] = (E.solve_product_mix(products, resources), products)

    if "pm" in st.session_state:
        out, products = st.session_state["pm"]
        st.divider()
        if out["status"] != "Optimal":
            st.error(out.get("message", "تعذر الحساب."))
        else:
            st.markdown("### 🏆 الخطة المثلى")
            st.metric("أقصى ربح متوقع (ريال)", fmt(out["profit"]))
            st.dataframe(
                pd.DataFrame(
                    {"المنتج": list(out["plan"].keys()), "الكمية المقترحة (وحدة)": [round(q, 1) for q in out["plan"].values()]}
                ),
                hide_index=True,
                width="stretch",
            )

            st.markdown("### 📦 الموارد: ماذا استهلكت وما الذي يوقفك؟")
            usage_df = pd.DataFrame(
                [
                    {
                        "المورد": u["resource"],
                        "المتاح": round(u["available"], 1),
                        "المستهلك": round(u["used"], 1),
                        "المتبقي": round(u["slack"], 1),
                        "الحالة": "مستنفد (يحدّ ربحك)" if u["binding"] else "فيه فائض",
                        "ربح إضافي لكل وحدة تزيدها": round(u["gain_per_unit"], 2),
                    }
                    for u in out["usage"]
                ]
            )
            st.dataframe(usage_df, hide_index=True, width="stretch")

            # الشرح المبسط (قواعد ثابتة؛ سيحل محلها الذكاء الاصطناعي لاحقاً)
            st.markdown("### 💡 ملخص بلغة بسيطة")
            lines = []
            plan_txt = "، ".join(f"{fmt(q, 1)} وحدة من {n}" for n, q in out["plan"].items())
            lines.append(f"الخطة المقترحة: {plan_txt}. أقصى ربح متوقع نحو {fmt(out['profit'])} ريال.")
            binding = [u for u in out["usage"] if u["binding"] and u["gain_per_unit"] > 1e-6]
            if binding:
                for u in binding:
                    lines.append(
                        f"«{u['resource']}» مستنفد بالكامل، وكل وحدة إضافية منه تزيد ربحك بنحو {fmt(u['gain_per_unit'], 2)} ريال."
                    )
                key = max(binding, key=lambda u: u["gain_per_unit"])["resource"]
                ratios = [(p["name"], p["profit"] / p["use"][key]) for p in products if p["use"].get(key, 0) > 0]
                if ratios:
                    ratios.sort(key=lambda t: -t[1])
                    top = ratios[0]
                    lines.append(
                        f"أعلى عائد لكل وحدة من «{key}» هو لـ{top[0]} ({fmt(top[1], 2)} ريال)، لذلك يميل الحل إليه ضمن حدودك."
                    )
                at_min = [
                    p["name"] for p in products
                    if p["min"] and out["plan"][p["name"]] <= p["min"] + 1e-6
                ]
                if at_min:
                    lines.append("هذه المنتجات تُنتج عند حدها الأدنى فقط (التزامك): " + "، ".join(at_min) + ".")
            else:
                lines.append("زيادة أي مورد لن ترفع ربحك الآن، فالذي يوقفه هو الحدود القصوى التي وضعتها للمنتجات.")
            for ln in lines:
                st.write("• " + ln)
            if out["alternative_optima"]:
                rg = "، ".join(f"{n}: من {fmt(lo, 1)} إلى {fmt(hi, 1)}" for n, (lo, hi) in out["ranges"].items() if hi - lo > 1e-4)
                st.warning(
                    "تنبيه: يوجد أكثر من خطة تعطي الربح نفسه تماماً (النسب بين الربح والموارد متساوية). "
                    f"الكميات تتراوح هكذا دون أن يتغير الربح: {rg}. اختر الأنسب لك عملياً."
                )

    with st.expander("كيف تُحسب هذه النتيجة؟"):
        st.write(
            "نموذج **برمجة خطية**: نختار كمية كل منتج لتعظيم مجموع (كمية × ربح الوحدة) بشرط ألا يتجاوز "
            "استهلاك كل مورد المتاح منه، وأن تبقى الكمية بين الحد الأدنى والأقصى. "
            "«الربح الإضافي لكل وحدة» يُحسب بإعادة الحل بعد زيادة المورد وحدة واحدة (تحليل الحساسية)."
        )

# ======================================================================
# الشاشة 2: التسعير والتسويق
# ======================================================================
with tab2:
    st.subheader("بكم أبيع؟")
    c1, c2, c3 = st.columns(3)
    with c1:
        unit_cost = st.number_input("تكلفة الوحدة عليك (ريال)", min_value=0.0, value=30.0, step=1.0, key="uc")
    with c2:
        cur_price = st.number_input("سعرك الحالي (ريال)", min_value=0.01, value=50.0, step=1.0, key="cp")
    with c3:
        cur_demand = st.number_input("مبيعاتك الحالية (وحدة/شهر)", min_value=0.0, value=1000.0, step=10.0, key="cd")

    mode = st.radio(
        "كيف تقدّر تأثير تغيير السعر على المبيعات؟",
        ["أقدّر المبيعات عند كل سعر بنفسي", "أقدّر حساسية الزبائن للسعر (مرونة الطلب)"],
        key="pr_mode",
    )

    scenarios = None
    if mode.startswith("أقدّر المبيعات"):
        st.write("أضف أسعاراً بديلة وقدّر مبيعاتك عند كل منها:")
        alt_df = pd.DataFrame({"السعر (ريال)": [45.0, 55.0, 60.0], "المبيعات المتوقعة (وحدة/شهر)": [1250.0, 820.0, 620.0]})
        alt = st.data_editor(alt_df, num_rows="dynamic", width="stretch", key="pr_alt")
    else:
        elasticity = st.slider(
            "المرونة (سالبة)", min_value=-5.0, max_value=-0.2, value=-1.5, step=0.1, key="pr_el",
            help="إذا رفعت السعر 10% فنقصت مبيعاتك 15% فالمرونة نحو -1.5. كلما زاد الرقم سلباً كان زبائنك أكثر حساسية للسعر.",
        )

    if st.button("🚀 قارن الأسعار", type="primary", width="stretch", key="btn_pr"):
        if mode.startswith("أقدّر المبيعات"):
            scen = [{"label": "الحالي", "price": cur_price, "demand": cur_demand}]
            for _, row in alt.iterrows():
                p, d = num(row.get("السعر (ريال)"), 0.0), num(row.get("المبيعات المتوقعة (وحدة/شهر)"), -1.0)
                if p > 0 and d >= 0:
                    scen.append({"label": f"{p:g}", "price": p, "demand": d})
            res = E.price_scenarios(unit_cost, scen)
        else:
            res = E.price_grid(cur_price, cur_demand, unit_cost, elasticity)
        cur_contrib = (cur_price - unit_cost) * cur_demand
        st.session_state["pr"] = (res, cur_contrib)

    if "pr" in st.session_state:
        res, cur_contrib = st.session_state["pr"]
        rows = res["rows"]
        best = rows[res["best_index"]]
        st.divider()
        df = pd.DataFrame(
            {
                "السعر": [round(r["price"], 2) for r in rows],
                "المبيعات المتوقعة": [round(r["demand"], 0) for r in rows],
                "ربح الوحدة": [round(r["unit_margin"], 2) for r in rows],
                "إجمالي الربح الشهري": [round(r["contribution"], 0) for r in rows],
            }
        )
        st.dataframe(df, hide_index=True, width="stretch")
        st.bar_chart(df.set_index("السعر")["إجمالي الربح الشهري"])
        gain = best["contribution"] - cur_contrib
        st.markdown("### 💡 ملخص بلغة بسيطة")
        if gain > 1e-6:
            st.write(
                f"• أفضل سعر بين ما جرّبته: **{fmt(best['price'], 2)} ريال**، ويعطي ربحاً شهرياً نحو "
                f"{fmt(best['contribution'])} ريال مقابل {fmt(cur_contrib)} حالياً (فرق {fmt(gain)} ريال)."
            )
        else:
            st.write(f"• سعرك الحالي ({fmt(cur_price, 2)} ريال) هو الأفضل بين ما جرّبته.")
        st.write("• هذه نتيجة تعتمد على تقديرك للمبيعات عند كل سعر، فاعتبرها فرضية تُجرَّب (مثلاً على أسبوع) قبل التعميم.")

    st.divider()
    st.subheader("أين أعلن؟")
    m1, m2 = st.columns(2)
    with m1:
        budget_mk = st.number_input("ميزانية التسويق الشهرية (ريال)", min_value=0.0, value=10000.0, step=500.0, key="mkb")
    with m2:
        margin_c = st.number_input("ربحك من العميل الواحد قبل الإعلان (ريال)", min_value=0.0, value=120.0, step=5.0, key="mkm")
    ch_df = pd.DataFrame(
        {
            "القناة": ["إعلانات التواصل", "المؤثرون", "إعلانات البحث"],
            "تكلفة اكتساب العميل (ريال)": [40.0, 70.0, 55.0],
            "أقل إنفاق": [500.0, 0.0, 0.0],
            "أعلى إنفاق": [6000.0, 4000.0, 5000.0],
        }
    )
    ch_edit = st.data_editor(ch_df, num_rows="dynamic", width="stretch", key="mk_editor")

    if st.button("🚀 وزّع الميزانية", type="primary", width="stretch", key="btn_mk"):
        chans, errs = [], []
        for _, row in ch_edit.iterrows():
            nm = text(row.get("القناة"))
            if not nm:
                continue
            cac = num(row.get("تكلفة اكتساب العميل (ريال)"))
            if cac <= 0:
                errs.append(f"«{nm}»: تكلفة اكتساب العميل يجب أن تكون أكبر من صفر.")
                continue
            mx = num(row.get("أعلى إنفاق"), 0.0)
            chans.append({"name": nm, "cac": cac, "min": num(row.get("أقل إنفاق")), "max": (mx or None)})
        for e in errs:
            st.error(e)
        if not errs:
            st.session_state["mk"] = E.allocate_marketing(chans, budget_mk, margin_c)

    if "mk" in st.session_state:
        mk = st.session_state["mk"]
        if mk["status"] != "Optimal":
            st.error(mk.get("message", "تعذر الحساب."))
        else:
            st.dataframe(
                pd.DataFrame(
                    {
                        "القناة": [r["name"] for r in mk["rows"]],
                        "الإنفاق المقترح": [round(r["spend"]) for r in mk["rows"]],
                        "عملاء متوقعون": [round(r["customers"], 1) for r in mk["rows"]],
                        "العائد على كل ريال": [round(r["roi"], 2) if r["roi"] else None for r in mk["rows"]],
                    }
                ),
                hide_index=True,
                width="stretch",
            )
            st.write(
                f"• إجمالي الإنفاق {fmt(mk['total_spend'])} ريال، وعملاء متوقعون نحو {fmt(mk['total_customers'], 0)}، "
                f"وصافي الربح بعد الإعلان نحو {fmt(mk['net_profit'])} ريال."
            )
            if mk["unspent"] > 1:
                st.write(
                    f"• لم يُنفَق {fmt(mk['unspent'])} ريال من الميزانية، لأن القنوات الباقية لا تعطي عائداً يغطي تكلفتها أو بلغت سقفها."
                )
            st.warning(
                "افتراض مهم: الحساب يعتبر أن كل ريال إضافي في القناة يجلب العدد نفسه من العملاء. "
                "في الواقع يتناقص العائد مع زيادة الإنفاق، فاعتمد الأرقام كاتجاه وجرّبها بمبالغ صغيرة أولاً."
            )

    with st.expander("كيف تُحسب هذه النتائج؟"):
        st.write(
            "**التسعير:** إجمالي الربح = (السعر − التكلفة) × المبيعات المتوقعة، ونقارن بين الأسعار. "
            "في خيار المرونة: المبيعات الجديدة = المبيعات الحالية × (السعر الجديد ÷ الحالي) أُسّ المرونة. "
            "**التسويق:** برمجة خطية تعظّم (عملاء × ربح العميل − الإنفاق) بشرط ألا يتجاوز الإنفاق الميزانية وأن يقع كل إنفاق بين حدّيه."
        )

# ======================================================================
# الشاشة 3: الاستثمار
# ======================================================================
with tab3:
    st.subheader("أين أستثمر ميزانية التوسع؟")
    st.write("أدخل خياراتك، وحالات السوق المحتملة في السنة الأولى مع احتمال كل حالة.")

    budget_inv = st.number_input("ميزانية التوسع (ريال)", min_value=0.0, value=300000.0, step=10000.0, key="ib")

    st.markdown("**حالات السوق المحتملة**")
    sc_defaults = [("طلب مرتفع", 50.0), ("طلب متوسط", 30.0), ("طلب منخفض", 20.0)]
    sc_cols = st.columns(3)
    sc_names, sc_probs = [], []
    for i, col in enumerate(sc_cols):
        with col:
            n = st.text_input(f"الحالة {i + 1}", value=sc_defaults[i][0], key=f"sn{i}")
            p = st.number_input("احتمالها %", min_value=0.0, max_value=100.0, value=sc_defaults[i][1], step=5.0, key=f"sp{i}")
            sc_names.append(n.strip() or f"الحالة {i + 1}")
            sc_probs.append(p / 100.0)

    st.markdown("**خياراتك الاستثمارية** (العائد = إجمالي ما سيدخل في السنة الأولى، قبل خصم التكلفة)")
    inv_df = pd.DataFrame(
        {
            "الخيار": ["فتح فرع ثانٍ", "خط إنتاج وتوزيع إلكتروني", "إطلاق منتج جديد"],
            "التكلفة (ريال)": [200000.0, 120000.0, 90000.0],
            "s1": [420000.0, 260000.0, 190000.0],
            "s2": [260000.0, 170000.0, 120000.0],
            "s3": [90000.0, 80000.0, 40000.0],
        }
    )
    inv_cfg = {"الخيار": st.column_config.TextColumn("الخيار"), "التكلفة (ريال)": st.column_config.NumberColumn("التكلفة (ريال)", min_value=0.0)}
    for i, k in enumerate(["s1", "s2", "s3"]):
        inv_cfg[k] = st.column_config.NumberColumn(f"العائد إن حدث: {sc_names[i]}", min_value=0.0)
    inv_edit = st.data_editor(inv_df, column_config=inv_cfg, num_rows="dynamic", width="stretch", key="inv_editor")

    if st.button("🚀 اختر أفضل حزمة", type="primary", width="stretch", key="btn_inv"):
        opts = []
        for _, row in inv_edit.iterrows():
            nm = text(row.get("الخيار"))
            if not nm:
                continue
            opts.append(
                {
                    "name": nm,
                    "cost": num(row.get("التكلفة (ريال)")),
                    "payoffs": [num(row.get("s1")), num(row.get("s2")), num(row.get("s3"))],
                }
            )
        st.session_state["inv"] = E.evaluate_investments(opts, sc_names, sc_probs, budget_inv)

    if "inv" in st.session_state:
        inv = st.session_state["inv"]
        st.divider()
        if inv["status"] != "Optimal":
            st.error(inv.get("message", "تعذر الحساب."))
        else:
            if inv["invest_nothing_better"]:
                st.warning("لا يوجد خيار تتوقع أن يعوّض تكلفته. الأفضل بحسب أرقامك ألا تستثمر الآن، أو أن تراجع تقديرات العوائد.")
            else:
                st.markdown("### 🏆 الحزمة المقترحة")
                st.write("، ".join(inv["chosen"]))
                k1, k2, k3, k4 = st.columns(4)
                k1.metric("إجمالي التكلفة", fmt(inv["total_cost"]))
                k2.metric("الربح المتوقع (متوسط مرجّح)", fmt(inv["total_emv"]))
                k3.metric("أسوأ حالة", fmt(inv["worst"]))
                k4.metric("احتمال الخسارة", f"{inv['prob_loss'] * 100:.0f}%")

            st.markdown("### مقارنة الخيارات")
            st.dataframe(
                pd.DataFrame(
                    {
                        "الخيار": [o["name"] for o in inv["per_option"]],
                        "التكلفة": [round(o["cost"]) for o in inv["per_option"]],
                        "الربح المتوقع": [round(o["emv"]) for o in inv["per_option"]],
                        "عائد على كل ريال": [round(o["roi"], 2) if o["roi"] is not None else None for o in inv["per_option"]],
                        "أسوأ حالة": [round(o["worst"]) for o in inv["per_option"]],
                        "أفضل حالة": [round(o["best"]) for o in inv["per_option"]],
                        "ضمن الحزمة": ["نعم" if o["chosen"] else "لا" for o in inv["per_option"]],
                    }
                ),
                hide_index=True,
                width="stretch",
            )

            st.markdown("### 💡 هل أجري دراسة سوق قبل الالتزام؟")
            if inv["evpi"] > 1:
                st.write(
                    f"• لو عرفت حالة السوق مسبقاً بدقة كاملة لارتفع ربحك المتوقع بنحو **{fmt(inv['evpi'])} ريال**. "
                    "هذا أقصى مبلغ يستحق أن تدفعه لدراسة سوق مثالية. الدراسات الحقيقية أقل دقة، فقيمتها أقل. "
                    "إن كانت تكلفة الدراسة أكبر من هذا الرقم فلا تستحق."
                )
            else:
                st.write("• معرفة حالة السوق مسبقاً لن تغيّر قرارك، فلا حاجة لدراسة إضافية بحسب أرقامك.")
            st.caption("حساب مبسّط: سنة واحدة، بلا خصم للقيمة الزمنية للمال، والاحتمالات من تقديرك.")

    with st.expander("كيف تُحسب هذه النتيجة؟"):
        st.write(
            "**برمجة ثنائية (0 أو 1):** لكل خيار نقرر الدخول أو لا، لتعظيم مجموع الربح المتوقع بشرط ألا تتجاوز التكلفة الميزانية. "
            "**الربح المتوقع (EMV)** = مجموع (احتمال كل حالة × صافي الربح في تلك الحالة). "
            "**قيمة المعلومة الكاملة** = الفرق بين متوسط أفضل قرار لكل حالة لو عُرفت مسبقاً، وأفضل قرار واحد الآن."
        )
