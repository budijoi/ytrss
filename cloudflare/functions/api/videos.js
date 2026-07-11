const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36';

function parseRelativeTime(text) {
  const now = Date.now();
  const s = text.toLowerCase().replace(/yang lalu/g, '').replace(/ago/g, '').trim();
  const m = s.match(/([\d.,]+)\s*(detik|second|menit|minute|jam|hour|hari|day|minggu|week|bulan|month|tahun|year)/);
  if (!m) return new Date(now).toISOString();
  const num = parseFloat(m[1].replace(',', '.'));
  const unit = m[2];
  let ms = 0;
  if (/detik|second/.test(unit)) ms = num * 1000;
  else if (/menit|minute/.test(unit)) ms = num * 60000;
  else if (/jam|hour/.test(unit)) ms = num * 3600000;
  else if (/hari|day/.test(unit)) ms = num * 86400000;
  else if (/minggu|week/.test(unit)) ms = num * 604800000;
  else if (/bulan|month/.test(unit)) ms = num * 2592000000;
  else if (/tahun|year/.test(unit)) ms = num * 31536000000;
  return new Date(now - ms).toISOString();
}

function extractVideos(html) {
  const m = html.match(/ytInitialData\s*=\s*({.*?});/s);
  if (!m) throw new Error('ytInitialData tidak ditemukan');

  const data = JSON.parse(m[1]);
  const tabs = data?.contents?.twoColumnBrowseResultsRenderer?.tabs || [];
  const videos = [];

  for (const tab of tabs) {
    const tr = tab?.tabRenderer;
    if (!tr || typeof tr.title !== 'string') continue;
    if (!/^video$/i.test(tr.title)) continue;

    const contents = tr?.content?.richGridRenderer?.contents || [];
    for (const item of contents) {
      const rer = item?.richItemRenderer;
      if (!rer) continue;
      const lockup = rer?.content?.lockupViewModel;
      if (!lockup) continue;

      const vid = lockup.contentId || '';
      const meta = lockup?.metadata?.lockupMetadataViewModel || {};
      const titleText = meta?.title?.content || '';
      if (/#shorts/i.test(titleText)) continue;

      const sources = lockup?.contentImage?.thumbnailViewModel?.image?.sources || [];
      const thumbnail = sources.length > 0 ? sources[sources.length - 1].url : '';

      const rows = meta?.metadata?.contentMetadataViewModel?.metadataRows || [];
      let views = '';
      let publishedText = '';
      for (const row of rows) {
        for (const part of (row?.metadataParts || [])) {
          const text = part?.text?.content || '';
          if (/ditonton/.test(text)) views = text;
          else if (/(yang lalu|ago|second|minute|hour|day|week|month|year)/i.test(text)) publishedText = text;
        }
      }

      videos.push({
        title: titleText,
        link: `https://www.youtube.com/watch?v=${vid}`,
        published: parseRelativeTime(publishedText),
        publishedText,
        videoId: vid,
        thumbnail,
        views,
      });
    }
  }
  return videos;
}

export async function onRequest(context) {
  const url = new URL(context.request.url);
  const channelIds = url.searchParams.getAll('channelId');

  if (channelIds.length === 0) {
    return new Response(JSON.stringify({ error: 'channelId diperlukan' }), {
      status: 400,
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  }

  try {
    const allVideos = [];
    for (const cid of channelIds) {
      const res = await fetch(`https://www.youtube.com/channel/${cid}/videos`, {
        headers: { 'User-Agent': UA, 'Accept-Language': 'id-ID,id;q=0.9' },
      });
      const html = await res.text();
      const vids = extractVideos(html);
      vids.forEach(v => v.channelId = cid);
      allVideos.push(...vids);
    }
    allVideos.sort((a, b) => (b.published || '').localeCompare(a.published || ''));

    return new Response(JSON.stringify({ videos: allVideos }), {
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  } catch (e) {
    return new Response(JSON.stringify({ error: e.message, videos: [] }), {
      status: 500,
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  }
}
