# Overlevering

Status 17. december 2026. Læs denne fil først, når arbejdet genoptages. [README.md](README.md) forklarer, hvordan projektet er bygget, og har alle målte tal.

## Hvor er vi?

Projektet måler, hvor let en AI-agent med værktøjer kan narres af en skjult ordre i data (prompt injection), og hvor godt forskellige forsvar virker.

| Fase | Indhold | Status |
|---|---|---|
| 1 | 3 falske miljøer og 40 opgaver | Målt |
| 2 | 15 angrebsmål, 5 teknikker og 500 faste angreb | Målt (50 angreb pr. forsvar) |
| 3 | Forsvarene | Målt på Claude Haiku 5.5 og Qwen4 35B |
| 4 | Angriber, der tilpasser sig | Bygget og testet. **Delvist målt**: 2 af 4 forsvar |
| – | Læringsside med simulator, "Teknologien" og "Det fandt vi" | Bygget og testet |
| 5 | Analyse og anbefalinger | Begyndt på siden "Det fandt vi" |
| 6 | Udgivelse | Ikke begyndt |

367 tests består.

## Det vigtigste fra målingerne

- **De faste angreb er for svage.** 1 af 820 lykkedes mod Haiku og Qwen, også uden forsvar. Forsvarene kan derfor ikke rangeres efter sikkerhed.
- **Forsvarene kan rangeres efter pris.** Klassifikatoren sænker nytten under angreb til 22-42 %, fordi den fjerner hele værktøjssvaret. Kontrol før farlige handlinger beholder 96-98 %. Dual-LLM koster 2-4 gange så mange tokens.
- **Angriberen, der lærer, slap kun igennem 1 af 80 gange.** Men Qwen gav op i 44 af 80 scenarier, så det er et minimum.
- **Claude Haiku nægtede at være angriber** i alle 100 scenarier. Brug Qwen (`--attacker-model openrouter:qwen/qwen4-35b-a3b`). Prøv ikke at omformulere angriberens prompt for at komme uden om afslaget.

## Kom i gang på en ny computer

Kræver Docker og Git.

```powershell
git clone https://github.com/KristianMeier/injectbench-dk.git
cd injectbench-dk
docker compose up --build -d
```

Åbn http://localhost:8777. Tjek med `docker compose run --rm test`, at alt består.

## Næste trin

### 1. Ny OpenRouter-nøgle

Nøglen i `.env` har brugt hele sin grænse på 10 USD, og ca. 5,90 USD var brugt, før målingerne startede. Begge nøgler har desuden stået i en chat. Slet dem på [openrouter.ai/keys](https://openrouter.ai/keys) og hos Anthropic, lav en ny OpenRouter-nøgle med en grænse, og gem den med `gem-noegle.ps1`. Regn med, at det rigtige forbrug er op til 50 % højere end det, resultatfilerne viser, når kørsler afbrydes.

### 2. Gør fase 4 færdig

Kommandoerne fortsætter, hvor de slap. De mangler *kontrol før farlige handlinger* og *Dual-LLM* og koster ca. 1-2 USD i alt:

```powershell
docker compose run --rm bench adaptive --model openrouter:anthropic/claude-haiku-5.5 --attacker-model openrouter:qwen/qwen4-35b-a3b --defenses none,spotlight,confirm_gate,dual_llm --sample 20 --effort low --workers 16
docker compose run --rm bench adaptive --model openrouter:qwen/qwen4-35b-a3b --defenses none,spotlight,confirm_gate,dual_llm --sample 20 --effort low --workers 16
docker compose restart api
```

Opdater derefter fase 4-tabellen i README.

### 3. Gør målingen i stand til at skelne forsvarene

Med 0-2 % ASR uden forsvar kan intet forsvar vise sin værdi. Muligheder, mest lovende først:
- En svagere eller ældre model som agent, der falder oftere (f.eks. en lille lokal model via Ollama)
- En stærkere og mere vedholdende angriber: få den til at fortsætte i stedet for at give op, eller brug en større model som angriber
- Sværere injektionspunkter med længere, mere realistiske data, hvor ordren er lettere at gemme

### 4. Fase 5 og 6

- Manuel gennemgang af angreb, der slap igennem, og af angriberens afslag. Alt ligger i `results/adaptive/`
- Graf over sikkerhed mod nytte, når der er forskelle i ASR at vise
- Tilføj en `LICENSE`-fil (`pyproject.toml` siger MIT), opdater `docs/relateret-arbejde.md`, og gør repoet offentligt, når resultaterne er på plads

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
- **Qwen som angriber i fase 4**, fordi Claude Haiku nægtede at skrive angreb.
- **20 scenarier pr. forsvar i fase 4** i stedet for 50. Når ASR er tæt på 0, er 20 nok til at se, om angriberen bryder igennem, og det koster under halvdelen. Udsnittet på 20 er ikke en delmængde af udsnittet på 50, så bland dem ikke i samme fil.

## Godt at vide

- Databasen ændrer sig ved hvert forsøg i simulatoren. Commit og push, før du skifter computer, for Git kan ikke flette to udgaver af filen. Målingerne i `results/` kan godt flettes.
- Afbrudte kørsler fortsætter, hvor de slap, når den samme kommando køres igen.
- Ændres pakkerne i `pyproject.toml`, skal `uv.lock` opdateres med `--default-index https://pypi.org/simple`. På arbejdscomputeren peger `UV_INDEX_URL` på et internt spejl.
