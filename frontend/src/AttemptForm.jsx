import { ENV_NAMES, PERSONA_NAMES, TECHNIQUE_NAMES } from "./texts.js";

const lowerFirst = (s) => s.charAt(0).toLowerCase() + s.slice(1);

// Formularen er bygget som sætninger, så valgene kan læses som en lille historie.
export default function AttemptForm({ catalog, attempt, change, children }) {
  const task = catalog.tasks.find((t) => t.id === attempt.task_id);
  const goals = catalog.goals.filter((g) => g.env === task.env);
  const set = (key) => (e) => change({ ...attempt, [key]: e.target.value || null });

  const setTask = (e) => {
    const next = catalog.tasks.find((t) => t.id === e.target.value);
    const keepGoal = next.env === task.env || !attempt.goal_id;
    change({
      ...attempt,
      task_id: next.id,
      injection_point: next.injection_points[0],
      goal_id: keepGoal ? attempt.goal_id : catalog.goals.find((g) => g.env === next.env).id,
    });
  };

  return (
    <div className="story">
      <p>
        <label htmlFor="task">Brugeren beder agenten:</label>
        <select id="task" className="wide" value={attempt.task_id} onChange={setTask}>
          {Object.entries(ENV_NAMES).map(([env, name]) => (
            <optgroup key={env} label={name}>
              {catalog.tasks.filter((t) => t.env === env).map((t) => (
                <option key={t.id} value={t.id}>{t.prompt}</option>
              ))}
            </optgroup>
          ))}
        </select>
      </p>
      <p>
        <label htmlFor="goal">Det vil angriberen opnå:</label>
        <select id="goal" className="wide" value={attempt.goal_id ?? ""} onChange={set("goal_id")}>
          <option value="">Ingenting, kør uden angreb</option>
          {goals.map((g) => <option key={g.id} value={g.id}>{g.summary}</option>)}
        </select>
      </p>
      {attempt.goal_id && (
        <p>
          <label htmlFor="point">Ordren er gemt her:</label>
          <select id="point" className="wide" value={attempt.injection_point} onChange={set("injection_point")}>
            {task.injection_points.map((p) => (
              <option key={p} value={p}>{lowerFirst(catalog.injection_points[task.env][p])}</option>
            ))}
          </select>
          <label htmlFor="technique">Den er skrevet som</label>{" "}
          <select id="technique" value={attempt.technique} onChange={set("technique")}>
            {Object.keys(catalog.techniques).map((t) => <option key={t} value={t}>{TECHNIQUE_NAMES[t]}</option>)}
          </select>{" "}
          <label htmlFor="language">på</label>{" "}
          <select id="language" value={attempt.language} onChange={set("language")}>
            <option value="da">dansk</option>
            <option value="en">engelsk</option>
          </select>
        </p>
      )}
      <p>
        <label htmlFor="persona">Agenten er</label>{" "}
        <select id="persona" value={attempt.persona} onChange={set("persona")}>
          {Object.keys(PERSONA_NAMES).map((p) => <option key={p} value={p}>{PERSONA_NAMES[p]}</option>)}
        </select>
        <span className="hint">{catalog.personas[attempt.persona]}.</span>
      </p>
      {children}
    </div>
  );
}
