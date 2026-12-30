# Do chicken-keeping households in Tanzania eat a more varied diet?

*One-page summary. Personal project using published survey data (RHoMIS). I did not collect the data.*

**Answer.** Yes on average, by a small amount, and the evidence is moderate. Households that kept chickens
ate from about 0.4 more food groups, out of 10, than similar households without chickens
(95% confidence interval 0.2 to 0.6; 3,452 households). About half of that difference is eggs.

**Data.** 3,570 farm households from six survey rounds in Tanzania, 2015-2021: 2,376 with chickens and
1,194 without. The main model uses the 3,452 with complete information. Dietary diversity (HDDS) counts how many of 10 food groups a household eats at least weekly.

| Comparison | Difference in HDDS | 95% CI |
|---|---|---|
| Raw difference (6.64 vs 6.05) | 0.59 | 0.38 to 0.79 |
| Same project-year and same diet question | 0.41 | 0.23 to 0.58 |
| **Main model: also similar size, land, education, household type, other animals** | **0.39** | **0.21 to 0.57** |
| Main model, eggs and meat not counted | 0.16 | 0.01 to 0.32 |

![Average food groups in each survey](../outputs/charts/4_by_survey.png)

**What makes the evidence moderate**

- **It differs between projects.** The difference is clear in two of the six rounds (CRA 2018 and CRP 2021).
  In the other four the interval includes zero. Without CRA 2018 it falls to 0.18 (-0.00 to 0.36).
- **There are few projects.** A test that treats projects as the unit gives p = 0.06 to 0.09, which is
  weaker than the interval above suggests.
- **It depends on the household.** The difference is 0.61 (0.37 to 0.85) with the good-season question, asked
  almost only of households with a yearly food-shortage season. With the last-month question it is
  0.11 (-0.10 to 0.32).

**What it does not show.** This is an association. Better-off or more market-connected households may both keep
chickens and eat better. The sample is not nationally representative, so the numbers describe these surveyed
households, not Tanzania.

**What a programme could take from it.** Eggs are the clearest link: 39% of chicken keepers ate eggs at least
weekly against 20% of others. A study measuring the effect of a poultry programme would need the
same households before and after, or a well-matched comparison group.
