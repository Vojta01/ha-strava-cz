# Strava.cz pro Home Assistant

[![CI](https://github.com/Vojta01/ha-strava-cz/actions/workflows/ci.yml/badge.svg)](https://github.com/Vojta01/ha-strava-cz/actions/workflows/ci.yml)

Neoficiální integrace školní jídelny Strava.cz pro Home Assistant. Zobrazuje zůstatek, jídelníček a termíny objednávek. Umožňuje také objednat nebo zrušit hlavní jídlo. Doména integrace je `strava_cz`.

## Instalace

Integrace vyžaduje Home Assistant 2025.1.0 nebo novější. Od verze Home Assistantu 2026.11 ji nainstalujte přes **Marketplace**. Marketplace je součástí Home Assistantu, není potřeba nic doinstalovávat.

### Marketplace

1. Otevřete **Nastavení → Marketplace**.
2. Při prvním otevření přijměte varování o komunitním obsahu.
3. Klikněte na **Přidat z odkazu**.
4. Zadejte `https://github.com/Vojta01/ha-strava-cz` a zvolte typ **Integration**.
5. Klikněte na **Přidat** a potom na **Instalovat**.
6. Pokud Home Assistant vyzve k restartu, restartujte ho.
7. Otevřete **Nastavení → Zařízení a služby → Přidat integraci** a vyhledejte **Strava.cz školní jídelna**.

Marketplace čte soubor `hacs.json` z kořene repozitáře. Soubory integrace jsou ve složce `custom_components/strava_cz`.

### Ruční instalace

Zkopírujte složku `custom_components/strava_cz` z repozitáře do `/config/custom_components/`. Výsledná cesta musí být `/config/custom_components/strava_cz/`. Poté restartujte Home Assistant.

Ruční instalaci lze provést i jedním příkazem v add-onu **Advanced SSH & Web Terminal**:

```bash
curl -fsSL https://raw.githubusercontent.com/Vojta01/ha-strava-cz/main/scripts/install_integration.sh | bash
```

## Nastavení

V Home Assistantu otevřete **Nastavení → Zařízení a služby → Přidat integraci** a vyhledejte **Strava.cz školní jídelna**. Zadejte číslo jídelny, uživatelské jméno a heslo k portálu Strava.cz. Příklad čísla jídelny je `1234`. Číslo své jídelny najdete na přihlašovací stránce portálu. Přihlášení se při nastavení ověří.

Přihlašovací údaje se ukládají do konfiguračního záznamu Home Assistantu. Při změně hesla může Home Assistant požádat o opětovné přihlášení. Údaje chraňte také v zálohách konfigurace.

Výchozí interval načítání je 30 minut. Výchozí rozsah pro přehled neobjednaných dní a termínů je 21 dní dopředu.

V **Nastavení → Zařízení a služby → Strava.cz → Konfigurovat** lze změnit interval načítání, počet dní dopředu, předstih upozornění na termín objednání a práh nízkého zůstatku. Změna se projeví po automatickém obnovení integrace. U práhu nízkého zůstatku hodnota `0` upozornění vypne.

## Entity

Uvedená ID jsou příklady. V ukázkách je `stravnik` název zařízení, tedy jméno strávníka. Home Assistant může vytvořit jiná ID podle názvu zařízení, jazyka nebo dalších účtů. Před použitím příkladů ověřte skutečná ID v **Nástrojích pro vývojáře → Stavy** a případně je upravte.

| Příklad entity | Význam |
| --- | --- |
| `sensor.stravnik_balance` | Zůstatek účtu, zpravidla v CZK. Atributy zahrnují `limit`, `canteen` a další údaje o účtu. |
| `sensor.stravnik_today_meal` | Dnešní hlavní jídlo a stav objednávky. Atribut `menu` obsahuje nabídku dne. |
| `sensor.stravnik_next_meal` | Jídlo na nejbližší další den v načteném jídelníčku. Pokud se ten den nevaří, zobrazí se příslušný stav. |
| `sensor.stravnik_unordered_days` | Počet dní bez objednaného hlavního jídla, které lze ještě objednat. Atribut `days` obsahuje jejich data. |
| `sensor.stravnik_upcoming_days` | Přehled následujících dnů. Atribut `days` obsahuje datum, den v týdnu, objednané jídlo a nabídku. |
| `sensor.stravnik_next_deadline` | Nejbližší termín objednání pro neobjednaný den; typ časové razítko. Bez známého termínu nemá hodnotu. |
| `binary_sensor.stravnik_order_due` | Senzor typu `problem`. Je `on`, když u neobjednaného dne nastane známý termín objednání v nastaveném předstihu. Výchozí předstih je 48 hodin. |
| `binary_sensor.stravnik_low_balance` | Senzor typu `problem`. Je `on`, když zůstatek klesne pod nastavený práh. Výchozí práh je 100 Kč; hodnota `0` upozornění vypne. |
| `calendar.stravnik_menu` | Jídelníček jako celodenní události. Jedna událost odpovídá jednomu dni v načteném jídelníčku, včetně případných dní, kdy se nevaří. |

Senzory jídel a kalendář upřednostňují objednané hlavní jídlo. Pokud žádné není objednáno, vyberou dostupné jídlo k objednání nebo první hlavní jídlo z nabídky. Stav senzoru proto sám o sobě neznamená, že je jídlo objednané.

## Služby

Služby lze volat v **Nástrojích pro vývojáře → Akce** nebo z automatizací. Služby objednání a zrušení jsou pouze pro administrátory Home Assistantu. Bez výslovného `confirm: true` se žádná změna neprovede. Po zápisu integrace stav ověří novým přihlášením k jídelně. Pokud ověření selže, zkontrolujte skutečný stav přímo na Strava.cz před dalším pokusem.

| Služba | Účel | Pole |
| --- | --- | --- |
| `strava_cz.order_meal` | Objedná hlavní jídlo. Jen pro administrátory. | `date`, `kind`, `confirm`; volitelně `entry_id` |
| `strava_cz.cancel_meal` | Zruší objednané hlavní jídlo. Jen pro administrátory. | `date`, `kind`, `confirm`; volitelně `entry_id` |
| `strava_cz.change_meal` | Zruší jedno objednané hlavní jídlo a objedná jiné v jednom požadavku. Jen pro administrátory. | `date`, `from_kind`, `to_kind`, `confirm`; volitelně `entry_id` |
| `strava_cz.refresh` | Požádá o okamžitou obnovu dat. | Volitelně `entry_id` |

U objednání a zrušení je `date` datum ve formátu `YYYY-MM-DD`, `kind` je řetězec `"1"`, `"2"` nebo `"3"` a `confirm` musí být `true`. Služba `change_meal` místo `kind` používá `from_kind` a `to_kind`. Při více načtených účtech zadejte `entry_id` příslušného konfiguračního záznamu; při jediném účtu ho lze vynechat. Jídlo musí být v načteném jídelníčku a musí být možné ho objednat nebo zrušit podle termínů a omezení jídelny.

Následující příklady volání služeb použijte v editoru YAML akce. Datum a druh jídla před použitím změňte. Jde o skutečné zápisové akce, nikoli o simulaci.

```yaml
# Objednání
service: strava_cz.order_meal
data:
  date: "2027-01-11"
  kind: "1"
  confirm: true
  # entry_id: "identifikator_konfiguracniho_zaznamu"
```

```yaml
# Zrušení
service: strava_cz.cancel_meal
data:
  date: "2027-01-11"
  kind: "1"
  confirm: true
  # entry_id: "identifikator_konfiguracniho_zaznamu"
```

```yaml
# Změna oběda: zruší druh 1 a objedná druh 2 v jednom požadavku
service: strava_cz.change_meal
data:
  date: "2027-01-11"
  from_kind: "1"
  to_kind: "2"
  confirm: true
  # entry_id: "identifikator_konfiguracniho_zaznamu"
```

```yaml
# Okamžitá obnova
service: strava_cz.refresh
data: {}
```

## Automatizace

Příklady vytvářejí trvalá oznámení v Home Assistantu. Vložte je jako jednotlivé automatizace v editoru YAML a upravte ID entit podle své instalace. Hotové soubory jsou ve složce [`examples`](examples/): `automation_order_due.yaml`, `automation_low_balance.yaml` a dva blueprinty ve `examples/blueprints/`.

### Upozornění na blížící se termín

```yaml
alias: Strava.cz - blíží se termín objednávky
triggers:
  - trigger: state
    entity_id: binary_sensor.stravnik_order_due
    to: "on"
actions:
  - action: persistent_notification.create
    data:
      title: Objednávka oběda
      message: Zkontrolujte neobjednané dny. Blíží se termín objednání.
```

### Upozornění na nízký zůstatek

```yaml
alias: Strava.cz - nízký zůstatek
triggers:
  - trigger: state
    entity_id: binary_sensor.stravnik_low_balance
    to: "on"
actions:
  - action: persistent_notification.create
    data:
      title: Nízký zůstatek v jídelně
      message: "Zůstatek je {{ state_attr('binary_sensor.stravnik_low_balance', 'balance') }} Kč. Dobijte účet na https://app.strava.cz."
```

### Ranní přehled jídelníčku

```yaml
alias: Strava.cz - dnešní oběd
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - action: persistent_notification.create
    data:
      title: Dnešní oběd
      message: "{{ states('sensor.stravnik_today_meal') }}"
```

## Dashboard

V editoru dashboardu přidejte následující YAML jako kartu. Jde o jednoduchý příklad bez obrázků. ID entit nahraďte skutečnými ID ze své instalace. Hotová varianta je v [`examples/dashboard_strava_cz.yaml`](examples/dashboard_strava_cz.yaml).

```yaml
type: vertical-stack
cards:
  - type: entities
    title: Školní jídelna
    entities:
      - entity: sensor.stravnik_balance
      - entity: sensor.stravnik_today_meal
      - entity: sensor.stravnik_next_meal
      - entity: sensor.stravnik_unordered_days
      - entity: sensor.stravnik_next_deadline
      - entity: binary_sensor.stravnik_order_due
      - entity: binary_sensor.stravnik_low_balance
  - type: calendar
    title: Jídelníček
    entities:
      - calendar.stravnik_menu
```

### Výběr jídla podle názvu

Soubor [`www/strava-cz-meal-picker.js`](www/strava-cz-meal-picker.js) je volitelná vlastní karta. Zobrazí nejbližší školní dny pod sebou a u každého jídla nabídne **Objednat**, **Zrušit** nebo **Změnit**. Uživatel vybírá podle názvu jídla, ne podle kódu `1`/`2`/`3`. Kliknutí na tlačítko provede změnu hned, bez potvrzovacího dialogu.

1. Zkopírujte soubor do `/config/www/strava-cz-meal-picker.js`.
2. V **Nastavení → Dashboardy → ⋮ → Zdroje** přidejte `/local/strava-cz-meal-picker.js?v=1` jako JavaScriptový modul.
3. Přidejte kartu typu **Manual** s obsahem z [`examples/dashboard_meal_picker.yaml`](examples/dashboard_meal_picker.yaml).
4. Nahraďte `entity` a `balance_entity` skutečnými ID.

Skript pro objednání, zrušení a změnu je v [`examples/script_stravnik_upravit_objednavku.yaml`](examples/script_stravnik_upravit_objednavku.yaml). Změna používá `strava_cz.change_meal`, která pošle zrušení i objednávku v jednom požadavku. Jídelna nemusí obě změny aplikovat atomicky; integrace proto stav po zápisu ověří novým přihlášením.

## Omezení, soukromí a řešení potíží

- Integrace používá neoficiální API a není spojena se službou ani provozovatelem Strava.cz. Změny portálu mohou integraci narušit. Podpora závisí také na backendu jídelny S4.
- Jídelna může být offline nebo dočasně nedostupná. Jednotlivý požadavek může trvat až 120 sekund; opakované pokusy a více požadavků mohou celkovou dobu prodloužit. Při potížích ověřte přihlášení na portálu a zkuste to později.
- Backend jídelny vrací u požadavku s jazykem `CS` chybu 504. Klient proto posílá `EN`. Názvy jídel a štítky zůstávají české.
- Stav objednávky a termíny si v případě pochybností ověřte přímo na portálu. Integrace nemůže zaručit dostupnost jídelny ani přijetí změny.
- Diagnostika začerňuje heslo, ale může obsahovat uživatelské jméno, jméno strávníka, údaje o jídelně, zůstatek a jídelníček. Před sdílením ji zkontrolujte a odstraňte osobní údaje. Nezveřejňujte skutečné jídelníčky se jménem dítěte.

## Changelog

Všechny změny a nové verze jsou v souboru [CHANGELOG.md](CHANGELOG.md). GitHub release u každé verze obsahuje stejný seznam změn.

## Licence

[MIT](LICENSE). Copyright (c) 2026 Vojtěch Marvan.

## English

### Summary

An unofficial Home Assistant integration for Strava.cz canteens using the S4 backend. It is not affiliated with Strava.cz. It polls every 30 minutes by default. A request can take up to 120 seconds, and a canteen may be offline.

### Installation

On Home Assistant 2026.11 or newer, open **Settings → Marketplace**, accept the community content warning, choose **Add from link**, enter `https://github.com/Vojta01/ha-strava-cz`, select **Integration**, install it, and restart Home Assistant if prompted. On older versions, copy `custom_components/strava_cz` to `/config/custom_components/` and restart. Then add the integration through the Home Assistant UI using the canteen number, username and password. Credentials are stored in the config entry.

### Entities

The integration provides balance, today’s meal, next meal, unordered days and next deadline sensors; order-due and low-balance problem binary sensors; and a menu calendar. Entity IDs vary by installation. The calendar can also contain days when the canteen does not cook.

### Services

`strava_cz.order_meal` and `strava_cz.cancel_meal` are administrator-only and require `date`, `kind` (`"1"`, `"2"` or `"3"`) and `confirm: true`. `strava_cz.change_meal` cancels one main meal and orders another in one `saveOrders` request; it requires `date`, `from_kind`, `to_kind` and `confirm: true`. `strava_cz.refresh` requests an update. All four accept an optional `entry_id` for selecting an account. The canteen may not apply both rows atomically; the integration verifies the result with a fresh login. Diagnostics redact the password, but can include personal information; review them before sharing.

### Dashboard and examples

The `examples/` directory contains a dashboard, a change script, automations and blueprints. `www/strava-cz-meal-picker.js` is an optional custom card that selects meals by name from the `upcoming_days` attribute. Copy it to `/config/www/` and add it as a dashboard resource; the card is not installed by Marketplace.
