const LOCAL_HOSTS = /^(localhost|127\.0\.0\.1)$/;
const REFUSALS = { 409: 'Une autre enquête est déjà en cours.' };
const CUT_SHORT = "L'enquête s'est arrêtée avant la fin.";

export async function findLiveModel() {
  if (!LOCAL_HOSTS.test(window.location.hostname)) return null;
  try {
    const response = await fetch('api/live');
    const { live, model } = response.ok ? await response.json() : {};
    return live ? model : null;
  } catch {
    return null;
  }
}

async function* readLines(body) {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (pending + value).split('\n');
    pending = lines.pop();
    yield* lines.filter(Boolean);
  }
}

export function startLiveInvestigation(problem, text) {
  const controller = new AbortController();
  let wakeUp = () => {};
  const investigation = {
    steps: [],
    result: null,
    error: null,
    stop: () => controller.abort(),
    async waitForStep(index) {
      while (investigation.steps.length <= index && !investigation.result && !investigation.error) {
        await new Promise((resolve) => (wakeUp = resolve));
      }
    },
  };

  function receive({ steps, done, error }) {
    if (steps) investigation.steps = steps;
    if (done) investigation.result = { ...problem, ...done, live: true };
    if (error) investigation.error = error;
    wakeUp();
  }

  async function follow() {
    const response = await fetch('api/solve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case: problem.n, text }),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(REFUSALS[response.status] || `Le serveur local a répondu ${response.status}.`);
    for await (const line of readLines(response.body)) receive(JSON.parse(line));
    if (!investigation.result && !investigation.error) receive({ error: CUT_SHORT });
  }

  follow().catch((error) => {
    if (error.name !== 'AbortError') receive({ error: error.message });
  });
  return investigation;
}
