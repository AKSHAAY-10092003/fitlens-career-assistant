import { useEffect, useRef, useState } from "react";
import { ArrowUp, MessageSquarePlus, Sparkles } from "lucide-react";
import { api } from "../api";
import type { ChatMessage, JobSummary } from "../types";
import { Markdown, Spinner } from "./ui";

function suggestions(jobs: JobSummary[]): string[] {
  if (!jobs.length) return ["What are my strongest skills?", "How can I improve my resume?"];
  const first = jobs[0];
  const s = [
    `What skills am I missing for Job #${first.number}?`,
    `How should I prepare for the Job #${first.number} interview?`,
  ];
  if (jobs.length > 1) {
    s.unshift("Which job fits me best, and why?");
    s.push(`How does my experience align with Job #${jobs[1].number}?`);
  } else {
    s.push("How can I improve my resume for this job?");
  }
  return s;
}

export function Chat({
  jobs,
  hasResume,
  onOpenJob,
}: {
  jobs: JobSummary[];
  hasResume: boolean;
  onOpenJob: (id: string) => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatId, setChatId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Block body on purpose: newer browsers return a Promise from scrollIntoView, and React would
    // treat any returned value as the effect's cleanup function and crash on the next render.
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: message }]);
    setBusy(true);
    try {
      const res = await api.chat(message, chatId);
      setChatId(res.chat_id);
      setMessages((m) => [
        ...m,
        { role: "assistant", content: res.reply, intent: res.intent, jobsUsed: res.jobs_used },
      ]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: (e as Error).message, error: true }]);
    } finally {
      setBusy(false);
    }
  }

  function newChat() {
    setMessages([]);
    setChatId(null);
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-stone-200 px-6 py-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Step 3 · Ask anything</h2>
        {messages.length > 0 && (
          <button onClick={newChat} className="flex items-center gap-1 text-xs text-stone-500 hover:text-ink">
            <MessageSquarePlus size={14} /> New chat
          </button>
        )}
      </div>

      <div className="scrollbar-thin flex-1 overflow-y-auto px-6 py-6">
        {messages.length === 0 ? (
          <div className="mx-auto mt-10 max-w-lg text-center">
            <Sparkles className="mx-auto mb-3 text-moss" />
            <h3 className="font-display text-3xl">How do you fit these roles?</h3>
            <p className="mt-2 text-sm text-stone-600">
              {hasResume
                ? jobs.length
                  ? "Ask about fit, skill gaps, how your experience lines up, or how to prepare for interviews."
                  : "Add a few job descriptions on the left, then ask how you compare."
                : "Start by uploading your resume on the left."}
            </p>
            {hasResume && (
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                {suggestions(jobs).map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    className="rounded-full border border-stone-300 bg-white px-3 py-1.5 text-sm text-stone-700 transition hover:border-moss hover:text-ink"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5">
            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="flex justify-end">
                  <div className="max-w-[80%] rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-sm text-white">
                    {m.content}
                  </div>
                </div>
              ) : (
                <div key={i} className="flex justify-start">
                  <div
                    className={`max-w-[90%] rounded-2xl rounded-bl-md px-4 py-3 ${
                      m.error ? "bg-rose-50 text-sm text-rose-800" : "border border-stone-200 bg-white"
                    }`}
                  >
                    {m.error ? m.content : <Markdown>{m.content}</Markdown>}
                    {(m.jobsUsed?.length || m.intent === "blocked") && (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-stone-100 pt-2">
                        {m.intent === "blocked" && (
                          <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[11px] text-rose-800">
                            Request blocked by guardrail
                          </span>
                        )}
                        {m.jobsUsed?.length ? <span className="text-[11px] text-stone-500">Sources:</span> : null}
                        {m.jobsUsed?.map((j) => (
                          <button
                            key={j.id}
                            onClick={() => onOpenJob(j.id)}
                            className="rounded-full bg-stone-100 px-2 py-0.5 text-[11px] text-stone-700 hover:bg-lime-100"
                          >
                            Job #{j.number} · {j.title}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ),
            )}
            {busy && (
              <div className="flex items-center gap-2 text-sm text-stone-500">
                <Spinner className="h-3 w-3" /> Thinking…
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
        className="border-t border-stone-200 bg-white px-6 py-4"
      >
        <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-stone-300 bg-white px-3 py-2 focus-within:border-moss">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            rows={1}
            maxLength={2000}
            placeholder={hasResume ? "Ask about your fit, gaps or interview prep…" : "Upload your resume first"}
            className="max-h-40 flex-1 resize-none bg-transparent py-1.5 text-sm outline-none"
          />
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="rounded-xl bg-ink p-2 text-white disabled:opacity-40"
            aria-label="Send"
          >
            <ArrowUp size={16} />
          </button>
        </div>
      </form>
    </div>
  );
}
