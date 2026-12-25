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

    const form = new URLSearchParams({
      key,
      gallery: process.env.POSTIMAGE_GALLERY || "",
      o: "2b819584285c102318568238c7d4a4c7",
      m: "59c2ad4b46b0c1e12d5703302bff0120",
      version: "1.0.1",
      portable: "1",
      name: "flowgif",
      type: "gif",
      image: buf.toString("base64"),
    });

    const upstream = await fetch("https://api.postimage.org/1/upload", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "User-Agent": "Mozilla/5.0" },
      body: form.toString(),
    });
    const text = await upstream.text();
    const tag = (name) => { const m = text.match(new RegExp("<" + name + ">([\\s\\S]*?)</" + name + ">")); return m ? m[1].trim() : ""; };
    const url = tag("hotlink") || tag("thumbnail") || tag("page") || "";
    if (!upstream.ok || !/success="1"/.test(text) || !url) {
      return res.status(502).json({ error: tag("error") || "postimages upload failed", status: upstream.status, body: text.slice(0, 300) });
    }

    return res.status(200).json({
      url,
      display_url: tag("page") || url,
      delete_url: tag("delete") || "",
      thumb: tag("thumbnail") || "",
    });
  } catch (err) {
    return res.status(500).json({ error: String(err && err.message || err) });
  }
};
