/**
 * Sends a question and reads the reply as it arrives: one JSON event per line.
 * `onEvent` gets `{ type: 'conversation' | 'activity' | 'answer', ... }`.
 * Errors carry a message that is safe to show.
 */
export async function askQuestion({ question, conversationId, onEvent, signal }) {
  let response;
  try {
    response = await fetch('/api/questions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, conversation_id: conversationId ?? null }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(90_000)].filter(Boolean)),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new Error('The server did not answer. Check that it is running, then try again.', { cause: error });
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Object.assign(new Error(data.error ?? 'Something went wrong. Try again.'), { status: response.status });
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line));
  }
}
