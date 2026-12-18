// Runs the app's real Python code in this browser (Pyodide) and answers the
// page's fetch('/api/...') calls from it, so the original front end works
// unchanged with no server.
(() => {
  const cfg = window.PY_APP;
  const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
  const box = document.createElement("div");
  box.id = "py-boot";
  box.innerHTML = '<div><div class="spin"></div><p id="py-boot-msg">Starting…</p>' +
    '<small>Everything runs in your browser. The first visit downloads about 14 MB.</small></div>';
  const css = document.createElement("style");
  css.textContent = "#py-boot{position:fixed;inset:0;z-index:9999;display:grid;place-items:center;" +
    "background:rgba(10,12,16,.92);color:#f3f4f6;font:16px/1.5 system-ui,sans-serif;text-align:center;padding:24px}" +
    "#py-boot small{opacity:.7;display:block;max-width:34ch;margin:auto}" +
    "#py-boot .spin{width:36px;height:36px;margin:0 auto 12px;border:3px solid #555;border-top-color:#fff;" +
    "border-radius:50%;animation:pyspin 1s linear infinite}@keyframes pyspin{to{transform:rotate(1turn)}}" +
    "@media(prefers-reduced-motion:reduce){#py-boot .spin{animation:none}}";
  document.head.append(css);
  const domReady = new Promise((r) => (document.body ? r() : addEventListener("DOMContentLoaded", r)));
  domReady.then(() => document.body.append(box));
  const status = (t) => domReady.then(() => document.getElementById("py-boot-msg")?.replaceChildren(t));

  const loadDb = () => {
    try {
      const s = cfg.dbKey && localStorage.getItem(cfg.dbKey);
      return s ? Uint8Array.from(atob(s), (c) => c.charCodeAt(0)) : null;
    } catch (_) { return null; }
  };
  const saveDb = (bytes) => {
    try {
      let s = "";
      for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      localStorage.setItem(cfg.dbKey, btoa(s));
    } catch (_) {}
  };
  const script = (src) => new Promise((ok, bad) => {
    const s = document.createElement("script");
    s.src = src; s.onload = ok; s.onerror = () => bad(new Error("couldn't load " + src));
    document.head.append(s);
  });

  async function start() {
    status("Downloading Python (first visit only)…");
    await script(PYODIDE + "pyodide.js");
    status("Starting Python…");
    const timeout = new Promise((_, bad) => setTimeout(() => bad(new Error("Python took too long to start")), 90000));
    const py = await Promise.race([timeout, loadPyodide({ indexURL: PYODIDE })]);
    status("Loading libraries…");
    await py.loadPackage(cfg.packages || ["pydantic"]);
    status("Loading the app…");
    const files = await (await fetch("src.json")).json();
    for (const [path, text] of Object.entries(files)) {
      const full = "/app/" + path;
      py.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
      py.FS.writeFile(full, text);
    }
    const db = loadDb();
    if (cfg.dbPath && db) {
      py.FS.mkdirTree(cfg.dbPath.slice(0, cfg.dbPath.lastIndexOf("/")));
      py.FS.writeFile(cfg.dbPath, db);
    }
    py.globals.set("ENV", py.toPy(cfg.env || {}));
    py.globals.set("MODULE", cfg.module);
    py.runPython(
      "import os, sys, importlib\nos.environ.update(ENV)\nsys.path.insert(0, '/app')\n" +
      "import bridge\nbridge.load(importlib.import_module(MODULE).app)\n");
    const handle = py.globals.get("bridge").handle;
    return (method, url, body) => {
      let text;
      try { text = handle(method, url, body); }
      catch (err) { text = JSON.stringify([500, { detail: String(err).split("\n").slice(-2).join(" ") }]); }
      if (cfg.dbPath && method !== "GET") { try { saveDb(py.FS.readFile(cfg.dbPath)); } catch (_) {} }
      return JSON.parse(text);
    };
  }

  const ready = start();
  ready.then(() => box.remove(), (err) => {
    console.error(err);
    status("Couldn't start: " + err.message + ". Try reloading the page.");
  });

  const realFetch = window.fetch.bind(window);
  window.fetch = async (url, opts = {}) => {
    if (typeof url !== "string" || !url.startsWith("/api")) return realFetch(url, opts);
    const call = await ready;
    // Let the page paint "thinking" states before a long calculation.
    await new Promise((r) => setTimeout(r, 0));
    const [code, data] = call((opts.method || "GET").toUpperCase(), url,
                              typeof opts.body === "string" ? opts.body : "");
    return new Response(JSON.stringify(data), { status: code, headers: { "Content-Type": "application/json" } });
  };
})();
