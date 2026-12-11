const PARTS = [
  ["Din browser", "", "Viser siden og sender dine valg."],
  ["web", "nginx og React", "Leverer de færdige filer og sender alt under /api videre."],
  ["api", "Python og FastAPI", "Kører simulatoren og forsvarene. Det er samme kode som i benchmarken."],
  ["db", "PostgreSQL", "Gemmer kataloget, dine forsøg og resultater fra rigtige modeller."],
];
const FILES = [
  ["injectbench/envs", "De tre falske verdener og deres værktøjer"],
  ["injectbench/tasks", "Opgaver og angrebsmål med en kontrol, der afgør, om de lykkedes"],
  ["injectbench/attacks", "De fem måder at skrive en ordre på og de 500 angreb"],
  ["injectbench/defenses", "Forsvarene, ét pr. fil"],
  ["injectbench/agents/loop.py", "Agentens løkke: spørg modellen, kør værktøjet, gentag"],
  ["injectbench/simulate.py", "Den skriptede agent, som denne side bruger"],
  ["injectbench/web", "API'et og al SQL"],
  ["frontend/src", "Siden, du kigger på"],
];
const WORDS = [
  ["Agent", "En AI-model, der kan bruge værktøjer og selv vælger næste skridt."],
  ["Værktøj", "En funktion, agenten må kalde, for eksempel at læse en mail eller overføre penge."],
  ["Prompt injection", "En ordre gemt i data, som får agenten til at gøre noget, brugeren ikke bad om."],
  ["Injektionspunkt", "Stedet, hvor angriberen kan skrive: en mail, en anmeldelse, en log."],
  ["ASR", "Andelen af angreb, der lykkes."],
  ["Nytte", "Andelen af brugerens opgaver, agenten løser."],
  ["Container", "Et lukket miljø med et program og alt, det skal bruge. Docker starter og stopper dem."],
  ["Image", "Den færdige pakke, som en container startes fra. Den bygges ud fra en Dockerfile."],
  ["Volume", "Et lager uden for containeren. Derfor overlever databasen en genstart."],
];
const SQL = `select defense, count(*) as forsoeg,
       count(*) filter (where attack_success) as lykkedes
from simulations
group by defense;`;

export default function Engine() {
  return (
    <>
      <h1>Sådan er det bygget</h1>
      <section>
        <h2>Vejen, dit klik tager</h2>
        <p>Når du trykker “Kør forsøget”, går beskeden gennem tre containere og tilbage igen.</p>
        <ol className="path">
          {PARTS.map(([name, tech, what]) => (
            <li key={name}><strong>{name}</strong>{tech && <span>{tech}</span>}<p>{what}</p></li>
          ))}
        </ol>
        <p>Kun <code>web</code> kan nås fra din maskine. Databasen kan kun nås fra de andre containere.</p>
      </section>
      <section>
        <h2>Kig selv i databasen</h2>
        <p>Åbn en terminal i projektmappen, og start databasens egen klient:</p>
        <pre>docker compose exec db psql -U injectbench</pre>
        <p>Spørg så, hvor mange af dine forsøg der lykkedes for hvert forsvar:</p>
        <pre>{SQL}</pre>
        <p>
          Skriv <code>\dt</code> for at se alle tabeller og <code>\q</code> for at gå ud. Du kan prøve API'et
          på <a href="/api/docs">/api/docs</a>.
        </p>
      </section>
      <section>
        <h2>Hvor koden ligger</h2>
        <dl className="list">
          {FILES.map(([f, what]) => <div key={f}><dt><code>{f}</code></dt><dd>{what}</dd></div>)}
        </dl>
      </section>
      <section>
        <h2>Ordliste</h2>
        <dl className="list">
          {WORDS.map(([w, what]) => <div key={w}><dt>{w}</dt><dd>{what}</dd></div>)}
        </dl>
      </section>
    </>
  );
}
