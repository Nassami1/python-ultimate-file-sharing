from flask import Flask, request, render_template_string, jsonify, send_file, Response
import socket
import os
import uuid
import io
import time
import threading
from datetime import datetime
from urllib.parse import quote
import mimetypes

try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = None  # No size limit (local LAN tool)

# Directories for storing files
UPLOAD_DIR = "shared_files"
if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)

# Auto-delete transferred files after this many seconds (default 24h).
# Local transfer tool: avoids the shared_files folder filling up silently.
FILE_TTL_SECONDS = 24 * 3600
PORT = 5000

# Store messages
messages = []
last_id = 0
messages_lock = threading.Lock()


def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip


SERVER_IP = get_local_ip()


HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Two-Way File Sharing</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=yes">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <style>
        * {
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1000px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }
        .container {
            background: white;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 2px 20px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 2px solid #e0e0e0;
        }
        .header h3 {
            margin: 0;
            color: #333;
            font-size: 24px;
        }
        .header p {
            margin: 5px 0 0;
            color: #666;
            font-size: 14px;
        }
        .qr-panel {
            text-align: center;
            padding: 12px;
            margin-bottom: 15px;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            background: #f8f9fa;
        }
        .qr-title {
            font-size: 13px;
            color: #333;
            margin-bottom: 8px;
        }
        .qr-img {
            width: 160px;
            height: 160px;
            border: 1px solid #ddd;
            border-radius: 6px;
            background: white;
        }
        .qr-url {
            font-size: 11px;
            color: #666;
            margin-top: 6px;
            word-break: break-all;
        }
        .messages {
            height: 450px;
            overflow-y: auto;
            border: 1px solid #e0e0e0;
            padding: 15px;
            margin-bottom: 20px;
            border-radius: 8px;
            background: #fafafa;
        }
        .message {
            margin-bottom: 15px;
            padding: 10px;
            border-radius: 10px;
            max-width: 85%;
            position: relative;
            animation: fadeIn 0.3s ease-in;
        }
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        .message-sent {
            background: #007bff;
            color: white;
            margin-left: auto;
            text-align: right;
        }
        .message-received {
            background: #e9ecef;
            color: black;
            margin-right: auto;
        }
        .message-system {
            background: #fff3cd;
            color: #856404;
            text-align: center;
            margin: 10px auto;
            font-size: 12px;
            max-width: 90%;
        }
        .message-time {
            font-size: 10px;
            opacity: 0.7;
            margin-top: 5px;
        }
        .device-name {
            font-weight: bold;
            margin-bottom: 5px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .copy-btn {
            background: rgba(0,0,0,0.1);
            border: none;
            border-radius: 5px;
            padding: 4px 10px;
            cursor: pointer;
            font-size: 11px;
            transition: all 0.2s;
            margin-top: 8px;
        }
        .message-received .copy-btn {
            background: rgba(0,0,0,0.1);
            color: #333;
        }
        .message-received .copy-btn:hover {
            background: rgba(0,0,0,0.2);
        }
        .message-sent .copy-btn {
            background: rgba(255,255,255,0.2);
            color: white;
        }
        .message-sent .copy-btn:hover {
            background: rgba(255,255,255,0.3);
        }
        .file-info {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }
        .file-icon {
            font-size: 32px;
        }
        .file-details {
            flex: 1;
        }
        .file-name {
            font-weight: bold;
            word-break: break-all;
            font-size: 14px;
        }
        .file-size {
            font-size: 11px;
            opacity: 0.7;
        }
        .download-btn {
            background: rgba(0,0,0,0.15);
            border: none;
            border-radius: 5px;
            padding: 8px 15px;
            cursor: pointer;
            font-size: 12px;
            transition: all 0.2s;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-weight: bold;
        }
        .message-sent .download-btn {
            color: white;
            background: rgba(255,255,255,0.2);
        }
        .message-received .download-btn {
            color: #007bff;
            background: rgba(0,123,255,0.1);
        }
        .download-btn:hover {
            background: rgba(0,0,0,0.25);
            transform: scale(1.02);
        }
        .message-image {
            max-width: 250px;
            max-height: 250px;
            border-radius: 8px;
            margin-top: 5px;
            cursor: pointer;
            object-fit: cover;
        }
        .message-image:hover {
            opacity: 0.9;
        }
        .input-area {
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-top: 10px;
        }
        textarea {
            width: 100%;
            padding: 12px;
            border: 1px solid #ddd;
            border-radius: 8px;
            font-size: 14px;
            font-family: inherit;
            resize: vertical;
            min-height: 80px;
            box-sizing: border-box;
        }
        .button-group {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        button {
            padding: 10px 20px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
            flex: 1;
            transition: all 0.2s;
            font-weight: 500;
        }
        button:hover {
            background: #0056b3;
            transform: translateY(-1px);
        }
        .file-btn {
            background: #28a745;
        }
        .file-btn:hover {
            background: #1e7e34;
        }
        .status {
            padding: 8px;
            margin-bottom: 15px;
            border-radius: 6px;
            font-size: 12px;
            text-align: center;
        }
        .status-connected {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        #anyFileInput {
            display: none;
        }
        .preview-container {
            margin-top: 10px;
            padding: 10px;
            background: #f8f9fa;
            border-radius: 8px;
            display: none;
        }
        .preview-image {
            max-width: 150px;
            max-height: 150px;
            border-radius: 8px;
            display: block;
            margin-bottom: 10px;
        }
        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0,0,0,0.95);
        }
        .modal-content {
            margin: auto;
            display: block;
            max-width: 90%;
            max-height: 90%;
            margin-top: 50px;
        }
        .close {
            position: absolute;
            top: 15px;
            right: 35px;
            color: #f1f1f1;
            font-size: 40px;
            font-weight: bold;
            cursor: pointer;
        }
        .toast {
            visibility: hidden;
            min-width: 250px;
            background-color: #333;
            color: #fff;
            text-align: center;
            border-radius: 8px;
            padding: 12px;
            position: fixed;
            bottom: 30px;
            left: 50%;
            transform: translateX(-50%);
            z-index: 1001;
            font-size: 14px;
        }
        .toast.show {
            visibility: visible;
            animation: fadeInOut 2s;
        }
        @keyframes fadeInOut {
            0% { opacity: 0; bottom: 0; }
            10% { opacity: 1; bottom: 30px; }
            90% { opacity: 1; bottom: 30px; }
            100% { opacity: 0; bottom: 0; }
        }
        #dropzone {
            position: fixed;
            inset: 0;
            z-index: 2000;
            display: none;
            align-items: center;
            justify-content: center;
            background: rgba(0,123,255,0.15);
            border: 4px dashed #007bff;
            font-size: 22px;
            color: #007bff;
            font-weight: bold;
            text-align: center;
        }
        @media (max-width: 768px) {
            .message {
                max-width: 95%;
            }
            .button-group button {
                font-size: 12px;
                padding: 8px 12px;
            }
            .download-btn {
                padding: 10px 15px;
                font-size: 14px;
            }
            .qr-panel {
                display: none;
            }
        }
        /* ===== DIM THEME (default) ===== */
        body.dim { background: #1b1d21; color: #d8dadf; }
        body.dim .container { background: #24262b; box-shadow: 0 2px 20px rgba(0,0,0,0.55); }
        body.dim .header { border-bottom-color: #3a3d44; }
        body.dim .header h3 { color: #e6e8ec; }
        body.dim .header p { color: #9aa0a8; }
        body.dim .qr-panel { border-color: #3a3d44; background: #2a2d33; color: #cdd1d8; }
        body.dim .qr-title { color: #cdd1d8; }
        body.dim .qr-img { border-color: #3a3d44; background: #fff; }
        body.dim .qr-url { color: #9aa0a8; }
        body.dim .messages { border-color: #3a3d44; background: #1e2024; }
        body.dim .message-sent { background: #1f6feb; color: #fff; }
        body.dim .message-received { background: #2f333a; color: #d8dadf; }
        body.dim .message-system { background: #3a3320; color: #e3c46a; }
        body.dim .message-received .copy-btn { background: rgba(255,255,255,0.1); color: #cdd1d8; }
        body.dim .message-received .copy-btn:hover { background: rgba(255,255,255,0.2); }
        body.dim .message-sent .copy-btn { background: rgba(255,255,255,0.2); color: #fff; }
        body.dim .message-sent .copy-btn:hover { background: rgba(255,255,255,0.3); }
        body.dim .message-received .download-btn { color: #6ea8fe; background: rgba(110,168,254,0.12); }
        body.dim .message-sent .download-btn { color: #fff; background: rgba(255,255,255,0.2); }
        body.dim .download-btn:hover { background: rgba(255,255,255,0.25); }
        body.dim textarea { border-color: #3a3d44; background: #1e2024; color: #d8dadf; }
        body.dim button { background: #1f6feb; }
        body.dim button:hover { background: #1858c4; }
        body.dim .file-btn { background: #238636; }
        body.dim .file-btn:hover { background: #1c6e2c; }
        body.dim .status-connected { background: #1b3320; color: #7ee787; border-color: #2d5a38; }
        body.dim .preview-container { background: #2a2d33; color: #d8dadf; }
        body.dim .close { color: #f1f1f1; }
        body.dim #dropzone { background: rgba(31,111,235,0.18); border-color: #1f6feb; color: #6ea8fe; }
    </style>
</head>
<body class="dim">
    <button id="themeToggle" onclick="toggleTheme()" title="Toggle theme" style="position:fixed;top:15px;right:15px;z-index:3000;width:auto;flex:none;padding:8px 12px;background:#333;color:#fff;border-radius:8px;font-size:13px;box-shadow:0 2px 8px rgba(0,0,0,0.3);">🌙 Dim</button>
    <div class="container">
        <div class="header">
            <h3><i class="fas fa-exchange-alt"></i> Two-Way File Sharing</h3>
            <p>Send & receive text, images, and any file type</p>
        </div>

        <div class="qr-panel" id="qrPanel">
            <div class="qr-title"><i class="fas fa-qrcode"></i> Scan to open on your phone</div>
            <img src="/qr" alt="Connect QR" class="qr-img" onerror="this.parentElement.style.display='none'">
            <div class="qr-url" id="qrUrl"></div>
        </div>

        <div id="status" class="status status-connected">
            <i class="fas fa-circle" style="font-size: 10px; color: #28a745;"></i> Connected - Auto-refresh every 2 seconds
        </div>

        <div class="messages" id="messages">
            <div class="message message-system">
                <i class="fas fa-info-circle"></i> Welcome! You can send text or any file (images, documents, archives, etc.)
            </div>
        </div>

        <div class="input-area">
            <textarea id="messageInput" placeholder="Type your message here..."></textarea>
            <div class="button-group">
                <button onclick="sendMessage()"><i class="fas fa-paper-plane"></i> Send Text</button>
                <button class="file-btn" onclick="selectAnyFile()"><i class="fas fa-paperclip"></i> Send Any File</button>
            </div>
            <div id="filePreview" class="preview-container">
                <div id="filePreviewInfo"></div>
                <div style="margin-top: 8px;">
                    <button onclick="sendAnyFile()" style="background: #28a745; width: auto; padding: 5px 15px;"><i class="fas fa-upload"></i> Upload & Send</button>
                    <button onclick="cancelAnyFile()" style="background: #dc3545; width: auto; padding: 5px 15px;"><i class="fas fa-times"></i> Cancel</button>
                </div>
            </div>
        </div>
    </div>

    <div id="imageModal" class="modal">
        <span class="close" onclick="closeModal()">&times;</span>
        <img class="modal-content" id="modalImage">
    </div>

    <div id="toast" class="toast">Copied!</div>

    <div id="dropzone"><div><i class="fas fa-cloud-upload-alt"></i><br>Drop file to send</div></div>

    <input type="file" id="anyFileInput" onchange="previewAnyFile(event)">

    <script>
        let lastSeenId = -1;
        let pendingFile = null;
        let pendingFileName = null;

        function selectAnyFile() {
            document.getElementById('anyFileInput').click();
        }

        function previewAnyFile(event) {
            const file = event.target.files[0];
            if (file) {
                pendingFile = file;
                pendingFileName = file.name;
                const fileSize = (file.size / 1024 / 1024).toFixed(2);
                const previewDiv = document.getElementById('filePreviewInfo');

                if (file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = function(e) {
                        previewDiv.innerHTML = `
                            <img src="${e.target.result}" class="preview-image">
                            <div><strong>${escapeHtml(file.name)}</strong></div>
                            <div style="font-size: 12px; opacity: 0.7;">${fileSize} MB | Image file</div>
                        `;
                    };
                    reader.readAsDataURL(file);
                } else {
                    previewDiv.innerHTML = `
                        <i class="fas fa-file fa-3x"></i>
                        <div><strong>${escapeHtml(file.name)}</strong></div>
                        <div style="font-size: 12px; opacity: 0.7;">${fileSize} MB | ${file.type || 'Unknown type'}</div>
                    `;
                }
                document.getElementById('filePreview').style.display = 'block';
            }
        }

        function uploadFile(file) {
            if (!file) return;
            showToast('Uploading file...');
            const formData = new FormData();
            formData.append('file', file);
            formData.append('sender_type', 'system');

            fetch('/send_file', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    cancelAnyFile();
                    fetchMessages();
                    showToast('File sent!');
                } else {
                    showToast('Failed to send file');
                }
            })
            .catch(err => showToast('Error: ' + err));
        }

        function sendAnyFile() {
            if (pendingFile) {
                uploadFile(pendingFile);
            }
        }

        function cancelAnyFile() {
            pendingFile = null;
            pendingFileName = null;
            document.getElementById('filePreview').style.display = 'none';
            document.getElementById('anyFileInput').value = '';
        }

        function copyToClipboard(text) {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            document.body.appendChild(textarea);
            textarea.select();
            textarea.setSelectionRange(0, 99999);

            try {
                document.execCommand('copy');
                showToast('Copied to clipboard!');
            } catch (err) {
                navigator.clipboard.writeText(text).then(() => {
                    showToast('Copied to clipboard!');
                }).catch(() => {
                    showToast('Failed to copy');
                });
            }

            document.body.removeChild(textarea);
        }

        function showToast(message) {
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.className = 'toast show';
            setTimeout(() => {
                toast.className = 'toast';
            }, 2000);
        }

        function formatFileSize(bytes) {
            if (bytes === 0) return '0 Bytes';
            const k = 1024;
            const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
        }

        function getFileIcon(filename) {
            const ext = filename.split('.').pop().toLowerCase();
            const icons = {
                'pdf': 'fa-file-pdf',
                'doc': 'fa-file-word',
                'docx': 'fa-file-word',
                'xls': 'fa-file-excel',
                'xlsx': 'fa-file-excel',
                'zip': 'fa-file-archive',
                'rar': 'fa-file-archive',
                'json': 'fa-file-code',
                'txt': 'fa-file-alt',
                'jpg': 'fa-file-image',
                'jpeg': 'fa-file-image',
                'png': 'fa-file-image',
                'gif': 'fa-file-image',
                'mp4': 'fa-file-video',
                'mp3': 'fa-file-audio'
            };
            return icons[ext] || 'fa-file';
        }

        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }

        // Render a single message and append it (no full re-render -> keeps scroll & modal).
        function renderMessage(msg) {
            const box = document.getElementById('messages');
            const time = new Date(msg.timestamp).toLocaleTimeString();
            const isMine = (msg.sender_type === 'system' && msg.sender === '{{ session_id }}');
            const align = isMine ? 'sent' : 'received';
            const senderName = isMine ? '<i class="fas fa-laptop"></i> You' : '<i class="fas fa-mobile-alt"></i> Mobile';

            const div = document.createElement('div');
            div.className = 'message ' + (align === 'sent' ? 'message-sent' : 'message-received');

            const nameEl = document.createElement('div');
            nameEl.className = 'device-name';
            nameEl.innerHTML = senderName;
            div.appendChild(nameEl);

            if (msg.type === 'file') {
                const isImage = /\\.(jpg|jpeg|png|gif|bmp|webp)$/i.test(msg.file_name);
                const url = window.location.origin + msg.file_url;

                if (isImage) {
                    const img = document.createElement('img');
                    img.src = url;
                    img.className = 'message-image';
                    img.onclick = () => showImage(url);
                    div.appendChild(img);
                } else {
                    const info = document.createElement('div');
                    info.className = 'file-info';
                    const icon = document.createElement('i');
                    icon.className = 'fas ' + getFileIcon(msg.file_name) + ' file-icon';
                    const details = document.createElement('div');
                    details.className = 'file-details';
                    const fname = document.createElement('div');
                    fname.className = 'file-name';
                    fname.textContent = msg.file_name;
                    const fsize = document.createElement('div');
                    fsize.className = 'file-size';
                    fsize.textContent = formatFileSize(msg.file_size);
                    details.appendChild(fname);
                    details.appendChild(fsize);
                    const dl = document.createElement('a');
                    dl.href = url;
                    dl.className = 'download-btn';
                    dl.download = msg.file_name;
                    dl.innerHTML = '<i class="fas fa-download"></i> Download';
                    info.appendChild(icon);
                    info.appendChild(details);
                    info.appendChild(dl);
                    div.appendChild(info);
                }

                const fname2 = document.createElement('div');
                fname2.className = 'file-name';
                fname2.style.fontSize = '11px';
                fname2.style.marginTop = '5px';
                fname2.textContent = msg.file_name;
                div.appendChild(fname2);

                const copyLink = document.createElement('button');
                copyLink.className = 'copy-btn';
                copyLink.innerHTML = '<i class="fas fa-link"></i> Copy Link';
                copyLink.onclick = () => copyToClipboard(url);
                div.appendChild(copyLink);

                const timeEl = document.createElement('div');
                timeEl.className = 'message-time';
                timeEl.textContent = time;
                div.appendChild(timeEl);
            } else {
                const textEl = document.createElement('div');
                textEl.style.wordWrap = 'break-word';
                textEl.textContent = msg.text;
                div.appendChild(textEl);

                const timeEl = document.createElement('div');
                timeEl.className = 'message-time';
                timeEl.textContent = time;
                div.appendChild(timeEl);

                if (!isMine) {
                    const copyBtn = document.createElement('button');
                    copyBtn.className = 'copy-btn';
                    copyBtn.innerHTML = '<i class="fas fa-copy"></i> Copy Text';
                    copyBtn.onclick = () => copyToClipboard(msg.text);
                    div.appendChild(copyBtn);
                }
            }

            box.appendChild(div);
        }

        function fetchMessages() {
            fetch('/get_messages?after=' + lastSeenId)
                .then(response => response.json())
                .then(data => {
                    const list = data.messages || [];
                    if (list.length === 0) return;
                    const box = document.getElementById('messages');
                    const atBottom = (box.scrollHeight - box.scrollTop - box.clientHeight) < 40;
                    list.forEach(msg => {
                        renderMessage(msg);
                        if (msg.id > lastSeenId) lastSeenId = msg.id;
                    });
                    if (atBottom) box.scrollTop = box.scrollHeight;
                })
                .catch(err => console.log('Error fetching:', err));
        }

        function sendMessage() {
            const input = document.getElementById('messageInput');
            const text = input.value.trim();

            if (text === '') {
                showToast('Please enter a message');
                return;
            }

            fetch('/send_message', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    text: text,
                    sender_type: 'system'
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    input.value = '';
                    fetchMessages();
                    showToast('Message sent!');
                } else {
                    showToast('Failed to send message');
                }
            })
            .catch(err => showToast('Error: ' + err));
        }

        function showImage(url) {
            const modal = document.getElementById('imageModal');
            const modalImg = document.getElementById('modalImage');
            modal.style.display = "block";
            modalImg.src = url;
        }

        function closeModal() {
            document.getElementById('imageModal').style.display = "none";
        }

        // Drag & drop (desktop) -> send dropped file
        const dropzone = document.getElementById('dropzone');
        ['dragenter', 'dragover'].forEach(ev => window.addEventListener(ev, e => {
            if (e.dataTransfer && Array.from(e.dataTransfer.types || []).indexOf('Files') !== -1) {
                e.preventDefault();
                dropzone.style.display = 'flex';
            }
        }));
        window.addEventListener('dragleave', e => {
            if (e.clientX === 0 && e.clientY === 0) dropzone.style.display = 'none';
        });
        window.addEventListener('drop', e => {
            if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
                e.preventDefault();
                dropzone.style.display = 'none';
                uploadFile(e.dataTransfer.files[0]);
            }
        });

        // Auto-refresh + QR url
        document.getElementById('qrUrl').textContent = window.location.origin + '/';
        fetchMessages();
        setInterval(fetchMessages, 2000);

        document.getElementById('messageInput').addEventListener('keypress', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        document.addEventListener('keydown', function(e) {
            if (e.key === 'Escape') {
                closeModal();
            }
        });

        // Theme toggle (default = dim, persisted in localStorage)
        function toggleTheme() {
            const body = document.body;
            if (body.classList.contains('dim')) {
                body.classList.remove('dim');
                localStorage.setItem('ufs-theme', 'light');
            } else {
                body.classList.add('dim');
                localStorage.setItem('ufs-theme', 'dim');
            }
            updateThemeBtn();
        }
        function updateThemeBtn() {
            const btn = document.getElementById('themeToggle');
            if (!btn) return;
            btn.innerHTML = document.body.classList.contains('dim') ? '☀️ Light' : '🌙 Dim';
        }
        (function applySavedTheme() {
            const saved = localStorage.getItem('ufs-theme');
            if (saved === 'light') document.body.classList.remove('dim');
            updateThemeBtn();
        })();
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    session_id = request.cookies.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())

    response = app.make_response(render_template_string(HTML_TEMPLATE, session_id=session_id))
    response.set_cookie('session_id', session_id)
    return response


@app.route('/qr')
def qr():
    if not QR_AVAILABLE:
        return jsonify({'error': 'QR library not installed'}), 404
    data = "http://%s:%d/" % (SERVER_IP, PORT)
    img = qrcode.make(data)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return Response(buf.getvalue(), mimetype='image/png')


@app.route('/send_message', methods=['POST'])
def send_message():
    global last_id
    data = request.json
    session_id = request.cookies.get('session_id', 'unknown')

    with messages_lock:
        message = {
            'id': last_id,
            'type': 'text',
            'text': data['text'],
            'sender': session_id,
            'sender_type': data['sender_type'],
            'timestamp': datetime.now().isoformat()
        }
        messages.append(message)
        last_id += 1
        if len(messages) > 200:
            messages[:] = messages[-200:]

    return jsonify({'success': True, 'id': last_id - 1})


@app.route('/send_file', methods=['POST'])
def send_file():
    global last_id
    session_id = request.cookies.get('session_id', 'unknown')
    sender_type = request.form.get('sender_type', 'system')

    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file provided'})

    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'})

    original_filename = file.filename
    file_ext = os.path.splitext(original_filename)[1]
    safe_filename = "file_%s_%s%s" % (uuid.uuid4().hex[:8], datetime.now().strftime('%Y%m%d_%H%M%S'), file_ext)
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    file.save(file_path)
    file_size = os.path.getsize(file_path)

    with messages_lock:
        message = {
            'id': last_id,
            'type': 'file',
            'file_name': original_filename,
            'file_size': file_size,
            'file_url': '/get_file/%s' % safe_filename,
            'sender': session_id,
            'sender_type': sender_type,
            'timestamp': datetime.now().isoformat()
        }
        messages.append(message)
        last_id += 1
        if len(messages) > 200:
            messages[:] = messages[-200:]

    return jsonify({'success': True, 'id': last_id - 1, 'file_name': original_filename})


@app.route('/get_file/<filename>')
def get_file(filename):
    file_path = os.path.join(UPLOAD_DIR, filename)

    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404

    original_filename = filename
    with messages_lock:
        for msg in messages:
            if msg.get('type') == 'file' and msg.get('file_url', '').endswith(filename):
                original_filename = msg.get('file_name')
                break

    with open(file_path, 'rb') as f:
        file_data = f.read()

    response = Response(file_data)
    response.headers['Content-Type'] = 'application/octet-stream'
    ascii_name = original_filename.encode('ascii', 'ignore').decode() or 'file'
    response.headers['Content-Disposition'] = \
        "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_name, quote(original_filename))
    response.headers['Content-Length'] = len(file_data)
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'

    return response


@app.route('/get_messages')
def get_messages():
    try:
        after = int(request.args.get('after', -1))
    except ValueError:
        after = -1

    with messages_lock:
        purge_expired_locked()
        result = [m for m in messages if m['id'] > after]

    return jsonify({'messages': result})


def purge_expired_locked():
    """Caller must hold messages_lock. Removes file messages older than TTL and deletes their files."""
    now = datetime.now()
    to_remove = []
    for m in messages:
        if m.get('type') == 'file':
            try:
                ts = datetime.fromisoformat(m['timestamp'])
            except Exception:
                continue
            if (now - ts).total_seconds() > FILE_TTL_SECONDS:
                to_remove.append(m)

    if not to_remove:
        return

    for m in to_remove:
        fname = m.get('file_url', '').rsplit('/', 1)[-1]
        fpath = os.path.join(UPLOAD_DIR, fname)
        try:
            os.remove(fpath)
        except OSError:
            pass

    messages[:] = [m for m in messages if m not in to_remove]


def cleanup_loop():
    while True:
        time.sleep(60)
        try:
            with messages_lock:
                purge_expired_locked()
        except Exception:
            pass


if __name__ == '__main__':
    import threading as _t
    _t.Thread(target=cleanup_loop, daemon=True).start()

    ip = SERVER_IP
    port = PORT

    print("\n" + "=" * 70)
    print("TWO-WAY FILE SHARING - MOBILE OPTIMIZED")
    print("=" * 70)
    print("\nMobile access URL:")
    print("   http://%s:%d" % (ip, port))
    print("\nComputer access URL:")
    print("   http://localhost:%d" % port)
    print("\n" + "=" * 70)
    print("FEATURES:")
    print("   - Send any file type (images, documents, zip, etc.)")
    print("   - Images displayed directly in chat")
    print("   - Copy button for text + Copy Link for files")
    print("   - QR code on desktop to connect your phone instantly")
    print("   - Drag & drop files to send (desktop)")
    print("   - Auto-delete transferred files after 24h")
    print("   - No file size limit")
    print("\nStop server: Ctrl+C")
    print("=" * 70 + "\n")

    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
