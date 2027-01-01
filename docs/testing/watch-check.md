# Watch Data Check

Answers the biggest integration question (risk R2): **does your watch's app share data through
Health Connect, and is it enough for a personal baseline?**

## 1. Prepare the phone

1. Android 14 or later has Health Connect built in, under **Settings**. On Android 10 to 13,
   install **Health Connect** from Google Play.
2. Open the watch's own app and look in its settings for Health Connect. Turn it on and allow
   every data type it offers. If there is no such setting, note that down: it is a result.
3. Wear the watch for at least a day, then sync it in its own app.

## 2. Build and install

Needs the Android SDK and JDK 17 or later. Stop Docker first if the PC has 8 GB of memory.

```powershell
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
cd apps/mobile
npm ci
npx expo prebuild --platform android
cd android
.\gradlew assembleRelease
```

Turn on **Developer options > USB debugging** on the phone, connect it, and run:

```powershell
& "$env:ANDROID_HOME\platform-tools\adb.exe" install -r app\build\outputs\apk\release\app-release.apk
```

This APK is signed with a public debug key. Use it for testing only and do not distribute it.

## 3. Read the result

Open PulseIQ, open **Check this phone**, tap **Choose what to allow**, allow everything, then **Share summary**. The summary
has counts, dates, and app and device names. It contains no health values.

| Result | Meaning | What we do |
|---|---|---|
| Heart rate, steps and sleep from the watch's app on 14 or more days | Full baselines are possible | Use the watch as planned |
| The same types, fewer days | It works; history is short | Keep wearing it; baselines need 14 days |
| Steps only, or only from the phone | Partial support | Steps from the phone, the rest entered by hand or sample data |
| "No readings found" everywhere | The watch's app does not share | Try a different watch, or use manual entry and sample data |
| Usual delay of several hours | Readings arrive late | Alerts use past-tense wording (reliability check) |

## 4. Record it

| Phone and Android version | Watch | Companion app and version | Types found | Days | Usual delay | Date |
|---|---|---|---|---|---|---|
| | | | | | | |
