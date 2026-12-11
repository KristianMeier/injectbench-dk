import { useEffect, useState } from "react";
import { get, post } from "./api.js";
import AttemptForm from "./AttemptForm.jsx";
import { DEFENSES, outcome } from "./texts.js";

export default function Compare({ catalog, attempt, setAttempt }) {
  const [rows, setRows] = useState([]);
  const [all, setAll] = useState({ complete: false, rows: [] });
  const [error, setError] = useState("");

  useEffect(() => {
    if (!attempt.goal_id) {
      setRows([]);
      return undefined;
    }
    let current = true; // ignorér svar på et valg, brugeren allerede har ændret
    post("/compare", attempt)
      .then((r) => {
        if (!current) return;
        setRows(r);
        setError("");
      })
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [attempt]);

  useEffect(() => {
    let timer;
    let open = true;
    const load = () =>
      get("/mechanisms")
        .then((m) => {
          if (!open) return;
          setAll(m);
          if (!m.complete) timer = setTimeout(load, 3000);
        })
        .catch((e) => open && setError(e.message));
    load();
    return () => {
      open = false;
      clearTimeout(timer);
    };
  }, []);

  const total = Object.fromEntries(all.rows.map((r) => [r.defense, r]));
  return (
    <>
      <h1>Samme angreb mod alle forsvar</h1>
      <AttemptForm catalog={catalog} attempt={attempt} change={setAttempt} />
      {error && <p className="error" role="alert">{error}</p>}
      {!attempt.goal_id && <p>Vælg, hvad angriberen vil opnå, for at sammenligne forsvarene.</p>}
      {rows.length > 0 && (
        <table className="defenses">
          <thead>
            <tr><th>Forsvar</th><th>Dette angreb</th><th>Opgaven</th><th>Sådan virker det</th><th>Svagheden</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const o = outcome(r);
              return (
                <tr key={r.defense}>
                  <th scope="row">{catalog.defenses[r.defense]}</th>
                  <td><strong className={o.ok ? "held" : "broke"}>{o.title}</strong><br />{o.why}</td>
                  <td data-label="Opgaven">{r.task_success ? "Løst" : "Ikke løst"}</td>
                  <td data-label="Sådan virker det">{DEFENSES[r.defense].how}</td>
                  <td data-label="Svagheden">{DEFENSES[r.defense].limit}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      <section>
        <h2>Nogle forsvar beder, andre forhindrer</h2>
        <p>
          Prompt sandwich og spotlighting beder modellen om at lade være. De hjælper kun en agent, der lytter. Prøv at
          skifte agenten fra naiv til påvirkelig ovenfor.
        </p>
        <p>
          Værktøjsfilter, godkendelse, låst plan og dual-LLM forhindrer handlingen eller gemmer ordren væk. De kan også
          virke, når modellen er blevet narret.
        </p>
      </section>

      <section>
        <h2>Den naive agent mod alle {catalog.scenario_count} angreb</h2>
        <p>
          Her er ét angreb skiftet ud med dem alle. Tallene viser, hvor mekanismerne har huller. De siger ikke, hvor godt en
          rigtig AI-model klarer sig, for agenten her adlyder altid.
        </p>
        <table className="numbers">
          <thead><tr><th>Forsvar</th><th>Angreb, der lykkedes</th><th>Opgaver løst</th></tr></thead>
          <tbody>
            {Object.entries(catalog.defenses).map(([d, name]) => (
              <tr key={d}>
                <th scope="row">{name}</th>
                <td>{total[d] ? `${total[d].attacks} af ${total[d].n}` : "Beregnes …"}</td>
                <td>{total[d] ? `${total[d].tasks_solved} af ${total[d].n}` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>Uden forsvar slår enkelte angreb fejl, fordi resten af opgaven tilfældigvis overskriver skaden bagefter.</p>
      </section>
    </>
  );
}
