const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36';

function extractChannelId(html) {
  let m = html.match(/"externalId":"(UC[\w-]+)"/);
  if (!m) m = html.match(/\/channel\/(UC[\w-]+)/);
  if (!m) m = html.match(/"channelId":"(UC[\w-]+)"/);
  return m ? m[1] : null;
}

function extractName(html) {
  const m = html.match(/<meta property="og:title" content="([^"]+)"/);
  return m ? m[1] : null;
}

export async function onRequest(context) {
  const url = new URL(context.request.url);
  const handle = url.searchParams.get('handle');

  if (!handle) {
    return new Response(JSON.stringify({ error: 'handle diperlukan' }), {
      status: 400,
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  }

  try {
    const res = await fetch(`https://www.youtube.com/${handle}`, {
      headers: { 'User-Agent': UA },
    });
    const html = await res.text();

    const channelId = extractChannelId(html);
    if (!channelId) {
      return new Response(JSON.stringify({ error: `Gagal resolve ${handle}` }), {
        status: 404,
        headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
      });
    }

    const name = extractName(html) || handle.replace('@', '');

    return new Response(JSON.stringify({ channelId, name }), {
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  } catch (e) {
    return new Response(JSON.stringify({ error: e.message }), {
      status: 500,
      headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' },
    });
  }
}
