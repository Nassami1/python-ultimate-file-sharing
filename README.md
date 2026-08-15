
# Two Way File Sharing 📱💻
<img width="1087" height="881" alt="image" src="https://github.com/user-attachments/assets/0949eefe-e050-48a4-a52f-0edd18904446" />


A two-way file sharing application between computer and mobile with Flask.

## Features
- Send any type of file (image, document, archive, etc.)
- Display images directly in chat
- Copy text with one click
- **Copy direct file link** (Copy Link button under each file)
- **QR code on desktop** — scan to open the app on your phone instantly (no typing IP)
- **Drag & drop files** onto the desktop window to send them
- **Auto-delete transferred files after 24h** (keeps `shared_files` folder clean)
- No file size limit
- Incremental auto-refresh (only new messages render — scroll position & open image modal are preserved)

## Installation and Running

### 1. Clone the repository

```bash
git clone https://github.com/Nassami1/ultimate-file-sharing.git
cd ultimate-file-sharing
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

Or directly:

```bash
pip install flask "qrcode[pil]"
```

### 3. Run the application

```bash
python ultimate_file_sharing.py
```

### 4. Access the app

- **Computer:** `http://localhost:5000`
- **Mobile:** scan the QR code shown on the desktop page, or open `http://[YOUR_COMPUTER_IP]:5000` (e.g., `http://192.168.1.100:5000`)

> ⚠️ **Note:** Make sure your computer and mobile are connected to the same Wi-Fi network.

## Quick Install (One Command)

```bash
git clone https://github.com/Nassami1/ultimate-file-sharing.git && cd ultimate-file-sharing && pip install -r requirements.txt && python ultimate_file_sharing.py
```

## Requirements

- Python 3.6+
- Flask 3.x
- qrcode (with PIL)

## How to Use

1. Run the script on your computer
2. Open the URL on your computer browser (the QR code is shown there)
3. On your mobile: scan the QR code or type the IP address
4. Start sending messages and files between devices — drag & drop works on desktop

## Stop the Server

Press `Ctrl + C` in the terminal.
