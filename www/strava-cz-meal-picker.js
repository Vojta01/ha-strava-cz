/**
 * Strava.cz meal picker for Home Assistant.
 *
 * Copy this file to /config/www/strava-cz-meal-picker.js and add it as a
 * dashboard resource:
 *   /local/strava-cz-meal-picker.js?v=1
 *
 * Card configuration:
 *   type: custom:strava-cz-meal-picker
 *   entity: sensor.stravnik_upcoming_days
 *   title: Oběd
 *   days: 5
 *
 * The card lists the next school days one below another. Each meal has an
 * action button. A click sends the change immediately, without a confirmation
 * dialog.
 */

class StravaCzMealPicker extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._busy = false;
    this._message = null;
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("strava-cz-meal-picker: set entity to the upcoming_days sensor");
    }
    this._config = {
      title: "Školní jídelna",
      days: 5,
      balance_entity: null,
      ...config,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 12;
  }

  _entityState() {
    return this._hass?.states?.[this._config?.entity];
  }

  _schoolDays() {
    const days = this._entityState()?.attributes?.days || [];
    const limit = Math.max(1, Number(this._config?.days) || 5);
    return days.filter((day) => day.is_school_day).slice(0, limit);
  }

  _element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = text;
    }
    return node;
  }

  _button(label, onClick) {
    const button = this._element("button", "action", label);
    button.type = "button";
    button.disabled = this._busy;
    button.addEventListener("click", onClick);
    return button;
  }

  async _callService(service, data) {
    if (this._busy) {
      return;
    }
    this._busy = true;
    this._message = "Odesílám požadavek do jídelny…";
    this._render();
    try {
      const response = await this._hass.callService(
        "strava_cz",
        service,
        { ...data, confirm: true },
        undefined,
        false,
        true,
      );
      if (response && response.balance !== undefined) {
        const currency = response.currency || "Kč";
        this._message = `Hotovo. Zůstatek: ${response.balance} ${currency}`;
      } else {
        this._message = "Hotovo.";
      }
    } catch (err) {
      this._message = `Chyba: ${err?.message || err}`;
    } finally {
      this._busy = false;
      this._render();
    }
  }

  _formatNumber(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) {
      return String(value);
    }
    return new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 2 }).format(number);
  }

  _balanceText() {
    const configured = this._config?.balance_entity
      ? this._hass?.states?.[this._config.balance_entity]
      : null;
    if (configured?.state !== undefined) {
      return `Zůstatek ${this._formatNumber(configured.state)} Kč`;
    }
    const balance = this._entityState()?.attributes?.balance;
    return balance !== undefined ? `Zůstatek ${this._formatNumber(balance)} Kč` : "";
  }

  _formatDate(iso) {
    const parts = String(iso || "").split("-");
    if (parts.length !== 3) {
      return iso || "";
    }
    return `${Number(parts[2])}. ${Number(parts[1])}.`;
  }

  _status(day, mains) {
    if (day.ordered) {
      return { text: `Objednáno: ${day.ordered.label}`, className: "status ordered" };
    }
    if (mains.some((meal) => meal.can_order)) {
      return { text: "Neobjednáno", className: "status" };
    }
    return { text: "Neobjednáno · nelze objednat", className: "status muted" };
  }

  _render() {
    if (!this.shadowRoot || !this._config || !this._hass) {
      return;
    }
    const root = this.shadowRoot;
    root.innerHTML = `
      <style>
        :host { display: block; }
        ha-card {
          padding: 16px;
          background: var(--ha-card-background, var(--card-background-color));
          border-radius: var(--ha-card-border-radius, 12px);
          color: var(--primary-text-color);
          font-family: var(--paper-font-body1_-_font-family, inherit);
        }
        .header {
          display: flex;
          align-items: baseline;
          justify-content: space-between;
          gap: 12px;
          margin-bottom: 12px;
        }
        .title { font-size: 1.15rem; font-weight: 600; }
        .balance { color: var(--secondary-text-color); font-size: 0.95rem; }
        .message {
          margin-bottom: 10px;
          padding: 8px 10px;
          border-radius: 8px;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
          color: var(--secondary-text-color);
          font-size: 0.9rem;
        }
        .day {
          padding: 12px 0;
          border-top: 1px solid var(--divider-color);
        }
        .day:first-of-type { border-top: none; padding-top: 0; }
        .day-head {
          display: flex;
          align-items: baseline;
          justify-content: space-between;
          flex-wrap: wrap;
          gap: 4px 12px;
          margin-bottom: 4px;
        }
        .day-title { font-size: 1rem; font-weight: 600; }
        .status { font-size: 0.85rem; color: var(--secondary-text-color); }
        .status.ordered { color: var(--success-color, #43a047); font-weight: 600; }
        .status.muted { opacity: 0.75; }
        .meal {
          display: grid;
          grid-template-columns: 1fr auto;
          gap: 8px 12px;
          align-items: center;
          padding: 8px 0;
        }
        .meal.unavailable .meal-name { color: var(--secondary-text-color); }
        .meal-name { font-weight: 600; }
        .meta { color: var(--secondary-text-color); font-size: 0.85rem; }
        .ordered { color: var(--success-color, #43a047); }
        .actions { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
        .action {
          border: 1px solid var(--primary-color);
          background: transparent;
          color: var(--primary-color);
          border-radius: 8px;
          padding: 6px 10px;
          cursor: pointer;
          font: inherit;
          font-size: 0.88rem;
        }
        .action:disabled { opacity: 0.5; cursor: wait; }
        .empty { color: var(--secondary-text-color); padding: 12px 0; }
      </style>
      <ha-card></ha-card>
    `;
    const card = root.querySelector("ha-card");
    const header = this._element("div", "header");
    header.append(
      this._element("div", "title", this._config.title),
      this._element("div", "balance", this._balanceText()),
    );
    card.append(header);

    if (this._message) {
      card.append(this._element("div", "message", this._message));
    }

    const days = this._schoolDays();
    if (!days.length) {
      card.append(this._element("div", "empty", "V nastaveném období nejsou školní dny."));
      return;
    }

    for (const day of days) {
      const dayEl = this._element("section", "day");
      const mains = (day.meals || []).filter((meal) =>
        ["1", "2", "3"].includes(meal.kind),
      );
      const orderedKind = day.ordered?.kind || null;
      const status = this._status(day, mains);

      const head = this._element("div", "day-head");
      head.append(
        this._element("div", "day-title", `${day.weekday || ""} ${this._formatDate(day.date)}`.trim()),
        this._element("div", status.className, status.text),
      );
      dayEl.append(head);

      if (!mains.length) {
        dayEl.append(this._element("div", "meta", "Jídelníček není zveřejněný."));
      }

      for (const meal of mains) {
        const ordered = Number(meal.ordered_count || 0) > 0;
        const available = ordered || meal.can_order;
        const row = this._element("div", `meal${available ? "" : " unavailable"}`);
        const info = this._element("div");
        info.append(this._element("div", "meal-name", `${meal.label}: ${meal.name}`));
        const meta = this._element("div", "meta");
        meta.textContent = `${this._formatNumber(meal.price)} Kč${ordered ? " · objednáno" : ""}`;
        if (ordered) {
          meta.classList.add("ordered");
        }
        info.append(meta);
        row.append(info);

        const actions = this._element("div", "actions");
        if (ordered) {
          if (meal.can_cancel !== false) {
            actions.append(
              this._button("Zrušit", () =>
                this._callService("cancel_meal", { date: day.date, kind: meal.kind }),
              ),
            );
          }
        } else if (meal.can_order) {
          if (orderedKind && orderedKind !== meal.kind) {
            actions.append(
              this._button("Změnit", () =>
                this._callService("change_meal", {
                  date: day.date,
                  from_kind: orderedKind,
                  to_kind: meal.kind,
                }),
              ),
            );
          } else {
            actions.append(
              this._button("Objednat", () =>
                this._callService("order_meal", { date: day.date, kind: meal.kind }),
              ),
            );
          }
        }
        if (actions.childNodes.length) {
          row.append(actions);
        }
        dayEl.append(row);
      }
      card.append(dayEl);
    }
  }
}

if (!customElements.get("strava-cz-meal-picker")) {
  customElements.define("strava-cz-meal-picker", StravaCzMealPicker);
}

window.customCards = window.customCards || [];
window.customCards.push({
  type: "strava-cz-meal-picker",
  name: "Strava.cz – výběr oběda",
  description: "Zobrazí nejbližší školní dny pod sebou a objedná nebo zruší oběd podle názvu.",
});
