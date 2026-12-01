"""In-page JavaScript that finds structured data: recipe rows, repeated lists and JSON-LD.

It runs with ``page.evaluate(DATASET_SCRIPT, {recipe, detect, maxRows})`` and only returns raw
values; ``backend.app.services.datasets`` turns them into API models. Recipes only ever contain
CSS selectors and attribute names, so no user-supplied code runs in the page.
"""

DATASET_SCRIPT = r"""
({ recipe, detect, maxRows }) => {
  const SKIP = "script, style, noscript, template, svg, head, iframe";
  const STATE_CLASS = /^(active|current|selected|open|show|hide|hidden|visible|disabled|first|last|odd|even|is-|has-|js-)/i;
  const clean = (value) => (value || "").replace(/\s+/g, " ").trim();
  const absolute = (value) => {
    if (!value) return "";
    try {
      return new URL(value, document.baseURI).href;
    } catch {
      return "";
    }
  };
  const escapeCss = (value) => {
    try {
      return CSS.escape(value);
    } catch {
      return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
    }
  };
  const valueOf = (element, attribute) => {
    if (attribute === "text") return clean(element.innerText || element.textContent);
    if (attribute === "href") return absolute(element.getAttribute("href"));
    if (attribute === "src") {
      return absolute(element.currentSrc || element.getAttribute("src") || element.getAttribute("data-src"));
    }
    return clean(element.getAttribute(attribute));
  };
  const isValidSelector = (selector) => {
    try {
      document.createDocumentFragment().querySelector(selector);
      return true;
    } catch {
      return false;
    }
  };
  const usefulClasses = (element) =>
    Array.from(element.classList).filter((name) => !STATE_CLASS.test(name) && !/\d{3,}/.test(name) && name.length < 40);
  const segment = (element) => {
    const [first] = usefulClasses(element);
    const tag = element.tagName.toLowerCase();
    if (first) return `${tag}.${escapeCss(first)}`;
    // A bare tag would also match its classed siblings (span vs span.text), so exclude them.
    return element.hasAttribute("class") ? tag : `${tag}:not([class])`;
  };

  const result = { recipe: null, detected: [], jsonld: [] };

  // 1. Recipe: one row per item, one value (or list) per field.
  if (recipe) {
    const errors = [];
    let items = [];
    if (isValidSelector(recipe.itemSelector)) {
      items = Array.from(document.querySelectorAll(recipe.itemSelector));
    } else {
      errors.push(`The item selector "${recipe.itemSelector}" is not valid CSS.`);
    }
    const broken = new Set();
    for (const field of recipe.fields) {
      if (field.selector && !isValidSelector(field.selector)) {
        broken.add(field.name);
        errors.push(`The selector for "${field.name}" is not valid CSS.`);
      }
    }
    const rows = items.slice(0, maxRows).map((item) => {
      const row = {};
      for (const field of recipe.fields) {
        if (broken.has(field.name)) {
          row[field.name] = field.multiple ? [] : null;
          continue;
        }
        const elements = field.selector ? Array.from(item.querySelectorAll(field.selector)) : [item];
        const values = elements.map((element) => valueOf(element, field.attribute)).filter(Boolean);
        row[field.name] = field.multiple ? values : values[0] ?? null;
      }
      return row;
    });
    result.recipe = { rows, total: items.length, errors };
  }

  // 2. Detection: sibling elements that share a tag and class signature, three or more times.
  if (detect && document.body) {
    const signature = (element) =>
      element.tagName.toLowerCase() +
      usefulClasses(element)
        .sort()
        .map((name) => `.${escapeCss(name)}`)
        .join("");
    const inChrome = (element) =>
      Boolean(element.closest("nav, header, footer, aside, [role=navigation], [role=menu], [role=menubar]"));

    const groups = [];
    let visited = 0;
    for (const parent of document.body.querySelectorAll("*")) {
      if (++visited > 8000) break;
      if (parent.children.length < 3 || parent.matches(SKIP)) continue;
      const bySignature = new Map();
      for (const child of parent.children) {
        if (child.matches(SKIP)) continue;
        const key = signature(child);
        if (!bySignature.has(key)) bySignature.set(key, []);
        bySignature.get(key).push(child);
      }
      for (const [key, items] of bySignature) {
        if (items.length < 3) continue;
        const texts = items.map((item) => clean(item.innerText || item.textContent)).filter((text) => text.length >= 3);
        if (texts.length < 3) continue;
        groups.push({ parent, items, signature: key, averageText: texts.reduce((n, t) => n + t.length, 0) / texts.length });
      }
    }

    // Relative paths (tag.class chains) from an item to each descendant carrying a value.
    const relativePath = (item, element) => {
      const parts = [];
      let current = element;
      while (current && current !== item && parts.length < 6) {
        parts.unshift(segment(current));
        current = current.parentElement;
      }
      return current === item ? parts.join(" ") : null;
    };

    const inferColumns = (items) => {
      const stats = new Map();
      const pathCounts = [];
      const perItem = items.map((item) => {
        const values = new Map();
        const counts = new Map();
        pathCounts.push(counts);
        const add = (path, attribute, value, order) => {
          if (!value) return;
          const key = `${path}|${attribute}`;
          if (!values.has(key)) values.set(key, []);
          values.get(key).push(value);
          const stat = stats.get(key) || { path, attribute, items: 0, multiple: false, order };
          stat.order = Math.min(stat.order, order);
          stats.set(key, stat);
        };
        const nodes = [item, ...Array.from(item.querySelectorAll("*")).slice(0, 300)];
        nodes.forEach((element, order) => {
          if (element.matches(SKIP)) return;
          const path = relativePath(item, element);
          if (path === null) return;
          counts.set(path, (counts.get(path) || 0) + 1);
          const tag = element.tagName.toLowerCase();
          if (tag === "img") {
            add(path, "src", valueOf(element, "src"), order);
            return;
          }
          if (tag === "a") {
            add(path, "text", valueOf(element, "text"), order);
            add(path, "href", valueOf(element, "href"), order);
            return;
          }
          if (element.closest("a") && element.closest("a") !== item && item.contains(element.closest("a"))) return;
          const ownText = Array.from(element.childNodes).some((node) => node.nodeType === 3 && clean(node.textContent));
          if (ownText) add(path, "text", valueOf(element, "text"), order);
        });
        return values;
      });

      for (const values of perItem) {
        for (const [key, list] of values) {
          const stat = stats.get(key);
          stat.items += 1;
          if (list.length > 1) stat.multiple = true;
        }
      }

      const minimum = Math.max(2, Math.ceil(items.length * 0.5));
      let columns = Array.from(stats.entries())
        .filter(([, stat]) => stat.items >= minimum)
        .sort((a, b) => a[1].order - b[1].order)
        .map(([key, stat]) => ({ id: key, ...stat }));

      // Drop constant columns (labels like "by" or "Read more") and exact duplicates.
      const seen = new Set();
      columns = columns.filter((column) => {
        const series = perItem.map((values) => JSON.stringify(values.get(column.id) || []));
        if (items.length >= 3 && new Set(series).size === 1) return false;
        const fingerprint = series.join("\u0000");
        if (seen.has(fingerprint)) return false;
        seen.add(fingerprint);
        return true;
      });
      columns = columns.slice(0, 12);

      // Prefer the shortest selector that matches exactly as many elements as the path in every item.
      const matchesExactly = (selector, path) =>
        items.every((item, index) => {
          try {
            return item.querySelectorAll(selector).length === (pathCounts[index].get(path) || 0);
          } catch {
            return false;
          }
        });
      for (const column of columns) {
        if (!column.path) {
          column.selector = "";
          continue;
        }
        const parts = column.path.split(" ");
        const strict = `:scope > ${parts.join(" > ")}`;
        const options = [parts[parts.length - 1], parts.slice(-2).join(" "), parts.join(" "), strict];
        column.selector = options.find((selector) => matchesExactly(selector, column.path)) || strict;
      }

      return { columns, perItem };
    };

    const parentSelector = (element) => {
      const parts = [];
      let current = element;
      while (current && current !== document.body && parts.length < 4) {
        if (current.id && !/\d{3,}/.test(current.id)) {
          parts.unshift(`#${escapeCss(current.id)}`);
          break;
        }
        parts.unshift(segment(current));
        current = current.parentElement;
      }
      return parts.join(" > ");
    };

    const candidates = groups
      .map((group) => {
        const { columns, perItem } = inferColumns(group.items);
        if (!columns.length) return null;
        let score = group.items.length * Math.sqrt(Math.min(group.averageText, 300)) * Math.min(columns.length, 6);
        if (inChrome(group.parent)) score *= 0.15;
        if (columns.length <= 2 && columns.every((column) => column.attribute !== "src") && group.averageText < 25) {
          score *= 0.3; // Menus and tag clouds: many short single-link items.
        }
        return { ...group, columns, perItem, score };
      })
      .filter(Boolean)
      .sort((a, b) => b.score - a.score);

    const chosen = [];
    for (const candidate of candidates) {
      const overlaps = chosen.some(
        (other) =>
          other.items.some((item) => item.contains(candidate.parent)) ||
          candidate.items.some((item) => item.contains(other.parent))
      );
      if (!overlaps) chosen.push(candidate);
      if (chosen.length >= 3) break;
    }

    result.detected = chosen.map((group) => {
      let itemSelector = `${parentSelector(group.parent)} > ${group.signature}`;
      try {
        if (document.querySelectorAll(group.signature).length === group.items.length) itemSelector = group.signature;
      } catch {
        // Keep the longer selector.
      }
      return {
        itemSelector,
        signature: group.signature,
        total: group.items.length,
        columns: group.columns.map(({ path, selector, attribute, multiple }) => ({
          path,
          selector,
          attribute,
          multiple,
        })),
        rows: group.perItem.slice(0, maxRows).map((values) =>
          group.columns.map((column) => {
            const list = values.get(column.id) || [];
            return column.multiple ? list : list[0] ?? null;
          })
        ),
      };
    });
  }

  // 3. JSON-LD: typed objects, including @graph members and ItemList entries.
  const objects = [];
  const visit = (value, depth) => {
    if (!value || typeof value !== "object" || depth > 4 || objects.length >= 500) return;
    if (Array.isArray(value)) {
      value.forEach((entry) => visit(entry, depth));
      return;
    }
    if (value["@graph"]) visit(value["@graph"], depth + 1);
    if (value["@type"]) objects.push(value);
    if (value.itemListElement) {
      for (const entry of [].concat(value.itemListElement)) visit(entry && entry.item ? entry.item : entry, depth + 1);
    }
  };
  for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      visit(JSON.parse(script.textContent || "null"), 0);
    } catch {
      // Ignore malformed blocks.
    }
  }
  result.jsonld = objects;

  return result;
}
"""
