// Talk to Saqi. Starts a voice conversation with the private ElevenLabs agent and answers its two
// client tools from Saqi's own server routes. The API key never reaches this page: the server
// gives a short-lived conversation token.
// Farms: the stand-in by default. A real farm when the page is opened as /talk#farm=F-01&key=<farm
// key> (the fragment never reaches a server or a log), or as /talk#farm=F-01 on a phone where the
// owner already opened the farm card's private link (the owner's session cookie, which the browser
// sends by itself). The key stays in this closure and goes only, as the X-Saqi-Farm-Key header, to
// our own tool routes: never to ElevenLabs, never into the agent's prompt or variables.
(function () {
  "use strict";

  var NO_DATA = {
    ok: false,
    error: "the page could not reach Saqi's server",
    what_to_do:
      "Data not available: say that you cannot give these numbers right now and that the farm card has them. Do not guess a number.",
  };
  var TOOL_WORDS = {
    get_morning_line: "Saqi read today's morning line",
    get_farm_history: "Saqi read the farm's palm history",
  };

  var el = function (id) {
    return document.getElementById(id);
  };
  var talk = el("talk"),
    label = el("talk-label"),
    statusLine = el("status"),
    log = el("log");
  var config = null,
    conversation = null,
    language = "",
    busy = false;

  // The farm: the stand-in by default; a real farm only from its private link.
  var link = readLink();
  var farm = null,
    farmKey = null;

  function readLink() {
    var out = {};
    new URLSearchParams(location.hash.replace(/^#/, "")).forEach(function (v, k) {
      out[k] = v;
    });
    if (location.hash) {
      // Keep the farm key out of the address bar, history, screenshots and any shared link.
      history.replaceState(null, "", location.pathname);
    }
    return out;
  }

  function setFarm() {
    var standIns = config.stand_in_farms || [config.farm];
    var asked = /^[A-Z]-\d{2}$/.test(link.farm || "") ? link.farm : config.farm;
    var standIn = standIns.indexOf(asked) !== -1;
    farm = asked;
    farmKey = standIn ? null : link.key || null;
    el("farm-name").textContent = "Farm " + farm;
    el("band").hidden = !standIn;
    var tag = el("farm-tag");
    tag.textContent = standIn ? "Stand-in farm" : "Private link";
    tag.className = standIn ? "tag" : "tag private";
    el("farm-note").textContent = standIn
      ? "Invented farm for the demonstration. Its numbers are not a result."
      : "This farm's numbers open only with its private link. Without it, Saqi says they are not available here.";
  }

  function addLine(kind, who, text) {
    var empty = log.querySelector(".empty");
    if (empty) empty.remove();
    var li = document.createElement("li");
    li.className = kind;
    var w = document.createElement("span");
    w.className = "who";
    w.textContent = who;
    var t = document.createElement("span");
    t.dir = "auto";
    t.textContent = text;
    li.appendChild(w);
    li.appendChild(t);
    log.appendChild(li);
    log.scrollTop = log.scrollHeight;
  }

  function say(text) {
    statusLine.textContent = text;
  }

  function setButton(state) {
    talk.dataset.state = state;
    label.textContent =
      state === "live"
        ? "End the call"
        : state === "busy"
          ? "Connecting"
          : "Talk to Saqi";
  }

  function callTool(name, params) {
    var q = new URLSearchParams({
      farm: String((params && params.farm) || farm),
    });
    if (name === "get_morning_line")
      q.set("lang", String((params && params.lang) || language || "en"));
    var headers = {};
    if (farmKey && q.get("farm") === farm) headers["X-Saqi-Farm-Key"] = farmKey;
    addLine(
      "tool",
      "Saqi's data",
      TOOL_WORDS[name] + " (farm " + q.get("farm") + ").",
    );
    return fetch("/api/agent/tools/" + name + "?" + q.toString(), {
      headers: headers,
      cache: "no-store",
    })
      .then(function (r) {
        return r.text();
      })
      .catch(function () {
        return JSON.stringify(NO_DATA);
      });
  }

  // How to connect. Production: the public agent id only (the agent is protected by ElevenLabs'
  // origin allowlist and call limits), with no request to our token route. Development, when the
  // server says so: a signed conversation URL from /api/agent/token.
  function connection() {
    if (config.connect !== "token") {
      if (!config.agent_id) return Promise.reject(new Error("no agent is set up"));
      return Promise.resolve({ agentId: config.agent_id });
    }
    return fetch("/api/agent/token", { cache: "no-store" }).then(function (r) {
      return r.json().then(function (body) {
        if (!r.ok || !body.signed_url) throw new Error(body.error || "no conversation URL");
        return { signedUrl: body.signed_url };
      });
    });
  }

  // The voice library (about 1 MB) is fetched only when the visitor reaches for the call button,
  // so the page itself stays light on a phone on 4G.
  var VOICE_LIBRARY = "/talk/vendor/elevenlabs-client-1.38.0/lib.iife.js";
  var voiceLoad = null;
  function loadVoice() {
    if (window.ElevenLabsClient && window.ElevenLabsClient.Conversation) return Promise.resolve();
    if (!voiceLoad) {
      voiceLoad = new Promise(function (ok, no) {
        var s = document.createElement("script");
        s.src = VOICE_LIBRARY;
        s.onload = ok;
        s.onerror = function () {
          voiceLoad = null;
          no(new Error("voice library"));
        };
        document.head.appendChild(s);
      });
    }
    return voiceLoad;
  }
  ["pointerenter", "touchstart", "focus"].forEach(function (name) {
    talk.addEventListener(name, function () {
      loadVoice().catch(function () {});
    }, { passive: true, once: true });
  });

  function start() {
    busy = true;
    setButton("busy");
    say("Asking for your microphone.");
    var library = loadVoice().then(function () {
      if (!window.ElevenLabsClient || !window.ElevenLabsClient.Conversation) throw new Error("voice library");
    });
    library.catch(function () {}); // reported below, after the microphone answer
    navigator.mediaDevices
      .getUserMedia({ audio: true })
      .then(function (stream) {
        stream.getTracks().forEach(function (t) {
          t.stop();
        });
        return library;
      })
      .then(function () {
        say("Connecting to Saqi.");
        return connection();
      })
      .then(function (connect) {
        var options = {
          // WebSocket, not WebRTC: the browser sends its Origin on a WebSocket, which the agent's
          // allowlist checks; a WebRTC join reaches the agent without one and is refused.
          connectionType: "websocket",
          dynamicVariables: { farm_id: farm },
          libsampleratePath: config.libsamplerate_path,
          clientTools: {
            get_morning_line: function (p) {
              return callTool("get_morning_line", p);
            },
            get_farm_history: function (p) {
              return callTool("get_farm_history", p);
            },
          },
          onMessage: function (m) {
            var mine = m.role === "user" || m.source === "user";
            addLine(mine ? "you" : "saqi", mine ? "You" : "Saqi", m.message);
          },
          onModeChange: function (m) {
            say(
              m.mode === "speaking"
                ? "Saqi is speaking."
                : "Listening. Ask your question.",
            );
          },
          onError: function (message) {
            say("Something went wrong: " + message);
          },
          onDisconnect: function () {
            conversation = null;
            busy = false;
            setButton("idle");
            say("The call has ended.");
          },
        };
        if (connect.signedUrl) options.signedUrl = connect.signedUrl;
        else options.agentId = connect.agentId;
        if (language) options.overrides = { agent: { language: language } };
        return window.ElevenLabsClient.Conversation.startSession(options);
      })
      .then(function (c) {
        conversation = c;
        busy = false;
        setButton("live");
        say("Listening. Ask your question.");
      })
      .catch(function (err) {
        busy = false;
        setButton("idle");
        say(
          err && err.name === "NotAllowedError"
            ? "Saqi needs the microphone to hear you. Allow it and try again."
            : err && err.message === "voice library"
              ? "The voice library did not load. Reload the page."
              : "Saqi could not start: " +
                ((err && err.message) || "unknown error") +
                ".",
        );
      });
  }

  talk.addEventListener("click", function () {
    if (busy) return;
    if (conversation) {
      conversation.endSession();
      return;
    }
    start();
  });

  Array.prototype.forEach.call(
    document.querySelectorAll(".chip"),
    function (chip) {
      chip.addEventListener("click", function () {
        language = chip.dataset.lang;
        Array.prototype.forEach.call(
          document.querySelectorAll(".chip"),
          function (c) {
            c.setAttribute("aria-checked", c === chip ? "true" : "false");
          },
        );
        if (conversation)
          say(
            "The new language applies from the next call. Saqi also follows the language you speak.",
          );
      });
    },
  );

  var empty = document.createElement("li");
  empty.className = "empty";
  empty.textContent =
    "Press Talk to Saqi and ask your question. What you and Saqi say appears here.";
  log.appendChild(empty);

  fetch("/api/agent/config", { cache: "no-store" })
    .then(function (r) {
      return r.json();
    })
    .then(function (c) {
      config = c;
      setFarm();
      if (!c.voice_ready) say("The voice is not set up on this server yet.");
    })
    .catch(function () {
      say("Saqi's server did not answer. Reload the page.");
    });
})();
