/* Building the page safely. Every piece of stored text (memories, evidence,
   proposals, Librarian replies) reaches the page as a text node through h(),
   never as HTML, so it cannot add elements or script. tests/test_ui_static.py
   fails if any script here sets HTML from a string. */
"use strict";
window.Amber = window.Amber || {};
window.Amber.pages = {};

(function (A) {
  const SVG = "http://www.w3.org/2000/svg";

  // h("div", {class: "card", onclick: fn}, "text", childNode, [more...])
  A.h = function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key.startsWith("on")) {
        if (typeof value !== "function") throw new Error("handler must be a function");
        el.addEventListener(key.slice(2), value);
      } else if (key === "class") {
        el.className = value;
      } else if (key === "value") {
        el.value = value;
      } else if (key === "checked") {
        el.checked = !!value;
      } else {
        el.setAttribute(key, value === true ? "" : String(value));
      }
    }
    A.append(el, children);
    return el;
  };

  A.append = function append(el, children) {
    for (const child of children.flat(Infinity)) {
      if (child === null || child === undefined || child === false) continue;
      el.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return el;
  };

  A.clear = function clear(el) {
    while (el.firstChild) el.removeChild(el.firstChild);
    return el;
  };

  // An outline icon from Tabler Icons (js/icons.js), drawn with DOM calls.
  A.icon = function icon(name, extra) {
    const svg = document.createElementNS(SVG, "svg");
    for (const [k, v] of Object.entries({
      width: 24, height: 24, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
      "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      "aria-hidden": "true",
    })) svg.setAttribute(k, v);
    svg.setAttribute("class", "icon" + (extra ? " " + extra : ""));
    for (const [tag, attrs] of (window.AMBER_ICONS[name] || [])) {
      const part = document.createElementNS(SVG, tag);
      for (const [k, v] of Object.entries(attrs)) {
        if (k !== "key") part.setAttribute(k, v);
      }
      svg.appendChild(part);
    }
    return svg;
  };

  A.day = function day(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d)) return String(iso);
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  };

  A.when = function when(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d)) return String(iso);
    return d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric",
                                         hour: "2-digit", minute: "2-digit" });
  };

  A.short = function short(text, n) {
    text = String(text || "");
    return text.length > n ? text.slice(0, n - 1) + "…" : text;
  };
})(window.Amber);
