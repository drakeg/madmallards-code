/* Shared white-label identity on login, workbench, and admin configuration. */
(() => {
  "use strict";
  const DEFAULT_LOGO = "/static/brand/mad-mallard-code-logo.svg";
  const byId = (id) => document.getElementById(id);
  const validColor = (value) => /^#[0-9a-fA-F]{6}$/.test(value);
  let currentBrand = null;

  function paint(brand) {
    currentBrand = brand;
    document.title = brand.product_name + " | By " + brand.company_name;
    const root = document.documentElement;
    for (const [variable, color] of [["--brand-primary", brand.primary_color],
                                     ["--brand-accent", brand.accent_color]]) {
      if (validColor(color)) root.style.setProperty(variable, color);
    }
    const prompt = byId("prompt");
    if (prompt) prompt.placeholder = "Ask " + brand.product_name + " anything…";
    const company = byId("brand-login-company");
    if (company) company.textContent = brand.company_name;
    const tagline = byId("brand-login-tagline");
    if (tagline) tagline.textContent = brand.tagline;
    const logo = brand.logo_url;
    const replacements = [
      [document.querySelector(".brand-art"), document.querySelector(".brand-fallback")],
      [document.querySelector(".welcome-brand img"), document.querySelector(".welcome-brand-fallback")],
      [document.querySelector(".login-logo"), document.querySelector(".login-brand-fallback")],
    ];
    for (const [img, fallback] of replacements) {
      if (!img) continue;
      if (logo) {
        img.src = logo;
        img.alt = brand.product_name + " by " + brand.company_name;
        img.hidden = false;
        if (fallback) fallback.hidden = true;
      } else {
        img.hidden = true;
        if (fallback) {
          fallback.hidden = false;
          fallback.textContent = brand.product_name;
          const company = document.createElement("small");
          company.textContent = brand.company_name;
          fallback.appendChild(company);
        }
      }
    }
    const favicon = document.querySelector('link[rel="icon"]');
    if (favicon) {
      favicon.href = brand.favicon_url || "/static/brand/neutral-favicon.svg";
      if (brand.custom_logo) favicon.removeAttribute("type");
      else favicon.type = "image/svg+xml";
    }
    const home = document.querySelector(".brand-lockup");
    if (home) home.setAttribute("aria-label", brand.product_name + " home");
  }

  async function loadBrand() {
    try {
      const response = await fetch("/api/v1/branding", {cache: "no-store"});
      if (!response.ok) throw new Error("Brand configuration unavailable");
      paint(await response.json());
    } catch (_) {
      // Original product branding remains the safe, available default.
    }
  }

  function fillForm(brand) {
    for (const field of ["product_name", "company_name", "tagline"]) {
      byId({product_name:"brand-product",company_name:"brand-company",tagline:"brand-tagline"}[field]).value = brand[field];
    }
    byId("brand-primary").value = brand.primary_color;
    byId("brand-accent").value = brand.accent_color;
    byId("brand-logo-file").value = "";
    byId("brand-feedback").textContent = "";
  }

  async function api(url, method, body) {
    const response = await fetch(url, {
      method,
      headers: body ? {"Content-Type":"application/json"} : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Unable to update branding");
    return result;
  }

  async function encodeImage(file) {
    if (file.size > 512 * 1024) throw new Error("Logo must be under 512 KB");
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      throw new Error("Use a PNG, JPEG or WebP file");
    }
    const base64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error("Could not read logo"));
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.readAsDataURL(file);
    });
    return base64;
  }

  async function initAdmin() {
    const button = byId("brand-settings");
    const dialog = byId("brand-dialog");
    if (!button || !dialog) return;
    try {
      const access = await fetch("/api/v1/branding/access");
      if (!access.ok || !(await access.json()).is_admin) return;
      button.hidden = false;
    } catch (_) {
      return;
    }
    button.addEventListener("click", () => {
      if (currentBrand) fillForm(currentBrand);
      dialog.showModal();
    });
    byId("brand-close").addEventListener("click", () => dialog.close());
    byId("brand-clear-logo").addEventListener("click", async () => {
      const feedback = byId("brand-feedback");
      try {
        paint(await api("/api/v1/branding/logo", "DELETE"));
        feedback.textContent = "Custom logo cleared.";
      } catch (error) { feedback.textContent = error.message; }
    });
    byId("brand-export").addEventListener("click", async () => {
      const feedback = byId("brand-feedback");
      try {
        const pack = await api("/api/v1/branding/export", "GET");
        const file = new Blob([JSON.stringify(pack, null, 2)], {type:"application/json"});
        const url = URL.createObjectURL(file);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = "brand-package.json";
        anchor.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        feedback.textContent = "Exported a credential-free brand package.";
      } catch (error) { feedback.textContent = error.message; }
    });
    byId("brand-import").addEventListener("click", async () => {
      const feedback = byId("brand-feedback");
      const field = byId("brand-import-file");
      if (!field.files.length) {
        feedback.textContent = "Choose a brand-package.json file first.";
        return;
      }
      if (field.files[0].size > 900000) {
        feedback.textContent = "Brand package is too large.";
        return;
      }
      if (!window.confirm("Replace the current brand settings and logo with this package?")) return;
      try {
        const data = JSON.parse(await field.files[0].text());
        await api("/api/v1/branding/import", "PUT", data);
        feedback.textContent = "Imported brand package. Refreshing…";
        window.location.reload();
      } catch (error) { feedback.textContent = error.message; }
    });
    byId("brand-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const feedback = byId("brand-feedback");
      const submit = byId("brand-save");
      submit.disabled = true;
      feedback.textContent = "Saving branding…";
      try {
        const fields = {
          product_name: byId("brand-product").value,
          company_name: byId("brand-company").value,
          tagline: byId("brand-tagline").value,
          primary_color: byId("brand-primary").value,
          accent_color: byId("brand-accent").value,
        };
        const imageFile = byId("brand-logo-file").files[0];
        const encoded = imageFile ? await encodeImage(imageFile) : null;
        await api("/api/v1/branding", "PUT", fields);
        if (encoded) await api("/api/v1/branding/logo", "PUT", {content_base64:encoded});
        feedback.textContent = "Saved. Updating the interface…";
        await loadBrand();
        window.location.reload();
      } catch (error) {
        feedback.textContent = error.message;
      } finally {
        submit.disabled = false;
      }
    });
  }

  void loadBrand().then(initAdmin);
})();
