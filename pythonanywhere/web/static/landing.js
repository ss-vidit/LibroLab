(function () {
  "use strict";
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const navLinks = Array.from(document.querySelectorAll(".site-nav > a"));
  navLinks.forEach((link, index) => {
    link.style.transitionDelay = Math.min(index * 60, 400) + "ms";
    requestAnimationFrame(() => link.classList.add("is-in"));
  });

  const reveals = Array.from(document.querySelectorAll("[data-reveal]"));
  if (reduce || !("IntersectionObserver" in window)) {
    reveals.forEach(el => el.classList.add("is-visible"));
  } else {
    const revealObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        revealObserver.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -8% 0px" });
    reveals.forEach(el => revealObserver.observe(el));
  }

  const tagline = document.querySelector("[data-reveal-words]");
  if (tagline) {
    const words = tagline.textContent.trim().split(/\s+/);
    tagline.textContent = "";
    const spans = words.map(word => {
      const span = document.createElement("span");
      span.className = "word";
      span.textContent = word;
      tagline.appendChild(span);
      tagline.appendChild(document.createTextNode(" "));
      return span;
    });
    if (reduce || !("IntersectionObserver" in window)) {
      spans.forEach(span => span.classList.add("is-visible"));
    } else {
      const wordObserver = new IntersectionObserver(entries => {
        entries.forEach(entry => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          wordObserver.unobserve(entry.target);
        });
      }, { threshold: 0.6, rootMargin: "0px 0px -10% 0px" });
      spans.forEach(span => wordObserver.observe(span));
    }
  }
})();
