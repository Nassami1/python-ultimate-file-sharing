from flask import Flask, request, render_template_string, jsonify, Response
import socket
import os
import uuid
from urllib.parse import quote
from datetime import datetime
from io import BytesIO
from threading import Lock
from time import time
from pathlib import Path
import sys
import threading
import webbrowser
import qrcode

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = None  # No size limit


def get_resource_path(*parts):
    """Resolve bundled files when running as an EXE or source files in development."""
    base_path = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return base_path.joinpath(*parts)


def get_upload_directory():
    """Keep received files beside the EXE instead of PyInstaller's temporary folder."""
    if getattr(sys, 'frozen', False):
        directory = Path(sys.executable).resolve().parent / 'shared_files'
    else:
        directory = Path(__file__).resolve().parent / 'shared_files'
    directory.mkdir(exist_ok=True)
    return str(directory)


UPLOAD_DIR = get_upload_directory()

# Store messages
messages = []
last_id = 0
active_clients = {}
clients_lock = Lock()
CLIENT_TIMEOUT_SECONDS = 15

with open(get_resource_path('templates', 'index.html'), encoding='utf-8') as template_file:
    DESKTOP_TEMPLATE = template_file.read()

@app.route('/')
def index():
    session_id = request.cookies.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())

    local_url = f"http://{get_local_ip()}:5000"
    response = app.make_response(render_template_string(
        DESKTOP_TEMPLATE,
        session_id=session_id,
        local_url=local_url
    ))
    response.set_cookie('session_id', session_id)
    return response


def get_active_client_summary():
    """Remove expired heartbeats and return the current connection state."""
    now = time()
    with clients_lock:
        expired_sessions = [
            session_id for session_id, client in active_clients.items()
            if now - client['last_seen'] > CLIENT_TIMEOUT_SECONDS
        ]
        for session_id in expired_sessions:
            active_clients.pop(session_id, None)

        mobile_count = sum(
            1 for client in active_clients.values()
            if client['client_type'] == 'mobile'
        )
        return {
            'online': bool(active_clients),
            'mobile_count': mobile_count,
            'active_count': len(active_clients)
        }


@app.route('/heartbeat', methods=['POST'])
def heartbeat():
    session_id = request.cookies.get('session_id')
    if not session_id:
        return jsonify({'success': False, 'error': 'Session not found'}), 400

    data = request.get_json(silent=True) or {}
    client_type = data.get('client_type', 'desktop')
    if client_type not in ('desktop', 'mobile'):
        client_type = 'desktop'

    with clients_lock:
        active_clients[session_id] = {
            'client_type': client_type,
            'last_seen': time()
        }

    return jsonify({'success': True, **get_active_client_summary()})


@app.route('/disconnect', methods=['POST'])
def disconnect():
    session_id = request.cookies.get('session_id')
    if session_id:
        with clients_lock:
            active_clients.pop(session_id, None)

    response = jsonify({'success': True})
    response.delete_cookie('session_id')
    return response


@app.route('/qr-code')
def qr_code():
    """Return a QR image containing the current computer's local URL."""
    local_url = f"http://{get_local_ip()}:5000"
    image = qrcode.make(local_url)
    image_buffer = BytesIO()
    image.save(image_buffer, format='PNG')
    image_buffer.seek(0)
    return Response(image_buffer.getvalue(), mimetype='image/png')

@app.route('/send_message', methods=['POST'])
def send_message():
    global messages, last_id
    data = request.json
    session_id = request.cookies.get('session_id', 'unknown')
    
    message = {
        'id': last_id,
        'type': 'text',
        'text': data['text'],
        'sender': session_id,
        'sender_type': data.get('sender_type', 'desktop'),
        'timestamp': datetime.now().isoformat()
    }
    
    messages.append(message)
    last_id += 1
    
    if len(messages) > 200:
        messages = messages[-200:]
    
    return jsonify({'success': True, 'id': last_id - 1})

@app.route('/send_file', methods=['POST'])
def send_file():
    global messages, last_id
    session_id = request.cookies.get('session_id', 'unknown')
    sender_type = request.form.get('sender_type', 'system')
    
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file provided'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'})
    
    # Generate unique filename
    original_filename = file.filename
    file_ext = os.path.splitext(original_filename)[1]
    safe_filename = f"file_{uuid.uuid4().hex[:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, safe_filename)
    
    # Save file
    file.save(file_path)
    file_size = os.path.getsize(file_path)
    
    message = {
        'id': last_id,
        'type': 'file',
        'file_name': original_filename,
        'file_size': file_size,
        'file_url': f'/get_file/{safe_filename}',
        'sender': session_id,
        'sender_type': sender_type,
        'timestamp': datetime.now().isoformat()
    }
    
    messages.append(message)
    last_id += 1
    
    if len(messages) > 200:
        messages = messages[-200:]
    
    return jsonify({'success': True, 'id': last_id - 1, 'file_name': original_filename})

@app.route('/get_file/<filename>')
def get_file(filename):
    file_path = Path(UPLOAD_DIR) / Path(filename).name
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404
    
    # Find original filename from messages
    original_filename = filename
    for msg in messages:
        if msg.get('type') == 'file' and msg.get('file_url', '').endswith(filename):
            original_filename = msg.get('file_name')
            break
    
    with open(file_path, 'rb') as file_handle:
        response = Response(file_handle.read(), mimetype='application/octet-stream')

    # filename* is the UTF-8 standard understood by current mobile browsers;
    # filename is an ASCII fallback for older browsers.
    ascii_filename = original_filename.encode('ascii', 'replace').decode('ascii')
    response.headers['Content-Disposition'] = (
        f"attachment; filename=\"{ascii_filename}\"; "
        f"filename*=UTF-8''{quote(original_filename)}"
    )
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    
    return response

@app.route('/get_messages')
def get_messages():
    return jsonify({'messages': messages, **get_active_client_summary()})

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

if __name__ == '__main__':
    ip = get_local_ip()
    port = 5000
    
    url = f"http://localhost:{port}"
    print(f"TwoWay Share is running at {url}")
    print(f"Mobile connection URL: http://{ip}:{port}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
