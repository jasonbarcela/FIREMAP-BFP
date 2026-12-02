// Dropdown menus in the top bar (notifications, user menu)
document.querySelectorAll("[data-menu]").forEach((root) => {
  const btn = root.querySelector("button");
  const menu = root.querySelector(".dropdown");
  btn.addEventListener("click", () => {
    const open = menu.classList.toggle("open");
    btn.setAttribute("aria-expanded", open);
  });
  document.addEventListener("click", (e) => {
    if (!root.contains(e.target)) { menu.classList.remove("open"); btn.setAttribute("aria-expanded", false); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") menu.classList.remove("open"); });
});

// Messages: dismiss button, and fade out on their own (errors stay a little longer)
document.querySelectorAll(".toast").forEach((t) => {
  const close = () => { t.classList.add("hide"); setTimeout(() => t.remove(), 450); };
  const x = t.querySelector(".toast-x");
  if (x) x.addEventListener("click", close);
  if (!t.hidden) setTimeout(close, t.classList.contains("toast-error") ? 9000 : 5000);
});

// Loading state: forms show a spinner on the submit button and block double submits
document.querySelectorAll("form[method=post]").forEach((form) => {
  form.addEventListener("submit", (e) => {
    if (e.defaultPrevented) return;
    const btn = e.submitter || form.querySelector("button[type=submit]");
    if (!btn || btn.classList.contains("is-loading")) return;
    setTimeout(() => { btn.classList.add("is-loading"); btn.setAttribute("aria-busy", "true"); }, 0);
  });
});
// Back/forward cache: never leave a button stuck in the loading state
window.addEventListener("pageshow", () => document.querySelectorAll(".is-loading").forEach((b) => { b.classList.remove("is-loading"); b.removeAttribute("aria-busy"); }));
