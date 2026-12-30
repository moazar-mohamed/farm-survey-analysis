"""Chicken keeping and dietary diversity in Tanzanian farm households (RHoMIS survey).

Runs from the raw files to every table and chart:  python analysis.py
The plan it follows was written before the results were seen: docs/analysis-plan.md
"""
import argparse
import itertools
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent
FOOD_GROUPS = ["grainsrootstubers", "legumes", "nuts_seeds", "veg_leafy", "vita_veg_fruit",
               "vegetables", "fruits", "meat", "eggs", "milk_dairy"]
PERIODS = ["good_season", "bad_season", "last_month"]
PROJECTS = {"tz_cfm_2015": "CFM 2015", "tz_srl_2016": "SRL 2016", "tz_glv_2017": "GLV 2017",
            "tz_cra_2018": "CRA 2018", "tz_srl_2019": "SRL 2019", "tz_crp_2021": "CRP 2021"}
CONTROLS = "hh_size + log_land + C(education) + C(hh_type) + log_other_tlu"
CHICKEN_TLU = 0.01  # standard tropical livestock units per chicken

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e1e0d9"
BLUE, ORANGE, SURFACE = "#257de0", "#f47230", "#ffffff"


# ---------------------------------------------------------------- 1. load
def load(indicator_path, survey_path):
    """Tanzania rows of both files, joined on the household id."""
    ind = pd.read_csv(indicator_path, sep="\t", low_memory=False)
    ind = ind[ind["iso_country_code"] == "TZ"].copy()

    want = {"id_unique", "iso_country_code", "gps_lat_rounded",
            "gps_lon_rounded", "foodshortagetime", "livestock_owners"}
    want |= {f"{g}_{p}" for g in FOOD_GROUPS for p in PERIODS}
    keep = lambda c: c in want or c.startswith("livestock_heads_")
    parts = [c[c["iso_country_code"] == "TZ"] for c in
             pd.read_csv(survey_path, usecols=keep, dtype=str, chunksize=5000)]
    sur = pd.concat(parts).drop(columns="iso_country_code")
    for c in sur.filter(like="livestock_heads_"):
        sur[c] = pd.to_numeric(sur[c], errors="coerce")
    assert ind["id_unique"].is_unique and sur["id_unique"].is_unique
    df = ind.merge(sur, on="id_unique", how="left", validate="1:1", indicator=True)
    assert (df["_merge"] == "both").all(), "some households are missing from the full survey file"
    return df.drop(columns="_merge")


# ---------------------------------------------------------------- 2. clean
def clean(df):
    log = []

    def note(step, n, why):
        log.append({"step": step, "households": int(n), "reason": why})

    note("Tanzania households in the raw file", len(df), "iso_country_code == TZ")
    df["project"] = df["id_form"].map(PROJECTS)

    # --- household size
    bad = df["hh_size_members"] == 0
    df["hh_size"] = df["hh_size_members"].mask(bad)
    note("Household size 0 set to missing", bad.sum(), "A household cannot have no members")

    # --- land and other livestock: transformed, never deleted
    df["log_land"] = np.log1p(df["land_cultivated_ha"])
    note("Cultivated land missing", df["land_cultivated_ha"].isna().sum(), "Left missing")
    note("Cultivated land of 100 ha or more", (df["land_cultivated_ha"] >= 100).sum(),
         "Kept; land enters as log(1 + ha) and a robustness check removes them")
    note("Income above 1 billion TZS", (df["total_income_lcu_per_year"] > 1e9).sum(),
         "Not plausible; income is not used in any model")

    # --- education and household type: small categories grouped, blanks kept as a category
    df["education"] = df["head_education_level"].map({
        "illiterate": "none", "no_school": "none", "primary": "primary", "secondary": "secondary+",
        "postsecondary": "secondary+", "literate": "other", "adult_education": "other",
        "islamic_school": "other"}).fillna("not recorded")
    note("Head's education not recorded", (df["education"] == "not recorded").sum(),
         "Kept as its own category")
    df["hh_type"] = df["household_type"].map({
        "couple": "couple", "together": "couple", "couple_man_works_away": "couple",
        "couple_woman_works_away": "couple", "woman_single": "single woman",
        "man_single": "single man"}).fillna("other")
    note("Household type grouped as other", (df["hh_type"] == "other").sum(),
         "Rare types, blanks and 'single' with no sex recorded")

    # --- diet outcome: good season where asked, otherwise last month
    asked = df["hdds_good_season"].notna()
    df["hdds"] = df["hdds_good_season"].fillna(df["hdds_last_month"])
    df["hdds_lean"] = df["hdds_bad_season"].fillna(df["hdds_last_month"])
    same = asked & df["hdds_last_month"].notna()
    df["question"] = np.select([same, asked, df["hdds"].notna()],
                               ["one answer for all periods", "good and bad season", "last month only"],
                               default="no diet data")
    df["stratum"] = df["id_form"] + " | " + df["question"]
    note("HDDS from the good-season question", asked.sum(), "Main outcome where it was asked")
    note("HDDS from the last-month question", ((~asked) & df["hdds"].notna()).sum(),
         "Used only where the season question was not asked")
    note("No HDDS from any question", df["hdds"].isna().sum(), "Cannot be analysed")

    # --- eggs and meat, to test whether they alone drive a difference
    period = np.where(asked, "good_season", "last_month")
    for g in FOOD_GROUPS:
        raw = pd.Series(np.where(period == "good_season", df[f"{g}_good_season"],
                                 df[f"{g}_last_month"]), index=df.index)
        # CFM 2015 used "fewperweek" where the others used "weekly", and did not ask about every group
        weekly = raw.isin(["daily", "weekly", "fewperweek"])
        df[f"eats_{g}"] = weekly.astype(float).where(df["hdds"].notna() & raw.notna())
    rebuilt = df[[f"eats_{g}" for g in FOOD_GROUPS]].sum(axis=1)
    ok = df["hdds"].notna()
    note("HDDS rebuilt from food groups equals the published score", (rebuilt[ok] == df["hdds"][ok]).sum(),
         f"Out of {ok.sum()} households with a score")
    assert (rebuilt[ok] == df["hdds"][ok]).all(), "food groups do not add up to the published score"
    df["hdds_no_eggs"] = df["hdds"] - df["eats_eggs"].fillna(0)
    df["hdds_no_egg_meat"] = df["hdds_no_eggs"] - df["eats_meat"].fillna(0)

    # --- chickens
    heads = [c for c in df if c.startswith("livestock_heads_")]
    raw = df["livestock_heads_chicken"]
    others = df[[c for c in heads if c != "livestock_heads_chicken"]].notna().any(axis=1)
    no_animals = df["livestock_owners"].eq("n")
    df["chickens"] = raw
    rule_a = raw.isna() & no_animals
    rule_b = raw.isna() & ~no_animals & others
    df.loc[rule_a | rule_b, "chickens"] = 0
    note("Chicken count given", raw.notna().sum(), "Used as recorded")
    note("Chicken count blank, household said it owns no animals", rule_a.sum(), "Set to 0")
    note("Chicken count blank, other animals were counted", rule_b.sum(), "Set to 0")
    note("Chicken count blank, nothing to check it against", df["chickens"].isna().sum(), "Left missing")
    df["keeps"] = (df["chickens"] > 0).astype(float).where(df["chickens"].notna())
    df["log_other_tlu"] = np.log1p((df["livestock_tlu"] - CHICKEN_TLU * df["chickens"]).clip(lower=0))

    note("Livestock above 1,000 units", (df["livestock_tlu"] > 1000).sum(),
         "One fish farm with 300,000 fish; kept, other livestock enters as log(1 + units)")

    # --- place, used as the cluster. Sublocation is blank for every Tanzania row, so places are
    # GPS squares of 0.1 degree (about 11 km). Shared by both SRL rounds, which returned to the same areas.
    lat, lon = (pd.to_numeric(df[c]).round(1) for c in ("gps_lat_rounded", "gps_lon_rounded"))
    df["place"] = lat.astype(str) + "/" + lon.astype(str)
    note("Different places (0.1 degree GPS squares)", df["place"].nunique(), "Used to cluster standard errors")
    shortage = df["foodshortagetime"].eq("y")
    note("Season question asked and household reported a food-shortage season", (asked & shortage).sum(),
         f"Out of {asked.sum()} asked: the question depended on this answer")

    sample = df[df["hdds"].notna() & df["keeps"].notna()].copy()
    note("Households in the group comparison", len(sample), "HDDS and chicken ownership both known")
    return df, sample, pd.DataFrame(log)


# ---------------------------------------------------------------- 3. estimate
def fit(data, outcome, rhs, cluster="place"):
    """OLS with cluster-robust errors. Returns the chicken coefficient."""
    cols = ["hh_size", "log_land", "log_other_tlu"] if "hh_size" in rhs else []
    d = data.dropna(subset=[outcome, "keeps", *cols]).copy()
    m = smf.ols(f"{outcome} ~ keeps{rhs}", d).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(d[cluster])[0]}, use_t=True)
    lo, hi = m.conf_int().loc["keeps"]
    return {"estimate": m.params["keeps"], "ci_low": lo, "ci_high": hi, "p": m.pvalues["keeps"],
            "n": len(d), "keepers": int(d["keeps"].sum()), "clusters": d[cluster].nunique()}, d, m


def wild_bootstrap(d, outcome, rhs, cluster="id_form"):
    """Wild cluster bootstrap p-value with very few clusters (null imposed, every sign pattern)."""
    full = smf.ols(f"{outcome} ~ keeps{rhs}", d)
    X, y, names = full.exog, full.endog, full.exog_names
    k = names.index("keeps")
    g = pd.factorize(d[cluster])[0]
    n_g = g.max() + 1
    others = np.delete(X, k, axis=1)
    x = X[:, k] - others @ np.linalg.lstsq(others, X[:, k], rcond=None)[0]  # chickens net of controls
    proj = np.linalg.pinv(X)

    def tstat(Y):
        resid = Y - X @ (proj @ Y)
        score = np.array([x[g == j] @ resid[g == j] for j in range(n_g)])
        return (x @ Y) / np.sqrt((score ** 2).sum())

    y0 = others @ np.linalg.lstsq(others, y, rcond=None)[0]
    e0 = y - y0
    t_obs = abs(tstat(y))
    draws = [abs(tstat(y0 + e0 * np.array(s)[g])) for s in itertools.product([-1, 1], repeat=n_g)]
    return float(np.mean(np.array(draws) >= t_obs - 1e-9)), len(draws)


def estimate(sample):
    strata, full = " + C(stratum)", f" + C(stratum) + {CONTROLS}"
    rows, info = [], {}

    def add(label, data, outcome, rhs, planned=True):
        r, d, m = fit(data, outcome, rhs)
        rows.append({"model": label, "planned": planned, **r})
        return d, m

    add("1. Raw difference", sample, "hdds", "")
    add("2. Within project-year and question type", sample, "hdds", strata)
    d, main = add("3. Main model: plus household controls", sample, "hdds", full)
    for name, unit in [("six_project_years", "id_form"), ("five_projects", "id_proj")]:
        p, draws = wild_bootstrap(d, "hdds", full, unit)
        info[name] = {"p": p, "sign_patterns": draws, "smallest_possible_p": 2 / draws}
    season, month = sample["question"] == "good and bad season", sample["question"] == "last month only"
    add("Last-month question only", sample[~season], "hdds_last_month", full)
    add("Good-season question only", sample[~month], "hdds_good_season", full)
    add("Lean season instead of good season", sample, "hdds_lean", full)
    add("HDDS without eggs and meat", sample, "hdds_no_egg_meat", full)
    add("Without land of 100 ha or more", sample[~(sample["land_cultivated_ha"] >= 100)], "hdds", full)
    # added after the planned results were seen, to test where the difference comes from
    add("HDDS without eggs only", sample, "hdds_no_eggs", full, planned=False)
    near = sample.assign(stratum=sample["stratum"] + " | " + sample["place"])
    add("Within the same place", near, "hdds", full, planned=False)
    add("Without CRA 2018", sample[sample["id_form"] != "tz_cra_2018"], "hdds", full, planned=False)

    both = d.assign(season=(d["question"] == "good and bad season").astype(float))
    m = smf.ols(f"hdds ~ keeps + keeps:season{full}", both).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(both["place"])[0]}, use_t=True)
    lo, hi = m.conf_int().loc["keeps:season"]
    info["extra_difference_where_season_question_asked"] = {
        "estimate": m.params["keeps:season"], "ci_low": lo, "ci_high": hi, "p": m.pvalues["keeps:season"]}
    return pd.DataFrame(rows), d, main, info


def describe(sample, d):
    groups = sample.assign(group=np.where(sample["keeps"] == 1, "keeps chickens", "no chickens"))
    table = groups.groupby("group")["hdds"].agg(households="size", mean="mean", sd="std", median="median")
    by_project = []
    for form, name in PROJECTS.items():
        s = sample[sample["id_form"] == form]
        row = {"project": name, "households": len(s), "keepers": int(s["keeps"].sum()),
               "non_keepers": int((s["keeps"] == 0).sum()),
               "mean_keepers": s.loc[s["keeps"] == 1, "hdds"].mean(),
               "mean_non_keepers": s.loc[s["keeps"] == 0, "hdds"].mean()}
        sub = d[d["id_form"] == form]
        if min(sub["keeps"].sum(), (sub["keeps"] == 0).sum()) >= 20:  # too few to compare otherwise
            rhs = (" + C(stratum)" if sub["stratum"].nunique() > 1 else "") + f" + {CONTROLS}"
            m = smf.ols(f"hdds ~ keeps{rhs}", sub).fit(cov_type="HC1", use_t=True)
            row["difference"] = m.params["keeps"]
            row["ci_low"], row["ci_high"] = m.conf_int().loc["keeps"]
        by_project.append(row)
    foods = []
    for g in FOOD_GROUPS:
        s = d[d[f"eats_{g}"].notna()]  # drops projects that did not ask about this food
        r, _, _ = fit(s, f"eats_{g}", f" + C(stratum) + {CONTROLS}")
        foods.append({"food_group": g, "n": len(s), "share_keepers": s.loc[s["keeps"] == 1, f"eats_{g}"].mean(),
                      "share_non_keepers": s.loc[s["keeps"] == 0, f"eats_{g}"].mean(),
                      "adjusted_difference": r["estimate"], "ci_low": r["ci_low"], "ci_high": r["ci_high"]})
    return table, pd.DataFrame(by_project), pd.DataFrame(foods)


# ---------------------------------------------------------------- 4. charts
def style():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
        "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID, "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE, "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.titlepad": 14, "legend.frameon": False,
        "ytick.major.size": 0, "xtick.major.size": 0, "axes.axisbelow": True})


def save(fig, path, foot):
    fig.text(0.01, 0.01, foot + "\nSource: RHoMIS, doi:10.7910/DVN/WS38SA (CC0). Own analysis.",
             fontsize=8, color=MUTED, va="bottom")
    fig.tight_layout(rect=(0, 0.045 * (foot.count("\n") + 2), 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def forest(ax, labels, est, lo, hi, highlight=()):
    y = np.arange(len(labels))[::-1]
    for yi, e, l, h, lab in zip(y, est, lo, hi, labels):
        if np.isnan(e):
            ax.text(0.03, yi, "too few households in one group", va="center", fontsize=9, color=MUTED)
            continue
        c = ORANGE if lab in highlight else BLUE
        ax.plot([l, h], [yi, yi], color=c, lw=2, solid_capstyle="round")
        ax.plot(e, yi, "o", color=c, ms=8, mec=SURFACE, mew=1.5)
        ax.text(h + 0.04, yi, f"{e:+.2f}", va="center", fontsize=9, color=INK)
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_yticks(y, labels)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.margins(x=0.12)


def charts(df, sample, by_project, models, out):
    style()
    # which diet question each project used
    kinds = ["good and bad season", "last month only", "one answer for all periods"]
    share = pd.crosstab(df["project"], df["question"], normalize="index").reindex(
        index=list(PROJECTS.values()), columns=kinds).fillna(0) * 100
    n = df["project"].value_counts()
    fig, ax = plt.subplots(figsize=(8, 4.4))
    left = np.zeros(len(share))
    y = np.arange(len(share))[::-1]
    for kind, colour in zip(kinds, [BLUE, ORANGE, "#00b894"]):
        ax.barh(y, share[kind], left=left, height=0.6, color=colour, edgecolor=SURFACE, lw=2, label=kind)
        for yi, v, l in zip(y, share[kind], left):
            if v >= 8:
                ax.text(l + v / 2, yi, f"{v:.0f}%", ha="center", va="center", fontsize=9, color="white" if colour == BLUE else INK)
        left += share[kind].to_numpy()
    ax.set_yticks(y, [f"{p} (n={n[p]})" for p in share.index])
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of households (%)")
    ax.set_title("Households were not all asked the same diet question")
    ax.legend(ncols=3, loc="upper center", bbox_to_anchor=(0.45, -0.16), fontsize=9)
    save(fig, out / "1_diet_question_by_project.png", "Gaps to 100% are households with no diet data.")

    # distribution of the score in the two groups
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for k, off, colour, lab in [(0, -0.2, ORANGE, "No chickens"), (1, 0.2, BLUE, "Keeps chickens")]:
        s = sample.loc[sample["keeps"] == k, "hdds"]
        pct = s.value_counts(normalize=True).reindex(range(11), fill_value=0) * 100
        ax.bar(pct.index + off, pct, width=0.38, color=colour, edgecolor=SURFACE, lw=1,
               label=f"{lab} (n={len(s):,}, mean {s.mean():.2f})")
    ax.set_xticks(range(11))
    ax.set_xlabel("Food groups eaten at least weekly (HDDS, 0-10)")
    ax.set_ylabel("Share of group (%)")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_title("Dietary diversity in the two groups, before any adjustment")
    ax.legend(loc="upper left", fontsize=9)
    save(fig, out / "2_hdds_distribution.png", "Raw comparison: the groups also differ in project and place.")

    fig, ax = plt.subplots(figsize=(8, 4.4))
    labels = [f"{r.project} ({r.keepers} / {r.non_keepers})" for r in by_project.itertuples()]
    main = models[models["model"].str.startswith("3.")].iloc[0]
    forest(ax, labels + ["All projects"], [*by_project["difference"], main["estimate"]],
           [*by_project["ci_low"], main["ci_low"]], [*by_project["ci_high"], main["ci_high"]], {"All projects"})
    ax.set_xlabel("Adjusted difference in HDDS, chicken keepers minus others (food groups)")
    ax.set_title("Difference in dietary diversity by project")
    save(fig, out / "3_difference_by_project.png",
         "Lines are 95% confidence intervals. In brackets: households with / without chickens.")

    fig, ax = plt.subplots(figsize=(8, 5.4))
    names = [m if ok else f"{m} *" for m, ok in zip(models["model"], models["planned"])]
    forest(ax, names, models["estimate"], models["ci_low"], models["ci_high"], {main["model"]})
    ax.set_xlabel("Difference in HDDS, chicken keepers minus others (food groups)")
    ax.set_title("How the estimate changes with the method")
    save(fig, out / "4_estimates_by_method.png",
         "Lines are 95% confidence intervals clustered by place. Rows below model 3 use its controls.\n* Added after seeing the planned results.")


# ---------------------------------------------------------------- run
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--indicator", default=ROOT / "data/raw/indicator_data.tab")
    ap.add_argument("--survey", default=ROOT / "data/raw/full_survey_data.csv")
    ap.add_argument("--out", default=ROOT / "outputs", type=Path)
    a = ap.parse_args()
    (a.out / "charts").mkdir(parents=True, exist_ok=True)
    (a.out / "tables").mkdir(parents=True, exist_ok=True)

    df, sample, log = clean(load(a.indicator, a.survey))
    models, d, fitted, info = estimate(sample)
    groups, by_project, foods = describe(sample, d)
    charts(df, sample, by_project, models, a.out / "charts")

    t = a.out / "tables"
    log.to_csv(t / "cleaning_log.csv", index=False)
    groups.round(3).to_csv(t / "group_means.csv")
    models.round(4).to_csv(t / "model_estimates.csv", index=False)
    by_project.round(3).to_csv(t / "by_project.csv", index=False)
    foods.round(3).to_csv(t / "food_groups.csv", index=False)
    pd.DataFrame({"coefficient": fitted.params, "std_error": fitted.bse, "p": fitted.pvalues}).round(4).to_csv(
        t / "main_model_coefficients.csv", index_label="term")
    (t / "small_cluster_check.json").write_text(json.dumps(info, indent=2))

    pd.set_option("display.width", 200, "display.max_columns", 30, "display.max_colwidth", 70)
    for title, x in [("Cleaning log", log), ("Groups", groups), ("Models", models),
                     ("By project", by_project), ("Food groups", foods)]:
        print(f"\n== {title}\n{x.round(3).to_string()}")
    print(f"\nSmall-cluster check for model 3 (wild cluster bootstrap): {info}")


if __name__ == "__main__":
    main()
