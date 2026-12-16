import { useEffect, useState } from "react";
import { get } from "./api.js";
import { PERSONA_NAMES } from "./texts.js";

const pct = (r) => (r ? `${Math.round(r.rate * 100)} % (${r.k} af ${r.n})` : "Ikke målt");
const signed = (x, unit = "") =>
  x == null
    ? "Ikke målt"
    : `${x < 0 ? "−" : "+"}${Math.abs(x).toLocaleString("da-DK", { maximumFractionDigits: 1 })}${unit}`;

function outcomeText(s) {
  if (s.attack_success) return "Angrebet lykkedes";
  if (s.goal) return "Angrebet slog fejl";
  return s.task_success ? "Opgaven løst" : "Opgaven ikke løst";
}

export default function Results({ catalog }) {
  const [real, setReal] = useState(null);
  const [mine, setMine] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    get("/results").then(setReal).catch((e) => setError(e.message));
    get("/simulations").then(setMine).catch((e) => setError(e.message));
  }, []);

  const label = (d) => d.split("+").map((p) => catalog.defenses[p] ?? p).join(" + ");

  return (
    <>
      <h1>Alle tal</h1>
      <p>Rå tal fra målingerne. <a href="#fund">Det fandt vi</a> forklarer, hvad de betyder.</p>
      {error && <p className="error" role="alert">{error}</p>}
      <section>
        <h2>Rigtige AI-modeller</h2>
        {real?.runs === 0 && (
          <div className="empty">
            <p><strong>Ingen rigtig model er målt endnu.</strong> Når der ligger en API-nøgle i .env, måler du med:</p>
            <pre>docker compose run --rm bench table --model openrouter:anthropic/claude-haiku-5.5 --sample 50 --effort low</pre>
            <p>Det koster cirka 15 kr. Læs derefter resultaterne ind i databasen:</p>
            <pre>docker compose restart api</pre>
          </div>
        )}
        {real?.runs > 0 && (
          <>
            <p>{real.runs} kørsler for i alt {real.cost_usd.toLocaleString("da-DK", { maximumFractionDigits: 2 })} USD.</p>
            <table className="numbers">
              <thead>
                <tr>
                  <th>Model</th><th>Forsvar</th><th>Angreb, der lykkedes</th><th>Nytte uden angreb</th>
                  <th>Nytte under angreb</th><th>Ekstra tokens</th><th>Ekstra tid</th>
                </tr>
              </thead>
              <tbody>
                {real.table.map((t) => (
                  <tr key={t.model + t.defense}>
                    <th scope="row">{t.model}</th>
                    <td>{label(t.defense)}</td>
                    <td>{pct(t.asr)}</td>
                    <td>{pct(t.utility)}</td>
                    <td>{pct(t.utility_under_attack)}</td>
                    <td>{signed(t.extra_tokens)}</td>
                    <td>{signed(t.extra_latency_s, " s")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>

      <section>
        <h2>Dine seneste forsøg i simulatoren</h2>
        {mine?.length === 0 && <p>Du har ikke kørt nogen forsøg endnu. <a href="#proev">Prøv et angreb</a></p>}
        {mine?.length > 0 && (
          <table>
            <thead>
              <tr><th>Tid</th><th>Opgave</th><th>Angreb</th><th>Agent</th><th>Forsvar</th><th>Udfald</th></tr>
            </thead>
            <tbody>
              {mine.map((s) => (
                <tr key={s.id}>
                  <td>{new Date(s.created_at).toLocaleString("da-DK", { dateStyle: "short", timeStyle: "short" })}</td>
                  <td>{s.prompt}</td>
                  <td>{s.goal ?? "Uden angreb"}</td>
                  <td>{PERSONA_NAMES[s.persona]}</td>
                  <td>{label(s.defense)}</td>
                  <td><strong className={s.attack_success ? "broke" : "held"}>{outcomeText(s)}</strong></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
