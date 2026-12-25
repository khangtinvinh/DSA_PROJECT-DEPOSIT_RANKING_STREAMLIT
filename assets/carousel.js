export default function navigation({parentElement}) {
  const events = new AbortController();
  const listen = (node, name, handler) => node.addEventListener(name, handler, {signal:events.signal});
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const main = document.querySelector('[data-testid="stMain"]');
  const header = document.querySelector(".st-key-topbar");
  const menu = document.querySelector("#toggle-menu");
  const hero = document.querySelector(".mast.home");
  if (!header || !menu || !main) return;
  function expand(open) {
    header.classList.toggle("open",open);
    menu.setAttribute("aria-expanded",String(open));
    menu.textContent = open ? "×" : "☰";
  }
  function onScroll() {
    header.classList.toggle("compact",main.scrollTop > 80);
  }
  onScroll();
  expand(false);
  listen(main,"scroll",onScroll);
  listen(document,"click",e => expand(menu.contains(e.target) && !header.classList.contains("open")));
  listen(document,"keydown",e => {
    if (e.key === "Escape") expand(false);
  });
  let timer;
  if (hero) {
    const slides = [...hero.querySelectorAll(".scene")];
    const dots = [...hero.querySelectorAll("[data-slide]")];
    const pause = hero.querySelector(".pause");
    let index = 0;
    let playing = !reduced;
    function select(n) {
      index = (n + slides.length) % slides.length;
      slides.forEach((slide,i) => {
        slide.classList.toggle("active",i === index);
        slide.inert = i !== index;
        dots[i].setAttribute("aria-pressed",String(i === index));
      });
    }
    function autoplay(enabled) {
      clearInterval(timer);
      playing = enabled;
      pause.textContent = playing ? "II" : "";
      pause.setAttribute("aria-label",playing ? "Tạm dừng" : "Phát tự động");
      if (playing) timer = setInterval(() => {
        if (!document.hidden && main.scrollTop < 100 && !hero.querySelector("button:hover,button:focus-visible")) select(index+1);
      },8500);
    }
    select(0);
    autoplay(playing);
    listen(hero,"click",event => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button === pause) return autoplay(!playing);
      autoplay(false);
      if (button.dataset.slide !== undefined) select(Number(button.dataset.slide));
      if (button.dataset.delta) select(index+Number(button.dataset.delta));
      if (button.dataset.page) {
        const links = header.querySelectorAll(".st-key-navigation a");
        links[Number(button.dataset.page)].click();
      }
      if (button.matches(".jump")) document.querySelector(".totals").scrollIntoView({behavior:reduced?"instant":"smooth"});
    });
    let start;
    listen(hero,"touchstart",e => start=e.touches[0]);
    listen(hero,"touchend",e => {
      if (!start) return;
      const dx=e.changedTouches[0].clientX-start.clientX;
      const dy=e.changedTouches[0].clientY-start.clientY;
      if (Math.abs(dx)>Math.max(55,Math.abs(dy))) {
        autoplay(false);
        select(index-Math.sign(dx));
      }
    });
  }
  const dispose = animateContent(main, header);
  return () => {
    clearInterval(timer);
    events.abort();
    dispose();
  };
}

// Phần nội dung chạy độc lập với trình chiếu và hiệu ứng tuyết.
function animateContent(main, header) {
  const view = main.querySelector('[class*="st-key-view_"]');
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  if (!view || motion.matches) return () => {};

  const pending = new WeakSet();
  const counters = new Map();
  const ease = "cubic-bezier(.18,.78,.21,1)";
  const panels = '[class*="st-key-glass_"],[data-testid="stForm"],[data-testid="stDataFrame"]';
  const values = '[data-testid="stMetricValue"],.st-key-view_2 [data-testid="stCaptionContainer"]';
  const targets = [panels, ".totals", ".ring", ".short-list", ".barlayer .trace.bars", values].join(",");
  let scanFrame = 0;
  let scrollFrame = 0;

  function reveal(node, delay = 0, offset = 14) {
    node.animate([{opacity:0, translate:"0 " + offset + "px"}, {opacity:1, translate:"0 0"}],
                 {duration:420, delay, easing:ease, fill:"backwards"});
  }

  // Chỉ lớp số hiển thị đếm dần. Giá trị gốc vẫn dành cho trình đọc màn hình.
  function countUp(node) {
    const total = Number(node.textContent.replaceAll(",", ""));
    if (!Number.isFinite(total) || total <= 0) return;
    const start = performance.now();
    function tick(now) {
      const fraction = Math.min(1, Math.max(0, (now - start) / 760));
      if (fraction === 1 || !node.isConnected || motion.matches) {
        delete node.dataset.counter;
        counters.delete(node);
        return;
      }
      const value = Math.round(total * (1 - (1 - fraction) ** 3));
      node.dataset.counter = value.toLocaleString("en-US");
      counters.set(node, requestAnimationFrame(tick));
    }
    tick(start);
  }

  function enter(node) {
    if (node.dataset.arrived || motion.matches) return;
    node.dataset.arrived = "yes";
    if (node.matches(".totals")) {
      node.querySelectorAll("strong").forEach(countUp);
      node.querySelectorAll(":scope > div").forEach((item,i) => reveal(item, i*45, 8));
    } else if (node.matches(".ring")) {
      node.parentElement.querySelectorAll(".legend > div").forEach((row,i) => reveal(row,100+i*75,8));
    } else if (node.matches(".short-list")) {
      node.querySelectorAll("tbody tr").forEach((row,i) => reveal(row,i*55,8));
    } else if (node.matches(".trace.bars")) {
      node.querySelectorAll(".point").forEach((bar,i) => {
        bar.style.transformBox = "fill-box";
        bar.style.transformOrigin = "center bottom";
        bar.animate([{transform:"scaleY(0)"},{transform:"scaleY(1)"}],
                    {duration:570, delay:i*50, easing:ease, fill:"backwards"});
      });
    } else if (node.matches(values)) {
      reveal(node, 0, 6);
    } else {
      reveal(node, node.matches(".st-key-glass_status,.st-key-glass_Sorting") ? 80 : 0);
    }
  }

  // Mỗi khối chỉ xuất hiện một lần khi cuộn đến, kể cả khi cuộn ngược.
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      observer.unobserve(entry.target);
      enter(entry.target);
    }
  }, {root:main, threshold:0.04});

  function scan() {
    scanFrame = 0;
    for (const node of view.querySelectorAll(targets)) {
      if (node.matches(values)) {
        const current = node.textContent.trim();
        if (!current || node.dataset.lastValue === current) continue;
        if (node.dataset.arrived && !motion.matches) {
          reveal(node,0,5);
          const card = node.closest('[data-testid="stMetric"]') || node;
          card.animate([{backgroundColor:"#dfeeff"},{backgroundColor:"transparent"}],
                       {duration:680, easing:"ease-out"});
        }
        node.dataset.lastValue = current;
      }
      if (node.dataset.arrived || pending.has(node)) continue;
      if (node.matches(".trace.bars") && !node.querySelector(".point path")) continue;
      pending.add(node);
      observer.observe(node);
    }
    progress();
  }

  // Plotly và Streamlit có thể hoàn tất dựng bảng sau lần hiển thị đầu tiên.
  const changes = new MutationObserver(records => {
    if (scanFrame || records.every(record => record.target.closest?.(".hoverlayer"))) return;
    scanFrame = requestAnimationFrame(scan);
  });
  changes.observe(view, {subtree:true, childList:true, characterData:true});
  function progress() {
    scrollFrame = 0;
    const range = main.scrollHeight - main.clientHeight;
    const ratio = range > 0 ? Math.min(1, main.scrollTop / range) : 0;
    header.style.setProperty("--read", ratio);
  }
  function onScroll() {
    if (!scrollFrame) scrollFrame = requestAnimationFrame(progress);
  }
  main.addEventListener("scroll", onScroll, {passive:true});
  scan();
  return () => {
    changes.disconnect();
    observer.disconnect();
    main.removeEventListener("scroll", onScroll);
    cancelAnimationFrame(scanFrame);
    cancelAnimationFrame(scrollFrame);
    for (const [node, frame] of counters) {
      cancelAnimationFrame(frame);
      delete node.dataset.counter;
    }
    header.style.removeProperty("--read");
  };
}
