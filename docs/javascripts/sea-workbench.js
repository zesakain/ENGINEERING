/* ==========================================================================
   Systems Engineering Academy — Workbench Enhancements
   ========================================================================== */

(function () {
  const LANG_LABELS = {
    bash: "Bash",
    sh: "Shell",
    shell: "Shell",
    console: "Terminal",
    zsh: "Zsh",
    yaml: "YAML",
    yml: "YAML",
    json: "JSON",
    toml: "TOML",
    ini: "INI",
    nginx: "Nginx",
    sql: "SQL",
    c: "C",
    python: "Python",
    py: "Python",
    dockerfile: "Dockerfile",
    docker: "Dockerfile",
    ansible: "Ansible",
    ldif: "LDIF",
    conf: "Config",
    text: "Output",
    plaintext: "Output",
    diff: "Diff",
    xml: "XML",
    hcl: "HCL",
    terraform: "Terraform"
  };

  const TERMINAL_LANGS = new Set(["bash", "sh", "shell", "console", "zsh"]);
  const OUTPUT_LANGS = new Set(["text", "plaintext"]);
  const CONFIG_LANGS = new Set(["yaml", "yml", "ini", "toml", "nginx", "conf", "ldif", "hcl", "xml"]);

  function detectLanguage(highlightEl) {
    const classes = Array.from(highlightEl.classList);
    const codeEl = highlightEl.querySelector("code");
    if (codeEl) {
      classes.push(...Array.from(codeEl.classList));
    }
    for (const cls of classes) {
      if (cls.startsWith("language-")) {
        return cls.replace("language-", "").toLowerCase();
      }
    }
    return "text";
  }

  function detectConfigPath(codeEl) {
    if (!codeEl) return null;
    const firstLines = codeEl.textContent.split("\n").slice(0, 3);
    for (const line of firstLines) {
      const trimmed = line.trim();
      const match = trimmed.match(/^(?:#|;|\/\/)\s*(?:file:\s*)?(\/(?:etc|usr|var|opt|home|root|etc\/[a-zA-Z0-9_.-]+)[/\w.-]*)/);
      if (match) {
        return match[1];
      }
    }
    return null;
  }

  function enhanceCodeBlocks(root) {
    const blocks = root.querySelectorAll(".md-typeset .highlight");
    blocks.forEach((block) => {
      if (block.dataset.seaEnhanced === "true") return;
      block.dataset.seaEnhanced = "true";

      const pre = block.querySelector("pre");
      const code = block.querySelector("code");
      if (!pre || !code) return;

      const lang = detectLanguage(block);
      const filePath = detectConfigPath(code);
      const label = LANG_LABELS[lang] || lang.toUpperCase();

      const header = document.createElement("div");
      header.className = "sea-code-header";

      const meta = document.createElement("div");
      meta.className = "sea-code-meta";

      const badge = document.createElement("span");
      badge.className = "sea-code-lang";
      if (filePath || CONFIG_LANGS.has(lang)) {
        badge.classList.add("sea-code-lang--config");
      } else if (TERMINAL_LANGS.has(lang)) {
        badge.classList.add("sea-code-lang--terminal");
      } else if (OUTPUT_LANGS.has(lang)) {
        badge.classList.add("sea-code-lang--output");
      }
      badge.textContent = label;
      meta.appendChild(badge);

      if (filePath) {
        const fileEl = document.createElement("span");
        fileEl.className = "sea-code-file";
        fileEl.textContent = filePath;
        fileEl.title = filePath;
        meta.appendChild(fileEl);
      }

      header.appendChild(meta);

      const codeNav = block.querySelector(".md-code__nav");
      const clipboardBtn = block.querySelector('.md-code__button[data-md-type="copy"], .md-clipboard');
      if (codeNav) {
        header.appendChild(codeNav);
      } else if (clipboardBtn) {
        header.appendChild(clipboardBtn);
      }

      if (clipboardBtn) {
        clipboardBtn.addEventListener("click", () => {
          clipboardBtn.classList.add("sea-copied");
          window.clearTimeout(clipboardBtn._seaCopyTimer);
          clipboardBtn._seaCopyTimer = window.setTimeout(() => {
            clipboardBtn.classList.remove("sea-copied");
          }, 1800);
        });
      }

      pre.insertBefore(header, pre.firstChild);
    });
  }

  function enhanceInlineCommands(root) {
    const cliPattern = /^(\/[a-zA-Z0-9_.-]+|(?:sudo|ip|ss|nft|iptables|systemctl|journalctl|dig|openssl|ansible|ansible-playbook|kubectl|virsh|podman|docker|git|tcpdump|chronyc|ldapsearch|postconf|doveadm|nginx|haproxy|promtool|auditctl|sysctl)\b)/;
    const inlineCodes = root.querySelectorAll(".md-typeset p code, .md-typeset li code, .md-typeset td code");

    inlineCodes.forEach((el) => {
      if (el.closest("pre") || el.closest("a") || el.dataset.seaInline === "true") return;
      const text = el.textContent.trim();
      if (text.length < 4 || !cliPattern.test(text)) return;

      el.dataset.seaInline = "true";
      el.classList.add("sea-inline-copyable");
      el.title = "Click to copy";

      el.addEventListener("click", () => {
        if (!navigator.clipboard) return;
        navigator.clipboard.writeText(text).then(() => {
          el.classList.add("sea-inline-copied");
          window.clearTimeout(el._seaInlineTimer);
          el._seaInlineTimer = window.setTimeout(() => {
            el.classList.remove("sea-inline-copied");
          }, 1200);
        });
      });
    });
  }

  function styleMermaidElement(diagram) {
    const svgStyle = `
      svg {
        display: block !important;
        max-width: none !important;
        min-width: 640px !important;
        width: auto !important;
        height: auto !important;
        font-size: 15px !important;
      }
    `;
    if (diagram.shadowRoot && !diagram.shadowRoot.querySelector("#sea-mermaid-style")) {
      const style = document.createElement("style");
      style.id = "sea-mermaid-style";
      style.textContent = svgStyle;
      diagram.shadowRoot.appendChild(style);
    }
  }

  function enhanceMermaidDiagrams(root) {
    const diagrams = root.querySelectorAll(".md-typeset .mermaid");
    diagrams.forEach((diagram) => {
      styleMermaidElement(diagram);
      if (diagram.closest(".sea-diagram-wrap")) return;

      const wrap = document.createElement("div");
      wrap.className = "sea-diagram-wrap";

      const toolbar = document.createElement("div");
      toolbar.className = "sea-diagram-toolbar";

      const title = document.createElement("span");
      title.textContent = "DIAGRAM (scroll or zoom)";

      const controls = document.createElement("div");
      controls.className = "sea-diagram-controls";

      let scale = 1;
      const applyScale = () => {
        diagram.style.transform = `scale(${scale.toFixed(2)})`;
        resetBtn.textContent = `${Math.round(scale * 100)}%`;
      };

      const zoomOutBtn = document.createElement("button");
      zoomOutBtn.type = "button";
      zoomOutBtn.className = "sea-diagram-btn";
      zoomOutBtn.textContent = "-";
      zoomOutBtn.title = "Zoom out";
      zoomOutBtn.addEventListener("click", () => {
        scale = Math.max(0.6, scale - 0.2);
        applyScale();
      });

      const resetBtn = document.createElement("button");
      resetBtn.type = "button";
      resetBtn.className = "sea-diagram-btn";
      resetBtn.textContent = "100%";
      resetBtn.title = "Reset zoom";
      resetBtn.addEventListener("click", () => {
        scale = 1;
        applyScale();
      });

      const zoomInBtn = document.createElement("button");
      zoomInBtn.type = "button";
      zoomInBtn.className = "sea-diagram-btn";
      zoomInBtn.textContent = "+";
      zoomInBtn.title = "Zoom in";
      zoomInBtn.addEventListener("click", () => {
        scale = Math.min(2.2, scale + 0.2);
        applyScale();
      });

      controls.append(zoomOutBtn, resetBtn, zoomInBtn);
      toolbar.append(title, controls);

      const viewport = document.createElement("div");
      viewport.className = "sea-diagram-viewport";

      diagram.parentNode.insertBefore(wrap, diagram);
      viewport.appendChild(diagram);
      wrap.append(toolbar, viewport);
      styleMermaidElement(diagram);
    });
  }

  function initWorkbench() {
    enhanceCodeBlocks(document);
    enhanceInlineCommands(document);
    enhanceMermaidDiagrams(document);
    // Re-check after async Mermaid rendering completes
    window.setTimeout(() => enhanceMermaidDiagrams(document), 450);
    window.setTimeout(() => enhanceMermaidDiagrams(document), 1200);
  }

  if (typeof document$ !== "undefined") {
    document$.subscribe(() => {
      initWorkbench();
    });
  } else {
    document.addEventListener("DOMContentLoaded", initWorkbench);
  }
})();
