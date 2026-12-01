'use strict';

// Tokenize math before Markdown interprets underscores, stars and backslashes.
window.renderResearchPaper = function renderResearchPaper(markdown, target) {
  const formulas = [];
  function extension(name, level, startPattern, pattern, display) {
    return {
      name,
      level,
      start(src) {
        return src.search(startPattern);
      },
      tokenizer(src) {
        const match = pattern.exec(src);
        if (match) return { type: name, raw: match[0], formula: match[1] };
      },
      renderer(token) {
        const index = formulas.push({ source: token.formula, display }) - 1;
        return '<span data-equation="' + index + '"></span>';
      }
    };
  }
  const parser = new window.marked.Marked({
    extensions: [
      extension('blockDollar', 'block', /\$\$/, /^\$\$([\s\S]+?)\$\$(?:[ \t]*\n)?/, true),
      extension('blockBracket', 'block', /\\\[/, /^\\\[([\s\S]+?)\\\](?:[ \t]*\n)?/, true),
      extension('inlineDisplay', 'inline', /\$\$/, /^\$\$([\s\S]+?)\$\$/, true),
      extension('inlineDollar', 'inline', /\$/, /^\$(?![\s$])((?:\\.|[^\n$\\])+?)(?<!\s)\$(?!\d)/, false),
      extension('inlineParen', 'inline', /\\\(/, /^\\\(([\s\S]+?)\\\)/, false)
    ]
  });
  const safe = window.DOMPurify.sanitize(parser.parse(String(markdown)), {
    ALLOWED_TAGS: [
      'p',
      'br',
      'hr',
      'strong',
      'em',
      'del',
      'h1',
      'h2',
      'h3',
      'h4',
      'h5',
      'h6',
      'ul',
      'ol',
      'li',
      'pre',
      'code',
      'blockquote',
      'a',
      'table',
      'thead',
      'tbody',
      'tr',
      'th',
      'td',
      'span',
      'sup',
      'sub'
    ],
    ALLOWED_ATTR: ['href', 'start', 'data-equation'],
    ALLOW_DATA_ATTR: false,
    RETURN_DOM_FRAGMENT: true
  });
  target.replaceChildren(safe);
  target.querySelectorAll('a').forEach((a) => {
    let permitted = false;
    try {
      permitted = ['http:', 'https:'].includes(new URL(a.getAttribute('href')).protocol);
    } catch {}
    if (!permitted) a.removeAttribute('href');
    else {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
    }
  });
  target.querySelectorAll('[data-equation]').forEach((node) => {
    const eq = formulas[Number(node.dataset.equation)];
    if (!eq) return;
    window.katex.render(eq.source, node, {
      displayMode: eq.display,
      throwOnError: false,
      trust: false,
      maxExpand: 1000
    });
  });
};
