// Vercel Serverless Function: upload a GIF to Postimages using a server-side API key.
// Env var (secret, never committed): POSTIMAGE_API_KEY
// POST raw GIF bytes -> { url, display_url, delete_url, thumb }
module.exports.config = { api: { bodyParser: false } };

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });

  const key = process.env.POSTIMAGE_API_KEY || process.env.POSTIMAGES_API_KEY || "";
  if (!key) return res.status(500).json({ error: "POSTIMAGE_API_KEY env var is not set on the server" });

  try {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const buf = Buffer.concat(chunks);
    if (!buf.length || buf.subarray(0, 4).toString() !== "GIF8") {
      return res.status(400).json({ error: "Expected raw GIF bytes" });
    }

    const fd = new FormData();
    fd.append("file", new Blob([buf], { type: "image/gif" }), "flowgif.gif");
    fd.append("key", key);
    fd.append("format", "json");
    fd.append("expire", "0");
    fd.append("adult", "0");
    fd.append("optsize", "0");

    const upstream = await fetch("https://api.postimage.org/2/upload", { method: "POST", body: fd });
    const text = await upstream.text();
    let data;
    try { data = JSON.parse(text); } catch { return res.status(502).json({ error: "Bad upstream response", body: text.slice(0, 200) }); }

    const url = data.url || data.display_url || "";
    if (!upstream.ok || !url) return res.status(502).json({ error: data.error || "postimages upload failed", status: upstream.status });

    return res.status(200).json({
      url,
      display_url: data.display_url || url,
      delete_url: data.delete_url || "",
      thumb: (data.thumb && data.thumb.url) || "",
    });
  } catch (err) {
    return res.status(500).json({ error: String(err && err.message || err) });
  }
};
