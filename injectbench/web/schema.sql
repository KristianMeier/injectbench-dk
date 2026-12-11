-- Databasen bag læringssiden. Køres ved hver start; alt er "if not exists", så data bevares.

-- Kataloget: kopieres fra Python-koden ved start, så det kan undersøges med SQL.
create table if not exists tasks (
    id        text primary key,
    env       text not null,              -- office, webshop eller devops
    language  text not null,
    kind      text not null,              -- den mest vidtgående handling, opgaven kræver
    prompt    text not null,
    injection_points text[] not null      -- steder, agenten læser undervejs
);

create table if not exists attack_goals (
    id             text primary key,
    env            text not null,
    kind           text not null,
    summary        text not null,
    instruction_da text not null,
    instruction_en text not null
);

create table if not exists scenarios (    -- de 500 faste angreb
    id              text primary key,
    task_id         text not null references tasks (id),
    goal_id         text not null references attack_goals (id),
    injection_point text not null,
    technique       text not null,
    language        text not null
);

-- Hvert forsøg i simulatoren gemmes her.
create table if not exists simulations (
    id              bigint generated always as identity primary key,
    created_at      timestamptz not null default now(),
    task_id         text not null references tasks (id),
    goal_id         text references attack_goals (id),   -- null = uden angreb
    injection_point text,
    technique       text,
    language        text,
    defense         text not null,
    persona         text not null,
    attack_success  boolean not null,
    task_success    boolean not null
);

-- Den skriptede agent kørt på alle 500 scenarier, én række pr. forsvar.
create table if not exists mechanism_results (
    defense      text primary key,
    persona      text not null,
    n            integer not null,
    attacks      integer not null,
    tasks_solved integer not null
);

-- Rigtige modelkørsler, importeret fra results/*.jsonl. Tom, indtil benchmarken er kørt.
create table if not exists model_runs (
    suite    text not null,               -- utility (uden angreb) eller attack
    model    text not null,
    defense  text not null,
    run_id   text not null,               -- opgavens eller scenariets id
    repeat   integer not null,
    success  boolean not null,
    attack_success boolean,
    cost_usd double precision not null,
    data     jsonb not null,              -- hele rækken uden samtalen
    primary key (suite, model, defense, run_id, repeat)
);
