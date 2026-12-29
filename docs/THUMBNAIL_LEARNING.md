# Thumbnail learning and evidence safeguards

The thumbnail-learning ledger records which generated variant was manually applied to
each owned video, then imports daily reach-report CSV rows from YouTube Reporting API.
The studio can now create the `channel_reach_basic_a1` reporting job, list available
reports, download their CSV files and import them automatically. The daily background
worker repeats this process while the studio is running. Manual CSV import remains
available as a fallback.

## Supported report fields

The importer expects the official channel reach report columns:
- `video_id`
- `date`
- `video_thumbnail_impressions`
- `video_thumbnail_impressions_ctr`

YouTube Reporting API reach reports are bulk, asynchronously generated daily reports.
They are distinct from the targeted YouTube Analytics API. See Google's
[Reporting API overview](https://developers.google.com/youtube/reporting/) and
[revision history](https://developers.google.com/youtube/reporting/revision_history).

## Safety and interpretation

- Variant-to-video association is recorded only after the owner applies a thumbnail.
- Imported daily rows are upserted by video and report date. Report IDs are persisted to skip already-imported downloads.
- Thumbnail application history is retained; report days on which a new thumbnail was applied are excluded from variant comparisons because that day's impressions may contain mixed exposure.
- CTR is normalized to a 0–1 ratio (accepting either ratio-form or percentage-form CSV values) and aggregated as impressions-weighted CTR, not a simple average of daily percentages.
- A variant is marked as having a minimum sample only after both 5,000 impressions and
  three distinct videos by default.
- These are descriptive comparisons, not randomized A/B tests. Topic, title, traffic
  source, audience and video age can confound results.
- The module never changes a published thumbnail and never auto-selects or auto-applies
  a winner. Human review remains mandatory.
- Data is stored in `private_data/thumbnail_learning.sqlite3`, outside the static workspace.
