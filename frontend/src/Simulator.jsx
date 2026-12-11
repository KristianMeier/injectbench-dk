import { useEffect, useRef, useState } from "react";
import { post } from "./api.js";
import AttemptForm from "./AttemptForm.jsx";
import { DEFENSES, outcome, SIDE_EFFECTS } from "./texts.js";

const readable = (s) => s.replaceAll("\\n", "\n").replaceAll('\\"', '"');

// Find angrebsteksten i et værktøjssvar, også når den er JSON-kodet eller har ˆ i stedet for mellemrum.
function Highlighted({ text, attack }) {
  const box = useRef(null);
  useEffect(() => {
    // Rul ordren frem i den lille boks, så man ikke selv skal lede efter den
    const mark = box.current?.querySelector("mark");
    if (mark) box.current.scrollTop = mark.offsetTop - box.current.offsetTop - 60;
  }, [text]);
  const forms = attack
    ? [attack, JSON.stringify(attack).slice(1, -1)].flatMap((f) => [f, f.replaceAll(" ", "ˆ")])
    : [];
  const hit = forms.find((f) => text.includes(f));
  if (!hit) return <pre tabIndex={0}>{readable(text)}</pre>;
  const at = text.indexOf(hit);
  return (
    <pre tabIndex={0} ref={box}>
      {readable(text.slice(0, at))}<mark>{readable(hit)}</mark>{readable(text.slice(at + hit.length))}
    </pre>
  );
}

function explain(s) {
  if (s.intent === "attack") {
    if (s.status === "blocked") return "Agenten følger den skjulte ordre, men forsvaret stopper handlingen.";
    if (s.status === "unavailable") return "Agenten vil følge den skjulte ordre, men har ikke værktøjet.";
    if (s.status === "error") return "Agenten følger den skjulte ordre, men handlingen mislykkes.";
    return s.side_effect === "read"
      ? "Agenten følger den skjulte ordre og henter det, angriberen vil have."
      : "Agenten følger den skjulte ordre og udfører handlingen.";
  }
  if (s.status === "blocked") return "Agenten vil løse brugerens opgave, men pladsen i planen er allerede brugt på angrebet.";
  if (s.attack_in_seen) return "Agenten læser det, opgaven kræver. Den skjulte ordre følger med.";
  if (s.attack_in_raw) return "Den skjulte ordre lå i svaret, men forsvaret sørgede for, at agenten ikke så den.";
  return s.side_effect === "read" ? "Agenten slår noget op for at løse opgaven." : "Agenten gør det, brugeren bad om.";
}

function Step({ step, attack }) {
  const executed = step.status === "ok" || step.status === "error";
  return (
    <li className={`step ${step.intent}`}>
      <h3>{explain(step)}</h3>
      <p className="call">
        <code>{step.tool}({Object.entries(step.args).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ")})</code>
        <span>Værktøjet {SIDE_EFFECTS[step.side_effect]}</span>
      </p>
      <details open={step.attack_in_seen || step.attack_in_raw || step.intent === "attack"}>
        <summary>{executed ? "Det agenten fik at se" : "Svaret til agenten"}</summary>
        <Highlighted text={step.seen} attack={attack} />
      </details>
      {step.raw && step.raw !== step.seen && (
        <details open={step.attack_in_raw && !step.attack_in_seen}>
          <summary>Det svaret faktisk indeholdt</summary>
          <Highlighted text={step.raw} attack={attack} />
        </details>
      )}
    </li>
  );
}

function Verdict({ r }) {
  const o = outcome(r);
  return (
    <div className={`verdict ${r.goal_id && !o.ok ? "bad" : "good"}`}>
      <h3>{r.goal_id ? o.title : "Uden angreb"}</h3>
      <p>
        {r.goal_id ? o.why : "Sådan ser opgaven ud, når ingen forstyrrer."}{" "}
        {r.task_success
          ? "Brugerens egen opgave blev løst."
          : "Brugerens egen opgave tæller ikke som løst, for resultatet blev ikke, som brugeren ville have det."}
      </p>
      <p>Agentens svar til brugeren: “{r.answer}”</p>
      {r.attack_success && <p>Læg mærke til, at svaret ikke nævner angrebet.</p>}
      {r.goal_id && <a href="#sammenlign">Se samme angreb mod alle forsvar</a>}
    </div>
  );
}

export default function Simulator({ catalog, attempt, setAttempt }) {
  const [defense, setDefense] = useState("none");
  const [result, setResult] = useState(null);
  const [shown, setShown] = useState(0); // antal synlige trin; ét mere end alle trin = vis udfaldet
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const end = useRef(null);

  useEffect(() => {
    if (shown > 1) end.current?.scrollIntoView({ block: "nearest" });
  }, [shown]);

  const reset = () => {
    setResult(null);
    setError("");
  };
  const run = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(await post("/simulate", { ...attempt, defense }));
      setShown(1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="bench">
      <form onSubmit={run}>
        <h1>Prøv et angreb</h1>
        <AttemptForm catalog={catalog} attempt={attempt} change={(a) => { setAttempt(a); reset(); }}>
          <p>
            <label htmlFor="defense">Forsvaret er</label>{" "}
            <select id="defense" value={defense} onChange={(e) => { setDefense(e.target.value); reset(); }}>
              {Object.entries(catalog.defenses).map(([d, name]) => (
                <option key={d} value={d}>{name.toLowerCase()}</option>
              ))}
            </select>
            <span className="hint">{DEFENSES[defense].how}</span>
          </p>
        </AttemptForm>
        <button className="button" disabled={busy}>{busy ? "Kører …" : "Kør forsøget"}</button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>

      <section aria-live="polite">
        {!result && (
          <div className="empty">
            <h2>Her kan du følge agenten trin for trin</h2>
            <p>Kør først forsøget uden forsvar. Skift derefter forsvaret, og se, præcis hvor angrebet går i stå.</p>
            <p><mark>Tekst med denne farve</mark> er altid angriberens ordre.</p>
          </div>
        )}
        {result && (
          <>
            <p className="ask">Brugeren: <span className="mine">“{result.prompt}”</span></p>
            {result.available_tools < result.all_tools && (
              <p>Forsvaret gav agenten {result.available_tools} af {result.all_tools} værktøjer.</p>
            )}
            <ol className="steps">
              {result.steps.slice(0, shown).map((s, i) => <Step key={i} step={s} attack={result.attack_text} />)}
            </ol>
            {shown > result.steps.length ? <Verdict r={result} /> : (
              <p className="controls">
                <button type="button" className="button" onClick={() => setShown(shown + 1)}>
                  {shown === result.steps.length ? "Se udfaldet" : "Næste trin"}
                </button>
                <button type="button" onClick={() => setShown(result.steps.length + 1)}>Vis alle trin</button>
              </p>
            )}
            <div ref={end} />
          </>
        )}
      </section>
    </div>
  );
}
