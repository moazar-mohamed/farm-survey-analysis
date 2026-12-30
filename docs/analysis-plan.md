# Analysis plan

Written on 30 December 2026, after checking data quality in `indicator_data.tab` but before the
chicken data had been downloaded and before any comparison of dietary diversity between groups.

**Question.** Among surveyed farm households in Tanzania, do those that keep chickens have higher
dietary diversity (HDDS, 0-10 food groups) than those that do not?

**Outcome.** The survey asked about diet in two ways. Some households were asked about a good and a
bad season; the others were asked only about the last month. No single column covers more than 54% of
households, so using one column would drop about half the sample, and not at random.

- Main outcome: good-season HDDS where it was asked, otherwise last-month HDDS (about 99% coverage).
- This mixes recall periods, so every adjusted model compares households only within the same
  project-year *and* the same question type.
- Robustness: last-month only; good-season only; bad-season in place of good-season; HDDS without the
  egg and meat groups, because chickens can add those two groups directly.

**Exposure.** Household owns at least one chicken. A blank count is not assumed to be zero: it is
checked against the livestock-ownership question, and the rule used is logged. If the column is not
usable for Tanzania, the fallback is any livestock against none.

**Models.**
1. Raw difference in means with a 95% confidence interval.
2. Difference adjusted for project-year and question type.
3. Model 2 plus household size, cultivated land, head's education, household type and other livestock.

**Uncertainty.** Households are clustered in places and projects, and there are only six project-years.
Clustering uses the smallest reliable location unit within projects. A check that treats each
project-year as one cluster (wild cluster bootstrap) is reported next to it.

**Outliers.** Household size 0 is treated as missing. Land is log-transformed, not deleted, with a
sensitivity check that removes extreme values. Income is described but is not a control, because
chicken sales are part of income.

**Reporting.** The result is reported whatever it is. All results are associations, not causes.

---

## Changes made after the plan

Before any group result was seen:
- Sublocation is blank for every Tanzania household, so places are GPS squares of 0.1 degree (about 11 km).
- The small-cluster check is also run with five projects, because SRL 2016 and SRL 2019 are one project.

After the planned results were seen:
- Food-group coding was corrected for CFM 2015, which used `fewperweek` instead of `weekly`. This changed
  the estimate without eggs and meat from 0.164 to 0.163. The main estimate did not change.
- Three checks were added: HDDS without eggs only, comparison within the same place, and leaving out
  CRA 2018. A test of whether the difference depends on the diet question was also added.
  They are marked as unplanned in the tables and charts.
