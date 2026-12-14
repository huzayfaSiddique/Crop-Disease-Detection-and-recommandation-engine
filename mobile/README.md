# CropTriage mobile

CropTriage helps growers examine one leaf from Chilli, Citrus, Potato, Tomato or Wheat. Home offers the camera and gallery directly. Crop rows open the disease library. Crop selection is unnecessary during a scan because the model returns a combined crop and condition label.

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

Take photo asks for camera access when tapped. Choose from gallery uses the system image picker. On a desktop browser, both actions may open file selection. Use a JPEG, PNG or WebP up to 10 MiB. Preview keeps the whole image visible and waits for successful decoding. Cancelling a replacement preserves the current photo. Unsupported formats, including HEIC, require selecting or exporting a supported image.

The native picker supplies a temporary URI. The browser supplies a File and a temporary display URL. The app checks size and file signature and never crops the leaf for the model. Only Analyze leaf starts prediction. Cancel returns to preview, and a network failure offers retry with the same image. Selected photos are session state. Going home clears the selection; browser display URLs are released on replacement or clearing. Native cache files are managed by the picker and operating system.

## Simulated demonstration

The default is mock mode. Results say **Demonstration · simulated result**. The chosen image displays on the screen, while the configured scenario supplies a deterministic response. Mock mode sends no photo to a server.

For a one-session scenario, stop Metro and run, for example:

~~~sh
EXPO_PUBLIC_MOCK_SCENARIO=healthy npm start -- --lan --clear
EXPO_PUBLIC_MOCK_SCENARIO=network npm run web -- --clear
~~~

Run just one command at a time. For persistent settings copy .env.example to .env.local if a local config does not already exist, edit the values and restart Metro. Supported scan scenarios are chilli, citrus, potato, tomato (default), wheat, healthy, moderate, low-confidence, unsupported, network, server, timeout, missing-profile and invalid. The three transient fault scenarios fail on the initial attempt and simulate recovery when Retry analysis is pressed. library-error and library-empty exercise catalogue states. In the browser development build the QA runner can set sessionStorage key croptriage-scenario before an action. Release builds omit this override.

The catalogue has ten named disease classes. Five healthy classes are scan outcomes and the sixteenth output is a rejection class. An educational Septoria excerpt from the repository's older tomato profile is marked pending review in mock mode. Other missing profiles say so explicitly.

## Connect a compatible backend later

The existing checkout expects absent pilot weights and uses pilot preprocessing and triage. Live five-crop inference requires the backend owner's v2 integration. In a working backend environment:

~~~sh
# In the repository root, with the backend team's Python environment activated:
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
curl http://127.0.0.1:8000/api/health
~~~

For Android LAN testing, bind --host to the **computer's private Wi-Fi IP** instead of 127.0.0.1. Use only a private reachable network. Set the following in mobile/.env.local, substituting that actual address, then restart with npm start -- --lan --clear.

~~~ini
EXPO_PUBLIC_PREDICTION_MODE=live
EXPO_PUBLIC_API_URL=http://YOUR_COMPUTER_WIFI_IP:8000
~~~

For browser-only local testing use http://127.0.0.1:8000 as the base URL and npm run web -- --port 3000 (the current backend allows localhost:3000). For a USB phone with adb reverse tcp:8000 tcp:8000, the phone can also use http://127.0.0.1:8000. Keep public Expo variables free of secrets. Remove a browser scenario override with sessionStorage.removeItem('croptriage-scenario'). It has no effect in live mode.

Before uploading, the mobile client checks GET /api/health for a loaded model with the 16 expected labels in order. POST /api/predict sends multipart field file only. The network implementation sets the boundary. GET /api/diseases and GET /api/diseases/{class_name} provide catalogue and profile content. A health check verifies the advertised labels; the model owners must separately verify actual preprocessing and refusal behavior. Live failures are shown to the user. Mock responses are never substituted.

## Code map

- app/ holds the eight screens and the navigation stack. Library filters live in route parameters so returning from a profile preserves the selection.
- components/ holds the approved header, accessible buttons, crop rows, photo controls, result sections and status notices.
- state/Scan.tsx shares the selected photo and current result. Request ownership prevents overlapping submissions and ignores obsolete replies.
- hooks/ handles picker interaction and cancellable library reads.
- services/domain.ts describes the data and validates scores, labels and file formats. config.ts reads public settings, providers.ts selects a provider, mock.ts supplies scenarios, api.ts talks to FastAPI, photo.ts reads local picker assets and request-slot.ts owns the active request.
- tests/services.test.mjs exercises the mapper, fixtures, cancellation, multipart client and invalid responses using Node's built-in test runner.
- theme/, constants/, assets/ contain Concept C styling, five crop entries and local imagery. Crop thumbnails are repository examples 13, 12, 07, 02 and 08 from dataset_pipeline/data/internet_stress_test_20/. The guide photo comes from ml/data/sample_images/septoria_leaf_spot.jpg. Confirm image redistribution rights before a public release.

Browser testing supplements native testing. Verify camera permissions, gallery cancellation, orientation, TalkBack, physical reach, system Back and network recovery on a real Android phone before signoff.
