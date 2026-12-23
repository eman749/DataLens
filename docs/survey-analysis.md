# Stack Overflow Developer Survey 2026 – 22 analysis questions

Data source: supplied Stack Overflow Developer Survey 2026 workbook, Student Dataset sheet. This is an instructional dataset with deliberately injected data-quality issues; it is not a representative population estimate. Analysis is based on observed valid answers, not imputed survey responses.

## Cleaning and analysis method

| Operation | Before rows | After rows | Before missing | After missing | Detail |
| --- | --- | --- | --- | --- | --- |
| Remove exact duplicates | 10080 | 10037 | 103176 | 102764 |  |
| Remove explicitly marked copies whose base ID exists | 10037 | 10007 | 102764 | 102499 | 30 marked copies |
| Resolve remaining repeated respondent IDs | 10007 | 10000 | 102499 | 102455 | Retain most complete response; original order breaks ties. See workbook notes. |
| Trim text, normalize case, mark clear placeholders | 10000 | 10000 | 102455 | 102644 | Keep substantive responses such as Prefer not to say and I do not use AI tools. |
| Convert numerical columns and validate study ranges | 10000 | 10000 | 102644 | 102708 | No blanket IQR removal or imputation. Nonresponses remain missing; use available-case denominators. |

| Column | Non-null before | Marked missing | Rule |
| --- | --- | --- | --- |
| Age | 9599 | 4 | Known age bands; map numeric 13–100 to bands; other values missing |
| WorkExp | 7491 | 16 | 0 to 70 |
| YearsCode | 7751 | 13 | 0 to 80 |
| JobSat | 5683 | 25 | 0 to 10 |
| ConvertedCompYearly | 4088 | 6 | 1 to 10,000,000 |
| Compensation | 4417 | 0 | ≥ 0 |

Salary screening (USD converted compensation) uses a declared 1 to 10,000,000 range to exclude injected extremes. The threshold is an analysis assumption, not a universal salary rule. Missing cells are deliberately retained. The generic DataLens Streamlit app does not depend on the study-specific column names in this standalone script.

## Q1. How many survey responses and columns are available after loading the dataset?

After upload: 10,080 responses and 24 columns. After deduplication/validation: 10,000 responses and 24 columns.

## Q2. Which columns contain missing values, and what is the missing-value percentage for each?

| Column | Missing | Missing % | Cleaned missing |
| --- | --- | --- | --- |
| WebFrameworkHaveWorkedWith | 6955 | 69.0 | 6908 |
| AIDaily | 6730 | 66.77 | 6703 |
| AIWorkCurrentlyUse | 6711 | 66.58 | 6664 |
| CloudPlatHaveWorkedWith | 6702 | 66.49 | 6660 |
| LanguagesWantToWorkWith | 6622 | 65.69 | 6572 |
| DatabasesHaveWorkedWith | 6370 | 63.19 | 6325 |
| DevIDEHaveWorkedWith | 5972 | 59.25 | 5926 |
| ConvertedCompYearly | 5950 | 59.03 | 5918 |
| AITrust | 5735 | 56.89 | 5724 |
| LanguagesHaveWorkedWith | 5693 | 56.48 | 5652 |
| AISentiment | 5640 | 55.95 | 5632 |
| Compensation | 5619 | 55.74 | 5583 |
| AISelect | 4669 | 46.32 | 4639 |
| JobSat | 4351 | 43.16 | 4342 |
| Industry | 4287 | 42.53 | 4274 |
| OrgSize | 3518 | 34.9 | 3525 |
| Country | 3323 | 32.97 | 3298 |
| WorkExp | 2526 | 25.06 | 2525 |
| YearsCode | 2260 | 22.42 | 2262 |
| Role | 2159 | 21.42 | 2147 |
| Education | 563 | 5.59 | 585 |
| Employment | 417 | 4.14 | 439 |
| Age | 404 | 4.01 | 405 |
| ResponseId | 0 | 0.0 | 0 |

## Q3. Are there exact duplicate records or near-duplicate records?

Raw exact duplicate records: 43. Raw repeated ResponseId values: 50. The workbook also marks 30 copied IDs. Cleaning resolves marked and remaining repeated respondent IDs; cleaned exact duplicates: 0.

| Operation | Before rows | After rows | Before missing | After missing | Detail |
| --- | --- | --- | --- | --- | --- |
| Remove exact duplicates | 10080 | 10037 | 103176 | 102764 |  |
| Remove explicitly marked copies whose base ID exists | 10037 | 10007 | 102764 | 102499 | 30 marked copies |
| Resolve remaining repeated respondent IDs | 10007 | 10000 | 102499 | 102455 | Retain most complete response; original order breaks ties. See workbook notes. |

## Q4. Which columns have inconsistent text formatting (case or extra spaces)?

| Column | Leading/trailing spaces | Empty strings | Mixed case variants |
| --- | --- | --- | --- |
| Age | 1 | 0 | 0 |
| Country | 75 | 0 | 1 |
| Education | 75 | 0 | 1 |
| Employment | 75 | 0 | 1 |
| Role | 75 | 0 | 1 |
| WorkExp | 1 | 0 | 0 |
| YearsCode | 1 | 0 | 0 |
| Industry | 75 | 0 | 1 |
| OrgSize | 75 | 0 | 1 |
| JobSat | 75 | 0 | 0 |
| ConvertedCompYearly | 1 | 0 | 0 |
| AIDaily | 74 | 0 | 1 |
| AISentiment | 75 | 0 | 1 |
| AITrust | 73 | 0 | 1 |

## Q5. Are there invalid or implausible values in Age, WorkExp, YearsCode, or ConvertedCompYearly?

| Column | Non-null before | Marked missing | Rule |
| --- | --- | --- | --- |
| Age | 9599 | 4 | Known age bands; map numeric 13–100 to bands; other values missing |
| WorkExp | 7491 | 16 | 0 to 70 |
| YearsCode | 7751 | 13 | 0 to 80 |
| JobSat | 5683 | 25 | 0 to 10 |
| ConvertedCompYearly | 4088 | 6 | 1 to 10,000,000 |
| Compensation | 4417 | 0 | ≥ 0 |

Examples explicitly documented in Preprocessing Notes include Age -3/150/999, WorkExp -4/120/999, and ConvertedCompYearly -5000/888888888/999999999. We mark implausible values missing rather than automatically treating all IQR outliers as errors.

## Q6. What are the most common age groups and countries among respondents?

Age: 9,595 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| 25-34 years old | 2952 | 30.77 |
| 35-44 years old | 2579 | 26.88 |
| 18-24 years old | 1493 | 15.56 |
| 45-54 years old | 1282 | 13.36 |
| 55-64 years old | 583 | 6.08 |
| Under 18 years old | 319 | 3.32 |
| 65 years or older | 264 | 2.75 |
| Prefer not to say | 123 | 1.28 |

Country: 6,702 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| United States of America | 1498 | 22.35 |
| Germany | 629 | 9.39 |
| India | 417 | 6.22 |
| United Kingdom of Great Britain and Northern Ireland | 410 | 6.12 |
| Canada | 266 | 3.97 |
| France | 240 | 3.58 |
| Netherlands | 169 | 2.52 |
| Italy | 165 | 2.46 |

## Q7. What education levels and employment statuses are most common?

Education: 9,415 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Bachelor's degree (B.A., B.S., B.Eng., etc.) | 3788 | 40.23 |
| Master's degree (M.A., M.S., M.Eng., MBA, etc.) | 2407 | 25.57 |
| Some college/university study without earning a degree | 1167 | 12.4 |
| Secondary school (e.g. American high school, German Realschule or Gymnasium, etc.) | 759 | 8.06 |
| Professional degree (JD, MD, Ph.D, Ed.D, etc.) | 564 | 5.99 |
| Associate degree (A.A., A.S., etc.) | 293 | 3.11 |
| Primary/elementary school | 227 | 2.41 |
| Other, please specify | 210 | 2.23 |

Employment: 9,561 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Employed | 6287 | 65.76 |
| Independent contractor, freelancer, or self-employed | 1414 | 14.79 |
| Student | 974 | 10.19 |
| Not employed | 521 | 5.45 |
| Retired | 187 | 1.96 |
| I prefer not to say | 178 | 1.86 |

## Q8. Which professional roles and industries are most represented?

Role: 7,853 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Developer, full-stack | 2213 | 28.18 |
| Developer, back-end | 1033 | 13.15 |
| Student | 562 | 7.16 |
| Architect, software or solutions | 536 | 6.83 |
| Developer, desktop or enterprise applications | 304 | 3.87 |
| Developer, front-end | 275 | 3.5 |
| Developer, embedded applications or devices | 230 | 2.93 |
| Developer, mobile | 217 | 2.76 |

Industry: 5,726 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Software development | 1164 | 20.33 |
| IT services, consulting, systems integration, or managed services | 909 | 15.87 |
| Other, please specify | 421 | 7.35 |
| Banking/financial services | 349 | 6.1 |
| Healthcare | 289 | 5.05 |
| Retail, e-commerce, or consumer services | 279 | 4.87 |
| Fintech | 273 | 4.77 |
| Engineering services or applied R&D | 230 | 4.02 |

## Q9. How is professional work experience distributed? How does it compare with coding experience?

| Column | Count | Missing | Missing % | Unique | Mean | Median | Mode | Std | Min | Q1 | Q3 | Max | Skew | Outliers (IQR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WorkExp | 7475 | 2525 | 25.25 | 59 | 14.173 | 11.0 | 1.0 | 11.308 | 1.0 | 5.0 | 20.0 | 62.0 | 0.999 | 159 |
| YearsCode | 7738 | 2262 | 22.62 | 67 | 17.247 | 15.0 | 10.0 | 11.765 | 0.0 | 8.0 | 25.0 | 68.0 | 0.953 | 63 |

strong positive relationship (r = 0.864, p = 0) between WorkExp and YearsCode. On average YearsCode moves by 0.904 per unit of WorkExp.

| Measure | Result |
| --- | --- |
| n | 6899 |
| test | Pearson & Spearman correlation |
| pearson_r | 0.8643 |
| pearson_p | 0.0 |
| spearman_r | 0.8586 |
| spearman_p | 0.0 |

## Q10. What organization sizes are represented, and which size category is most common?

OrgSize: 6,475 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| 20 to 99 employees | 1113 | 17.19 |
| 100 to 499 employees | 1077 | 16.63 |
| Less than 20 employees | 1077 | 16.63 |
| 10,000 or more employees | 912 | 14.08 |
| 1,000 to 4,999 employees | 737 | 11.38 |
| Just me - I am a freelancer, sole proprietor, etc. | 686 | 10.59 |
| 500 to 999 employees | 397 | 6.13 |
| 5,000 to 9,999 employees | 314 | 4.85 |

## Q11. What is the overall distribution of job satisfaction?

JobSat: 5,658 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| 8.0 | 1393 | 24.62 |
| 7.0 | 1155 | 20.41 |
| 9.0 | 702 | 12.41 |
| 6.0 | 696 | 12.3 |
| 10.0 | 539 | 9.53 |
| 5.0 | 441 | 7.79 |
| 3.0 | 237 | 4.19 |
| 4.0 | 215 | 3.8 |
| 2.0 | 139 | 2.46 |
| 0.0 | 77 | 1.36 |
| 1.0 | 64 | 1.13 |

| Column | Count | Missing | Missing % | Unique | Mean | Median | Mode | Std | Min | Q1 | Q3 | Max | Skew | Outliers (IQR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JobSat | 5658 | 4342 | 43.42 | 11 | 6.934 | 7.0 | 8.0 | 2.175 | 0.0 | 6.0 | 8.0 | 10.0 | -0.961 | 280 |

## Q12. What are the median and mean annual converted compensation values?

Based on 4,082 observed, screened converted USD compensation values, median annual compensation is USD 79,610 and mean is USD 100,208. Missing and invalid responses are excluded.

| Column | Count | Missing | Missing % | Unique | Mean | Median | Mode | Std | Min | Q1 | Q3 | Max | Skew | Outliers (IQR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ConvertedCompYearly | 4082 | 5918 | 59.18 | 1794 | 100208.05 | 79610.0 | 56864.0 | 133395.078 | 1.0 | 40942.0 | 127645.0 | 3500000.0 | 12.432 | 169 |

## Q13. Does annual converted compensation vary by country, role, or work experience?

ConvertedCompYearly by Country; complete cases, groups of at least 20, top 12 by sample size. Descriptive comparisons are not causal.

| Country | n | mean | median |
| --- | --- | --- | --- |
| United States of America | 921 | 174902.122 | 150000.0 |
| Germany | 408 | 86910.941 | 85296.0 |
| United Kingdom of Great Britain and Northern Ireland | 255 | 114377.125 | 94428.0 |
| Canada | 175 | 111499.817 | 92188.0 |
| France | 167 | 76566.862 | 59139.0 |
| India | 165 | 38567.885 | 13579.0 |
| Spain | 111 | 72069.216 | 61413.0 |
| Netherlands | 109 | 86965.349 | 75061.0 |
| Italy | 107 | 52525.374 | 45491.0 |
| Australia | 99 | 114868.424 | 105247.0 |
| Poland | 91 | 74118.231 | 65733.0 |
| Ukraine | 81 | 28713.148 | 24000.0 |

ConvertedCompYearly by Role; complete cases, groups of at least 20, top 12 by sample size. Descriptive comparisons are not causal.

| Role | n | mean | median |
| --- | --- | --- | --- |
| Developer, full-stack | 1182 | 86095.362 | 73625.0 |
| Developer, back-end | 575 | 115417.172 | 81884.0 |
| Architect, software or solutions | 308 | 125081.529 | 103903.5 |
| Developer, desktop or enterprise applications | 153 | 100295.464 | 85296.0 |
| Developer, front-end | 146 | 66793.212 | 58847.0 |
| Developer, embedded applications or devices | 135 | 117890.756 | 85805.0 |
| Engineering manager | 122 | 149793.033 | 136721.5 |
| Developer, mobile | 115 | 87793.748 | 70194.0 |
| Academic researcher | 94 | 60701.83 | 48334.5 |
| DevOps engineer or professional | 77 | 94138.338 | 79610.0 |
| Data engineer | 71 | 106878.732 | 90982.0 |
| Student | 64 | 70154.875 | 11267.5 |

negligible relationship (r = 0.182, p = 1.04e-29) between WorkExp and ConvertedCompYearly. On average ConvertedCompYearly moves by 2,372.252 per unit of WorkExp.

| Measure | Result |
| --- | --- |
| n | 3795 |
| test | Pearson & Spearman correlation |
| pearson_r | 0.1823 |
| pearson_p | 0.0 |
| spearman_r | 0.4073 |
| spearman_p | 0.0 |

## Q14. Which programming languages are most commonly used, and which are most desired?

LanguagesHaveWorkedWith: 4,348 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| JavaScript | 2702 | 62.14 |
| Python | 2615 | 60.14 |
| HTML/CSS | 2564 | 58.97 |
| SQL | 2535 | 58.3 |
| Bash/Shell (all shells) | 2238 | 51.47 |
| TypeScript | 1957 | 45.01 |
| Java | 1212 | 27.87 |
| C# | 1200 | 27.6 |
| PowerShell | 1079 | 24.82 |
| C++ | 1070 | 24.61 |

LanguagesWantToWorkWith: 3,428 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Python | 1509 | 44.02 |
| SQL | 1402 | 40.9 |
| HTML/CSS | 1289 | 37.6 |
| TypeScript | 1245 | 36.32 |
| JavaScript | 1234 | 36.0 |
| Rust | 1165 | 33.98 |
| Bash/Shell (all shells) | 1128 | 32.91 |
| Go | 798 | 23.28 |
| C# | 719 | 20.97 |
| C++ | 677 | 19.75 |

## Q15. Which databases, cloud platforms, web frameworks, and IDEs are most frequently used?

DatabasesHaveWorkedWith: 3,675 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| PostgreSQL | 2162 | 58.83 |
| SQLite | 1575 | 42.86 |
| MySQL | 1291 | 35.13 |
| Redis | 1039 | 28.27 |
| Microsoft SQL Server | 1005 | 27.35 |
| MariaDB | 743 | 20.22 |
| MongoDB | 712 | 19.37 |
| Elasticsearch | 537 | 14.61 |
| Oracle | 341 | 9.28 |
| Dynamodb | 330 | 8.98 |

CloudPlatHaveWorkedWith: 3,340 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Docker / Docker Compose | 1988 | 59.52 |
| npm | 1799 | 53.86 |
| pip | 1413 | 42.31 |
| Amazon Web Services (AWS) | 1407 | 42.13 |
| Vite | 951 | 28.47 |
| Homebrew | 892 | 26.71 |
| Kubernetes | 877 | 26.26 |
| Microsoft Azure | 835 | 25.0 |
| Cloudflare | 817 | 24.46 |
| Google Cloud | 816 | 24.43 |

WebFrameworkHaveWorkedWith: 3,092 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Node.js | 1489 | 48.16 |
| React | 1322 | 42.76 |
| Next.js | 706 | 22.83 |
| jQuery | 628 | 20.31 |
| ASP.NET Core | 622 | 20.12 |
| FastAPI | 582 | 18.82 |
| Vue.js | 552 | 17.85 |
| Express | 521 | 16.85 |
| Angular | 515 | 16.66 |
| WordPress | 440 | 14.23 |

DevIDEHaveWorkedWith: 4,074 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Visual Studio Code | 2939 | 72.14 |
| Notepad++ | 1131 | 27.76 |
| Visual Studio | 1106 | 27.15 |
| Vim | 1102 | 27.05 |
| IntelliJ IDEA | 979 | 24.03 |
| Cursor | 631 | 15.49 |
| Android Studio | 618 | 15.17 |
| Neovim | 613 | 15.05 |
| PyCharm | 565 | 13.87 |
| Nano | 495 | 12.15 |

## Q16. What AI tool usage/selection responses are most common?

AISelect: 5,361 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| AI coding assistants or coding agents | 3566 | 66.52 |
| General-purpose AI chat tools | 3337 | 62.25 |
| AI agents or automated workflows | 1401 | 26.13 |
| I don’t use AI tools | 929 | 17.33 |
| Internal AI tools built by my company | 927 | 17.29 |

## Q17. How frequently do respondents report daily AI use?

AIDaily: 3,297 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| 4+ hours/day | 1011 | 30.66 |
| 1-2 hours/day | 850 | 25.78 |
| 2-4 hours/day | 791 | 23.99 |
| <1 hour every day | 412 | 12.5 |
| <1 hour and not every day | 233 | 7.07 |

## Q18. What is the distribution of sentiment toward AI and trust in AI?

AISentiment: 4,368 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Very favorable | 1367 | 31.3 |
| Somewhat favorable | 1354 | 31.0 |
| Neutral | 714 | 16.35 |
| Somewhat unfavorable | 588 | 13.46 |
| Very unfavorable | 291 | 6.66 |
| Not sure | 54 | 1.24 |

AITrust: 4,276 valid responses. Percentages use non-missing respondents in this column.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| I trust it when I can easily verify the output | 2039 | 47.68 |
| I trust it for many tasks, but not important work decisions | 716 | 16.74 |
| I trust it for low-risk work tasks only | 710 | 16.6 |
| I do not trust it for most work tasks | 506 | 11.83 |
| I trust it for many tasks, including important work decisions | 285 | 6.67 |
| Not sure / I do not use AI tools | 20 | 0.47 |

## Q19. What AI tools or use cases are currently used at work most often?

AIWorkCurrentlyUse: 3,336 valid responses. Percentages use non-missing respondents in this column; respondents may select multiple options.

| Value | Count | % of non-missing responses |
| --- | --- | --- |
| Generating code in a familiar area | 2560 | 76.74 |
| Debugging, troubleshooting, or refactoring code | 2314 | 69.36 |
| Answering straightforward technical questions | 2093 | 62.74 |
| Writing or improving tests | 2062 | 61.81 |
| Generating code in an unfamiliar area | 2022 | 60.61 |
| Writing documentation, comments, or knowledge base content | 1816 | 54.44 |
| Answering complex or ambiguous technical questions | 1792 | 53.72 |
| Understanding or onboarding to a new codebase | 1789 | 53.63 |
| Searching, summarizing, or interpreting internal knowledge | 1776 | 53.24 |
| Architecture or technical design exploration | 1729 | 51.83 |

## Q20. Is job satisfaction associated with work experience, employment status, or country?

negligible relationship (r = 0.109, p = 2.9e-15) between JobSat and WorkExp. On average WorkExp moves by 0.550 per unit of JobSat.

| Measure | Result |
| --- | --- |
| n | 5217 |
| test | Pearson & Spearman correlation |
| pearson_r | 0.109 |
| pearson_p | 0.0 |
| spearman_r | 0.122 |
| spearman_p | 0.0 |

JobSat by Employment; complete cases, groups of at least 20, top 12 by sample size. Descriptive comparisons are not causal.

| Employment | n | mean | median |
| --- | --- | --- | --- |
| Employed | 4275 | 6.898 | 7.0 |
| Independent contractor, freelancer, or self-employed | 941 | 7.238 | 8.0 |
| Student | 143 | 6.308 | 7.0 |
| Not employed | 36 | 5.056 | 5.0 |

JobSat by Country; complete cases, groups of at least 20, top 12 by sample size. Descriptive comparisons are not causal.

| Country | n | mean | median |
| --- | --- | --- | --- |
| United States of America | 1127 | 6.908 | 7.0 |
| Germany | 516 | 6.849 | 7.0 |
| United Kingdom of Great Britain and Northern Ireland | 322 | 6.795 | 7.0 |
| India | 281 | 6.559 | 7.0 |
| Canada | 211 | 7.299 | 7.0 |
| France | 189 | 6.772 | 7.0 |
| Italy | 138 | 6.877 | 7.0 |
| Netherlands | 136 | 6.912 | 7.0 |
| Poland | 135 | 6.541 | 7.0 |
| Ukraine | 121 | 6.95 | 7.0 |
| Spain | 120 | 7.175 | 8.0 |
| Australia | 112 | 7.25 | 8.0 |

One-way ANOVA of JobSat across Employment: F = 16.44, p = 2.13e-13, eta² = 0.012. Employment explains 1.2% of the variation in JobSat. Highest mean: Retired (8.38); lowest: Not employed (5.06).

| Measure | Result |
| --- | --- |
| n | 5411 |
| test | One-way ANOVA |
| f_stat | 16.4448 |
| p_value | 0.0 |
| eta_squared | 0.012 |

One-way ANOVA of JobSat across Country: F = 1.83, p = 5.62e-07, eta² = 0.038. Country explains 3.8% of the variation in JobSat. Highest mean: Republic of North Macedonia (9.67); lowest: Albania (0.00).

| Measure | Result |
| --- | --- |
| n | 5127 |
| test | One-way ANOVA |
| f_stat | 1.8281 |
| p_value | 0.0 |
| eta_squared | 0.0375 |

## Q21. How does AI trust or sentiment differ across employment status or professional roles?

AITrust by Employment: within-group percentages, complete-case groups n≥20, eight largest groups at most.

| Employment | I do not trust it for most work tasks | I trust it for low-risk work tasks only | I trust it for many tasks, but not important work decisions | I trust it for many tasks, including important work decisions | I trust it when I can easily verify the output | Not sure / I do not use AI tools |
| --- | --- | --- | --- | --- | --- | --- |
| Employed | 12.361 | 16.25 | 16.979 | 5.764 | 48.403 | 0.243 |
| I prefer not to say | 10.526 | 18.421 | 18.421 | 7.895 | 39.474 | 5.263 |
| Independent contractor, freelancer, or self-employed | 11.205 | 16.469 | 16.808 | 11.375 | 43.633 | 0.509 |
| Not employed | 9.804 | 22.059 | 16.667 | 7.843 | 43.627 | 0.0 |
| Retired | 10.39 | 9.091 | 7.792 | 10.39 | 61.039 | 1.299 |
| Student | 12.621 | 20.388 | 13.592 | 3.56 | 48.544 | 1.294 |

Chi-square test between Employment and AITrust: chi² = 84.67, dof = 25, p = 2.08e-08, Cramér's V = 0.064. The two columns look associated.

| Measure | Result |
| --- | --- |
| n | 4097 |
| test | Chi-square test of independence |
| chi2 | 84.667 |
| p_value | 0.0 |
| dof | 25 |
| cramers_v | 0.0643 |
| expected_below_5_pct | 19.4444 |

AISentiment by Employment: within-group percentages, complete-case groups n≥20, eight largest groups at most.

| Employment | Neutral | Not sure | Somewhat favorable | Somewhat unfavorable | Very favorable | Very unfavorable |
| --- | --- | --- | --- | --- | --- | --- |
| Employed | 16.071 | 0.681 | 31.188 | 14.096 | 31.018 | 6.946 |
| I prefer not to say | 13.889 | 11.111 | 41.667 | 13.889 | 16.667 | 2.778 |
| Independent contractor, freelancer, or self-employed | 14.57 | 1.656 | 26.821 | 9.437 | 42.053 | 5.464 |
| Not employed | 15.942 | 3.382 | 32.85 | 12.56 | 28.019 | 7.246 |
| Retired | 11.111 | 1.235 | 38.272 | 7.407 | 35.802 | 6.173 |
| Student | 23.292 | 2.795 | 31.366 | 19.565 | 15.839 | 7.143 |

Chi-square test between Employment and AISentiment: chi² = 142.57, dof = 25, p = 1.95e-18, Cramér's V = 0.083. The two columns look associated.

| Measure | Result |
| --- | --- |
| n | 4187 |
| test | Chi-square test of independence |
| chi2 | 142.5689 |
| p_value | 0.0 |
| dof | 25 |
| cramers_v | 0.0825 |
| expected_below_5_pct | 16.6667 |

AITrust by Role: within-group percentages, complete-case groups n≥20, eight largest groups at most.

| Role | I do not trust it for most work tasks | I trust it for low-risk work tasks only | I trust it for many tasks, but not important work decisions | I trust it for many tasks, including important work decisions | I trust it when I can easily verify the output | Not sure / I do not use AI tools |
| --- | --- | --- | --- | --- | --- | --- |
| Architect, software or solutions | 12.264 | 13.208 | 16.352 | 6.918 | 50.943 | 0.314 |
| Developer, back-end | 12.207 | 18.06 | 17.559 | 6.02 | 45.652 | 0.502 |
| Developer, desktop or enterprise applications | 13.158 | 18.421 | 12.5 | 3.947 | 51.316 | 0.658 |
| Developer, embedded applications or devices | 6.195 | 23.009 | 15.044 | 6.195 | 49.558 | 0.0 |
| Developer, front-end | 7.801 | 14.184 | 25.532 | 5.674 | 46.809 | 0.0 |
| Developer, full-stack | 12.681 | 16.085 | 16.681 | 7.064 | 47.489 | 0.0 |
| Developer, mobile | 12.931 | 18.103 | 18.966 | 6.034 | 43.966 | 0.0 |
| Student | 11.556 | 22.667 | 16.444 | 3.556 | 43.556 | 2.222 |

Chi-square test between Role and AITrust: chi² = 248.99, dof = 200, p = 0.0105, Cramér's V = 0.111. The two columns look associated. Many expected cells are below 5; interpret this exploratory p-value cautiously.

| Measure | Result |
| --- | --- |
| n | 4008 |
| test | Chi-square test of independence |
| chi2 | 248.9936 |
| p_value | 0.0105 |
| dof | 200 |
| cramers_v | 0.1115 |
| expected_below_5_pct | 53.6585 |

AISentiment by Role: within-group percentages, complete-case groups n≥20, eight largest groups at most.

| Role | Neutral | Not sure | Somewhat favorable | Somewhat unfavorable | Very favorable | Very unfavorable |
| --- | --- | --- | --- | --- | --- | --- |
| Architect, software or solutions | 12.5 | 0.625 | 33.75 | 7.187 | 41.562 | 4.375 |
| Developer, back-end | 17.355 | 0.992 | 29.587 | 15.537 | 28.926 | 7.603 |
| Developer, desktop or enterprise applications | 13.907 | 1.987 | 29.801 | 14.57 | 30.464 | 9.272 |
| Developer, embedded applications or devices | 12.844 | 1.835 | 27.523 | 18.349 | 33.945 | 5.505 |
| Developer, front-end | 13.423 | 1.342 | 34.899 | 12.752 | 29.53 | 8.054 |
| Developer, full-stack | 16.722 | 0.659 | 31.713 | 13.262 | 29.901 | 7.743 |
| Developer, mobile | 14.286 | 2.679 | 33.929 | 11.607 | 31.25 | 6.25 |
| Student | 20.346 | 2.597 | 33.766 | 22.078 | 15.584 | 5.628 |

Chi-square test between Role and AISentiment: chi² = 340.86, dof = 200, p = 2.03e-09, Cramér's V = 0.129. The two columns look associated. Many expected cells are below 5; interpret this exploratory p-value cautiously.

| Measure | Result |
| --- | --- |
| n | 4098 |
| test | Chi-square test of independence |
| chi2 | 340.855 |
| p_value | 0.0 |
| dof | 200 |
| cramers_v | 0.129 |
| expected_below_5_pct | 49.187 |

## Q22. What are the three most important insights from the cleaned dataset?

Largest age group: 25-34 years old — 2,952 respondents (30.8% of valid answers for that question).

Most commonly used language: JavaScript — 2,702 respondents (62.1% of valid answers for that question).

Most common AI trust response: I trust it when I can easily verify the output — 2,039 respondents (47.7% of valid answers for that question).

These are observed associations and sample-specific distributions. Selection bias, missingness and deliberate instructional anomalies limit generalization.
