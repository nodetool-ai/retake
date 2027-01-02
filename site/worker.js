// Serves the Retake page, the files in docs/, at nodetool.ai/retake/.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // The page uses relative addresses, so it needs the last slash.
    if (url.pathname === "/retake") {
      url.pathname = "/retake/";
      return Response.redirect(url.toString(), 301);
    }
    // The route is a prefix. Other names that start with "retake" belong to the main site.
    if (!url.pathname.startsWith("/retake/")) return fetch(request);
    url.pathname = url.pathname.slice("/retake".length);
    if (url.pathname === "/") url.pathname = "/index.html";
    // This download is over the 25 MiB limit for one asset (see docs/.assetsignore). GitHub Pages has it.
    if (url.pathname === "/webclap/Retake-WebCLAP.zip") {
      return Response.redirect("https://nodetool-ai.github.io/retake/webclap/Retake-WebCLAP.zip", 302);
    }
    const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("range") ?? "");
    if (!range || !/\.(mp4|mp3|m4a)$/i.test(url.pathname) || request.method !== "GET") {
      return env.ASSETS.fetch(new Request(url, request));
    }
    // Safari plays a video only from a server that answers byte ranges. The files service does not.
    const whole = await env.ASSETS.fetch(new Request(url));
    if (!whole.ok) return whole;
    const bytes = await whole.arrayBuffer();
    const size = bytes.byteLength;
    const [, a, b] = range;
    const start = a ? Number(a) : Math.max(size - Number(b), 0);
    const end = a && b ? Math.min(Number(b), size - 1) : size - 1;
    const headers = new Headers(whole.headers);
    headers.set("accept-ranges", "bytes");
    headers.delete("content-length");
    if ((!a && !b) || start > end) {
      headers.set("content-range", `bytes */${size}`);
      return new Response(null, { status: 416, headers });
    }
    headers.set("content-range", `bytes ${start}-${end}/${size}`);
    return new Response(bytes.slice(start, end + 1), { status: 206, headers });
  },
};
