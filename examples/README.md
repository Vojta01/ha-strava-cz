# Dashboard a upozornění

Tyto soubory jsou ukázky pro Home Assistant. Nejsou součástí balíčku integrace.
Před použitím nahraďte `stravnik` skutečným názvem zařízení a ověřte ID entit
v **Nástrojích pro vývojáře → Stavy**.

## 1. Dashboard

- `dashboard_strava_cz.yaml` – přehled zůstatku, objednaných dnů, kalendáře a
  skriptu pro změnu objednávky. Vložte ho jako kartu typu **Manual**.
- `dashboard_meal_picker.yaml` – volitelná karta, která vybírá jídlo podle názvu.
  Vyžaduje vlastní kartu z `www/strava-cz-meal-picker.js`.

## 2. Skript pro změnu objednávky

`script_stravnik_upravit_objednavku.yaml` umí objednat, zrušit nebo změnit oběd.
Změna používá službu `strava_cz.change_meal`, která pošle zrušení i objednávku
v jednom požadavku. Po vytvoření skriptu zjistěte jeho skutečné ID
(`script.stravnik_upravit_objednavku`) a doplňte ho do dashboardu.

## 3. Upozornění

- `automation_order_due.yaml` – upozornění, když se blíží termín objednání.
- `automation_low_balance.yaml` – upozornění při nízkém zůstatku.
- `blueprints/strava_cz_order_due.yaml` – stejné upozornění jako blueprint.
- `blueprints/strava_cz_low_balance.yaml` – stejné upozornění jako blueprint.

Blueprinty zkopírujte do `/config/blueprints/automation/strava_cz/` a obnovte
stránku **Nastavení → Automatizace a scény → Blueprinty**. Potom vytvořte
automatizaci z blueprintu a nastavte entitu a notifikační službu. Import
z URL funguje až po zveřejnění souborů na GitHubu.

## 4. Vlastní karta pro výběr jídla

1. Zkopírujte `www/strava-cz-meal-picker.js` do `/config/www/`.
2. Otevřete **Nastavení → Dashboardy → ⋮ → Zdroje** a přidejte
   `/local/strava-cz-meal-picker.js?v=1` jako JavaScriptový modul.
3. Přidejte kartu typu **Manual** s obsahem z `dashboard_meal_picker.yaml`.
4. Nahraďte `entity` a `balance_entity` skutečnými ID.

Karta zobrazí nejbližší školní dny. U každého jídla nabídne **Objednat**,
**Zrušit** nebo **Změnit**. Před každou změnou se zeptá na potvrzení. Služby
`order_meal`, `cancel_meal` a `change_meal` jsou nadále pouze pro administrátory
a vyžadují `confirm: true`.

## 5. Poznámky k bezpečnosti

- Integrace nikdy neobjedná jídlo bez výslovného potvrzení.
- `change_meal` pošle obě řádky v jednom požadavku `saveOrders`, ale jídelna
  nemusí obě změny aplikovat atomicky. Po každé změně integrace ověří stav
  novým přihlášením. Pokud ověření selže, zkontrolujte objednávky na
  `https://app.strava.cz`.
- Upozornění nic neobjednávají. Jen informují.
- Nezveřejňujte dashboardy ani screenshoty se jménem dítěte a jídelnou.
