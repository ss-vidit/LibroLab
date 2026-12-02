"use strict";

/* Lightweight 3D book stage. Uses Three.js only when WebGL is available. */
(function () {
  const COVERS = [
    { url: "cover-wild.jpg", title: "The Shadow of the Wind", sub: "Carlos Ruiz Zafón · 2005 — Fiction" },
    { url: "cover-design.jpg", title: "Sapiens", sub: "Yuval Noah Harari · 2011 — Non-fiction" },
    { url: "cover-algorithms.jpg", title: "Introduction to Algorithms", sub: "Cormen et al. · 2009 — Academic" },
    { url: "cover-money.jpg", title: "The Psychology of Money", sub: "Morgan Housel · 2020 — Business" }
  ];
  const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let supported = false;
  try {
    const probe = document.createElement("canvas");
    supported = Boolean(window.THREE && (probe.getContext("webgl") || probe.getContext("experimental-webgl")));
  } catch (error) {
    supported = false;
  }

  let renderer = null;
  let scene = null;
  let camera = null;
  let book = null;
  let faceMaterial = null;
  let target = null;
  let raf = null;
  let cycleTimer = null;
  let coverIndex = 0;
  const textures = {};
  const loader = supported ? new THREE.TextureLoader() : null;

  function loadTexture(url, callback) {
    if (textures[url]) {
      if (callback) callback(textures[url]);
      return textures[url];
    }
    loader.load(url, texture => {
      texture.encoding = THREE.sRGBEncoding;
      texture.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
      textures[url] = texture;
      if (callback) callback(texture);
    }, undefined, () => { /* keep the solid cover colour on failure */ });
    return null;
  }

  function setCover(url) {
    if (!supported || !faceMaterial || !url) return;
    loadTexture(url, texture => {
      if (!texture) return;
      faceMaterial.map = texture;
      faceMaterial.color.setHex(0xffffff);
      faceMaterial.needsUpdate = true;
      renderOnce();
    });
  }

  function build() {
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: "low-power" });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.outputEncoding = THREE.sRGBEncoding;
    renderer.domElement.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none;";

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
    camera.position.set(0, 0, 5.4);

    scene.add(new THREE.AmbientLight(0xffffff, 0.85));
    const key = new THREE.DirectionalLight(0xffffff, 1.15);
    key.position.set(3, 4, 6);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0xdcc7a2, 0.55);
    rim.position.set(-4, 2, -4);
    scene.add(rim);

    const side = new THREE.MeshStandardMaterial({ color: 0x2a2721, roughness: 0.88, metalness: 0.02 });
    faceMaterial = new THREE.MeshStandardMaterial({ color: 0xf7f4ec, roughness: 0.62, metalness: 0.02 });
    const geometry = new THREE.BoxGeometry(1.52, 2.1, 0.17);
    book = new THREE.Mesh(geometry, [side, side, side, side, faceMaterial, faceMaterial]);
    book.rotation.set(0.04, -0.38, 0.02);
    scene.add(book);

    COVERS.forEach(item => loadTexture(item.url));
  }

  function resize() {
    if (!renderer || !target) return;
    const w = Math.max(1, target.clientWidth);
    const h = Math.max(1, target.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderOnce();
  }

  function renderOnce() {
    if (renderer && scene && camera) renderer.render(scene, camera);
  }

  function animate(time) {
    if (!target || !book) return;
    if (!reduce) {
      book.rotation.y = -0.34 + Math.sin(time / 2600) * 0.28;
      book.rotation.x = Math.sin(time / 3400) * 0.05;
      book.position.y = Math.sin(time / 2200) * 0.045;
    }
    renderOnce();
    raf = requestAnimationFrame(animate);
  }

  function show(targetId, options) {
    options = options || {};
    if (!supported) return false;
    if (!renderer) build();
    const next = document.getElementById(targetId);
    if (!next) return false;
    if (target && target !== next) hide();
    target = next;
    target.classList.add("canvas-active");
    target.appendChild(renderer.domElement);
    resize();
    if (options.cover) setCover(options.cover);
    else if (targetId === "welcomeCoverflow") startCycle();
    if (reduce) renderOnce();
    else if (!raf) raf = requestAnimationFrame(animate);
    window.addEventListener("resize", resize, { passive: true });
    return true;
  }

  function updateCaption(index) {
    const flow = document.getElementById("welcomeCoverflow");
    const meta = flow && flow.parentElement ? flow.parentElement.querySelector(".cf-meta") : null;
    if (!meta) return;
    const title = meta.querySelector(".cf-title");
    const sub = meta.querySelector(".cf-sub");
    const idx = meta.querySelector(".cf-idx");
    if (title) title.textContent = COVERS[index].title;
    if (sub) sub.textContent = COVERS[index].sub;
    if (idx) idx.textContent = String(index + 1).padStart(2, "0") + " / " + String(COVERS.length).padStart(2, "0");
  }

  function startCycle() {
    stopCycle();
    if (reduce) { setCover(COVERS[1].url); updateCaption(1); return; }
    coverIndex = 1;
    setCover(COVERS[coverIndex].url);
    updateCaption(coverIndex);
    cycleTimer = setInterval(() => {
      coverIndex = (coverIndex + 1) % COVERS.length;
      setCover(COVERS[coverIndex].url);
      updateCaption(coverIndex);
    }, 3800);
  }

  function stopCycle() {
    if (cycleTimer) clearInterval(cycleTimer);
    cycleTimer = null;
  }

  function hide() {
    stopCycle();
    if (raf) cancelAnimationFrame(raf);
    raf = null;
    if (renderer && renderer.domElement.parentNode) {
      renderer.domElement.parentNode.removeChild(renderer.domElement);
    }
    if (target) target.classList.remove("canvas-active");
    target = null;
    window.removeEventListener("resize", resize);
  }

  window.LibroLab3D = {
    supported,
    show,
    hide,
    setCover,
    resize
  };
})();
