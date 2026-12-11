(function () {
  const data = window.SITE_DATA;
  if (!data?.profile || !data?.sections) {
    document.documentElement.classList.add("data-unavailable");
    return;
  }

  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  };
  // Remove each DOI when its proceedings become available.
  const pendingDois = new Set([
    "10.1145/3857223.3862997",
    "10.1145/3857223.3863014",
  ]);
  document.title = `${data.profile.name} | Curriculum Vitae`;
  document.querySelectorAll("[data-field='name']").forEach((node) => { node.textContent = data.profile.name; });
  document.querySelectorAll("[data-profile-updated]").forEach((node) => {
    node.textContent = data.profile.updated ? `Updated on ${data.profile.updated}` : "";
    node.hidden = !data.profile.updated;
  });
  const email = data.profile.contact?.find((item) => item.label === "Email")?.value?.split("|")[0]?.trim();
  if (email) document.querySelectorAll('a[href^="mailto:"]').forEach((link) => { link.href = `mailto:${email}`; });

  const contact = document.querySelector("[data-profile-contact]");
  (data.profile.contact || []).forEach((item) => {
    const row = el("div");
    const label = el("dt");
    if (item.url) {
      const link = el("a", "", item.label);
      link.href = item.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      label.appendChild(link);
    } else {
      label.textContent = item.label;
    }
    row.appendChild(label);
    const value = el("dd");
    if (item.label === "Email") {
      item.value.split("|").map((address) => address.trim()).filter(Boolean).forEach((address) => {
        const link = el("a", "contact-line", address);
        link.href = `mailto:${address}`;
        value.appendChild(link);
      });
    } else {
      value.textContent = item.value;
    }
    row.appendChild(value);
    contact?.appendChild(row);
  });

  const headshot = document.querySelector("[data-headshot]");
  const fallback = document.querySelector("[data-headshot-fallback]");
  const showFallback = () => { if (headshot) headshot.hidden = true; if (fallback) fallback.hidden = false; };
  headshot?.addEventListener("error", showFallback, { once: true });
  if (headshot?.complete && headshot.naturalWidth === 0) showFallback();

  const sectionIds = {
    "Education": "education",
    "Research Interests": "research-interests",
    "Academic Appointments": "appointments",
    "Professional Experience": "professional-experience",
    "Refereed Journal Articles": "publications",
    "Research and Grant Experience": "grants",
    "Courses Taught and Other Teaching Experience": "teaching",
    "Professional and Community Service": "service",
  };
  const linkDois = (html) => html.replace(/https:\/\/doi\.org\/[^\s<]+/g, (url, offset) => {
    const doi = url.replace("https://doi.org/", "").replace(/[.,;]+$/, "").toLowerCase();
    const alreadyNoted = /^\s*\(DOI not yet active\)/i.test(html.slice(offset + url.length));
    const note = pendingDois.has(doi) && !alreadyNoted ? " (DOI not yet active)" : "";
    return `<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a>${note}`;
  });
  const profileLines = document.querySelector("[data-profile-lines]");
  data.profileLines?.forEach((line) => profileLines?.appendChild(el("p", "", line)));
  const cv = document.querySelector("[data-cv-document]");
  data.documentSections?.forEach((source) => {
    const section = el("section", "pdf-section");
    section.id = sectionIds[source.key] || source.key.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/-$/, "");
    section.appendChild(el("h2", "", source.heading));
    source.blocks.forEach((block) => {
      const item = el(block.type === "subheading" ? "h3" : "div", `pdf-${block.type}`);
      if (block.type === "dated" || block.type === "publication") {
        const prefix = el("div", "pdf-prefix");
        if (block.type === "dated") prefix.innerHTML = block.date;
        else prefix.textContent = block.label;
        item.appendChild(prefix);
      }
      const body = el("div", "pdf-body");
      body.innerHTML = linkDois(block.html);
      const doi = body.textContent.match(/https:\/\/doi\.org\/(\S+)/i)?.[1]?.replace(/[.,;]+$/, "").toLowerCase();
      const fullText = doi && data.fullText?.[doi];
      if (fullText) {
        const link = el("a", "publication-download");
        link.title = "Download full text (PDF)";
        link.setAttribute("aria-label", link.title);
        link.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 3v12m-5-5 5 5 5-5M5 16v5h14v-5"/></svg>';
        link.href = fullText.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.dataset.goatcounterClick = `paper-${doi}`;
        link.dataset.goatcounterTitle = `Full text: ${doi}`;
        body.append(" ", link);
      }
      item.appendChild(body);
      section.appendChild(item);
    });
    cv?.appendChild(section);
  });

  const navToggle = document.querySelector(".nav-toggle");
  const navLinks = document.querySelector(".nav-links");
  navToggle?.addEventListener("click", () => {
    const open = navLinks.classList.toggle("is-open");
    navToggle.setAttribute("aria-expanded", String(open));
  });
  navLinks?.addEventListener("click", (event) => {
    if (event.target.closest("a")) { navLinks.classList.remove("is-open"); navToggle?.setAttribute("aria-expanded", "false"); }
  });
})();
