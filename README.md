# Chicken keeping and dietary diversity in Tanzanian farm households

A personal data analysis project using a published household survey. **I did not collect the data.**

**Question:** do surveyed farm households in Tanzania that keep chickens eat a more varied diet than those
that do not?

**Short answer:** on average yes, by about 0.4 food groups out of 10 (95% CI 0.2 to 0.6) after adjusting for
household differences (3,452 households). About half of this is eggs, the result varies between projects, and it is an association,
not proof that chickens improve diets. See the [one-page summary](docs/summary.md).

![Average number of food groups in households with and without chickens](outputs/charts/1_average_food_groups.png)

![Share of households that ate eggs weekly](outputs/charts/2_eggs.png)

## Data

The Rural Household Multiple Indicator Survey (RHoMIS), 53,144 farm households in 33 countries. This project uses
the 3,593 households in Tanzania, from six survey rounds run by five projects between 2015 and 2021.

> Gorman, L., Hammond, J., Frelat, R., et al. (2025). *The Rural Household Multiple Indicator Survey (RHoMIS)
> data of 53,144 farm households in 33 countries.* Harvard Dataverse, V2.
> https://doi.org/10.7910/DVN/WS38SA. Licence: CC0 1.0.

## Method

1. **Outcome.** Household Dietary Diversity Score (HDDS): how many of 10 food groups are eaten at least weekly.
   Households that reported a food-shortage season were asked about a good and a bad season. Nearly all others were
   asked about the last month. The main score is the good-season one where it exists and the last-month one otherwise
   (99.5% coverage), and households are compared only within the same type of question.
2. **Groups.** Keeps at least one chicken, or none. A blank count was set to 0 only when the household said it
   owned no animals (305) or had other animals counted (305). Six households stayed unknown.
3. **Regression.** Ordinary least squares of HDDS on chicken keeping, with fixed effects for project-year and
   question type, and controls for household size, land (log), head's education, household type and other
   livestock (log).
4. **Uncertainty.** Neighbours are alike, so standard errors are clustered on GPS squares of about 11 km
   (334 in the main model). With only five projects, a wild cluster bootstrap with projects as the clusters was also run.

The [analysis plan](docs/analysis-plan.md) was written before the groups were compared. Later changes are listed there.

### Cleaning

Raw files are never changed. Every step is counted in [cleaning_log.csv](outputs/tables/cleaning_log.csv).

| Problem | Households | Decision |
|---|---|---|
| Household size of 0 | 105 | Set to missing |
| No diet data | 18 | Left out |
| Cultivated land of 100 ha or more | 7 | Kept, log scale; tested without them |
| Income above 1 billion shillings | 11 | Income not used in any model |
| One fish farm counted as 3,010 livestock units | 1 | Kept, log scale |

## Results

| | Difference in HDDS | 95% CI | Households |
|---|---|---|---|
| Raw difference (6.64 vs 6.05) | 0.59 | 0.38 to 0.79 | 3,570 |
| Within project-year and question type | 0.41 | 0.23 to 0.58 | 3,570 |
| **Main model** | **0.39** | **0.21 to 0.57** | **3,452** |
| Last-month question only | 0.11 | -0.10 to 0.32 | 1,879 |
| Good-season question only | 0.61 | 0.37 to 0.85 | 1,704 |
| Lean season instead of good season | 0.26 | 0.08 to 0.44 | 3,452 |
| Without eggs and meat | 0.16 | 0.01 to 0.32 | 3,452 |
| Without land of 100 ha or more | 0.39 | 0.21 to 0.57 | 3,445 |
| Without eggs only * | 0.19 | 0.03 to 0.36 | 3,452 |
| Within the same place * | 0.30 | 0.11 to 0.48 | 3,452 |
| Without CRA 2018 * | 0.18 | -0.00 to 0.36 | 2,626 |

\* Added after seeing the planned results.

Small-cluster check on the main model: p = 0.094 with six project-years as clusters and p = 0.063 with five
projects. With five clusters, 0.063 is the smallest p-value this test can give, so it has little power.

## Limitations

- **Association, not cause.** Wealth, market access or location may explain both chickens and diet.
- **Not nationally representative.** The data combines separate project surveys and the files give no sampling
  weights for Tanzania. The numbers describe these households only.
- **Few projects, mixed results.** Four of six survey rounds do not show a clear difference on their own.
- **Different diet questions.** Two recall periods are combined. CFM 2015 asked about fewer food groups, so its
  scores are lower.
- **Self-reported answers** about weeks or seasons can be inaccurate.
- **Repeat rounds.** SRL 2016 and SRL 2019 cover the same areas and may include some of the same households.
- **Missing controls.** 118 households are left out of the main model, mostly because household size is unknown.

## How to run

Tested with Python 3.14.

1. Install the packages: `pip install -r requirements.txt`
2. Download `indicator_data.tab` and `full_survey_data.csv` (309 MB) from the
   [dataset page](https://doi.org/10.7910/DVN/WS38SA) into `data/raw/`. The large file is not stored in this repository.
3. Run `python analysis.py`. It takes about 20 seconds and recreates everything in `outputs/`.

## Files

| Path | Content |
|---|---|
| `analysis.py` | Loading, cleaning, models and charts |
| `outputs/tables/`, `outputs/charts/` | All results |
| `docs/summary.md` | One-page summary |
| `docs/analysis-plan.md` | Plan written before the results |
