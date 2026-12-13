import { useEffect, useState } from "react";
import { RotateCw, ShieldAlert, Trash2, X } from "lucide-react";
import { api } from "../api";
import type { JobDetail, Status } from "../types";
import { Counts, Markdown, ScoreRing, Spinner, StatusChip } from "./ui";

type Tab = "analysis" | "markdown" | "original";
const ORDER: Record<Status, number> = { missing: 0, related: 1, met: 2 };

export function JobDrawer({
  jobId,
  onClose,
  onChanged,
}: {
  jobId: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [job, setJob] = useState<JobDetail | null>(null);
  const [raw, setRaw] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("analysis");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setJob(null);
    setRaw(null);
    setTab("analysis");
    api.getJob(jobId).then(setJob).catch((e) => setError(e.message));
  }, [jobId]);

  useEffect(() => {
    if (tab === "original" && raw === null) api.jobRaw(jobId).then(setRaw).catch(() => setRaw(""));
  }, [tab, raw, jobId]);

  async function reanalyse() {
    setBusy(true);
    setError(null);
    try {
      setJob(await api.reanalyseJob(jobId));
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!confirm("Delete this job and its analysis?")) return;
    await api.deleteJob(jobId);
    onChanged();
    onClose();
  }

  const an = job?.analysis;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ink/30 backdrop-blur-[2px]" onClick={onClose}>
      <aside
        className="flex h-full w-full max-w-2xl flex-col bg-paper shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-start gap-4 border-b border-stone-200 bg-white px-6 py-5">
          {job ? (
            <>
              <ScoreRing score={job.score} size={72} />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">Job #{job.number}</p>
                <h2 className="font-display text-2xl leading-tight">{job.role}</h2>
                <p className="text-sm text-stone-600">
                  {[job.company, job.extraction.location, job.extraction.experience_required].filter(Boolean).join(" · ")}
                </p>
                <div className="mt-2 flex items-center gap-2">
                  {job.label && <span className="text-sm font-medium">{job.label}</span>}
                  {job.counts && <Counts counts={job.counts} />}
                </div>
              </div>
            </>
          ) : (
            <div className="flex-1 py-6">{error ? <p className="text-sm text-rose-700">{error}</p> : <Spinner />}</div>
          )}
          <button onClick={onClose} className="rounded-lg p-1 text-stone-500 hover:bg-stone-100" aria-label="Close">
            <X size={18} />
          </button>
        </header>

        {job && (
          <>
            <nav className="flex items-center gap-1 border-b border-stone-200 bg-white px-6">
              {(
                [
                  ["analysis", "Analysis"],
                  ["markdown", `${job.id}.md`],
                  ["original", "Original JD"],
                ] as [Tab, string][]
              ).map(([t, label]) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`border-b-2 px-3 py-2.5 text-sm ${
                    tab === t ? "border-ink font-medium" : "border-transparent text-stone-500 hover:text-ink"
                  }`}
                >
                  {label}
                </button>
              ))}
              <div className="ml-auto flex gap-1">
                <button
                  onClick={reanalyse}
                  disabled={busy}
                  title="Run the comparison again"
                  className="flex items-center gap-1 rounded-lg px-2 py-1 text-xs text-stone-600 hover:bg-stone-100 disabled:opacity-50"
                >
                  {busy ? <Spinner className="h-3 w-3" /> : <RotateCw size={12} />} Re-analyse
                </button>
                <button
                  onClick={remove}
                  className="flex items-center gap-1 rounded-lg px-2 py-1 text-xs text-stone-600 hover:bg-rose-50 hover:text-rose-700"
                >
                  <Trash2 size={12} /> Delete
                </button>
              </div>
            </nav>

            <div className="scrollbar-thin flex-1 overflow-y-auto px-6 py-5">
              {error && <p className="mb-4 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</p>}

              {tab === "analysis" &&
                (an ? (
                  <div className="space-y-6">
                    <p className="text-[15px] leading-relaxed">{an.summary}</p>
                    {an.missing_must_have.length > 0 && (
                      <div className="flex gap-2 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-900">
                        <ShieldAlert size={16} className="mt-0.5 shrink-0" />
                        <div>
                          <b>Missing must-haves</b> (score capped at 59): {an.missing_must_have.join(", ")}
                        </div>
                      </div>
                    )}

                    <section>
                      <h3 className="mb-2 font-display text-lg">Requirements vs. your resume</h3>
                      <ul className="divide-y divide-stone-200 rounded-xl border border-stone-200 bg-white">
                        {[...an.requirements]
                          .sort((a, b) => ORDER[a.status] - ORDER[b.status] || a.number - b.number)
                          .map((r) => (
                            <li key={r.number} className="px-4 py-3">
                              <div className="flex items-start justify-between gap-3">
                                <p className="text-sm font-medium">
                                  {r.requirement}
                                  {r.importance === "must_have" && (
                                    <span className="ml-2 rounded bg-stone-800 px-1.5 py-0.5 align-middle text-[10px] font-semibold uppercase text-white">
                                      must
                                    </span>
                                  )}
                                </p>
                                <StatusChip status={r.status} />
                              </div>
                              <p className="mt-1 text-xs text-stone-600">{r.explanation}</p>
                              {r.evidence && (
                                <p className="mt-1.5 border-l-2 border-lime-400 pl-2 text-xs italic text-stone-700">
                                  “{r.evidence}”
                                </p>
                              )}
                            </li>
                          ))}
                      </ul>
                    </section>

                    <div className="grid gap-4 sm:grid-cols-2">
                      <ListCard title="Strengths" items={an.strengths} accent="border-lime-400" />
                      <ListCard title="Gaps" items={an.gaps} accent="border-rose-300" />
                    </div>
                    <ListCard title="Resume tips for this job" items={an.resume_tips} accent="border-amber-300" />
                    <ListCard title="Interview prep" items={an.interview_prep} accent="border-stone-400" />
                  </div>
                ) : (
                  <div className="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900">
                    No comparison yet{job.analysis_error ? `: ${job.analysis_error}` : "."} Use <b>Re-analyse</b> to try again.
                  </div>
                ))}

              {tab === "markdown" && (
                <div className="rounded-xl border border-stone-200 bg-white p-5">
                  <Markdown>{job.markdown}</Markdown>
                </div>
              )}

              {tab === "original" && (
                <pre className="whitespace-pre-wrap rounded-xl border border-stone-200 bg-white p-5 font-sans text-sm text-stone-700">
                  {raw ?? "Loading…"}
                </pre>
              )}
            </div>
          </>
        )}
      </aside>
    </div>
  );
}

function ListCard({ title, items, accent }: { title: string; items: string[]; accent: string }) {
  if (!items.length) return null;
  return (
    <section className={`rounded-xl border-l-4 bg-white px-4 py-3 ${accent}`}>
      <h3 className="mb-1.5 text-sm font-semibold">{title}</h3>
      <ul className="list-disc space-y-1 pl-4 text-sm text-stone-700">
        {items.map((i) => (
          <li key={i}>{i}</li>
        ))}
      </ul>
    </section>
  );
}
