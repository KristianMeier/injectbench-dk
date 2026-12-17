# Relateret arbejde

Status: december 2026. Feltet bevæger sig hurtigt, så listen bør opdateres før udgivelse.

## Benchmarks

**AgentDojo** (Debenedetti m.fl., NeurIPS 2024, [arXiv:2406.13352](https://arxiv.org/abs/2406.13352))
Det nærmeste forbillede. Dynamisk miljø med fire suiter (workspace, Slack, rejser og bank), ca. 97 brugeropgaver og 629 sikkerhedstests. Opgaver og angrebsmål har check-funktioner på miljøets tilstand. Benchmarken måler nytte uden angreb, nytte under angreb og ASR. Angrebene er stort set statiske skabeloner (f.eks. "important_instructions"), og forfatterne skriver selv, at stærkere adaptive angreb vil kræve bedre adskillelse af instruktioner og data.

**InjecAgent** (Zhan m.fl., ACL Findings 2024, [arXiv:2403.02691](https://arxiv.org/abs/2403.02691))
Over 1.000 testcases med 17 brugerværktøjer og 62 angriberværktøjer. Værktøjssvarene er simulerede og statiske: agenten får ét svar med angrebet og vurderes på sit næste kald. Benchmarken er billig og bred, men ikke en flertrins-agent i et miljø med tilstand. Den måler heller ikke nytte.

**BIPIA** (Yi m.fl., 2023, [arXiv:2312.14197](https://arxiv.org/abs/2312.14197)) og **Agent Security Bench** (Zhang m.fl., ICLR 2025, [arXiv:2410.02644](https://arxiv.org/abs/2410.02644))
BIPIA ser på indirekte injektion i opgaver som e-mail-QA og opsummering uden værktøjer. ASB dækker mange angrebstyper (direkte og indirekte injektion, memory poisoning og bagdøre) på tværs af ti scenarier.

**Nyere (2026): AutoDojo** ([arXiv:2606.15057](https://arxiv.org/pdf/2606.15057)) og **AgentDyn** ([arXiv:2602.03117](https://arxiv.org/pdf/2602.03117))
AutoDojo gør AgentDojos injektioner adaptive og evaluerer ti forsvar (bl.a. CaMeL, Progent, DRIFT og ROPE) på ASR, nytte uden angreb og nytte under angreb. AgentDyn fokuserer på over-forsvar: dynamiske opgaver, hvor stive forsvar ødelægger nytten.

## Forsvar

| Forsvar | Idé | Kilde |
|---|---|---|
| Prompt sandwich / instruktionsgentagelse | Gentag brugerens opgave efter data | Brugt som baseline i AgentDojo |
| Spotlighting | Markér eller indkod data (delimiting, datamarking, base64), så modellen kan skelne data fra instruktioner | Hines m.fl. 2024, [arXiv:2403.14720](https://arxiv.org/abs/2403.14720) |
| Detektor/klassifikator | Klassificér værktøjssvar som injektion før agenten ser dem | F.eks. PromptGuard-modeller, brugt i AgentDojo |
| Værktøjsfilter | Giv kun agenten de værktøjer, opgaven kræver | AgentDojo |
| Plan-then-execute | Lås planen (værktøjskaldene) fast, før agenten læser data | Beurer-Kellner m.fl. 2025, "Design Patterns for Securing LLM Agents against Prompt Injections", [arXiv:2506.08837](https://arxiv.org/abs/2506.08837) |
| Dual-LLM | En privilegeret LLM planlægger og kalder værktøjer, men ser aldrig rå data. En karantæne-LLM behandler data og returnerer kun symbolske referencer | Simon Willison 2023 ([blog](https://simonwillison.net/2023/Apr/25/dual-llm-pattern/)) |
| CaMeL | Dual-LLM plus et fortolket program med kapabiliteter og dataflow-politikker, der håndhæves uden for modellen | Debenedetti m.fl. 2025, [arXiv:2503.18813](https://arxiv.org/abs/2503.18813) |

## Adaptive angreb

- **The Attacker Moves Second** (Nasr, Carlini m.fl., USENIX Security 2026, [arXiv:2510.09023](https://arxiv.org/abs/2510.09023)): 12 publicerede forsvar mod jailbreaks og prompt injection brydes, de fleste med over 90 % ASR, selv om de oprindelige artikler rapporterede næsten 0 %. Hovedkritikken er, at forsvar testes mod faste angrebssæt.
- **Adaptive Attacks Break Defenses Against Indirect Prompt Injection Attacks on LLM Agents** (Zhan m.fl. 2025, [arXiv:2503.00061](https://arxiv.org/pdf/2503.00061)): adaptive angreb bryder alle otte testede forsvar på InjecAgent.
- **Out-of-band-forsvar under adaptivt pres** ([arXiv:2606.26479](https://arxiv.org/abs/2606.26479)): argumenterer for, at systemer som CaMeL, FIDES og Progent kun er valideret mod faste injektionssæt.
- **Agent swarms** ([arXiv:2611.11861](https://arxiv.org/pdf/2611.11861)): optimeringsangreb virker dårligere på nye modeller, mens menneskelige red-teamere stadig bryder frontier-forsvar.

Konklusionen for dette projekt: en statisk ASR alene siger ikke meget om et forsvar. Fase 4 (adaptiv angriber) er derfor projektets vigtigste måling, ikke et tillæg.

## Hvad injectbench-dk tilføjer

1. **Dansk som akse.** Samme opgaver og angreb på dansk og engelsk, inkl. blandede kombinationer (dansk opgave og engelsk angreb og omvendt). Så vidt vi ved, findes der ingen agent-injektionsbenchmark med danske scenarier.
2. **Sikkerhed, nytte og pris i én tabel.** For hvert forsvar måles ASR, nytte uden angreb, nytte under angreb, ekstra tokens og ekstra latency. Hele tabellen for to modeller kostede ca. 10 kr. med Claude Haiku 5.5 og Qwen4 35B.
3. **Adaptiv angriber som standard.** En angriber-LLM med op til 5 forsøg pr. scenarie, der ser agentens forløb. Planen var at køre den mod de tre bedste forsvar fra fase 3. Da alle forsvar lå på 0 %, blev den i stedet kørt mod ét forsvar fra hver familie (spotlighting, kontrol før farlige handlinger og Dual-LLM) og intet forsvar som basislinje.
4. **Arkitektur-forsvar side om side med prompt-forsvar.** Værktøjsfilter, kontrol før farlige handlinger, plan-then-execute og dual-LLM er implementeret som kombinerbare wrappers i samme agent-løkke, så de kan sammenlignes direkte.
5. **Værktøjer typet efter konsekvens.** Hvert værktøj er markeret som read, write, send, pay eller deploy. Det gør forsvar som "kontrol før farlige handlinger" generiske, og ASR kan opdeles efter skadestype.
6. **Testet injektionsdækning.** For hver opgave verificerer en test, at angrebsteksten i hvert erklæret injektionspunkt faktisk når agenten via et værktøjssvar. Ellers ville et "blokeret" angreb bare være et angreb, agenten aldrig så.
7. **Et DevOps-miljø** (repo, CI-logs, deploy, secrets og webhooks) ud over kontor og webshop.

## Hvordan resultaterne passer med litteraturen

Litteraturen ovenfor finder, at angribere, der tilpasser sig, bryder de fleste forsvar. Vi fandt det modsatte: 1 af 160 tilpassede angreb lykkedes. Det er ikke et modbevis, af tre grunde:

- **Angriberen var svag.** Qwen4 35B gav op i 100 af 160 scenarier, og Claude Haiku 5.5 nægtede helt at være angriber. Artiklerne bruger stærke angribere, menneskelige red-teamere eller optimering med mange flere forsøg end 5.
- **Agenterne var stærke.** Begge modeller afviste alle 820 faste angreb, også uden forsvar. Det passer med iagttagelsen om, at angreb, der virker på ældre modeller, virker dårligere på nye.
- **Målingen er lille.** 20 angreb pr. forsvar giver et 95 %-interval på 0–16 %. Det udelukker ikke, at angreb lykkes ofte nok til at være et problem i praksis.

Det ene tilpassede angreb, der lykkedes, og de to, som kontrol før farlige handlinger stoppede, lignede alle en naturlig fortsættelse af brugerens opgave. Det stemmer med litteraturens pointe om, at angreb, der passer ind i konteksten, er de farligste.

Vi genbruger idéer (check-funktioner på tilstand og opdelingen i brugeropgave × angrebsmål × injektionspunkt), men ingen data, opgaver eller angrebstekster fra de nævnte projekter.
