---
license: other
license_name: upstream-terms-preserved
license_link: LICENSE.md
task_categories:
- tabular-classification
configs:
- config_name: default
  data_files:
  - split: train
    path: extract/public/train.csv
  - split: validation
    path: extract/public/eval.csv
  - split: test
    path: extract/private/holdout.csv
---

<!-- dataset-factory:links -->
**Dataset Factory · v-76a7f3596fde4d9b**

[Dataset website](https://earino.github.io/factory-ontario-spill-consequence/versions/v-76a7f3596fde4d9b/) · [GitHub release](https://github.com/earino/factory-ontario-spill-consequence/releases/tag/v-76a7f3596fde4d9b) · [Hugging Face](https://huggingface.co/datasets/earino/factory-ontario-spill-consequence/tree/v-76a7f3596fde4d9b) · [Catalogue](https://earino.github.io/dataset-factory-site/)

Artifact: bf8de4b465eb539b602b1fd8299f6a2e39c0eb183bb9b69b53c5f1f360076378
<!-- /dataset-factory:links -->

# Will a reported Ontario spill be assessed as a moderate-or-worse health/environmental consequence?

Will a spill reported to Ontario's Spills Action Centre be assessed as having a moderate-or-worse health/environmental consequence?

Derived from Government of Ontario — Ministry of the Environment, Conservation and Parks (Spills Action Centre). This is not its official product.

Prediction time: At the initial spill report, using Date Reported and Time Reported and initial-report attributes; the post-report Health/Environment Consequence, Environmental Impact, and any outcome-derived fields are not inputs.

Evaluation scope: `retrospective_research`. Public validation is development data. The downloadable labeled holdout is public; it is not cryptographically sealed. No final holdout benchmark score is claimed.

## Measured baseline

The existing runner was used unchanged on public validation. See `evaluation.json` for rows, controls, per-year results and limitations.

```json
{
  "full_model": {
    "auc": 0.7755141508215783,
    "brier": 0.03322744171228019
  },
  "majority_prior": {
    "auc": 0.5,
    "brier": 0.034106716859310195
  },
  "calendar_identity": {
    "auc": 0.4918905218954407,
    "brier": 0.0342037062974498
  }
}
```

## Limitations

- Only 2023-2025 use the current Low/Moderate/Not Anticipated consequence field; the 2003-2022 file has a different, narrower schema and is excluded.
- The 2022 metadata still describes Environmental Impact as Confirmed/Possible/Not Anticipated and Health/Environmental Consequence as a 0-6 scale; the 2023-2025 files instead use Low/Moderate/Not Anticipated, so the label mapping relies on observed values and the publisher has not updated the metadata.
- The consequence is an SAC assessment, not an independent audit; assessor judgment and reporting practice may vary by region and year.
- The files are a current-vintage snapshot of completed reports; fields may be revised after the fact, and the dataset does not prove what was known at the exact report instant.
- Location is municipality-only and has no coordinates, limiting spatial features and any fine-grained exposure analysis.
- Possible duplicate or overlapping reports exist; deduplicate by Reference Number. The 2023 resource page lists a data range through 2024, so assign records by Date Reported, not by file name.
- The positive class is likely a minority; class imbalance should be reported and controlled with majority and sector/source baselines.
- OGL-Ontario does not grant rights to personal information or third-party content; the selected fields avoid personal identifiers, but the licence is not a CC0 or public-domain dedication.
- Only three annual splits are available; the 2025 holdout has no future-year external validation.
- Only the 2023-2025 annual files are in scope; the 2003-2022 schema is excluded.
- Publisher metadata still describes an older consequence scale; observed 2023-2025 values are used, but the metadata has not been updated.
- Health/Environment Consequence is a post-report SAC assessment, not an independent audit; assessor and regional practice may vary.
- Current-vintage completed reports may be revised; no full-row availability ledger proves what was known at the exact report instant.
- No publication date, closure date, or assessor lag is available; timing.observations is empty rather than invented.
- Municipality is the only location field; there are no coordinates for fine-grained exposure analysis.
- Amount units are mixed and retained as text; no unit conversion is attempted.
- Unknown/N/A and unrecognized consequence values are excluded from the labeled cohort and never mapped to 0.
- Class imbalance is likely; no label-derived group rates or auxiliary evaluation files are shipped.
- Persistence is not applicable because spill reports are independent events.
- No uncertainty interval; observed differences do not establish universal headroom

## Loading and reproduction

Verify all downloaded files with `verify_dataset.py`. CSV splits live under `extract/`; `meta.json` declares the target and identifiers. `MANIFEST.json` binds data, source snapshot, code and measured evidence.

To reconstruct without network source drift, extract `source-snapshot.tar.gz` into a new cache directory, install `reproduction/requirements.txt` in an isolated Python environment, then run `python reproduction/dataset_run.py --output NEW_EMPTY_DIRECTORY --source-cache CACHE_DIRECTORY`. Compare the qualification artifact digest with this manifest. This performs full validation and baseline evaluation and may need worker resources.

See `LICENSE.md` for source terms and preserved attribution.
