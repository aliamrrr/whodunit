export async function loadProblems() {
  const response = await fetch('recordings.json');
  if (!response.ok) throw new Error(`recordings: ${response.status}`);
  return response.json();
}

export function replayInvestigation(problem) {
  return {
    steps: problem.steps,
    result: problem,
    error: null,
    waitForStep: async () => {},
    stop() {},
  };
}
