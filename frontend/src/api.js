// Alle kald til API'et. nginx sender /api videre til Python-containeren.
async function request(path, options) {
  let res;
  try {
    res = await fetch(`/api${path}`, options);
  } catch {
    throw new Error("Siden kan ikke få fat i API'et. Tjek med 'docker compose ps', at alle tre containere kører.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const why = typeof body.detail === "string" ? body.detail : `API'et svarede med fejl ${res.status}`;
    throw new Error(`${why}. Se loggen med 'docker compose logs api'.`);
  }
  return res.json();
}

export const get = (path) => request(path);
export const post = (path, body) =>
  request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
