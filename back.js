// A link to the main page on the pages that other programs write (Studio, Report, status boards).
addEventListener("load", () => {
  const a = document.createElement("a");
  a.href = "/";
  a.textContent = "← UNIONS weak lensing";
  a.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:9999;background:#FBF6E9;color:#2F4F96;border:1px solid #C5B89E;border-radius:6px;padding:6px 11px;font:14px system-ui,sans-serif;text-decoration:none";
  document.body.append(a);
});
