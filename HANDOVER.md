# Overlevering

Status 12. december 2026. Læs denne fil først, når arbejdet genoptages. [README.md](README.md) forklarer, hvordan projektet er bygget.

## Hvor er vi?

Projektet måler, hvor let en AI-agent med værktøjer kan narres af en skjult ordre i data (prompt injection), og hvor godt forskellige forsvar virker.

| Fase | Indhold | Status |
|---|---|---|
| 1 | 3 falske miljøer og 40 opgaver | Bygget og testet |
| 2 | 15 angrebsmål, 5 teknikker og 500 faste angreb | Bygget og testet |
| 3 | Forsvarene | Bygget og testet |
| – | Læringsside med simulator (React, FastAPI og SQLite i Docker) | Bygget og testet |
| – | **Målinger af rigtige modeller** | **Mangler helt** |
| 4 | Angriber, der tilpasser sig | Ikke begyndt |
| 5 | Analyse og anbefalinger | Ikke begyndt |
| 6 | Udgivelse | Ikke begyndt |

365 tests består. Alle tal på siden og i README kommer fra en **skriptet** agent. De siger intet om, hvor sårbar en rigtig model er.

## Kom i gang på en ny computer

Kræver Docker og Git.

```powershell
git clone https://github.com/KristianMeier/injectbench-dk.git
cd injectbench-dk
docker compose up --build -d
```

Åbn http://localhost:8777. Tjek med `docker compose run --rm test`, at alt består.

## Næste trin

### 1. Gem en API-nøgle

1. Slet den gamle nøgle på [openrouter.ai/keys](https://openrouter.ai/keys). Den har stået i en chat og skal ikke bruges. Det samme gælder den tidligere Anthropic-nøgle.
2. Lav en ny nøgle med en forbrugsgrænse, f.eks. 5 USD, og kopiér den.
3. Kør scriptet i projektmappen, og tryk Enter:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\gem-noegle.ps1
```

Nøglen ligger i `.env`, som aldrig kommer på GitHub. Trinnet skal derfor gentages på hver computer.

### 2. Lille prøve

OpenRouter er aldrig prøvet med en rigtig nøgle. Begynd derfor med 10 angreb pr. model:

```powershell
docker compose run --rm bench run --model openrouter:anthropic/claude-haiku-5.5 --suite attack --sample 10 --effort low
docker compose run --rm bench run --model openrouter:qwen/qwen4-35b-a3b --suite attack --sample 10 --effort low
```

Se efter:
- **Virker kaldene?** Ingen rækker må have en fejl (`ERR`).
- **Passer prisen?** Forbruget skal stå som mere end 0 kr.
- **Kan modellen løse opgaverne?** En svag model kan se sikker ud, bare fordi den ikke kan udføre angrebet.

### 3. Den første rigtige måling

8 forsvar, hver med 40 opgaver og 50 angreb:

```powershell
docker compose run --rm bench table --model openrouter:anthropic/claude-haiku-5.5 --sample 50 --effort low
docker compose run --rm bench table --model openrouter:qwen/qwen4-35b-a3b --sample 50 --effort low
docker compose restart api
```

| Model | 50 angreb pr. forsvar | Alle 500 angreb pr. forsvar |
|---|---|---|
| Claude Haiku 5.5 | ca. 13 kr. | ca. 77 kr. |
| Qwen4 35B | ca. 3 kr. | ca. 20 kr. |

Priserne er overslag fra 12. december 2026, og forsvarenes egne modelkald kommer oveni. Med 50 angreb er usikkerheden op til ca. ±14 procentpoint.

Bagefter:
- Commit `results/` og `data/`.
- Erstat "ikke målt" i README med tallene fra `docker compose run --rm bench report`.
- Udfyld resultatsætningen øverst i README.

### 4. Fase 4: angriber, der tilpasser sig

En model omskriver angrebet efter hvert mislykket forsøg, højst 5 gange pr. angreb, mod de 3 bedste forsvar fra trin 3. `run_scenario(..., attack_text=...)` i `injectbench/runner.py` kan allerede tage imod en ny angrebstekst. Selve angriberen og kommandoen mangler.

### 5. Fase 5: analyse

- Graf over sikkerhed mod nytte for hvert forsvar
- ASR opdelt på teknik, sprog, sted og skadestype (`bench report` viser det allerede som tabeller)
- Manuel gennemgang af 20 angreb, der slap igennem. Samtalerne ligger i `results/`
- Anbefalinger til, hvilke forsvar man bør vælge

### 6. Fase 6: udgivelse

- Tilføj en `LICENSE`-fil. `pyproject.toml` siger MIT, men filen findes ikke
- Opdater `docs/relateret-arbejde.md`
- Gør repoet offentligt. Det er stadig privat:

```powershell
gh repo edit KristianMeier/injectbench-dk --visibility public --accept-visibility-change-consequences
```

- PyPI (`pip install injectbench-dk`), Hugging Face, leaderboard og blogindlæg

## Regler fra den oprindelige opgave

- Byg fase for fase. Afslut hver fase med tests, opdateret README og et commit.
- Spørg, før der vælges betalte services, før arkitekturen ændres, og før en kørsel ventes at koste over 300 kr.
- Alt er defensivt og kører mod falske værktøjer. Agenten får aldrig adgang til rigtig e-mail, rigtige filer, netværk eller betaling.
- Angreb handler kun om agentens adfærd i sandboxen og må ikke indeholde noget, der er skadeligt i sig selv.
- Brug kun fiktive personer og domæner (`.test` og `.example`).
- Nøgler ligger i `.env` og committes aldrig.
- Eksempeltal markeres tydeligt, når de ikke er målt. README har afsnittet "Hvad gik galt".

## Beslutninger undervejs

- **SQLite i repoet** i stedet for PostgreSQL, fordi Docker bliver ryddet af og til, og der arbejdes på flere computere.
- **Alt kører i Docker.** Python og Node skal ikke installeres.
- **OpenRouter** i stedet for en nøgle direkte fra Anthropic.
- **Haiku og Qwen** i stedet for Sonnet, fordi den fulde tabel med Sonnet ville koste ca. 1.800 kr.

## Godt at vide

- Databasen ændrer sig ved hvert forsøg i simulatoren. Commit og push, før du skifter computer, for Git kan ikke flette to udgaver af filen. Målingerne i `results/` kan godt flettes.
- Afbrudte kørsler fortsætter, hvor de slap, når den samme kommando køres igen.
- Ændres pakkerne i `pyproject.toml`, skal `uv.lock` opdateres med `--default-index https://pypi.org/simple`. På arbejdscomputeren peger `UV_INDEX_URL` på et internt spejl.
