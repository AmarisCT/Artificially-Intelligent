/* Reader accounts for Artificially Intelligent.
   Email + password sign-up (the email is the login), optional newsletter consent,
   Reading Desk sync, and private notes on essay paragraphs.
   Stays completely hidden until accounts/config.json holds a Supabase URL and public (anon) key.
   Uses globals from the main page script: esc, $, $$, go, route, VIEWS, TITLES, DESK, ARTICLES. */
(function () {
  "use strict";
  var SB_VERSION = "2.45.4";
  var DESK_KEY = "ai_desk_v1";
  var cfg = null, sb = null, loading = null;
  var user = null, notes = [], profile = null, recovery = false, linkReturn = false, deskReady = false, pendingPush = false;
  var state = { mode: "signup", msg: "", ok: false, busy: false };

  /* ---------- helpers ---------- */
  var enabled = function () { return !!(cfg && cfg.url && cfg.anonKey && /^https:\/\//.test(cfg.url)); };
  var uidKey = function (k) { return k + "_" + (user ? user.id : "anon"); };
  function say(msg, ok) { state.msg = msg; state.ok = !!ok; var m = document.getElementById("acct-msg"); if (m) { m.textContent = msg; m.className = "msg " + (msg ? (ok ? "ok" : "err") : ""); } }
  function hasStoredSession() { try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (/^sb-.*-auth-token$/.test(k)) return true; } } catch (e) {} return false; }
  function onAccount() { return location.hash === "#account"; }
  function rerender() { if (onAccount()) route(true); }

  function loadClient() {
    if (sb) return Promise.resolve(sb);
    if (loading) return loading;
    loading = import("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@" + SB_VERSION + "/+esm").then(function (m) {
      sb = m.createClient(cfg.url, cfg.anonKey, { auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
      sb.auth.onAuthStateChange(function (event, session) {
        // Do not call Supabase from inside this callback synchronously; defer.
        setTimeout(function () { handleAuth(event, session); }, 0);
      });
      return sb;
    }).catch(function (e) { loading = null; throw e; });
    return loading;
  }

  /* ---------- auth state ---------- */
  function setButton() {
    var b = document.getElementById("acct-btn"); if (!b) return;
    b.hidden = !enabled();
    b.textContent = user ? "Account" : "Sign in";
  }
  function handleAuth(event, session) {
    var prev = user;
    user = session && session.user ? session.user : null;
    if (event === "PASSWORD_RECOVERY") { recovery = true; go("account"); }
    setButton();
    if (user && (!prev || prev.id !== user.id)) {
      if (linkReturn) { linkReturn = false; try { history.replaceState(null, "", location.pathname + location.hash); } catch (e) {} if (!recovery) go("account"); }
      deskReady = false;
      Promise.all([syncDeskDown(), loadNotes(), loadProfile()]).catch(function () {}).then(function () { deskReady = true; if (pendingPush) { pendingPush = false; pushDesk(true); } rerender(); decorateIfReading(); });
    } else if (!user && prev) {
      deskReady = false; pendingPush = false; try { localStorage.removeItem('ai_desk_synced_' + prev.id); } catch (e) {} clearLocalPrivate(); notes = []; profile = null; decorateIfReading(); rerender();
    }
  }
  function clearLocalPrivate() {
    DESK.items = []; DESK.last = null;
    try { localStorage.removeItem(DESK_KEY); } catch (e) {}
  }

  /* ---------- Reading Desk sync (whole-desk, last write wins) ---------- */
  var pushTimer = null;
  function localDesk() { return { items: DESK.items, last: DESK.last }; }
  function writeLocalDesk() { try { localStorage.setItem(DESK_KEY, JSON.stringify(localDesk())); } catch (e) {} }
  function mergeItems(a, b) {
    var out = a.slice();
    b.forEach(function (x) { if (!out.some(function (y) { return y.k === x.k; })) out.push(x); });
    return out;
  }
  function syncDeskDown() {
    if (!sb || !user) return Promise.resolve();
    var uid = user.id;
    return sb.from("desk").select("data,updated_at").eq("user_id", uid).maybeSingle().then(function (r) {
      if (r.error || !user || user.id !== uid) return;
      var synced = null; try { synced = localStorage.getItem(uidKey("ai_desk_synced")); } catch (e) {}
      var remote = r.data && r.data.data && Array.isArray(r.data.data.items) ? r.data.data : null;
      var localHas = DESK.items.length > 0;
      if (!remote) { if (localHas) pushDesk(true); return; }
      var remoteNewer = !synced || new Date(r.data.updated_at) > new Date(synced);
      if (!synced && localHas) { // first sign-in on a device that already has saved items: keep both
        DESK.items = mergeItems(DESK.items, remote.items.filter(function (x) { return x && typeof x.k === "string"; }));
        if (!DESK.last && typeof remote.last === "string") DESK.last = remote.last;
        writeLocalDesk(); pushDesk(true);
      } else if (remoteNewer) {
        DESK.items = remote.items.filter(function (x) { return x && typeof x.k === "string"; });
        DESK.last = typeof remote.last === "string" ? remote.last : null;
        writeLocalDesk();
        try { localStorage.setItem(uidKey("ai_desk_synced"), r.data.updated_at); } catch (e) {}
      }
    });
  }
  function pushDesk(now) {
    if (!sb || !user) return;
    if (!deskReady && !now) { pendingPush = true; return; }
    clearTimeout(pushTimer);
    var go_ = function () {
      if (!user) return;
      var ts = new Date().toISOString();
      sb.from("desk").upsert({ user_id: user.id, data: localDesk(), updated_at: ts }).then(function (r) {
        if (!r.error) { try { localStorage.setItem(uidKey("ai_desk_synced"), ts); } catch (e) {} }
      });
    };
    if (now) go_(); else pushTimer = setTimeout(go_, 800);
  }

  /* ---------- profile ---------- */
  function loadProfile() {
    if (!sb || !user) return Promise.resolve();
    return sb.from("profiles").select("newsletter").eq("id", user.id).maybeSingle().then(function (r) { profile = r.data || { newsletter: false }; });
  }

  /* ---------- notes ---------- */
  function loadNotes() {
    if (!sb || !user) return Promise.resolve();
    return sb.from("annotations").select("id,slug,para,quote,body,created_at").order("created_at", { ascending: true }).then(function (r) { notes = r.error ? [] : r.data || []; });
  }
  function notesFor(slug) { return notes.filter(function (n) { return n.slug === slug; }); }
  function currentSlug() { return location.hash.indexOf("#read-") === 0 ? location.hash.slice(6) : null; }
  function decorateIfReading() { var s = currentSlug(); if (s) decorateReader(s); }

  function decorateReader(slug) {
    var prose = document.getElementById("prose"); if (!prose || currentSlug() !== slug) return;
    $$(".an, .an-hint", prose.parentNode).forEach(function (n) { n.remove(); });
    $$("p.has-note", prose).forEach(function (p) { p.classList.remove("has-note"); });
    if (!enabled()) return;
    if (!user) {
      var hint = document.createElement("p"); hint.className = "an-hint";
      hint.innerHTML = 'Want to keep notes on this essay? <a href="#account">Create a free account or sign in</a>.';
      prose.parentNode.insertBefore(hint, prose); return;
    }
    $$("p", prose).forEach(function (p, i) { renderBlock(p, slug, i); });
  }
  function renderBlock(p, slug, i) {
    var old = p.nextElementSibling; if (old && old.classList.contains("an") && old.dataset.i === String(i)) old.remove();
    var box = document.createElement("div"); box.className = "an"; box.dataset.i = String(i);
    var mine = notesFor(slug).filter(function (n) { return n.para === i; });
    p.classList.toggle("has-note", mine.length > 0);
    mine.forEach(function (n) {
      var d = document.createElement("div"); d.className = "an-note";
      var t = document.createElement("p"); t.textContent = n.body; d.appendChild(t);
      if (n.quote && p.textContent.indexOf(n.quote.slice(0, 40)) !== 0) {
        var s = document.createElement("small"); s.textContent = "This paragraph has changed since you wrote this note."; d.appendChild(s);
      }
      var act = document.createElement("div"); act.className = "an-act";
      var e = document.createElement("button"); e.type = "button"; e.textContent = "Edit";
      e.onclick = function () { openEditor(box, p, slug, i, n); };
      var x = document.createElement("button"); x.type = "button"; x.textContent = "Delete";
      x.onclick = function () { sb.from("annotations").delete().eq("id", n.id).then(function (r) { if (!r.error) { notes = notes.filter(function (m) { return m.id !== n.id; }); renderBlock(p, slug, i); } }); };
      act.appendChild(e); act.appendChild(x); d.appendChild(act); box.appendChild(d);
    });
    var add = document.createElement("button"); add.type = "button"; add.className = "an-add";
    add.textContent = mine.length ? "+ Another note" : "+ Note"; add.setAttribute("aria-label", "Add a private note on this paragraph");
    add.onclick = function () { openEditor(box, p, slug, i, null); };
    box.appendChild(add);
    p.parentNode.insertBefore(box, p.nextSibling);
  }
  function openEditor(box, p, slug, i, existing) {
    $$(".an-edit", box).forEach(function (n) { n.remove(); });
    var f = document.createElement("div"); f.className = "an-edit";
    var ta = document.createElement("textarea"); ta.maxLength = 2000; ta.value = existing ? existing.body : ""; ta.setAttribute("aria-label", "Your private note");
    var row = document.createElement("div"); row.className = "row"; row.style.cssText = "display:flex;gap:10px";
    var save = document.createElement("button"); save.type = "button"; save.className = "btn primary"; save.textContent = "Save note";
    var cancel = document.createElement("button"); cancel.type = "button"; cancel.className = "btn"; cancel.textContent = "Cancel";
    row.appendChild(save); row.appendChild(cancel); f.appendChild(ta); f.appendChild(row); box.appendChild(f); ta.focus();
    cancel.onclick = function () { renderBlock(p, slug, i); };
    ta.onkeydown = function (e) { if (e.key === "Escape") renderBlock(p, slug, i); };
    save.onclick = function () {
      var body = ta.value.trim(); if (!body) { ta.focus(); return; }
      save.disabled = true;
      var q = p.textContent.slice(0, 140);
      var req = existing
        ? sb.from("annotations").update({ body: body, updated_at: new Date().toISOString() }).eq("id", existing.id).select("id,slug,para,quote,body,created_at").single()
        : sb.from("annotations").insert({ slug: slug, para: i, quote: q, body: body }).select("id,slug,para,quote,body,created_at").single();
      req.then(function (r) {
        if (r.error || !r.data) { save.disabled = false; ta.setAttribute("aria-invalid", "true"); return; }
        if (existing) notes = notes.map(function (m) { return m.id === existing.id ? r.data : m; }); else notes.push(r.data);
        renderBlock(p, slug, i);
        var nb = p.nextElementSibling && p.nextElementSibling.querySelector(".an-add"); if (nb) nb.focus();
      });
    };
  }

  /* ---------- account page ---------- */
  function renderAccount(el) {
    var wrap = '<div class="wrap"><div class="pagehead"><p class="kicker">Reader account</p><h1 class="h-l">Your account</h1></div><div class="acct" id="acct-body"></div></div>';
    el.innerHTML = wrap;
    var body = el.querySelector("#acct-body");
    if (!enabled()) { body.innerHTML = '<div class="panel"><p>Reader accounts are not open yet. Everything on the site can still be read without one, and the Reading Desk keeps working in this browser.</p></div>'; return; }
    if (!sb) { body.innerHTML = '<p class="note">Loading…</p>'; loadClient().then(function () { return sb.auth.getSession(); }).then(function () { rerender(); }).catch(function () { body.innerHTML = '<p class="note">Accounts could not be loaded. Check your connection and reload.</p>'; }); return; }
    if (recovery) { body.innerHTML = recoveryHtml(); wireRecovery(body); return; }
    if (user) { body.innerHTML = signedInHtml(); wireSignedIn(body); return; }
    body.innerHTML = formHtml(); wireForm(body);
  }
  function formHtml() {
    var su = state.mode === "signup";
    return '<div class="tabs" role="tablist"><button type="button" class="chip" role="tab" data-mode="signup" aria-selected="' + su + '">Create account</button><button type="button" class="chip" role="tab" data-mode="login" aria-selected="' + !su + '">Sign in</button></div>' +
      '<p class="note" style="margin-bottom:16px">' + (su ? "Your email address is your login. With an account you can save reading across devices and keep private notes on essays." : "Welcome back.") + '</p>' +
      '<form id="acct-form" novalidate><label>Email<input type="email" name="email" autocomplete="email" required></label>' +
      '<label>Password' + (su ? " (at least 8 characters)" : "") + '<input type="password" name="password" autocomplete="' + (su ? "new-password" : "current-password") + '" minlength="8" required></label>' +
      (su ? '<label class="check"><input type="checkbox" name="newsletter"><span>Also send me the Artificially Intelligent newsletter by email. Optional; I can turn it off any time on this page.</span></label>' : '') +
      '<div class="row"><button class="btn primary" type="submit">' + (su ? "Create account" : "Sign in") + '</button>' + (su ? '' : '<button type="button" class="linkbtn" id="acct-forgot">Forgot password?</button>') + '</div>' +
      '<p class="msg" id="acct-msg" role="status" aria-live="polite"></p></form>' +
      '<p class="note" style="margin-top:14px">We use your email only to run your account' + (su ? " and, if you tick the box, to send the newsletter" : "") + '. See the <a href="https://amarisct.github.io/Amaris/privacy.html">Privacy</a> page.</p>';
  }
  function wireForm(body) {
    $$("[data-mode]", body).forEach(function (b) { b.onclick = function () { state.mode = b.dataset.mode; state.msg = ""; rerender(); }; });
    var form = body.querySelector("#acct-form"); say(state.msg, state.ok);
    var email = function () { return form.email.value.trim(); };
    var forgot = body.querySelector("#acct-forgot");
    if (forgot) forgot.onclick = function () {
      if (!/^\S+@\S+\.\S+$/.test(email())) { say("Enter your email above first.", false); return; }
      sb.auth.resetPasswordForEmail(email(), { redirectTo: location.origin + location.pathname }).then(function () { say("If that email has an account, a reset link is on its way.", true); });
    };
    form.onsubmit = function (e) {
      e.preventDefault(); if (state.busy) return;
      var em = email(), pw = form.password.value;
      if (!/^\S+@\S+\.\S+$/.test(em)) { say("Enter a valid email address.", false); return; }
      if (pw.length < 8) { say("Use a password of at least 8 characters.", false); return; }
      state.busy = true; say("One moment…", true);
      var done = function () { state.busy = false; };
      if (state.mode === "signup") {
        sb.auth.signUp({ email: em, password: pw, options: { emailRedirectTo: location.origin + location.pathname, data: { newsletter: !!(form.newsletter && form.newsletter.checked) } } }).then(function (r) {
          done();
          if (r.error) { say("Could not create the account. " + (/password/i.test(r.error.message) ? "Try a stronger password." : "Please try again."), false); return; }
          if (r.data && r.data.session) return; // confirmations off: auth listener signs in
          say("Check your email to confirm your address, then sign in.", true); form.reset();
        }).catch(function () { done(); say("Something went wrong. Please try again.", false); });
      } else {
        sb.auth.signInWithPassword({ email: em, password: pw }).then(function (r) {
          done(); if (r.error) say("That email and password did not match, or the email has not been confirmed yet.", false);
        }).catch(function () { done(); say("Something went wrong. Please try again.", false); });
      }
    };
  }
  function recoveryHtml() {
    return '<p class="note" style="margin-bottom:16px">Choose a new password.</p><form id="acct-form" novalidate><label>New password (at least 8 characters)<input type="password" name="password" autocomplete="new-password" minlength="8" required></label><div class="row"><button class="btn primary" type="submit">Save password</button></div><p class="msg" id="acct-msg" role="status" aria-live="polite"></p></form>';
  }
  function wireRecovery(body) {
    var form = body.querySelector("#acct-form");
    form.onsubmit = function (e) {
      e.preventDefault(); var pw = form.password.value;
      if (pw.length < 8) { say("Use a password of at least 8 characters.", false); return; }
      sb.auth.updateUser({ password: pw }).then(function (r) { if (r.error) say("Could not save the password. The link may have expired; request a new one.", false); else { recovery = false; state.msg = ""; rerender(); } });
    };
  }
  function signedInHtml() {
    var by = {}; notes.forEach(function (n) { (by[n.slug] = by[n.slug] || []).push(n); });
    var list = Object.keys(by).map(function (slug) {
      var a = ARTICLES.find(function (x) { return x.slug === slug; });
      return '<h3 style="margin:18px 0 0;font-size:1rem"><a href="#read-' + esc(slug) + '">' + esc(a ? a.title : slug) + '</a></h3><div class="nlist">' +
        by[slug].map(function (n) { return '<div class="nitem">' + (n.quote ? '<q>' + esc(n.quote.slice(0, 90)) + (n.quote.length > 90 ? "…" : "") + '</q>' : "") + '<p>' + esc(n.body) + '</p></div>'; }).join("") + '</div>';
    }).join("");
    return '<div class="panel"><p style="margin:0 0 4px"><strong>Signed in as</strong></p><p style="margin:0;overflow-wrap:anywhere">' + esc(user.email) + '</p></div>' +
      '<div class="panel" style="margin-top:14px"><label class="check" style="display:flex;gap:10px;align-items:flex-start"><input type="checkbox" id="acct-news" ' + (profile && profile.newsletter ? "checked" : "") + '><span>Send me the Artificially Intelligent newsletter by email.</span></label><p class="msg" id="acct-msg" role="status" aria-live="polite"></p></div>' +
      '<div class="panel" style="margin-top:14px"><h2 style="font-size:1.1rem;margin:0 0 6px">Saved reading</h2><p class="note">' + DESK.items.length + ' saved on your <a href="#desk">Reading Desk</a>. It follows you to any device where you sign in.</p></div>' +
      '<div class="panel" style="margin-top:14px"><h2 style="font-size:1.1rem;margin:0 0 6px">Your notes</h2>' + (notes.length ? '<p class="note">' + notes.length + ' private note' + (notes.length === 1 ? "" : "s") + ". Open an essay to edit or delete one.</p>" + list : '<p class="note">No notes yet. Open any essay and use “+ Note” under a paragraph.</p>') + '</div>' +
      '<div class="row" style="margin-top:22px"><button class="btn" id="acct-out" type="button">Sign out</button><button class="linkbtn" id="acct-del" type="button">Delete my account</button></div>' +
      '<p class="note" style="margin-top:12px">Signing out removes your saved items and notes from this browser. They stay in your account.</p>';
  }
  function wireSignedIn(body) {
    var n = body.querySelector("#acct-news");
    n.onchange = function () { var v = n.checked; sb.from("profiles").update({ newsletter: v }).eq("id", user.id).then(function (r) { if (r.error) { n.checked = !v; say("Could not save that. Please try again.", false); } else { profile = { newsletter: v }; say(v ? "You're on the newsletter list." : "You're off the newsletter list.", true); } }); };
    body.querySelector("#acct-out").onclick = function () { sb.auth.signOut(); };
    body.querySelector("#acct-del").onclick = function () {
      if (!confirm("Delete your account, saved reading and all notes? This cannot be undone.")) return;
      sb.rpc("delete_my_account").then(function (r) { if (r.error) { say("Could not delete the account. Please contact us using the details on the Methodology page.", false); } else { sb.auth.signOut(); } });
    };
  }

  /* ---------- boot ---------- */
  function addNavButton() {
    if (document.getElementById("acct-btn")) return;
    var wrap = document.getElementById("nav-groups"); if (!wrap) return;
    var b = document.createElement("button"); b.type = "button"; b.id = "acct-btn"; b.className = "ext"; b.hidden = true; b.textContent = "Sign in";
    b.onclick = function () { go("account"); };
    var arch = wrap.querySelector("a.ext"); wrap.insertBefore(b, arch || null);
  }
  function boot() {
    Object.assign(VIEWS, { account: renderAccount }); Object.assign(TITLES, { account: "Your account" });
    addNavButton();
    window.AIAccount = { pushDesk: function () { pushDesk(false); }, decorateReader: function (slug) { decorateReader(slug); } };
    fetch("accounts/config.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }).then(function (c) {
      cfg = c; setButton(); if (!enabled()) { if (onAccount()) route(true); return; }
      linkReturn = /[?&]code=/.test(location.search);
      if (onAccount() || linkReturn || hasStoredSession()) loadClient().then(function () { return sb.auth.getSession(); }).then(function (r) { if (r.data && r.data.session && !user) handleAuth("INITIAL_SESSION", r.data.session); else { rerender(); decorateIfReading(); } }).catch(function () {});
      else { decorateIfReading(); }
      if (onAccount()) route(true);
    });
    addEventListener("hashchange", function () { if (enabled() && !sb && (onAccount())) { loadClient().then(function () { return sb.auth.getSession(); }).then(function (r) { if (r.data && r.data.session && !user) handleAuth("INITIAL_SESSION", r.data.session); else rerender(); }); } });
  }
  boot();
})();
