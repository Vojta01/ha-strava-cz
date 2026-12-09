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
 */

class StravaCzMealPicker extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._selectedDate = null;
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
    this._selectedDate = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 8;
  }

  _entityState() {
    return this._hass?.states?.[this._config?.entity];
  }

  _schoolDays() {
    const days = this._entityState()?.attributes?.days || [];
    const limit = Math.max(1, Number(this._config?.days) || 5);
    return days.filter((day) => day.is_school_day).slice(0, limit);
  }

  _selectedDay() {
    const days = this._schoolDays();
    if (!days.length) {
      return null;
    }
    const current = days.find((day) => day.date === this._selectedDate);
    if (current) {
      return current;
    }
    this._selectedDate = days[0].date;
    return days[0];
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

  async _callService(service, data, question) {
    if (!window.confirm(question)) {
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

  _balanceText() {
    const configured = this._config?.balance_entity
      ? this._hass?.states?.[this._config.balance_entity]
      : null;
    if (configured?.state !== undefined) {
      return `Zůstatek ${configured.state} Kč`;
    }
    const balance = this._entityState()?.attributes?.balance;
    return balance !== undefined ? `Zůstatek ${balance} Kč` : "";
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
        .tabs { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 8px; }
        .tab {
          border: 1px solid var(--divider-color);
          background: transparent;
          color: var(--primary-text-color);
          border-radius: 999px;
          padding: 6px 10px;
          cursor: pointer;
          white-space: nowrap;
          font: inherit;
          font-size: 0.9rem;
        }
        .tab.active {
          border-color: var(--primary-color);
          background: color-mix(in srgb, var(--primary-color) 18%, transparent);
          color: var(--primary-color);
          font-weight: 600;
        }
        .meal {
          display: grid;
          grid-template-columns: 1fr auto;
          gap: 8px 12px;
          align-items: center;
          padding: 10px 0;
          border-top: 1px solid var(--divider-color);
        }
        .meal:first-of-type { border-top: none; }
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
        .action.secondary {
          border-color: var(--divider-color);
          color: var(--secondary-text-color);
        }
        .action:disabled { opacity: 0.5; cursor: wait; }
        .message {
          margin-top: 12px;
          padding: 8px 10px;
          border-radius: 8px;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
          color: var(--secondary-text-color);
          font-size: 0.9rem;
        }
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

    const days = this._schoolDays();
    if (!days.length) {
      card.append(this._element("div", "empty", "V nastaveném období nejsou školní dny."));
      return;
    }
    const selectedDay = this._selectedDay();

    const tabs = this._element("div", "tabs");
    for (const day of days) {
      const tab = this._element("button", `tab ${day.date === this._selectedDate ? "active" : ""}`, day.weekday || day.date);
      tab.type = "button";
      tab.addEventListener("click", () => {
        this._selectedDate = day.date;
        this._render();
      });
      tabs.append(tab);
    }
    card.append(tabs);

    const day = selectedDay;
    if (!day) {
      return;
    }
    const orderedKind = day.ordered?.kind || null;
    const mains = (day.meals || []).filter((meal) => ["1", "2", "3"].includes(meal.kind));

    for (const meal of mains) {
      const row = this._element("div", "meal");
      const info = this._element("div");
      info.append(this._element("div", "meal-name", `${meal.label}: ${meal.name}`));
      const meta = this._element("div", "meta");
      const ordered = Number(meal.ordered_count || 0) > 0;
      meta.textContent = `${meal.price} Kč${ordered ? " · objednáno" : ""}`;
      if (ordered) {
        meta.classList.add("ordered");
      }
      info.append(meta);
      row.append(info);

      const actions = this._element("div", "actions");
      if (ordered) {
        actions.append(
          this._button("Zrušit", () =>
            this._callService(
              "cancel_meal",
              { date: day.date, kind: meal.kind },
              `Zrušit ${meal.label} (${meal.name}) na ${day.date}?`,
            ),
          ),
        );
      } else if (meal.can_order) {
        if (orderedKind && orderedKind !== meal.kind) {
          actions.append(
            this._button("Změnit", () =>
              this._callService(
                "change_meal",
                { date: day.date, from_kind: orderedKind, to_kind: meal.kind },
                `Změnit ${day.ordered?.label || "oběd"} na ${meal.label} (${meal.name})?`,
              ),
            ),
          );
        } else {
          actions.append(
            this._button("Objednat", () =>
              this._callService(
                "order_meal",
                { date: day.date, kind: meal.kind },
                `Objednat ${meal.label} (${meal.name}) na ${day.date}?`,
              ),
            ),
          );
        }
      }
      row.append(actions);
      card.append(row);
    }

    if (this._message) {
      card.append(this._element("div", "message", this._message));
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
  description: "Vybere oběd podle názvu z atributu upcoming_days.",
});
