# CropTriage

CropTriage is an academic Human–Computer Interaction project for growers who want to check a crop leaf for signs of disease. The design question is whether someone can take a useful photo, understand a possible result, and decide what to do when the system is uncertain.

**The mobile demo runs today in mock mode.** You can take or choose a photo, preview or replace it, cancel analysis, retry a failed scan, and browse the disease library by crop. Results are labelled as simulated and follow a repeatable scenario. Your demo photo stays on your device. Physical Android verification and live five-crop inference through the API are pending.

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
    API -.->|Five-crop integration pending| Model[Trained model]
    Model -.->|Class scores| API
    API -->|JSON result or error| App
```

| Folder | What it contains |
|---|---|
| `mobile/` | React Native, Expo, TypeScript and Expo Router app. Screens handle interaction. Services select mock or live data. |
| `backend/` | Python FastAPI routes, image validation, model loading, confidence rules and API tests. |
| `ml/` | Older tomato pilot labels, disease profiles and example images. |
| `dataset_pipeline/` | Data preparation, training notebook, reference inference script and exported five-crop MobileNetV3 model. |
| `docs/` | Academic HCI proposal, study material and system plans. See also the [team handoff](TEAMMATE_HANDOFF.md) and [project timeline](PROJECT_TIMELINE.md). |

**Live integration is pending.** The trained model is present in `dataset_pipeline/models/v2_five_crops_plus_ood/`. FastAPI still expects absent tomato pilot weights under `ml/weights/` and uses the pilot's ten labels, image cropping and confidence rules. The five-crop reference pads the image and declines a prediction if the out-of-scope class wins or the highest score is below 0.80. The backend owner needs to align these behaviors, tests and disease profiles before accepting a live scan.

The mobile client checks `GET /api/health` for a loaded model and the 16 expected labels in order. It then sends one JPEG, PNG or WebP up to 10 MiB as multipart field `file` to `POST /api/predict`. `GET /api/diseases` and `GET /api/diseases/{class_name}` supply library data. Once the backend is ready, set `EXPO_PUBLIC_PREDICTION_MODE=live` and `EXPO_PUBLIC_API_URL` in `mobile/.env.local`, then restart Expo. On a phone, use the computer's reachable address. The mobile guide includes the backend startup command and separate browser and Android settings. [Live setup](mobile/README.md#connect-a-compatible-backend-later)

## Checks and remaining evaluation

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

Browser walkthroughs have exercised the scan, refusal, retry, and library flows. Service tests use fixtures. The next checks are native camera permissions, orientation, system Back and accessibility on a physical Android phone, followed by a real upload through a compatible backend. For the HCI evaluation, ask a participant to explain an uncertain result and choose their next action. The bundled photographs are repository evaluation samples. Their individual redistribution rights still need confirmation before public release.
