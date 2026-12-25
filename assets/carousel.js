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
  return () => {clearInterval(timer);events.abort();};
}
