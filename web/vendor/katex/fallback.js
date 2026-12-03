/* Local graceful math fallback if KaTeX cannot initialize */
(function () {
  window.RHMathFallback = {
    renderElement(root) {
      if (!root) return;
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
      const nodes = [];
      let n;
      while ((n = walker.nextNode())) {
        if (!n.parentElement) continue;
        const tag = n.parentElement.tagName;
        if (tag === 'CODE' || tag === 'PRE' || tag === 'SCRIPT' || tag === 'STYLE') continue;
        if (n.nodeValue && n.nodeValue.indexOf('$') !== -1) nodes.push(n);
      }
      nodes.forEach((node) => {
        const text = node.nodeValue || '';
        const parts = text.split(/(\$\$[\s\S]+?\$\$|\$[^$\n]+?\$)/g);
        if (parts.length <= 1) return;
        const frag = document.createDocumentFragment();
        parts.forEach((part) => {
          if (!part) return;
          if (part.startsWith('$$') && part.endsWith('$$')) {
            const pre = document.createElement('div');
            pre.className = 'tex-fallback tex-block';
            pre.textContent = part.slice(2, -2).trim();
            frag.appendChild(pre);
          } else if (part.startsWith('$') && part.endsWith('$')) {
            const code = document.createElement('code');
            code.className = 'tex-fallback tex-inline';
            code.textContent = part.slice(1, -1).trim();
            frag.appendChild(code);
          } else {
            frag.appendChild(document.createTextNode(part));
          }
        });
        node.parentNode.replaceChild(frag, node);
      });
    },
  };
})();
