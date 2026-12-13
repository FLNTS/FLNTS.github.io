/* Поведение разборов: темы, анимации, свайпы, прогресс, лайтбокс. Модель JS не пишет — всё здесь. */
(function () {
  var THEMES = [["wood", "Классика"], ["neon", "Неон"], ["gzhel", "Гжель"], ["comic", "Комикс"]];
  var KEY = "guide-theme";
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var body = document.body;

  function store(get, val) {
    try { return get ? localStorage.getItem(KEY) : localStorage.setItem(KEY, val); } catch (e) { return null; }
  }
  function valid(t) { return THEMES.some(function (x) { return x[0] === t; }); }

  function playHeroes() {
    document.querySelectorAll(".hero").forEach(function (hero) {
      var rain = hero.querySelector(".rain");
      if (hero.dataset.fx === "coins") {
        if (!rain) { rain = document.createElement("div"); rain.className = "rain"; hero.insertBefore(rain, hero.firstChild); }
        rain.innerHTML = "";
        if (!reduce) for (var i = 0; i < 14; i++) {
          var c = document.createElement("i");
          c.style.left = (5 + Math.random() * 90) + "%";
          c.style.animationDelay = (1.3 + Math.random() * 0.8) + "s";
          rain.appendChild(c);
        }
      }
      hero.classList.remove("anim"); void hero.offsetWidth; hero.classList.add("anim");
    });
  }

  function setTheme(t, save) {
    body.setAttribute("data-theme", t);
    document.querySelectorAll(".switch button, #themeSwitch button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.t === t)); });
    if (save) store(false, t);
    playHeroes();
  }

  // превью автора: тема зафиксирована, переключателя нет
  var locked = body.hasAttribute("data-theme-lock");

  // переключатель тем
  var btn = document.createElement("button");
  btn.className = "theme-btn"; btn.type = "button"; btn.textContent = "Аа"; btn.setAttribute("aria-label", "Оформление");
  var sw = document.createElement("nav");
  sw.className = "switch"; sw.setAttribute("aria-label", "Оформление");
  THEMES.forEach(function (x) {
    var b = document.createElement("button"); b.type = "button"; b.dataset.t = x[0]; b.textContent = x[1]; sw.appendChild(b);
  });
  // на главной — заметный ряд кнопок вместо маленькой «Аа»
  var inline = document.getElementById("themeSwitch");
  if (inline && !locked) {
    inline.innerHTML = '<span class="theme-inline-l">Оформление</span>';
    THEMES.forEach(function (x) {
      var b = document.createElement("button"); b.type = "button"; b.dataset.t = x[0]; b.textContent = x[1]; inline.appendChild(b);
    });
    inline.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) setTheme(b.dataset.t, true); });
  } else if (!locked) { body.appendChild(sw); body.appendChild(btn); }
  btn.addEventListener("click", function () { sw.classList.toggle("open"); });
  sw.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { setTheme(b.dataset.t, true); sw.classList.remove("open"); } });

  if (!reduce) body.classList.add("fx");
  var saved = locked ? null : store(true);
  setTheme(valid(saved) ? saved : (valid(body.dataset.theme) ? body.dataset.theme : "wood"), false);

  // ловушка подрагивает
  if (!reduce) {
    var nos = document.querySelectorAll(".opt.no");
    if (nos.length) setInterval(function () {
      nos.forEach(function (n) { n.classList.remove("shake"); void n.offsetWidth; n.classList.add("shake"); });
    }, 3500);
  }

  // свайп-этапы: точки создаются автоматически
  document.querySelectorAll(".stages").forEach(function (st) {
    var cards = st.children;
    if (cards.length < 2) return;
    var dots = document.createElement("div"); dots.className = "dots";
    for (var i = 0; i < cards.length; i++) dots.appendChild(document.createElement("span"));
    st.parentNode.insertBefore(dots, st.nextSibling);
    var ds = dots.children; ds[0].classList.add("on");
    st.addEventListener("scroll", function () {
      var mid = st.scrollLeft + st.clientWidth / 2, best = 0, d = 1e9;
      for (var i = 0; i < cards.length; i++) {
        var m = cards[i].offsetLeft + cards[i].offsetWidth / 2;
        if (Math.abs(m - mid) < d) { d = Math.abs(m - mid); best = i; }
      }
      for (var j = 0; j < ds.length; j++) ds[j].classList.toggle("on", j === best);
    }, { passive: true });
    Array.prototype.forEach.call(ds, function (s, i) {
      s.addEventListener("click", function () { cards[i].scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" }); });
    });
  });

  // анимации при появлении
  function reveal(el) {
    if (el.classList.contains("progress")) {
      var fill = el.querySelector("i"); if (fill) fill.style.width = "100%";
      var lab = el.nextElementSibling, plus = lab && lab.querySelector(".plus");
      if (plus) setTimeout(function () { plus.classList.add("on"); }, reduce ? 0 : 2200);
    } else el.classList.add("in");
  }
  var targets = document.querySelectorAll(".progress, .bars, .final");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { reveal(e.target); io.unobserve(e.target); } });
    }, { threshold: 0.5 });
    targets.forEach(function (t) { io.observe(t); });
  } else targets.forEach(reveal);

  // скрины крупно
  var lb = document.createElement("div"); lb.className = "lb"; lb.innerHTML = "<img alt=\"\">";
  body.appendChild(lb);
  var big = lb.querySelector("img");
  document.querySelectorAll(".shots img").forEach(function (im) {
    im.addEventListener("click", function () { big.src = im.src; big.alt = im.alt; lb.classList.add("on"); });
  });
  lb.addEventListener("click", function () { lb.classList.remove("on"); });
})();
