// Optional administrator navigation. No link is shown in Basic Auth mode.
(async () => {
  try {
    const response = await fetch("/api/admin/me", {credentials:"same-origin", cache:"no-store"});
    if (!response.ok) return;
    const user = await response.json();
    if (user.role !== "admin") return;
    const target = document.querySelector(".topnav") || document.querySelector(".header-inner") || document.querySelector("header");
    if (!target || document.querySelector('a[href="/users.html"]')) return;
    const link = document.createElement("a");
    link.href = "/users.html";
    link.textContent = "👤 Users";
    link.setAttribute("aria-label", "Manage website users");
    link.style.cssText = "display:inline-flex;align-items:center;gap:6px;margin-left:10px;padding:9px 12px;border:1px solid #7494b7;border-radius:9px;text-decoration:none;font:600 13px system-ui";
    target.append(link);
  } catch (_) {}
})();
