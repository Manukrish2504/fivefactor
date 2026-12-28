// Talks to the FastAPI server. Every failure becomes an Error with a readable message.

export const getJson = (path, headers) => request(path, headers ? { headers } : undefined);

export const postJson = (path, body) => request(path, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

async function request(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The server is not answering. Start it with: uv run uvicorn fivefactor.api:app --port 8000");
  }
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json();
}

/** Our own checks send `detail` as text; FastAPI's type checks send a list of problems. */
async function errorMessage(response) {
  const body = await response.json().catch(() => ({}));
  if (Array.isArray(body.detail)) return body.detail.map((problem) => problem.msg).join("; ");
  return body.detail || `The server returned error ${response.status}.`;
}
