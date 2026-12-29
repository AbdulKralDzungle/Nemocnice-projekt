# Plánování lékařských služeb

Školní Python aplikace pro sestavování rozpisu denních a nočních služeb lékařů. Vstupní údaje, dostupnost, kvalifikace a plánovací omezení jsou načítány z JSON souborů. Vyhledávání lze spustit postupně nebo paralelně ve více samostatných procesech.

## Požadavky a spuštění

Aplikace používá pouze standardní knihovnu Pythonu. Není potřeba instalovat žádné externí balíčky.

Po otevření terminálu v kořenové složce projektu spusťte:

```text
py main.py
```

Aplikace po spuštění pouze načte konfiguraci a zobrazí nabídku. Výpočet se nespustí automaticky; zahájí ho až příkaz **1 – Spustit výpočet**.

Projekt používá `multiprocessing` se startovací metodou `spawn`, takže pracovní procesy vznikají bezpečně i na Windows. Spouštěcí část `main.py` je chráněna podmínkou `if __name__ == "__main__"`.

## Ovládání

Nejprve vyberte zdroj konfigurace:

- **1** – vlastní nemocnice z `data/hospital.json`.
- **2** – jeden z modelových scénářů v `data/scenarios.json`.

U scénářů lze zadat číslo z nabídky nebo jejich kód, například `V01` nebo `O4V`.

Po výběru konfigurace se zobrazí hlavní nabídka:

| Příkaz | Funkce |
|---|---|
| `1` | Spuštění výpočtu |
| `2` | Pozastavení výpočtu |
| `3` | Obnovení výpočtu |
| `4` | Restart od začátku s aktuální konfigurací |
| `5` | Ukončení výpočtu |
| `6` | Zobrazení stavu, počtu řešení a doby běhu |
| `7` | Zobrazení nalezených rozpisů a jejich kontroly |
| `8` | Zobrazení stavů pracovních procesů |
| `9` | Opětovné zobrazení nabídky |
| `10` | Export nalezených rozpisů do JSON |
| `0` | Ukončení aplikace |

Příkazy lze zadávat také textovými aliasy, například `start`, `pause`, `resume`, `restart`, `stop`, `status`, `results`, `workers`, `export` a `exit`.

Příkaz `10` ukládá aktuálně nalezené rozpisy do `data/results.json`. Soubor se vytvoří až při exportu. Samotné výsledky jsou během výpočtu uchovávány v paměti aplikace; po pádu aplikace je proto nelze obnovit pouze z logu.

## Konfigurační soubory

### `data/settings.json`

Určuje způsob vyhledávání, počet pracovních procesů a datum začátku pro modelové scénáře.

Příklad:

```json
{
    "planning_start_date": "2027-01-04",
    "mode": "LIMIT",
    "worker_count": 2,
    "solution_limit": 10,
    "timeout_seconds": null
}
```

Podporované režimy:

- `UNLIMITED` – prohledávání až do vyčerpání všech možností.
- `LIMIT` – ukončení po nalezení zadaného počtu řešení. Vyžaduje `solution_limit`.
- `TIMEOUT` – ukončení po zadaném počtu sekund aktivního výpočtu. Vyžaduje `timeout_seconds`.

Čas strávený ve stavu PAUSED se do limitu TIMEOUT nezapočítává.

`worker_count` musí být kladné celé číslo. `planning_start_date` musí být datum ve formátu `YYYY-MM-DD` a u scénářů musí odpovídat jejich `start_weekday`.

### `data/hospital.json`

Obsahuje vlastní nemocnici a její plánovací data:

- `name` – název nemocnice nebo oddělení.
- `planning_days` – počet plánovaných kalendářních dní.
- `doctors` – lékaři, jejich kvalifikace, nedostupnost, minimální a maximální počet služeb, povolené a preferované typy směn.
- `shifts` – konkrétní směny, jejich datum, typ, počet potřebných lékařů a případné požadované kvalifikace.
- `constraints` – pravidla plánování.

V sekci `constraints` jsou podporovány:

- `date_shift_restrictions` – omezení typů směn konkrétního lékaře v konkrétní den; každá položka obsahuje `doctor_id`, `date` a `allowed_shift_types`.
- `workload.weekly_min_day_shifts` – minimální počet denních služeb konkrétního lékaře v každém plánovaném ISO týdnu.
- `rest.prevent_night_to_day` – zákaz denní směny v den následující po noční.
- `rest.max_shifts_per_day` – maximální počet směn jednoho lékaře za den.
- `rest.max_consecutive_work_days` – maximální počet po sobě jdoucích pracovních dní podle ID lékaře.
- `rest.max_consecutive_night_shifts` – maximální počet po sobě jdoucích nočních směn podle ID lékaře.
- `relationships.required_partners` – lékař musí na každé své směně pracovat alespoň s jedním z uvedených partnerů.
- `relationships.forbidden_pairs` – dvojice lékařů, kteří nesmějí být na stejné směně.
- `relationships.weekend_only_pairs` – dvojice, které mohou být na stejné směně pouze o víkendu.

Typ směny se zapisuje jako `DAY` nebo `NIGHT`. Pokud lékař nemá uvedeno `allowed_shift_types`, může pracovat na obou typech. Pokud má vyplněno `preferred_shifts`, jde pouze o preferenci: solver tyto směny zkouší dříve, ale lékaře z ostatních přípustných řešení nevylučuje.

Všechny datumové hodnoty se zapisují jako `YYYY-MM-DD`. ID lékařů musí být kladná a jedinečná. Kvalifikace jsou textové hodnoty; jejich názvy musí být shodné u lékaře a u požadavku směny.

### `data/scenarios.json`

Obsahuje modelové scénáře `V01`, `VT2`, `VU3`, `O4V` a `R5X`. Každý scénář definuje vlastní lékaře, délku období, vzory směn a omezení. K dispozici je také pomocný scénář `MOJE`.

Scénář používá zejména:

- `planning_days` – délka plánovacího období.
- `start_weekday` – den v týdnu pro začátek období (`0` je pondělí, `6` neděle).
- `doctors` – lékaři a jejich vlastnosti.
- `shift_patterns` – typy směn, dny, na které se vztahují, počet lékařů a kvalifikace.
- `constraints` – stejná skupina plánovacích pravidel jako ve vlastní nemocnici.

Dostupnost scénářů lze určit pomocí `unavailable_day_offsets`, `unavailable_weekdays` a `unavailable_periods`. Omezení typů směn v části plánovacího období lze určit pomocí `shift_type_restrictions`. Preference se zapisují do `preferred_shifts`.

Číselné offsety začínají nulou od prvního dne plánovacího období. Dny v týdnu používají stejné číslování jako `start_weekday`.

## Jak funguje hledání

`Solver` používá rekurzivní prohledávání s návratem (backtracking). Pro jednotlivé směny vybírá kombinace lékařů a průběžně ověřuje omezení. Neplatné větve ukončí dříve, než se sestaví celý rozpis.

`ParallelSolver` rozděluje hledání podle různých kombinací lékařů pro první směnu. Každý pracovní proces prohledává přidělenou část prostoru řešení. Procesy komunikují s hlavním procesem pomocí `multiprocessing.Queue`; pozastavení a ukončení jsou řízeny sdílenými událostmi (`Event`). Výsledky shromažďuje hlavní proces. Rozdělení podle první směny zajišťuje, že stejné řešení není přiděleno více pracovním procesům.

Počet procesů se načítá z `worker_count`. Vyšší počet procesů nemusí vždy znamenat rychlejší výpočet; záleží na velikosti úlohy, počtu dostupných jader a režii komunikace.

## Výsledky, log a testy

- `data/results.json` – soubor vytvořený příkazem `10`; obsahuje export právě nalezených rozpisů.
- `data/application.log` – průběžný log událostí aplikace a pracovních procesů. Zápis se provádí v režimu připojení, s flush a synchronizací souboru, aby již zapsané události zůstaly zachovány i při neočekávaném ukončení.

Testy používají standardní knihovnu `unittest`. Spouštějí se z kořenové složky projektu:

```text
py -m unittest discover -s tests -v
```

Testy ověřují modely, validační pravidla, načítání konfigurace, solver, paralelní procesy, ovládání výpočtu, CLI, export a modelové scénáře.

## Známá omezení

- UNLIMITED může u rozsáhlých úloh najít velmi mnoho rozpisů. Aplikace je aktuálně uchovává v paměti a při exportu je zapisuje do jednoho JSON souboru. U velkých prostorů řešení proto může být limitujícím faktorem operační paměť a velikost výsledného souboru. Pro rozsáhlé úlohy je vhodné použít `LIMIT` nebo `TIMEOUT`.
- Log uchovává historii událostí, ale neukládá rozpracovaný stav algoritmu. Po pádu aplikace nelze automaticky navázat v místě, kde výpočet skončil.
- Stav pracovních procesů je zobrazován jako STARTING, RUNNING, PAUSED, FINISHED nebo ERROR. Aplikace aktuálně neměří procentuální vytížení CPU jednotlivých procesů.
- Synchronizace se používá pro komunikaci mezi procesy a bezpečný zápis do logu; samostatné detailní záznamy každého získání a uvolnění zámku se neukládají.
- Délka denní i noční služby je v této verzi chápána jako 12 hodin podle zadání; délka není individuálně konfigurována pro každou směnu.
- Vstupní údaje se upravují v JSON souborech před zahájením výpočtu. Aplikace zatím neposkytuje samostatný editor těchto údajů přímo v terminálové nabídce.
- Modelová pravidla slouží pro školní projekt a nejsou ověřením souladu se skutečnými zdravotnickými nebo pracovněprávními předpisy.

## Přehled modulů

| Soubor | Odpovědnost |
|---|---|
| `models.py` | Datové modely lékaře, směny, přiřazení, rozpisu a konfigurace. |
| `constraints.py` | Kontrola dostupnosti, kvalifikací, zátěže, odpočinku a vztahů lékařů. |
| `config.py` | Načítání, validace a ukládání JSON konfigurace. |
| `scenarios.py` | Vytváření modelových scénářů z JSON dat. |
| `solver.py` | Sekvenční algoritmus prohledávání. |
| `parallel.py` | Paralelní rozdělení práce mezi procesy a komunikace s nimi. |
| `controller.py` | Spuštění, pozastavení, obnovení, restart, ukončení a sledování výpočtu. |
| `commands.py` | Jednotlivé příkazy uživatelského rozhraní. |
| `cli.py` | Terminálové menu, vstup a výstup pro uživatele. |
| `exporter.py` | Export nalezených rozpisů do JSON. |
| `logger.py` | Trvalý zápis událostí a chyb. |
| `main.py` | Načtení konfigurace a propojení aplikace. |
