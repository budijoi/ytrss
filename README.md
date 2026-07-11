# YTRSS

YouTube RSS Multiview — tampilkan video terbaru dari beberapa channel YouTube dalam satu halaman. Auto-refresh setiap 30 menit. Shorts otomatis dikecualikan.

## Fitur

- Tambah banyak channel YouTube (via @handle atau URL)
- Kumpulan video dari semua channel dalam satu grid, diurutkan terbaru
- Klik video → play di popup modal (embedded player)
- Auto-refresh setiap 30 menit
- Shorts (#shorts) otomatis difilter
- Channel & data tersimpan di localStorage browser

## Cara Pakai

### Via STB Server (Python)

```bash
cd /var/www/html/RSS
python3 server.py
```

Akses: `http://ip-stb:3000`

**Auto-start systemd:**

```bash
sudo tee /etc/systemd/system/yt-rss.service << 'EOF'
[Unit]
Description=YTRSS
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/var/www/html/RSS
ExecStart=/usr/bin/python3 /var/www/html/RSS/server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now yt-rss
```

### Via Cloudflare Pages

**Deploy:**

```bash
# Install wrangler (butuh Node.js >=22)
npm i -g wrangler
wrangler login

# Deploy folder cloudflare/
cd cloudflare
npx wrangler pages deploy . --project-name ytrss
```

Setelah deploy akan dapat URL seperti `https://ytrss-xxxxx.pages.dev`.

## Struktur Proyek

```
RSS/
├── server.py                 # Backend Python (STB server)
├── public/
│   ├── index.html            # Halaman utama (video grid)
│   ├── manage.html           # Halaman atur channel
│   └── icon.png              # Logo
├── cloudflare/
│   ├── index.html            # Frontend (sama)
│   ├── manage.html           # Frontend atur channel
│   ├── icon.png              # Logo
│   ├── wrangler.toml         # Konfigurasi Cloudflare
│   └── functions/api/
│       ├── resolve.js        # API resolve @handle → channelId
│       └── videos.js         # API scrape video YouTube
└── README.md
```

## API

### `GET /api/resolve?handle=@namaChannel`

Meresolve @handle YouTube ke channel ID.

Response:
```json
{ "channelId": "UC...", "name": "Nama Channel" }
```

### `GET /api/videos?channelId=UC...&channelId=UC...`

Ambil video dari satu atau lebih channel.

Response:
```json
{ "videos": [{ "title": "...", "videoId": "...", "published": "ISO date", ... }] }
```
