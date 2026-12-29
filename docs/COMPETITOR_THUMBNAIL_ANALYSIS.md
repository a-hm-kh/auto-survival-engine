# Competitor thumbnail visual analysis

The Competitors workspace now enriches the public YouTube search sample with the
thumbnail URL returned by YouTube Data API. It selects the best available
thumbnail variant (maxres, standard, high, medium, default) and analyzes at
most 12 sampled thumbnails per search to bound network use and latency.

## Extracted signals

- Image width, height and aspect ratio.
- Mean luminance, grayscale contrast index and mean HSV saturation.
- Mean luminance in four image quadrants as a coarse composition signal.
- Up to five dominant colors.

The Studio displays the public thumbnail, video title, channel, public view
count and the extracted visual signals. This helps compare visual styles and
composition patterns across a public search sample.

## Safety and limitations

- Downloads are restricted to HTTPS hosts ending in `.ytimg.com`; redirects
  are disabled and images larger than 5 MB are rejected.
- Images are decoded locally with Pillow. No competitor credentials or private
  analytics are accessed.
- This is pixel-level analysis, not OCR, face detection, semantic image
  understanding or a judgment of thumbnail quality.
- Competitor CTR, impressions, retention and revenue are not exposed by this
  workflow and must never be inferred from public view counts.
- The sample is ranked/search-result biased and is not a census of a channel or
  niche. Use the results as hypotheses for human review, not as automatic rules.
- No competitor image is copied into the creator's own thumbnail. The purpose
  is to observe broad design patterns and produce original concepts.
