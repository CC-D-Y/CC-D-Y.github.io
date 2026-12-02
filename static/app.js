(function () {
  const root = document.documentElement;
  const toggleBtn = document.getElementById("theme-toggle");
  const STORAGE_KEY = "cc-portfolio-theme";

  function applyTheme(theme) {
    if (theme === "light") {
      root.setAttribute("data-theme", "light");
    } else {
      root.removeAttribute("data-theme");
    }
    if (toggleBtn) {
      toggleBtn.setAttribute(
        "aria-label",
        theme === "light" ? "切換至深色模式" : "切換至亮色模式"
      );
      toggleBtn.innerHTML =
        theme === "light"
          ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>'
          : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>';
    }
  }

  const saved = localStorage.getItem(STORAGE_KEY) || "dark";
  applyTheme(saved);

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      localStorage.setItem(STORAGE_KEY, next);
      applyTheme(next);
    });
  }

  // Tag filtering for Projects & Dev Log pages
  const filterChips = document.querySelectorAll(".filter-chip");
  const filterItems = document.querySelectorAll("[data-tags]");
  if (filterChips.length && filterItems.length) {
    filterChips.forEach((chip) => {
      chip.addEventListener("click", () => {
        const selected = chip.getAttribute("data-filter");
        filterChips.forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        filterItems.forEach((item) => {
          const tags = (item.getAttribute("data-tags") || "").split("|");
          item.style.display =
            selected === "all" || tags.includes(selected) ? "" : "none";
        });
      });
    });
  }

  // Copy button for code blocks
  document.querySelectorAll(".prose .highlight").forEach((block) => {
    const btn = document.createElement("button");
    btn.className = "copy-code-btn";
    btn.type = "button";
    btn.textContent = "Copy";
    btn.addEventListener("click", async () => {
      const code = block.querySelector("pre")?.innerText || "";
      try {
        await navigator.clipboard.writeText(code);
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = "Copy"), 1500);
      } catch {
        btn.textContent = "Failed";
      }
    });
    block.appendChild(btn);
  });

  // Image click-to-zoom lightbox
  const lightbox = document.getElementById("lightbox");
  const lightboxImg = document.getElementById("lightbox-img");
  if (lightbox && lightboxImg) {
    document.querySelectorAll(".prose img").forEach((img) => {
      img.addEventListener("click", () => {
        lightboxImg.src = img.src;
        lightboxImg.alt = img.alt || "";
        lightbox.classList.add("open");
      });
    });
    lightbox.addEventListener("click", () => lightbox.classList.remove("open"));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") lightbox.classList.remove("open");
    });
  }
})();
