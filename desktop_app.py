"""
Link快览 - Windows Desktop App
基于 wxPython + Flask，内嵌 Edge WebView2 浏览器
"""
import os
import sys
import threading
import time
import io
import tempfile
import re
import urllib.parse
import mimetypes
import hashlib
import socket
import traceback
import subprocess
from typing import Dict, Optional, Any, Tuple
import warnings

# ============== 配置导入 ==============
from config import (
    APP_NAME, BASE_DIR, TEMPLATE_DIR, USER_AGENT,
    FLASK_HOST, FLASK_PORT, REQUEST_TIMEOUT, DOWNLOAD_TIMEOUT,
    MAX_DOWNLOAD_SIZE, MAX_CONTENT_LENGTH,
    TRANSCODE_TIMEOUT, TRANSCODE_CLEANUP_INTERVAL,
    TRANSCODE_PRESET, TRANSCODE_CRF, TRANSCODE_AUDIO_BITRATE,
    EXT_TYPE_MAP, MIME_TYPE_MAP, ALLOWED_MEDIA_PREFIXES,
    EXT_WILDCARD, DEFAULT_WILDCARD
)

# WebView2: 添加日志以便调试
os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--log-level=3'

# 如果打包后模板在 _MEIPASS 找不到，回退到 exe 同级目录
if not os.path.isfile(os.path.join(TEMPLATE_DIR, 'index.html')):
    EXE_DIR = os.path.dirname(sys.executable)
    ALT_DIR = os.path.join(EXE_DIR, 'templates')
    if os.path.isfile(os.path.join(ALT_DIR, 'index.html')):
        TEMPLATE_DIR = ALT_DIR

# ============== 日志系统 ==============
import logging
from logging.handlers import RotatingFileHandler

def setup_logging():
    logger = logging.getLogger('linkpeek')
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if getattr(sys, 'frozen', False):
        log_path = os.path.join(os.path.dirname(sys.executable), 'linkpeek.log')
        handler = RotatingFileHandler(
            log_path, maxBytes=1024*1024*5, backupCount=5, encoding='utf-8'
        )
    else:
        handler = logging.StreamHandler()

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger

logger = setup_logging()

def log_debug(msg: str):
    logger.debug(msg)

# ============== Flask 后端 ==============
from flask import Flask, render_template, request, jsonify, Response, send_file
import requests as http_requests
from requests.exceptions import RequestException, Timeout, SSLError
from urllib3.exceptions import InsecureRequestWarning

logging.getLogger('werkzeug').setLevel(logging.WARNING)
warnings.filterwarnings('ignore', category=InsecureRequestWarning)

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 允许 WebView 跨域调用
@app.after_request
def after_request(resp):
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type, Range'
    resp.headers['Access-Control-Expose-Headers'] = 'Content-Range, Accept-Ranges, Content-Length'
    if request.method == 'OPTIONS':
        resp.headers['Access-Control-Max-Age'] = '86400'
    return resp

# ============== URL 类型检测 ==============
def detect_type_by_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    ext = os.path.splitext(parsed.path.lower())[1]
    return EXT_TYPE_MAP.get(ext, '')

def detect_type_by_mime(content_type: str) -> str:
    if not content_type:
        return ''
    ct = content_type.lower().split(';')[0].strip()
    if ct in MIME_TYPE_MAP:
        return MIME_TYPE_MAP[ct]
    for prefix, type_name in MIME_TYPE_MAP.items():
        if ct.startswith(prefix):
            return type_name
    return ''

# ============== URL 验证 ==============
def validate_url(url: str) -> Tuple[bool, str, str]:
    """验证URL并返回 (是否有效, 处理后的URL, 错误信息)"""
    if not url:
        return False, '', 'URL 不能为空'
    original_url = url
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    try:
        parsed = urllib.parse.urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return False, original_url, '无效的 URL 格式'
        return True, url, ''
    except Exception:
        return False, original_url, 'URL 解析失败'

# ============== URL 探测 ==============
class ProbeCache:
    """URL 探测结果缓存管理器"""
    def __init__(self, max_size: int = 128, ttl_seconds: int = 300):
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.max_size = max_size
        self.ttl = ttl_seconds
    
    def get(self, url: str) -> Optional[Dict[str, Any]]:
        """获取缓存的探测结果"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        if url_hash in self.cache:
            cached = self.cache[url_hash]
            if time.time() - cached['timestamp'] < self.ttl:
                return cached['data']
            else:
                del self.cache[url_hash]
        return None
    
    def set(self, url: str, data: Dict[str, Any]):
        """设置缓存的探测结果"""
        url_hash = hashlib.md5(url.encode()).hexdigest()
        if len(self.cache) >= self.max_size:
            oldest = min(self.cache.keys(), key=lambda k: self.cache[k]['timestamp'])
            del self.cache[oldest]
        self.cache[url_hash] = {'timestamp': time.time(), 'data': data}
    
    def clear(self):
        """清空缓存"""
        self.cache.clear()
    
    def size(self) -> int:
        """返回缓存大小"""
        return len(self.cache)

PROBE_CACHE = ProbeCache(max_size=128, ttl_seconds=300)

def probe_url(url: str) -> Dict[str, Any]:
    result = {'url': url, 'type': '', 'content_type': '', 'filename': '',
              'size': None, 'accessible': False, 'error': ''}
    
    # 检查缓存
    cached = PROBE_CACHE.get(url)
    if cached:
        return cached
    
    result['type'] = detect_type_by_url(url)
    try:
        headers = {'User-Agent': USER_AGENT, 'Accept': '*/*'}
        resp = http_requests.head(url, headers=headers, timeout=REQUEST_TIMEOUT, 
                                  allow_redirects=True, verify=True)
        if resp.status_code in (403, 405):
            resp = http_requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT, 
                                     stream=True, verify=True)
        result['accessible'] = resp.status_code < 400
        ct = resp.headers.get('Content-Type', '')
        result['content_type'] = ct
        mime_type = detect_type_by_mime(ct)
        if mime_type:
            result['type'] = mime_type
        elif not result['type']:
            result['type'] = 'unknown'
        cl = resp.headers.get('Content-Length')
        if cl:
            result['size'] = int(cl)
        cd = resp.headers.get('Content-Disposition', '')
        m = re.search(r'filename[^;=\n]*=([\'"]?)([^\'";\n]+)\1', cd)
        if m:
            result['filename'] = m.group(2).strip()
        else:
            parsed = urllib.parse.urlparse(url)
            name = os.path.basename(parsed.path)
            if name:
                result['filename'] = urllib.parse.unquote(name)
    except Timeout:
        result['error'] = '请求超时'
        result['accessible'] = False
    except SSLError:
        result['error'] = 'SSL 证书验证失败'
        result['accessible'] = False
    except RequestException as e:
        result['error'] = str(e)
        result['accessible'] = False
    
    if not result['type']:
        result['type'] = 'unknown'
    
    PROBE_CACHE.set(url, result)
    return result

def format_size(size: Optional[int]) -> str:
    if size is None:
        return ''
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024:
            return f'{size:.1f} {unit}'
        size /= 1024
    return f'{size:.1f} TB'

# ============== Flask 路由 ==============
@app.route('/')
def index():
    resp = app.make_response(render_template('index.html'))
    resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Expires'] = '0'
    return resp

@app.route('/api/probe', methods=['POST'])
def api_probe():
    data = request.get_json()
    url = (data or {}).get('url', '').strip()
    valid, url, err = validate_url(url)
    if not valid:
        return jsonify({'error': err}), 400
    info = probe_url(url)
    info['size_str'] = format_size(info['size'])
    return jsonify(info)

@app.route('/api/probe_batch', methods=['POST'])
def api_probe_batch():
    data = request.get_json()
    urls = (data or {}).get('urls', [])
    results = []
    for url in urls:
        url = url.strip()
        if not url:
            continue
        valid, url, _ = validate_url(url)
        if not valid:
            results.append({'url': url, 'type': 'unknown', 'error': '无效的 URL', 'accessible': False})
            continue
        info = probe_url(url)
        info['size_str'] = format_size(info['size'])
        results.append(info)
    return jsonify(results)

@app.route('/api/proxy')
def api_proxy():
    url = request.args.get('url', '').strip()
    valid, url, err = validate_url(url)
    if not valid:
        return jsonify({'error': err}), 400
    
    TEXT_EXTENSIONS = ('.txt', '.md', '.csv', '.log', '.json', '.xml', '.html', '.css', '.js', '.py', '.json')
    
    try:
        headers = {'User-Agent': USER_AGENT}
        resp = http_requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT, stream=True, verify=True)
        ct = resp.headers.get('Content-Type', 'text/plain').lower().split(';')[0].strip()
        
        allowed_types = ['text/', 'application/json', 'application/xml', 'application/javascript']
        
        if ct.startswith('application/octet-stream'):
            ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
            if ext in TEXT_EXTENSIONS:
                ct = 'text/plain'
            else:
                return jsonify({'error': f'不支持代理该类型: {ct}'}), 400
        
        if not any(ct.startswith(t) for t in allowed_types):
            return jsonify({'error': f'不支持代理该类型: {ct}'}), 400
        
        content = resp.content[:1024 * 512]
        return Response(content, content_type=ct)
    except Timeout:
        return jsonify({'error': '请求超时'}), 500
    except SSLError:
        return jsonify({'error': 'SSL 验证失败'}), 500
    except RequestException as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/media_proxy')
def api_media_proxy():
    url = request.args.get('url', '').strip()
    valid, url, err = validate_url(url)
    if not valid:
        return jsonify({'error': err}), 400
    
    try:
        headers = {'User-Agent': USER_AGENT}
        range_header = request.headers.get('Range')
        if range_header:
            headers['Range'] = range_header

        resp = http_requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT, stream=True, verify=True)
        ct = resp.headers.get('Content-Type', '').lower().split(';')[0].strip()
        
        if not any(ct.startswith(p) for p in ALLOWED_MEDIA_PREFIXES):
            return jsonify({'error': f'不支持代理该类型: {ct}'}), 400
        
        if ct == 'application/octet-stream':
            ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
            mime_guess = mimetypes.guess_type('x' + ext)[0]
            if mime_guess:
                ct = mime_guess

        def generate():
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk

        response = Response(generate(), content_type=ct)
        response.headers['Content-Disposition'] = 'inline'
        response.headers['Cache-Control'] = 'private, max-age=600'
        
        resp_cl = resp.headers.get('Content-Length')
        if resp_cl:
            response.headers['Content-Length'] = resp_cl
        resp_cr = resp.headers.get('Content-Range')
        if resp_cr:
            response.headers['Content-Range'] = resp_cr
        if resp.status_code == 206:
            response.status_code = 206
            response.headers['Accept-Ranges'] = 'bytes'
        return response
    except Timeout:
        return jsonify({'error': '请求超时'}), 500
    except SSLError:
        return jsonify({'error': 'SSL 验证失败'}), 500
    except RequestException as e:
        return jsonify({'error': str(e)}), 500

# ============== 视频转码接口（使用临时文件而非内存） ==============
TRANSCODE_JOBS: Dict[str, Dict[str, Any]] = {}
TRANSCODE_LOCK = threading.Lock()

def _cleanup_old_jobs():
    """清理超过 TRANSCODE_CLEANUP_INTERVAL 秒的已完成转码任务"""
    now = time.time()
    expired = [jid for jid, job in TRANSCODE_JOBS.items()
               if job.get('done_at') and now - job['done_at'] > TRANSCODE_CLEANUP_INTERVAL]
    for jid in expired:
        job = TRANSCODE_JOBS.pop(jid, None)
        if job and 'temp_path' in job:
            try:
                os.remove(job['temp_path'])
                log_debug(f'Cleanup old transcode job: {jid}, temp file removed')
            except Exception:
                pass

def _find_ffmpeg() -> Optional[str]:
    """查找 ffmpeg 可执行文件，按优先级从高到低搜索"""
    import shutil
    
    def add_to_path_if_missing(dir_path: str):
        """如果目录不在 PATH 中，则添加"""
        if dir_path and dir_path not in os.environ.get('PATH', ''):
            os.environ['PATH'] = dir_path + os.pathsep + os.environ.get('PATH', '')
    
    ffmpeg_candidates = [
        os.path.join(BASE_DIR, 'ffmpeg.exe'),
        shutil.which('ffmpeg'),
        os.path.join(os.environ.get('PROGRAMFILES', 'C:\\Program Files'), 'ffmpeg', 'bin', 'ffmpeg.exe'),
        os.path.join(os.environ.get('PROGRAMFILES(X86)', 'C:\\Program Files (x86)'), 'ffmpeg', 'bin', 'ffmpeg.exe'),
        'D:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe',
        'C:\\ffmpeg\\bin\\ffmpeg.exe',
    ]
    
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        ffmpeg_candidates.insert(2, os.path.join(exe_dir, 'ffmpeg.exe'))
    
    for candidate in ffmpeg_candidates:
        if candidate and os.path.isfile(candidate):
            add_to_path_if_missing(os.path.dirname(candidate))
            log_debug(f'Found ffmpeg at: {candidate}')
            return candidate
    
    log_debug('ffmpeg not found in any of the search paths')
    return None

@app.route('/api/transcode', methods=['POST'])
def api_transcode():
    data = request.get_json()
    url = (data or {}).get('url', '').strip()
    valid, url, err = validate_url(url)
    if not valid:
        return jsonify({'error': err}), 400

    ffmpeg_path = _find_ffmpeg()
    if not ffmpeg_path:
        return jsonify({'error': 'ffmpeg 未找到，请确保已安装 ffmpeg'}), 400

    url_hash = hashlib.md5(url.encode()).hexdigest()[:16]
    job_id = url_hash

    with TRANSCODE_LOCK:
        if job_id in TRANSCODE_JOBS and TRANSCODE_JOBS[job_id]['status'] == 'ready':
            return jsonify({'status': 'ready', 'job_id': job_id})
        if job_id in TRANSCODE_JOBS and TRANSCODE_JOBS[job_id]['status'] == 'running':
            return jsonify({'status': 'running', 'job_id': job_id})
        TRANSCODE_JOBS[job_id] = {'status': 'running', 'temp_path': '', 'error': '', 'size': 0}

    def do_transcode():
        cmd = [
            ffmpeg_path, '-y', '-hide_banner', '-loglevel', 'error',
            '-user_agent', USER_AGENT,
            '-i', url,
            '-c:v', 'libx264', '-preset', TRANSCODE_PRESET, '-tune', 'fastdecode',
            '-crf', str(TRANSCODE_CRF), '-c:a', 'aac', '-b:a', TRANSCODE_AUDIO_BITRATE,
            '-f', 'mp4', '-movflags', 'faststart',
        ]
        try:
            log_debug(f'Transcode start: {url[:80]}')
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

            tmp_fd, tmp_path = tempfile.mkstemp(suffix='.mp4', prefix='lp_')
            os.close(tmp_fd)
            cmd.append(tmp_path)

            proc = subprocess.Popen(cmd, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                    startupinfo=startupinfo)
            _, stderr_data = proc.communicate(timeout=TRANSCODE_TIMEOUT)

            if proc.returncode == 0 and os.path.isfile(tmp_path):
                file_size = os.path.getsize(tmp_path)
                with TRANSCODE_LOCK:
                    TRANSCODE_JOBS[job_id] = {
                        'status': 'ready', 'temp_path': tmp_path, 'error': '',
                        'size': file_size, 'done_at': time.time()
                    }
                log_debug(f'Transcode done: {file_size} bytes, temp: {tmp_path}')
            else:
                err_msg = stderr_data.decode('utf-8', errors='replace')[:500] if stderr_data else 'unknown'
                with TRANSCODE_LOCK:
                    TRANSCODE_JOBS[job_id] = {'status': 'error', 'temp_path': '', 'error': err_msg, 'size': 0}
                log_debug(f'Transcode failed: {err_msg[:200]}')
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
        except subprocess.TimeoutExpired:
            with TRANSCODE_LOCK:
                TRANSCODE_JOBS[job_id] = {'status': 'error', 'temp_path': '', 'error': '转码超时', 'size': 0}
            log_debug('Transcode timeout')
            try:
                if 'tmp_path' in locals() and os.path.isfile(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
        except Exception as e:
            with TRANSCODE_LOCK:
                TRANSCODE_JOBS[job_id] = {'status': 'error', 'temp_path': '', 'error': str(e), 'size': 0}
            log_debug(f'Transcode exception: {e}')
            try:
                if 'tmp_path' in locals() and os.path.isfile(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    threading.Thread(target=do_transcode, daemon=True).start()
    return jsonify({'status': 'started', 'job_id': job_id}), 202

@app.route('/api/transcode_status')
def api_transcode_status():
    job_id = request.args.get('job_id', '').strip()
    if not job_id:
        return jsonify({'error': 'missing job_id'}), 400
    _cleanup_old_jobs()
    job = TRANSCODE_JOBS.get(job_id)
    if not job:
        return jsonify({'error': 'not found'}), 404
    result = {'status': job['status'], 'job_id': job_id}
    if job['status'] == 'ready':
        result['url'] = f'/api/transcode_result?job_id={job_id}'
        result['size'] = job['size']
    elif job['status'] == 'error':
        result['error'] = job.get('error', '')
    return jsonify(result)

@app.route('/api/transcode_result')
def api_transcode_result():
    job_id = request.args.get('job_id', '').strip()
    if not job_id:
        return jsonify({'error': 'missing job_id'}), 400
    job = TRANSCODE_JOBS.get(job_id)
    if not job or job['status'] != 'ready' or not job.get('temp_path'):
        return jsonify({'error': '文件未找到'}), 404

    temp_path = job['temp_path']
    range_header = request.headers.get('Range')

    if range_header:
        m = re.match(r'bytes=(\d+)-(\d*)', range_header)
        if m:
            start = int(m.group(1))
            file_size = job['size']
            end = int(m.group(2)) if m.group(2) else file_size - 1
            length = end - start + 1
            with open(temp_path, 'rb') as f:
                f.seek(start)
                chunk = f.read(length)
            resp = Response(chunk, status=206, content_type='video/mp4')
            resp.headers['Content-Range'] = f'bytes {start}-{start + length - 1}/{file_size}'
            resp.headers['Content-Length'] = str(length)
            resp.headers['Accept-Ranges'] = 'bytes'
            resp.headers['Content-Disposition'] = 'inline'
            return resp

    return send_file(temp_path, mimetype='video/mp4', as_attachment=False)

# ============== 保存请求管理 ==============
SAVE_REQUESTS: Dict[str, Dict[str, Any]] = {}
SAVE_REQ_COUNTER = 0
SAVE_REQ_LOCK = threading.Lock()
main_frame_ref = None

@app.route('/api/request_save', methods=['POST'])
def api_request_save():
    global SAVE_REQ_COUNTER
    data = request.get_json() or {}
    job_id = data.get('job_id', '').strip()
    url = data.get('url', '').strip()
    file_type = data.get('type', '').strip()
    filename = data.get('filename', '').strip()

    if job_id:
        job = TRANSCODE_JOBS.get(job_id)
        if not job or job['status'] != 'ready' or not job.get('temp_path'):
            return jsonify({'error': '转码文件未找到'}), 404
        with SAVE_REQ_LOCK:
            SAVE_REQ_COUNTER += 1
            req_id = 'save_' + str(SAVE_REQ_COUNTER)
            SAVE_REQUESTS[req_id] = {
                'status': 'pending', 'path': '', 'data': job['temp_path'], 'is_temp_file': True,
                'filename': filename or 'transcoded_video.mp4',
                'wildcard': EXT_WILDCARD.get('video', DEFAULT_WILDCARD),
            }
        return jsonify({'request_id': req_id}), 202

    valid, url, err = validate_url(url)
    if not valid:
        return jsonify({'error': err}), 400

    if not filename:
        try:
            parsed = urllib.parse.urlparse(url)
            filename = os.path.basename(parsed.path)
            if not filename:
                filename = 'download'
        except Exception:
            filename = 'download'

    wildcard = EXT_WILDCARD.get(file_type, DEFAULT_WILDCARD)
    if '.' in filename:
        ext = os.path.splitext(filename)[1].lower()
        for t, w in EXT_WILDCARD.items():
            if ext in w:
                wildcard = w
                break

    with SAVE_REQ_LOCK:
        SAVE_REQ_COUNTER += 1
        req_id = 'save_' + str(SAVE_REQ_COUNTER)
        SAVE_REQUESTS[req_id] = {
            'status': 'downloading', 'path': '', 'data': None, 'is_temp_file': False,
            'filename': filename, 'wildcard': wildcard, 'url': url,
        }

    def do_download():
        try:
            log_debug(f'Downloading for save: {url[:100]}')
            headers = {'User-Agent': USER_AGENT}
            resp = http_requests.get(url, headers=headers, timeout=DOWNLOAD_TIMEOUT, stream=True, verify=True)
            resp.raise_for_status()
            chunks = []
            total = 0
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    chunks.append(chunk)
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_SIZE:
                        with SAVE_REQ_LOCK:
                            if req_id in SAVE_REQUESTS:
                                SAVE_REQUESTS[req_id]['status'] = 'cancelled'
                        log_debug('Download too large (>500MB), cancelled')
                        return
            buf = io.BytesIO(b''.join(chunks))
            with SAVE_REQ_LOCK:
                if req_id in SAVE_REQUESTS:
                    SAVE_REQUESTS[req_id]['data'] = buf
                    SAVE_REQUESTS[req_id]['status'] = 'pending'
            log_debug(f'Download complete: {total} bytes')
        except Timeout:
            with SAVE_REQ_LOCK:
                if req_id in SAVE_REQUESTS:
                    SAVE_REQUESTS[req_id]['status'] = 'cancelled'
            log_debug('Download timeout')
        except SSLError:
            with SAVE_REQ_LOCK:
                if req_id in SAVE_REQUESTS:
                    SAVE_REQUESTS[req_id]['status'] = 'cancelled'
            log_debug('Download SSL error')
        except RequestException as e:
            with SAVE_REQ_LOCK:
                if req_id in SAVE_REQUESTS:
                    SAVE_REQUESTS[req_id]['status'] = 'cancelled'
            log_debug(f'Download failed: {e}')

    threading.Thread(target=do_download, daemon=True).start()
    return jsonify({'request_id': req_id}), 202

@app.route('/api/save_status')
def api_save_status():
    req_id = request.args.get('request_id', '').strip()
    if not req_id:
        return jsonify({'error': 'missing request_id'}), 400
    req = SAVE_REQUESTS.get(req_id)
    if not req:
        return jsonify({'error': 'not found'}), 404
    result = {'status': req['status'], 'path': req.get('path', '')}
    return jsonify(result)

@app.route('/api/cleanup_save')
def api_cleanup_save():
    req_id = request.args.get('request_id', '').strip()
    if req_id and req_id in SAVE_REQUESTS:
        req = SAVE_REQUESTS.pop(req_id)
        if req.get('is_temp_file') and req.get('data') and os.path.isfile(req['data']):
            try:
                os.remove(req['data'])
            except Exception:
                pass
    return jsonify({'ok': True})

# ============== 桌面窗口 ==============
import wx
import wx.html2

log_debug(f'wx imported, version={wx.__version__}')

LOADING_HTML = '''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
  background:#f5f6fa;display:flex;align-items:center;justify-content:center;height:100vh;color:#1a1d2e}
.wrap{text-align:center;padding:40px}
.spinner{width:40px;height:40px;border:3px solid #e2e4ea;border-top-color:#07C160;
  border-radius:50%;animation:spin .7s linear infinite;margin:0 auto 20px}
@keyframes spin{to{transform:rotate(360deg)}}
h2{font-size:16px;font-weight:500;margin-bottom:8px;color:#1a1d2e}
p{font-size:13px;color:#6b7080;line-height:1.6}
</style></head><body>
<div class="wrap">
  <div class="spinner"></div>
  <h2>Link快览</h2>
  <p>正在启动服务，请稍候...</p>
</div>
</body></html>'''

ERROR_HTML = f'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
  background:#fff5f5;display:flex;align-items:center;justify-content:center;height:100vh;color:#1a1d2e}}
.wrap{{text-align:center;padding:40px;max-width:400px}}
.err{{font-size:48px;margin-bottom:16px}}
h2{{font-size:16px;font-weight:500;margin-bottom:8px;color:#e24b4a}}
p{{font-size:13px;color:#6b7080;line-height:1.6}}
</style></head><body>
<div class="wrap">
  <div class="err">⚠️</div>
  <h2>服务启动失败</h2>
  <p>后端服务启动超时。可能端口 {FLASK_PORT} 被占用，或缺少必要的依赖。<br>请关闭其他占用该端口的程序后重试。</p>
</div>
</body></html>'''

class URLPreviewerApp(wx.App):
    def OnInit(self):
        self.SetAppName(APP_NAME)
        log_debug('Creating MainFrame...')
        self.frame = MainFrame(None, title=APP_NAME, size=(1280, 800))
        log_debug('MainFrame created, showing...')
        self.frame.Show()
        log_debug('MainFrame shown')
        return True

class MainFrame(wx.Frame):
    def __init__(self, parent, title, size):
        super().__init__(parent, title=title, size=size)
        global main_frame_ref
        main_frame_ref = self

        self.SetMinSize((900, 600))
        self.SetBackgroundColour(wx.Colour(245, 246, 250))
        self.Centre(wx.BOTH)

        log_debug('Creating WebView...')
        self.browser = wx.html2.WebView.New(self)
        log_debug(f'WebView.New() returned: {self.browser is not None}')

        if self.browser is None:
            log_debug('ERROR: WebView2 is None!')
            wx.MessageBox(
                '无法创建 WebView2 控件。\n\n'
                '请确保已安装 Microsoft Edge WebView2 Runtime。\n'
                '下载地址: https://developer.microsoft.com/en-us/microsoft-edge/webview2/',
                '初始化失败', wx.OK | wx.ICON_ERROR)
            self.Close()
            return

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.browser, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self.Layout()

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        wx.CallAfter(self._show_loading_page)

        self._save_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_save_timer, self._save_timer)
        self._save_timer.Start(300)

    def _show_loading_page(self):
        log_debug('Loading about:blank to init WebView2 engine...')
        self._state = 'init'
        self.browser.Bind(wx.html2.EVT_WEBVIEW_LOADED, self._on_page_loaded)
        self.browser.Bind(wx.html2.EVT_WEBVIEW_ERROR, self._on_page_error)
        self.browser.LoadURL('about:blank')

    def _on_page_loaded(self, event):
        current_url = self.browser.GetCurrentURL()
        log_debug(f'EVT_WEBVIEW_LOADED fired, URL={current_url}, state={self._state}')
        event.Skip()

        if self._state == 'init':
            self._state = 'loading'
            try:
                self.browser.SetPage(LOADING_HTML, f'http://{FLASK_HOST}:{FLASK_PORT}/')
                log_debug('Loading page SetPage succeeded')
            except Exception as e:
                log_debug(f'Loading page SetPage failed: {e}')
            self.timer = wx.Timer(self)
            self.Bind(wx.EVT_TIMER, self.OnTimer, self.timer)
            self._retry_count = 0
            self.timer.Start(300)
            log_debug('Timer started, polling Flask...')
        elif self._state == 'main':
            log_debug('Main page fully rendered')
            self._state = 'ready'

    def _on_page_error(self, event):
        log_debug(f'EVT_WEBVIEW_ERROR: {event.GetString()}')
        event.Skip()

    def _on_save_timer(self, event):
        pending = None
        with SAVE_REQ_LOCK:
            for req_id, req in SAVE_REQUESTS.items():
                if req['status'] == 'pending' and (req.get('data') or req.get('is_temp_file')):
                    req['status'] = 'processing'
                    pending = (req_id, req)
                    break
        if not pending:
            return

        req_id, req = pending
        filename = req.get('filename', 'download')
        wildcard = req.get('wildcard', DEFAULT_WILDCARD)
        log_debug(f'Save request detected: {filename}')

        with wx.FileDialog(
            self, "保存文件到",
            wildcard=wildcard,
            defaultFile=filename,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        ) as dlg:
            result = dlg.ShowModal()
            if result == wx.ID_CANCEL:
                with SAVE_REQ_LOCK:
                    SAVE_REQUESTS[req_id]['status'] = 'cancelled'
                log_debug('Save cancelled by user')
                return

            path = dlg.GetPath()
            try:
                if req.get('is_temp_file') and req.get('data'):
                    with open(req['data'], 'rb') as src:
                        with open(path, 'wb') as dst:
                            while True:
                                chunk = src.read(1024 * 1024)
                                if not chunk:
                                    break
                                dst.write(chunk)
                elif req.get('data'):
                    req['data'].seek(0)
                    with open(path, 'wb') as f:
                        while True:
                            chunk = req['data'].read(1024 * 1024)
                            if not chunk:
                                break
                            f.write(chunk)
                with SAVE_REQ_LOCK:
                    SAVE_REQUESTS[req_id]['status'] = 'completed'
                    SAVE_REQUESTS[req_id]['path'] = path
                log_debug(f'File saved to: {path}')
            except Exception as e:
                with SAVE_REQ_LOCK:
                    SAVE_REQUESTS[req_id]['status'] = 'cancelled'
                log_debug(f'Save failed: {e}')

    def _load_main_page(self):
        log_debug(f'Loading main page: http://{FLASK_HOST}:{FLASK_PORT}/')
        self._state = 'main'
        try:
            self.browser.LoadURL(f'http://{FLASK_HOST}:{FLASK_PORT}/')
            log_debug('LoadURL succeeded')
        except Exception as e:
            log_debug(f'LoadURL failed: {e}\n{traceback.format_exc()}')

    def OnTimer(self, event):
        self._retry_count += 1
        if self._retry_count % 10 == 1:
            log_debug(f'Flask poll attempt {self._retry_count}/60')
        try:
            urllib.request.urlopen(f'http://{FLASK_HOST}:{FLASK_PORT}/', timeout=1)
            self.timer.Stop()
            log_debug('Flask is ready, loading main page...')
            wx.CallAfter(self._load_main_page)
        except Exception as e:
            if self._retry_count > 60:
                self.timer.Stop()
                log_debug(f'Flask timeout after 18s, last error: {e}')
                self.browser.SetPage(ERROR_HTML, '')
                wx.CallLater(5000, lambda: self.Close())

    def OnClose(self, event):
        wx.Exit()

def check_port_available(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        result = s.connect_ex((host, port))
        return result != 0

def start_flask():
    log_debug('Flask thread starting...')
    import werkzeug.serving
    werkzeug.serving._log = lambda *args, **kwargs: None
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    try:
        app.run(host=FLASK_HOST, port=FLASK_PORT, debug=False, use_reloader=False)
        log_debug('Flask thread exited normally')
    except Exception as e:
        log_debug(f'Flask thread error: {e}\n{traceback.format_exc()}')

def _cleanup_port():
    import subprocess as _sp
    try:
        out = _sp.check_output('netstat -ano', shell=True,
                             stderr=_sp.DEVNULL, timeout=5)
        for line in out.decode('gbk', errors='replace').splitlines():
            if 'LISTENING' in line and f':{FLASK_PORT} ' in line:
                parts = line.split()
                pid = parts[-1].strip()
                cur = str(os.getpid())
                if pid.isdigit() and pid != cur:
                    log_debug(f'Killing old process on port {FLASK_PORT}, PID={pid}')
                    _sp.call(f'taskkill /PID {pid} /F', shell=True,
                              stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
                    time.sleep(1)
                break
    except Exception:
        pass

def main():
    log_debug(f'=== {APP_NAME} starting ===')
    log_debug(f'frozen={getattr(sys, "frozen", False)}, executable={sys.executable}')
    log_debug(f'TEMPLATE_DIR={TEMPLATE_DIR}, exists={os.path.isfile(os.path.join(TEMPLATE_DIR, "index.html"))}')

    _cleanup_port()

    log_debug('Starting Flask in background thread...')
    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    log_debug('Starting wx App...')
    desktop_app = URLPreviewerApp()
    log_debug('wx App created, entering MainLoop...')
    desktop_app.MainLoop()
    log_debug('MainLoop exited')

if __name__ == '__main__':
    main()