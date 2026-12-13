import { useCallback, useEffect, useState } from "react";
import { BookOpen, Plus, TriangleAlert } from "lucide-react";
import { api } from "./api";
import type { JobSummary, Resume } from "./types";
import { AddJobsModal } from "./components/AddJobsModal";
import { Chat } from "./components/Chat";
import { JobDrawer } from "./components/JobDrawer";
import { ResumePanel } from "./components/ResumePanel";
import { Counts, Markdown, Modal, ScoreRing } from "./components/ui";

export default function App() {
  const [resume, setResume] = useState<Resume | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [health, setHealth] = useState<{ model: string; llm_configured: boolean } | null>(null);
  const [openJob, setOpenJob] = useState<string | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [indexMd, setIndexMd] = useState<string | null>(null);
  const [serverDown, setServerDown] = useState(false);

  const refreshJobs = useCallback(() => {
    api.listJobs().then(setJobs).catch(() => {});
  }, []);

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch(() => setServerDown(true));
    api.getResume().then(setResume).catch(() => setResume(null));
    refreshJobs();
  }, [refreshJobs]);

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-stone-200 bg-white px-6 py-3">
        <div className="flex items-baseline gap-3">
          <h1 className="font-display text-2xl">FitLens</h1>
          <span className="hidden text-sm text-stone-500 sm:inline">Career intelligence for your job search</span>
        </div>
        <div className="flex items-center gap-3">
          {health && (
            <span className="hidden rounded-full bg-stone-100 px-2.5 py-1 text-xs text-stone-600 md:inline">
              {health.model}
            </span>
          )}
          <button
            onClick={() => api.index().then((md) => setIndexMd(md || "_Nothing here yet._"))}
            className="flex items-center gap-1.5 rounded-xl border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50"
          >
            <BookOpen size={14} /> Knowledge base
          </button>
        </div>
      </header>

      {(serverDown || (health && !health.llm_configured)) && (
        <div className="flex items-center gap-2 bg-amber-100 px-6 py-2 text-sm text-amber-900">
          <TriangleAlert size={14} />
          {serverDown
            ? "Cannot reach the backend. Start it with: uvicorn app.main:app --port 8000"
            : "GEMINI_API_KEY is not set. Add it to the .env file and restart the app."}
        </div>
      )}

      <div className="flex min-h-0 flex-1">
        <aside className="scrollbar-thin w-[360px] shrink-0 space-y-4 overflow-y-auto border-r border-stone-200 p-4">
          <ResumePanel
            resume={resume}
            onUploaded={(r) => {
              setResume(r);
              refreshJobs();
            }}
          />

          <section className="rounded-2xl border border-stone-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                Step 2 · Jobs applied ({jobs.length})
              </h2>
              <button
                onClick={() => setAddOpen(true)}
                disabled={!resume}
                title={resume ? "Add job descriptions" : "Upload your resume first"}
                className="flex items-center gap-1 rounded-lg bg-ink px-2.5 py-1 text-xs text-white disabled:opacity-40"
              >
                <Plus size={12} /> Add jobs
              </button>
            </div>

            {jobs.length === 0 ? (
              <p className="py-4 text-center text-sm text-stone-500">
                {resume ? "No jobs yet. Add the job descriptions you applied to." : "Upload your resume first."}
              </p>
            ) : (
              <ul className="space-y-2">
                {jobs.map((j) => (
                  <li key={j.id}>
                    <button
                      onClick={() => setOpenJob(j.id)}
                      className="flex w-full items-center gap-3 rounded-xl border border-stone-200 p-3 text-left transition hover:border-moss hover:shadow-sm"
                    >
                      <ScoreRing score={j.score} />
                      <div className="min-w-0 flex-1">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-stone-400">Job #{j.number}</p>
                        <p className="truncate text-sm font-medium">{j.role}</p>
                        <p className="truncate text-xs text-stone-500">{j.company || "Unknown company"}</p>
                        {j.counts ? (
                          <div className="mt-1.5">
                            <Counts counts={j.counts} />
                          </div>
                        ) : (
                          j.analysis_error && <p className="mt-1 text-[11px] text-amber-700">Comparison failed · open to retry</p>
                        )}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>

        <main className="min-w-0 flex-1 bg-paper">
          <Chat jobs={jobs} hasResume={!!resume} onOpenJob={setOpenJob} />
        </main>
      </div>

      {addOpen && <AddJobsModal onClose={() => setAddOpen(false)} onAdded={refreshJobs} />}
      {openJob && <JobDrawer jobId={openJob} onClose={() => setOpenJob(null)} onChanged={refreshJobs} />}
      {indexMd !== null && (
        <Modal title="index.md · Knowledge base" onClose={() => setIndexMd(null)} wide>
          <p className="mb-4 text-xs text-stone-500">
            Every resume and job is stored as a Markdown file. This index is what the assistant uses to pick which job
            files to read for each question.
          </p>
          <Markdown
            onLink={(href) => {
              const job = href.match(/(job_\d+)\.md$/);
              if (job) {
                setIndexMd(null);
                setOpenJob(job[1]);
              }
            }}
          >
            {indexMd}
          </Markdown>
        </Modal>
      )}
    </div>
  );
}
