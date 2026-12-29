# Thumbnail strategy and experiment planning

The Studio's **Build experiment strategy** action combines owned-channel reach
evidence with the latest public competitor visual sample.

## What it does

- Uses weighted CTR summaries already imported from the user's YouTube
  Reporting API reach reports.
- Only reports a highest-observed variant when at least two variants meet the
  configured minimum evidence thresholds in the learning summary.
- Summarizes competitor thumbnail luminance, contrast and recurring dominant
  colors as descriptive reference signals.
- Returns a conservative manual experiment protocol: change one variable at a
  time, record the applied variant, wait for adequate impressions, review and
  retain the ability to roll back.

## What it does not do

- It does not automatically upload, select or replace a thumbnail.
- It does not treat public views as CTR or infer competitor internal analytics.
- It does not claim that a design feature caused better performance.
- It does not automate YouTube Studio's native Test & Compare or claim that
  this feature is accessible through a public API.

Observed CTR differences across separate videos can be confounded by topic,
title, audience, traffic source, seasonality and video age. Use this output to
form hypotheses and plan controlled manual tests, not as causal proof.
