(function () {
  const TOKEN_KEY = "events_token";
  const api = (path, opts = {}) => {
    const headers = { ...opts.headers };
    if (opts.body && typeof opts.body === "object" && !(opts.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const t = localStorage.getItem(TOKEN_KEY);
    if (t) headers["Authorization"] = `Bearer ${t}`;
    return fetch(path, { ...opts, headers }).then(async (res) => {
      const text = await res.text();
      let data = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        data = text;
      }
      if (!res.ok) {
        const msg = data?.detail || (typeof data === "string" ? data : res.statusText);
        const err = new Error(Array.isArray(msg) ? msg.map((m) => m.msg).join(", ") : String(msg));
        err.status = res.status;
        throw err;
      }
      return data;
    });
  };

  const $ = (sel) => document.querySelector(sel);
  const flash = (msg, kind = "ok") => {
    const el = $("#flash");
    el.hidden = false;
    el.textContent = msg;
    el.className = "flash " + (kind === "error" ? "flash--error" : "flash--ok");
    setTimeout(() => {
      el.hidden = true;
    }, 5000);
  };

  let currentUser = null;

  function showView(name) {
    document.querySelectorAll(".view").forEach((v) => {
      v.hidden = v.id !== "view-" + name;
    });
    if (name === "events") loadEvents();
    if (name === "my-events") loadMyEvents();
  }

  function navigateToView(v) {
    if (v === "create-event") {
      if (!currentUser) {
        flash("Войдите в систему", "error");
        showView("login");
        return;
      }
      if (currentUser.role !== "organizer") {
        flash("Создавать мероприятия могут только организаторы", "error");
        return;
      }
    }
    if (v === "my-events") {
      if (!currentUser) {
        flash("Войдите в систему", "error");
        return;
      }
      if (currentUser.role !== "organizer") {
        flash("Раздел доступен только организаторам", "error");
        return;
      }
    }
    showView(v);
  }

  async function refreshUser() {
    const t = localStorage.getItem(TOKEN_KEY);
    if (!t) {
      currentUser = null;
      updateAuthUi();
      return;
    }
    try {
      currentUser = await api("/api/users/me");
    } catch {
      localStorage.removeItem(TOKEN_KEY);
      currentUser = null;
    }
    updateAuthUi();
  }

  function updateAuthUi() {
    const guest = $("#guest-actions");
    const user = $("#user-actions");
    const label = $("#user-label");
    const btnCreate = $("#btn-create");
    const btnMy = $("#btn-my-events");
    if (currentUser) {
      guest.hidden = true;
      user.hidden = false;
      label.textContent = `${currentUser.full_name} · ${roleLabel(currentUser.role)}`;
      const isOrg = currentUser.role === "organizer";
      btnCreate.hidden = !isOrg;
      btnMy.hidden = !isOrg;
    } else {
      guest.hidden = false;
      user.hidden = true;
    }
  }

  function roleLabel(r) {
    return r === "organizer" ? "организатор" : "участник";
  }

  function fmtDate(iso) {
    try {
      return new Date(iso).toLocaleString("ru-RU", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  async function loadEvents() {
    const grid = $("#events-grid");
    const empty = $("#events-empty");
    try {
      const upcoming = $("#filter-upcoming").checked;
      const list = await api("/api/events?" + new URLSearchParams({ upcoming: String(upcoming) }));
      grid.innerHTML = "";
      if (!list.length) {
        empty.hidden = false;
        return;
      }
      empty.hidden = true;
      list.forEach((ev) => {
        const card = document.createElement("article");
        card.className = "card";
        card.innerHTML = `
        <h3>${escapeHtml(ev.title)}</h3>
        <div class="meta">${fmtDate(ev.starts_at)} · ${escapeHtml(ev.location)}</div>
        <div class="badge">Свободно мест: ${ev.spots_left ?? "—"} / ${ev.max_participants}</div>
      `;
        card.addEventListener("click", () => openDetail(ev.id));
        grid.appendChild(card);
      });
    } catch (e) {
      grid.innerHTML = "";
      empty.hidden = false;
      flash(e.message || "Не удалось загрузить мероприятия", "error");
    }
  }

  async function loadMyEvents() {
    const grid = $("#my-events-grid");
    const empty = $("#my-events-empty");
    try {
      const list = await api("/api/events/mine/organized");
      grid.innerHTML = "";
      if (!list.length) {
        empty.hidden = false;
        return;
      }
      empty.hidden = true;
      list.forEach((ev) => {
        const card = document.createElement("article");
        card.className = "card";
        card.innerHTML = `
        <h3>${escapeHtml(ev.title)}</h3>
        <div class="meta">${fmtDate(ev.starts_at)} · ${escapeHtml(ev.location)}</div>
        <div class="badge">Зарегистрировано: ${ev.registered_count} / ${ev.max_participants}</div>
      `;
        card.addEventListener("click", () => openDetail(ev.id));
        grid.appendChild(card);
      });
    } catch (e) {
      grid.innerHTML = "";
      empty.hidden = false;
      flash(e.message || "Не удалось загрузить список", "error");
    }
  }

  function escapeHtml(s) {
    const d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  async function openDetail(id) {
    showViewPanel("detail");
    const panel = $("#detail-panel");
    panel.innerHTML = "<p>Загрузка…</p>";
    try {
      const ev = await api("/api/events/" + id);
      let participantsHtml = "";
      if (currentUser && currentUser.role === "organizer") {
        try {
          const parts = await api("/api/events/" + id + "/participants");
          if (parts.length) {
            participantsHtml = `
              <div class="participants">
                <h3>Участники</h3>
                <table>
                  <thead><tr><th>ФИО</th><th>Логин</th><th>Email</th><th>Запись</th></tr></thead>
                  <tbody>
                    ${parts
                      .map(
                        (p) =>
                          `<tr><td>${escapeHtml(p.full_name)}</td><td>${escapeHtml(p.username)}</td><td>${escapeHtml(p.email)}</td><td>${fmtDate(p.registered_at)}</td></tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>`;
          } else if (ev.organizer_id === currentUser.id) {
            participantsHtml = `<div class="participants"><p class="hint">Пока нет зарегистрированных участников.</p></div>`;
          }
        } catch (e) {
          if (e.status !== 403) throw e;
        }
      }

      const canRegister = currentUser && ev.organizer_id !== currentUser.id;
      const regBtn =
        canRegister && (ev.is_registered
          ? `<button type="button" class="btn btn--danger" id="btn-unreg">Отменить запись</button>`
          : ev.spots_left > 0
            ? `<button type="button" class="btn" id="btn-reg">Записаться</button>`
            : `<span class="hint">Мест нет</span>`);

      const orgActions =
        currentUser && currentUser.role === "organizer" && ev.organizer_id === currentUser.id
          ? `<button type="button" class="btn btn--ghost" id="btn-del-event">Удалить мероприятие</button>`
          : "";

      panel.innerHTML = `
        <h2>${escapeHtml(ev.title)}</h2>
        <div class="detail-meta">
          <div><strong>Где:</strong> ${escapeHtml(ev.location)}</div>
          <div><strong>Начало:</strong> ${fmtDate(ev.starts_at)}</div>
          <div><strong>Окончание:</strong> ${fmtDate(ev.ends_at)}</div>
          <div><strong>Лимит:</strong> ${ev.registered_count} / ${ev.max_participants} записано</div>
        </div>
        ${ev.description ? `<p>${escapeHtml(ev.description)}</p>` : ""}
        <div class="detail-actions">${regBtn || ""} ${orgActions}</div>
        ${participantsHtml}
      `;

      const btnReg = $("#btn-reg");
      if (btnReg) btnReg.addEventListener("click", () => doRegister(id));
      const btnUn = $("#btn-unreg");
      if (btnUn) btnUn.addEventListener("click", () => doUnregister(id));
      const btnDel = $("#btn-del-event");
      if (btnDel)
        btnDel.addEventListener("click", async () => {
          if (!confirm("Удалить мероприятие?")) return;
          await api("/api/events/" + id, { method: "DELETE" });
          flash("Мероприятие удалено");
          showView("events");
        });
    } catch (e) {
      panel.innerHTML = `<p class="hint">${escapeHtml(e.message)}</p>`;
    }
  }

  async function doRegister(id) {
    try {
      await api("/api/events/" + id + "/register", { method: "POST" });
      flash("Вы записаны на мероприятие");
      openDetail(id);
    } catch (e) {
      flash(e.message, "error");
    }
  }

  async function doUnregister(id) {
    try {
      await api("/api/events/" + id + "/register", { method: "DELETE" });
      flash("Запись отменена");
      openDetail(id);
    } catch (e) {
      flash(e.message, "error");
    }
  }

  function showViewPanel(name) {
    document.querySelectorAll(".view").forEach((v) => {
      v.hidden = v.id !== "view-" + name;
    });
  }

  document.body.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-view]");
    if (!btn) return;
    const v = btn.getAttribute("data-view");
    if (!v) return;
    e.preventDefault();
    navigateToView(v);
  });

  $("#btn-logout").addEventListener("click", () => {
    localStorage.removeItem(TOKEN_KEY);
    currentUser = null;
    updateAuthUi();
    flash("Вы вышли из системы");
    showView("events");
  });

  $("#detail-back").addEventListener("click", () => showView("events"));

  $("#filter-upcoming").addEventListener("change", () => {
    if (!$("#view-events").hidden) loadEvents();
  });

  $("#form-login").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        body: {
          username: fd.get("username"),
          password: fd.get("password"),
        },
      });
      localStorage.setItem(TOKEN_KEY, data.access_token);
      await refreshUser();
      flash("Добро пожаловать!");
      showView("events");
    } catch (err) {
      flash(err.message, "error");
    }
  });

  $("#form-register").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("/api/auth/register", {
        method: "POST",
        body: {
          username: fd.get("username"),
          email: fd.get("email"),
          full_name: fd.get("full_name"),
          password: fd.get("password"),
        },
      });
      flash("Аккаунт создан. Войдите.");
      showView("login");
    } catch (err) {
      flash(err.message, "error");
    }
  });

  $("#form-event").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const starts = new Date(fd.get("starts_at")).toISOString();
    const ends = new Date(fd.get("ends_at")).toISOString();
    try {
      await api("/api/events", {
        method: "POST",
        body: {
          title: fd.get("title"),
          description: fd.get("description") || null,
          location: fd.get("location"),
          starts_at: starts,
          ends_at: ends,
          max_participants: parseInt(String(fd.get("max_participants")), 10),
        },
      });
      flash("Мероприятие создано");
      e.target.reset();
      showView("my-events");
    } catch (err) {
      flash(err.message, "error");
    }
  });

  refreshUser().then(() => showView("events"));
})();
