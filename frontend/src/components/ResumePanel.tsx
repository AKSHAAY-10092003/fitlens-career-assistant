import { useRef, useState } from "react";
import { FileText, RefreshCw, Upload } from "lucide-react";
import { api } from "../api";
import type { Resume } from "../types";
import { Markdown, Modal, Spinner } from "./ui";

export function ResumePanel({ resume, onUploaded }: { resume: Resume | null; onUploaded: (r: Resume) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pasteOpen, setPasteOpen] = useState(false);
  const [pasteText, setPasteText] = useState("");
  const [viewOpen, setViewOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  async function submit(input: { file?: File; text?: string }) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const r = await api.uploadResume(input);
      onUploaded(r);
      setPasteOpen(false);
      setPasteText("");
      if (r.jobs_reanalysed) setNotice(`Re-analysed ${r.jobs_reanalysed} job(s) against the new resume.`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const fileInput = (
    <input
      ref={fileRef}
      type="file"
      accept=".pdf,.docx,.txt,.md"
      className="hidden"
      onChange={(e) => {
        const f = e.target.files?.[0];
        if (f) submit({ file: f });
        e.target.value = "";
      }}
    />
  );

  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-stone-500">Step 1 · Your resume</h2>
        {resume && (
          <button
            onClick={() => fileRef.current?.click()}
            disabled={busy}
            className="flex items-center gap-1 text-xs text-stone-500 hover:text-ink disabled:opacity-50"
          >
            {busy ? <Spinner className="h-3 w-3" /> : <RefreshCw size={12} />} Replace
          </button>
        )}
      </div>
      {fileInput}

      {resume ? (
        <div>
          <p className="font-display text-lg leading-tight">{resume.profile.name || "Candidate"}</p>
          <p className="text-sm text-stone-600">{resume.profile.headline}</p>
          <p className="mt-1 text-xs text-stone-500">
            {[resume.profile.total_experience, resume.profile.location].filter(Boolean).join(" · ")}
          </p>
          <div className="mt-3 flex flex-wrap gap-1">
            {resume.profile.skills.slice(0, 14).map((s) => (
              <span key={s} className="rounded-md bg-stone-100 px-1.5 py-0.5 text-[11px] text-stone-700">
                {s}
              </span>
            ))}
            {resume.profile.skills.length > 14 && (
              <span className="px-1 text-[11px] text-stone-500">+{resume.profile.skills.length - 14} more</span>
            )}
          </div>
          <button
            onClick={() => setViewOpen(true)}
            className="mt-3 flex items-center gap-1 text-xs font-medium text-moss hover:underline"
          >
            <FileText size={12} /> View resume.md
          </button>
        </div>
      ) : (
        <div className="space-y-2">
          <button
            onClick={() => fileRef.current?.click()}
            disabled={busy}
            className="flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed border-stone-300 px-4 py-6 text-sm text-stone-600 transition hover:border-moss hover:bg-lime-50 disabled:opacity-60"
          >
            {busy ? <Spinner /> : <Upload size={20} />}
            {busy ? "Reading your resume…" : "Upload resume (PDF, DOCX, TXT)"}
          </button>
          <button onClick={() => setPasteOpen(true)} className="w-full text-xs text-stone-500 hover:text-ink">
            or paste the text
          </button>
        </div>
      )}

      {error && <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</p>}
      {notice && <p className="mt-3 rounded-lg bg-lime-50 px-3 py-2 text-xs text-lime-900">{notice}</p>}

      {pasteOpen && (
        <Modal title="Paste your resume" onClose={() => setPasteOpen(false)}>
          <textarea
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
            placeholder="Paste the full text of your resume…"
            className="h-72 w-full rounded-xl border border-stone-300 p-3 text-sm outline-none focus:border-moss"
          />
          <div className="mt-3 flex justify-end">
            <button
              onClick={() => submit({ text: pasteText })}
              disabled={busy || !pasteText.trim()}
              className="flex items-center gap-2 rounded-xl bg-ink px-4 py-2 text-sm text-white disabled:opacity-50"
            >
              {busy && <Spinner className="h-3 w-3" />} Save resume
            </button>
          </div>
          {error && <p className="mt-3 text-xs text-rose-700">{error}</p>}
        </Modal>
      )}

      {viewOpen && resume?.markdown && (
        <Modal title="resume.md" onClose={() => setViewOpen(false)} wide>
          <Markdown>{resume.markdown}</Markdown>
        </Modal>
      )}
    </section>
  );
}
