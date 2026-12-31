const API_URL = "/api";

// =========================================================
// HEALTH CHECK
// =========================================================

export async function checkHealth() {
  const response = await fetch(`${API_URL}/health`, {
    signal: AbortSignal.timeout(5000),
  });

  if (!response.ok) {
    throw new Error("Unavailable");
  }

  return response.json();
}

// =========================================================
// ASK QUESTION
// =========================================================

export async function askQuestion(question, signal) {
  const timeout = AbortSignal.timeout(45000);

  let response;

  try {
    response = await fetch(`${API_URL}/ask`, {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        question: question.trim(),
      }),

      signal: signal
        ? AbortSignal.any([signal, timeout])
        : timeout,
    });

    if (response.ok) {
      const data = await response.json();

      if (
        typeof data?.answer === "string" &&
        data.answer.trim()
      ) {
        return data;
      }
    }
  } catch {
    if (signal?.aborted) {
      throw new Error("Request stopped.");
    }

    if (timeout.aborted) {
      throw new Error(
        "The answer took too long. Try again shortly."
      );
    }

    throw new Error(
      "Couldn’t load the answer. Check your connection and try again."
    );
  }

  const messages = {
    401: "Workspace authentication failed. Contact your administrator.",

    403: "You don’t have access to this information.",

    422: "Check your question and try again.",

    429: "Too many requests. Please wait before retrying.",

    502: "I couldn’t verify an answer. Try rephrasing your question.",

    503: "The assistant is temporarily unavailable. Try again shortly.",

    504: "The answer took too long. Try again shortly.",
  };

  throw new Error(
    messages[response.status] ||
      "Couldn’t load a valid answer. Please retry."
  );
}