// Chỉ dùng một lớp tuyết cho cả phiên Streamlit, kể cả khi chuyển trang.
export default function snow({parentElement, data}) {
  const previous = parentElement.winter;
  if (previous) {
    clearTimeout(previous.timer);
    previous.select(data);
    return previous.cleanup;
  }
  const layer = document.createElement("div");
  layer.id = "n5-winter";
  layer.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:990;overflow:hidden";
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  canvas.style.cssText = "display:block;width:100%;height:100%";
  const ball = document.createElement("button");
  ball.type = "button";
  ball.id = "n5-snowball";
  ball.title = "Rê ngang để gom tuyết · Nhấn đúp để thu nhỏ";
  ball.setAttribute("aria-label", "Quả cầu tuyết. Dùng phím trái, phải để lăn. Nhấn Enter để thu nhỏ.");
  ball.style.cssText = "position:absolute;pointer-events:auto;touch-action:none;border:0;border-radius:50%;background:transparent;cursor:ew-resize;padding:0;user-select:none";
  const strip = document.createElement("div");
  strip.id = "n5-snow-strip";
  strip.title = "Rê chậm để lăn tuyết · Quét nhanh để tung tuyết";
  strip.style.cssText = "position:absolute;pointer-events:auto;height:24px;cursor:ew-resize;touch-action:pan-y;user-select:none";
  layer.append(canvas, strip, ball);
  document.body.append(layer);
  const ctx = canvas.getContext("2d");
  const events = new AbortController();
  const listen = (node, type, fn) => node.addEventListener(type, fn, {signal:events.signal});
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = (x, low, high) => Math.min(high, Math.max(low, x));
  // Tọa độ hạt tuyết theo cửa sổ, tọa độ quả cầu theo khối nội dung.
  const targets = {
    1: ".totals",
    2: ".st-key-glass_filters",
    3: '[role="tablist"], [data-testid="stTabs"]',
    4: '.st-key-glass_selection, [data-testid="stAlert"]',
    5: '[data-testid="stHorizontalBlock"]'
  };
  let page = data, anchor, left = 0, top = 0, width = 0;
  const step = 4;
  let w, h, limit, maxRadius, flakes, depth, frame, lastTime = 0;
  let x, y, radius = 0, angle = 0, velocity = 0, active = null;
  let offset, lastMove, startX, lastTap = 0, lastX = 0;
  let fall = null, sweeping = false, distance = 0;
  const dust = [];
  const banks = new Map();
  const mouse = {x:-500, y:-500};
  const fastSpeed = 760;
  const hideTrack = hidden => {
    strip.hidden = hidden;
    ball.hidden = hidden || !radius || !!fall || sweeping;
  };
  const indexAt = px => clamp(Math.round(px / step), 0, depth.length-1);
  const heightAt = px => depth[indexAt(px)];

  function flake(initial) {
    const size = 0.8 + 1.6 * Math.random();
    return {x:Math.random()*w, y:initial ? Math.random()*h : -5,
            size, speed:28+size*25, phase:Math.random()*6.28};
  }

  // Đo lại sau khi chuyển trang, cuộn hoặc thay đổi chiều rộng.
  function position() {
    if (!anchor?.isConnected) {
      const view = document.querySelector(".st-key-view_"+page);
      anchor = view?.querySelector(targets[page]);
    }
    const rect = anchor?.getBoundingClientRect();
    if (!rect || rect.width < 70) {
      hideTrack(true);
      return false;
    }
    const inset = page === 3 ? 0 : 9;
    left = rect.left + inset;
    top = rect.top + (page === 3 ? 0 : 2);
    const span = Math.round(rect.width - 2*inset);
    if (width !== span) {
      const old = depth;
      const fraction = width ? x/width : (banks.get(page)?.fraction ?? 0.73);
      width = span;
      x = clamp(fraction*width,radius,width-radius);
      const count = Math.ceil(width/step)+1;
      depth = Array.from({length:count}, (_,i) => {
        if (old) return old[Math.round(i*(old.length-1)/(count-1))];
        return 7 + 1.8*Math.sin(i/11) + 1.2*Math.sin(i/5);
      });
    }
    const hidden = top <= 0 || top > h + 65;
    hideTrack(hidden);
    strip.style.left = left+"px";
    strip.style.width = width+"px";
    strip.style.top = (top-24)+"px";
    return !hidden;
  }

  function resize() {
    w = layer.clientWidth;
    h = layer.clientHeight;
    if (!w || !h) return;
    const ratio = Math.min(devicePixelRatio, 1.5);
    canvas.width = Math.round(w*ratio);
    canvas.height = Math.round(h*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    limit = 16;
    maxRadius = 23;
    flakes = Array.from({length:clamp(Math.round(w*h/11000),35,165)},()=>flake(true));
    paint();
  }

  // Hạt chạm bề mặt sẽ bồi thêm tuyết ở điểm rơi và hai bên.
  function land(f) {
    const center = indexAt(f.x-left);
    for (let i=Math.max(0,center-6); i<=Math.min(depth.length-1,center+6); i++) {
      const gain = f.size * 1.3 * Math.exp(-((i-center)**2)/10);
      depth[i] += gain * Math.max(0,1-depth[i]/limit);
    }
    // Các hạt ở dưới khối tiếp tục rơi qua phần còn lại của trang.
    if (Math.random()<0.65) f.y = top+f.size+1;
    else Object.assign(f,flake(false));
  }

  // Chỉ tạo bụi ở nơi còn tuyết, giới hạn số hạt cho màn hình nhỏ.
  function scatter(px, amount, direction) {
    if (reduced.matches || amount < 1) return;
    const count = Math.min(3,Math.ceil(amount/7));
    for (let i=0; i<count && dust.length<320; i++) {
      dust.push({x:px, y:-amount, vx:direction*(35+Math.random()*115),
                 vy:-45-Math.random()*155, size:0.9+Math.random()*1.9,
                 age:0, life:0.32+Math.random()*0.42});
    }
  }

  function sweep(from, to) {
    const direction = Math.sign(to-from);
    const start = indexAt(Math.min(from,to)-6);
    const end = indexAt(Math.max(from,to)+6);
    for (let i=start; i<=end; i++) {
      scatter(i*step,depth[i]-1,direction);
      depth[i] = Math.min(depth[i],0.7);
    }
  }

  function roll(target) {
    if (fall) return;
    const next = clamp(target,0,width);
    const delta = next-x;
    if (!delta) return;
    // Chỉ tạo quả cầu khi có chuyển động và có tuyết để gom.
    if (!radius) {
      if (heightAt(x)<=2 && heightAt(next)<=2) {
        x = next;
        return;
      }
      radius = 3;
      angle = 0;
    }
    angle += delta/radius;
    // Quét cả quãng đường để kéo nhanh vẫn tạo một vệt liên tục.
    const start = indexAt(Math.min(x,next));
    const end = indexAt(Math.max(x,next));
    for (let i=start; i<=end; i++) {
      const picked = Math.max(0,depth[i]-2)*0.85;
      depth[i] -= picked;
      radius = Math.min(maxRadius,Math.sqrt(radius*radius + picked*step/Math.PI));
    }
    x = next;
    if (x === 0 || x === width) {
      const side = x ? 1 : -1;
      velocity = 0;
      fall = {side, age:0, startY:-radius-heightAt(x)+2};
      if (active!==null && layer.hasPointerCapture(active)) layer.releasePointerCapture(active);
      active = null;
      strip.style.cursor = ball.style.cursor = "ew-resize";
      if (reduced.matches) reset();
    }
  }

  function bank(shift, fill) {
    ctx.beginPath();
    ctx.moveTo(0,0);
    for (let i=0; i<depth.length; i++) {
      const px = Math.min(i*step,width);
      const taper = Math.min(1,px/12,(width-px)/12);
      const py = Math.min(0,shift-depth[i])*taper;
      ctx.lineTo(px,py);
    }
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
  }

  function paint(visible = position()) {
    ctx.clearRect(0,0,w,h);
    if (!reduced.matches) {
      for (const f of flakes) {
        ctx.beginPath();
        ctx.arc(f.x,f.y,f.size,0,2*Math.PI);
        ctx.fillStyle = "rgba(255,255,255,.88)";
        ctx.strokeStyle = "rgba(64,122,188,.27)";
        ctx.lineWidth = 0.9;
        ctx.fill();
        ctx.stroke();
      }
    }
    if (!visible) return;
    ctx.save();
    ctx.translate(left,top);
    const frost = ctx.createLinearGradient(0,-limit,0,0);
    frost.addColorStop(0,"#ffffff");
    frost.addColorStop(1,"#c4dcf6");
    bank(-1.2,"#a4c4e5");
    bank(0,"white");
    bank(3,frost);
    for (const p of dust) {
      const alpha = 1-p.age/p.life;
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      ctx.arc(p.x,p.y,p.size*Math.sqrt(alpha),0,2*Math.PI);
      ctx.fillStyle = "#ffffff";
      ctx.strokeStyle = "#9ab9de";
      ctx.lineWidth = 0.8;
      ctx.fill();
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    if (sweeping || !radius) {
      ctx.restore();
      return;
    }
    y = -radius-heightAt(x)+2;
    if (fall) {
      // Lăn vượt góc rồi rơi theo gia tốc, tan dần trước khi tái xuất.
      const t = fall.age;
      y = fall.startY + 880*t*t;
      ctx.translate(fall.side*95*t,0);
      ctx.globalAlpha = clamp((0.62-t)/0.28,0,1);
    }
    const r = radius;
    ctx.save();
    ctx.translate(x,y);
    const light = ctx.createRadialGradient(-r*.32,-r*.38,r*.1,0,0,r);
    light.addColorStop(0,"white");
    light.addColorStop(.65,"#f1f8ff");
    light.addColorStop(1,"#bed9f5");
    ctx.fillStyle = light;
    ctx.shadowColor = "rgba(30,70,130,.32)";
    ctx.shadowBlur = 6;
    ctx.shadowOffsetY = 2;
    ctx.beginPath();
    ctx.arc(0,0,r,0,2*Math.PI);
    ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.rotate(angle);
    ctx.fillStyle = "rgba(125,170,211,.4)";
    for (let i=0; i<13; i++) {
      ctx.rotate(2.4);
      ctx.beginPath();
      ctx.arc(r*(.2+.047*i),0,.6+i%3*.23,0,2*Math.PI);
      ctx.fill();
    }
    ctx.restore();
    ctx.restore();
    const size = 2*r;
    ball.style.width = ball.style.height = size+"px";
    ball.style.transform = "translate("+(left+x-size/2)+"px,"+(top+y-size/2)+"px)";
    ball.style.top = ball.style.left = "0";
  }

  function tick(now) {
    frame = 0;
    if (document.hidden) return;
    if (now-lastTime>=30) {
      const dt = Math.min(.06,(now-lastTime)/1000);
      lastTime = now;
      const visible = position();
      for (const f of flakes) {
        f.x = (f.x+w+dt*(8+15*Math.sin(now/1350+f.phase)))%w;
        // Lực hút giảm dần theo khoảng cách. Hạt luôn tiếp tục rơi.
        const dx = mouse.x-f.x, dy = mouse.y-f.y;
        const influence = Math.max(0,1-(dx*dx+dy*dy)/14400);
        f.x += dx*0.72*influence*dt;
        const before = f.y+f.size;
        f.y += (f.speed+dy*0.19*influence)*dt;
        if (visible && f.x>=left && f.x<=left+width) {
          const surface = top-heightAt(f.x-left);
          if (before < surface && f.y+f.size >= surface) land(f);
        }
        if (f.y > h+5) Object.assign(f,flake(false));
      }
      for (let i=dust.length-1;i>=0;i--) {
        const p = dust[i];
        p.age += dt;
        p.x += p.vx*dt;
        p.y += p.vy*dt;
        p.vy += 420*dt;
        if (p.age>=p.life) dust.splice(i,1);
      }
      if (fall) {
        fall.age += dt;
        angle += fall.side*dt*5;
        if (fall.age >= 0.62) reset();
      }
      paint(visible);
    }
    frame = requestAnimationFrame(tick);
  }

  function resume() {
    cancelAnimationFrame(frame);
    if (reduced.matches) {
      dust.length = 0;
      if (fall) reset();
    }
    velocity = 0;
    paint();
    if (!document.hidden && !reduced.matches) frame = requestAnimationFrame(tick);
  }

  function reset() {
    fall = null;
    radius = 0;
    velocity = angle = 0;
    paint();
  }

  // Chuột chỉ cần rê ngang, màn hình cảm ứng vẫn dùng thao tác vuốt.
  let hoverStart = null;
  let hovering = false;
  let idleTimer;
  function stopHover() {
    clearTimeout(idleTimer);
    hoverStart = null;
    if (!hovering) return;
    hovering = false;
    velocity = 0;
    sweeping = false;
    if (!fall) reset();
  }

  function hover(e) {
    if (active!==null || fall || strip.hidden || e.buttons) {
      stopHover();
      return;
    }
    const px = e.clientX-left;
    const py = e.clientY-top;
    const onBall = radius > 0 && !sweeping && Math.hypot(px-x,py-y)<=radius+2;
    const overSnow = py>=-24 && py<=2;
    if (!onBall && !overSnow) {
      stopHover();
      return;
    }
    if (!hoverStart || (!hovering && e.timeStamp-hoverStart.time>420)) {
      if (px<0 || px>width) return;
      hoverStart = {x:e.clientX, time:e.timeStamp, onBall};
      return;
    }
    if (!hovering) {
      // Bỏ qua chuyển động dọc và rung nhẹ khi người dùng đi qua dải tuyết.
      if (Math.abs(e.clientX-hoverStart.x)<3) return;
      hovering = true;
      lastX = hoverStart.x;
      lastMove = hoverStart.time;
      distance = velocity = offset = 0;
      if (!hoverStart.onBall) {
        x = clamp(lastX-left,1,width-1);
        radius = 0;
      }
    }
    moveSnow(e);
    clearTimeout(idleTimer);
    idleTimer = setTimeout(stopHover,420);
    if (px<=0 || px>=width) stopHover();
  }

  listen(document,"pointermove",e=>{
    if (e.pointerType !== "touch") {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      if (e.pointerType==="mouse") hover(e);
    }
  });
  listen(document,"pointerleave",()=>{mouse.x = mouse.y = -500; stopHover();});

  function begin(e) {
    if (!e.isPrimary || e.button!==0 || fall || active!==null) return;
    stopHover();
    active = e.pointerId;
    startX = lastX = e.clientX;
    if (e.currentTarget===strip) {
      x = clamp(startX-left,1,width-1);
      radius = 0;
    }
    offset = startX-left-x;
    velocity = distance = 0;
    lastMove = e.timeStamp;
    layer.setPointerCapture(active);
    strip.style.cursor = ball.style.cursor = "grabbing";
    paint();
  }

  listen(strip,"pointerdown",begin);
  listen(ball,"pointerdown",begin);
  listen(layer,"pointermove",e=>{
    if (e.pointerId!==active || fall) return;
    moveSnow(e);
  });
  function moveSnow(e) {
    const target = clamp(e.clientX-left-offset,0,width);
    if (!hovering && distance===0 && Math.abs(e.clientX-startX)<3) return;
    const elapsed = Math.max(5,e.timeStamp-lastMove);
    const dx = e.clientX-lastX;
    distance += Math.abs(dx);
    // Lọc rung tay khi bắt đầu kéo và giảm dao động giữa hai chế độ.
    const speed = dx*1000/elapsed;
    velocity = 0.48*velocity + 0.52*clamp(speed,-3000,3000);
    if (hovering && sweeping && Math.abs(velocity)<fastSpeed*0.50) {
      sweeping = false;
      radius = 0;
    }
    if (!sweeping && distance>12 && Math.abs(velocity)>fastSpeed) {
      sweeping = true;
      scatter(x,radius,Math.sign(dx));
    }
    lastX = e.clientX;
    lastMove = e.timeStamp;
    if (sweeping) {
      sweep(x,target);
      x = target;
    } else {
      roll(target);
    }
    paint();
  }
  listen(layer,"lostpointercapture",e=>{
    if (active!==e.pointerId) return;
    active = null;
    if (sweeping) {
      sweeping = false;
      x = clamp(x,16,width-16);
      reset();
    }
    if (!fall) reset();
    strip.style.cursor = ball.style.cursor = "ew-resize";
  });
  listen(layer,"pointerup",e=>{
    if (e.pointerId !== active) return;
    if (distance>5 || fall) {
      lastTap = 0;
      return;
    }
    if (lastTap && e.timeStamp-lastTap < 420) reset();
    lastTap = e.timeStamp;
  });
  listen(ball,"dblclick",reset);
  listen(ball,"click",e=>{
    if (e.detail===0) reset();
  });
  listen(ball,"keydown",e=>{
    if (e.key!=="ArrowLeft" && e.key!=="ArrowRight") return;
    e.preventDefault();
    velocity=0;
    roll(x+(e.key==="ArrowRight"?28:-28));
    paint();
  });
  listen(window,"blur",stopHover);
  listen(window,"resize",()=>{stopHover();resize();});
  document.addEventListener("scroll",()=>{stopHover();paint();},{capture:true,passive:true,signal:events.signal});
  const layout = new ResizeObserver(()=>paint());
  const changes = new MutationObserver(()=>{
    if (!anchor?.isConnected) paint();
  });
  const main = document.querySelector('[data-testid="stMainBlockContainer"]');
  if (main) {
    layout.observe(main);
    changes.observe(main,{childList:true,subtree:true});
  }
  listen(document,"visibilitychange",resume);
  listen(reduced,"change",resume);
  // Streamlit có thể dựng lại cùng thành phần khi đổi trang.
  // Chỉ hủy khi nó thực sự rời giao diện.
  const winter = {
    select(newPage) {
      if (page !== newPage) {
        stopHover();
        if (width) banks.set(page, {depth, fraction:x/width});
        page = newPage;
        anchor = null;
        const saved = banks.get(page);
        width = 0;
        depth = saved?.depth;
        radius = 0;
        angle = 0;
        fall = null;
        dust.length = 0;
        sweeping = false;
        if (active!==null && layer.hasPointerCapture(active)) layer.releasePointerCapture(active);
        active = null;
        velocity = 0;
      }
      paint();
    },
    cleanup() {
      winter.timer = setTimeout(() => {
        cancelAnimationFrame(frame);
        clearTimeout(idleTimer);
        layout.disconnect();
        changes.disconnect();
        events.abort();
        layer.remove();
        delete parentElement.winter;
      }, 60);
    }
  };
  parentElement.winter = winter;
  resize();
  resume();
  return winter.cleanup;
}
