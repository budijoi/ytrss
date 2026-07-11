import http.server
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import json
import os
import re
from datetime import datetime, timedelta, timezone

PORT = 3000
PUBLIC_DIR = os.path.join(os.path.dirname(__file__), 'public')

YT_CHANNEL_CACHE = {}

def fetch_html(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode('utf-8', errors='replace')


def resolve_handle(handle):
    handle = handle.lstrip('@')
    if handle in YT_CHANNEL_CACHE:
        return YT_CHANNEL_CACHE[handle]

    html = fetch_html(f'https://www.youtube.com/@{handle}')

    m = re.search(r'"externalId":"(UC[\w-]+)"', html)
    if not m:
        m = re.search(r'/channel/(UC[\w-]+)', html)
    if not m:
        m = re.search(r'"channelId":"(UC[\w-]+)"', html)
    if not m:
        raise ValueError(f'Tidak dapat menemukan channel ID untuk @{handle}')

    channel_id = m.group(1)
    name_m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
    name = name_m.group(1) if name_m else handle

    YT_CHANNEL_CACHE[handle] = (channel_id, name)
    return channel_id, name


def parse_relative_time(text):
    now = datetime.now(timezone.utc)
    text = text.lower().strip()
    if 'yang lalu' in text:
        text = text.replace('yang lalu', '').strip()
    if text.endswith('ago'):
        text = text.replace('ago', '').strip()

    num = 0
    m = re.search(r'(\d+[,.]?\d*)', text)
    if m:
        num_str = m.group(1).replace(',', '.')
        try:
            num = float(num_str)
        except ValueError:
            num = 0

    if 'detik' in text or 'second' in text or 'secon' in text:
        delta = timedelta(seconds=num)
    elif 'menit' in text or 'minute' in text:
        delta = timedelta(minutes=num)
    elif 'jam' in text or 'hour' in text:
        delta = timedelta(hours=num)
    elif 'hari' in text or 'day' in text:
        delta = timedelta(days=num)
    elif 'minggu' in text or 'week' in text:
        delta = timedelta(weeks=num)
    elif 'bulan' in text or 'month' in text:
        delta = timedelta(days=num * 30)
    elif 'tahun' in text or 'year' in text:
        delta = timedelta(days=num * 365)
    else:
        return now.isoformat()

    return (now - delta).isoformat()


def parse_videos(channel_id):
    html = fetch_html(f'https://www.youtube.com/channel/{channel_id}/videos')

    m = re.search(r'ytInitialData\s*=\s*({.*?});', html, re.DOTALL)
    if not m:
        raise ValueError('Gagal menemukan data video di halaman channel')

    data = json.loads(m.group(1))
    tabs = data.get('contents', {}).get('twoColumnBrowseResultsRenderer', {}).get('tabs', [])
    videos = []

    for tab in tabs:
        tab_renderer = tab.get('tabRenderer', {})
        title = tab_renderer.get('title', '')
        if not isinstance(title, str):
            continue
        if title.lower() not in ('video', 'videos'):
            continue

        contents = (tab_renderer.get('content', {})
                    .get('richGridRenderer', {})
                    .get('contents', []))

        for item in contents:
            rer = item.get('richItemRenderer')
            if not rer:
                continue
            lockup = rer.get('content', {}).get('lockupViewModel')
            if not lockup:
                continue

            vid = lockup.get('contentId', '')
            meta = lockup.get('metadata', {}).get('lockupMetadataViewModel', {})
            title_text = meta.get('title', {}).get('content', '')

            if '#shorts' in title_text.lower():
                continue

            thumb_data = (lockup.get('contentImage', {})
                          .get('thumbnailViewModel', {})
                          .get('image', {})
                          .get('sources', []))
            thumbnail = thumb_data[-1]['url'] if thumb_data else ''

            rows = (meta.get('metadata', {})
                    .get('contentMetadataViewModel', {})
                    .get('metadataRows', []))
            views = ''
            published_text = ''
            for row in rows:
                parts = row.get('metadataParts', [])
                for p in parts:
                    text = p.get('text', {}).get('content', '')
                    if 'ditonton' in text:
                        views = text
                    elif 'yang lalu' in text or re.search(r'(ago|second|minute|hour|day|week|month|year)s?\b', text, re.I):
                        published_text = text

            published_iso = parse_relative_time(published_text) if published_text else ''

            videos.append({
                'title': title_text,
                'link': f'https://www.youtube.com/watch?v={vid}',
                'published': published_iso,
                'publishedText': published_text,
                'videoId': vid,
                'thumbnail': thumbnail,
                'views': views,
            })
    return videos


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)

        if parsed.path == '/api/resolve':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()

            try:
                handles = query.get('handle', [])
                if not handles:
                    self.wfile.write(json.dumps({'error': 'handle diperlukan'}).encode())
                    return
                channel_id, name = resolve_handle(handles[0])
                self.wfile.write(json.dumps({'channelId': channel_id, 'name': name}).encode())
            except Exception as e:
                self.wfile.write(json.dumps({'error': str(e)}).encode())
            return

        if parsed.path == '/api/videos':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()

            try:
                channel_ids = query.get('channelId', [])
                if not channel_ids:
                    self.wfile.write(json.dumps({'error': 'channelId diperlukan'}).encode())
                    return

                all_videos = []
                for cid in channel_ids:
                    try:
                        vids = parse_videos(cid)
                        for v in vids:
                            v['channelId'] = cid
                        all_videos.extend(vids)
                    except Exception:
                        pass

                all_videos.sort(key=lambda v: v.get('published', ''), reverse=True)
                self.wfile.write(json.dumps({'videos': all_videos}).encode())
            except Exception as e:
                self.wfile.write(json.dumps({'error': str(e)}).encode())
            return

        if parsed.path == '/manage':
            self.path = '/manage.html'
        elif parsed.path == '/':
            self.path = '/index.html'

        return super().do_GET()

    def log_message(self, format, *args):
        pass


if __name__ == '__main__':
    os.chdir(PUBLIC_DIR)
    server = http.server.HTTPServer(('0.0.0.0', PORT), Handler)
    print(f'Server running at http://localhost:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
