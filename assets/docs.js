(function () {
  "use strict";

  const docs = {
    overview: { title: "Project overview", path: "README.md" },
    backend: { title: "API and backend", path: "docs/backend.md" },
    scheduling: { title: "Check schedule", path: "docs/check-scheduling.md" },
    dataset: { title: "Dataset and sources", path: "docs/dataset.md" },
    forecast: { title: "Forecast methods", path: "docs/forecast.md" },
    "auto-buy": { title: "Automation boundaries", path: "docs/auto-buy.md" },
  };

  function inline(text) {
    const tokens = [];
    const keep = (html) => `\u0000${tokens.push(html) - 1}\u0000`;
    let value = text.replace(/`([^`]+)`/g, (_, code) => keep(`<code>${escapeHtml(code)}</code>`));
    value = value.replace(/!?\[([^\]]+)\]\(([^)]+)\)/g, (_, label, href) => {
      const docKey = Object.keys(docs).find((key) => docs[key].path === href.replace(/^\.\//, ""));
      const safeHref = docKey ? `docs.html?doc=${docKey}` : /^(https?:|mailto:|#|\/)/i.test(href) ? href : `https://github.com/sanketmuchhala/rtx-tracker/blob/main/${href.replace(/^\.\//, "")}`;
      return keep(`<a href="${escapeAttr(safeHref)}">${escapeHtml(label)}</a>`);
    });
    value = escapeHtml(value)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>");
    return value.replace(/\u0000(\d+)\u0000/g, (_, index) => tokens[Number(index)]);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  }
  function escapeAttr(value) { return escapeHtml(value); }
  function isTableRow(line) { return /^\s*\|.*\|\s*$/.test(line); }
  function cells(line) { return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim()); }
  function isTableRule(line) { return isTableRow(line) && cells(line).every((cell) => /^:?-{3,}:?$/.test(cell)); }

  function renderMarkdown(source) {
    const lines = source.replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^```/.test(line.trim())) {
        const block = [];
        i++;
        while (i < lines.length && !/^```/.test(lines[i].trim())) block.push(lines[i++]);
        i++;
        out.push(`<pre><code>${escapeHtml(block.join("\n"))}</code></pre>`);
        continue;
      }
      const heading = line.match(/^(#{1,6})\s+(.+?)\s*#*$/);
      if (heading) {
        const level = heading[1].length;
        const id = heading[2].toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
        out.push(`<h${level} id="${id}">${inline(heading[2])}</h${level}>`);
        i++; continue;
      }
      if (/^\s*([-*_])\1\1+\s*$/.test(line)) { out.push("<hr>"); i++; continue; }
      if (isTableRow(line) && i + 1 < lines.length && isTableRule(lines[i + 1])) {
        const headers = cells(line); i += 2;
        const rows = [];
        while (i < lines.length && isTableRow(lines[i])) { rows.push(cells(lines[i++])); }
        out.push(`<table><thead><tr>${headers.map((cell) => `<th>${inline(cell)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${headers.map((_, column) => `<td>${inline(row[column] || "")}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
        continue;
      }
      if (/^\s*>/.test(line)) {
        const quote = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) quote.push(lines[i++].replace(/^\s*>\s?/, ""));
        out.push(`<blockquote>${quote.map((part) => `<p>${inline(part)}</p>`).join("")}</blockquote>`);
        continue;
      }
      const list = line.match(/^\s*([-*+] |\d+\. )/);
      if (list) {
        const ordered = /^\d/.test(list[1]);
        const tag = ordered ? "ol" : "ul";
        const items = [];
        while (i < lines.length && /^\s*([-*+] |\d+\. )/.test(lines[i])) items.push(`<li>${inline(lines[i++].replace(/^\s*(?:[-*+] |\d+\. )/, ""))}</li>`);
        out.push(`<${tag}>${items.join("")}</${tag}>`);
        continue;
      }
      const paragraph = [line.trim()]; i++;
      while (i < lines.length && lines[i].trim() && !/^(#{1,6}\s|```|\s*>|\s*([-*+] |\d+\. ))/.test(lines[i]) && !(isTableRow(lines[i]) && i + 1 < lines.length && isTableRule(lines[i + 1]))) paragraph.push(lines[i++].trim());
      out.push(`<p>${inline(paragraph.join(" "))}</p>`);
    }
    return out.join("\n");
  }

  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      const target = document.getElementById(button.dataset.copy);
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.textContent);
        button.textContent = "Copied";
        window.setTimeout(() => { button.textContent = "Copy"; }, 1400);
      } catch (_) { button.textContent = "Select to copy"; }
    });
  });

  const container = document.getElementById("docs-content");
  if (!container) return;
  const selected = new URLSearchParams(window.location.search).get("doc") || "overview";
  const doc = docs[selected] || docs.overview;
  document.querySelectorAll("[data-doc]").forEach((link) => {
    if (link.dataset.doc === (docs[selected] ? selected : "overview")) link.setAttribute("aria-current", "page");
  });
  document.title = `${doc.title} · RTX 5090 FE Tracker`;
  fetch(doc.path, { cache: "no-cache" })
    .then((response) => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.text(); })
    .then((markdown) => { container.innerHTML = renderMarkdown(markdown); })
    .catch(() => { container.innerHTML = `<h1>Documentation unavailable</h1><p>Could not load this document right now. Please try again later.</p><p><a href="https://github.com/sanketmuchhala/rtx-tracker">Open the tracker repository</a></p>`; });
}());
