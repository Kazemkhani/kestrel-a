// The home page's scroll story (web/index.html). GSAP with ScrollTrigger turns scroll into progress; the scenes
// pin with CSS sticky, so a phone scrolls natively. With reduced motion, or if GSAP does not load, every scene
// shows its final state and nothing moves (html.still).
(function () {
  "use strict";
  var root = document.documentElement;
  var $ = function (id) {
    return document.getElementById(id);
  };
  var FRAME = 1000 / 12;
  var still = root.classList.contains("still");
  var G = window.gsap,
    ST = window.ScrollTrigger;
  if (!G || !ST) {
    still = true;
    root.classList.add("still");
  }
  if (!still) G.registerPlugin(ST);
  function lang() {
    return root.lang === "ar" ? "ar" : "en";
  }

  // ------------------------------------------------------------- (a) the symbol, on twos, as in the brand guide
  // The bowl is drawn, the teal soaks in, the first dot falls, the second dot locks the letter, one settle.
  // Silent on arrival; the ElevenLabs sounds load and play only after a tap on the symbol.
  (function symbol() {
    var fill = $("bowl-fill"),
      line = $("bowl-line"),
      d1 = $("d1"),
      d2 = $("d2"),
      all = $("all"),
      soak = $("soak");
    var button = $("replay");
    var playing = false,
      t0 = 0,
      cues = {},
      withSound = false;
    function clamp(x) {
      return x < 0 ? 0 : x > 1 ? 1 : x;
    }
    function prog(t, a, b) {
      return clamp((t - a) / (b - a));
    }
    function q(p, n) {
      return Math.floor(p * n) / n;
    }
    function dot(el, p, landedAt, t) {
      var y = -70 * (1 - p),
        squash = p >= 1 && t - landedAt < FRAME * 1.5;
      el.setAttribute(
        "transform",
        "translate(0 " +
          y.toFixed(1) +
          ") translate(12 0) scale(" +
          (squash ? "1.16 0.8" : "1 1") +
          ") translate(-12 0)",
      );
      el.style.opacity = p > 0 ? 1 : 0;
    }
    function render(t) {
      var a = q(prog(t, 150, 1050), 11);
      line.setAttribute("stroke-dashoffset", (1000 * (1 - a)).toFixed(0));
      var f = q(prog(t, 950, 1350), 5);
      fill.setAttribute("opacity", f.toFixed(2));
      line.setAttribute("opacity", (1 - f).toFixed(2));
      dot(d1, q(prog(t, 1350, 1600), 3), 1600, t);
      dot(d2, q(prog(t, 1600, 1850), 3), 1850, t);
      var s = prog(t, 1850, 2400),
        sink = t > 1850 && t < 1850 + FRAME * 2 ? 1.2 : 0;
      all.setAttribute(
        "transform",
        "translate(127 " + (275 + sink * 4.4).toFixed(1) + ") scale(4.4)",
      );
      var sq = q(s, 6);
      soak.setAttribute("rx", (20 + 80 * sq).toFixed(1));
      soak.setAttribute("ry", (3 + 10 * sq).toFixed(1));
      soak.setAttribute(
        "opacity",
        s > 0 && s < 1 ? (0.7 * (1 - sq)).toFixed(2) : 0,
      );
    }
    function tick(now) {
      if (!playing) return;
      var t = now - t0;
      render(Math.floor(t / FRAME) * FRAME);
      if (withSound) {
        if (!cues.a && t >= 150) cues.a = sound("arrival");
        if (!cues.d1 && t >= 1600) cues.d1 = sound("drop");
        if (!cues.d2 && t >= 1850) cues.d2 = sound("drop2");
        if (!cues.s && t >= 1900) cues.s = sound("settle");
      }
      if (t < 2500) requestAnimationFrame(tick);
      else {
        playing = false;
        button.classList.remove("playing");
        render(99999);
      }
    }
    function play(sounds) {
      withSound = sounds;
      if (sounds) button.classList.add("playing");
      if (still) {
        render(99999);
        if (sounds) {
          sound("drop2");
          setTimeout(function () {
            sound("settle");
            button.classList.remove("playing");
          }, 120);
        }
        return;
      }
      playing = true;
      cues = {};
      t0 = performance.now();
      render(0);
      requestAnimationFrame(tick);
    }
    // The recorded sounds (made with ElevenLabs to the brand brief), fetched on the first tap only.
    var ctx = null,
      buffers = {},
      loaded = null;
    function load() {
      if (loaded) return loaded;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return (loaded = Promise.resolve());
      ctx = new AC();
      loaded = Promise.all(
        ["arrival", "drop", "drop2", "settle"].map(function (name) {
          var file = name === "drop2" ? "drop-2" : name;
          return fetch("brand/sound/saqi-" + file + ".mp3")
            .then(function (r) {
              return r.arrayBuffer();
            })
            .then(function (b) {
              return new Promise(function (ok, no) {
                ctx.decodeAudioData(b, ok, no);
              });
            })
            .then(function (buf) {
              buffers[name] = buf;
            })
            .catch(function () {
              /* a missing sound stays silent */
            });
        }),
      );
      return loaded;
    }
    function sound(name) {
      if (!ctx || !buffers[name]) return 1;
      var s = ctx.createBufferSource();
      s.buffer = buffers[name];
      s.connect(ctx.destination);
      s.start();
      return 1;
    }
    button.addEventListener("click", function () {
      if (ctx && ctx.state === "suspended") ctx.resume();
      load().then(function () {
        if (ctx && ctx.state === "suspended") ctx.resume();
        play(true);
      });
    });
    play(false);
  })();

  // ------------------------------------------------------------- (b) forty years of the Mezaira'a squares
  (function loss() {
    var svg = $("grid"),
      yearEl = $("loss-year"),
      nEl = $("loss-n");
    var lines = document.querySelectorAll(".loss-lines [data-stage]");
    var SAND = [227, 207, 174],
      GREEN = [72, 110, 78];
    var palette = [];
    for (var i = 0; i <= 9; i++) {
      var k = i / 9;
      palette.push(
        "rgb(" +
          SAND.map(function (s, j) {
            return Math.round(s + (GREEN[j] - s) * k);
          }).join(",") +
          ")",
      );
    }
    fetch("story/cells.json")
      .then(function (r) {
        return r.json();
      })
      .then(function (d) {
        var NS = "http://www.w3.org/2000/svg";
        var c0 = Infinity,
          c1 = -Infinity,
          r0 = Infinity,
          r1 = -Infinity;
        d.cells.forEach(function (c) {
          c0 = Math.min(c0, c.c);
          c1 = Math.max(c1, c.c);
          r0 = Math.min(r0, c.r);
          r1 = Math.max(r1, c.r);
        });
        var pad = 1;
        svg.setAttribute(
          "viewBox",
          [
            (c0 - pad) * 3,
            (r0 - pad) * 3,
            (c1 - c0 + 1 + 2 * pad) * 3,
            (r1 - r0 + 1 + 2 * pad) * 3,
          ].join(" "),
        );
        svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
        var rects = d.cells.map(function (c) {
          var r = document.createElementNS(NS, "rect");
          r.setAttribute("x", c.c * 3 + 0.2);
          r.setAttribute("y", c.r * 3 + 0.2);
          r.setAttribute("width", 2.6);
          r.setAttribute("height", 2.6);
          r.setAttribute("rx", 0.5);
          svg.appendChild(r);
          return r;
        });
        var star = d.cells.filter(function (c) {
          return c.id === "C-143";
        })[0];
        if (star) {
          var ring = document.createElementNS(NS, "circle");
          ring.setAttribute("cx", star.c * 3 + 1.5);
          ring.setAttribute("cy", star.r * 3 + 1.5);
          ring.setAttribute("r", 3.4);
          ring.setAttribute("fill", "none");
          ring.setAttribute("stroke", "#193F38");
          ring.setAttribute("stroke-width", 0.7);
          svg.appendChild(ring);
        }
        var last = -1;
        function render(p) {
          var n = d.years.length;
          var i = Math.max(0, Math.min(n - 1, Math.floor(p * n)));
          if (i === last) return;
          last = i;
          yearEl.textContent = d.years[i];
          nEl.textContent = d.lost_by_year[i];
          d.cells.forEach(function (c, j) {
            rects[j].setAttribute("fill", palette[+c.v[i]]);
          });
          var stage = d.years[i] < 1994 ? 0 : d.years[i] < 2009 ? 1 : 2;
          Array.prototype.forEach.call(lines, function (l) {
            l.classList.toggle("on", +l.dataset.stage === stage);
          });
        }
        if (still) {
          render(1);
          return;
        }
        render(0);
        ST.create({
          trigger: "#loss",
          start: "top top",
          end: "bottom bottom",
          onUpdate: function (self) {
            render(Math.min(1, self.progress / 0.88));
          },
        });
      })
      .catch(function () {
        /* the numbers stay in the words below */
      });
  })();

  // ------------------------------------------------------------- the verdict, the drops
  (function verdict() {
    // The water: twenty drops leave, one comes back. The brand's own drop shape.
    var DROP =
      '<svg viewBox="-6 -26 34 30"><path fill="FILL" d="M0 0 Q-4 -11 5 -19 Q14 -26 25 -24 Q29 -11 20 -4 Q12 3 0 0Z"/></svg>';
    var box = $("drops");
    for (var i = 0; i < 20; i++)
      box.insertAdjacentHTML("beforeend", DROP.replace("FILL", "#9C5E2E"));
    $("refill").innerHTML = DROP.replace("FILL", "#146D69");
    if (still) return;
    var n = { v: 0 };
    ST.create({
      trigger: "#gone", start: "top 70%", once: true,
      onEnter: function () {
        G.fromTo(n, { v: 0 }, { v: 76, duration: 1.2, ease: "steps(19)", onUpdate: function () { $("gone-n").textContent = Math.round(n.v); } });
      },
    });
    G.from("#drops svg", {
      scrollTrigger: { trigger: "#pump", start: "top 60%" },
      y: -18,
      opacity: 0,
      duration: 0.25,
      ease: "steps(3)",
      stagger: { each: (FRAME / 1000) * 1.5, from: "start" },
    });
    G.from("#refill svg", {
      scrollTrigger: { trigger: "#pump", start: "top 60%" },
      y: -18,
      opacity: 0,
      duration: 0.25,
      ease: "steps(3)",
      delay: 2.6,
    });
  })();

  // ------------------------------------------------------------- (c) the morning message
  (function product() {
    var lines = JSON.parse($("voice-lines").textContent);
    var bubble = $("bubble"),
      btn = $("play-morning"),
      timeEl = $("voice-time"),
      said = $("said"),
      wave = $("wavebar");
    var chips = document.querySelectorAll("#minutes .m");
    var voices = document.querySelectorAll("#voices [data-v]");
    var BARS = 28,
      bars = [];
    // A fixed, hand-drawn looking waveform (the clip's loudness is not read; this is a picture of a voice note).
    var shape = [
      3, 6, 10, 7, 12, 16, 9, 5, 11, 18, 14, 8, 6, 13, 19, 12, 7, 10, 15, 9, 5,
      8, 14, 11, 6, 9, 5, 3,
    ];
    for (var i = 0; i < BARS; i++) {
      var b = document.createElement("i");
      b.style.height = shape[i] + 4 + "px";
      wave.appendChild(b);
      bars.push(b);
    }
    var audio = null,
      current = lang() === "ar" ? "ar" : "en",
      raf = 0;
    function fmt(s) {
      s = Math.max(0, Math.round(s));
      return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2);
    }
    function choose(v) {
      current = v;
      Array.prototype.forEach.call(voices, function (b) {
        b.setAttribute("aria-checked", b.dataset.v === v ? "true" : "false");
      });
      said.textContent = lines[v].t;
      said.lang = v;
      timeEl.textContent = fmt(lines[v].d);
      if (audio) {
        audio.pause();
        audio = null;
        bubble.classList.remove("playing");
      }
      paint(0);
    }
    function paint(t) {
      var d = lines[current].d;
      bars.forEach(function (b, i) {
        b.classList.toggle("done", t > 0 && i / BARS <= t / d);
      });
      Array.prototype.forEach.call(chips, function (c) {
        c.classList.toggle(
          "lit",
          t > 0 && t >= lines[current].c[+c.dataset.cue] + 0.6,
        );
      });
    }
    function loop() {
      if (!audio) return;
      paint(audio.currentTime);
      timeEl.textContent = fmt(lines[current].d - audio.currentTime);
      raf = requestAnimationFrame(loop);
    }
    btn.addEventListener("click", function () {
      if (audio && !audio.paused) {
        audio.pause();
        bubble.classList.remove("playing");
        return;
      }
      if (!audio) {
        // The clip loads only now, after the tap: a page that is only read never fetches it.
        audio = new Audio("story/voice/morning-" + current + ".mp3");
        audio.addEventListener("ended", function () {
          bubble.classList.remove("playing");
          cancelAnimationFrame(raf);
          paint(lines[current].d + 1);
          timeEl.textContent = fmt(lines[current].d);
        });
      }
      audio
        .play()
        .then(function () {
          bubble.classList.add("playing");
          loop();
        })
        .catch(function () {
          bubble.classList.remove("playing");
        });
    });
    Array.prototype.forEach.call(voices, function (b) {
      b.addEventListener("click", function () {
        choose(b.dataset.v);
      });
    });
    document.addEventListener("saqi:lang", function (e) {
      if (!audio || audio.paused) choose(e.detail === "ar" ? "ar" : "en");
    });
    choose(current);

    if (still) return;
    var tl = G.timeline({
      scrollTrigger: {
        trigger: "#product",
        start: "top top",
        end: "bottom bottom",
        scrub: 0.6,
      },
    });
    tl.from("#phone", { y: 90, duration: 0.5, ease: "power3.out" })
      .from("#bubble", {
        scale: 0.92,
        transformOrigin: "0% 50%",
        duration: 0.3,
        ease: "steps(4)",
      }, "<0.1")
      .from("#minutes .when, #minutes .m", {
        y: 16,
        opacity: 0,
        duration: 0.25,
        ease: "steps(3)",
        stagger: 0.22,
      })
      .from("#said", { opacity: 0, duration: 0.3 })
      .from(
        "#peek",
        { yPercent: 70, opacity: 0, duration: 0.7, ease: "power3.out" },
        "+=0.2",
      )
      .to({}, { duration: 0.3 });
  })();

  // ------------------------------------------------------------- (d) five languages, one voice
  (function ai() {
    var el = $("langs-cycle");
    var words = [
      ["اردو", "ur", "rtl"],
      ["বাংলা", "bn", "ltr"],
      ["മലയാളം", "ml", "ltr"],
      ["العربية", "ar", "rtl"],
      ["English", "en", "ltr"],
    ];
    var i = 0;
    function show() {
      el.textContent = words[i][0];
      el.lang = words[i][1];
      el.dir = words[i][2];
    }
    show();
    if (still) {
      // Nothing moves: the five names side by side, each in its own direction.
      el.textContent = "";
      el.removeAttribute("lang");
      el.style.display = "flex";
      el.style.flexWrap = "wrap";
      el.style.gap = "4px 18px";
      words.forEach(function (w) {
        var s = document.createElement("span");
        s.textContent = w[0];
        s.lang = w[1];
        s.dir = w[2];
        el.appendChild(s);
      });
      return;
    }
    setInterval(function () {
      if (document.hidden) return;
      G.to(el, {
        opacity: 0,
        y: -10,
        duration: (FRAME * 3) / 1000,
        ease: "steps(3)",
        onComplete: function () {
          i = (i + 1) % words.length;
          show();
          G.fromTo(
            el,
            { opacity: 0, y: 10 },
            {
              opacity: 1,
              y: 0,
              duration: (FRAME * 3) / 1000,
              ease: "steps(3)",
            },
          );
        },
      });
    }, 1800);
  })();

  if (!still)
    window.addEventListener("load", function () {
      ST.refresh();
    });
})();
