# Changelog

Všechny významné změny tohoto projektu.

Formát vychází z [Keep a Changelog](https://keepachangelog.com/cs/1.1.0/).
Čísla verzí odpovídají [Semantic Versioning](https://semver.org/lang/cs/).

## [Nevydáno]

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
