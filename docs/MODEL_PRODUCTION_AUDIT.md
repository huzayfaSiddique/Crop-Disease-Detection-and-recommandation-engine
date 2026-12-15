# CropTriage v2 production model audit

## Verdict

**Use v2 for controlled HCI evaluation only.** Full-photo Auto accepted 14 of 35 original inputs (40.0%) and matched 9 of 13 scoreable accepts (69.2%). Three of 24 known supported leaves (12.5%) received a confident match for a different crop, and 10 of 24 (41.7%) were rejected. The exported training-pipeline metrics record 96.7% accuracy on that pipeline's test split. Independence from training sources and diagnostic ground truth could not be confirmed for the repository photos.

| Originals, 35 inputs | Full photo · Auto | Full photo · crop selected | Closer view · crop selected |
|---|---:|---:|---:|
| Accepted | 14/35 (40.0%) | 11/35 (31.4%) | 12/35 (34.3%) |
| Correct among scoreable accepts | 9/13 (69.2%) | 9/10 (90.0%) | 10/11 (90.9%) |
| Exact correct among all disease/healthy-labeled supported leaves | 9/22 | 9/22 | 10/22 |
| Cross-crop false accepts among known supported leaves | 3/24 | 0/24 | 0/24 |
| False rejects among known supported leaves | 10/24 | 13/24 | 12/24 |
| Known out-of-scope photos rejected | 10/10 | 10/10 | 10/10 |

The 35 inputs comprise 28 stress-folder photos and seven pilot images. Twenty-two supported leaves have condition labels, two identify only the crop, ten inputs are out of scope, and one damaged-leaf photo is unlabeled. Scoreable accepts include clearly wrong-crop calls even when the condition is unknown. They exclude a crop-only accept that cannot be graded for disease. The label map treats the filename's tomato early or late blight as the bundle's broad Tomato Leaf Blight class for this audit. Six bundled mobile photos duplicate audit photos byte for byte and are counted once.

The eight fixtures added by upstream commit `2c1dfb3` matched their filename labels in all three scan modes. They accounted for eight of the nine exact Auto matches. The original 27 inputs still produced one correct match among five scoreable Auto accepts. The added examples improve coverage for classes such as Chilli White Spot and add no independently verified field benchmark.

Eleven app graphics and model plots were measured separately as negative controls. Before upload validation, Auto accepted seven of those 11 as Wheat Brown Rust at approximately 97.5%. Each of the seven was an icon with an alpha channel and a uniform black RGB image. With the new uniform-input check, all 11 controls were either declined at upload or rejected by the classifier. The control set is small and includes seven examples that reduce to the same RGB image.

## What fails

| Example | Full-photo Auto result | Margin vs. second class | OOD class score |
|---|---|---:|---:|
| Chilli leaf | Tomato Septoria Leaf Spot at 98.34% | 97.36 pp | 0.37% |
| Citrus canker foliage | Healthy Wheat at 98.24% | 97.40 pp | 0.23% |
| Potato early blight | Tomato Septoria Leaf Spot at 97.04% | 94.17 pp | 0.07% |
| Tomato late blight | Tomato Septoria Leaf Spot at 90.92% | 86.18 pp | 2.16% |

The first three are crop errors. The fourth is a within-crop error and persisted across scan modes. The first two predictions had entropy of 0.104 and 0.115 nats, respectively. The model strongly favored the wrong crop, so those errors are more than a near tie or a rounding issue. Some valid leaves also drew nearly all the probability mass into the out-of-scope class. Lab-to-field domain shift, backgrounds, scale, and framing are plausible explanations. Individual training biases and the image regions that drove these calls remain unverified.

The closer view rescued the first internet Septoria photo at 95.1% and retained all nine correct full-photo matches. Across 336 perturbed inputs from 24 known leaves, closer view produced 128 exact matches and 13 incorrect accepts. Crop-selected full photo produced 131 exact matches and 17 incorrect accepts. The closer view introduced incorrect accepts for off-center Wheat Yellow Rust and highly compressed Citrus Greening. Keep closer view as a user-initiated recovery step. Cropping the center can omit useful symptoms.

### Camera perturbations

| Variant | Auto exact correct out of 22 | Auto wrong accepts out of 24 | Crop-selected closer view exact correct out of 22 |
|---|---:|---:|---:|
| Original | 9 | 4 | 10 |
| Brightness −35% | 10 | 6 | 11 |
| Brightness +35% | 10 | 5 | 10 |
| Gaussian blur | 10 | 3 | 8 |
| Motion blur | 9 | 3 | 8 |
| Physical rotation 90° / 180° / 270° | 11 / 10 / 9 | 4 / 4 / 6 | 10 / 9 / 9 |
| EXIF 90° / 180° / 270° | 9 / 9 / 9 | 4 / 4 / 4 | 10 / 10 / 10 |
| JPEG quality 30 / 60 | 7 / 10 | 4 / 4 | 7 / 9 |
| Off-center top-left / bottom-right | 9 / 9 | 3 / 5 | 9 / 8 |

The Auto mean top score increased from 88.9% to 92.5% after darkening as wrong accepts rose from four to six. JPEG quality 30 increased the mean to 90.1% while exact correct accepts fell from nine to seven. EXIF experiments stored rotated JPEG pixels with orientation tags that restore the original display direction. Physical rotations had no such tags. Transformed inputs are repeated views of the same leaves and should stay grouped when calculating uncertainty or confidence intervals.

## Thresholds, upload behavior, and quick wins

- **Keep the current acceptance threshold.** On the original Auto photos, thresholds 0.70, 0.75, 0.80, 0.85, 0.90, and 0.95 accepted 15, 14, 14, 14, 13, and 12 inputs. Cross-crop errors were 4, 3, 3, 3, 3, and 3. Margins of 0.15 or 0.30 and entropy caps of 0.75 or 1.0 nats made no difference at 0.80. An extreme 0.10-nat cap reduced Auto to nine accepts and removed the wrong calls in this small set. Its behavior on an independent calibration set is unknown.
- **Encourage a known crop.** The existing crop check removed all three original Auto crop errors and all 42 Auto crop errors across the 336 perturbed inputs, with no loss of exact correct decisions in this set. It added abstentions and left within-crop errors. Review now explains the benefit and field guides carry the crop into the scan. Auto stays available when users do not know the crop. The selected crop used for graphics and generic non-leaves is Tomato, so crop selection should not be read as a general OOD safeguard.
- **Decline uniform RGB inputs before inference.** Upload validation returns HTTP 422 with a distinct reason when all three channels are spatially constant, including images whose apparent detail only exists in alpha. The app asks for a different photo and retains it for review. This exact check stopped the seven false positives without excluding any labeled leaf in the audit. The existing preprocessing and model weights are unmodified. Nonuniform RGBA images still reach inference.
- **Retain retake guidance for blur and exposure.** The perturbations changed decisions in both directions. The audit did not establish blur or luminance limits suitable for blocking uploads, so no such gate was added.
- **Reliability.** The upload probes cover corrupt JPEG, plain text, excessive dimensions and bytes, MIME mismatch, lossless WebP, RGB PNG, RGBA PNG, alpha-only artwork, and a physically rotated portrait JPEG with a corrective EXIF tag. All 10 probes returned their expected HTTP status in both runs. The reference scorer and API agreed on all 1,146 scan requests in the full audit and all 138 requests sent over local HTTP. On a Windows CPU with two Torch threads, local HTTP median / p95 was 74 / 108 ms for Auto, 68 / 112 ms for crop-selected full photo, and 118 / 175 ms for closer view. These are warm, single-request timings on 35 originals per mode.

## Model v3 release checklist

1. **Build a held-out field benchmark first.** Collect expert-labeled images for all 15 leaf classes across farms, devices, cultivars, weather, disease stages, and leaf backgrounds. Split by farm, plant, collection session, and image family. Hold the final benchmark out of training and threshold selection.
2. **Add realistic negatives.** Collect unsupported crops, unsupported conditions on the five crops, fruit, soil, hands, several leaves in one frame, and phone screenshots. Track hard negatives separately by type and monitor confident wrong-crop and wrong-condition accepts.
3. **Balance and augment.** Balance crops and conditions, including rare diseases and healthy examples. Preserve color and lesion detail while augmenting shadows, framing, occlusion, orientation, motion blur, and JPEG compression.
4. **Calibrate using a separate field split.** Fit temperature scaling and evaluate reliability diagrams and accepted-risk versus coverage by crop. Calibration can change scores and abstentions. It cannot repair wrong class ranking. Choose acceptance and OOD policy against explicit risk and recall targets before opening the held-out test set.
5. **Keep the HCI release gate.** Measure coverage, selective accuracy, wrong-crop and wrong-condition rates, OOD false accepts, and latency per crop. Repeat on representative Android devices. Keep inspection-only language until independently labeled field testing supports the proposed use.

## Reproduce and inspect

From the repository root on Windows:

```powershell
$env:OMP_NUM_THREADS = '2'
.\.venv\Scripts\python.exe -m pytest -q backend\tests
.\.venv\Scripts\python.exe dataset_pipeline\scripts\audit_production_model.py
.\.venv\Scripts\python.exe dataset_pipeline\scripts\audit_production_model.py --originals-only --api-url http://127.0.0.1:8000 --output-dir mobile/.expo/model-audit-http
```

The default runner invokes the reference inference function and exercises the real FastAPI app through TestClient, including the model load and multipart route. The optional HTTP run sends requests to the running API. The output includes unrounded top scores, top-two margin, entropy over all 16 classes, out-of-scope softmax score, both closer-view score summaries, returned triage or upload rejection, and predicted-versus-expected decisions. The OOD score is the model's rejection-class probability.

- [Per-image predictions and API parity](model-audit/predictions.csv)
- [Threshold and secondary gate sweep](model-audit/threshold_sweep.csv)
- [Run summary, latency, and upload probes](model-audit/summary.json)
- [Exported training-pipeline metrics](../dataset_pipeline/models/v2_five_crops_plus_ood/metrics.json)
