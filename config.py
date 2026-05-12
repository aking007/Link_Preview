"""Link快览 - 配置管理模块"""
import os
import sys

# ============== 基础配置 ==============
APP_NAME = 'Link快览'
BASE_DIR = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')

# ============== 网络配置 ==============
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36'
FLASK_HOST = '127.0.0.1'
FLASK_PORT = 5678
REQUEST_TIMEOUT = 15
DOWNLOAD_TIMEOUT = 120
MAX_DOWNLOAD_SIZE = 500 * 1024 * 1024  # 500MB

# ============== Flask 配置 ==============
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB

# ============== 转码配置 ==============
TRANSCODE_TIMEOUT = 600  # 10分钟
TRANSCODE_CLEANUP_INTERVAL = 600  # 清理过期任务间隔（秒）
TRANSCODE_PRESET = 'ultrafast'
TRANSCODE_CRF = 28
TRANSCODE_AUDIO_BITRATE = '96k'

# ============== 类型映射 ==============
EXT_TYPE_MAP = {
    '.jpg': 'image', '.jpeg': 'image', '.png': 'image', '.gif': 'image',
    '.webp': 'image', '.svg': 'image', '.bmp': 'image', '.ico': 'image',
    '.tiff': 'image', '.tif': 'image', '.avif': 'image', '.jfif': 'image',
    '.jpe': 'image', '.heic': 'image', '.heif': 'image',
    '.tga': 'image', '.pcx': 'image', '.cr2': 'image', '.nef': 'image',
    '.raw': 'image', '.psd': 'image', '.eps': 'image',
    '.mp4': 'video', '.webm': 'video', '.ogg': 'video', '.ogv': 'video',
    '.avi': 'video', '.mov': 'video', '.mkv': 'video', '.flv': 'video',
    '.m4v': 'video', '.3gp': 'video', '.3g2': 'video', '.wmv': 'video',
    '.ts': 'video', '.mts': 'video', '.m2ts': 'video', '.vob': 'video',
    '.f4v': 'video', '.rm': 'video', '.rmvb': 'video',
    '.mpg': 'video', '.mpeg': 'video', '.mpe': 'video',
    '.mp3': 'audio', '.wav': 'audio', '.flac': 'audio', '.aac': 'audio',
    '.m4a': 'audio', '.opus': 'audio', '.wma': 'audio', '.ogg': 'audio',
    '.oga': 'audio', '.m4p': 'audio', '.m4b': 'audio',
    '.aiff': 'audio', '.aif': 'audio', '.ape': 'audio',
    '.mid': 'audio', '.midi': 'audio', '.ra': 'audio',
    '.amr': 'audio', '.wv': 'audio', '.tak': 'audio',
    '.pdf': 'pdf',
    '.doc': 'document', '.docx': 'document',
    '.xls': 'document', '.xlsx': 'document', '.xlsm': 'document',
    '.ppt': 'document', '.pptx': 'document',
    '.txt': 'text', '.md': 'text', '.csv': 'text', '.log': 'text',
    '.rtf': 'text', '.ini': 'text', '.cfg': 'text', '.conf': 'text',
    '.json': 'code', '.xml': 'code', '.yaml': 'code', '.yml': 'code',
    '.toml': 'code',
    '.js': 'code', '.mjs': 'code', '.cjs': 'code',
    '.ts': 'code', '.tsx': 'code', '.jsx': 'code',
    '.py': 'code', '.java': 'code', '.kt': 'code',
    '.c': 'code', '.h': 'code', '.cpp': 'code', '.hpp': 'code',
    '.cs': 'code', '.go': 'code', '.rs': 'code', '.rb': 'code',
    '.php': 'code', '.swift': 'code', '.dart': 'code',
    '.r': 'code', '.sql': 'code',
    '.sh': 'code', '.bash': 'code', '.bat': 'code', '.cmd': 'code', '.ps1': 'code',
    '.lua': 'code', '.vue': 'code', '.svelte': 'code',
    '.scss': 'code', '.sass': 'code', '.less': 'code',
    '.css': 'code', '.html': 'webpage', '.htm': 'webpage',
    '.zip': 'archive', '.rar': 'archive', '.tar': 'archive', '.gz': 'archive',
    '.bz2': 'archive', '.xz': 'archive', '.lz4': 'archive', '.zst': 'archive',
    '.7z': 'archive', '.cab': 'archive', '.iso': 'archive',
    '.tgz': 'archive', '.jar': 'archive', '.apk': 'archive',
}

MIME_TYPE_MAP = {
    'image/': 'image', 'video/': 'video', 'audio/': 'audio',
    'application/pdf': 'pdf',
    'application/msword': 'document',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'document',
    'application/vnd.ms-excel': 'document',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'document',
    'application/vnd.ms-powerpoint': 'document',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'document',
    'text/html': 'webpage', 'text/plain': 'text', 'text/csv': 'text',
    'text/': 'text',
    'application/json': 'code', 'application/xml': 'code', 'text/xml': 'code',
    'application/javascript': 'code',
    'application/zip': 'archive', 'application/x-zip-compressed': 'archive',
    'application/x-rar-compressed': 'archive', 'application/vnd.rar': 'archive',
    'application/x-tar': 'archive', 'application/gzip': 'archive',
    'application/x-7z-compressed': 'archive',
    'application/octet-stream': '',
}

# ============== 允许的媒体类型 ==============
ALLOWED_MEDIA_PREFIXES = ('image/', 'video/', 'audio/', 'application/pdf', 'application/octet-stream')

# ============== 文件扩展名通配符映射 ==============
EXT_WILDCARD = {
    'image': '图片文件 (*.jpg;*.jpeg;*.png;*.gif;*.webp;*.svg;*.bmp)|*.jpg;*.jpeg;*.png;*.gif;*.webp;*.svg;*.bmp',
    'video': '视频文件 (*.mp4;*.webm;*.avi;*.mov;*.mkv)|*.mp4;*.webm;*.avi;*.mov;*.mkv',
    'audio': '音频文件 (*.mp3;*.wav;*.flac;*.aac;*.m4a)|*.mp3;*.wav;*.flac;*.aac;*.m4a',
    'pdf': 'PDF 文件 (*.pdf)|*.pdf',
    'document': '文档文件 (*.doc;*.docx;*.xls;*.xlsx;*.ppt;*.pptx)|*.doc;*.docx;*.xls;*.xlsx;*.ppt;*.pptx',
    'text': '文本文件 (*.txt;*.md;*.csv;*.log)|*.txt;*.md;*.csv;*.log',
    'code': '代码文件 (*.py;*.js;*.json;*.xml;*.html;*.css)|*.py;*.js;*.json;*.xml;*.html;*.css',
    'archive': '压缩文件 (*.zip;*.rar;*.7z;*.tar;*.gz)|*.zip;*.rar;*.7z;*.tar;*.gz',
}
DEFAULT_WILDCARD = '所有文件 (*.*)|*.*'