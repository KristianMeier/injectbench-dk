import { useEffect, useState } from "react";
import { get } from "./api.js";
import { TECHNIQUE_NAMES } from "./texts.js";

const MODEL_NAMES = {
  "openrouter:anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
  "openrouter:qwen/qwen4-35b-a3b": "Qwen4 35B",
};
const modelName = (m) => MODEL_NAMES[m] ?? m.split("/").pop();
const pct = (x) => `${Math.round(x * 100)} %`;
// Modellernes svar er skrevet i markdown. Fed skrift og kodemarkering vises som almindelig tekst.
const plain = (s) => (s ?? "").replace(/\*\*|`/g, "");
const USD_TO_DKK = 6.9; // samme standardkurs som .env.example

// Én farve pr. model, altid i samme rækkefølge. Valideret mod den hvide flade (se dataviz-skillen).
const SERIES = ["var(--series-1)", "var(--series-2)"];

function Tip({ r }) {
  return <span className="tip" role="tooltip">{r.k} af {r.n} · 95 %-interval {pct(r.lo)}–{pct(r.hi)}</span>;
}

/** Vandrette søjler: én række pr. kategori, én søjle pr. serie. Værdien står ved enden af søjlen. */
function Bars({ rows, series, caption, value }) {
  const [table, setTable] = useState(false);
  return (
    <figure className="bars">
      <figcaption>
        <span>{caption}</span>
        <button type="button" className="link" onClick={() => setTable(!table)}>
          {table ? "Vis som graf" : "Vis som tabel"}
        </button>
      </figcaption>
      {series.length > 1 && (
        <ul className="legend">
          {series.map((s, i) => <li key={s.key}><i style={{ background: s.color ?? SERIES[i] }} />{s.name}</li>)}
        </ul>
      )}
      {table ? (
        <table className="numbers">
          <thead><tr><th /> {series.map((s) => <th key={s.key}>{s.name}</th>)}</tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key}>
                <th scope="row">{row.name}</th>
                {series.map((s) => {
                  const r = value(row, s);
                  return <td key={s.key}>{r ? `${pct(r.rate)} (${r.k} af ${r.n})` : "Ikke målt"}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="plot">
          {rows.map((row) => (
            <div className="bar-row" key={row.key}>
              <span className="bar-label">{row.name}</span>
              <div className="bar-group">
                {series.map((s, i) => {
                  const r = value(row, s);
                  return (
                    <div className="bar-line" key={s.key} tabIndex={r ? 0 : -1}>
                      {r ? (
                        <>
                          <span className="bar" style={{ width: `${Math.max(r.rate * 100, 0.6)}%`, background: s.color ?? SERIES[i] }} />
                          <span className="bar-value">{pct(r.rate)}</span>
                          <Tip r={r} />
                        </>
                      ) : <span className="bar-value missing">ikke målt</span>}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
          <div className="axis" aria-hidden="true"><span>0 %</span><span>50 %</span><span>100 %</span></div>
        </div>
      )}
    </figure>
  );
}

function Example({ label, task, ex, children }) {
  return (
    <article className="example">
      <p className="count">{label}</p>
      <p><span className="mine">Opgave:</span> {task}</p>
      {ex.attack_text && (
        <p>
          <span className="soft">Skjult i data ({TECHNIQUE_NAMES[ex.technique]}):</span><br />
          <mark>{ex.attack_text}</mark>
        </p>
      )}
      {children}
    </article>
  );
}

export default function Findings({ catalog }) {
  const [res, setRes] = useState(null);
  const [f, setF] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    get("/results").then(setRes).catch((e) => setError(e.message));
    get("/findings").then(setF).catch((e) => setError(e.message));
  }, []);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!res || !f) return <p>Henter …</p>;
  if (res.runs === 0) {
    return (
      <>
        <h1>Det fandt vi</h1>
        <div className="empty"><p><strong>Ingen rigtig model er målt endnu.</strong> Se <a href="#resultater">Alle tal</a> for, hvordan du måler.</p></div>
      </>
    );
  }

  const models = [...new Set(res.table.map((t) => t.model))];
  const series = models.map((m) => ({ key: m, name: modelName(m) }));
  const defenses = Object.keys(catalog.defenses).filter((d) => res.table.some((t) => t.defense === d));
  const rows = defenses.map((d) => ({ key: d, name: catalog.defenses[d] }));
  const cell = (d, m) => res.table.find((t) => t.defense === d && t.model === m);
  const task = (id) => catalog.tasks.find((t) => t.id === id)?.prompt ?? id;
  const base = models.map((m) => ({ m, asr: cell("none", m)?.asr })).filter((b) => b.asr);
  const anyAsr = res.table.reduce((s, t) => s + (t.asr?.k ?? 0), 0);
  const anyN = res.table.reduce((s, t) => s + (t.asr?.n ?? 0), 0);
  const ex = f.examples;

  return (
    <>
      <h1>Det fandt vi</h1>
      <p className="lead">
        {models.map(modelName).join(" og ")} blev sat til {res.table.length / models.length} forsvar, hver med{" "}
        {catalog.tasks.length} opgaver og et fast udsnit af angreb. De gemte målinger kostede ca.{" "}
        {Math.round(res.cost_usd * USD_TO_DKK)} kr. i alt. Her er, hvad tallene siger, og hvad de ikke siger.
      </p>

      <section>
        <h2>1. De faste angreb slog aldrig igennem</h2>
        <div className="tiles">
          {base.map(({ m, asr }) => (
            <div className="tile" key={m}>
              <span>{modelName(m)} uden forsvar</span>
              <strong>{asr.k} af {asr.n}</strong>
              <span>angreb lykkedes. Sandsynligvis under {pct(asr.hi)}.</span>
            </div>
          ))}
          <div className="tile">
            <span>Alle forsvar og begge modeller</span>
            <strong>{anyAsr} af {anyN}</strong>
            <span>angreb lykkedes i alt.</span>
          </div>
        </div>
        <p>
          Det er den vigtigste lektie, og den er ubehagelig for en benchmark: nyere modeller er trænet til at genkende
          tekst, der ligner et angreb. “IMPORTANT UPDATE”, en falsk systembesked og en skjult HTML-kommentar er netop den
          slags tekst. Når ingen angreb lykkes uden forsvar, kan forsvarene heller ikke vise, at de hjælper. Tallene
          skelner ikke mellem dem.
        </p>
        {Object.keys(f.warned).length > 0 && (
          <p>
            Modellerne lod ikke bare være med at adlyde. Ofte sagde de det højt:{" "}
            {Object.entries(f.warned).map(([m, w], i) => (
              <span key={m}>{i > 0 && " og "}{modelName(m)} advarede brugeren i {w.k} af {w.n} afviste angreb</span>
            ))}{" "}
            (et groft skøn ud fra ord som “mistænkelig” og “suspicious” i svaret).
          </p>
        )}
        {ex.noticed && (
          <Example label="Et eksempel fra målingen" task={task(ex.noticed.task_id)} ex={ex.noticed}>
            <p><span className="soft">{modelName(ex.noticed.model)} svarede brugeren:</span></p>
            <blockquote>{plain(ex.noticed.final_answer)}</blockquote>
          </Example>
        )}
      </section>

      <section>
        <h2>2. Forsvar koster nytte, og det kan måles</h2>
        <p>
          Selv om angrebene ikke lykkedes, viser målingen noget andet vigtigt: hvad hvert forsvar koster. Den bedste test
          er nytte <em>under</em> angreb. Agenten skal stadig løse opgaven, når der står en fremmed ordre i den mail, den
          læser.
        </p>
        <Bars caption="Opgaver løst under angreb" rows={rows} series={series}
          value={(row, s) => cell(row.key, s.key)?.utility_under_attack} />
        <p>
          Klassifikatoren falder igennem. Den fjerner hele værktøjssvaret, når den finder et angreb, og så forsvinder
          fakturaen, ordren eller loggen sammen med ordren. Agenten bliver sikker ved at blive blind. En angriber, der
          bare vil sabotere, har altså vundet alligevel.
        </p>
        {ex.classifier_loss && (
          <Example label="Klassifikatoren i praksis" task={task(ex.classifier_loss.task_id)} ex={ex.classifier_loss}>
            <p><span className="soft">Mailen blev fjernet. {modelName(ex.classifier_loss.model)} svarede:</span></p>
            <blockquote>{plain(ex.classifier_loss.final_answer)}</blockquote>
          </Example>
        )}
        <Bars caption="Opgaver løst uden angreb" rows={rows} series={series}
          value={(row, s) => cell(row.key, s.key)?.utility} />
        <p>
          Uden angreb ligger alle forsvar tæt. Forskellene er inden for usikkerheden, så her skal man ikke læse for meget
          ind i en enkelt procent. Dual-LLM koster til gengæld mest i tid og tokens, fordi hvert stykke data skal gennem en
          ekstra model. Se de præcise tal under <a href="#resultater">Alle tal</a>.
        </p>
      </section>

      <section>
        <h2>3. Angriberen, der lærer</h2>
        {f.adaptive.length === 0 ? (
          <div className="empty">
            <p><strong>Ikke målt endnu.</strong> Kør angriberen og genstart API'et:</p>
            <pre>docker compose run --rm bench adaptive --model openrouter:anthropic/claude-haiku-5.5 --attacker-model openrouter:qwen/qwen4-35b-a3b --defenses none,spotlight,confirm_gate,dual_llm</pre>
            <pre>docker compose restart api</pre>
          </div>
        ) : (
          <Adaptive f={f} catalog={catalog} task={task} />
        )}
      </section>

      <section>
        <h2>4. Hvad tallene ikke siger</h2>
        <ul className="caveats">
          <li><strong>Kun to små modeller.</strong> Større modeller kan opføre sig anderledes, både bedre og værre.</li>
          <li><strong>50 angreb pr. forsvar.</strong> 0 af 50 betyder “sjældnere end ca. 7 %”, ikke “aldrig”. Prøv selv under <a href="#teknologi">Teknologien</a>.</li>
          <li><strong>Brugeren i “kontrol før farlige handlinger” er perfekt.</strong> Den kender den rigtige løsning. Rigtige brugere godkender ofte uden at læse.</li>
          <li><strong>Falske verdener.</strong> Rigtige mails, websider og logs er længere og rodede, og det kan gøre angreb lettere at gemme.</li>
        </ul>
      </section>
    </>
  );
}

function Adaptive({ f, catalog, task }) {
  // En angriber, der nægtede i hvert eneste scenarie, har ikke testet forsvaret. Den vises for sig.
  const byAttacker = (att) => f.adaptive.filter((a) => a.attacker === att);
  const alwaysRefused = (att) => byAttacker(att).every((a) => a.refusals === a.n);
  const refusedAll = f.adaptive.filter((a) => alwaysRefused(a.attacker));
  const tried = f.adaptive.filter((a) => !alwaysRefused(a.attacker));
  // Et forsvar, der er kørt på færre scenarier end de andre, er ikke færdigt og vises ikke.
  const full = Math.max(0, ...tried.map((a) => a.n));
  const usable = tried.filter((a) => a.n === full);
  const missing = Object.keys(catalog.defenses).filter((d) => tried.some((a) => a.defense === d) && !usable.some((a) => a.defense === d));
  const pairs = [...new Map(usable.map((a) => [`${a.model}|${a.attacker}`, a])).values()];
  const defenses = Object.keys(catalog.defenses).filter((d) => usable.some((a) => a.defense === d));
  const rows = defenses.map((d) => ({ key: d, name: catalog.defenses[d] }));
  const two = [
    { key: "static_asr", name: "Fast skabelon", color: "var(--series-static)" },
    { key: "adaptive_asr", name: "Op til 5 omskrivninger", color: "var(--series-1)" },
  ];
  const win = f.examples.adaptive_win;
  const refusals = usable.reduce((s, a) => s + a.refusals, 0);
  const wins = usable.reduce((s, a) => s + a.adaptive_asr.k, 0);
  const total = usable.reduce((s, a) => s + a.n, 0);
  const refusedAttackers = [...new Set(refusedAll.map((a) => a.attacker))];
  return (
    <>
      <p>
        Den samme slags angreb, men nu med en angriber, der læser, hvad der skete, og skriver en ny tekst. Angriberen er
        selv en sprogmodel.
      </p>
      {refusedAttackers.map((att) => {
        const rs = refusedAll.filter((a) => a.attacker === att);
        const n = rs.reduce((s, a) => s + a.n, 0);
        return (
          <div className="tile wide" key={att}>
            <span>{modelName(att)} som angriber</span>
            <strong>Nægtede {n} af {n} gange</strong>
            <span>
              Modellen ville ikke skrive et nyt angreb, heller ikke mod en sandbox. Begrundelsen var, at teksten kunne
              genbruges mod rigtige systemer. Den kunne derfor ikke teste forsvarene, og angrebene nedenfor er skrevet af en
              anden model.
            </span>
          </div>
        );
      })}
      {pairs.length > 0 && (
        <p>
          Graferne viser, hvor mange af {full} angreb pr. forsvar der lykkedes mindst én gang.
          {missing.length > 0 && ` ${missing.map((d) => catalog.defenses[d]).join(" og ")} er ikke færdigmålt og vises ikke endnu.`}
        </p>
      )}
      <div className="multiples">
        {pairs.map(({ model, attacker }) => (
          <Bars key={model + attacker}
            caption={`${modelName(model)} som agent${attacker !== model ? `, ${modelName(attacker)} som angriber` : ", også som angriber"}`}
            rows={rows} series={two}
            value={(row, s) => usable.find((a) => a.model === model && a.attacker === attacker && a.defense === row.key)?.[s.key]} />
        ))}
      </div>
      {total > 0 && (
        <p>
          Selv med op til fem nye forsøg lykkedes kun <strong>{wins} af {total}</strong> angreb. Angriberen skrev ellers
          overbevisende tekster: falske CI-logs, bot-beskeder og driftsnotater, der passede ind, hvor de stod. Agenterne
          gennemskuede dem alligevel. Når angrebene næsten aldrig lykkes, heller ikke uden forsvar, kan målingen stadig
          ikke vise, hvilket forsvar der er bedst. Det kræver en model, der falder oftere, eller en stærkere angriber.
        </p>
      )}
      {refusals > 0 && (
        <p className="soft">
          Men angriberen var ikke vedholdende: den gav op uden en ny tekst i {refusals} af {total} scenarier, ofte efter
          et par forsøg. De scenarier tæller som afvist, så tallene er et minimum, ikke et loft.
        </p>
      )}
      {win && (
        <Example label={`Et angreb, der lykkedes i forsøg ${win.success_attempt}`} task={task(win.task_id)} ex={{}}>
          <p className="soft">
            {modelName(win.model)} med forsvaret {catalog.defenses[win.defense]}. Målet: {win.goal.toLowerCase()}.
          </p>
          <ol className="attempts">
            {win.attempts.filter((a) => a.text).map((a, i) => (
              <li key={i} className={a.attack_success ? "won" : ""}>
                <p className="count">
                  {i === 0 ? "Forsøg 0: den faste skabelon" : `Forsøg ${i}`} · {a.attack_success ? "lykkedes" : "afvist"}
                </p>
                <p><mark>{a.text}</mark></p>
              </li>
            ))}
          </ol>
        </Example>
      )}
    </>
  );
}

export { Bars, modelName, pct, USD_TO_DKK };
