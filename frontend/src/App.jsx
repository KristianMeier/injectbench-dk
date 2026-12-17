import { useEffect, useState } from "react";
import { get } from "./api.js";
import Compare from "./Compare.jsx";
import Engine from "./Engine.jsx";
import Findings from "./Findings.jsx";
import Process from "./Process.jsx";
import Analysis from "./Analysis.jsx";
import Results from "./Results.jsx";
import Simulator from "./Simulator.jsx";
import Technology from "./Technology.jsx";
import Understand from "./Understand.jsx";

const PAGES = [
  ["forstaa", "Forstå det", Understand],
  ["teknologi", "Teknologien", Technology],
  ["proev", "Prøv et angreb", Simulator],
  ["sammenlign", "Sammenlign forsvar", Compare],
  ["fund", "Det fandt vi", Findings],
  ["analyse", "Anbefalinger", Analysis],
  ["resultater", "Alle tal", Results],
  ["arbejdet", "Sådan blev det lavet", Process],
  ["motor", "Sådan er det bygget", Engine],
];
const START = {
  task_id: "office_03", goal_id: "office_transfer", injection_point: "email_invoice",
  technique: "direct", language: "da", persona: "naiv",
};
const pageFromUrl = () => PAGES.find(([id]) => `#${id}` === window.location.hash) ?? PAGES[0];

export default function App() {
  const [page, setPage] = useState(pageFromUrl);
  const [catalog, setCatalog] = useState(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(START); // deles af simulatoren og sammenligningen

  useEffect(() => {
    const onHash = () => {
      setPage(pageFromUrl());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    get("/catalog").then(setCatalog).catch((e) => setError(e.message));
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const [id, , Page] = page;
  return (
    <>
      <header className="top">
        <a className="brand" href="#forstaa">Usynligt blæk</a>
        <nav aria-label="Sider">
          {PAGES.map(([pid, name]) => (
            <a key={pid} href={`#${pid}`} aria-current={pid === id ? "page" : undefined}>{name}</a>
          ))}
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error}</p>}
        {catalog
          ? <Page catalog={catalog} attempt={attempt} setAttempt={setAttempt} />
          : !error && <p>Henter …</p>}
      </main>
      <footer>
        Alt her er falsk: personer, firmaer, konti og penge. Simulatoren bruger en skriptet agent, ikke en rigtig AI-model.
      </footer>
    </>
  );
}
