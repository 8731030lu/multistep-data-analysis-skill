# Statistical Decision Guide

Applies to every comparison, correlation, or model in a case. The pipeline
implements these rules exactly; when writing a gap script, follow them manually.

## 1. Test selection by design

| Design | Assumption checks | Primary test | Post-hoc |
|-|-|-|-|
| 2 independent groups, both normal, variances homogeneous | Shapiro-Wilk per group (p >= 0.05), Levene (p >= 0.05) | Student t (pooled) | — |
| 2 groups, normal but heteroscedastic | as above, Levene p < 0.05 | Welch t | — |
| 2 groups, any group non-normal (Shapiro p < 0.05) | — | Mann-Whitney U | — |
| k >= 3 groups, all normal, homogeneous | Shapiro per group, Levene | one-way ANOVA | Tukey HSD |
| k >= 3 groups, otherwise | — | Kruskal-Wallis | Dunn with Bonferroni |
| Paired design (same subjects, before/after) | Shapiro on differences (or skew/kurtosis for n > 5000) | paired t | — |
| Paired design, differences non-normal | — | Wilcoxon signed-rank | — |
| Two categorical variables | expected counts check | Pearson chi-square (Cramer's V) | Fisher exact two-sided if 2x2 and min expected < 5 |

- Normality: Shapiro-Wilk for 3 <= n <= 5000; for n > 5000 Shapiro rejects
  trivial deviations, so |skew| <= 1 and |excess kurtosis| <= 2 are used and the
  rule is stated in the report. The pipeline stores the method per group.
- Homogeneity: Levene (median-centered) on k >= 2 groups with n >= 2 each.
- Every comparison also reports the secondary test (Mann-Whitney U / Welch or
  Student t; Kruskal-Wallis / ANOVA) as a robustness check (`sensitivity` field).
- Alpha = 0.05 everywhere. Multiple comparisons always carry a named correction
  (Tukey HSD built in; Dunn x Bonferroni with m = k(k-1)/2; Benjamini-Hochberg
  across measured outcomes).
- Report for every test: name, statistic, df (when defined), exact p, n per group,
  effect size, and the assumption-check results that motivated the choice.

## 2. Effect sizes and intervals

- 2-group parametric: Cohen's d = (m1 - m2) / pooled_sd (pooled sd over both
  groups). 95% CI of each group mean = mean +/- t_{0.975, n-1} * sd / sqrt(n).
- Mann-Whitney: rank-biserial r = 1 - 2*U/(n1*n2).
- ANOVA: eta^2 = SS_between / SS_total. Kruskal-Wallis: epsilon^2 =
  (H - k + 1) / (N - k).
- Paired t: Cohen's dz = mean(diff) / sd(diff). Wilcoxon signed-rank:
  rank-biserial r = (W+ - W-) / (W+ + W-).
- Categorical: Cramer's V = sqrt(chi2 / (n * min(r-1, c-1))); Fisher exact p is
  reported for 2x2 tables alongside chi-square.
- Correlation: Pearson r (linear) and Spearman rho (monotonic), each with p and n;
  use pairwise complete cases and report the n used.
- Regression: OLS with intercept. Report coefficients, standard errors, 95% CI
  (t with n-p-1 df), p-values, R^2, RMSE, MAE, and n used; categorical predictors
  may be one-hot encoded (first level dropped) when requested. Diagnostics:
  Shapiro/skew-kurtosis of residuals, Breusch-Pagan LM test for homoscedasticity
  (p >= 0.05 = no evidence of heteroscedasticity), VIF per feature (< 10 ok).
  If n >= 80, also report a 70/30 holdout (fixed seed) with R^2 / RMSE / MAE on
  the test fold. State that the model is linear; do not claim calibration beyond
  that.

## 3. Missing-data rules for statistics

- Complete-case analysis by default; the n used by each test is reported.
- Imputation only when the task orders it; the method and affected cell counts are
  logged in the change log. Never impute the target variable of a predictive model
  unless the task explicitly demands it (then say so in uncertainty).
- Outliers influence tests; if they are kept (default), the pipeline repeats the
  first comparison and the regression without flagged rows (`results.statistics.
  sensitivity`) and states both results in the report.

## 4. Interpretation wording

- p < alpha: "the difference is statistically significant at alpha = 0.05", never
  "proven".
- Always accompany significance with effect size and CIs; a small effect can be
  significant in large samples.
- State assumption violations plainly: e.g. "Shapiro p = 0.003 for group B, so
  Mann-Whitney U was used instead of the t-test."

## 5. Numerical hygiene

- Compute with the cleaned tables only; keep raw values recoverable (original file
  hashes recorded in evidence).
- Round only at presentation; report 3-4 significant digits in text/tables, keep
  full precision in statistics.json.
- Recompute at least one headline number from the cleaned CSV as a QC check
  (pipeline does this automatically).
