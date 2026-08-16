# TwoWay Share

TwoWay Share is a local file and text sharing application for a Windows computer and mobile devices on the same Wi-Fi network. Start the desktop application, scan the QR code with a phone, and exchange files or messages through the browser interface.

## Features

- Windows desktop executable that opens the local sharing page automatically
- QR code for connecting a mobile device
- Live connection status for mobile devices
- Text messages, file transfer, download links, and drag-and-drop upload
- Real upload progress with transferred size and percentage
- Dim theme and disconnect control
- No cloud storage: files remain on the computer running the application

## Download and run on Windows

1. Download `TwoWay-Share.exe` from the GitHub **Releases** page or the workflow artifact.
2. Run the file. Windows may show a SmartScreen warning for an unsigned application; choose **More info** and then **Run anyway** only if you downloaded it from the trusted project release.
3. The application opens `http://localhost:5000` in the default browser.
4. Connect the phone and computer to the same Wi-Fi, then scan the QR code on the desktop page.
5. Files received by the desktop application are stored in the `shared_files` folder beside `TwoWay-Share.exe`.

> Keep the application running while transferring files. Allow the executable through Windows Firewall on private networks if the phone cannot connect.

## Run from source

Requirements: Python 3.9 or later.

```powershell
python -m pip install -r requirements.txt
python ultimate_file_sharing.py
```

## Build the EXE locally

From the VS Code terminal on Windows:

```powershell
python -m pip install pyinstaller
python build_exe.py
```

The generated application is:

```text
dist\TwoWay-Share.exe
```

## GitHub Actions build

The workflow at `.github/workflows/build-windows.yml` builds the executable on `windows-latest`.

- Push to `main` or use **Actions → Build Windows executable → Run workflow** to create a downloadable artifact.
- Create a GitHub release to attach `TwoWay-Share.exe` directly to that release.

## Security note

TwoWay Share is intended for trusted local networks. Do not expose its port to the public internet, and do not share the QR code with untrusted users.

## Developer

Hassan Samimi — [@hassan_samimi](https://twitter.com/hassan_samimi)