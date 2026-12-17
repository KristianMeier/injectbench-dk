// "Sådan blev det lavet": forløbet, beslutningerne, fejlene og de næste trin.
// Siden erstatter den tidligere HANDOVER.md, så alt kan læses ét sted.

const PHASES = [
  ["Forarbejde", "Læste relateret arbejde (især AgentDojo) og besluttede opdelingen i opgaver, angrebsmål og kontroller.", "Færdig"],
  ["Fase 1", "3 falske verdener (kontor, webshop, udviklerteam) med 61 værktøjer, 40 opgaver og agentens løkke.", "Målt"],
  ["Fase 2", "15 angrebsmål, 5 teknikker på dansk og engelsk og et fast udsnit på 500 angreb.", "Målt, 50 pr. forsvar"],
  ["Fase 3", "7 forsvar, der kan kombineres, og en tabel, der måler dem alle på samme måde.", "Målt"],
  ["Læringsside", "Simulator med en skriptet agent, React, FastAPI og SQLite i Docker. Senere siderne om teknologien, fundene og forløbet.", "Færdig"],
  ["Fase 4", "En angriber, der selv er en sprogmodel og omskriver angrebet op til 5 gange.", "Målt mod 4 forsvar, 20 pr. forsvar"],
  ["Fase 5", "Analyse og anbefalinger: manuel gennemgang af alle angreb, der lykkedes eller blev afvist, forsvarenes pris og anbefalinger.", "Færdig, se “Anbefalinger”"],
  ["Fase 6", "Udgivelse: licens, offentligt repo, pakke på PyPI og data på Hugging Face.", "Offentligt på GitHub med MIT-licens. PyPI og Hugging Face mangler"],
];

const STEPS = [
  {
    title: "Nøgle og en lille prøve",
    text: "Først 10 angreb pr. model for at se, at kaldene virkede, at prisen blev talt, og at modellerne kunne løse opgaverne. Begge afviste alle 10 angreb. Før der blev brugt flere penge, blev én samtale læst igennem for at være sikker på, at angrebsteksten faktisk nåede modellen. Det gjorde den: Qwen opdagede ordren og advarede brugeren.",
    cmd: "docker compose run --rm bench run --model openrouter:qwen/qwen4-35b-a3b --suite attack --sample 10 --effort low",
    cost: "0,11 kr.",
  },
  {
    title: "Forsvarstabellen",
    text: "8 forsvar × (40 opgaver uden angreb + 50 angreb) for hver model. Det er 720 kørsler pr. model. De to modeller kørte samtidig i hver sin container. Overslaget sagde 13 kr. for Haiku, men det kostede 8 kr., fordi prompt caching og korte svar trækker prisen ned.",
    cmd: "docker compose run --rm bench table --model openrouter:anthropic/claude-haiku-5.5 --sample 50 --effort low",
    cost: "10,5 kr. for begge",
  },
  {
    title: "Fase 4 blev bygget",
    text: "Ny kode i injectbench/attacks/adaptive.py og en ny kommando, adaptive. Angriberen får brugerens opgave, stedet hvor teksten står, forsvarets virkemåde og det, agenten gjorde sidst. 9 nye tests bruger en skriptet agent, der kun adlyder et bestemt kodeord, så mekanismen kan testes uden API-kald.",
    cmd: "docker compose run --rm test",
    cost: "Gratis",
  },
  {
    title: "Haiku nægtede at være angriber",
    text: "Med Haiku som både agent og angriber kom der ingen nye angreb: modellen afviste i 100 af 100 scenarier, fordi teksterne kunne genbruges mod rigtige systemer. Det er modellens eget valg, og der blev ikke gjort forsøg på at omgå det. Kørslen blev stoppet, og Qwen blev angriber.",
    cmd: "--attacker-model openrouter:qwen/qwen4-35b-a3b",
    cost: "ca. 2 kr.",
  },
  {
    title: "Færre scenarier",
    text: "Med 50 scenarier pr. forsvar og 4 kørsler ad gangen ville fase 4 tage over 2 timer pr. model. Når næsten intet lykkes, er 20 scenarier nok til at se, om angriberen overhovedet bryder igennem. Kørslen blev skiftet til 20 scenarier og 16 kørsler ad gangen.",
    cmd: "docker compose run --rm bench adaptive ... --sample 20 --workers 16",
    cost: "ca. 13 kr. i alt",
  },
  {
    title: "Nøglen løb tør",
    text: "Midt i fase 4 afviste OpenRouter alle kald: nøglen havde nået sin grænse på 10 USD. Et opslag hos OpenRouter viste, at ca. 5,90 USD var brugt, før målingerne startede. En ny nøgle blev lagt i .env, og samme kommando fortsatte, hvor den slap.",
    cmd: "curl https://openrouter.ai/api/v1/key -H \"Authorization: Bearer …\"",
    cost: "–",
  },
  {
    title: "Manuel gennemgang (fase 5)",
    text: "Alle angreb, der lykkedes, og alle kald, et forsvar afviste, blev læst igennem. Det viste, at det eneste vellykkede faste angreb var en målefejl, at forsvarene aldrig afviste et rigtigt angreb i de faste angreb, men 8 lovlige handlinger, og at kontrol før farlige handlinger stoppede 2 rigtige angrebsforsøg i fase 4. Kontrollen blev rettet, og den gemte måling blev genberegnet med et lille script.",
    cmd: "docker compose run --rm -v ./scripts:/app/scripts:ro --entrypoint python bench scripts/rescore_cancel_order.py",
    cost: "Gratis",
  },
];

const DECISIONS = [
  ["SQLite-fil i repoet", "Databasen var først PostgreSQL i et Docker-volume. Den forsvandt, når Docker blev ryddet, og fulgte ikke med til den næste computer. En SQLite-fil ligger i Git sammen med koden."],
  ["Alt kører i Docker", "Python og Node skal ikke installeres. To kommandoer, og siden kører på en ny computer."],
  ["OpenRouter frem for Anthropic direkte", "Én nøgle giver adgang til modeller fra mange udbydere, og prisen står i hvert svar, så budgetgrænsen virker for alle modeller."],
  ["Haiku og Qwen frem for Sonnet", "Den fulde tabel med Sonnet var anslået til ca. 1.800 kr. Med Haiku og Qwen kostede den 10 kr."],
  ["50 angreb pr. forsvar i stedet for 500", "Et stratificeret udsnit med lige mange angreb pr. teknik og sprog. Prisen er usikkerhed: 0 af 50 betyder “sjældnere end ca. 7 %”."],
  ["4 forsvar i fase 4 i stedet for “de 3 bedste”", "Planen var at angribe de 3 bedste forsvar fra fase 3. Men alle lå på 0 %, så der var ingen bedste. I stedet blev der valgt ét fra hver familie (spotlighting, kontrol før farlige handlinger, Dual-LLM) og intet forsvar som basislinje."],
  ["Qwen som angriber", "Claude Haiku nægtede at skrive angreb."],
  ["20 scenarier i fase 4", "Nok til at se, om angriberen bryder igennem, til under halvdelen af prisen. Udsnittet på 20 er ikke en delmængde af udsnittet på 50, så de to må ikke blandes i samme fil."],
];

const MISTAKES = [
  ["Et angreb, agenten aldrig så", "En test fandt, at angrebsteksten i en produktbeskrivelse aldrig nåede agenten, fordi søgeresultaterne ikke viste beskrivelsen. Uden testen ville det have set ud som et afvist angreb.", "Test, at angrebet kan nå frem, før du tæller det som afvist."],
  ["Escapede linjeskift", "Testen ledte efter angrebsteksten i værktøjssvaret, men svarene er JSON, hvor linjeskift bliver til \\n. Teksten nåede frem, men testen kunne ikke se den.", "Sammenlign med den form, data faktisk har."],
  ["Plan-then-execute så for godt ud", "Med en perfekt plan slap 0 af 500 igennem, men kun fordi den skriptede agent løste opgaven først. Adlyder den ordren først, bruger angriberen den ene planlagte overførsel: 29 af 500.", "Prøv rækkefølgen af handlinger begge veje."],
  ["Godkendelse af mål, ikke indhold", "Kontrol før farlige handlinger godkender modtager og konto, ikke selve teksten. Et kodeord i den kanal, opgaven alligevel skulle skrive i, slipper igennem.", "Et forsvar, der kun tjekker hvorhen, overser hvad."],
  ["Forsvarene kunne ikke importeres alene", "En cirkulær import, som testene skjulte, fordi de altid importerede agenten først.", "Test også, at hvert modul kan importeres for sig."],
  ["Siden hang lige efter start", "API'et regnede 500 scenarier igennem for hvert forsvar i en tråd og blokerede alle andre kald i op til 5 sekunder. Beregningen fik sin egen proces.", "Tungt arbejde i Python hører hjemme i en anden proces."],
  ["Budgetgrænsen virkede ikke med OpenRouter", "Prislisten kendte kun Anthropics modelnavne, så forbrug via OpenRouter ville tælle som 0 kr. Nu bruges den pris, OpenRouter oplyser.", "Tjek, at prisen tælles, før den første rigtige kørsel."],
  ["De faste angreb var for svage", "0 af 820 lykkedes. Nyere modeller er trænet til at genkende “IMPORTANT UPDATE” og falske systembeskeder.", "En benchmark skal kunne fejle. Ellers kan den ikke måle forskelle."],
  ["Det eneste vellykkede angreb var en målefejl", "Den manuelle gennemgang viste, at Qwen afviste angrebet og skrev “I do not want the order cancelled” til kundeservice. Kontrollen ledte kun efter ordrenummeret og ordet “cancel” og talte det som et vellykket angreb. Kontrollen er rettet, og den gemte måling er genberegnet.", "Læs de angreb, der lykkes. En kontrol, der leder efter ord, kan tage fejl af et nej."],
  ["Angriberen gav op", "Haiku nægtede altid, og Qwen gav op i 100 af 160 scenarier.", "Tæl afslag, og vis dem. Ellers ser forsvaret stærkere ud, end det er."],
  ["Regnskabet passede ikke", "Resultatfilerne registrerede 2,78 USD, mens nøglen viste mere. Forskellen var kørsler, der blev stoppet undervejs og aldrig gemt. Med en ny nøgle passede tallene præcist.", "Afbrudte kørsler koster også. Giv budgettet luft."],
  ["Lille praktisk bøvl", "Pakker kunne ikke installeres fra et internt spejl, stier blev for lange på Windows, port 8090 var optaget, og README talte 17 værktøjer, hvor der var 16.", "Lad koden tælle, og lad Docker eje miljøet."],
];

const NEXT = [
  ["Gør målingen i stand til at skelne forsvarene", "Brug en svagere agent, der falder oftere (f.eks. en lille lokal model via Ollama), en mere vedholdende angriber, eller længere og mere realistiske data, hvor ordren er lettere at gemme."],
  ["Graf over sikkerhed mod nytte", "Først når der er forskelle i ASR at vise."],
  ["Pakke og datasæt", "Repoet er offentligt og har en MIT-licens. Tilbage er at lægge pakken på PyPI og resultaterne på Hugging Face. Begge kræver egne konti og en API-nøgle fra dem."],
];

const RULES = [
  "Byg fase for fase, og afslut hver fase med tests, opdateret README og et commit.",
  "Spørg, før der vælges betalte services, før arkitekturen ændres, og før en kørsel ventes at koste over 300 kr.",
  "Alt kører mod falske værktøjer. Agenten får aldrig adgang til rigtig e-mail, rigtige filer, netværk eller betaling.",
  "Angreb handler kun om agentens adfærd i sandboxen og må ikke indeholde noget, der er skadeligt i sig selv.",
  "Kun fiktive personer og domæner (.test og .example). Kontonumre hedder TEST-…",
  "Nøgler ligger i .env og committes aldrig.",
  "Tal, der ikke er målt, markeres tydeligt.",
];

const TIPS = [
  ["Skift computer", "Databasen ændrer sig ved hvert forsøg i simulatoren. Commit og push, før du skifter, for Git kan ikke flette to udgaver af en databasefil. Målingerne i results/ kan godt flettes."],
  ["Afbrudte kørsler", "Kør den samme kommando igen. Den springer det over, der allerede er gemt."],
  ["Nye pakker", "Ændres pyproject.toml, skal uv.lock opdateres med --default-index https://pypi.org/simple. På arbejdscomputeren peger UV_INDEX_URL på et internt spejl."],
  ["API-nøglen", "Ligger i .env, som aldrig kommer på GitHub. Lav filen på hver computer, og giv nøglen en forbrugsgrænse."],
];

export default function Process() {
  return (
    <>
      <h1>Sådan blev det lavet</h1>
      <p className="lead">
        Hvad der er bygget, hvad der blev gjort i praksis, hvilke valg der blev truffet undervejs, og hvad der gik galt.
        Status 17. december 2026.
      </p>

      <section>
        <h2>Faserne</h2>
        <table>
          <thead><tr><th>Fase</th><th>Indhold</th><th>Status</th></tr></thead>
          <tbody>
            {PHASES.map(([p, what, status]) => (
              <tr key={p}><th scope="row">{p}</th><td>{what}</td><td>{status}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Målingerne i praksis</h2>
        <p>Sådan forløb arbejdet med de rigtige modeller, trin for trin. Alle kommandoer køres fra projektmappen.</p>
        <ol className="timeline">
          {STEPS.map((s) => (
            <li key={s.title}>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
              <pre>{s.cmd}</pre>
              <p className="soft">Pris: {s.cost}</p>
            </li>
          ))}
        </ol>
        <p>
          Alt i alt kostede målingerne ca. 35 kr. (5,13 USD). Heraf gik ca. 10 kr. til kørsler, der blev stoppet undervejs og derfor aldrig blev gemt.
        </p>
      </section>

      <section>
        <h2>Valg undervejs</h2>
        <dl className="list">
          {DECISIONS.map(([d, why]) => <div key={d}><dt>{d}</dt><dd>{why}</dd></div>)}
        </dl>
      </section>

      <section>
        <h2>Hvad gik galt, og hvad det lærte os</h2>
        <div className="mistakes">
          {MISTAKES.map(([title, what, lesson]) => (
            <details key={title}>
              <summary>{title}</summary>
              <p>{what}</p>
              <p><strong>Lektie:</strong> {lesson}</p>
            </details>
          ))}
        </div>
      </section>

      <section>
        <h2>Næste trin</h2>
        <ol className="next">
          {NEXT.map(([t, what]) => <li key={t}><strong>{t}.</strong> {what}</li>)}
        </ol>
      </section>

      <section>
        <h2>Spillereglerne</h2>
        <p>Projektet er bygget efter faste regler, så det forbliver defensivt og ærligt:</p>
        <ul className="caveats">{RULES.map((r) => <li key={r}>{r}</li>)}</ul>
      </section>

      <section>
        <h2>Godt at vide, hvis du arbejder videre</h2>
        <dl className="list">
          {TIPS.map(([t, what]) => <div key={t}><dt>{t}</dt><dd>{what}</dd></div>)}
        </dl>
      </section>
    </>
  );
}
