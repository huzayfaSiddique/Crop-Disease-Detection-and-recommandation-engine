# CropTriage mobile

CropTriage helps growers examine one leaf from Chilli, Citrus, Potato, Tomato or Wheat. Start with **Choose a photo**. Native apps and touch browsers also offer **Take a photo**. The crop library is a separate reference for the crops and conditions the model recognizes.

Use **Scan**, **Crops**, and **Tips** to move between the scanner, crop explorer, and photo guide. On desktop web, drop a supported photo into the upload area or open the file picker. CropTriage keeps scan photos in the active session.

In Review, choose **Crop photo** to move or resize the frame before analysis. For larger images, choose a maximum output size of 800 or 1,600 pixels on the longest side. **Use cropped photo** prepares the image on your device. **Analyze leaf** sends that image to the live scan service. Use **Use original photo** in Review to restore the original.

Use **Try a sample photo** on Scan to open a bundled photo for any of the five crops. The crop is preselected in Review. In Live mode, the Tomato sample returns a possible Septoria Leaf Spot match at about 99.6% on the full-photo scan. Other sample results can be inconclusive.

For Windows PowerShell setup, verification photos, and the HCI walkthrough, see [Run the live app on Windows](../README.md#run-the-live-app-on-windows).

## Try the app on Linux and Android

Use Node 24 LTS (24.3 or newer within 24.x), npm and Expo Go for SDK 58. Put the computer and phone on the same private Wi-Fi. From the repository root:

~~~sh
cd mobile
npm ci
npm start -- --lan
~~~

Open Expo Go on Android and use its QR scanner on the terminal code. Keep Metro running. Press **r** to reload and **Ctrl+C** to stop. Use the [official SDK 58 Android download](https://expo.dev/go?sdkVersion=58&platform=android&device=true). The camera permission for reading Expo's QR code belongs to the Expo Go host.

| Task | Command from mobile/ |
|---|---|
| Normal start | npm start |
| Browser preview | npm run web |
| Clear Metro cache and start on Wi-Fi | npm start -- --lan --clear |
| See the configured SDK | npx expo config --type public |
| Dependency check | npx expo install --check |
| Project health | npx expo-doctor |
| Types, lint and service tests | npm run typecheck && npm run lint && npm test |
| Bundle for Android | npm run bundle:android |
| Export browser app | npx expo export --platform web --output-dir .expo/web-export |

For a connection timeout, open the LAN address printed by Metro in the phone browser using HTTP and /status. A working path returns packager-status:running. Use a private hotspot if the current Wi-Fi isolates devices. On a computer with several active network interfaces, set REACT_NATIVE_PACKAGER_HOSTNAME to the computer's Wi-Fi address for the start command. If LAN access is unavailable, Expo's optional tunnel is started with npm start -- --tunnel. It needs internet and may prompt for tunnel tooling. The API has a separate address. On USB with authorized Android platform-tools, adb reverse tcp:8081 tcp:8081 supports a localhost Metro connection. See [Expo's connectivity guide](https://docs.expo.dev/troubleshooting/development-server-connection/).

## Take a photo and review a scan

**Take a photo** requests camera access on a native device. **Choose a photo** opens the system picker. Use a JPEG, PNG or WebP up to 10 MiB. Preview keeps the whole image visible and waits for successful decoding. Cancelling a replacement preserves the current photo. Unsupported formats, including HEIC, require selecting or exporting a supported image.

The native picker supplies a temporary URI. The browser supplies a File and a temporary display URL. The app checks size and file signature and sends the original photo when you start analysis. Cancel returns to preview, and a network failure offers retry with the same image. Selected photos are session state. Going home clears the selection; browser display URLs are released on replacement or clearing. Native cache files are managed by the picker and operating system.

If the model finds no clear match, **Try a closer view** keeps the current photo and outlines the center. Select the known crop and press **Analyze closer view**. The server checks two nested views of the original photo. If the two views disagree or match a different crop, the result stays inconclusive.

## Simulated demonstration

The default is mock mode. Results say **Demonstration · simulated result**. The chosen image displays on the screen, while the configured scenario supplies a deterministic response. Mock mode sends no photo to a server.

For a one-session scenario, stop Metro and run, for example:

~~~sh
EXPO_PUBLIC_MOCK_SCENARIO=healthy npm start -- --lan --clear
EXPO_PUBLIC_MOCK_SCENARIO=network npm run web -- --clear
~~~

Run just one command at a time. For persistent settings copy .env.example to .env.local if a local config does not already exist, edit the values and restart Metro. Supported scan scenarios are chilli, citrus, potato, tomato (default), wheat, healthy, moderate, low-confidence, unsupported, network, server, timeout, missing-profile and invalid. The three transient fault scenarios fail on the initial attempt and simulate recovery when Retry analysis is pressed. In the browser development build the QA runner can set sessionStorage key croptriage-scenario before an action. Release builds omit this override.

The Crops explorer provides local visual inspection guides for ten disease classes and five healthy references. Each guide links to a crop-specific scan.

## Live scans on Linux

From the repository root, follow the [Python 3.12 CPU installation](../README.md#run-the-live-model-on-linux) once. Start FastAPI on your private network:

~~~sh
source .venv/bin/activate
OMP_NUM_THREADS=2 python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
~~~

In a second terminal at the repository root, check health and submit one photo, then start Expo for the browser:

~~~sh
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -F 'file=@ml/data/sample_images/septoria_leaf_spot.jpg' http://127.0.0.1:8000/api/predict
cd mobile
npm ci
EXPO_PUBLIC_PREDICTION_MODE=live EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npm run web -- --port 3000 --clear
~~~

Open `http://localhost:3000` (allowed by API CORS). Choose `ml/data/sample_images/septoria_leaf_spot.jpg` from the gallery, check the preview, then tap **Analyze leaf**. Expect **Tomato · Possible condition**, **Septoria Leaf Spot**, **99.6%** (API `0.9956`, `HIGH`). For a failed request, restore connectivity and press **Retry analysis** without selecting the image again.

For Android, keep FastAPI running, stop Expo and put the phone and computer on the same private Wi-Fi. Find the computer's Wi-Fi IPv4 address using `ip -4 addr`. In `mobile/`, substitute that address:

~~~sh
WIFI_IP=192.168.1.25
EXPO_PUBLIC_PREDICTION_MODE=live EXPO_PUBLIC_API_URL=http://$WIFI_IP:8000 npm start -- --lan --clear
~~~

On the phone, check `http://192.168.1.25:8000/api/health` with the same substitution. Expect `ONLINE`, `model_loaded: true` and 16 classes. Scan the Metro QR code in Expo Go. `127.0.0.1` refers to the phone itself. If health fails, check Wi-Fi isolation and access to TCP 8000; Metro normally uses 8081. For persistent settings put the two `EXPO_PUBLIC_` values with the actual address in `mobile/.env.local` and restart Metro. Keep public variables free of secrets.

Before uploading, the client checks the exact order of all 16 labels. `POST /api/predict` receives just the multipart `file` field (up to 8192 pixels per side and 10 MiB). Unsupported images and low scores lead to retake guidance. An image that is completely uniform in the model's RGB input asks for a different photo. The crop library and field guides work offline. Tips shows the current connection state.

## Code map

- app/ holds the scan screens, crop library, field guide and navigation stack. Library filters live in route parameters so returning from a guide preserves the selection.
- components/ holds the responsive screen layout, accessible buttons, photo controls, result sections and status notices.
- state/Scan.tsx shares the selected photo and current result. Request ownership prevents overlapping submissions and ignores obsolete replies.
- hooks/ handles picker interaction and cancellable library reads.
- services/domain.ts describes the data and validates scores, labels and file formats. config.ts reads public settings, providers.ts selects a provider, mock.ts supplies scenarios, api.ts talks to FastAPI, photo.ts reads local picker assets and request-slot.ts owns the active request.
- tests/services.test.mjs exercises the mapper, fixtures, cancellation, multipart client and invalid responses using Node's built-in test runner.
- theme/, constants/, assets/ contain shared styles, five crop entries and local imagery. Crop thumbnails are repository examples 13, 12, 07, 02 and 08 from dataset_pipeline/data/internet_stress_test_20/. The guide photo comes from ml/data/sample_images/septoria_leaf_spot.jpg. Confirm image redistribution rights before a public release.

Browser testing supplements native testing. Verify camera permissions, gallery cancellation, orientation, TalkBack, physical reach, system Back and network recovery on a real Android phone before signoff.
