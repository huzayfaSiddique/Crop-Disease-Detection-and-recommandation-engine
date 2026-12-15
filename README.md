# CropTriage

CropTriage is an academic Human–Computer Interaction project for growers who want to check a crop leaf for signs of disease. The design question is whether someone can take a useful photo, understand a possible result, and decide what to do when the system is uncertain.

**Live mode** sends the selected photo to FastAPI only after you press **Analyze leaf**. The default **mock mode** shows labelled simulations and keeps the photo on your device. Choose a crop only to browse its library. Physical Android verification is pending.

## Run the live model on Linux

From the repository root, use Python 3.12 with venv support. Install the CPU pair first to avoid downloading GPU packages. No separate model download is needed.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0 torchvision==0.21.0
python -m pip install -r backend/requirements.txt
OMP_NUM_THREADS=2 python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Leave the server running on your private network. In a second terminal at the repository root:

```sh
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -F 'file=@ml/data/sample_images/septoria_leaf_spot.jpg' http://127.0.0.1:8000/api/predict
```

Check for `ONLINE`, `model_loaded: true` and 16 ordered classes. Compare `predicted_class`, `confidence` and `triage_level` with the reference (its default directory is v1, so always specify v2):

```sh
OMP_NUM_THREADS=2 .venv/bin/python dataset_pipeline/scripts/predict_five_crops.py ml/data/sample_images/septoria_leaf_spot.jpg --model-dir dataset_pipeline/models/v2_five_crops_plus_ood
```

On Linux with the CPU build above, `septoria_leaf_spot.jpg` returned `Tomato___Septoria_Leaf_Spot`, `0.9956`, accepted (`HIGH`). Expo shows **99.6%**. For a refusal, choose `dataset_pipeline/data/internet_stress_test_20/20_ood_hotdog.jpg` and expect **Try again in better lighting**.

Start Expo with Node 24 and npm:

```sh
cd mobile
npm ci
EXPO_PUBLIC_PREDICTION_MODE=live EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npm run web -- --port 3000 --clear
```

Open `http://localhost:3000`, choose that same photo from the gallery and press **Analyze leaf**. For Android, stop Expo, keep FastAPI running, and connect both devices to the same private Wi-Fi. In `mobile/`, replace the example IP with the computer's Wi-Fi IPv4 address from `ip -4 addr`:

```sh
WIFI_IP=192.168.1.25
EXPO_PUBLIC_PREDICTION_MODE=live EXPO_PUBLIC_API_URL=http://$WIFI_IP:8000 npm start -- --lan --clear
```

Open `http://192.168.1.25:8000/api/health` on the phone using your actual IP, then scan the Metro QR code with Expo Go for SDK 58. See [mobile setup](mobile/README.md#live-scans-on-linux).

## Run the demo

Use Node.js 24.3 or newer in the 24.x series and npm. From the repository root, install the mobile dependencies using the lockfile:

```sh
cd mobile
npm ci
```

**In a browser**, run `npm run web` and open the local address printed by Expo. Select **Choose from gallery** and pick `mobile/assets/leaf-example.jpg` from the checkout. Press **Analyze leaf**. The default demonstration shows a possible tomato Septoria leaf spot result. Open the disease details, then return Home and tap **Wheat** to see a crop-filtered library.

**On Android**, install Expo Go for SDK 58, connect the phone and computer to the same private Wi-Fi, and run `npm start -- --lan` from `mobile/`. Scan the terminal QR code in Expo Go. Press `r` in the terminal to reload or `Ctrl+C` to stop. If the phone cannot connect, open `http://COMPUTER_WIFI_IP:8081/status` on the phone using the address and port printed by Expo. A reachable Metro server returns `packager-status:running`. [Expo Go for Android](https://expo.dev/go?sdkVersion=58&platform=android&device=true) · [Mobile guide and troubleshooting](mobile/README.md)

**To change the outcome**, stop Expo and restart it with a scenario. For example, from `mobile/` on Linux:

```sh
EXPO_PUBLIC_MOCK_SCENARIO=low-confidence npm run web -- --clear
```

This time the same image produces an uncertainty message and offers another photo. Use `healthy` for a healthy result or `network` to try recovery with **Retry analysis**. The mobile guide lists every scenario. The demo requires only the mobile dependencies.

## Crops and model scope

| Crop | Disease classes in the five-crop model |
|---|---|
| Chilli | White Spot |
| Citrus | Black Spot, Canker, Greening |
| Potato | Early Blight, Late Blight |
| Tomato | Leaf Blight, Septoria Leaf Spot |
| Wheat | Brown Rust, Yellow Rust |

The model classifies the whole image. Its 16 outputs cover these ten disease classes, one healthy class per crop, and one shared class for a non-leaf or unsupported input. A grower can go straight to the camera or gallery because a prediction includes both crop and condition. Tapping a crop on Home filters the library. Entries identify where educational information is still missing.

## How the parts fit together

```mermaid
flowchart LR
    App[Mobile app] -->|Mock mode| Demo[Local scenario]
    Demo -->|Sample result| App
    App -->|Live mode: health check, then photo| API[FastAPI on the computer]
    API -->|Original image| Model[v2 TorchScript]
    Model -->|Class scores and decision| API
    API -->|JSON result or error| App
```

| Folder | What it contains |
|---|---|
| `mobile/` | React Native, Expo, TypeScript and Expo Router app. Screens handle interaction. Services select mock or live data. |
| `backend/` | Python FastAPI routes, image validation, model loading, confidence rules and API tests. |
| `ml/` | Older tomato pilot labels, disease profiles and example images. |
| `dataset_pipeline/` | Data preparation, training notebook, reference inference script and exported five-crop MobileNetV3 model. |
| `docs/` | Academic HCI proposal, study material and system plans. See also the [team handoff](TEAMMATE_HANDOFF.md) and [project timeline](PROJECT_TIMELINE.md). |

FastAPI loads `dataset_pipeline/models/v2_five_crops_plus_ood/` once per worker through `dataset_pipeline/scripts/predict_five_crops.py`. The reference applies EXIF orientation, RGB conversion, gray square padding, 224×224 resizing and configured normalization. An out-of-scope winner or score below 0.80 is always `UNCERTAIN`, even if the displayed score rounds up. The raw label is diagnostic metadata. Accepted scores below 0.85 prompt extra symptom verification. A high score is not a confirmed diagnosis.

The client checks `GET /api/health` before sending one JPEG, PNG or WebP (10 MiB, 8192 pixels per side maximum) as multipart field `file` to `POST /api/predict`. Missing weights leave health available with `model_loaded: false`; check the server log and restart after restoring the bundle. `GET /api/diseases` lists ten conditions. `GET /api/diseases/{class_name}` returns 404 when no matching profile exists. Only Tomato Septoria Leaf Spot and healthy Tomato match the older educational data. The API omits remedy lists rather than treating pilot advice as approved treatment.

## Checks and remaining evaluation

From the repository root, run controlled fixtures and real-model parity separately:

```sh
OMP_NUM_THREADS=2 .venv/bin/python -m pytest -q backend/tests/test_health.py backend/tests/test_predict.py
OMP_NUM_THREADS=2 .venv/bin/python -m pytest -q backend/tests/test_real_model.py
```

Run the following from `mobile/`:

```sh
npm run typecheck
npm run lint
npm test
npx expo install --check
npx expo-doctor
npm run bundle:android
npx expo export --platform web --output-dir .expo/web-export
```

The reference, running API and live Expo web app agreed on 27 repository samples (six accepted, 21 rejected). **Agreement is not accuracy.** For example, v2 accepted `13_chilli_leaf.jpg` as Tomato Septoria and `11_citrus_canker_foliage.jpg` as healthy Wheat. Review these results with the model team before field use.

Mobile service tests use fixtures. Verify native camera permissions, orientation, system Back, live uploads and accessibility on a physical Android phone. For the HCI evaluation, ask a participant to explain an uncertain result and choose their next action. The bundled photographs are repository evaluation samples. Their individual redistribution rights still need confirmation before public release.
