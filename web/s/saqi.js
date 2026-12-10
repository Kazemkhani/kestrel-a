// Saqi: the shared behaviour of every page. No library; loaded with defer.
// The language (English or Arabic), the About panel, the header line on scroll, reveals as things arrive,
// and the dock that keeps the main action under the thumb on a phone.
// A page that renders its own language on the server (the farm card) says so in <meta name="saqi-lang"
// content="server">, and its
// language button is a plain link.
(function () {
  "use strict";
  var root = document.documentElement;
  var reduce =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------- language
  function setLang(lang, remember) {
    lang = lang === "ar" ? "ar" : "en";
    root.lang = lang;
    root.dir = lang === "ar" ? "rtl" : "ltr";
    var t = root.getAttribute("data-title-" + lang);
    if (t) document.title = t;
    if (remember) {
      try {
        localStorage.setItem("saqi-lang", lang);
      } catch (e) {
        /* private window: the choice lasts this page */
      }
      var url = new URL(location.href);
      url.searchParams.set("lang", lang);
      history.replaceState(
        history.state,
        "",
        url.pathname + url.search + location.hash,
      );
    }
    // Links to the other pages carry the language, so the next page opens in it.
    Array.prototype.forEach.call(
      document.querySelectorAll("a[data-keep-lang]"),
      function (a) {
        var u = new URL(a.getAttribute("href"), location.href);
        u.searchParams.set("lang", lang);
        a.setAttribute("href", u.pathname + u.search + u.hash);
      },
    );
    document.dispatchEvent(new CustomEvent("saqi:lang", { detail: lang }));
  }
  if (!document.querySelector('meta[name="saqi-lang"][content="server"]')) {
    setLang(root.lang, false);
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-lang-toggle]"),
      function (b) {
        b.addEventListener("click", function () {
          setLang(root.lang === "ar" ? "en" : "ar", true);
        });
      },
    );
  }
  window.SaqiLang = function () {
    return root.lang === "ar" ? "ar" : "en";
  };

  // ------------------------------------------------------------- About this prototype
  var about = document.getElementById("about");
  if (about) {
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-about]"),
      function (b) {
        b.addEventListener("click", function () {
          if (typeof about.showModal === "function") about.showModal();
          else about.setAttribute("open", "");
        });
      },
    );
    about.addEventListener("click", function (e) {
      // A tap on the dimmed page outside the panel closes it.
      if (e.target === about || e.target.closest("[data-close]"))
        about.close ? about.close() : about.removeAttribute("open");
    });
  }

  // ------------------------------------------------------------- the header's hairline once the page moves
  var head = document.querySelector(".site-head");
  function onScroll() {
    if (head) head.classList.toggle("scrolled", window.scrollY > 4);
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // ------------------------------------------------------------- reveals
  var items = document.querySelectorAll(".rv");
  if (reduce || !("IntersectionObserver" in window)) {
    Array.prototype.forEach.call(items, function (el) {
      el.classList.add("in");
    });
  } else {
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) {
            e.target.classList.add("in");
            io.unobserve(e.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.12 },
    );
    Array.prototype.forEach.call(items, function (el) {
      io.observe(el);
    });
  }

  // ------------------------------------------------------------- the dock
  var dock = document.querySelector(".dock");
  var after = document.querySelector("[data-dock-after]");
  var hideAt = document.querySelectorAll("[data-dock-hide]");
  if (dock && "IntersectionObserver" in window) {
    document.body.classList.add("has-dock");
    var past = !after,
      hidden = 0;
    var update = function () {
      dock.classList.toggle("on", past && hidden === 0);
    };
    if (after) {
      new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          past = !e.isIntersecting && e.boundingClientRect.top < 0;
        });
        update();
      }).observe(after);
    }
    var seen = new Set();
    var hio = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) seen.add(e.target);
        else seen.delete(e.target);
      });
      hidden = seen.size;
      update();
    });
    Array.prototype.forEach.call(hideAt, function (el) {
      hio.observe(el);
    });
    update();
  }
})();
