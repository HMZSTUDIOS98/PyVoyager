(() => {
  // Render release Markdown using DOM nodes. Raw HTML is displayed as text.
  function inline(parent, text) {
    const tokens = /(`[^`\n]+`|\*\*[^*\n]+\*\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\)|\*[^*\n]+\*)/g;
    let end = 0;
    for (const match of text.matchAll(tokens)) {
      parent.append(document.createTextNode(text.slice(end, match.index)));
      const token = match[0];
      let node;
      if (token.startsWith('`')) {
        node = document.createElement('code');
        node.textContent = token.slice(1, -1);
      } else if (token.startsWith('**') || token.startsWith('*')) {
        const bold = token.startsWith('**');
        node = document.createElement(bold ? 'strong' : 'em');
        node.textContent = token.slice(bold ? 2 : 1, bold ? -2 : -1);
      } else {
        const parts = token.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/);
        node = document.createElement('a');
        node.textContent = parts[1];
        node.href = parts[2];
        node.target = '_blank';
        node.rel = 'noopener noreferrer';
      }
      parent.append(node);
      end = match.index + token.length;
    }
    parent.append(document.createTextNode(text.slice(end)));
  }
  function render(text) {
    const root = document.createElement('div');
    root.className = 'github-release-notes';
    const lines = String(text || '').replace(/\r\n?/g, '\n').split('\n');
    let list = null, paragraph = [], fence = null, code = [];
    const flush = () => {
      if (paragraph.length) {
        const p = document.createElement('p');
        inline(p, paragraph.join(' '));
        root.append(p);
        paragraph = [];
      }
    };
    const flushCode = () => {
      const pre = document.createElement('pre'), child = document.createElement('code');
      child.textContent = code.join('\n');
      pre.append(child);
      root.append(pre);
      code = [];
    };
    for (const line of lines) {
      const marker = line.match(/^\s*(```|~~~)/);
      if (fence) {
        if (marker && marker[1] === fence) { flushCode(); fence = null; }
        else code.push(line);
        continue;
      }
      if (marker) { flush(); list = null; fence = marker[1]; continue; }
      if (!line.trim()) { flush(); list = null; continue; }
      const heading = line.match(/^\s*(#{1,6})\s+(.+?)(?:\s+#+)?\s*$/);
      const item = line.match(/^\s*([-*+]|\d+\.)\s+(.+)$/);
      const quote = line.match(/^>\s?(.*)$/);
      if (heading) {
        flush(); list = null;
        const h = document.createElement('h' + Math.min(6, heading[1].length + 3));
        inline(h, heading[2]); root.append(h);
      } else if (item) {
        flush();
        const tag = /\d/.test(item[1]) ? 'ol' : 'ul';
        if (!list || list.tagName.toLowerCase() !== tag) {
          list = document.createElement(tag); root.append(list);
        }
        const li = document.createElement('li');
        inline(li, item[2]); list.append(li);
      } else if (quote) {
        flush(); list = null;
        const q = document.createElement('blockquote');
        inline(q, quote[1]); root.append(q);
      } else {
        list = null;
        paragraph.push(line.trim());
      }
    }
    flush();
    if (fence) flushCode();
    return root;
  }
  window.HMZMarkdown = { render };
})();
