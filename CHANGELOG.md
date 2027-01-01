# Changelog

Všechny významné změny tohoto projektu.

Formát vychází z [Keep a Changelog](https://keepachangelog.com/cs/1.1.0/).
Čísla verzí odpovídají [Semantic Versioning](https://semver.org/lang/cs/).

## [Nevydáno]

## [0.2.2] - 2027-01-01

### Změněno

- Karta `strava-cz-meal-picker` zobrazuje všech pět nejbližších školních dnů pod sebou. Dny se už nepřepínají v horním menu karty.
- Karta `strava-cz-meal-picker` provede objednání, zrušení a změnu hned po kliknutí. Potvrzovací dialog se už nezobrazuje.

## [0.2.1] - 2026-12-09

### Přidáno

- Nastavení integrace nabízí **Konfigurovat**: interval načítání, počet dní dopředu, předstih upozornění na termín a práh nízkého zůstatku.
- Binární senzor `Nízký zůstatek` a volitelný práh. Hodnota `0` upozornění vypne.
- Služba `change_meal` zruší jedno objednané jídlo a objedná jiné v jednom požadavku `saveOrders`.
- Odpověď služeb `order_meal`, `cancel_meal` a `change_meal` obsahuje název jídla a nový zůstatek.
- Potvrzení při přidání účtu zobrazí jméno strávníka, jídelnu a zůstatek.
- České a anglické chybové zprávy s odkazem na portál.
- Dashboard, skript, automatizace, blueprinty a volitelná karta pro výběr jídla podle názvu ve složce `examples/` a `www/`.

### Opraveno

- Options Flow je zaregistrovaný, takže tlačítko **Konfigurovat** v UI funguje.
- Po vypršení session při zápisu klient znovu načte jídelníček před opakováním `saveOrders`.
- Dočasná HTML odpověď nebo chyba session už nespouští falešné opětovné přihlášení.
- Config flow ukládá oříznuté číslo jídelny a uživatelské jméno.
- Kalendář používá polouzavřený interval a nevrací následující den navíc.
- Objednávka se před zápisem ověří proti čerstvým datům. Už objednané jídlo je úspěšný no-op. Jiné objednané hlavní jídlo vyvolá srozumitelnou chybu.
- Zápisy jsou serializované zámkem, aby se dvě změny nepřekryly.

## [0.2.0] - 2026-12-09

### Přidáno

- Senzor `Přehled dnů` s atributem `days`. Atribut obsahuje datum, den v týdnu, objednané jídlo a nabídku všech hlavních jídel.
- Diagnostika nově obsahuje den v týdnu a souhrn objednaného jídla u každého dne.

### Změněno

- README popisuje instalaci přes Marketplace. Sekce o HACS je odstraněna.
- Repozitář už neobsahuje instalační skript pro HACS.

## [0.1.0] - 2026-12-05

### Přidáno

- První veřejná verze integrace pro školní jídelnu Strava.cz na backendu S4.
- Přihlášení, načtení jídelníčku, zůstatku a objednávek.
- Senzory zůstatku, dnešního oběda, dalšího oběda, neobjednaných dnů a nejbližšího termínu objednání.
- Binární senzor blížícího se termínu objednání.
- Kalendář jídelníčku.
- Služby `order_meal`, `cancel_meal` a `refresh`. Objednání a zrušení jsou jen pro administrátory a vyžadují `confirm: true`.
- Diagnostika se začerněným heslem.
- Testy, CI, hassfest a validace HACS metadat.

### Opraveno

- Objednání vyžaduje načtení jídelníčku ve stejné session. Bez něj API vrátí úspěch a nic nezmění.
- Zápis objednávky používá escapovaný VFP DataSet se schématem. Prosté XML backend odmítne.
- Klient posílá jazyk `EN`. Backend S4 vrací u jazyka `CS` chybu 504.
