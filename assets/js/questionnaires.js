// Candidate survey pages (plan, "Candidate surveys as data").
//
// Opens the answer a link points at: a share link
// /questionnaires/r/<survey>/<constituency>/<responder>/<question>/, which
// the Worker serves from the survey page, or a #fragment.  Browsers do
// not all open a <details> around a fragment target (Safari does not), so
// this does it everywhere.  The address bar follows the last answer the
// reader opened, with replaceState so the arrows add no history entries.
(() => {
  "use strict";

  const SHARE = /^\/questionnaires\/r\/([^/]+)\/([^/]+)\/([^/]+)\/([^/]+)\/?$/;
  const root = document.querySelector("[data-survey]");
  if (!root) return;
  const base = root.dataset.survey;
  const filter = document.getElementById("survey-territoire");
  // Answers the reader opened, most recent last.
  let opened = [];

  for (const el of document.querySelectorAll("[data-js-only]")) el.hidden = false;

  const territory = () => (filter ? filter.value : "");

  function applyFilter() {
    const t = territory();
    for (const g of document.querySelectorAll("[data-territoire]")) {
      g.hidden = t !== "" && g.dataset.territoire !== t;
    }
    opened = opened.filter((d) => !d.closest("[hidden]"));
  }

  function sync() {
    const top = opened[opened.length - 1];
    const t = territory();
    const url = top
      ? top.dataset.share
      : base + (t ? "?territoire=" + encodeURIComponent(t) : "");
    if (url !== location.pathname + location.search + location.hash) {
      history.replaceState(null, "", url);
    }
  }

  // A fragment naming an element wins over the share path: once the
  // address is a share link, in-page links such as a question's #q3
  // resolve against it.  A stray one (#junk, fbclid-style tails) does not.
  function targetId() {
    let id = "";
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      // A malformed escape: ignore the fragment.
    }
    if (id && document.getElementById(id)) return id;
    const m = SHARE.exec(location.pathname);
    return m ? `r-${m[2]}--${m[3]}--${m[4]}` : id;
  }

  function reveal(id) {
    const el = id && document.getElementById(id);
    if (!el) return;
    const unfilter = filter && el.closest("[hidden]");
    if (unfilter) {
      filter.value = "";
      applyFilter();
    }
    // closest() includes the element itself when it is a <details>.
    for (let d = el.closest("details"); d; d = d.parentElement.closest("details")) {
      d.open = true;
    }
    for (const old of document.querySelectorAll(".is-target")) old.classList.remove("is-target");
    if (el.matches("details.survey-answer")) {
      el.classList.add("is-target");
      opened = opened.filter((d) => d !== el).concat(el);
    }
    // The ?territoire= in the address no longer applies.
    if (unfilter) sync();
    el.scrollIntoView();
  }

  if (filter) {
    const wanted = new URLSearchParams(location.search).get("territoire") || "";
    if ([...filter.options].some((o) => o.value === wanted)) filter.value = wanted;
    applyFilter();
    filter.addEventListener("change", () => {
      applyFilter();
      sync();
    });
  }

  // A click on <summary> (or Enter/Space on it) is the reader's own
  // toggle; "Tout déplier", printing and find-in-page do not move the URL.
  document.addEventListener("click", (e) => {
    const summary = e.target.closest("details.survey-answer > summary");
    if (summary) {
      const d = summary.parentElement;
      const willOpen = !d.open;
      opened = opened.filter((x) => x !== d);
      if (willOpen) opened.push(d);
      sync();
      return;
    }
    const all = e.target.closest("[data-survey-all]");
    if (all) {
      const open = all.dataset.surveyAll === "open";
      for (const d of document.querySelectorAll("details.survey-answer")) {
        if (!d.closest("[hidden]")) d.open = open;
      }
      if (!open) {
        opened = [];
        sync();
      }
      return;
    }
    const copy = e.target.closest("button.survey-copy");
    if (copy) {
      const url = new URL(copy.dataset.url, location.href).href;
      const done = () => {
        const label = copy.textContent;
        copy.textContent = "Lien copié";
        setTimeout(() => (copy.textContent = label), 2000);
      };
      if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(done, () => window.prompt("Copiez ce lien :", url));
      } else {
        window.prompt("Copiez ce lien :", url);
      }
    }
  });

  // Print every answer, then put the page back as it was.
  let closedForPrint = [];
  window.addEventListener("beforeprint", () => {
    closedForPrint = [...document.querySelectorAll("details.survey-answer:not([open])")];
    for (const d of closedForPrint) d.open = true;
  });
  window.addEventListener("afterprint", () => {
    for (const d of closedForPrint) d.open = false;
    closedForPrint = [];
  });

  window.addEventListener("hashchange", () => reveal(targetId()));
  reveal(targetId());
})();
