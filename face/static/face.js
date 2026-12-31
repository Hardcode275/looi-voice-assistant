(() => {
  const canvas = document.getElementById("face-canvas");
  const ctx = canvas.getContext("2d");
  const eyeBuf = document.createElement("canvas");
  eyeBuf.width = 420;
  eyeBuf.height = 420;
  const eyeCtx = eyeBuf.getContext("2d");
  const stage = document.getElementById("stage");
  const talkBtn = document.getElementById("talk-btn");
  const stopResetBtn = document.getElementById("stop-reset-btn");
  const statusLabel = document.getElementById("status-label");
  const stateDot = document.getElementById("state-dot");
  const fullscreenBtn = document.getElementById("fullscreen-btn");

  const userBar = document.getElementById("user-bar");
  const bottomDock = document.getElementById("bottom-dock");
  const menuToggleBtn = document.getElementById("menu-toggle-btn");
  const mainMenuPanel = document.getElementById("main-menu-panel");
  const menuCloseBtn = document.getElementById("menu-close-btn");
  const menuUsernameLabel = document.getElementById("menu-username-label");
  const menuHoyDot = document.getElementById("menu-hoy-dot");
  const menuColorHex = document.getElementById("menu-color-hex");
  const menuFullscreenBtn = document.getElementById("menu-fullscreen-btn");
  const profileBtn = document.getElementById("profile-btn");
  const userAvatar = document.getElementById("user-avatar");
  const userDot = document.getElementById("user-dot");
  const userNameLabel = document.getElementById("user-name-label");
  const wakeToggleBtn = document.getElementById("wake-toggle-btn");
  const hoyBtn = document.getElementById("hoy-btn");
  const hoyBadge = document.getElementById("hoy-badge");
  const gesturesBtn = document.getElementById("gestures-btn");
  const colorBtn = document.getElementById("color-btn");
  const colorPopover = document.getElementById("color-popover");
  const colorCloseBtn = document.getElementById("color-close-btn");
  const colorSwatchesWrap = document.getElementById("color-swatches");
  const colorCustomInput = document.getElementById("color-custom-input");
  const colorHexLabel = document.getElementById("color-hex-label");
  const wardrobeBtn = document.getElementById("wardrobe-btn");
  const wardrobePopover = document.getElementById("wardrobe-popover");
  const wardrobeCloseBtn = document.getElementById("wardrobe-close-btn");
  const wardrobeTabHats = document.getElementById("wardrobe-tab-hats");
  const wardrobeTabMustaches = document.getElementById("wardrobe-tab-mustaches");
  const wardrobePanelHats = document.getElementById("wardrobe-panel-hats");
  const wardrobePanelMustaches = document.getElementById("wardrobe-panel-mustaches");
  const menuWardrobeIco = document.getElementById("menu-wardrobe-ico");
  const menuWardrobeTag = document.getElementById("menu-wardrobe-tag");
  const menuRandomBtn = document.getElementById("menu-random-btn");
  const menuRandomTag = document.getElementById("menu-random-tag");
  const wardrobeRandomBtn = document.getElementById("wardrobe-random-btn");
  const hatOptionsWrap = document.getElementById("hat-options");
  const hatNoneBtn = document.getElementById("hat-none-btn");
  const mustacheOptionsWrap = document.getElementById("mustache-options");
  const mustacheNoneBtn = document.getElementById("mustache-none-btn");
  const visorToggleBtn = document.getElementById("visor-toggle-btn");
  const visorStateHint = document.getElementById("visor-state-hint");
  const captionsToggleBtn = document.getElementById("captions-toggle-btn");
  const usagePill = document.getElementById("usage-pill");
  const timerBadge = document.getElementById("timer-badge");
  const timerLabelTxt = document.getElementById("timer-label-txt");
  const timerCancelBtn = document.getElementById("timer-cancel-btn");
  const captionsHud = document.getElementById("captions-hud");
  const captionUser = document.getElementById("caption-user");
  const captionBot = document.getElementById("caption-bot");
  const logoutBtn = document.getElementById("logout-btn");

  const hoyOverlay = document.getElementById("hoy-overlay");
  const hoyCloseBtn = document.getElementById("hoy-close-btn");
  const hoyTaskForm = document.getElementById("hoy-task-form");
  const hoyTaskInput = document.getElementById("hoy-task-input");
  const hoyTaskList = document.getElementById("hoy-task-list");
  const hoyHabitForm = document.getElementById("hoy-habit-form");
  const hoyHabitInput = document.getElementById("hoy-habit-input");
  const hoyHabitList = document.getElementById("hoy-habit-list");
  const hoyTimerStop = document.getElementById("hoy-timer-stop");

  const gesturesOverlay = document.getElementById("gestures-overlay");
  const gesturesCloseBtn = document.getElementById("gestures-close-btn");

  const authOverlay = document.getElementById("auth-overlay");
  const googleLoginBtn = document.getElementById("google-login-btn");
  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const authForm = document.getElementById("auth-form");
  const authUsername = document.getElementById("auth-username");
  const registerNameWrap = document.getElementById("register-name-wrap");
  const authDisplayName = document.getElementById("auth-display-name");
  const authPassword = document.getElementById("auth-password");
  const authRemember = document.getElementById("auth-remember");
  const authError = document.getElementById("auth-error");
  const authSubmit = document.getElementById("auth-submit");

  const profileOverlay = document.getElementById("profile-overlay");
  const profileCloseBtn = document.getElementById("profile-close-btn");
  const profileUsernameSub = document.getElementById("profile-username-sub");
  const profileForm = document.getElementById("profile-form");
  const profileDisplayName = document.getElementById("profile-display-name");
  const profileVoice = document.getElementById("profile-voice");
  const profileNotes = document.getElementById("profile-notes");
  const profileColorInput = document.getElementById("profile-color");
  const profileColorHex = document.getElementById("profile-color-hex");
  const profileColorReset = document.getElementById("profile-color-reset");
  const profileHatSelect = document.getElementById("profile-hat");
  const profileMustacheSelect = document.getElementById("profile-mustache");
  const profileVisorSelect = document.getElementById("profile-visor");
  const profileLocationInput = document.getElementById("profile-location");
  const profileDetectLocBtn = document.getElementById("profile-detect-location-btn");
  const profileMsg = document.getElementById("profile-msg");
  const clearHistoryBtn = document.getElementById("clear-history-btn");

  const TOKEN_STORAGE_KEY = "chuzy_device_token";
  const GEO_CACHE_KEY = "chuzy_geo_cache";
  const USERNAME_STORAGE_KEY = "chuzy_saved_username";
  const CAPTIONS_STORAGE_KEY = "chuzy_captions_enabled";
  const COLOR_STORAGE_KEY = "chuzy_face_color";
  const DEFAULT_FACE_COLOR = "#00e5ff";
  const HAT_STORAGE_KEY = "chuzy_face_hat";
  const DEFAULT_FACE_HAT = "cap";
  const HAT_META = {
    cap: { icon: "🧢", label: "Gorra" },
    tophat: { icon: "🎩", label: "Copa" },
    beanie: { icon: "🧶", label: "Gorro" },
    crown: { icon: "👑", label: "Corona" },
    wizard: { icon: "🧙", label: "Mago" },
    cowboy: { icon: "🤠", label: "Vaquero" },
    beret: { icon: "🎨", label: "Boina" },
    party: { icon: "🥳", label: "Fiesta" },
    none: { icon: "🚫", label: "Sin sombrero" },
  };
  const MUSTACHE_STORAGE_KEY = "chuzy_face_mustache";
  const DEFAULT_FACE_MUSTACHE = "none";
  const MUSTACHE_META = {
    none: { icon: "🥸", label: "Ninguno" },
    handlebar: { icon: "🤵", label: "Manillar" },
    classic: { icon: "👨", label: "Clásico" },
    walrus: { icon: "🦭", label: "Morsa" },
    pencil: { icon: "🕴", label: "Fino" },
    imperial: { icon: "👑", label: "Imperial" },
    dali: { icon: "🎨", label: "Dalí" },
    viking: { icon: "⚔", label: "Vikingo" },
    cat: { icon: "🐱", label: "Bigotes" },
  };
  const VISOR_STORAGE_KEY = "chuzy_face_visor_v2";
  const DEFAULT_FACE_VISOR = "solid";
  const VISOR_META = {
    solid: { label: "Línea sólida", hint: "Trazo continuo activo" },
    none: { label: "Sin línea", hint: "Desactivada" },
  };
  const RANDOM_FACE_COLORS = [
    "#00e5ff",
    "#38ff8c",
    "#b066ff",
    "#ff4fa3",
    "#ffb020",
    "#ff5252",
    "#4d8dff",
    "#f2f7ff",
  ];
  const RANDOM_EXPRESSIONS = [
    { id: "happy", tag: "😄 Feliz" },
    { id: "laugh", tag: "😆 Risa" },
    { id: "love", tag: "😍 Enamorado" },
    { id: "starry", tag: "🤩 Deslumbrado" },
    { id: "cool", tag: "😎 Genial" },
    { id: "complicit", tag: "😏 Complicidad" },
    { id: "confident", tag: "💪 Seguro" },
    { id: "curious", tag: "🤔 Curioso" },
    { id: "skeptical", tag: "🤨 Escéptico" },
    { id: "oops", tag: "😅 Oops" },
    { id: "shy", tag: "😳 Vergüenza" },
    { id: "surprised", tag: "😲 Sorpresa" },
    { id: "shock", tag: "😱 Shock" },
    { id: "dizzy", tag: "😵 Mareado" },
    { id: "sleepy", tag: "😴 Dormido" },
    { id: "angry", tag: "😠 Enfado" },
    { id: "sad", tag: "😢 Tristeza" },
    { id: "thinking", tag: "💭 Pensando" },
    { id: "listening", tag: "🎙 Escuchando" },
  ];

  let authMode = "login"; // login | register
  let currentUser = null;
  let googleOauthEnabled = false;
  let greetedUserId = null;
  let pendingGreetingAudio = null;
  let thinkingWatchdogId = null;
  let authBootstrapPromise = null;
  let suppressNextClickUntil = 0;
  let captionsEnabled = (() => {
    try { return localStorage.getItem(CAPTIONS_STORAGE_KEY) !== "false"; } catch (_) { return true; }
  })();
  let currentEmotion = "neutral";
  let emotionUntil = 0;
  let activeMotion = null; // { kind: "nod" | "shake" | "idea" | "celebrate", startedAt, durationMs }
  let prevRemoteState = "idle";
  let pointerNormX = 0;
  let pointerNormY = 0;
  let pointerFollowUntil = 0;
  let lastInteractionAt = performance.now();
  let wasSleepy = false;
  let petLastX = 0;
  let petLastDir = 0;
  let petSwipes = 0;
  let petWindowStart = 0;
  let petCooldownUntil = 0;
  const SLEEP_IDLE_MS = 120000;
  const confettiParticles = [];
  let activeTimer = null;
  let pendingTasksCount = 0;

  function formatMmSs(totalSec) {
    const s = Math.max(0, Math.floor(totalSec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  }

  function renderTimerBadge() {
    if (!timerBadge || !timerLabelTxt) return;
    if (!currentUser || !activeTimer) {
      timerBadge.classList.add("hidden");
      return;
    }
    const remSec = Math.max(0, Math.ceil((activeTimer.endsAtMs - Date.now()) / 1000));
    if (remSec <= 0) {
      timerBadge.classList.add("hidden");
      return;
    }
    timerLabelTxt.textContent = `${formatMmSs(remSec)} • ${activeTimer.label || "Pomodoro"}`;
    timerBadge.classList.remove("hidden");
  }

  function applyProductivitySync(timerObj, pendingCount) {
    if (typeof pendingCount === "number") {
      pendingTasksCount = pendingCount;
      if (hoyBadge) {
        hoyBadge.textContent = String(pendingCount);
        hoyBadge.classList.toggle("hidden", pendingCount <= 0);
      }
      if (menuHoyDot) {
        menuHoyDot.textContent = String(pendingCount);
        menuHoyDot.classList.toggle("hidden", pendingCount <= 0);
      }
    }
    if (timerObj && Number(timerObj.remaining_seconds) > 0) {
      activeTimer = {
        label: timerObj.label || "Pomodoro",
        mode: timerObj.mode || "focus",
        duration_seconds: Math.max(10, Number(timerObj.duration_seconds) || 1500),
        endsAtMs: Date.now() + Number(timerObj.remaining_seconds) * 1000,
      };
    } else {
      activeTimer = null;
    }
    renderTimerBadge();
    if (hoyOverlay && !hoyOverlay.classList.contains("hidden")) {
      refreshHoyData();
    }
  }

  async function refreshHoyData() {
    if (!currentUser) return;
    try {
      const [tData, hData] = await Promise.all([apiJson("/api/tasks"), apiJson("/api/habits")]);
      applyProductivitySync(activeTimer ? { ...activeTimer, remaining_seconds: Math.max(0, Math.ceil((activeTimer.endsAtMs - Date.now()) / 1000)) } : null, tData.pending_count);
      renderTaskList(tData.tasks || []);
      renderHabitList(hData.habits || []);
    } catch (_) {}
  }

  function renderTaskList(tasks) {
    if (!hoyTaskList) return;
    hoyTaskList.textContent = "";
    if (!tasks.length) {
      const li = document.createElement("li");
      li.className = "hoy-empty";
      li.textContent = "Sin tareas aún. Pídele a Chuzy o agrega una arriba.";
      hoyTaskList.appendChild(li);
      return;
    }
    for (const t of tasks) {
      const li = document.createElement("li");
      li.className = `hoy-item${t.status === "done" ? " done" : ""}`;
      const left = document.createElement("label");
      left.className = "hoy-item-left";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = t.status === "done";
      cb.addEventListener("change", async () => {
        try {
          await apiJson(`/api/tasks/${t.id}`, {
            method: "PATCH",
            body: JSON.stringify({ status: cb.checked ? "done" : "pending" }),
          });
          if (cb.checked) {
            setEmotionHint("laugh", 3600);
            triggerMotion("celebrate");
          }
          await refreshHoyData();
        } catch (_) {}
      });
      const span = document.createElement("span");
      span.className = "hoy-item-title";
      span.textContent = t.title;
      left.appendChild(cb);
      left.appendChild(span);

      const del = document.createElement("button");
      del.type = "button";
      del.className = "timer-cancel-x";
      del.textContent = "✕";
      del.title = "Eliminar tarea";
      del.addEventListener("click", async () => {
        try {
          await apiJson(`/api/tasks/${t.id}`, { method: "DELETE" });
          await refreshHoyData();
        } catch (_) {}
      });

      li.appendChild(left);
      li.appendChild(del);
      hoyTaskList.appendChild(li);
    }
  }

  function renderHabitList(habits) {
    if (!hoyHabitList) return;
    hoyHabitList.textContent = "";
    if (!habits.length) {
      const li = document.createElement("li");
      li.className = "hoy-empty";
      li.textContent = "Sin hábitos aún. Crea uno para llevar tu racha.";
      hoyHabitList.appendChild(li);
      return;
    }
    for (const h of habits) {
      const li = document.createElement("li");
      li.className = `hoy-item${h.done_today ? " done" : ""}`;
      const left = document.createElement("div");
      left.className = "hoy-item-left";
      const checkBtn = document.createElement("button");
      checkBtn.type = "button";
      checkBtn.className = "mini-pill-btn";
      checkBtn.textContent = h.done_today ? `✓ ${h.streak}d` : `Hoy (${h.streak}d)`;
      checkBtn.disabled = Boolean(h.done_today);
      checkBtn.addEventListener("click", async () => {
        try {
          await apiJson(`/api/habits/${h.id}/checkin`, { method: "POST" });
          setEmotionHint("laugh", 3600);
          triggerMotion("celebrate");
          await refreshHoyData();
        } catch (_) {}
      });
      const span = document.createElement("span");
      span.className = "hoy-item-title";
      span.textContent = h.name;
      left.appendChild(checkBtn);
      left.appendChild(span);

      const del = document.createElement("button");
      del.type = "button";
      del.className = "timer-cancel-x";
      del.textContent = "✕";
      del.title = "Eliminar hábito";
      del.addEventListener("click", async () => {
        try {
          await apiJson(`/api/habits/${h.id}`, { method: "DELETE" });
          await refreshHoyData();
        } catch (_) {}
      });

      li.appendChild(left);
      li.appendChild(del);
      hoyHabitList.appendChild(li);
    }
  }

  setInterval(renderTimerBadge, 500);

  let lastProviderBadge = "";
  let lastTtsBadge = "";

  function applyUsageBadge(usage, providerName = "", ttsName = "") {
    if (providerName) lastProviderBadge = String(providerName).split(":")[0];
    if (ttsName) lastTtsBadge = String(ttsName);
    if (!usagePill || !usage) return;
    const used = Number(usage.used_today ?? 0);
    const limit = Number(usage.limit_today ?? 50);
    usagePill.textContent = lastProviderBadge ? `${used}/${limit} · ${lastProviderBadge}` : `${used}/${limit}`;
    const details = [`Consultas hoy: ${used}/${limit}`];
    if (lastProviderBadge) details.push(`IA: ${lastProviderBadge}`);
    if (lastTtsBadge) details.push(`Voz: ${lastTtsBadge}`);
    usagePill.title = details.join(" | ");
  }

  function syncCaptionsUi() {
    if (captionsToggleBtn) {
      captionsToggleBtn.classList.toggle("active", captionsEnabled);
      captionsToggleBtn.classList.toggle("off", !captionsEnabled);
    }
    if (!captionsHud) return;
    const hasText = Boolean((captionUser && captionUser.textContent) || (captionBot && captionBot.textContent));
    captionsHud.classList.toggle("hidden", !currentUser || !captionsEnabled || !hasText);
  }

  function showCaptions(userTxt, botTxt) {
    if (captionUser) {
      captionUser.textContent = userTxt ? `Tú: ${userTxt}` : "";
      captionUser.classList.toggle("hidden", !userTxt);
    }
    if (captionBot) {
      captionBot.textContent = botTxt || "";
    }
    syncCaptionsUi();
  }

  function spawnConfettiBurst(count = 26) {
    const palette = ["#00e5ff", "#28ffd6", "#8cff66", "#ffd166", "#ff66b2"];
    for (let i = 0; i < count; i++) {
      if (confettiParticles.length >= 64) confettiParticles.shift();
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
      const speed = 110 + Math.random() * 190;
      confettiParticles.push({
        x: (Math.random() - 0.5) * 40,
        y: -25 + (Math.random() - 0.5) * 20,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 95,
        size: 3.5 + Math.random() * 4.5,
        rot: Math.random() * Math.PI * 2,
        vrot: (Math.random() - 0.5) * 10,
        color: palette[i % palette.length],
        life: 0,
        maxLife: 1.35 + Math.random() * 0.75,
      });
    }
  }

  function triggerMotion(kind, durationMs = 0) {
    const now = performance.now();
    const defaults = { nod: 650, shake: 620, idea: 780, celebrate: 2200 };
    const dur = durationMs || defaults[kind] || 650;
    activeMotion = { kind, startedAt: now, durationMs: dur };
    if (kind === "celebrate") {
      spawnConfettiBurst(28);
    }
  }

  function markUserInteraction(fromWakeOrInput = true) {
    const now = performance.now();
    if (fromWakeOrInput && wasSleepy) {
      wasSleepy = false;
      triggerMotion("idea", 820);
      setEmotionHint("surprised", 900);
    }
    lastInteractionAt = now;
  }

  function setEmotionHint(emotion, durationMs = 7500) {
    const allowed = new Set([
      "happy", "laugh", "love", "starry", "cool", "neutral", "curious", "skeptical",
      "surprised", "shock", "shy", "complicit", "confident", "oops", "dizzy", "sleepy",
      "angry", "sad", "thinking", "listening",
    ]);
    currentEmotion = allowed.has(emotion) ? emotion : "neutral";
    emotionUntil = performance.now() + durationMs;
    lastInteractionAt = performance.now();
    if (currentEmotion === "happy" || currentEmotion === "confident" || currentEmotion === "cool") {
      triggerMotion("nod");
    } else if (currentEmotion === "laugh" || currentEmotion === "starry" || currentEmotion === "love") {
      triggerMotion("nod", 720);
    } else if (currentEmotion === "oops" || currentEmotion === "angry" || currentEmotion === "dizzy") {
      triggerMotion("shake");
    }
  }

  function triggerIdleToy(kind) {
    idleToy = {
      kind: kind === "ball" ? "ball" : "fly",
      startedAt: performance.now(),
      durationMs: kind === "ball" ? 4600 : 4800,
    };
    nextDistractionAt = performance.now() + 24000 + Math.random() * 14000;
  }

  function getSavedToken() {
    try {
      return localStorage.getItem(TOKEN_STORAGE_KEY) || sessionStorage.getItem(TOKEN_STORAGE_KEY) || "";
    } catch (_) {
      return "";
    }
  }

  function saveSessionToken(token, persistent = true) {
    if (!token) return;
    try {
      if (persistent) {
        localStorage.setItem(TOKEN_STORAGE_KEY, token);
        sessionStorage.removeItem(TOKEN_STORAGE_KEY);
      } else {
        sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch (_) {}
  }

  function clearSavedToken() {
    try {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch (_) {}
  }

  // Wake word manos libres ("Chuzy" / "Hola Chuzy")
  const BrowserSpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  const WAKE_WORD_RE = /\b(?:hola\s+|oye\s+|hey\s+)?(?:chuzy|chuzi|chusi|chusy|chussy|chuzzy|chuci|chuchi|chucky|chuki|choosy|choosey|chewy|juicy|sushi|suzy|susy|susi|chuy|chui|chus|tusi|tuzi|yusi|jusi)\b/i;
  let wakeEnabled = localStorage.getItem("chuzy_wake_enabled") !== "false";
  let wakeRec = null;
  let wakeRestartTimer = null;
  let wakeNeedsPermission = false;
  let wakeActive = false;
  let wakeUseVadFallback = !BrowserSpeechRec;
  let wakeErrorStreak = 0;
  let wakeCooldownUntil = 0;

  // Respaldo VAD -> /ws wake_audio para navegadores sin Web Speech API
  let wakeVadActive = false;
  let wakeVadScript = null;
  let wakeVadSource = null;
  let wakeVadGain = null;
  let wakeVadChunks = [];
  let wakeVadPreRoll = [];
  let wakeVadSpeaking = false;
  let wakeVadLastSpeechAt = 0;
  let wakeVadStartedAt = 0;
  let wakeVadNoiseFloor = 0.008;
  let wakeVadPeak = 0;

  const CYAN = "#00E5FF";
  const BG = "#000000";
  let userFaceColor = (() => {
    try {
      const saved = localStorage.getItem(COLOR_STORAGE_KEY);
      if (saved && /^#[0-9a-fA-F]{6}$/.test(saved.trim())) {
        return saved.trim().toLowerCase();
      }
    } catch (_) {}
    return DEFAULT_FACE_COLOR;
  })();
  let userFaceRgb = "0, 229, 255";
  let colorSaveTimer = null;

  function normalizeHexColor(value) {
    if (typeof value !== "string") return DEFAULT_FACE_COLOR;
    const clean = value.trim().toLowerCase();
    return /^#[0-9a-f]{6}$/.test(clean) ? clean : DEFAULT_FACE_COLOR;
  }

  function hexToRgbTuple(hex) {
    const clean = normalizeHexColor(hex).slice(1);
    const r = parseInt(clean.slice(0, 2), 16);
    const g = parseInt(clean.slice(2, 4), 16);
    const b = parseInt(clean.slice(4, 6), 16);
    return `${r}, ${g}, ${b}`;
  }

  function shiftColorBrightness(hex, amount) {
    const clean = normalizeHexColor(hex).slice(1);
    const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
    const r = clamp(parseInt(clean.slice(0, 2), 16) + amount);
    const g = clamp(parseInt(clean.slice(2, 4), 16) + amount);
    const b = clamp(parseInt(clean.slice(4, 6), 16) + amount);
    return `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
  }

  function applyThemeColor(hex, syncProfileInput = true) {
    const normalized = normalizeHexColor(hex);
    userFaceColor = normalized;
    userFaceRgb = hexToRgbTuple(normalized);
    document.documentElement.style.setProperty("--chuzy-accent", normalized);
    document.documentElement.style.setProperty("--chuzy-accent-rgb", userFaceRgb);
    try {
      localStorage.setItem(COLOR_STORAGE_KEY, normalized);
    } catch (_) {}

    if (colorCustomInput) colorCustomInput.value = normalized;
    if (colorHexLabel) colorHexLabel.textContent = normalized.toUpperCase();
    if (menuColorHex) menuColorHex.textContent = normalized.toUpperCase();
    if (colorSwatchesWrap) {
      colorSwatchesWrap.querySelectorAll(".color-swatch").forEach((btn) => {
        const swatchColor = normalizeHexColor(btn.dataset.color || "");
        btn.classList.toggle("active", swatchColor === normalized);
      });
    }
    if (syncProfileInput) {
      if (profileColorInput) profileColorInput.value = normalized;
      if (profileColorHex) profileColorHex.textContent = normalized.toUpperCase();
    }
  }

  function positionPopoverUnderBar(el) {
    if (!el || !userBar) return;
    const rect = userBar.getBoundingClientRect();
    const topPx = Math.max(54, Math.round((rect.height > 0 ? rect.bottom : 54) + 8));
    el.style.top = `${topPx}px`;
  }

  function positionColorPopover() {
    positionPopoverUnderBar(colorPopover);
  }

  function openMainMenu() {
    if (!mainMenuPanel || !currentUser) return;
    closeColorPopover();
    closeWardrobePopover();
    positionPopoverUnderBar(mainMenuPanel);
    mainMenuPanel.classList.remove("hidden");
    if (menuToggleBtn) menuToggleBtn.setAttribute("aria-expanded", "true");
  }

  function closeMainMenu() {
    if (mainMenuPanel) {
      mainMenuPanel.classList.add("hidden");
    }
    if (menuToggleBtn) menuToggleBtn.setAttribute("aria-expanded", "false");
  }

  function closeColorPopover() {
    if (colorPopover) {
      colorPopover.classList.add("hidden");
    }
  }

  let userFaceHat = (() => {
    try {
      const saved = (localStorage.getItem(HAT_STORAGE_KEY) || "").trim().toLowerCase();
      if (saved && Object.prototype.hasOwnProperty.call(HAT_META, saved)) {
        return saved;
      }
    } catch (_) {}
    return DEFAULT_FACE_HAT;
  })();

  let userFaceMustache = (() => {
    try {
      const saved = (localStorage.getItem(MUSTACHE_STORAGE_KEY) || "").trim().toLowerCase();
      if (saved && Object.prototype.hasOwnProperty.call(MUSTACHE_META, saved)) {
        return saved;
      }
    } catch (_) {}
    return DEFAULT_FACE_MUSTACHE;
  })();

  let userFaceVisor = (() => {
    try {
      const saved = (localStorage.getItem(VISOR_STORAGE_KEY) || "").trim().toLowerCase();
      if (saved && Object.prototype.hasOwnProperty.call(VISOR_META, saved)) {
        return saved;
      }
    } catch (_) {}
    return DEFAULT_FACE_VISOR;
  })();

  function normalizeFaceHat(value) {
    if (typeof value !== "string") return DEFAULT_FACE_HAT;
    const clean = value.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(HAT_META, clean) ? clean : DEFAULT_FACE_HAT;
  }

  function normalizeFaceMustache(value) {
    if (typeof value !== "string") return DEFAULT_FACE_MUSTACHE;
    const clean = value.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(MUSTACHE_META, clean) ? clean : DEFAULT_FACE_MUSTACHE;
  }

  function normalizeFaceVisor(value) {
    if (typeof value !== "string") return DEFAULT_FACE_VISOR;
    const clean = value.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(VISOR_META, clean) ? clean : DEFAULT_FACE_VISOR;
  }

  function syncWardrobeSummary() {
    const hatMeta = HAT_META[userFaceHat] || HAT_META[DEFAULT_FACE_HAT];
    const mMeta = MUSTACHE_META[userFaceMustache] || MUSTACHE_META[DEFAULT_FACE_MUSTACHE];
    const hasHat = userFaceHat && userFaceHat !== "none";
    const hasMustache = userFaceMustache && userFaceMustache !== "none";
    const hasVisor = userFaceVisor !== "none";
    if (menuWardrobeIco) {
      menuWardrobeIco.textContent = hasHat ? hatMeta.icon : hasMustache ? mMeta.icon : hasVisor ? "💫" : "👔";
    }
    if (menuWardrobeTag) {
      if (hasHat && hasMustache) {
        menuWardrobeTag.textContent = `${hatMeta.label} + ${mMeta.label}`;
      } else if (hasHat) {
        menuWardrobeTag.textContent = hatMeta.label;
      } else if (hasMustache) {
        menuWardrobeTag.textContent = mMeta.label;
      } else if (hasVisor) {
        menuWardrobeTag.textContent = "Línea sólida";
      } else {
        menuWardrobeTag.textContent = "Libre";
      }
    }
  }

  function applyThemeHat(hat, syncProfileInput = true) {
    const normalized = normalizeFaceHat(hat);
    userFaceHat = normalized;
    try {
      localStorage.setItem(HAT_STORAGE_KEY, normalized);
    } catch (_) {}

    if (hatOptionsWrap) {
      hatOptionsWrap.querySelectorAll(".hat-option").forEach((btn) => {
        btn.classList.toggle("active", normalizeFaceHat(btn.dataset.hat || "") === normalized);
      });
    }
    if (hatNoneBtn) {
      hatNoneBtn.classList.toggle("active", normalized === "none");
    }
    if (syncProfileInput && profileHatSelect) {
      profileHatSelect.value = normalized;
    }
    syncWardrobeSummary();
  }

  function applyThemeMustache(mustache, syncProfileInput = true) {
    const normalized = normalizeFaceMustache(mustache);
    userFaceMustache = normalized;
    try {
      localStorage.setItem(MUSTACHE_STORAGE_KEY, normalized);
    } catch (_) {}

    if (mustacheOptionsWrap) {
      mustacheOptionsWrap.querySelectorAll(".hat-option").forEach((btn) => {
        btn.classList.toggle("active", normalizeFaceMustache(btn.dataset.mustache || "") === normalized);
      });
    }
    if (mustacheNoneBtn) {
      mustacheNoneBtn.classList.toggle("active", normalized === "none");
    }
    if (syncProfileInput && profileMustacheSelect) {
      profileMustacheSelect.value = normalized;
    }
    syncWardrobeSummary();
  }

  function applyThemeVisor(visor, syncProfileInput = true) {
    const normalized = normalizeFaceVisor(visor);
    userFaceVisor = normalized;
    const active = normalized !== "none";
    try {
      localStorage.setItem(VISOR_STORAGE_KEY, normalized);
    } catch (_) {}

    if (visorToggleBtn) {
      visorToggleBtn.classList.toggle("active", active);
      visorToggleBtn.setAttribute("aria-pressed", String(active));
      visorToggleBtn.textContent = active ? "Activada" : "Sin línea";
    }
    if (visorStateHint) {
      visorStateHint.textContent = (VISOR_META[normalized] || VISOR_META[DEFAULT_FACE_VISOR]).hint;
    }
    if (syncProfileInput && profileVisorSelect) {
      profileVisorSelect.value = normalized;
    }
    syncWardrobeSummary();
  }

  function setWardrobeTab(tabName) {
    const showMustaches = tabName === "mustaches";
    if (wardrobeTabHats) {
      wardrobeTabHats.classList.toggle("active", !showMustaches);
      wardrobeTabHats.setAttribute("aria-selected", String(!showMustaches));
    }
    if (wardrobeTabMustaches) {
      wardrobeTabMustaches.classList.toggle("active", showMustaches);
      wardrobeTabMustaches.setAttribute("aria-selected", String(showMustaches));
    }
    if (wardrobePanelHats) wardrobePanelHats.classList.toggle("hidden", showMustaches);
    if (wardrobePanelMustaches) wardrobePanelMustaches.classList.toggle("hidden", !showMustaches);
  }

  function positionWardrobePopover() {
    positionPopoverUnderBar(wardrobePopover);
  }

  function closeWardrobePopover() {
    if (wardrobePopover) {
      wardrobePopover.classList.add("hidden");
    }
  }

  async function persistAppearancePreferences(overrides = {}) {
    if (!currentUser) return;
    try {
      const data = await apiJson("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          display_name: currentUser.display_name || currentUser.username,
          tts_voice: currentUser.tts_voice || "Orus",
          custom_notes: currentUser.custom_notes || "",
          face_color: overrides.face_color || userFaceColor,
          face_hat: overrides.face_hat || userFaceHat,
          face_mustache: overrides.face_mustache || userFaceMustache,
          face_visor: overrides.face_visor || userFaceVisor,
        }),
      });
      currentUser = data.user;
      if (data.session_token) {
        const stayInSessionOnly = (() => {
          try {
            return Boolean(sessionStorage.getItem(TOKEN_STORAGE_KEY)) && !localStorage.getItem(TOKEN_STORAGE_KEY);
          } catch (_) {
            return false;
          }
        })();
        saveSessionToken(data.session_token, !stayInSessionOnly);
      }
    } catch (_) {}
  }

  async function persistUserMustache(mustache) {
    const normalized = normalizeFaceMustache(mustache);
    applyThemeMustache(normalized, true);
    await persistAppearancePreferences({ face_mustache: normalized });
  }

  async function persistUserHat(hat) {
    const normalized = normalizeFaceHat(hat);
    applyThemeHat(normalized, true);
    await persistAppearancePreferences({ face_hat: normalized });
  }

  async function persistUserVisor(visor) {
    const normalized = normalizeFaceVisor(visor);
    applyThemeVisor(normalized, true);
    await persistAppearancePreferences({ face_visor: normalized });
  }

  function pickRandomItem(items, exclude) {
    const pool = items.length > 1 && exclude !== undefined
      ? items.filter((item) => item !== exclude)
      : items;
    return pool[Math.floor(Math.random() * pool.length)];
  }

  async function randomizeChuzyStyle() {
    if (!currentUser) return;
    const nextColor = pickRandomItem(RANDOM_FACE_COLORS, userFaceColor);
    const hatPool = Object.keys(HAT_META).filter((k) => k !== "none");
    const nextHat = pickRandomItem(hatPool, userFaceHat);
    const nextMustache = pickRandomItem(Object.keys(MUSTACHE_META), userFaceMustache);
    const nextVisor = Math.random() < 0.72 ? "solid" : "none";
    const exprPool = RANDOM_EXPRESSIONS.filter((e) => e.id !== currentEmotion);
    const nextExpr = pickRandomItem(exprPool.length ? exprPool : RANDOM_EXPRESSIONS);

    applyThemeColor(nextColor, true);
    applyThemeHat(nextHat, true);
    applyThemeMustache(nextMustache, true);
    applyThemeVisor(nextVisor, true);

    idleToy = null;
    setEmotionHint(nextExpr.id, 6500);
    triggerMotion("nod", 550);
    spawnRipple(1.1);
    if (menuRandomTag) menuRandomTag.textContent = nextExpr.tag;

    await persistAppearancePreferences({
      face_color: nextColor,
      face_hat: nextHat,
      face_mustache: nextMustache,
      face_visor: nextVisor,
    });
  }

  async function persistUserColor(hex, immediate = false) {
    const normalized = normalizeHexColor(hex);
    applyThemeColor(normalized, true);
    if (!currentUser) return;

    const flushSave = async () => {
      await persistAppearancePreferences({ face_color: normalized });
    };

    if (colorSaveTimer) {
      clearTimeout(colorSaveTimer);
      colorSaveTimer = null;
    }
    if (immediate) {
      await flushSave();
    } else {
      colorSaveTimer = setTimeout(flushSave, 240);
    }
  }

  const remote = {
    state: "idle", // idle | listening | thinking | speaking
    level: 0,
    statusText: "Pulsa Espacio o toca para hablar",
    audioMode: "local", // local | browser
  };

  // Parámetros animados suavizados por interpolación
  const anim = {
    eyeScaleX: 1,
    eyeScaleY: 1,
    eyeArch: 0,       // 0 = normal redondeado, 1 = sonrisa alegre
    gazeX: 0,
    gazeY: 0,
    blinkL: 0,        // 0 = abierto, 1 = cerrado
    blinkR: 0,
    mouthOpen: 0,     // 0 = cerrada, 1 = abierta
    mouthSmile: 0.28, // curvatura de sonrisa
    glow: 1,
    listenPulse: 0,
    thinkPulse: 0,
    speakPulse: 0,
    cheekGlow: 0,
    tilt: 0,
    lidTop: 0,
    lidAsym: 0,
    lidSlant: 0,
    crescentL: 0,
    crescentR: 0,
    eyeAsym: 0,
    motionX: 0,
    motionY: 0,
    sleepy: 0,
  };

  let idleToy = null; // { kind: "fly" | "ball", startedAt, durationMs }
  let nextDistractionAt = performance.now() + 22000;
  let toyEyeNormX = 0;
  let toyEyeNormY = 0;

  // Partículas ambientales cian (pre-asignadas para 60 FPS sin basura en memoria)
  const particles = Array.from({ length: 28 }, (_, i) => ({
    angle: (i / 28) * Math.PI * 2,
    radiusFactor: 0.95 + Math.random() * 0.65,
    speed: 0.14 + Math.random() * 0.24,
    size: 2.0 + Math.random() * 2.8,
    alpha: 0.35 + Math.random() * 0.50,
    phase: Math.random() * Math.PI * 2,
  }));

  // Ondas expansivas al cambiar de estado o al detectar voz
  const ripples = [];

  // Temporizadores orgánicos (parpadeo aleatorio, guiño ocasional y micro-miradas)
  let nextBlinkAt = performance.now() + 2400;
  let blinkPhase = 0;
  let blinkMode = "both"; // both | wink_right
  let doubleBlinkQueued = false;
  let nextGazeAt = performance.now() + 1800;
  let idleTargetGazeX = 0;
  let idleTargetGazeY = 0;
  let nextRippleAt = 0;
  let lastTime = performance.now();

  let ws = null;
  let reconnectTimer = null;

  // Audio web (para despliegue en la nube / Render)
  const TARGET_SAMPLE_RATE = 16000;
  const SILENCE_THRESHOLD = 0.014;
  const SILENCE_DURATION_MS = 1000;
  const NO_SPEECH_TIMEOUT_MS = 5500;
  const FOLLOWUP_NO_SPEECH_TIMEOUT_MS = 8500;
  const MAX_RECORD_MS = 14000;

  let audioCtx = null;
  let micStream = null;
  let isRecording = false;
  let isPlayingAudio = false;
  let isDecodingAudio = false;
  let playbackGeneration = 0;
  let lastPlayedTurnId = null;
  let activeSource = null;
  let activeAnalyser = null;
  let activeScriptNode = null;
  let activeMuteGain = null;
  let activeMicSource = null;
  let recordTimeoutId = null;
  let followupMicTimerId = null;
  let currentRecordFollowup = false;
  let levelRafId = null;
  let recordedChunks = [];
  let preRollChunks = [];
  let speechStarted = false;
  let lastSpeechAt = 0;

  let safeTopBound = 16;
  let safeBottomBound = window.innerHeight - 80;
  let lastSafeMeasureAt = 0;
  let smoothBaseScale = 0;
  let smoothCenterY = 0;

  function measureSafeBounds(force = false) {
    const now = performance.now();
    if (!force && now - lastSafeMeasureAt < 120) return;
    lastSafeMeasureAt = now;
    const vh = (window.visualViewport && window.visualViewport.height) || window.innerHeight;
    let topEdge = 14;
    if (userBar && !userBar.classList.contains("hidden")) {
      const r = userBar.getBoundingClientRect();
      if (r.height > 0) topEdge = Math.max(topEdge, r.bottom + 10);
    }
    if (fullscreenBtn) {
      const fr = fullscreenBtn.getBoundingClientRect();
      if (fr.height > 0 && topEdge < 20) topEdge = Math.max(topEdge, fr.bottom + 8);
    }
    let bottomEdge = vh - 16;
    if (bottomDock) {
      const br = bottomDock.getBoundingClientRect();
      if (br.height > 0 && br.top > topEdge + 80) {
        bottomEdge = Math.min(bottomEdge, br.top - 10);
      }
    }
    safeTopBound = topEdge;
    safeBottomBound = Math.max(topEdge + 120, bottomEdge);
  }

  function resizeCanvas() {
    const dpr = Math.min(2.5, window.devicePixelRatio || 1);
    const vw = (window.visualViewport && window.visualViewport.width) || window.innerWidth;
    const vh = (window.visualViewport && window.visualViewport.height) || window.innerHeight;
    canvas.width = Math.floor(vw * dpr);
    canvas.height = Math.floor(vh * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    smoothBaseScale = 0;
    measureSafeBounds(true);
  }

  window.addEventListener("resize", resizeCanvas);
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", resizeCanvas);
  }
  resizeCanvas();

  function spawnRipple(strength = 1) {
    if (ripples.length > 6) ripples.shift();
    ripples.push({ progress: 0, strength });
  }

  function ensureAudioContext() {
    if (!audioCtx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AudioCtx();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function unlockAudioContext() {
    const ctxAudio = ensureAudioContext();
    try {
      const buf = ctxAudio.createBuffer(1, 1, 22050);
      const src = ctxAudio.createBufferSource();
      src.buffer = buf;
      src.connect(ctxAudio.destination);
      src.start(0);
    } catch (_) {}
    return ctxAudio;
  }

  function downsampleToInt16(float32Buffer, inputRate, targetRate = TARGET_SAMPLE_RATE) {
    if (inputRate === targetRate) {
      const out = new Int16Array(float32Buffer.length);
      for (let i = 0; i < float32Buffer.length; i++) {
        const s = Math.max(-1, Math.min(1, float32Buffer[i]));
        out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      return out;
    }
    const ratio = inputRate / targetRate;
    const newLength = Math.max(1, Math.round(float32Buffer.length / ratio));
    const result = new Int16Array(newLength);
    let offsetResult = 0;
    let offsetBuffer = 0;
    while (offsetResult < result.length) {
      const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
      let accum = 0;
      let count = 0;
      for (let i = offsetBuffer; i < nextOffsetBuffer && i < float32Buffer.length; i++) {
        accum += float32Buffer[i];
        count++;
      }
      const sample = count > 0 ? Math.max(-1, Math.min(1, accum / count)) : 0;
      result[offsetResult] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
      offsetResult++;
      offsetBuffer = nextOffsetBuffer;
    }
    return result;
  }

  function int16ArrayToBase64(chunks) {
    let totalLen = 0;
    for (const c of chunks) totalLen += c.length;
    const merged = new Int16Array(totalLen);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    const bytes = new Uint8Array(merged.buffer);
    let binary = "";
    const step = 0x8000;
    for (let i = 0; i < bytes.length; i += step) {
      binary += String.fromCharCode(...bytes.subarray(i, i + step));
    }
    return btoa(binary);
  }

  function base64ToArrayBuffer(b64) {
    const binary = atob(b64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    return bytes.buffer;
  }

  function clearFollowupMicTimer() {
    if (followupMicTimerId !== null) {
      clearTimeout(followupMicTimerId);
      followupMicTimerId = null;
    }
  }

  function cleanupRecorderNodes() {
    clearTimeout(recordTimeoutId);
    recordTimeoutId = null;
    if (activeScriptNode) {
      activeScriptNode.onaudioprocess = null;
      try { activeScriptNode.disconnect(); } catch (_) {}
      activeScriptNode = null;
    }
    if (activeMuteGain) {
      try { activeMuteGain.disconnect(); } catch (_) {}
      activeMuteGain = null;
    }
    if (activeMicSource) {
      try { activeMicSource.disconnect(); } catch (_) {}
      activeMicSource = null;
    }
  }

  function stopBrowserRecording(cancelOnly = false) {
    if (!isRecording) return;
    isRecording = false;
    cleanupRecorderNodes();

    if (cancelOnly || !speechStarted || recordedChunks.length === 0) {
      recordedChunks = [];
      preRollChunks = [];
      remote.state = "idle";
      remote.level = 0;
      remote.statusText = (cancelOnly || currentRecordFollowup)
        ? "Di 'Hola Chuzy' o pulsa Espacio para hablar"
        : "No te escuché bien. Pulsa Espacio para intentar de nuevo";
      currentRecordFollowup = false;
      updateHud();
      return;
    }
    currentRecordFollowup = false;

    const pcmB64 = int16ArrayToBase64(recordedChunks);
    recordedChunks = [];
    preRollChunks = [];

    if (!ws || ws.readyState !== WebSocket.OPEN) {
      remote.state = "idle";
      remote.level = 0;
      remote.statusText = "Reconectando... espera un segundo y vuelve a hablar";
      updateHud();
      connectWebSocket();
      return;
    }

    remote.state = "thinking";
    remote.level = 0;
    remote.statusText = "Transcribiendo...";
    updateHud();

    let tzName = "";
    try {
      tzName = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    } catch (_) {}
    const cachedGeo = getCachedGeo();
    ws.send(JSON.stringify({
      action: "browser_audio",
      pcm_b64: pcmB64,
      sample_rate: TARGET_SAMPLE_RATE,
      timezone: tzName,
      utc_offset_minutes: new Date().getTimezoneOffset(),
      location_lat: cachedGeo ? cachedGeo.lat : undefined,
      location_lon: cachedGeo ? cachedGeo.lon : undefined,
    }));
  }

  function playWakeChime() {
    try {
      const ctxAudio = unlockAudioContext();
      const now = ctxAudio.currentTime;
      const notes = [659.25, 987.77]; // E5 -> B5 suave
      notes.forEach((freq, idx) => {
        const osc = ctxAudio.createOscillator();
        const gain = ctxAudio.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + idx * 0.08);
        gain.gain.setValueAtTime(0.0001, now + idx * 0.08);
        gain.gain.exponentialRampToValueAtTime(0.075, now + idx * 0.08 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.08 + 0.14);
        osc.connect(gain);
        gain.connect(ctxAudio.destination);
        osc.start(now + idx * 0.08);
        osc.stop(now + idx * 0.08 + 0.15);
      });
    } catch (_) {}
  }

  function updateWakeUi() {
    if (!wakeToggleBtn) return;
    if (wakeNeedsPermission && wakeEnabled) {
      wakeToggleBtn.textContent = "🎙 Toca para activar \"Chuzy\"";
      wakeToggleBtn.classList.remove("active");
      wakeToggleBtn.classList.remove("off");
      return;
    }
    if (!wakeEnabled) {
      wakeToggleBtn.textContent = "🎙 \"Chuzy\" OFF";
      wakeToggleBtn.classList.remove("active");
      wakeToggleBtn.classList.add("off");
      return;
    }
    wakeToggleBtn.textContent = wakeActive ? "🎙 \"Chuzy\" activo" : "🎙 \"Chuzy\" ON";
    wakeToggleBtn.classList.add("active");
    wakeToggleBtn.classList.remove("off");
  }

  function shouldRunBrowserWakeWord() {
    return (
      Boolean(currentUser) &&
      wakeEnabled &&
      !wakeNeedsPermission &&
      remote.audioMode === "browser" &&
      remote.state === "idle" &&
      !isRecording &&
      !isPlayingAudio &&
      !isDecodingAudio &&
      authOverlay.classList.contains("hidden") &&
      profileOverlay.classList.contains("hidden") &&
      (!hoyOverlay || hoyOverlay.classList.contains("hidden")) &&
      (!gesturesOverlay || gesturesOverlay.classList.contains("hidden"))
    );
  }

  function stopWakeVadListener() {
    wakeVadActive = false;
    wakeVadSpeaking = false;
    wakeVadChunks = [];
    wakeVadPreRoll = [];
    if (wakeVadScript) {
      wakeVadScript.onaudioprocess = null;
      try { wakeVadScript.disconnect(); } catch (_) {}
      wakeVadScript = null;
    }
    if (wakeVadGain) {
      try { wakeVadGain.disconnect(); } catch (_) {}
      wakeVadGain = null;
    }
    if (wakeVadSource) {
      try { wakeVadSource.disconnect(); } catch (_) {}
      wakeVadSource = null;
    }
  }

  function stopWakeWordListener() {
    clearTimeout(wakeRestartTimer);
    wakeRestartTimer = null;
    wakeActive = false;
    stopWakeVadListener();
    if (wakeRec) {
      const rec = wakeRec;
      wakeRec = null;
      rec.onstart = null;
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try { rec.abort(); } catch (_) {
        try { rec.stop(); } catch (_) {}
      }
    }
  }

  function scheduleWakeWordRestart(delayMs = 450) {
    clearTimeout(wakeRestartTimer);
    wakeRestartTimer = setTimeout(() => {
      wakeRestartTimer = null;
      if (shouldRunBrowserWakeWord()) {
        startWakeWordListener();
      }
    }, delayMs);
  }

  function normalizeForWake(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function editDistance(a, b) {
    const dp = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
    for (let i = 0; i <= a.length; i++) dp[i][0] = i;
    for (let j = 0; j <= b.length; j++) dp[0][j] = j;
    for (let i = 1; i <= a.length; i++) {
      for (let j = 1; j <= b.length; j++) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost);
      }
    }
    return dp[a.length][b.length];
  }

  function matchesWakeWord(rawText) {
    const text = normalizeForWake(rawText);
    if (WAKE_WORD_RE.test(text)) return true;
    const words = text.match(/[a-z]+/g) || [];
    for (const w of words) {
      if (w.length >= 4 && (
        editDistance(w, "chuzy") <= 1 ||
        editDistance(w, "chusi") <= 1 ||
        editDistance(w, "choosy") <= 1
      )) {
        return true;
      }
      if (w.length >= 4 && w.startsWith("ch") && editDistance(w, "chuzy") <= 2) {
        return true;
      }
    }
    return false;
  }

  function triggerWakeActivation() {
    wakeCooldownUntil = performance.now() + 2000;
    pendingGreetingAudio = null;
    stopWakeWordListener();
    unlockAudioContext();
    playWakeChime();
    setTimeout(() => {
      if (currentUser && !isRecording && !isPlayingAudio && remote.state === "idle") {
        startBrowserRecording();
      }
    }, 160);
  }

  async function startWakeVadFallback() {
    if (wakeVadActive || !shouldRunBrowserWakeWord()) return;
    try {
      const ctxAudio = ensureAudioContext();
      if (ctxAudio.state === "suspended") {
        try { await ctxAudio.resume(); } catch (_) {}
      }
      if (ctxAudio.state !== "running") {
        wakeNeedsPermission = true;
        updateWakeUi();
        return;
      }
      if (!micStream || micStream.getTracks().every((t) => t.readyState !== "live")) {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
        micStream = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false },
        });
      }
      if (!shouldRunBrowserWakeWord()) return;

      wakeVadActive = true;
      wakeActive = true;
      wakeVadChunks = [];
      wakeVadPreRoll = [];
      wakeVadSpeaking = false;
      wakeVadNoiseFloor = 0.008;
      wakeVadPeak = 0;
      updateWakeUi();

      wakeVadSource = ctxAudio.createMediaStreamSource(micStream);
      wakeVadScript = ctxAudio.createScriptProcessor(2048, 1, 1);
      const maxPreRoll = Math.max(2, Math.ceil((0.35 * ctxAudio.sampleRate) / 2048));

      wakeVadScript.onaudioprocess = (event) => {
        if (!wakeVadActive || !shouldRunBrowserWakeWord()) return;
        const input = event.inputBuffer.getChannelData(0);
        let sumSq = 0;
        for (let i = 0; i < input.length; i++) sumSq += input[i] * input[i];
        const rms = Math.sqrt(sumSq / input.length);
        const int16Chunk = downsampleToInt16(input, ctxAudio.sampleRate, TARGET_SAMPLE_RATE);
        const now = performance.now();

        if (!wakeVadSpeaking) {
          wakeVadPreRoll.push(int16Chunk);
          if (wakeVadPreRoll.length > maxPreRoll) wakeVadPreRoll.shift();
          wakeVadNoiseFloor = wakeVadNoiseFloor * 0.94 + Math.min(rms, wakeVadNoiseFloor * 1.5) * 0.06;
          const onset = Math.max(0.011, Math.min(0.055, wakeVadNoiseFloor * 2.2));
          if (rms >= onset && now >= wakeCooldownUntil) {
            wakeVadSpeaking = true;
            wakeVadPeak = rms;
            wakeVadStartedAt = now;
            wakeVadLastSpeechAt = now;
            wakeVadChunks = [...wakeVadPreRoll];
            wakeVadPreRoll = [];
          }
        } else {
          wakeVadChunks.push(int16Chunk);
          if (rms > wakeVadPeak) wakeVadPeak = rms;
          const endThresh = Math.max(0.015, Math.min(0.07, Math.max(wakeVadNoiseFloor * 2.1, wakeVadPeak * 0.22)));
          if (rms >= endThresh) {
            wakeVadLastSpeechAt = now;
          }
          if (now - wakeVadLastSpeechAt >= 550 || now - wakeVadStartedAt >= 2100) {
            const chunksToSend = wakeVadChunks;
            wakeVadSpeaking = false;
            wakeVadChunks = [];
            if (chunksToSend.length > 0 && ws && ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({
                action: "wake_audio",
                pcm_b64: int16ArrayToBase64(chunksToSend),
                sample_rate: TARGET_SAMPLE_RATE,
              }));
            }
          }
        }
      };

      wakeVadGain = ctxAudio.createGain();
      wakeVadGain.gain.value = 0;
      wakeVadSource.connect(wakeVadScript);
      wakeVadScript.connect(wakeVadGain);
      wakeVadGain.connect(ctxAudio.destination);
    } catch (_) {
      wakeNeedsPermission = true;
      stopWakeWordListener();
      updateWakeUi();
    }
  }

  function startWakeWordListener() {
    if (wakeRec || wakeVadActive || !shouldRunBrowserWakeWord()) return;
    if (performance.now() < wakeCooldownUntil) {
      scheduleWakeWordRestart(450);
      return;
    }
    if (wakeUseVadFallback || !BrowserSpeechRec) {
      startWakeVadFallback();
      return;
    }
    try {
      const rec = new BrowserSpeechRec();
      rec.lang = "es-MX";
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 3;
      wakeRec = rec;

      rec.onstart = () => {
        if (wakeRec === rec) {
          wakeActive = true;
          wakeErrorStreak = 0;
          updateWakeUi();
        }
      };

      rec.onresult = (event) => {
        if (!shouldRunBrowserWakeWord()) return;
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const res = event.results[i];
          for (let j = 0; j < res.length; j++) {
            const transcript = res[j].transcript;
            if (matchesWakeWord(transcript)) {
              triggerWakeActivation();
              return;
            }
          }
          if (res.isFinal && res[0] && res[0].transcript) {
            const heard = res[0].transcript.trim();
            if (heard) {
              remote.statusText = `Oído: "${heard.slice(0, 32)}" — di "Chuzy"`;
              updateHud();
            }
          }
        }
      };

      rec.onerror = (event) => {
        const err = event && event.error;
        if (err === "not-allowed") {
          wakeNeedsPermission = true;
          stopWakeWordListener();
          updateWakeUi();
        } else if (err === "service-not-allowed" || err === "network" || err === "audio-capture") {
          wakeErrorStreak++;
          if (err === "service-not-allowed" || err === "network" || wakeErrorStreak >= 2) {
            wakeUseVadFallback = true;
          }
          stopWakeWordListener();
          scheduleWakeWordRestart(250);
        }
      };

      rec.onend = () => {
        if (wakeRec === rec) {
          wakeRec = null;
          wakeActive = false;
          updateWakeUi();
        }
        if (shouldRunBrowserWakeWord()) {
          scheduleWakeWordRestart(450);
        }
      };

      rec.start();
    } catch (_) {
      wakeRec = null;
      wakeActive = false;
      scheduleWakeWordRestart(1000);
    }
  }

  function syncWakeWordState() {
    updateWakeUi();
    if (remote.audioMode !== "browser") {
      stopWakeWordListener();
      return;
    }
    if (shouldRunBrowserWakeWord()) {
      startWakeWordListener();
    } else {
      stopWakeWordListener();
    }
  }

  async function startBrowserRecording(options = {}) {
    clearFollowupMicTimer();
    if (isRecording || isPlayingAudio) return;
    const isFollowup = Boolean(options && options.isFollowup);
    const noSpeechTimeoutMs = Number(
      (options && options.noSpeechTimeoutMs) ||
        (isFollowup ? FOLLOWUP_NO_SPEECH_TIMEOUT_MS : NO_SPEECH_TIMEOUT_MS)
    );
    currentRecordFollowup = isFollowup;
    stopWakeWordListener();
    wakeNeedsPermission = false;
    try {
      const ctxAudio = ensureAudioContext();
      if (!micStream || micStream.getTracks().every((t) => t.readyState !== "live")) {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          throw new Error("El navegador no permite acceso al micrófono (requiere HTTPS).");
        }
        micStream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: false,
          },
        });
      }

      isRecording = true;
      recordedChunks = [];
      preRollChunks = [];
      speechStarted = false;
      const startedAt = performance.now();
      lastSpeechAt = startedAt;
      let noiseFloor = SILENCE_THRESHOLD * 0.6;
      let speechPeak = 0;
      let chunkCount = 0;

      remote.state = "listening";
      remote.level = 0;
      remote.statusText =
        (options && options.statusText) ||
        (isFollowup
          ? "Te escucho... responde a la pregunta"
          : "Escuchando... habla y haz una pausa al terminar");
      updateHud();
      spawnRipple(1.2);

      activeMicSource = ctxAudio.createMediaStreamSource(micStream);
      activeScriptNode = ctxAudio.createScriptProcessor(2048, 1, 1);

      const maxPreRoll = Math.max(2, Math.ceil((0.4 * ctxAudio.sampleRate) / 2048));
      activeScriptNode.onaudioprocess = (event) => {
        if (!isRecording) return;
        const input = event.inputBuffer.getChannelData(0);
        let sumSq = 0;
        for (let i = 0; i < input.length; i++) {
          sumSq += input[i] * input[i];
        }
        const rms = Math.sqrt(sumSq / input.length);
        remote.level = Math.min(1.0, rms * 8.0);
        chunkCount++;

        const int16Chunk = downsampleToInt16(input, ctxAudio.sampleRate, TARGET_SAMPLE_RATE);
        const now = performance.now();

        if (!speechStarted) {
          preRollChunks.push(int16Chunk);
          if (preRollChunks.length > maxPreRoll) preRollChunks.shift();

          if (chunkCount <= 4) {
            noiseFloor = noiseFloor * 0.7 + rms * 0.3;
          } else {
            noiseFloor = noiseFloor * 0.94 + Math.min(rms, noiseFloor * 1.5) * 0.06;
          }
          const onsetThreshold = Math.max(SILENCE_THRESHOLD, Math.min(0.06, noiseFloor * 2.2));

          if (rms >= onsetThreshold && chunkCount >= 2) {
            speechStarted = true;
            speechPeak = rms;
            lastSpeechAt = now;
            recordedChunks.push(...preRollChunks);
            preRollChunks = [];
          } else if (now - startedAt >= noSpeechTimeoutMs) {
            stopBrowserRecording(false);
          }
        } else {
          recordedChunks.push(int16Chunk);
          if (rms > speechPeak) {
            speechPeak = rms;
          }
          const endThreshold = Math.max(
            SILENCE_THRESHOLD,
            Math.min(0.07, Math.max(noiseFloor * 2.1, speechPeak * 0.22))
          );

          if (rms >= endThreshold) {
            lastSpeechAt = now;
          } else if (now - lastSpeechAt >= SILENCE_DURATION_MS) {
            stopBrowserRecording(false);
          }
        }
      };

      activeMuteGain = ctxAudio.createGain();
      activeMuteGain.gain.value = 0;
      activeMicSource.connect(activeScriptNode);
      activeScriptNode.connect(activeMuteGain);
      activeMuteGain.connect(ctxAudio.destination);

      recordTimeoutId = setTimeout(() => {
        stopBrowserRecording(false);
      }, MAX_RECORD_MS);
    } catch (err) {
      isRecording = false;
      cleanupRecorderNodes();
      remote.state = "idle";
      remote.level = 0;
      remote.statusText = "Permite el micrófono en tu navegador e intenta de nuevo";
      updateHud();
      console.error("Error de micrófono:", err);
    }
  }

  function stopBrowserPlayback(notifyServer = true, resetIdle = true) {
    clearFollowupMicTimer();
    playbackGeneration++;
    isDecodingAudio = false;
    cancelAnimationFrame(levelRafId);
    levelRafId = null;
    if (activeSource) {
      activeSource.onended = null;
      try { activeSource.stop(); } catch (_) {}
      try { activeSource.disconnect(); } catch (_) {}
      activeSource = null;
    }
    if (activeAnalyser) {
      try { activeAnalyser.disconnect(); } catch (_) {}
      activeAnalyser = null;
    }
    if (isPlayingAudio) {
      wakeCooldownUntil = Math.max(wakeCooldownUntil, performance.now() + 900);
    }
    isPlayingAudio = false;
    remote.level = 0;
    if (resetIdle) {
      remote.state = "idle";
      remote.statusText = "Pulsa Espacio o toca para hablar";
      updateHud();
    }
    if (notifyServer) {
      sendAction("interrupt");
    }
  }

  async function playBrowserAudio(
    audioB64,
    turnId = null,
    isGreeting = false,
    greetingText = "",
    expectFollowup = false
  ) {
    if (turnId && turnId === lastPlayedTurnId) {
      return;
    }
    if (turnId) {
      lastPlayedTurnId = turnId;
    }

    stopBrowserPlayback(false, false);
    isDecodingAudio = true;
    stopWakeWordListener();
    const myGen = playbackGeneration;

    try {
      const ctxAudio = ensureAudioContext();
      if (ctxAudio.state === "suspended") {
        try { await ctxAudio.resume(); } catch (_) {}
      }
      if (isGreeting && ctxAudio.state !== "running") {
        isDecodingAudio = false;
        pendingGreetingAudio = { audioB64, turnId, text: greetingText };
        remote.state = "idle";
        remote.level = 0;
        remote.statusText = `🔊 ¡Hola ${(currentUser && (currentUser.display_name || currentUser.username)) || ""}! Toca o pulsa Espacio para escuchar a Chuzy`;
        updateHud();
        sendAction("speech_ended");
        return;
      }
      const buffer = await ctxAudio.decodeAudioData(base64ToArrayBuffer(audioB64));
      if (myGen !== playbackGeneration) {
        isDecodingAudio = false;
        return;
      }

      const source = ctxAudio.createBufferSource();
      source.buffer = buffer;
      const analyser = ctxAudio.createAnalyser();
      analyser.fftSize = 512;

      source.connect(analyser);
      analyser.connect(ctxAudio.destination);

      isDecodingAudio = false;
      activeSource = source;
      activeAnalyser = analyser;
      isPlayingAudio = true;
      remote.state = "speaking";
      remote.statusText = greetingText && isGreeting ? greetingText : "Hablando...";
      updateHud();

      const timeData = new Float32Array(analyser.fftSize);
      const pumpLevel = () => {
        if (!isPlayingAudio || !activeAnalyser) return;
        activeAnalyser.getFloatTimeDomainData(timeData);
        let sumSq = 0;
        for (let i = 0; i < timeData.length; i++) {
          sumSq += timeData[i] * timeData[i];
        }
        const rms = Math.sqrt(sumSq / timeData.length);
        remote.level = Math.min(1.0, rms * 5.0);
        levelRafId = requestAnimationFrame(pumpLevel);
      };

      source.onended = () => {
        cancelAnimationFrame(levelRafId);
        levelRafId = null;
        isPlayingAudio = false;
        isDecodingAudio = false;
        activeSource = null;
        activeAnalyser = null;
        wakeCooldownUntil = Math.max(wakeCooldownUntil, performance.now() + 900);
        remote.level = 0;
        remote.state = "idle";
        const canAutoFollowup =
          Boolean(expectFollowup) &&
          !isGreeting &&
          Boolean(currentUser) &&
          remote.audioMode === "browser" &&
          authOverlay.classList.contains("hidden") &&
          profileOverlay.classList.contains("hidden") &&
          (!hoyOverlay || hoyOverlay.classList.contains("hidden")) &&
          (!gesturesOverlay || gesturesOverlay.classList.contains("hidden"));

        remote.statusText = canAutoFollowup
          ? "Te escucho... responde a la pregunta"
          : "Di 'Hola Chuzy' o pulsa Espacio para hablar";
        updateHud();
        sendAction("speech_ended");

        if (canAutoFollowup) {
          clearFollowupMicTimer();
          followupMicTimerId = setTimeout(() => {
            followupMicTimerId = null;
            const modalsClosed =
              authOverlay.classList.contains("hidden") &&
              profileOverlay.classList.contains("hidden") &&
              (!hoyOverlay || hoyOverlay.classList.contains("hidden")) &&
              (!gesturesOverlay || gesturesOverlay.classList.contains("hidden"));
            if (
              currentUser &&
              modalsClosed &&
              remote.audioMode === "browser" &&
              !isRecording &&
              !isPlayingAudio &&
              !isDecodingAudio &&
              remote.state === "idle"
            ) {
              startBrowserRecording({ isFollowup: true });
            }
          }, 340);
        }
      };

      source.start(0);
      levelRafId = requestAnimationFrame(pumpLevel);
    } catch (err) {
      isDecodingAudio = false;
      console.error("Error reproduciendo audio:", err);
      stopBrowserPlayback(false, true);
      sendAction("speech_ended");
    }
  }

  function setAuthMode(mode) {
    authMode = mode;
    tabLogin.classList.toggle("active", mode === "login");
    tabRegister.classList.toggle("active", mode === "register");
    registerNameWrap.classList.toggle("hidden", mode !== "register");
    authPassword.autocomplete = mode === "register" ? "new-password" : "current-password";
    authSubmit.textContent = mode === "register" ? "Crear cuenta" : "Entrar";
    authError.classList.add("hidden");
  }

  function showAuthOverlay() {
    currentUser = null;
    greetedUserId = null;
    pendingGreetingAudio = null;
    isDecodingAudio = false;
    stopWakeWordListener();
    userBar.classList.add("hidden");
    userAvatar.classList.add("hidden");
    userDot.classList.remove("hidden");
    profileOverlay.classList.add("hidden");
    if (hoyOverlay) hoyOverlay.classList.add("hidden");
    if (gesturesOverlay) gesturesOverlay.classList.add("hidden");
    authOverlay.classList.remove("hidden");
    applyProductivitySync(null, 0);
    showCaptions("", "");
    try {
      const savedUser = localStorage.getItem(USERNAME_STORAGE_KEY) || "";
      if (savedUser && !authUsername.value) {
        authUsername.value = savedUser;
      }
    } catch (_) {}
    remote.state = "idle";
    remote.level = 0;
    remote.statusText = "Inicia sesión para hablar con Chuzy";
    updateHud();
    if (ws) {
      ws.onclose = null;
      try { ws.close(); } catch (_) {}
      ws = null;
    }
  }

  function applyAuthenticatedUser(user) {
    currentUser = user;
    applyThemeColor(user.face_color || DEFAULT_FACE_COLOR, true);
    applyThemeHat(user.face_hat || DEFAULT_FACE_HAT, true);
    applyThemeMustache(user.face_mustache || DEFAULT_FACE_MUSTACHE, true);
    applyThemeVisor(user.face_visor || DEFAULT_FACE_VISOR, true);
    if (profileLocationInput) {
      profileLocationInput.value = user.location_name || "";
    }
    syncGrantedGeolocationSilently();
    try {
      if (user && user.username && user.auth_provider === "local") {
        localStorage.setItem(USERNAME_STORAGE_KEY, user.username);
      }
    } catch (_) {}
    userNameLabel.textContent = user.display_name || user.username;
    if (menuUsernameLabel) menuUsernameLabel.textContent = `@${user.username}`;
    closeMainMenu();
    closeColorPopover();
    closeWardrobePopover();
    if (user.avatar_url) {
      userAvatar.src = user.avatar_url;
      userAvatar.classList.remove("hidden");
      userDot.classList.add("hidden");
    } else {
      userAvatar.classList.add("hidden");
      userDot.classList.remove("hidden");
    }
    userBar.classList.remove("hidden");
    authOverlay.classList.add("hidden");
    remote.statusText = `Hola ${user.display_name || user.username}, di "Hola Chuzy" o pulsa Espacio`;
    updateHud();
    syncCaptionsUi();
    apiJson("/api/usage").then(applyUsageBadge).catch(() => {});
    connectWebSocket();
    syncWakeWordState();
  }

  function openProfileModal() {
    if (!currentUser) return;
    closeMainMenu();
    closeColorPopover();
    closeWardrobePopover();
    profileUsernameSub.textContent = `@${currentUser.username}`;
    profileDisplayName.value = currentUser.display_name || "";
    profileVoice.value = currentUser.tts_voice || "Orus";
    profileNotes.value = currentUser.custom_notes || "";
    applyThemeColor(currentUser.face_color || userFaceColor, true);
    applyThemeHat(currentUser.face_hat || userFaceHat, true);
    applyThemeMustache(currentUser.face_mustache || userFaceMustache, true);
    applyThemeVisor(currentUser.face_visor || userFaceVisor, true);
    if (profileLocationInput) {
      profileLocationInput.value = currentUser.location_name || "";
    }
    profileMsg.classList.add("hidden");
    profileOverlay.classList.remove("hidden");
    syncWakeWordState();
  }

  async function apiJson(url, options = {}) {
    const savedToken = getSavedToken();
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (savedToken && !headers.Authorization) {
      headers.Authorization = `Bearer ${savedToken}`;
    }
    const resp = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || "Ocurrió un error en la solicitud.");
    }
    return data;
  }

  function showAuthErrorFromUrl() {
    const params = new URLSearchParams(window.location.search);
    const errCode = params.get("auth_error");
    if (!errCode) return;
    const messages = {
      google_not_configured:
        "Falta configurar GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET en el servidor (.env o Render).",
      google_cancelled: "Inicio de sesión con Google cancelado.",
      google_state_invalid: "La sesión de Google expiró. Intenta de nuevo.",
      google_failed: "No se pudo completar el inicio de sesión con Google. Revisa tu Client ID/Secret y URI de redirección.",
    };
    authError.textContent = messages[errCode] || "Error al iniciar sesión con Google.";
    authError.classList.remove("hidden");
    params.delete("auth_error");
    const clean = params.toString();
    window.history.replaceState({}, "", clean ? `${window.location.pathname}?${clean}` : window.location.pathname);
  }

  async function bootstrapAuth() {
    if (authBootstrapPromise) {
      return authBootstrapPromise;
    }
    authBootstrapPromise = (async () => {
      showAuthErrorFromUrl();
      try {
        const data = await apiJson("/api/auth/me");
        if (data.audio_mode) remote.audioMode = data.audio_mode;
        if (data.usage) applyUsageBadge(data.usage);
        applyProductivitySync(data.active_timer || null, data.pending_tasks_count);
        googleOauthEnabled = Boolean(data.google_oauth_enabled);
        if (data.authenticated && data.user) {
          if (data.session_token) {
            const stayInSessionOnly = (() => {
              try {
                return Boolean(sessionStorage.getItem(TOKEN_STORAGE_KEY)) && !localStorage.getItem(TOKEN_STORAGE_KEY);
              } catch (_) {
                return false;
              }
            })();
            saveSessionToken(data.session_token, !stayInSessionOnly);
          }
          applyAuthenticatedUser(data.user);
        } else {
          clearSavedToken();
          showAuthOverlay();
        }
      } catch (_) {
        showAuthOverlay();
      } finally {
        authBootstrapPromise = null;
      }
    })();
    return authBootstrapPromise;
  }

  function onExternalGoogleAuthDone() {
    if (!currentUser) {
      bootstrapAuth();
    }
  }

  try {
    const authBc = new BroadcastChannel("chuzy_auth");
    authBc.onmessage = (ev) => {
      if (ev.data === "ok") onExternalGoogleAuthDone();
    };
  } catch (_) {}

  window.addEventListener("storage", (ev) => {
    if (ev.key === "chuzy_auth_ts" && ev.newValue) {
      onExternalGoogleAuthDone();
    }
  });

  window.addEventListener("message", (ev) => {
    if (ev.origin !== window.location.origin) return;
    if (ev.data && ev.data.type === "chuzy_google_auth_ok") {
      onExternalGoogleAuthDone();
    }
  });

  googleLoginBtn.addEventListener("click", () => {
    authError.classList.add("hidden");
    if (!googleOauthEnabled) {
      authError.textContent =
        "Para activar Google Sign-In agrega GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET en tu .env o en Render.";
      authError.classList.remove("hidden");
      return;
    }
    unlockAudioContext();
    // Redirección directa en la misma ventana: evita bloqueos de popups, COOP y cookies en móviles
    window.location.href = "/api/auth/google/login";
  });

  tabLogin.addEventListener("click", () => setAuthMode("login"));
  tabRegister.addEventListener("click", () => setAuthMode("register"));

  authForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    authError.classList.add("hidden");
    authSubmit.disabled = true;
    try {
      unlockAudioContext();
      const rememberMe = Boolean(authRemember ? authRemember.checked : true);
      const endpoint = authMode === "register" ? "/api/auth/register" : "/api/auth/login";
      const payload = {
        username: authUsername.value.trim(),
        password: authPassword.value,
        remember_me: rememberMe,
      };
      if (authMode === "register") {
        payload.display_name = authDisplayName.value.trim();
      }
      const data = await apiJson(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      authPassword.value = "";
      if (data.session_token) {
        saveSessionToken(data.session_token, rememberMe);
      }
      applyAuthenticatedUser(data.user);
    } catch (err) {
      authError.textContent = err.message;
      authError.classList.remove("hidden");
    } finally {
      authSubmit.disabled = false;
    }
  });

  profileBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    openProfileModal();
  });

  profileCloseBtn.addEventListener("click", () => {
    profileOverlay.classList.add("hidden");
    syncWakeWordState();
  });

  profileOverlay.addEventListener("click", (event) => {
    if (event.target === profileOverlay) {
      profileOverlay.classList.add("hidden");
      syncWakeWordState();
    }
  });

  authOverlay.addEventListener("click", (event) => {
    event.stopPropagation();
  });

  function getCachedGeo() {
    try {
      const raw = localStorage.getItem(GEO_CACHE_KEY);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (obj && Number.isFinite(obj.lat) && Number.isFinite(obj.lon)) {
        return { lat: Number(obj.lat), lon: Number(obj.lon) };
      }
    } catch (_) {}
    return null;
  }

  function saveCachedGeo(lat, lon) {
    try {
      localStorage.setItem(GEO_CACHE_KEY, JSON.stringify({ lat, lon }));
    } catch (_) {}
  }

  function syncGrantedGeolocationSilently() {
    if (!navigator.geolocation || !navigator.permissions || !navigator.permissions.query) return;
    navigator.permissions
      .query({ name: "geolocation" })
      .then((perm) => {
        if (perm.state !== "granted") return;
        navigator.geolocation.getCurrentPosition(
          async (pos) => {
            const lat = Number(pos.coords.latitude.toFixed(5));
            const lon = Number(pos.coords.longitude.toFixed(5));
            saveCachedGeo(lat, lon);
            if (currentUser && !currentUser.location_name) {
              try {
                const res = await apiJson("/api/location", {
                  method: "POST",
                  body: JSON.stringify({ lat, lon }),
                });
                if (res && res.user) {
                  currentUser = res.user;
                  if (profileLocationInput) {
                    profileLocationInput.value = currentUser.location_name || "";
                  }
                  if (res.session_token) {
                    saveSessionToken(res.session_token, true);
                  }
                }
              } catch (_) {}
            }
          },
          () => {},
          { maximumAge: 600000, timeout: 5000 }
        );
      })
      .catch(() => {});
  }

  if (profileDetectLocBtn) {
    profileDetectLocBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        profileMsg.textContent = "Tu navegador no soporta detección GPS. Escribe tu ciudad manualmente.";
        profileMsg.classList.remove("hidden");
        return;
      }
      profileDetectLocBtn.disabled = true;
      profileDetectLocBtn.textContent = "Buscando...";
      profileMsg.classList.add("hidden");
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const lat = Number(pos.coords.latitude.toFixed(5));
          const lon = Number(pos.coords.longitude.toFixed(5));
          saveCachedGeo(lat, lon);
          try {
            const res = await apiJson("/api/location", {
              method: "POST",
              body: JSON.stringify({ lat, lon }),
            });
            currentUser = res.user;
            if (profileLocationInput) {
              profileLocationInput.value = currentUser.location_name || "";
            }
            if (res.session_token) {
              const stayInSessionOnly = (() => {
                try {
                  return Boolean(sessionStorage.getItem(TOKEN_STORAGE_KEY)) && !localStorage.getItem(TOKEN_STORAGE_KEY);
                } catch (_) {
                  return false;
                }
              })();
              saveSessionToken(res.session_token, !stayInSessionOnly);
            }
            profileMsg.textContent = `Ubicación detectada: ${currentUser.location_name || "guardada"}.`;
            profileMsg.classList.remove("hidden");
          } catch (err) {
            profileMsg.textContent = err.message;
            profileMsg.classList.remove("hidden");
          } finally {
            profileDetectLocBtn.disabled = false;
            profileDetectLocBtn.textContent = "📍 Detectar";
          }
        },
        () => {
          profileDetectLocBtn.disabled = false;
          profileDetectLocBtn.textContent = "📍 Detectar";
          profileMsg.textContent = "Permite la ubicación o escribe tu ciudad manualmente (ej. San Salvador).";
          profileMsg.classList.remove("hidden");
        },
        { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 }
      );
    });
  }

  profileForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    profileMsg.classList.add("hidden");
    try {
      const typedLoc = profileLocationInput ? profileLocationInput.value.trim() : "";
      const sameAsSavedLoc =
        currentUser &&
        typedLoc &&
        typedLoc.toLowerCase() === String(currentUser.location_name || "").trim().toLowerCase();
      const data = await apiJson("/api/profile", {
        method: "PUT",
        body: JSON.stringify({
          display_name: profileDisplayName.value.trim(),
          tts_voice: profileVoice.value,
          custom_notes: profileNotes.value.trim(),
          face_color: profileColorInput ? normalizeHexColor(profileColorInput.value) : userFaceColor,
          face_hat: profileHatSelect ? normalizeFaceHat(profileHatSelect.value) : userFaceHat,
          face_mustache: profileMustacheSelect ? normalizeFaceMustache(profileMustacheSelect.value) : userFaceMustache,
          face_visor: profileVisorSelect ? normalizeFaceVisor(profileVisorSelect.value) : userFaceVisor,
          location_name: typedLoc,
          location_lat: sameAsSavedLoc ? currentUser.location_lat : null,
          location_lon: sameAsSavedLoc ? currentUser.location_lon : null,
        }),
      });
      currentUser = data.user;
      applyThemeColor(currentUser.face_color || userFaceColor, true);
      applyThemeHat(currentUser.face_hat || userFaceHat, true);
      applyThemeMustache(currentUser.face_mustache || userFaceMustache, true);
      applyThemeVisor(currentUser.face_visor || userFaceVisor, true);
      if (profileLocationInput) {
        profileLocationInput.value = currentUser.location_name || "";
      }
      if (data.session_token) {
        const stayInSessionOnly = (() => {
          try {
            return Boolean(sessionStorage.getItem(TOKEN_STORAGE_KEY)) && !localStorage.getItem(TOKEN_STORAGE_KEY);
          } catch (_) {
            return false;
          }
        })();
        saveSessionToken(data.session_token, !stayInSessionOnly);
      }
      userNameLabel.textContent = currentUser.display_name || currentUser.username;
      profileMsg.textContent = "Perfil y memoria guardados.";
      profileMsg.classList.remove("hidden");
    } catch (err) {
      profileMsg.textContent = err.message;
      profileMsg.classList.remove("hidden");
    }
  });

  clearHistoryBtn.addEventListener("click", async () => {
    profileMsg.classList.add("hidden");
    try {
      await apiJson("/api/history/clear", { method: "POST" });
      profileMsg.textContent = "Tu historial de conversación fue reiniciado.";
      profileMsg.classList.remove("hidden");
    } catch (err) {
      profileMsg.textContent = err.message;
      profileMsg.classList.remove("hidden");
    }
  });

  wakeToggleBtn.addEventListener("click", async (event) => {
    event.stopPropagation();
    unlockAudioContext();
    if (wakeNeedsPermission && remote.audioMode === "browser") {
      try {
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          const tmpStream = await navigator.mediaDevices.getUserMedia({ audio: true });
          tmpStream.getTracks().forEach((t) => t.stop());
        }
        wakeNeedsPermission = false;
        wakeEnabled = true;
      } catch (_) {
        remote.statusText = "Permite el micrófono en el navegador para usar 'Hola Chuzy'";
        updateHud();
        return;
      }
    } else {
      wakeEnabled = !wakeEnabled;
    }
    localStorage.setItem("chuzy_wake_enabled", wakeEnabled ? "true" : "false");
    if (remote.audioMode === "local") {
      sendAction("set_wake_word", { enabled: wakeEnabled });
    }
    syncWakeWordState();
  });

  if (hoyBtn) {
    hoyBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (!currentUser || !hoyOverlay) return;
      closeMainMenu();
      closeColorPopover();
      closeWardrobePopover();
      hoyOverlay.classList.remove("hidden");
      syncWakeWordState();
      refreshHoyData();
    });
  }
  if (hoyCloseBtn) {
    hoyCloseBtn.addEventListener("click", () => {
      hoyOverlay.classList.add("hidden");
      syncWakeWordState();
    });
  }
  if (hoyOverlay) {
    hoyOverlay.addEventListener("click", (event) => {
      event.stopPropagation();
      if (event.target === hoyOverlay) {
        hoyOverlay.classList.add("hidden");
        syncWakeWordState();
      }
    });
  }
  document.querySelectorAll("[data-timer-mins]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mins = Number(btn.getAttribute("data-timer-mins") || 25);
      const label = btn.getAttribute("data-timer-label") || "Pomodoro";
      const mode = btn.getAttribute("data-timer-mode") || "focus";
      try {
        const res = await apiJson("/api/timers", {
          method: "POST",
          body: JSON.stringify({ duration_minutes: mins, label, mode }),
        });
        applyProductivitySync(res.active_timer, pendingTasksCount);
      } catch (_) {}
    });
  });
  const cancelTimerFromUi = async (event) => {
    if (event) event.stopPropagation();
    try {
      await apiJson("/api/timers/cancel", { method: "POST" });
      applyProductivitySync(null, pendingTasksCount);
    } catch (_) {}
  };
  if (hoyTimerStop) hoyTimerStop.addEventListener("click", cancelTimerFromUi);
  if (timerCancelBtn) timerCancelBtn.addEventListener("click", cancelTimerFromUi);

  if (hoyTaskForm) {
    hoyTaskForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const title = hoyTaskInput.value.trim();
      if (!title) return;
      const btn = hoyTaskForm.querySelector("button[type='submit']");
      if (btn && btn.disabled) return;
      if (btn) btn.disabled = true;
      hoyTaskInput.value = "";
      try {
        await apiJson("/api/tasks", {
          method: "POST",
          body: JSON.stringify({ title }),
        });
        await refreshHoyData();
      } catch (_) {
        hoyTaskInput.value = title;
      } finally {
        if (btn) btn.disabled = false;
      }
    });
  }
  if (hoyHabitForm) {
    hoyHabitForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const name = hoyHabitInput.value.trim();
      if (!name) return;
      const btn = hoyHabitForm.querySelector("button[type='submit']");
      if (btn && btn.disabled) return;
      if (btn) btn.disabled = true;
      hoyHabitInput.value = "";
      try {
        await apiJson("/api/habits", {
          method: "POST",
          body: JSON.stringify({ name }),
        });
        await refreshHoyData();
      } catch (_) {
        hoyHabitInput.value = name;
      } finally {
        if (btn) btn.disabled = false;
      }
    });
  }

  if (menuToggleBtn && mainMenuPanel) {
    menuToggleBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (!currentUser) return;
      if (mainMenuPanel.classList.contains("hidden")) {
        openMainMenu();
      } else {
        closeMainMenu();
      }
    });
    mainMenuPanel.addEventListener("click", (event) => {
      event.stopPropagation();
    });
    mainMenuPanel.addEventListener("pointerdown", (event) => {
      event.stopPropagation();
    });
  }
  if (menuCloseBtn) {
    menuCloseBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      closeMainMenu();
    });
  }
  if (menuFullscreenBtn) {
    menuFullscreenBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      closeMainMenu();
      toggleFullscreen();
    });
  }

  if (gesturesBtn && gesturesOverlay) {
    gesturesBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (!currentUser) return;
      closeMainMenu();
      closeColorPopover();
      closeWardrobePopover();
      gesturesOverlay.classList.remove("hidden");
      syncWakeWordState();
    });
  }

  if (colorBtn && colorPopover) {
    colorBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (!currentUser) return;
      closeMainMenu();
      closeWardrobePopover();
      const willOpen = colorPopover.classList.contains("hidden");
      if (willOpen) {
        positionColorPopover();
        colorPopover.classList.remove("hidden");
      } else {
        closeColorPopover();
      }
    });
    window.addEventListener("resize", () => {
      if (!colorPopover.classList.contains("hidden")) {
        positionColorPopover();
      }
      if (wardrobePopover && !wardrobePopover.classList.contains("hidden")) {
        positionWardrobePopover();
      }
      if (mainMenuPanel && !mainMenuPanel.classList.contains("hidden")) {
        positionPopoverUnderBar(mainMenuPanel);
      }
    });
    colorPopover.addEventListener("click", (event) => {
      event.stopPropagation();
    });
    colorPopover.addEventListener("pointerdown", (event) => {
      event.stopPropagation();
    });
  }
  if (colorCloseBtn) {
    colorCloseBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      closeColorPopover();
    });
  }
  if (colorSwatchesWrap) {
    colorSwatchesWrap.addEventListener("click", (event) => {
      const btn = event.target.closest(".color-swatch");
      if (!btn || !btn.dataset.color) return;
      persistUserColor(btn.dataset.color, true);
      spawnRipple(0.85);
    });
  }
  if (colorCustomInput) {
    colorCustomInput.addEventListener("input", () => {
      persistUserColor(colorCustomInput.value, false);
    });
    colorCustomInput.addEventListener("change", () => {
      persistUserColor(colorCustomInput.value, true);
    });
  }
  if (profileColorInput) {
    profileColorInput.addEventListener("input", () => {
      const picked = normalizeHexColor(profileColorInput.value);
      applyThemeColor(picked, false);
      if (profileColorHex) profileColorHex.textContent = picked.toUpperCase();
    });
  }
  if (profileColorReset) {
    profileColorReset.addEventListener("click", () => {
      applyThemeColor(DEFAULT_FACE_COLOR, true);
    });
  }
  if (wardrobeBtn && wardrobePopover) {
    wardrobeBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (!currentUser) return;
      closeMainMenu();
      closeColorPopover();
      const willOpen = wardrobePopover.classList.contains("hidden");
      if (willOpen) {
        positionWardrobePopover();
        wardrobePopover.classList.remove("hidden");
      } else {
        closeWardrobePopover();
      }
    });
    wardrobePopover.addEventListener("click", (event) => {
      event.stopPropagation();
    });
    wardrobePopover.addEventListener("pointerdown", (event) => {
      event.stopPropagation();
    });
  }
  if (wardrobeCloseBtn) {
    wardrobeCloseBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      closeWardrobePopover();
    });
  }
  if (wardrobeTabHats) {
    wardrobeTabHats.addEventListener("click", () => setWardrobeTab("hats"));
  }
  if (wardrobeTabMustaches) {
    wardrobeTabMustaches.addEventListener("click", () => setWardrobeTab("mustaches"));
  }
  if (hatOptionsWrap) {
    hatOptionsWrap.addEventListener("click", (event) => {
      const btn = event.target.closest(".hat-option");
      if (!btn || !btn.dataset.hat) return;
      persistUserHat(btn.dataset.hat);
      triggerMotion("nod", 520);
      spawnRipple(0.85);
    });
  }
  if (hatNoneBtn) {
    hatNoneBtn.addEventListener("click", () => {
      persistUserHat("none");
      spawnRipple(0.7);
    });
  }
  if (profileHatSelect) {
    profileHatSelect.addEventListener("change", () => {
      applyThemeHat(profileHatSelect.value, false);
    });
  }
  if (mustacheOptionsWrap) {
    mustacheOptionsWrap.addEventListener("click", (event) => {
      const btn = event.target.closest(".hat-option");
      if (!btn || !btn.dataset.mustache) return;
      persistUserMustache(btn.dataset.mustache);
      triggerMotion("nod", 460);
      spawnRipple(0.8);
    });
  }
  if (mustacheNoneBtn) {
    mustacheNoneBtn.addEventListener("click", () => {
      persistUserMustache("none");
      spawnRipple(0.65);
    });
  }
  if (profileMustacheSelect) {
    profileMustacheSelect.addEventListener("change", () => {
      applyThemeMustache(profileMustacheSelect.value, false);
    });
  }
  if (visorToggleBtn) {
    visorToggleBtn.addEventListener("click", () => {
      const next = userFaceVisor === "none" ? "solid" : "none";
      persistUserVisor(next);
      spawnRipple(next === "solid" ? 0.85 : 0.65);
    });
  }
  if (profileVisorSelect) {
    profileVisorSelect.addEventListener("change", () => {
      applyThemeVisor(profileVisorSelect.value, false);
    });
  }
  if (menuRandomBtn) {
    menuRandomBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      randomizeChuzyStyle();
    });
  }
  if (wardrobeRandomBtn) {
    wardrobeRandomBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      randomizeChuzyStyle();
    });
  }
  document.addEventListener("click", (event) => {
    if (
      colorPopover &&
      !colorPopover.classList.contains("hidden") &&
      !colorPopover.contains(event.target) &&
      event.target !== colorBtn &&
      !(colorBtn && colorBtn.contains(event.target))
    ) {
      closeColorPopover();
    }
    if (
      wardrobePopover &&
      !wardrobePopover.classList.contains("hidden") &&
      !wardrobePopover.contains(event.target) &&
      event.target !== wardrobeBtn &&
      !(wardrobeBtn && wardrobeBtn.contains(event.target))
    ) {
      closeWardrobePopover();
    }
    if (
      mainMenuPanel &&
      !mainMenuPanel.classList.contains("hidden") &&
      !mainMenuPanel.contains(event.target) &&
      event.target !== menuToggleBtn &&
      !(menuToggleBtn && menuToggleBtn.contains(event.target))
    ) {
      closeMainMenu();
    }
  });
  if (gesturesCloseBtn && gesturesOverlay) {
    gesturesCloseBtn.addEventListener("click", () => {
      gesturesOverlay.classList.add("hidden");
      syncWakeWordState();
    });
  }
  if (gesturesOverlay) {
    gesturesOverlay.addEventListener("click", (event) => {
      event.stopPropagation();
      if (event.target === gesturesOverlay) {
        gesturesOverlay.classList.add("hidden");
        syncWakeWordState();
      }
    });
  }
  document.querySelectorAll("[data-gesture]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const expr = btn.getAttribute("data-gesture") || "happy";
      idleToy = null;
      setEmotionHint(expr, 8500);
      if (gesturesOverlay) gesturesOverlay.classList.add("hidden");
      syncWakeWordState();
    });
  });
  document.querySelectorAll("[data-toy]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const toy = btn.getAttribute("data-toy") || "fly";
      emotionUntil = 0;
      triggerIdleToy(toy);
      if (gesturesOverlay) gesturesOverlay.classList.add("hidden");
      syncWakeWordState();
    });
  });

  if (captionsToggleBtn) {
    captionsToggleBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      captionsEnabled = !captionsEnabled;
      try {
        localStorage.setItem(CAPTIONS_STORAGE_KEY, captionsEnabled ? "true" : "false");
      } catch (_) {}
      syncCaptionsUi();
    });
  }

  logoutBtn.addEventListener("click", async (event) => {
    event.stopPropagation();
    closeMainMenu();
    closeColorPopover();
    closeWardrobePopover();
    showCaptions("", "");
    if (isRecording) stopBrowserRecording(true);
    if (isPlayingAudio || isDecodingAudio) stopBrowserPlayback(false);
    clearSavedToken();
    try {
      await apiJson("/api/auth/logout", { method: "POST" });
    } catch (_) {}
    showAuthOverlay();
  });

  function sendInitialGreetingIfNeeded() {
    if (!currentUser || greetedUserId === currentUser.id) return;
    greetedUserId = currentUser.id;
    let tzName = "";
    try {
      tzName = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    } catch (_) {}
    const cachedGeo = getCachedGeo();
    sendAction("greet", {
      timezone: tzName,
      utc_offset_minutes: new Date().getTimezoneOffset(),
      location_lat: cachedGeo ? cachedGeo.lat : undefined,
      location_lon: cachedGeo ? cachedGeo.lon : undefined,
    });
    if (remote.audioMode === "local") {
      sendAction("set_wake_word", { enabled: wakeEnabled });
    }
  }

  function connectWebSocket() {
    if (!currentUser) return;
    clearTimeout(reconnectTimer);
    if (ws) {
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        return;
      }
      ws.onclose = null;
      try { ws.close(); } catch (_) {}
    }

    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${protocol}://${window.location.host}/ws`);
    const myWs = ws;

    ws.onmessage = (event) => {
      if (ws !== myWs) return;
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "auth_required") {
          const tok = getSavedToken();
          if (tok) {
            myWs.send(JSON.stringify({ action: "auth", token: tok }));
          }
          return;
        }
        if (msg.type === "ws_ready") {
          if ("active_timer" in msg || "pending_tasks_count" in msg) {
            applyProductivitySync(msg.active_timer || null, msg.pending_tasks_count);
          }
          sendInitialGreetingIfNeeded();
          return;
        }
        if (msg.type === "productivity_sync") {
          applyProductivitySync(msg.active_timer || null, msg.pending_tasks_count);
          return;
        }
        if (msg.type === "timer_finished") {
          applyProductivitySync(null, msg.pending_tasks_count);
          playWakeChime();
          spawnRipple(1.4);
          markUserInteraction(true);
          setEmotionHint("laugh", 5500);
          triggerMotion("celebrate");
          if (msg.text) {
            showCaptions("", msg.text);
            remote.statusText = msg.text;
            updateHud();
          }
          return;
        }
        if (msg.type === "wake_detected") {
          markUserInteraction(true);
          if (currentUser && !isRecording && !isPlayingAudio && !isDecodingAudio && remote.state === "idle") {
            triggerWakeActivation();
          }
          return;
        }
        if (msg.type === "turn_meta") {
          markUserInteraction(true);
          if (msg.usage) applyUsageBadge(msg.usage, msg.provider || "", msg.tts_provider || "");
          if (msg.emotion) setEmotionHint(msg.emotion);
          showCaptions(msg.user_text || "", msg.text || "");
          return;
        }
        if (msg.type === "speak_audio" && msg.audio_b64) {
          markUserInteraction(true);
          if (msg.usage) applyUsageBadge(msg.usage, msg.provider || "", msg.tts_provider || "");
          if (msg.emotion) setEmotionHint(msg.emotion);
          showCaptions(msg.user_text || "", msg.text || "");
          playBrowserAudio(
            msg.audio_b64,
            msg.turn_id || null,
            Boolean(msg.is_greeting),
            msg.text || "",
            Boolean(msg.expect_followup)
          );
          return;
        }
        if (msg.audio_mode) {
          remote.audioMode = msg.audio_mode;
        }
        if (remote.audioMode === "browser" && (isRecording || isPlayingAudio || isDecodingAudio)) {
          return;
        }
        if (msg.state && msg.state !== remote.state) {
          if (msg.state !== "idle") markUserInteraction(true);
          remote.state = msg.state;
          spawnRipple(1.2);
        }
        if (typeof msg.level === "number") remote.level = msg.level;
        if (msg.status_text) remote.statusText = msg.status_text;
        updateHud();
      } catch (err) {
        console.error("Mensaje WS inválido:", err);
      }
    };

    ws.onclose = async (event) => {
      if (ws !== myWs) return;
      if (!currentUser) return;
      if (event.code === 4401 || event.code === 4403) {
        try {
          const authCheck = await apiJson("/api/auth/me");
          if (!authCheck.authenticated) {
            clearSavedToken();
            showAuthOverlay();
            return;
          }
        } catch (_) {
          // Error transitorio de red/reinicio en Render: reintenta en lugar de cerrar sesión
        }
      }
      statusLabel.textContent = "Reconectando con Chuzy...";
      clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(connectWebSocket, 1400);
    };
  }

  function sendAction(action, extra = {}) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action, ...extra }));
    }
  }

  function clearThinkingWatchdog() {
    if (thinkingWatchdogId !== null) {
      clearTimeout(thinkingWatchdogId);
      thinkingWatchdogId = null;
    }
  }

  function forceStopAndReset(statusMsg = "Proceso detenido. Pulsa Espacio o toca para hablar") {
    clearThinkingWatchdog();
    clearFollowupMicTimer();
    currentRecordFollowup = false;
    pendingGreetingAudio = null;
    if (isRecording) {
      isRecording = false;
      cleanupRecorderNodes();
      recordedChunks = [];
      preRollChunks = [];
    }
    playbackGeneration++;
    cancelAnimationFrame(levelRafId);
    levelRafId = null;
    if (activeSource) {
      activeSource.onended = null;
      try { activeSource.stop(); } catch (_) {}
      try { activeSource.disconnect(); } catch (_) {}
      activeSource = null;
    }
    if (activeAnalyser) {
      try { activeAnalyser.disconnect(); } catch (_) {}
      activeAnalyser = null;
    }
    isPlayingAudio = false;
    remote.level = 0;
    remote.state = "idle";
    remote.statusText = statusMsg;
    updateHud();

    if (ws && ws.readyState === WebSocket.OPEN) {
      sendAction("stop_and_reset");
    } else if (currentUser) {
      connectWebSocket();
    }
  }

  stopResetBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    forceStopAndReset();
  });

  function updateHud() {
    statusLabel.textContent = remote.statusText;
    talkBtn.dataset.state = remote.state;
    stateDot.classList.toggle("listening", remote.state === "listening");

    const showStopReset = Boolean(currentUser) && (
      remote.state === "listening" ||
      remote.state === "thinking" ||
      remote.state === "speaking" ||
      isRecording ||
      isPlayingAudio
    );
    stopResetBtn.classList.toggle("hidden", !showStopReset);

    if (remote.state === "thinking") {
      if (thinkingWatchdogId === null) {
        thinkingWatchdogId = setTimeout(() => {
          thinkingWatchdogId = null;
          if (remote.state === "thinking") {
            forceStopAndReset("Tardó demasiado en responder. Pulsa Espacio para hablar de nuevo");
          }
        }, 35000);
      }
    } else {
      clearThinkingWatchdog();
    }
    syncWakeWordState();
  }

  function isModalOrTyping(event) {
    if (
      !authOverlay.classList.contains("hidden") ||
      !profileOverlay.classList.contains("hidden") ||
      (hoyOverlay && !hoyOverlay.classList.contains("hidden")) ||
      (gesturesOverlay && !gesturesOverlay.classList.contains("hidden"))
    ) {
      return true;
    }
    const tag = event && event.target && event.target.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
  }

  function triggerInteraction() {
    if (performance.now() < suppressNextClickUntil) {
      return;
    }
    if (!currentUser) {
      showAuthOverlay();
      return;
    }
    if (
      !authOverlay.classList.contains("hidden") ||
      !profileOverlay.classList.contains("hidden") ||
      (hoyOverlay && !hoyOverlay.classList.contains("hidden")) ||
      (gesturesOverlay && !gesturesOverlay.classList.contains("hidden"))
    ) {
      return;
    }
    if (pendingGreetingAudio && remote.audioMode === "browser") {
      const pending = pendingGreetingAudio;
      pendingGreetingAudio = null;
      ensureAudioContext();
      playBrowserAudio(pending.audioB64, pending.turnId, false, pending.text);
      return;
    }
    if (isDecodingAudio) {
      return;
    }
    if (remote.audioMode === "browser") {
      if (isPlayingAudio || remote.state === "speaking") {
        stopBrowserPlayback(true);
      } else if (isRecording) {
        stopBrowserRecording(false);
      } else if (remote.state === "idle") {
        startBrowserRecording();
      }
      return;
    }

    if (remote.state === "speaking") {
      sendAction("interrupt");
    } else {
      sendAction("toggle_listen");
    }
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  }

  window.addEventListener("keydown", (event) => {
    if (currentUser) {
      unlockAudioContext();
    }
    if (event.code === "Escape" && colorPopover && !colorPopover.classList.contains("hidden")) {
      closeColorPopover();
      return;
    }
    if (event.code === "Escape" && wardrobePopover && !wardrobePopover.classList.contains("hidden")) {
      closeWardrobePopover();
      return;
    }
    if (event.code === "Escape" && mainMenuPanel && !mainMenuPanel.classList.contains("hidden")) {
      closeMainMenu();
      return;
    }
    if (event.code === "Escape" && !profileOverlay.classList.contains("hidden")) {
      profileOverlay.classList.add("hidden");
      syncWakeWordState();
      return;
    }
    if (event.code === "Escape" && hoyOverlay && !hoyOverlay.classList.contains("hidden")) {
      hoyOverlay.classList.add("hidden");
      syncWakeWordState();
      return;
    }
    if (event.code === "Escape" && gesturesOverlay && !gesturesOverlay.classList.contains("hidden")) {
      gesturesOverlay.classList.add("hidden");
      syncWakeWordState();
      return;
    }
    if (isModalOrTyping(event)) {
      return;
    }
    if (event.code === "Space") {
      event.preventDefault();
      if (!event.repeat) {
        triggerInteraction();
      }
    } else if (event.key === "f" || event.key === "F") {
      toggleFullscreen();
    } else if ((event.key === "r" || event.key === "R") && remote.state === "idle") {
      sendAction("reset");
    } else if (
      event.code === "Escape" &&
      (remote.state === "speaking" || remote.state === "thinking" || remote.state === "listening" || isRecording || isPlayingAudio)
    ) {
      forceStopAndReset();
    }
  });

  stage.addEventListener("click", (event) => {
    if (event.target === fullscreenBtn) return;
    if (mainMenuPanel && !mainMenuPanel.classList.contains("hidden")) {
      closeMainMenu();
      return;
    }
    if (colorPopover && !colorPopover.classList.contains("hidden")) {
      closeColorPopover();
      return;
    }
    if (wardrobePopover && !wardrobePopover.classList.contains("hidden")) {
      closeWardrobePopover();
      return;
    }
    triggerInteraction();
  });

  talkBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    triggerInteraction();
  });

  fullscreenBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    toggleFullscreen();
  });

  function lerp(current, target, factor) {
    return current + (target - current) * Math.min(1, factor);
  }

  function updateOrganicTimers(now, dt) {
    if (remote.state !== prevRemoteState) {
      if (prevRemoteState === "thinking" && remote.state === "speaking") {
        triggerMotion("idea", 820);
      }
      if (remote.state !== "idle") {
        markUserInteraction(true);
      }
      prevRemoteState = remote.state;
    }

    const overlaysClosed =
      currentUser &&
      authOverlay.classList.contains("hidden") &&
      profileOverlay.classList.contains("hidden") &&
      (!hoyOverlay || hoyOverlay.classList.contains("hidden")) &&
      (!gesturesOverlay || gesturesOverlay.classList.contains("hidden"));

    // Parpadeo natural aleatorio y guiño simpático ocasional en reposo
    const sleepyNow =
      remote.state === "idle" &&
      overlaysClosed &&
      !idleToy &&
      now >= emotionUntil &&
      now - lastInteractionAt >= SLEEP_IDLE_MS;
    if (sleepyNow) wasSleepy = true;

    if (blinkPhase === 0 && now >= nextBlinkAt && !sleepyNow) {
      blinkPhase = 0.001;
      blinkMode = remote.state === "idle" && Math.random() < 0.14 ? "wink_right" : "both";
      doubleBlinkQueued = blinkMode === "both" && Math.random() < 0.22;
    }

    if (blinkPhase > 0) {
      blinkPhase += dt * 7.6;
      if (blinkPhase >= 2) {
        blinkPhase = 0;
        anim.blinkL = 0;
        anim.blinkR = 0;
        if (doubleBlinkQueued) {
          doubleBlinkQueued = false;
          nextBlinkAt = now + 130;
        } else {
          nextBlinkAt = now + 2200 + Math.random() * 3400;
        }
      } else {
        const val = blinkPhase <= 1 ? blinkPhase : 2 - blinkPhase;
        anim.blinkL = blinkMode === "wink_right" ? 0 : val;
        anim.blinkR = val;
      }
    }

    // Distracciones breves en reposo (mosca pixel o pelota) sin interrumpir tareas ni voz
    if (remote.state !== "idle" || !overlaysClosed) {
      idleToy = null;
    } else if (!idleToy && !sleepyNow && now >= nextDistractionAt && now >= emotionUntil) {
      triggerIdleToy(Math.random() < 0.55 ? "fly" : "ball");
    }

    if (idleToy) {
      const elapsed = now - idleToy.startedAt;
      if (elapsed >= idleToy.durationMs) {
        idleToy = null;
        toyEyeNormX = 0;
        toyEyeNormY = 0;
      } else {
        const p = elapsed / idleToy.durationMs;
        if (idleToy.kind === "fly") {
          const theta = p * Math.PI * 3.2;
          toyEyeNormX = Math.sin(theta) * 0.72 + Math.cos(theta * 2.1) * 0.22;
          toyEyeNormY = -0.35 + Math.sin(theta * 2) * 0.34;
        } else {
          // Pelota rebotando de un lado a otro
          toyEyeNormX = (p * 2 - 1) * 0.95;
          const bounceH = Math.abs(Math.sin(p * Math.PI * 4.5)) * (1 - p * 0.35);
          toyEyeNormY = 0.58 - bounceH * 0.72;
        }
      }
    }

    // Mirada sutil en reposo
    if (now >= nextGazeAt) {
      nextGazeAt = now + 1700 + Math.random() * 2500;
      if (Math.random() < 0.35) {
        idleTargetGazeX = 0;
        idleTargetGazeY = 0;
      } else {
        idleTargetGazeX = (Math.random() - 0.5) * 20;
        idleTargetGazeY = (Math.random() - 0.5) * 11;
      }
    }

    // Ondas suaves periódicas al escuchar
    if (remote.state === "listening" && now >= nextRippleAt) {
      nextRippleAt = now + 780;
      spawnRipple(0.65 + remote.level * 0.65);
    }

    for (let i = ripples.length - 1; i >= 0; i--) {
      ripples[i].progress += dt * 0.95;
      if (ripples[i].progress >= 1) {
        ripples.splice(i, 1);
      }
    }
  }

  function applyExpressionOverrides(t, now) {
    if (now >= emotionUntil) return;
    t.gazeX = 0;
    t.gazeY = 0;
    if (currentEmotion === "happy") {
      t.crescentL = 1.0;
      t.crescentR = 1.0;
      t.cheekGlow = Math.max(t.cheekGlow, 0.55);
      t.mouthSmile = Math.max(t.mouthSmile, 0.62);
    } else if (currentEmotion === "laugh") {
      t.crescentL = 1.0;
      t.crescentR = 1.0;
      t.cheekGlow = Math.max(t.cheekGlow, 0.85);
      t.mouthOpen = Math.max(t.mouthOpen, 0.34);
      t.mouthSmile = 0.72;
      t.gazeY -= Math.abs(Math.sin(now * 0.016)) * 5;
    } else if (currentEmotion === "complicit") {
      // Guiño real asimétrico: ojo izquierdo pícaro entrecerrado y ojo derecho en arco cómplice
      t.lidTop = 0.36;
      t.lidSlant = 0.18;
      t.crescentR = 0.96;
      t.eyeAsym = -0.10;
      t.gazeX = 12;
      t.tilt = -0.08;
      t.mouthSmile = Math.max(t.mouthSmile, 0.52);
    } else if (currentEmotion === "confident") {
      t.lidTop = 0.28;
      t.lidSlant = 0.44;
      t.scaleX = 1.08;
      t.mouthSmile = Math.max(t.mouthSmile, 0.42);
      t.glow = 1.18;
    } else if (currentEmotion === "oops") {
      t.lidTop = 0.28;
      t.lidSlant = -0.26;
      t.arch = Math.max(t.arch, 0.34);
      t.mouthOpen = Math.max(t.mouthOpen, 0.20);
      t.mouthSmile = 0.0;
      t.tilt = 0.04;
    } else if (currentEmotion === "shy") {
      t.lidTop = 0.42;
      t.crescentL = 0.32;
      t.crescentR = 0.32;
      t.mouthSmile = 0.26;
      t.tilt = 0.08;
    } else if (currentEmotion === "curious") {
      t.tilt = 0.13;
      t.gazeX = 18;
      t.gazeY = -11;
      t.eyeAsym = 0.24;
    } else if (currentEmotion === "surprised") {
      t.scaleX = 1.18;
      t.scaleY = 1.32;
      t.mouthOpen = Math.max(t.mouthOpen, 0.44);
      t.mouthSmile = 0.0;
      t.glow = 1.32;
    } else if (currentEmotion === "shock") {
      t.scaleX = 1.16;
      t.scaleY = 1.28;
      t.gazeX = -7 + Math.sin(now * 0.055) * 2.5;
      t.gazeY = -5;
      t.mouthOpen = Math.max(t.mouthOpen, 0.50);
      t.mouthSmile = 0.0;
      t.glow = 1.35;
    } else if (currentEmotion === "angry") {
      t.lidTop = 0.40;
      t.lidSlant = 0.84;
      t.mouthSmile = -0.34;
      t.cheekGlow = 0.0;
      t.tilt = -0.055;
      t.glow = 1.25;
    } else if (currentEmotion === "sad") {
      t.lidTop = 0.34;
      t.lidSlant = -0.68;
      t.gazeY = 8;
      t.mouthSmile = -0.36;
      t.cheekGlow = 0.0;
      t.tilt = 0.06;
    } else if (currentEmotion === "love") {
      t.scaleX = 1.06;
      t.scaleY = 1.06;
      t.cheekGlow = 0.85;
      t.mouthSmile = 0.68;
      t.glow = 1.32;
      t.tilt = Math.sin(now * 0.004) * 0.05;
    } else if (currentEmotion === "starry") {
      t.scaleX = 1.15;
      t.scaleY = 1.24;
      t.cheekGlow = 0.72;
      t.mouthOpen = Math.max(t.mouthOpen, 0.28);
      t.mouthSmile = 0.65;
      t.glow = 1.42;
    } else if (currentEmotion === "dizzy") {
      t.scaleX = 1.06;
      t.scaleY = 1.06;
      t.gazeX = Math.sin(now * 0.008) * 14;
      t.gazeY = Math.cos(now * 0.008) * 8;
      t.tilt = Math.sin(now * 0.006) * 0.11;
      t.mouthOpen = Math.max(t.mouthOpen, 0.22);
      t.mouthSmile = -0.08;
      t.cheekGlow = 0.0;
    } else if (currentEmotion === "sleepy") {
      const breathe = Math.sin(now * 0.002);
      t.sleepy = 1.0;
      t.lidTop = 0.60 + breathe * 0.07;
      t.gazeY = 9;
      t.tilt = 0.06 + breathe * 0.025;
      t.glow = 0.72;
      t.mouthSmile = 0.04;
      t.mouthOpen = Math.max(t.mouthOpen, 0.18 + Math.max(0, Math.sin(now * 0.0025)) * 0.18);
      t.cheekGlow = 0.05;
    } else if (currentEmotion === "skeptical") {
      t.lidTop = 0.30;
      t.lidAsym = 0.28;
      t.lidSlant = -0.10;
      t.gazeX = -14;
      t.gazeY = -4;
      t.eyeAsym = 0.18;
      t.tilt = 0.09;
      t.mouthSmile = -0.10;
    } else if (currentEmotion === "cool") {
      t.lidTop = 0.16;
      t.mouthSmile = 0.62;
      t.tilt = -0.05;
      t.glow = 1.25;
    } else if (currentEmotion === "thinking") {
      const wave = Math.sin(now * 0.0032);
      t.scaleX = 0.96;
      t.scaleY = 0.85 + Math.sin(now * 0.006) * 0.06;
      t.gazeX = wave * 24;
      t.gazeY = -15 + Math.cos(now * 0.004) * 4;
      t.mouthSmile = 0.0;
      t.glow = 0.95 + Math.sin(now * 0.008) * 0.25;
      t.thinkPulse = 1.0;
      t.cheekGlow = 0.1;
      t.tilt = wave * 0.032;
    } else if (currentEmotion === "listening") {
      t.scaleX = 1.11;
      t.scaleY = 1.18;
      t.gazeX = Math.sin(now * 0.0022) * 5;
      t.gazeY = -4;
      t.mouthSmile = 0.22;
      t.glow = 1.38;
      t.listenPulse = 0.95;
      t.cheekGlow = 0.4;
      t.tilt = -0.045 + Math.sin(now * 0.0024) * 0.025;
    }
  }

  function resolveFacePalette(now) {
    const baseEye = userFaceColor || CYAN;
    const baseRgb = userFaceRgb || "0, 229, 255";
    const activeExpr = now < emotionUntil ? currentEmotion : "";
    if (activeMotion && activeMotion.kind === "celebrate") {
      return { eyeColor: shiftColorBrightness(baseEye, 26), auraRgb: baseRgb };
    }
    if (activeExpr === "love") {
      return { eyeColor: "#ff66b2", auraRgb: "255, 102, 178" };
    }
    if (activeExpr === "starry") {
      return { eyeColor: shiftColorBrightness(baseEye, 24), auraRgb: "255, 224, 102" };
    }
    if (activeExpr === "cool") {
      return { eyeColor: baseEye, auraRgb: baseRgb };
    }
    if (activeExpr === "sleepy") {
      return { eyeColor: shiftColorBrightness(baseEye, -34), auraRgb: baseRgb };
    }
    if (activeExpr === "laugh" || activeExpr === "happy") {
      return { eyeColor: shiftColorBrightness(baseEye, 20), auraRgb: baseRgb };
    }
    if (activeExpr === "confident") {
      return { eyeColor: shiftColorBrightness(baseEye, 16), auraRgb: baseRgb };
    }
    if (activeExpr === "angry") {
      return { eyeColor: baseEye, auraRgb: "255, 78, 108" };
    }
    if (activeExpr === "shy") {
      return { eyeColor: baseEye, auraRgb: "255, 105, 175" };
    }
    if (activeExpr === "sad") {
      return { eyeColor: shiftColorBrightness(baseEye, -18), auraRgb: baseRgb };
    }
    return { eyeColor: baseEye, auraRgb: baseRgb };
  }

  function applyActiveMotion(t, now) {
    if (!activeMotion) return;
    const elapsed = now - activeMotion.startedAt;
    if (elapsed >= activeMotion.durationMs) {
      activeMotion = null;
      return;
    }
    const p = elapsed / activeMotion.durationMs;
    const env = Math.sin(p * Math.PI);
    if (activeMotion.kind === "nod") {
      const wave = Math.sin(p * Math.PI * 4);
      t.motionY += wave * 12 * env;
      t.tilt += wave * 0.035 * env;
      t.scaleY += Math.max(0, -wave) * 0.05 * env;
    } else if (activeMotion.kind === "shake") {
      const wave = Math.sin(p * Math.PI * 6);
      t.motionX += wave * 15 * (1 - p);
      t.tilt += wave * 0.06 * (1 - p);
    } else if (activeMotion.kind === "idea") {
      const pop = Math.sin(Math.min(1, p * 2.2) * Math.PI);
      t.motionY -= pop * 16;
      t.scaleX *= 1 - pop * 0.07;
      t.scaleY *= 1 + pop * 0.16;
      t.glow = Math.max(t.glow, 1.45);
    } else if (activeMotion.kind === "celebrate") {
      const hop = Math.abs(Math.sin(p * Math.PI * 4)) * (1 - p * 0.45);
      t.motionY -= hop * 16;
      t.tilt += Math.sin(p * Math.PI * 4) * 0.06 * env;
      t.glow = Math.max(t.glow, 1.38);
    }
  }

  function updateTargets(now, dt) {
    const t = {
      scaleX: 1.0,
      scaleY: 1.0,
      arch: 0.0,
      gazeX: 0.0,
      gazeY: 0.0,
      mouthOpen: 0.0,
      mouthSmile: 0.28,
      glow: 1.0,
      listenPulse: 0.0,
      thinkPulse: 0.0,
      speakPulse: 0.0,
      cheekGlow: 0.18,
      tilt: 0.0,
      lidTop: 0.0,
      lidAsym: 0.0,
      lidSlant: 0.0,
      crescentL: 0.0,
      crescentR: 0.0,
      eyeAsym: 0.0,
      motionX: 0.0,
      motionY: 0.0,
      sleepy: 0.0,
    };

    const pointerActive = now < pointerFollowUntil && !idleToy && now >= emotionUntil;

    if (remote.state === "idle") {
      if (wasSleepy && now - lastInteractionAt >= SLEEP_IDLE_MS && !idleToy && now >= emotionUntil) {
        // Modo sueño / bostezo tras inactividad prolongada
        const breathe = Math.sin(now * 0.0014);
        const yawnCycle = Math.sin(now * 0.00075);
        t.sleepy = 1.0;
        t.lidTop = 0.56 + breathe * 0.08;
        t.gazeY = 8 + breathe * 2;
        t.tilt = 0.055 + breathe * 0.025;
        t.glow = 0.68 + breathe * 0.06;
        t.mouthSmile = 0.04;
        t.mouthOpen = yawnCycle > 0.90 ? (yawnCycle - 0.90) * 2.6 : 0.0;
        t.cheekGlow = 0.05;
      } else {
        t.gazeX = idleToy ? toyEyeNormX * 30 : pointerActive ? pointerNormX * 26 : idleTargetGazeX;
        t.gazeY = idleToy ? toyEyeNormY * 18 : pointerActive ? pointerNormY * 15 : idleTargetGazeY;
        t.mouthSmile = 0.30 + Math.sin(now * 0.0014) * 0.06;
        t.glow = 0.95 + Math.sin(now * 0.002) * 0.1;
        t.cheekGlow = 0.22;
        t.tilt = idleToy
          ? toyEyeNormX * 0.05
          : pointerActive
            ? pointerNormX * 0.055
            : Math.sin(now * 0.0009) * 0.015;
        applyExpressionOverrides(t, now);
      }
    } else if (remote.state === "listening") {
      const boost = remote.level * 0.14;
      t.scaleX = 1.07 + boost;
      t.scaleY = 1.13 + boost * 1.1;
      t.gazeX = (pointerActive ? pointerNormX * 10 : Math.sin(now * 0.0022) * 5);
      t.gazeY = -4 - remote.level * 4;
      t.mouthSmile = 0.16 + remote.level * 0.14;
      t.glow = 1.24 + remote.level * 0.55;
      t.listenPulse = 0.65 + remote.level * 0.35;
      t.cheekGlow = 0.35 + remote.level * 0.3;
      t.tilt = -0.02 + Math.sin(now * 0.0018) * 0.022 + (remote.level > 0.08 ? 0.032 : 0);
    } else if (remote.state === "thinking") {
      const wave = Math.sin(now * 0.0032);
      t.scaleX = 0.96;
      t.scaleY = 0.85 + Math.sin(now * 0.006) * 0.06;
      t.gazeX = wave * 24;
      t.gazeY = -15 + Math.cos(now * 0.004) * 4;
      t.mouthSmile = 0.0;
      t.glow = 0.92 + Math.sin(now * 0.008) * 0.28;
      t.thinkPulse = 1.0;
      t.cheekGlow = 0.1;
      t.tilt = wave * 0.032;
    } else if (remote.state === "speaking") {
      t.scaleX = 1.03 + remote.level * 0.05;
      t.scaleY = 0.99;
      t.arch = 0.38 + remote.level * 0.35;
      t.gazeX = Math.sin(now * 0.0024) * 6;
      t.gazeY = -2;
      t.mouthOpen = Math.max(0.06, Math.min(1.0, remote.level * 1.18));
      t.mouthSmile = 0.45;
      t.glow = 1.18 + remote.level * 0.45;
      t.speakPulse = 0.55 + remote.level * 0.45;
      t.cheekGlow = 0.45 + remote.level * 0.45;
      t.tilt = Math.sin(now * 0.0035) * 0.022;
      // Las expresiones también salen vivas mientras Chuzy habla
      applyExpressionOverrides(t, now);
      t.mouthOpen = Math.max(t.mouthOpen, Math.min(1.0, remote.level * 1.18));
    }

    applyActiveMotion(t, now);

    anim.eyeScaleX = lerp(anim.eyeScaleX, t.scaleX, dt * 8.5);
    anim.eyeScaleY = lerp(anim.eyeScaleY, t.scaleY, dt * 8.5);
    anim.eyeArch = lerp(anim.eyeArch, t.arch, dt * 8);
    anim.gazeX = lerp(anim.gazeX, t.gazeX, dt * (idleToy || pointerActive ? 8.5 : 5.5));
    anim.gazeY = lerp(anim.gazeY, t.gazeY, dt * (idleToy || pointerActive ? 8.5 : 5.5));
    anim.mouthOpen = lerp(anim.mouthOpen, t.mouthOpen, dt * 18);
    anim.mouthSmile = lerp(anim.mouthSmile, t.mouthSmile, dt * 8);
    anim.glow = lerp(anim.glow, t.glow, dt * 8);
    anim.listenPulse = lerp(anim.listenPulse, t.listenPulse, dt * 10);
    anim.thinkPulse = lerp(anim.thinkPulse, t.thinkPulse, dt * 7);
    anim.speakPulse = lerp(anim.speakPulse, t.speakPulse, dt * 10);
    anim.cheekGlow = lerp(anim.cheekGlow, t.cheekGlow, dt * 6);
    anim.tilt = lerp(anim.tilt, t.tilt, dt * 7);
    anim.lidTop = lerp(anim.lidTop, t.lidTop, dt * 10);
    anim.lidAsym = lerp(anim.lidAsym, t.lidAsym, dt * 10);
    anim.lidSlant = lerp(anim.lidSlant, t.lidSlant, dt * 10);
    anim.crescentL = lerp(anim.crescentL, t.crescentL, dt * 11);
    anim.crescentR = lerp(anim.crescentR, t.crescentR, dt * 11);
    anim.eyeAsym = lerp(anim.eyeAsym, t.eyeAsym, dt * 9);
    anim.motionX = lerp(anim.motionX, t.motionX, dt * 14);
    anim.motionY = lerp(anim.motionY, t.motionY, dt * 14);
    anim.sleepy = lerp(anim.sleepy, t.sleepy, dt * 4);
  }

  function drawAmbientAura(cx, cy, baseScale, now, palette) {
    const auraR = (310 + remote.level * 52) * baseScale;
    const pulse = 0.13 + Math.sin(now * 0.0022) * 0.025 + (anim.listenPulse + anim.speakPulse) * 0.06;
    const grad = ctx.createRadialGradient(cx, cy, 10, cx, cy, auraR);
    grad.addColorStop(0, `rgba(${palette.auraRgb}, ${pulse})`);
    grad.addColorStop(0.55, `rgba(${palette.auraRgb}, ${pulse * 0.38})`);
    grad.addColorStop(1, "rgba(0, 0, 0, 0)");

    ctx.save();
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(cx, cy, auraR, 0, Math.PI * 2);
    ctx.fill();

    // Marco visor sutil estilo robot LOOI con rotación suave (línea del óvalo actual)
    const visorRx = 275 * baseScale;
    const visorRy = 195 * baseScale;
    ctx.strokeStyle = `rgba(${palette.auraRgb}, ${0.14 + (anim.listenPulse + anim.speakPulse) * 0.16})`;
    ctx.lineWidth = Math.max(1.2, 1.8 * baseScale);
    ctx.setLineDash([14 * baseScale, 10 * baseScale]);
    ctx.lineDashOffset = -now * 0.015;
    ctx.beginPath();
    ctx.ellipse(cx, cy + 12 * baseScale, visorRx, visorRy, 0, 0, Math.PI * 2);
    ctx.stroke();

    // Arco exterior sólido continuo: Pomodoro real si hay timer activo, o línea sólida opcional de Vestimenta
    let solidArcProgress = 0;
    let solidArcColor = palette.eyeColor;
    if (activeTimer) {
      const remMs = Math.max(0, activeTimer.endsAtMs - Date.now());
      const totalMs = Math.max(1000, activeTimer.duration_seconds * 1000);
      if (remMs > 0) {
        solidArcProgress = Math.max(0.02, Math.min(1, 1 - remMs / totalMs));
        if (activeTimer.mode === "break") solidArcColor = "#6dffb8";
      }
    }
    if (solidArcProgress <= 0 && userFaceVisor === "solid") {
      solidArcProgress = Math.max(0.015, (now * 0.00008) % 1);
    }

    if (solidArcProgress > 0) {
      ctx.setLineDash([]);
      ctx.strokeStyle = solidArcColor;
      ctx.shadowColor = solidArcColor;
      ctx.shadowBlur = 16;
      ctx.lineCap = "round";
      ctx.lineWidth = Math.max(2.6, 3.6 * baseScale);
      ctx.beginPath();
      ctx.ellipse(
        cx,
        cy + 12 * baseScale,
        visorRx + 8 * baseScale,
        visorRy + 8 * baseScale,
        0,
        -Math.PI / 2,
        -Math.PI / 2 + Math.PI * 2 * solidArcProgress
      );
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawParticles(cx, cy, baseScale, now, dt, palette) {
    ctx.save();
    const speedMult =
      remote.state === "thinking" ? 2.4 : remote.state === "speaking" ? 1.8 : 0.7;

    for (const p of particles) {
      p.angle += p.speed * speedMult * dt;
      const radialWave = Math.sin(now * 0.0018 + p.phase) * 20 * baseScale;
      const speakExpand = anim.speakPulse * remote.level * 38 * baseScale;
      const r = (245 * p.radiusFactor) * baseScale + radialWave + speakExpand;

      const px = cx + Math.cos(p.angle) * r * 1.28;
      const py = cy + Math.sin(p.angle) * r * 0.88;
      const alpha = p.alpha * (0.65 + 0.35 * Math.sin(now * 0.003 + p.phase));

      ctx.fillStyle = `rgba(${palette.auraRgb}, ${alpha})`;
      ctx.shadowColor = palette.eyeColor;
      ctx.shadowBlur = 12;
      ctx.beginPath();
      ctx.arc(px, py, p.size * baseScale, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawRipples(cx, cy, baseScale, palette) {
    if (ripples.length === 0) return;
    ctx.save();
    for (const rip of ripples) {
      const r = (165 + rip.progress * 155 * rip.strength) * baseScale;
      const alpha = (1 - rip.progress) * 0.34 * rip.strength;
      ctx.strokeStyle = `rgba(${palette.auraRgb}, ${alpha})`;
      ctx.lineWidth = Math.max(1.2, (2.6 - rip.progress * 1.6) * baseScale);
      ctx.beginPath();
      ctx.ellipse(cx, cy, r * 1.26, r * 0.86, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawSideArcs(cx, cy, baseScale, now, palette) {
    const active = Math.max(anim.listenPulse, anim.speakPulse);
    if (active < 0.04) return;

    ctx.save();
    ctx.strokeStyle = palette.eyeColor;
    ctx.shadowColor = palette.eyeColor;
    ctx.shadowBlur = 16;
    ctx.lineCap = "round";

    const levelBoost = remote.level * 26 * baseScale;
    const baseDist = 235 * baseScale + levelBoost;
    const alpha = Math.min(0.7, active * (0.35 + remote.level * 0.55));

    for (let layer = 0; layer < 2; layer++) {
      const dist = baseDist + layer * 20 * baseScale;
      const arcSpan = (0.38 - layer * 0.1) + Math.sin(now * 0.01 + layer) * 0.04;
      ctx.globalAlpha = alpha * (1 - layer * 0.42);
      ctx.lineWidth = Math.max(2, (3.2 - layer) * baseScale);

      // Arco izquierdo
      ctx.beginPath();
      ctx.arc(cx - dist * 0.35, cy, dist * 0.72, Math.PI - arcSpan, Math.PI + arcSpan);
      ctx.stroke();

      // Arco derecho
      ctx.beginPath();
      ctx.arc(cx + dist * 0.35, cy, dist * 0.72, -arcSpan, arcSpan);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawRoundedEye(
    cx,
    cy,
    w,
    h,
    radius,
    blinkAmount,
    archAmount,
    glowScale,
    now,
    sideSign = -1,
    crescentAmount = 0,
    eyeColor = CYAN,
    lidTopOverride = null,
    eyeShape = "default"
  ) {
    ctx.save();
    ctx.translate(cx, cy);

    const effectiveH = Math.max(6, h * (1 - blinkAmount * 0.94));
    const r = Math.min(radius, w / 2, effectiveH / 2);

    ctx.shadowColor = eyeColor;
    ctx.shadowBlur = 32 * glowScale;

    // Corazón brillante para expresión "love"
    if (eyeShape === "love") {
      const beat = 1 + Math.sin(now * 0.01) * 0.07;
      const hw = w * 0.56 * beat;
      const hh = h * 0.46 * beat;
      ctx.fillStyle = eyeColor;
      ctx.beginPath();
      ctx.moveTo(0, hh * 0.92);
      ctx.bezierCurveTo(-hw * 1.15, hh * 0.2, -hw * 0.95, -hh * 0.95, 0, -hh * 0.34);
      ctx.bezierCurveTo(hw * 0.95, -hh * 0.95, hw * 1.15, hh * 0.2, 0, hh * 0.92);
      ctx.fill();
      ctx.fillStyle = "rgba(255, 255, 255, 0.36)";
      ctx.beginPath();
      ctx.ellipse(-hw * 0.34, -hh * 0.34, hw * 0.14, hh * 0.12, -0.45, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      return;
    }

    // Espiral giratoria para expresión "dizzy"
    if (eyeShape === "dizzy") {
      const rot = now * 0.008 * sideSign;
      const maxR = Math.min(w, h) * 0.46;
      ctx.strokeStyle = eyeColor;
      ctx.lineWidth = Math.max(6.5, w * 0.095);
      ctx.lineCap = "round";
      ctx.beginPath();
      const steps = 48;
      for (let i = 0; i <= steps; i++) {
        const frac = i / steps;
        const ang = rot + frac * Math.PI * 4.6;
        const rr = frac * maxR;
        const px = Math.cos(ang) * rr;
        const py = Math.sin(ang) * rr;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();
      ctx.restore();
      return;
    }

    // Modo arco feliz invertido (^ ^) o guiño asimétrico
    if (crescentAmount > 0.45 && blinkAmount < 0.5) {
      const arcW = w * 0.92;
      const arcH = effectiveH * 0.42 * crescentAmount;
      ctx.strokeStyle = eyeColor;
      ctx.lineCap = "round";
      ctx.lineWidth = Math.max(10, w * 0.16);
      ctx.beginPath();
      ctx.moveTo(-arcW / 2, arcH * 0.42);
      ctx.quadraticCurveTo(0, -arcH * 1.15, arcW / 2, arcH * 0.42);
      ctx.stroke();
      ctx.restore();
      return;
    }

    // Dibuja el ojo y sus recortes en buffer transparente para que el resplandor abrace la forma exacta
    eyeCtx.setTransform(1, 0, 0, 1, 0, 0);
    eyeCtx.clearRect(0, 0, eyeBuf.width, eyeBuf.height);
    eyeCtx.save();
    eyeCtx.translate(210, 210);
    eyeCtx.fillStyle = eyeColor;

    // Forma base del ojo redondeado tipo LOOI
    eyeCtx.beginPath();
    eyeCtx.roundRect(-w / 2, -effectiveH / 2, w, effectiveH, r);
    eyeCtx.fill();

    // Recorte y efectos internos dentro del ojo
    eyeCtx.save();
    eyeCtx.beginPath();
    eyeCtx.roundRect(-w / 2, -effectiveH / 2, w, effectiveH, r);
    eyeCtx.clip();

    // Brillo interior tipo cristal OLED que sigue levemente la mirada
    const specX = -w * 0.16 + anim.gazeX * 0.35;
    const specY = -effectiveH * 0.22 + anim.gazeY * 0.35;
    const grad = eyeCtx.createRadialGradient(
      specX,
      specY,
      w * 0.04,
      0,
      0,
      Math.max(w, effectiveH) * 0.78
    );
    grad.addColorStop(0, "rgba(255, 255, 255, 0.34)");
    grad.addColorStop(0.45, "rgba(0, 229, 255, 0.06)");
    grad.addColorStop(1, "rgba(0, 120, 165, 0.24)");
    eyeCtx.fillStyle = grad;
    eyeCtx.fillRect(-w / 2, -effectiveH / 2, w, effectiveH);

    // Reflejo especular nítido superior
    if (effectiveH > 30) {
      eyeCtx.fillStyle = "rgba(255, 255, 255, 0.42)";
      eyeCtx.beginPath();
      eyeCtx.ellipse(
        -w * 0.21 + anim.gazeX * 0.25,
        -effectiveH * 0.26 + anim.gazeY * 0.25,
        w * 0.11,
        Math.max(3, effectiveH * 0.075),
        -0.35,
        0,
        Math.PI * 2
      );
      eyeCtx.fill();
    }

    // Sutiles líneas de escaneo OLED
    eyeCtx.fillStyle = "rgba(0, 18, 28, 0.08)";
    for (let y = -effectiveH / 2; y < effectiveH / 2; y += 5) {
      eyeCtx.fillRect(-w / 2, y, w, 1.5);
    }

    // Barrido holográfico suave mientras piensa
    if (anim.thinkPulse > 0.05) {
      const scanY = ((now * 0.12) % (effectiveH + 40)) - effectiveH / 2 - 20;
      const scanGrad = eyeCtx.createLinearGradient(0, scanY - 16, 0, scanY + 16);
      scanGrad.addColorStop(0, "rgba(255, 255, 255, 0)");
      scanGrad.addColorStop(0.5, `rgba(255, 255, 255, ${0.32 * anim.thinkPulse})`);
      scanGrad.addColorStop(1, "rgba(255, 255, 255, 0)");
      eyeCtx.fillStyle = scanGrad;
      eyeCtx.fillRect(-w / 2, scanY - 16, w, 32);
    }

    // Estrella brillante interior para expresión "starry"
    if (eyeShape === "starry" && effectiveH > 32) {
      const starScale = 1 + Math.sin(now * 0.01) * 0.12;
      const starR = Math.min(w, effectiveH) * 0.28 * starScale;
      const sx = anim.gazeX * 0.35;
      const sy = anim.gazeY * 0.35;
      eyeCtx.save();
      eyeCtx.translate(sx, sy);
      eyeCtx.rotate(Math.sin(now * 0.003) * 0.18);
      eyeCtx.fillStyle = "#fff5a8";
      eyeCtx.beginPath();
      for (let i = 0; i < 8; i++) {
        const ang = (i * Math.PI) / 4;
        const rr = i % 2 === 0 ? starR : starR * 0.36;
        const px = Math.cos(ang) * rr;
        const py = Math.sin(ang) * rr;
        if (i === 0) eyeCtx.moveTo(px, py);
        else eyeCtx.lineTo(px, py);
      }
      eyeCtx.closePath();
      eyeCtx.fill();
      eyeCtx.restore();
    }

    eyeCtx.restore();

    // Recortes transparentes (párpado superior e inferior curvo) sin cajas negras sobre el aura
    eyeCtx.globalCompositeOperation = "destination-out";
    eyeCtx.fillStyle = "#000000";

    const actualLidTop = lidTopOverride !== null ? lidTopOverride : anim.lidTop;
    if ((actualLidTop > 0.02 || Math.abs(anim.lidSlant) > 0.02) && effectiveH > 20) {
      const baseCut = -effectiveH / 2 + effectiveH * actualLidTop;
      const slantDelta = effectiveH * 0.34 * anim.lidSlant;
      const leftDrop = sideSign < 0 ? baseCut - slantDelta * 0.55 : baseCut + slantDelta * 0.55;
      const rightDrop = sideSign < 0 ? baseCut + slantDelta * 0.55 : baseCut - slantDelta * 0.55;
      eyeCtx.beginPath();
      eyeCtx.moveTo(-w * 0.62, -effectiveH * 0.72);
      eyeCtx.lineTo(w * 0.62, -effectiveH * 0.72);
      eyeCtx.lineTo(w * 0.62, rightDrop);
      eyeCtx.lineTo(-w * 0.62, leftDrop);
      eyeCtx.closePath();
      eyeCtx.fill();
    }

    if (archAmount > 0.05 && effectiveH > 26) {
      const cutLift = archAmount * effectiveH * 0.28;
      eyeCtx.beginPath();
      eyeCtx.moveTo(-w * 0.6, effectiveH * 0.55);
      eyeCtx.quadraticCurveTo(0, effectiveH * 0.55 - cutLift * 1.9, w * 0.6, effectiveH * 0.55);
      eyeCtx.lineTo(w * 0.6, effectiveH * 0.82);
      eyeCtx.lineTo(-w * 0.6, effectiveH * 0.82);
      eyeCtx.closePath();
      eyeCtx.fill();
    }

    eyeCtx.restore();
    ctx.drawImage(eyeBuf, -210, -210);
    ctx.restore();
  }

  function drawExpressionAccents(leftEyeX, rightEyeX, eyeW, eyeH, eyeY, baseScale, now, palette, ovalCx, ovalCy) {
    const isLiveThink = remote.state === "thinking";
    const isLiveListen = remote.state === "listening";
    const hasTempExpr = (remote.state === "idle" || remote.state === "speaking") && now < emotionUntil;
    const expr = isLiveThink
      ? "thinking"
      : isLiveListen
        ? "listening"
        : hasTempExpr
          ? currentEmotion
          : "";
    if (!expr) return;
    const fade = isLiveThink || isLiveListen ? 1 : Math.min(1, (emotionUntil - now) / 700);
    if (fade <= 0.02) return;

    ctx.save();
    ctx.globalAlpha = fade;

    // 1. Risa de ojos: destellos y chispas amplias arriba
    if (expr === "laugh") {
      ctx.strokeStyle = "#8cff66";
      ctx.shadowColor = "#8cff66";
      ctx.shadowBlur = 14;
      ctx.lineWidth = Math.max(2.6, 3.2 * baseScale);
      ctx.lineCap = "round";
      const cy = eyeY - eyeH * 0.65;
      for (const sx of [leftEyeX - eyeW * 0.38, rightEyeX + eyeW * 0.38]) {
        for (let k = -1; k <= 1; k++) {
          const ang = -Math.PI / 2 + k * 0.48;
          ctx.beginPath();
          ctx.moveTo(sx + Math.cos(ang) * 10 * baseScale, cy + Math.sin(ang) * 10 * baseScale);
          ctx.lineTo(sx + Math.cos(ang) * 24 * baseScale, cy + Math.sin(ang) * 24 * baseScale);
          ctx.stroke();
        }
      }
      const midX = (leftEyeX + rightEyeX) / 2;
      const midY = eyeY - eyeH * 0.80;
      ctx.beginPath();
      ctx.moveTo(midX - 8 * baseScale, midY);
      ctx.lineTo(midX + 8 * baseScale, midY);
      ctx.moveTo(midX, midY - 8 * baseScale);
      ctx.lineTo(midX, midY + 8 * baseScale);
      ctx.stroke();
    }

    // 2. Complicidad: estrella brillante más grande arriba a la derecha
    if (expr === "complicit") {
      const sx = rightEyeX + eyeW * 0.82;
      const sy = eyeY - eyeH * 0.58;
      const rot = now * 0.0028;
      ctx.strokeStyle = "#8cff66";
      ctx.shadowColor = "#8cff66";
      ctx.shadowBlur = 16;
      ctx.lineWidth = Math.max(2.5, 3.0 * baseScale);
      for (let i = 0; i < 4; i++) {
        const a = rot + (i * Math.PI) / 4;
        const r = (i % 2 === 0 ? 17 : 11) * baseScale;
        ctx.beginPath();
        ctx.moveTo(sx - Math.cos(a) * r, sy - Math.sin(a) * r);
        ctx.lineTo(sx + Math.cos(a) * r, sy + Math.sin(a) * r);
        ctx.stroke();
      }
    }

    // 3. Seguro: rayos radiales bien marcados alrededor de los ojos
    if (expr === "confident") {
      ctx.strokeStyle = "#8cff66";
      ctx.shadowColor = "#8cff66";
      ctx.shadowBlur = 14;
      ctx.lineWidth = Math.max(2.4, 3.0 * baseScale);
      ctx.lineCap = "round";
      const midX = (leftEyeX + rightEyeX) / 2;
      for (let i = 0; i < 10; i++) {
        const a = Math.PI + (i / 9) * Math.PI;
        const rx = 200 * baseScale;
        const ry = 115 * baseScale;
        ctx.beginPath();
        ctx.moveTo(midX + Math.cos(a) * rx * 0.90, eyeY + Math.sin(a) * ry * 0.90);
        ctx.lineTo(midX + Math.cos(a) * rx * 1.07, eyeY + Math.sin(a) * ry * 1.07);
        ctx.stroke();
      }
    }

    // 4. Oops / Shock: gotita de sudor animada bien visible
    if (expr === "oops" || expr === "shock") {
      const bob = Math.sin(now * 0.009) * 4 * baseScale;
      const dx = rightEyeX + eyeW * 0.78;
      const dy = eyeY - eyeH * 0.30 + bob;
      ctx.fillStyle = "#9eff57";
      ctx.shadowColor = "#9eff57";
      ctx.shadowBlur = 16;
      ctx.beginPath();
      ctx.moveTo(dx, dy - 16 * baseScale);
      ctx.quadraticCurveTo(dx + 12 * baseScale, dy + 3 * baseScale, dx, dy + 14 * baseScale);
      ctx.quadraticCurveTo(dx - 12 * baseScale, dy + 3 * baseScale, dx, dy - 16 * baseScale);
      ctx.fill();
    }

    // 5. Vergüenza / Risa apenada: 4 líneas de rubor rosa/magenta brillante bajo ambos ojos
    if (expr === "shy") {
      ctx.strokeStyle = "#ff4f8b";
      ctx.shadowColor = "#ff4f8b";
      ctx.shadowBlur = 14;
      ctx.lineWidth = Math.max(3.0, 3.6 * baseScale);
      ctx.lineCap = "round";
      const y = eyeY + eyeH * 0.64;
      for (const cx of [leftEyeX, rightEyeX]) {
        for (let i = -1.5; i <= 1.5; i += 1) {
          const bx = cx + i * 12 * baseScale;
          ctx.beginPath();
          ctx.moveTo(bx - 6 * baseScale, y + 7 * baseScale);
          ctx.lineTo(bx + 6 * baseScale, y - 7 * baseScale);
          ctx.stroke();
        }
      }
    }

    // 6. Enfado: símbolo rojo grande de vena manga en esquina superior derecha
    if (expr === "angry") {
      const ax = rightEyeX + eyeW * 0.80;
      const ay = eyeY - eyeH * 0.56;
      const pulse = 1 + Math.sin(now * 0.016) * 0.16;
      const s = 13 * baseScale * pulse;
      ctx.strokeStyle = "#ff3b52";
      ctx.shadowColor = "#ff3b52";
      ctx.shadowBlur = 18;
      ctx.lineWidth = Math.max(3.0, 3.8 * baseScale);
      ctx.lineCap = "round";
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        ctx.beginPath();
        ctx.moveTo(ax + sx * s * 0.35, ay + sy * s);
        ctx.quadraticCurveTo(ax + sx * s * 0.25, ay + sy * s * 0.25, ax + sx * s, ay + sy * s * 0.35);
        ctx.stroke();
      }
    }

    // 7. Tristeza: lágrimas azules anchas y luminosas cayendo bajo ambos ojos
    if (expr === "sad") {
      const flow = (now * 0.07) % (40 * baseScale);
      ctx.fillStyle = "rgba(0, 175, 255, 0.90)";
      ctx.shadowColor = "#00b8ff";
      ctx.shadowBlur = 16;
      for (const cx of [leftEyeX - eyeW * 0.08, rightEyeX + eyeW * 0.08]) {
        const topY = eyeY + eyeH * 0.30;
        const streamW = 20 * baseScale;
        const streamH = 82 * baseScale;
        ctx.beginPath();
        ctx.roundRect(cx - streamW / 2, topY, streamW, streamH, 10 * baseScale);
        ctx.fill();
        ctx.fillStyle = "rgba(215, 248, 255, 0.70)";
        ctx.beginPath();
        ctx.arc(cx, topY + 12 * baseScale + flow, 5 * baseScale, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "rgba(0, 175, 255, 0.90)";
      }
    }

    // 8. Enamorado: corazoncitos flotantes suaves
    if (expr === "love") {
      ctx.fillStyle = "#ff70b8";
      ctx.shadowColor = "#ff70b8";
      ctx.shadowBlur = 14;
      for (let i = 0; i < 3; i++) {
        const cyc = (now * 0.00055 + i * 0.33) % 1;
        const side = i === 1 ? 0 : i === 0 ? -1 : 1;
        const hx = (leftEyeX + rightEyeX) / 2 + side * eyeW * 1.1 + Math.sin(cyc * 6) * 8 * baseScale;
        const hy = eyeY - eyeH * 0.45 - cyc * 65 * baseScale;
        const s = (9 - i * 1.2) * baseScale;
        ctx.save();
        ctx.globalAlpha = fade * Math.sin(cyc * Math.PI);
        ctx.translate(hx, hy);
        ctx.beginPath();
        ctx.moveTo(0, s * 0.8);
        ctx.bezierCurveTo(-s * 1.1, s * 0.1, -s * 0.9, -s * 0.9, 0, -s * 0.3);
        ctx.bezierCurveTo(s * 0.9, -s * 0.9, s * 1.1, s * 0.1, 0, s * 0.8);
        ctx.fill();
        ctx.restore();
      }
    }

    // 9. Deslumbrado (starry): destellos dorados alrededor
    if (expr === "starry") {
      ctx.strokeStyle = "#ffe66d";
      ctx.shadowColor = "#ffe66d";
      ctx.shadowBlur = 16;
      ctx.lineWidth = Math.max(2.2, 2.8 * baseScale);
      const pts = [
        [leftEyeX - eyeW * 0.78, eyeY - eyeH * 0.56],
        [rightEyeX + eyeW * 0.78, eyeY - eyeH * 0.56],
        [(leftEyeX + rightEyeX) / 2, eyeY - eyeH * 0.85],
      ];
      pts.forEach(([sx, sy], idx) => {
        const r = (10 + Math.sin(now * 0.012 + idx) * 4) * baseScale;
        ctx.beginPath();
        ctx.moveTo(sx - r, sy);
        ctx.lineTo(sx + r, sy);
        ctx.moveTo(sx, sy - r);
        ctx.lineTo(sx, sy + r);
        ctx.stroke();
      });
    }

    // 10. Mareado (dizzy): halo giratorio arriba de los ojos
    if (expr === "dizzy") {
      const midX = (leftEyeX + rightEyeX) / 2;
      const hy = eyeY - eyeH * 0.78;
      ctx.strokeStyle = "#7cf4ff";
      ctx.shadowColor = "#7cf4ff";
      ctx.shadowBlur = 12;
      ctx.lineWidth = Math.max(2, 2.4 * baseScale);
      for (let i = 0; i < 3; i++) {
        const ang = now * 0.005 + (i * Math.PI * 2) / 3;
        const px = midX + Math.cos(ang) * 58 * baseScale;
        const py = hy + Math.sin(ang) * 11 * baseScale;
        ctx.beginPath();
        ctx.arc(px, py, 4.5 * baseScale, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    // 11. Escéptico (skeptical): signo ? flotando junto al ojo derecho
    if (expr === "skeptical") {
      ctx.fillStyle = "#ffe66d";
      ctx.shadowColor = "#ffe66d";
      ctx.shadowBlur = 14;
      ctx.font = `800 ${Math.round(30 * baseScale)}px system-ui, sans-serif`;
      ctx.fillText("?", rightEyeX + eyeW * 0.72, eyeY - eyeH * 0.35 + Math.sin(now * 0.007) * 4 * baseScale);
    }

    // 12. Genial (cool): visor/gafas futuristas neón sobre ambos ojos
    if (expr === "cool") {
      const lensW = eyeW * 1.18;
      const lensH = eyeH * 0.62;
      const lensY = eyeY - lensH * 0.56;
      const midX = (leftEyeX + rightEyeX) / 2;
      ctx.strokeStyle = (palette && palette.eyeColor) || CYAN;
      ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
      ctx.shadowBlur = 18;
      ctx.lineWidth = Math.max(3, 3.6 * baseScale);
      ctx.fillStyle = "rgba(0, 14, 24, 0.76)";
      for (const lx of [leftEyeX, rightEyeX]) {
        ctx.beginPath();
        ctx.roundRect(lx - lensW / 2, lensY, lensW, lensH, 14 * baseScale);
        ctx.fill();
        ctx.stroke();
        // Reflejo diagonal en el cristal
        ctx.save();
        ctx.strokeStyle = "rgba(215, 252, 255, 0.55)";
        ctx.lineWidth = Math.max(2.5, 3.4 * baseScale);
        ctx.beginPath();
        ctx.moveTo(lx - lensW * 0.25, lensY + lensH * 0.18);
        ctx.lineTo(lx - lensW * 0.02, lensY + lensH * 0.82);
        ctx.stroke();
        ctx.restore();
      }
      // Puente del visor
      ctx.beginPath();
      ctx.moveTo(leftEyeX + lensW / 2, lensY + lensH * 0.32);
      ctx.lineTo(rightEyeX - lensW / 2, lensY + lensH * 0.32);
      ctx.stroke();
      // Destello lateral
      ctx.fillStyle = "#8cff66";
      ctx.beginPath();
      ctx.arc(midX + (rightEyeX - leftEyeX) * 0.82, lensY + 6 * baseScale, 4 * baseScale, 0, Math.PI * 2);
      ctx.fill();
    }

    // 13. Pensando (thinking): nubecita flotante fuera del óvalo con burbujas ascendentes y puntos
    if (expr === "thinking") {
      const accent = (palette && palette.eyeColor) || CYAN;
      const bob = Math.sin(now * 0.004) * 3.5 * baseScale;
      const ocx = typeof ovalCx === "number" ? ovalCx : (leftEyeX + rightEyeX) / 2;
      const ocy = typeof ovalCy === "number" ? ovalCy : eyeY + 6 * baseScale;
      const cloudX = ocx + 246 * baseScale;
      const cloudY = ocy - 154 * baseScale + bob;

      ctx.strokeStyle = accent;
      ctx.shadowColor = accent;
      ctx.shadowBlur = 14;
      ctx.lineWidth = Math.max(2, 2.5 * baseScale);
      ctx.fillStyle = "rgba(4, 12, 18, 0.94)";

      // Burbujas conectoras saliendo desde el interior del óvalo hacia afuera
      for (const [bx, by, br] of [
        [ocx + 184 * baseScale, ocy - 102 * baseScale + bob * 0.35, 4.2 * baseScale],
        [ocx + 209 * baseScale, ocy - 124 * baseScale + bob * 0.65, 6.6 * baseScale],
      ]) {
        ctx.beginPath();
        ctx.arc(bx, by, br, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }

      // Silueta mullida de la nube
      ctx.save();
      ctx.translate(cloudX, cloudY);
      ctx.scale(baseScale, baseScale);
      ctx.beginPath();
      ctx.moveTo(-22, 12);
      ctx.bezierCurveTo(-36, 12, -37, -7, -21, -8);
      ctx.bezierCurveTo(-18, -23, 5, -24, 11, -10);
      ctx.bezierCurveTo(28, -13, 35, 1, 24, 12);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // 3 puntitos pulsando dentro de la nube
      ctx.fillStyle = accent;
      for (let i = -1; i <= 1; i++) {
        const pulse = 0.35 + 0.65 * Math.max(0, Math.sin(now * 0.007 - i * 1.1));
        ctx.globalAlpha = fade * pulse;
        ctx.beginPath();
        ctx.arc(i * 10, 0, 2.6 + pulse * 0.9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    // 14. Escuchando (listening): ondas sonoras bien marcadas a ambos lados + receptores activos
    if (expr === "listening") {
      const accent = (palette && palette.eyeColor) || CYAN;
      const energy = Math.max(0.45, Math.min(1, remote.level * 1.4 + 0.52));
      ctx.strokeStyle = accent;
      ctx.fillStyle = accent;
      ctx.shadowColor = accent;
      ctx.shadowBlur = 16;
      ctx.lineCap = "round";

      for (const side of [-1, 1]) {
        const originX = side < 0 ? leftEyeX - eyeW * 0.56 : rightEyeX + eyeW * 0.56;
        // Nodo receptor activo
        ctx.globalAlpha = fade * 0.95;
        ctx.beginPath();
        ctx.arc(originX, eyeY, 4.2 * baseScale, 0, Math.PI * 2);
        ctx.fill();

        // 3 arcos de onda sonora pulsando hacia afuera
        for (let k = 0; k < 3; k++) {
          const wave = 0.32 + 0.68 * Math.max(0, Math.sin(now * 0.011 - k * 1.15));
          const rad = (13 + k * 10 + energy * 4) * baseScale;
          ctx.globalAlpha = fade * wave * (0.95 - k * 0.18);
          ctx.lineWidth = Math.max(2.2, (3.4 - k * 0.45) * baseScale);
          ctx.beginPath();
          if (side < 0) {
            ctx.arc(originX, eyeY, rad, Math.PI - 0.58, Math.PI + 0.58);
          } else {
            ctx.arc(originX, eyeY, rad, -0.58, 0.58);
          }
          ctx.stroke();
        }
      }
    }

    ctx.restore();
  }

  function drawIdleToy(w, h, baseScale, now, palette) {
    if (!idleToy || remote.state !== "idle") return;
    const elapsed = now - idleToy.startedAt;
    if (elapsed >= idleToy.durationMs) return;

    const cx = w / 2 + toyEyeNormX * 220 * baseScale;
    const cy = h / 2 - 12 * baseScale + toyEyeNormY * 140 * baseScale;
    ctx.save();
    if (idleToy.kind === "fly") {
      const wingFlap = Math.sin(now * 0.08) * 5 * baseScale;
      ctx.fillStyle = "#9eff57";
      ctx.shadowColor = "#9eff57";
      ctx.shadowBlur = 14;
      ctx.fillRect(cx - 4 * baseScale, cy - 3 * baseScale, 8 * baseScale, 6 * baseScale);
      ctx.fillStyle = "rgba(200, 255, 255, 0.85)";
      ctx.fillRect(cx - 7 * baseScale, cy - 7 * baseScale + wingFlap * 0.3, 5 * baseScale, 4 * baseScale);
      ctx.fillRect(cx + 2 * baseScale, cy - 7 * baseScale - wingFlap * 0.3, 5 * baseScale, 4 * baseScale);
    } else {
      const r = 11 * baseScale;
      ctx.fillStyle = (palette && palette.eyeColor) || CYAN;
      ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(255, 255, 255, 0.65)";
      ctx.beginPath();
      ctx.arc(cx - r * 0.3, cy - r * 0.3, r * 0.28, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawCheekAccents(leftEyeX, rightEyeX, eyeY, baseScale, palette) {
    if (anim.cheekGlow < 0.04) return;
    ctx.save();
    const y = eyeY + 86 * baseScale;
    const offset = 38 * baseScale;
    ctx.strokeStyle = (palette && palette.eyeColor) || CYAN;
    ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
    ctx.shadowBlur = 12;
    ctx.lineCap = "round";
    ctx.lineWidth = Math.max(2.2, 3.0 * baseScale);
    ctx.globalAlpha = Math.max(0.32, anim.cheekGlow * 0.75);

    for (const cx of [leftEyeX - offset, rightEyeX + offset]) {
      for (let i = -1; i <= 1; i += 2) {
        ctx.beginPath();
        ctx.moveTo(cx + i * 7 * baseScale - 4 * baseScale, y + 4 * baseScale);
        ctx.lineTo(cx + i * 7 * baseScale + 2 * baseScale, y - 4 * baseScale);
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function drawThinkingDots(cx, cy, baseScale, now, palette) {
    if (anim.thinkPulse < 0.04) return;
    ctx.save();
    ctx.fillStyle = (palette && palette.eyeColor) || CYAN;
    ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
    ctx.shadowBlur = 14;
    const spacing = 18 * baseScale;

    for (let i = -1; i <= 1; i++) {
      const bounce = Math.sin(now * 0.009 - i * 0.9);
      const r = (3.5 + Math.max(0, bounce) * 2.5) * baseScale;
      ctx.globalAlpha = anim.thinkPulse * (0.4 + Math.max(0, bounce) * 0.6);
      ctx.beginPath();
      ctx.arc(cx + i * spacing, cy - Math.max(0, bounce) * 5 * baseScale, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawListeningIndicator(cx, cy, baseScale, now, palette) {
    if (anim.listenPulse < 0.03) return;
    ctx.save();
    const alpha = Math.min(0.9, anim.listenPulse * 0.9);
    const barCount = 7;
    const spacing = 11 * baseScale;
    const startX = cx - ((barCount - 1) * spacing) / 2;

    ctx.fillStyle = (palette && palette.eyeColor) || CYAN;
    ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
    ctx.shadowBlur = 14;
    ctx.globalAlpha = alpha;

    for (let i = 0; i < barCount; i++) {
      const distCenter = 1 - Math.abs(i - (barCount - 1) / 2) / 3.5;
      const wave = 0.35 + 0.65 * Math.abs(Math.sin(now * 0.01 + i * 0.85));
      const energy = Math.max(remote.level, anim.listenPulse * 0.72);
      const amp = (4 + energy * 22 * wave * distCenter) * baseScale;
      const bx = startX + i * spacing;
      ctx.beginPath();
      ctx.roundRect(bx - 2.1 * baseScale, cy - amp / 2, 4.2 * baseScale, amp, 3);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawMouth(cx, cy, baseScale, palette) {
    ctx.save();
    ctx.translate(cx, cy);
    const strokeCol = (palette && palette.eyeColor) || CYAN;
    ctx.strokeStyle = strokeCol;
    ctx.fillStyle = strokeCol;
    ctx.shadowColor = strokeCol;
    ctx.shadowBlur = 20 * anim.glow;
    ctx.lineCap = "round";

    const mouthW = (46 + anim.mouthOpen * 20) * baseScale;
    const openH = anim.mouthOpen * 30 * baseScale;

    if (openH < 4) {
      const curve = anim.mouthSmile * 14 * baseScale;
      ctx.lineWidth = Math.max(4, 5.2 * baseScale);
      ctx.beginPath();
      ctx.moveTo(-mouthW / 2, 0);
      ctx.quadraticCurveTo(0, curve, mouthW / 2, 0);
      ctx.stroke();
    } else {
      const pillH = Math.max(7 * baseScale, openH);
      const r = Math.min(mouthW / 2, pillH / 2);
      ctx.beginPath();
      ctx.roundRect(-mouthW / 2, -pillH / 2 + 4 * baseScale, mouthW, pillH, r);
      ctx.fill();
    }

    ctx.restore();
  }

  function drawConfettiAndSpark(cx, cy, eyeW, eyeH, baseScale, now, dt, palette) {
    // Partículas de celebración
    if (confettiParticles.length > 0) {
      ctx.save();
      for (let i = confettiParticles.length - 1; i >= 0; i--) {
        const p = confettiParticles[i];
        p.life += dt;
        if (p.life >= p.maxLife) {
          confettiParticles.splice(i, 1);
          continue;
        }
        p.vy += 260 * dt;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.rot += p.vrot * dt;
        const alpha = Math.max(0, 1 - p.life / p.maxLife);
        ctx.save();
        ctx.translate(cx + p.x * baseScale, cy + p.y * baseScale);
        ctx.rotate(p.rot);
        ctx.globalAlpha = alpha;
        ctx.fillStyle = p.color;
        ctx.shadowColor = p.color;
        ctx.shadowBlur = 10;
        ctx.fillRect(-p.size * baseScale * 0.6, -p.size * baseScale * 0.35, p.size * baseScale * 1.2, p.size * baseScale * 0.7);
        ctx.restore();
      }
      ctx.restore();
    }

    // Destello "idea" al terminar de pensar o despertar
    if (activeMotion && activeMotion.kind === "idea") {
      const p = (now - activeMotion.startedAt) / activeMotion.durationMs;
      if (p >= 0 && p <= 1) {
        const alpha = Math.sin(p * Math.PI);
        const ix = cx;
        const iy = cy - eyeH * 0.92 - p * 18 * baseScale;
        ctx.save();
        ctx.globalAlpha = alpha;
        ctx.strokeStyle = "#ffe66d";
        ctx.shadowColor = "#ffe66d";
        ctx.shadowBlur = 18;
        ctx.lineWidth = Math.max(2.4, 3.0 * baseScale);
        ctx.lineCap = "round";
        for (let k = -2; k <= 2; k++) {
          const ang = -Math.PI / 2 + k * 0.42;
          ctx.beginPath();
          ctx.moveTo(ix + Math.cos(ang) * 8 * baseScale, iy + Math.sin(ang) * 8 * baseScale);
          ctx.lineTo(ix + Math.cos(ang) * 20 * baseScale, iy + Math.sin(ang) * 20 * baseScale);
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    // Letras flotantes Zzz en modo sueño
    if (anim.sleepy > 0.2) {
      ctx.save();
      const sleepCol = shiftColorBrightness((palette && palette.eyeColor) || CYAN, 45);
      ctx.fillStyle = sleepCol;
      ctx.shadowColor = (palette && palette.eyeColor) || CYAN;
      ctx.shadowBlur = 12;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      for (let i = 0; i < 3; i++) {
        const cycle = ((now * 0.00045 + i * 0.33) % 1);
        const zx = cx + (150 + i * 16 + Math.sin(cycle * 6) * 8) * baseScale;
        const zy = cy - (35 + cycle * 95) * baseScale;
        const alpha = anim.sleepy * Math.sin(cycle * Math.PI) * 0.85;
        ctx.globalAlpha = Math.max(0, alpha);
        ctx.font = `700 ${Math.round((16 + i * 4) * baseScale)}px system-ui, sans-serif`;
        ctx.fillText("Z", zx, zy);
      }
      ctx.restore();
    }
  }

  function drawHat(cx, ovalTopY, baseScale, now, palette) {
    const hat = userFaceHat || DEFAULT_FACE_HAT;
    if (!hat || hat === "none") return;

    const accent = (palette && palette.eyeColor) || CYAN;
    const bright = shiftColorBrightness(accent, 48);
    const darkFill = "rgba(4, 12, 18, 0.96)";

    ctx.save();
    ctx.translate(cx, ovalTopY);
    ctx.scale(baseScale, baseScale);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.strokeStyle = accent;
    ctx.shadowColor = accent;
    ctx.shadowBlur = 16 * Math.max(0.8, anim.glow);
    ctx.lineWidth = 3.2;

    if (hat === "cap") {
      ctx.rotate(-0.07);
      // Copa redondeada
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-64, 0);
      ctx.bezierCurveTo(-64, -56, 56, -56, 58, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Costura central y botón superior
      ctx.save();
      ctx.globalAlpha = 0.45;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(-4, -44);
      ctx.quadraticCurveTo(10, -24, 12, -2);
      ctx.stroke();
      ctx.restore();

      ctx.fillStyle = bright;
      ctx.beginPath();
      ctx.arc(-4, -48, 5, 0, Math.PI * 2);
      ctx.fill();

      // Emblema frontal sutil
      ctx.fillStyle = accent;
      ctx.beginPath();
      ctx.arc(22, -18, 4.2, 0, Math.PI * 2);
      ctx.fill();

      // Visera aerodinámica hacia la derecha
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-50, 2);
      ctx.quadraticCurveTo(28, -12, 102, 8);
      ctx.quadraticCurveTo(64, 16, -24, 7);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else if (hat === "tophat") {
      // Copa alta elegante
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-50, -4);
      ctx.lineTo(-58, -94);
      ctx.quadraticCurveTo(0, -104, 58, -94);
      ctx.lineTo(50, -4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Banda luminosa
      ctx.fillStyle = bright;
      ctx.globalAlpha = 0.36;
      ctx.fillRect(-50, -20, 100, 13);
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.moveTo(-51, -20);
      ctx.lineTo(51, -20);
      ctx.stroke();

      // Ala curva
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-88, -3);
      ctx.quadraticCurveTo(-48, 7, 0, 5);
      ctx.quadraticCurveTo(48, 7, 88, -3);
      ctx.quadraticCurveTo(62, -9, 0, -7);
      ctx.quadraticCurveTo(-62, -9, -88, -3);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else if (hat === "beanie") {
      // Pompón superior
      ctx.fillStyle = bright;
      ctx.beginPath();
      ctx.arc(0, -74, 11, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Gorro tejido
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-64, -10);
      ctx.bezierCurveTo(-66, -78, 66, -78, 64, -10);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Doblez acanalado
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.roundRect(-70, -18, 140, 24, 12);
      ctx.fill();
      ctx.stroke();

      ctx.save();
      ctx.globalAlpha = 0.55;
      ctx.lineWidth = 2.2;
      for (let x = -48; x <= 48; x += 24) {
        ctx.beginPath();
        ctx.moveTo(x, -15);
        ctx.lineTo(x, 3);
        ctx.stroke();
      }
      ctx.restore();
    } else if (hat === "crown") {
      const pulse = 0.92 + Math.sin(now * 0.005) * 0.08;
      ctx.scale(pulse, pulse);
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-62, 0);
      ctx.lineTo(-70, -58);
      ctx.lineTo(-32, -28);
      ctx.lineTo(0, -76);
      ctx.lineTo(32, -28);
      ctx.lineTo(70, -58);
      ctx.lineTo(62, 0);
      ctx.quadraticCurveTo(0, 7, -62, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Joyas brillantes en las puntas
      const gemCol = "#ffe066";
      ctx.fillStyle = gemCol;
      ctx.shadowColor = gemCol;
      for (const [gx, gy, gr] of [[-70, -61, 5.5], [0, -80, 6.5], [70, -61, 5.5]]) {
        ctx.beginPath();
        ctx.arc(gx, gy, gr, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (hat === "wizard") {
      // Cono curvo de mago
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-54, -4);
      ctx.quadraticCurveTo(-22, -74, 34, -108);
      ctx.quadraticCurveTo(18, -62, 54, -4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Banda mágica y estrellita
      ctx.fillStyle = "#ffe066";
      ctx.shadowColor = "#ffe066";
      const sx = -2;
      const sy = -42;
      ctx.beginPath();
      for (let i = 0; i < 8; i++) {
        const ang = (i * Math.PI) / 4 + now * 0.0012;
        const r = i % 2 === 0 ? 9.5 : 4;
        const px = sx + Math.cos(ang) * r;
        const py = sy + Math.sin(ang) * r;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fill();

      // Ala ancha ondulada
      ctx.shadowColor = accent;
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-94, -2);
      ctx.quadraticCurveTo(-40, 10, 0, 7);
      ctx.quadraticCurveTo(46, 10, 94, -2);
      ctx.quadraticCurveTo(50, -10, 0, -8);
      ctx.quadraticCurveTo(-50, -10, -94, -2);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else if (hat === "cowboy") {
      // Copa con hendidura clásica
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-48, -4);
      ctx.lineTo(-42, -56);
      ctx.quadraticCurveTo(-26, -74, 0, -54);
      ctx.quadraticCurveTo(26, -74, 42, -56);
      ctx.lineTo(48, -4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Cinta vaquera
      ctx.beginPath();
      ctx.moveTo(-47, -15);
      ctx.lineTo(47, -15);
      ctx.stroke();

      // Ala levantada a los lados
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-98, -22);
      ctx.quadraticCurveTo(-70, 12, 0, 6);
      ctx.quadraticCurveTo(70, 12, 98, -22);
      ctx.quadraticCurveTo(74, -4, 0, -6);
      ctx.quadraticCurveTo(-74, -4, -98, -22);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else if (hat === "beret") {
      ctx.rotate(-0.14);
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-64, 0);
      ctx.bezierCurveTo(-84, -46, 26, -64, 78, -24);
      ctx.bezierCurveTo(86, -6, 62, 4, -64, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Rabito superior
      ctx.beginPath();
      ctx.moveTo(-4, -44);
      ctx.quadraticCurveTo(0, -58, 9, -60);
      ctx.stroke();
    } else if (hat === "party") {
      ctx.rotate(0.11);
      // Cono festivo
      ctx.fillStyle = darkFill;
      ctx.beginPath();
      ctx.moveTo(-44, 0);
      ctx.lineTo(0, -88);
      ctx.lineTo(44, 0);
      ctx.quadraticCurveTo(0, 8, -44, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Franjas decorativas
      ctx.save();
      ctx.globalAlpha = 0.65;
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(-28, -26);
      ctx.quadraticCurveTo(0, -18, 28, -26);
      ctx.moveTo(-16, -52);
      ctx.quadraticCurveTo(0, -46, 16, -52);
      ctx.stroke();
      ctx.restore();

      // Pompón superior brillante
      const popCol = "#ff70b8";
      ctx.fillStyle = popCol;
      ctx.shadowColor = popCol;
      ctx.beginPath();
      ctx.arc(0, -90, 9.5, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.restore();
  }

  function drawMustache(mouthX, mouthY, baseScale, now, palette) {
    const mustache = userFaceMustache || DEFAULT_FACE_MUSTACHE;
    if (!mustache || mustache === "none") return;

    const accent = (palette && palette.eyeColor) || CYAN;
    const bright = shiftColorBrightness(accent, 42);
    const darkFill = "rgba(4, 12, 18, 0.94)";
    const liftY = mouthY - (22 + anim.mouthOpen * 6) * baseScale;
    const wiggle = remote.state === "speaking" ? Math.sin(now * 0.025) * 0.04 : 0;

    ctx.save();
    ctx.translate(mouthX, liftY);
    ctx.scale(baseScale, baseScale);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.strokeStyle = accent;
    ctx.shadowColor = accent;
    ctx.shadowBlur = 14 * Math.max(0.8, anim.glow);
    ctx.lineWidth = 2.8;

    const drawMirrored = (drawHalf) => {
      for (const side of [-1, 1]) {
        ctx.save();
        ctx.scale(side, 1);
        ctx.rotate(wiggle);
        drawHalf();
        ctx.restore();
      }
    };

    if (mustache === "handlebar") {
      ctx.fillStyle = darkFill;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(0, -6);
        ctx.bezierCurveTo(18, -14, 38, -2, 52, -4);
        ctx.bezierCurveTo(64, -5, 68, -16, 58, -18);
        ctx.bezierCurveTo(51, -19, 50, -10, 56, -11);
        ctx.bezierCurveTo(60, 2, 46, 11, 24, 7);
        ctx.quadraticCurveTo(10, 4, 0, 2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });
    } else if (mustache === "classic") {
      ctx.fillStyle = darkFill;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(0, -7);
        ctx.quadraticCurveTo(22, -11, 52, 8);
        ctx.quadraticCurveTo(28, 12, 0, 3);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });
    } else if (mustache === "walrus") {
      ctx.fillStyle = darkFill;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(0, -8);
        ctx.bezierCurveTo(24, -14, 54, -2, 58, 18);
        ctx.quadraticCurveTo(40, 22, 24, 12);
        ctx.quadraticCurveTo(12, 7, 0, 4);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });
    } else if (mustache === "pencil") {
      ctx.lineWidth = 3.2;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(4, -2);
        ctx.quadraticCurveTo(22, -10, 46, 1);
        ctx.stroke();
      });
    } else if (mustache === "imperial") {
      ctx.fillStyle = darkFill;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(0, -8);
        ctx.bezierCurveTo(18, -15, 36, 4, 54, -2);
        ctx.quadraticCurveTo(70, -8, 66, -22);
        ctx.quadraticCurveTo(54, -8, 36, 11);
        ctx.quadraticCurveTo(16, 10, 0, 3);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });
    } else if (mustache === "dali") {
      ctx.lineWidth = 3.0;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(3, 0);
        ctx.bezierCurveTo(24, 2, 46, -8, 56, -32);
        ctx.stroke();
        ctx.fillStyle = bright;
        ctx.beginPath();
        ctx.arc(56, -33, 2.5, 0, Math.PI * 2);
        ctx.fill();
      });
    } else if (mustache === "viking") {
      ctx.fillStyle = darkFill;
      drawMirrored(() => {
        ctx.beginPath();
        ctx.moveTo(0, -8);
        ctx.quadraticCurveTo(30, -10, 46, 8);
        ctx.lineTo(44, 28);
        ctx.lineTo(31, 22);
        ctx.lineTo(29, 7);
        ctx.quadraticCurveTo(16, 4, 0, 3);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      });
    } else if (mustache === "cat") {
      ctx.lineWidth = 2.6;
      drawMirrored(() => {
        for (const [y0, y1] of [[-12, -18], [-4, -4], [4, 10]]) {
          ctx.beginPath();
          ctx.moveTo(42, y0);
          ctx.quadraticCurveTo(64, (y0 + y1) / 2 - 2, 86, y1);
          ctx.stroke();
        }
      });
    }

    ctx.restore();
  }

  function render(now) {
    const dt = Math.min(0.05, (now - lastTime) / 1000);
    lastTime = now;

    updateOrganicTimers(now, dt);
    updateTargets(now, dt);

    const w = (window.visualViewport && window.visualViewport.width) || window.innerWidth;
    const h = (window.visualViewport && window.visualViewport.height) || window.innerHeight;
    const palette = resolveFacePalette(now);
    measureSafeBounds(false);

    // Fondo negro puro (#000000)
    ctx.fillStyle = BG;
    ctx.fillRect(0, 0, w, h);

    // Escala garantizada para que el óvalo completo (incluyendo sombrero arriba del óvalo y arco Pomodoro) quepa íntegro
    const availW = Math.max(180, w - 32);
    const availH = Math.max(140, safeBottomBound - safeTopBound - 16);
    const hasHat = Boolean(userFaceHat && userFaceHat !== "none");
    const frameH = hasHat ? 545 : 448;
    const targetScale = Math.max(0.28, Math.min(1.7, Math.min(availW / 616, availH / frameH)));
    const targetCenterY = (safeTopBound + safeBottomBound) / 2 + (hasHat ? 36 : -12) * targetScale;

    if (!smoothBaseScale) {
      smoothBaseScale = targetScale;
      smoothCenterY = targetCenterY;
    } else {
      smoothBaseScale = lerp(smoothBaseScale, targetScale, dt * 10);
      smoothCenterY = lerp(smoothCenterY, targetCenterY, dt * 10);
    }

    const baseScale = smoothBaseScale;
    const centerX = w / 2;
    const centerY = smoothCenterY;

    drawAmbientAura(centerX, centerY, baseScale, now, palette);
    drawParticles(centerX, centerY, baseScale, now, dt, palette);
    drawRipples(centerX, centerY, baseScale, palette);
    drawSideArcs(centerX, centerY, baseScale, now, palette);

    ctx.save();
    ctx.translate(centerX + anim.motionX * baseScale, centerY + anim.motionY * baseScale);
    ctx.rotate(anim.tilt);
    ctx.translate(-centerX, -centerY);

    const eyeW = 108 * baseScale * anim.eyeScaleX;
    const eyeH = 132 * baseScale * anim.eyeScaleY;
    const eyeRadius = 44 * baseScale;
    const eyeOffsetX = 92 * baseScale;

    const faceCenterX = centerX + anim.gazeX * baseScale;
    const faceCenterY = centerY - 6 * baseScale + anim.gazeY * baseScale;
    const leftEyeX = faceCenterX - eyeOffsetX;
    const rightEyeX = faceCenterX + eyeOffsetX;
    const activeExprShape =
      (remote.state === "idle" || remote.state === "speaking") && now < emotionUntil
        ? currentEmotion
        : "default";
    const lidTopL = Math.max(0, anim.lidTop + anim.lidAsym);
    const lidTopR = Math.max(0, anim.lidTop - anim.lidAsym);

    drawRoundedEye(
      leftEyeX,
      faceCenterY,
      eyeW,
      eyeH * (1 - anim.eyeAsym * 0.45),
      eyeRadius,
      anim.blinkL,
      anim.eyeArch,
      anim.glow,
      now,
      -1,
      anim.crescentL,
      palette.eyeColor,
      lidTopL,
      activeExprShape
    );

    drawRoundedEye(
      rightEyeX,
      faceCenterY,
      eyeW,
      eyeH * (1 + anim.eyeAsym * 0.5),
      eyeRadius,
      anim.blinkR,
      anim.eyeArch,
      anim.glow,
      now,
      1,
      anim.crescentR,
      palette.eyeColor,
      lidTopR,
      activeExprShape
    );

    drawCheekAccents(leftEyeX, rightEyeX, faceCenterY, baseScale, palette);
    drawExpressionAccents(leftEyeX, rightEyeX, eyeW, eyeH, faceCenterY, baseScale, now, palette, centerX, centerY);
    drawHat(
      centerX + anim.gazeX * 0.35 * baseScale,
      centerY - 178 * baseScale + anim.gazeY * 0.2 * baseScale,
      baseScale,
      now,
      palette
    );

    const mouthX = centerX + anim.gazeX * 0.45 * baseScale;
    const mouthY = centerY + 120 * baseScale + anim.gazeY * 0.35 * baseScale;
    drawMouth(mouthX, mouthY, baseScale, palette);
    drawMustache(mouthX, mouthY, baseScale, now, palette);

    ctx.restore();

    drawConfettiAndSpark(centerX, centerY, eyeW, eyeH, baseScale, now, dt, palette);
    drawIdleToy(w, h, baseScale, now, palette);
    drawListeningIndicator(centerX, mouthY + 42 * baseScale, baseScale, now, palette);
    drawThinkingDots(centerX, mouthY + 38 * baseScale, baseScale, now, palette);

    requestAnimationFrame(render);
  }

  window.addEventListener("pointermove", (event) => {
    if (
      !currentUser ||
      !authOverlay.classList.contains("hidden") ||
      !profileOverlay.classList.contains("hidden") ||
      (hoyOverlay && !hoyOverlay.classList.contains("hidden")) ||
      (gesturesOverlay && !gesturesOverlay.classList.contains("hidden"))
    ) {
      return;
    }
    const w = Math.max(1, window.innerWidth);
    const h = Math.max(1, window.innerHeight);
    pointerNormX = Math.max(-1, Math.min(1, (event.clientX - w / 2) / (w * 0.35)));
    pointerNormY = Math.max(-1, Math.min(1, (event.clientY - h / 2) / (h * 0.35)));
    const now = performance.now();
    pointerFollowUntil = now + 4200;
    markUserInteraction(true);

    // Caricia rápida horizontal en zona superior de ojos -> reacción tierna (sin interferir con clics)
    const inEyeZone = Math.abs(event.clientX - w / 2) < w * 0.28 && event.clientY > h * 0.18 && event.clientY < h * 0.62;
    if (inEyeZone && remote.state === "idle" && now >= petCooldownUntil) {
      const dx = event.clientX - petLastX;
      if (Math.abs(dx) > 14) {
        const dir = dx > 0 ? 1 : -1;
        if (now - petWindowStart > 900) {
          petWindowStart = now;
          petSwipes = 0;
        }
        if (dir !== petLastDir) {
          petSwipes += 1;
          petLastDir = dir;
        }
        petLastX = event.clientX;
        if (petSwipes >= 4) {
          petSwipes = 0;
          petCooldownUntil = now + 4500;
          idleToy = null;
          setEmotionHint("shy", 3200);
          triggerMotion("nod", 600);
          spawnRipple(1.1);
        }
      }
    }
  });

  window.addEventListener("pointerdown", () => {
    if (!currentUser) return;
    markUserInteraction(true);
    unlockAudioContext();
    if (wakeNeedsPermission && wakeEnabled) {
      wakeNeedsPermission = false;
    }
    if (pendingGreetingAudio && remote.audioMode === "browser") {
      const pending = pendingGreetingAudio;
      pendingGreetingAudio = null;
      suppressNextClickUntil = performance.now() + 450;
      playBrowserAudio(pending.audioB64, pending.turnId, false, pending.text);
    } else {
      syncWakeWordState();
    }
  }, { capture: true });

  applyThemeColor(userFaceColor, true);
  applyThemeHat(userFaceHat, true);
  applyThemeMustache(userFaceMustache, true);
  applyThemeVisor(userFaceVisor, true);
  bootstrapAuth();
  requestAnimationFrame(render);
})();
