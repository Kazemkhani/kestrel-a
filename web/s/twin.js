// The digital twin: one morning at Al Mariah farm, as the worker and the owner live it.
// Two phones, eight steps, a step rail and autoplay. It builds itself inside every [data-twin] on the page
// (the home page and /twin/). No library; loaded with defer after /s/saqi.js.
//
// Every number is the calculator's, never typed for effect:
// - the morning line in five languages is the recorded line of 10 December 2026 (data/voice/F-00/2026-12-10.json),
//   Hindi from /api/morning-line?farm=F-00&lang=hi&date=2026-12-10; the clips are web/story/voice/morning-<lang>.mp3
//   (Hindi plays the Urdu clip, as on the home page);
// - the inputs and the week are that day's calculator output and farm card;
// - the forty years are the real Landsat vigour of the five map squares under the farm (cluster/vigour.json).
// tests/web/test_twin.py checks these against their sources.
(function () {
  "use strict";

  var reduce =
    window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------- what is said, in the worker's languages
  var LANGS = [
    { k: "ml", name: "മലയാളം", dir: "ltr" },
    { k: "hi", name: "हिन्दी", dir: "ltr", clip: "ur" },
    { k: "ur", name: "اردو", dir: "rtl" },
    { k: "bn", name: "বাংলা", dir: "ltr" },
    { k: "ar", name: "العربية", dir: "rtl" },
  ];
  var MORNING = {
    ml: "സുപ്രഭാതം. ഇന്ന്, വ്യാഴാഴ്ച: ലൈൻ 1, 185 മിനിറ്റ്. ലൈൻ 2, 180 മിനിറ്റ്. വെള്ളിയാഴ്ച ഉപ്പ് വേരുകൾക്ക് താഴേക്ക് പോകാൻ ഒരു നീണ്ട ഫ്ലഷ് കൂടി ചെയ്യുക: ലൈൻ 1, 290 മിനിറ്റ് കൂടി. ലൈൻ 2, 280 മിനിറ്റ് കൂടി. ഇത് ഉപദേശമാണ്. ഉടമയാണ് തീരുമാനിക്കുന്നത്.",
    hi: "सुप्रभात। आज, गुरुवार: लाइन 1, 185 मिनट। लाइन 2, 180 मिनट। शुक्रवार को एक लंबा फ्लश भी करें, ताकि नमक जड़ों से नीचे चला जाए: लाइन 1, 290 मिनट और। लाइन 2, 280 मिनट और। यह सलाह है। फ़ैसला मालिक करेंगे।",
    ur: "صبح بخیر۔ آج، جمعرات: لائن 1، 185 منٹ۔ لائن 2، 180 منٹ۔ جمعہ کو ایک لمبا فلش بھی کریں، تاکہ نمک جڑوں سے نیچے چلا جائے: لائن 1، 290 منٹ مزید۔ لائن 2، 280 منٹ مزید۔ یہ مشورہ ہے۔ فیصلہ مالک کرے گا۔",
    bn: "শুভ সকাল। আজ, বৃহস্পতিবার: লাইন 1, 185 মিনিট। লাইন 2, 180 মিনিট। শুক্রবার একবার লম্বা ফ্লাশও দিন, যাতে লবণ শিকড়ের নিচে নেমে যায়: লাইন 1, আরও 290 মিনিট। লাইন 2, আরও 280 মিনিট। এটা পরামর্শ। মালিক সিদ্ধান্ত নেবেন।",
    ar: "صباح الخير. اليوم، الخميس: الخط 1، 185 دقيقة. الخط 2، 180 دقيقة. يوم الجمعة، زيد غسلة وحدة طويلة عشان الملح ينزل تحت الجذور: الخط 1، 290 دقيقة زيادة. الخط 2، 280 دقيقة زيادة. هذي نصيحة. والقرار لصاحب المزرعة.",
    en: "Good morning. Today, Thursday: Line 1, 185 minutes. Line 2, 180 minutes. On Friday, add one long flush to wash the salt below the roots: Line 1, 290 more minutes. Line 2, 280 more minutes. This is advice. The owner decides.",
  };
  var ASK = {
    ml: "ഇന്ന് കാറ്റ് കൂടുതലാണ്. കൂടുതൽ വെള്ളം വേണോ?",
    hi: "आज हवा तेज़ है। ज़्यादा पानी दूँ?",
    ur: "آج ہوا تیز ہے۔ زیادہ پانی دوں؟",
    bn: "আজ খুব বাতাস। বেশি পানি দেব?",
    ar: "اليوم الهوا قوي. أزيد الماي؟",
    en: "The wind is strong today. More water?",
  };
  var ANSWER = {
    ml: "ഇന്നത്തെ മിനിറ്റുകളിൽ കാറ്റും കണക്കാക്കിയിട്ടുണ്ട്. ലൈൻ 1, 185 മിനിറ്റ്. ലൈൻ 2, 180 മിനിറ്റ്. ഇത് ഉപദേശമാണ്. ഉടമയാണ് തീരുമാനിക്കുന്നത്.",
    hi: "आज के मिनट में हवा पहले से गिनी गई है। लाइन 1, 185 मिनट। लाइन 2, 180 मिनट। यह सलाह है। फ़ैसला मालिक करेंगे।",
    ur: "آج کے منٹوں میں ہوا پہلے سے شامل ہے۔ لائن 1، 185 منٹ۔ لائن 2، 180 منٹ۔ یہ مشورہ ہے۔ فیصلہ مالک کرے گا۔",
    bn: "আজকের মিনিটে বাতাস আগেই ধরা আছে। লাইন 1, 185 মিনিট। লাইন 2, 180 মিনিট। এটা পরামর্শ। মালিক সিদ্ধান্ত নেবেন।",
    ar: "دقائق اليوم محسوب فيها الهوا. الخط 1، 185 دقيقة. الخط 2، 180 دقيقة. هذي نصيحة. والقرار لصاحب المزرعة.",
    en: "Today's minutes already count the wind. Line 1, 185 minutes. Line 2, 180 minutes. This is advice. The owner decides.",
  };
  var SAFE = {
    ml: "സുപ്രഭാതം. ഇന്ന് സാഖിക്ക് കണക്കുകളില്ല. പതിവുപോലെ വെള്ളം കൊടുക്കുക, ഉടമയോട് പറയുക.",
    hi: "सुप्रभात। आज साक़ी के पास कोई आँकड़े नहीं हैं। रोज़ की तरह पानी दें, और मालिक को बताएँ।",
    ur: "صبح بخیر۔ آج ساقی کے پاس کوئی نمبر نہیں ہیں۔ معمول کے مطابق پانی دیں، اور مالک کو بتائیں۔",
    bn: "শুভ সকাল। আজ সাকির কাছে কোনো হিসাব নেই। আগের মতোই পানি দিন, আর মালিককে জানান।",
    ar: "صباح الخير. ما عند ساقي أرقام اليوم. اسقِ مثل العادة، وخبّر صاحب المزرعة.",
    en: "Good morning. Saqi has no numbers today. Water as usual, and tell the owner.",
  };

  // ------------------------------------------------------------- the forty years under the farm (cluster/vigour.json)
  var FIRST_YEAR = 1984;
  var CELLS = [
    {
      id: "C-245",
      state: "slipping",
      since: 2017,
      v: [
        null,
        null,
        0.079,
        0.074,
        0.075,
        0.08,
        0.095,
        0.114,
        0.133,
        0.152,
        0.168,
        0.19,
        0.163,
        0.177,
        0.187,
        0.176,
        0.164,
        0.19,
        0.199,
        null,
        0.211,
        0.202,
        0.178,
        0.224,
        0.233,
        0.232,
        0.215,
        0.21,
        0.21,
        0.224,
        0.205,
        0.192,
        0.17,
        0.15,
        0.149,
        0.152,
        0.164,
        0.161,
        0.156,
        0.154,
        0.164,
        0.153,
      ],
    },
    {
      id: "C-246",
      state: "lost",
      since: 2005,
      v: [
        null,
        null,
        0.072,
        0.069,
        0.074,
        0.077,
        0.078,
        0.09,
        0.091,
        0.104,
        0.122,
        0.125,
        0.115,
        0.133,
        0.122,
        0.119,
        0.194,
        0.166,
        0.196,
        0.184,
        0.132,
        0.106,
        0.089,
        0.085,
        0.093,
        0.087,
        0.087,
        0.078,
        0.081,
        0.109,
        0.11,
        0.108,
        0.108,
        0.104,
        0.105,
        0.105,
        0.108,
        0.105,
        0.107,
        0.109,
        0.12,
        0.111,
      ],
    },
    {
      id: "C-251",
      state: "slipping",
      since: 2016,
      v: [
        null,
        null,
        0.082,
        0.08,
        0.083,
        0.081,
        0.083,
        0.092,
        0.106,
        0.114,
        0.135,
        0.129,
        0.115,
        0.126,
        0.147,
        0.135,
        0.124,
        0.144,
        0.157,
        0.149,
        0.166,
        0.15,
        0.143,
        0.172,
        0.195,
        0.187,
        0.189,
        0.171,
        0.164,
        0.184,
        0.17,
        0.153,
        0.15,
        0.14,
        0.137,
        0.148,
        0.152,
        0.149,
        0.147,
        0.149,
        0.156,
        0.142,
      ],
    },
    {
      id: "C-252",
      state: "lost",
      since: 2021,
      v: [
        null,
        null,
        0.077,
        0.074,
        0.075,
        0.077,
        0.082,
        0.086,
        0.101,
        0.111,
        0.142,
        0.156,
        0.153,
        0.185,
        0.188,
        0.185,
        0.191,
        0.219,
        0.221,
        null,
        0.186,
        0.151,
        0.139,
        0.139,
        0.164,
        0.131,
        0.134,
        0.143,
        0.133,
        0.159,
        0.161,
        0.151,
        0.151,
        0.148,
        0.142,
        0.145,
        0.151,
        0.141,
        0.139,
        0.138,
        0.143,
        0.135,
      ],
    },
    {
      id: "C-258",
      state: "slipping",
      since: 2018,
      v: [
        null,
        null,
        0.078,
        0.073,
        0.074,
        0.077,
        0.083,
        0.094,
        0.109,
        0.121,
        0.142,
        0.174,
        0.163,
        0.192,
        0.191,
        0.181,
        0.169,
        0.201,
        0.2,
        0.192,
        0.213,
        0.204,
        0.178,
        0.195,
        0.223,
        0.176,
        0.178,
        null,
        0.168,
        0.213,
        0.198,
        0.184,
        0.174,
        0.176,
        0.159,
        0.17,
        0.171,
        0.164,
        0.16,
        0.157,
        0.164,
        0.155,
      ],
    },
  ];

  // ------------------------------------------------------------- the steps
  // tag: "today" works today; "call" tested on a real phone call; "soon" coming.
  var STEPS = [
    {
      t: "06:00",
      tag: "today",
      who: "engine",
      en: "Saqi works out today's water.",
      ar: "ساقي يحسب ماء اليوم.",
      sen: "Today's weather, FAO guidance for date palms, each line's measured flow.",
      sar: "طقس اليوم، وإرشادات الفاو لنخيل التمر، وتدفّق كل خط المُقاس.",
    },
    {
      t: "06:30",
      tag: "call",
      who: "worker",
      en: "The worker's phone rings.",
      ar: "يرنّ هاتف العامل.",
      sen: "Any basic phone. No app, no data.",
      sar: "أي هاتف بسيط. بلا تطبيق وبلا إنترنت.",
    },
    {
      t: "06:31",
      tag: "today",
      who: "worker",
      en: "He hears today's minutes, in his own language.",
      ar: "يسمع دقائق اليوم، بلغته هو.",
      sen: "Tap a language. Press play to hear the real message.",
      sar: "اختر لغة. اضغط تشغيل لتسمع الرسالة الحقيقية.",
    },
    {
      t: "06:32",
      tag: "soon",
      who: "worker",
      en: "He asks. Saqi answers.",
      ar: "يسأل، وساقي يجيب.",
      sen: "Numbers only from the calculator. Never made up.",
      sar: "الأرقام من الحاسبة فقط، ولا تُختلق أبداً.",
    },
    {
      t: "06:30",
      tag: "today",
      who: "worker",
      en: "No numbers today? Water as usual.",
      ar: "لا أرقام اليوم؟ اسقِ كالعادة.",
      sen: "If any input is missing, Saqi never guesses. He tells the owner.",
      sar: "إن نقص أي مُدخل، لا يخمّن ساقي. ويخبر العامل المالك.",
    },
    {
      t: "06:35",
      tag: "soon",
      who: "owner",
      en: "The owner gets one line.",
      ar: "يصل المالك سطر واحد.",
      sen: "No calls to make. No guessing the water.",
      sar: "لا اتصالات، ولا تخمين للماء.",
    },
    {
      t: "07:10",
      tag: "today",
      who: "owner",
      en: "His farm card: the week's water.",
      ar: "بطاقة مزرعته: ماء الأسبوع.",
      sen: "Short daily runs. One long run on Friday to wash the salt out.",
      sar: "تشغيل يومي قصير، وتشغيل طويل يوم الجمعة لغسل الأملاح.",
    },
    {
      t: "07:12",
      tag: "today",
      who: "owner",
      en: "Forty years of his farm, from space.",
      ar: "أربعون عاماً من مزرعته، من الفضاء.",
      sen: "Landsat satellite images since the 1980s. Not a salt measurement.",
      sar: "صور لاندسات منذ الثمانينيات. ليست قياساً للملوحة.",
    },
  ];
  var TAGS = {
    today: ["Works today", "يعمل اليوم"],
    call: ["Tested on a real call", "جُرّب في مكالمة حقيقية"],
    soon: ["Coming", "قريباً"],
  };
  var DWELL = [6500, 5200, 9000, 7500, 6500, 5500, 6500, 7000];

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function L(en, ar) {
    return (
      '<span data-l="en">' +
      en +
      '</span><span data-l="ar" lang="ar">' +
      ar +
      "</span>"
    );
  }
  function page() {
    return document.documentElement.lang === "ar" ? "ar" : "en";
  }

  function spark() {
    var w = 260,
      h = 92,
      n = CELLS[0].v.length,
      lo = 0.06,
      hi = 0.24,
      out = "";
    function x(i) {
      return ((i / (n - 1)) * (w - 8) + 4).toFixed(1);
    }
    function y(v) {
      return (h - 6 - ((v - lo) / (hi - lo)) * (h - 14)).toFixed(1);
    }
    CELLS.forEach(function (c, k) {
      var d = "",
        pen = false;
      c.v.forEach(function (v, i) {
        if (v == null) {
          pen = false;
          return;
        }
        d += (pen ? "L" : "M") + x(i) + " " + y(v);
        pen = true;
      });
      out +=
        '<path class="sp ' +
        c.state +
        '" style="--k:' +
        k +
        '" pathLength="1" d="' +
        d +
        '"/>';
    });
    var y86 = x(1986 - FIRST_YEAR),
      y25 = x(2025 - FIRST_YEAR);
    return (
      '<svg class="tw-spark" viewBox="0 0 ' +
      w +
      " " +
      h +
      '" role="img" aria-label="Palm vigour of the five map squares under the farm, 1986 to 2025">' +
      '<line x1="4" x2="' +
      (w - 4) +
      '" y1="' +
      y(0.08) +
      '" y2="' +
      y(0.08) +
      '" class="sand-line"/>' +
      out +
      '<text x="' +
      y86 +
      '" y="' +
      (h - 1) +
      '" class="yr">1986</text><text x="' +
      y25 +
      '" y="' +
      (h - 1) +
      '" class="yr end">2025</text></svg>'
    );
  }

  function build(mount) {
    var langChips = LANGS.map(function (l, i) {
      return (
        '<button type="button" role="radio" aria-checked="' +
        (i === 0) +
        '" data-tl="' +
        l.k +
        '" lang="' +
        l.k +
        '" dir="' +
        l.dir +
        '">' +
        l.name +
        "</button>"
      );
    }).join("");
    var rail = STEPS.map(function (s, i) {
      return (
        '<li><button type="button" data-go="' +
        i +
        '" aria-label="Step ' +
        (i + 1) +
        '"><i></i><span class="num">' +
        s.t +
        "</span></button></li>"
      );
    }).join("");
    var week = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"],
      weekAr = ["سبت", "أحد", "اثنين", "ثلاثاء", "أربعاء", "خميس", "جمعة"];
    var bars = week
      .map(function (d, i) {
        var fri = i === 6;
        return (
          '<li style="--i:' +
          i +
          '"><span class="bar' +
          (fri ? " flush" : "") +
          '" style="--h:' +
          (fri ? 100 : 39) +
          '%">' +
          (fri ? '<span class="fl num">+290</span>' : "") +
          '<span class="run num">185</span></span><small>' +
          L(d, weekAr[i]) +
          "</small></li>"
        );
      })
      .join("");
    var legend =
      '<p class="tw-legend">' +
      '<span class="k slipping">' +
      L("3 slipping since 2016 to 2018", "3 تتراجع منذ 2016 إلى 2018") +
      "</span>" +
      '<span class="k lost">' +
      L("2 lost", "2 فُقدت") +
      "</span></p>";

    mount.innerHTML =
      '<div class="tw" data-step="0">' +
      '<div class="tw-head">' +
      '<span class="tw-clock num" aria-hidden="true">06:00</span>' +
      '<div class="tw-words" aria-live="polite"><p class="tw-cap"></p><p class="tw-sub"></p></div>' +
      '<span class="tw-tag"></span>' +
      "</div>" +
      '<div class="tw-stage">' +
      // the calculator, between the phones
      '<div class="tw-mid"><div class="tw-engine" aria-hidden="true">' +
      '<ul class="ins">' +
      '<li><b class="num">4.81 mm</b>' +
      L("today's weather", "طقس اليوم") +
      "</li>" +
      '<li><b class="num">FAO 56</b>' +
      L("date palm guidance", "إرشادات نخيل التمر") +
      "</li>" +
      '<li><b class="num">1.86 L/min</b>' +
      L("measured flow", "التدفّق المُقاس") +
      "</li>" +
      "</ul>" +
      '<span class="arrow"></span>' +
      '<p class="out"><span><b class="num">185</b>' +
      L("min, line 1", "دقيقة، الخط 1") +
      '</span><span><b class="num">180</b>' +
      L("min, line 2", "دقيقة، الخط 2") +
      "</span></p>" +
      "</div>" +
      '<div class="speech" dir="auto"></div></div>' +
      // the worker's basic phone
      '<figure class="dev worker" aria-label="The worker\'s basic phone">' +
      "<figcaption>" +
      L("Worker · basic phone", "العامل · هاتف بسيط") +
      "</figcaption>" +
      '<div class="fp"><span class="ear"></span>' +
      '<div class="lcd"><div class="lcd-top"><span class="bars"><i></i><i></i><i></i><i></i></span><span class="num lcd-mini">06:00</span><span class="batt"></span></div>' +
      '<div class="lcd-body"></div></div>' +
      '<div class="keys"><span class="k call"></span><span class="k nav"></span><span class="k end"></span>' +
      '<span class="pad">' +
      "123456789*0#"
        .split("")
        .map(function (c) {
          return "<i>" + c + "</i>";
        })
        .join("") +
      "</span></div>" +
      "</div>" +
      '<div class="tw-langs" role="radiogroup" aria-label="The worker\'s language">' +
      langChips +
      "</div>" +
      '<button type="button" class="tw-hear"><span class="ico"></span>' +
      L("Hear the real message", "اسمع الرسالة الحقيقية") +
      "</button>" +
      "</figure>" +
      // the owner's smartphone
      '<figure class="dev owner" aria-label="The owner\'s smartphone">' +
      "<figcaption>" +
      L("Owner · smartphone", "المالك · هاتف ذكي") +
      "</figcaption>" +
      '<div class="sp-phone"><span class="notch"></span><div class="scr">' +
      '<div class="lock"><span class="num big-time">06:00</span><span class="date">' +
      L("Thursday 10 December", "الخميس 10 ديسمبر") +
      "</span>" +
      '<div class="note"><span class="app"><svg viewBox="110 120 800 880" aria-hidden="true"><use href="#tw-qaf"/></svg>' +
      L("Saqi · Al Mariah farm", "ساقي · مزرعة المارية") +
      '<small class="num">06:35</small></span>' +
      "<p>" +
      L(
        "Workers briefed at 06:30. 2 lines: 185 and 180 min. Flush on Friday.",
        "أُبلغ العمال الساعة 06:30. خطّان: 185 و180 دقيقة. الغسلة يوم الجمعة.",
      ) +
      "</p></div></div>" +
      '<div class="app-card"><p class="app-h">' +
      L("Al Mariah farm", "مزرعة المارية") +
      "</p>" +
      '<p class="app-t">' +
      L("Water this week · line 1", "ماء الأسبوع · الخط 1") +
      "</p>" +
      '<ol class="week">' +
      bars +
      "</ol>" +
      '<p class="app-big"><b class="num">2,649</b> ' +
      L(
        "litres per palm this week. Never less than they need.",
        "لتر لكل نخلة هذا الأسبوع، ولا يقل عن حاجتها.",
      ) +
      "</p>" +
      '<a class="app-link" href="/card/F-00" data-keep-lang>' +
      L("Open the farm card", "افتح بطاقة المزرعة") +
      "</a></div>" +
      '<div class="app-map"><p class="app-h">' +
      L("Your palms since 1986", "نخيلك منذ 1986") +
      "</p>" +
      '<div class="sat" role="img" aria-label="Landsat view of the Mezaira\'a cluster, 2000 and 2025"><span class="y2000"><b class="num">2000</b></span><span class="y2025"><b class="num">2025</b></span></div>' +
      spark() +
      legend +
      '<a class="app-link" href="/map/" data-keep-lang>' +
      L("Open the farm map", "افتح خريطة المزارع") +
      "</a></div>" +
      "</div></div>" +
      "</figure>" +
      "</div>" +
      '<div class="tw-ctrl">' +
      '<button type="button" class="tw-play" aria-pressed="false"><span class="ico"></span><span class="lbl"></span></button>' +
      '<ol class="tw-rail">' +
      rail +
      "</ol>" +
      '<button type="button" class="tw-next" aria-label="Next step"><span class="ico"></span></button>' +
      "</div>" +
      '<p class="tw-fine">' +
      L(
        "Worker lines machine translated, not yet checked by a native speaker.",
        "جمل العامل مترجمة آلياً، ولم يراجعها متحدث أصلي بعد.",
      ) +
      "</p>" +
      "</div>" +
      '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><g id="tw-qaf" transform="translate(127 275) scale(4.4)">' +
      '<path fill="#F7F3EC" fill-rule="evenodd" d="M7 74C9 105 39 121 79 116C110 112 130 94 141 76C122 83 99 78 91 62C80 40 94 14 118 5C149 -7 176 14 175 49C174 95 143 143 90 153C39 163 -4 137 0 96Q1 85 7 74ZM113 44C108 60 126 66 147 56C151 40 143 25 132 25C124 25 117 33 113 44Z"/>' +
      '<path transform="translate(100 -12)" fill="#CA824B" d="M0 0 Q-4 -11 5 -19 Q14 -26 25 -24 Q29 -11 20 -4 Q12 3 0 0Z"/>' +
      '<path transform="translate(133 -16)" fill="#CA824B" d="M0 0 Q-4 -11 5 -19 Q14 -26 25 -24 Q29 -11 20 -4 Q12 3 0 0Z"/></g></defs></svg>';

    var tw = mount.querySelector(".tw");
    var q = function (s) {
      return tw.querySelector(s);
    };
    var lang = "ml",
      step = 0,
      playing = false,
      timer = null,
      audio = null,
      visible = false;

    function bubble(who, text, l) {
      var meta = LANGS.filter(function (x) {
        return x.k === l;
      })[0] || { dir: "ltr" };
      // Under the worker's own words, the same words in the page's language (none when they are the same).
      var own = text[l],
        gloss = l === page() ? "" : text[page()];
      return (
        '<div class="b ' +
        who +
        '"><span class="who">' +
        (who === "saqi" ? "Saqi" : L("Worker", "العامل")) +
        "</span>" +
        '<p lang="' +
        l +
        '" dir="' +
        meta.dir +
        '">' +
        esc(own) +
        "</p>" +
        (gloss ? '<p class="gloss" dir="auto">' + esc(gloss) + "</p>" : "") +
        "</div>"
      );
    }

    function renderWorker() {
      var body = q(".lcd-body"),
        speech = q(".speech");
      var s = step;
      var html = "",
        talk = "";
      if (s === 0 || s >= 5) {
        html =
          '<span class="num lcd-big">' +
          STEPS[s].t +
          '</span><span class="lcd-date">' +
          L("Thu 10 Dec", "خميس 10 ديسمبر") +
          "</span>" +
          (s >= 5
            ? '<span class="lcd-last">' +
              L("Saqi · 2:41", "ساقي · 2:41") +
              "</span>"
            : "");
      } else if (s === 1) {
        html =
          '<span class="ring"><svg viewBox="110 120 800 880" aria-hidden="true"><use href="#tw-qaf"/></svg></span><span class="lcd-name">Saqi</span><span class="lcd-date">' +
          L("Calling…", "يتصل…") +
          "</span>";
      } else {
        html =
          '<span class="lcd-name">Saqi</span><span class="num lcd-timer">' +
          (s === 2 ? "00:14" : s === 3 ? "01:52" : "00:09") +
          '</span><span class="wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span>';
        if (s === 2) talk = bubble("saqi", MORNING, lang);
        if (s === 3)
          talk = bubble("worker", ASK, lang) + bubble("saqi", ANSWER, lang);
        if (s === 4)
          talk =
            '<p class="another">' +
            L(
              "Another morning: the forecast did not arrive.",
              "صباح آخر: لم يصل توقّع الطقس.",
            ) +
            "</p>" +
            bubble("saqi", SAFE, lang);
      }
      body.innerHTML = html;
      speech.innerHTML = talk;
      q(".lcd-mini").textContent = STEPS[s].t;
    }

    function render() {
      var s = STEPS[step];
      tw.setAttribute("data-step", step);
      tw.setAttribute("data-who", s.who);
      q(".tw-clock").textContent = s.t;
      q(".tw-cap").innerHTML = L(s.en, s.ar);
      q(".tw-sub").innerHTML = L(s.sen, s.sar);
      var tag = q(".tw-tag");
      tag.className = "tw-tag " + s.tag;
      tag.innerHTML = "<i></i>" + L(TAGS[s.tag][0], TAGS[s.tag][1]);
      q(".big-time").textContent =
        s.t;
      Array.prototype.forEach.call(
        tw.querySelectorAll("[data-go]"),
        function (b, i) {
          b.setAttribute("aria-current", i === step ? "step" : "false");
          b.classList.toggle("done", i < step);
        },
      );
      if (step === 7) q(".sat").classList.add("on");
      renderWorker();
      if (step !== 2) stopAudio();
      // restart the step's own animations
      tw.classList.remove("go");
      void tw.offsetWidth;
      tw.classList.add("go");
    }

    function stopAudio() {
      if (audio) {
        audio.pause();
        audio = null;
      }
      q(".tw-hear").classList.remove("on");
    }
    function hear() {
      if (audio) {
        stopAudio();
        return;
      }
      if (step !== 2) go(2, true);
      var meta = LANGS.filter(function (x) {
        return x.k === lang;
      })[0];
      audio = new Audio("/story/voice/morning-" + (meta.clip || lang) + ".mp3");
      q(".tw-hear").classList.add("on");
      audio.addEventListener("ended", function () {
        stopAudio();
        if (playing) schedule(1200);
      });
      audio.play().catch(stopAudio);
      clearTimeout(timer);
    }

    function go(i, byHand) {
      step = (i + STEPS.length) % STEPS.length;
      if (byHand && playing) schedule();
      render();
    }
    function schedule(ms) {
      clearTimeout(timer);
      if (!playing || !visible) return;
      timer = setTimeout(function () {
        if (audio) return;
        go(step + 1);
        schedule();
      }, ms || DWELL[step]);
    }
    function setPlaying(on) {
      playing = on;
      var b = q(".tw-play");
      b.setAttribute("aria-pressed", on ? "true" : "false");
      b.setAttribute("aria-label", on ? "Pause" : "Play the morning");
      b.querySelector(".lbl").innerHTML = on
        ? L("Pause", "إيقاف")
        : L("Play the morning", "شغّل الصباح");
      tw.classList.toggle("playing", on);
      if (on) schedule();
      else clearTimeout(timer);
    }

    tw.addEventListener("click", function (e) {
      var g = e.target.closest("[data-go]");
      if (g) {
        go(+g.getAttribute("data-go"), true);
        return;
      }
      if (e.target.closest(".tw-next")) {
        go(step + 1, true);
        return;
      }
      if (e.target.closest(".tw-play")) {
        setPlaying(!playing);
        return;
      }
      if (e.target.closest(".tw-hear")) {
        hear();
        return;
      }
      var c = e.target.closest("[data-tl]");
      if (c) {
        lang = c.getAttribute("data-tl");
        Array.prototype.forEach.call(
          tw.querySelectorAll("[data-tl]"),
          function (x) {
            x.setAttribute("aria-checked", x === c ? "true" : "false");
          },
        );
        var was = !!audio;
        stopAudio();
        if (step < 2 || step > 4) go(2, true);
        else renderWorker();
        if (was) hear();
      }
    });
    document.addEventListener("saqi:lang", function () {
      render();
      setPlaying(playing);
    });

    render();
    setPlaying(false);
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(
        function (es) {
          visible = es[0].isIntersecting;
          if (visible && !reduce && !tw.dataset.started) {
            tw.dataset.started = "1";
            setPlaying(true);
          } else if (playing) schedule();
          if (!visible) clearTimeout(timer);
        },
        { threshold: 0.35 },
      );
      io.observe(tw);
    }
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-twin]"), build);
})();
