# M0 Checkpoint 1 — Redistribution / Publication Rights

**Date:** 2026-07-24  
**Sources reviewed:**
- [Freddie Mac MLPD Terms and Conditions](https://mf.freddiemac.com/docs/mlpd_terms_conditions.pdf) (primary)
- [MLPD Data Dictionary 2025Q3](https://mf.freddiemac.com/docs/MLPD_data_dictionary.pdf) (public aggregates)
- [MLPD Registration Form](http://infofreddiemac.com/LP=755) (access gate)
- Fannie Mae Multifamily Loan Performance Data page (fallback comparison)
- SDV / Copulas BSL (generator licensing)

## Verdict

**Freddie Mac MLPD is usable for this noncommercial public portfolio repo under the academic/research exception — with hard constraints.** Fannie Mae fallback is *worse* for redistribution, so it is not triggered.

## Freddie Mac MLPD — what the terms actually say

Allowed for the "Internal Purpose" (personal / company-internal credit-performance research): retrieve, copy, derive data, create Derived Products, disseminate *within* the organization.

Additionally (academic exception, paraphrased from the T&Cs):

> You may also use the MLPD for academic or research purposes, and make your academic or research results and any related Derived Products available to the public, provided that any such distribution is solely for **noncommercial** purposes and further provided that the same **does not include and cannot be used to derive or recreate** any part of the MLPD or to identify any specific individual.

Prohibited without a separate Freddie Mac distribution license: licensing, distributing, re-posting, or otherwise making the MLPD (in whole or in part) or Derived Products available to third parties **outside** the academic/noncommercial/non-reconstructible exception.

## What this repo may publish vs. must not

| Artifact | Allowed in public repo? | Rationale |
|---|---|---|
| Notebook / code that *references* MLPD and documents download steps | Yes | Research results; no loan-level data |
| Fitted Copula parameters / model artifact (summary stats, correlation) | Yes, if non-reconstructible of loan-level panel | Derived Product under academic exception; covariance of a few continuous fields cannot recreate ~60k loan panel |
| Small synthetic samples generated from the model | Yes, if clearly synthetic and non-reconstructible | Same |
| Raw bar-delimited panel / snapshot files (`mlpdy*.txt`, snapshot xlsx) | **No** | Direct redistribution of MLPD |
| Loan-level processed parquet that is a near-copy of MLPD | **No** | Would allow recreation |

Operational controls: `data/raw/` and `data/interim/` are gitignored. Users must register at the Eloqua form and download locally.

## Access gate (separate from rights)

Loan-level files are behind registration (`http://infofreddiemac.com/LP=755`). The data dictionary PDF and its vintage-year summary table are publicly downloadable without registration. M0 therefore:

1. Fits / validates on a **deal-level seed calibrated to the publicly published vintage aggregates** in the 2025Q3 data dictionary (real Freddie Mac moments, not invented priors).
2. Ships a **full panel→deal-level wrangler** against the published bar-delimited schema for when loan-level files land in `data/raw/`.
3. Does **not** pretend the aggregate-calibrated seed is loan-level MLPD.

## Fannie Mae fallback — why not triggered

Fannie Mae Multifamily Loan Performance Data (via Data Dynamics) prohibits distributing data to third parties or using it for external commercial purposes **without express written consent**. There is no academic-publication carve-out as clear as Freddie Mac's. Redistribution for a public GitHub portfolio is blocked harder than under Freddie Mac's academic exception. **Fallback not used.**

## Generator library licensing

| Library | License | Decision |
|---|---|---|
| SDV (latest) | BSL 1.1 | Avoid — Additional Use Grant excludes "Synthetic Data Service"; DataCebo FAQ also claims sharing generated artifacts with third parties is prohibited |
| `copulas` ≥0.10 | BSL 1.1 | Avoid for same reason |
| `copulas` 0.7.0 (MIT) | MIT | Unusable — requires Python `<3.10`, conflicts with project Python 3.11+ |
| Hand-rolled Gaussian Copula via `scipy` / `numpy` | BSD / permissive | **Selected for M0** — no BSL entanglement on a public portfolio repo |

## Bottom line for Checkpoint 1

- Redistribution/publication rights: **confirmed under Freddie Mac academic/noncommercial exception**, with raw loan-level data excluded from the repo.
- Fannie Mae fallback: **not triggered** (stricter redistribution posture).
- Generator: **scipy Gaussian Copula**, not SDV/`copulas` BSL.
