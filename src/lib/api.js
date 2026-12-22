/** Calls the server. Errors carry a message that is safe to show, and the HTTP status (0 if there was no answer). */
export async function api(path, { method = 'GET', body, signal, wait = 10_000 } = {}) {
  const timeout = AbortSignal.timeout(wait);
  let response;
  let data;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body && { 'Content-Type': 'application/json' },
      body: body && JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    data = response.status === 204 ? null : await response.json();
  } catch (error) {
    if (signal?.aborted) throw error;
    throw Object.assign(new Error('The server did not answer. Check that it is running, then try again.'), { status: 0 });
  }
  if (!response.ok) throw Object.assign(new Error(data.error ?? 'Something went wrong. Try again.'), { status: response.status });
  return data;
}
