import { useState } from "react";
import { Check, FileUp, Plus, Trash2, TriangleAlert } from "lucide-react";
import { api } from "../api";
import { Modal, Spinner } from "./ui";

type BoxState = "idle" | "working" | "done" | "error";

interface Box {
  key: number;
  mode: "paste" | "file";
  text: string;
  file: File | null;
  state: BoxState;
  message: string;
}

let nextKey = 1;
const newBox = (): Box => ({ key: nextKey++, mode: "paste", text: "", file: null, state: "idle", message: "" });

/** One box = one job. Boxes are sent one at a time, so each job gets its own LLM calls and its own result. */
export function AddJobsModal({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const [boxes, setBoxes] = useState<Box[]>([newBox()]);
  const [running, setRunning] = useState(false);

  const update = (key: number, patch: Partial<Box>) =>
    setBoxes((bs) => bs.map((b) => (b.key === key ? { ...b, ...patch } : b)));

  const ready = (b: Box) => b.state !== "done" && (b.mode === "paste" ? b.text.trim().length > 0 : !!b.file);

  async function submitAll() {
    setRunning(true);
    for (const box of boxes) {
      if (!ready(box)) continue;
      update(box.key, { state: "working", message: "Extracting requirements and comparing with your resume…" });
      try {
        const job = await api.addJob(box.mode === "paste" ? { text: box.text } : { file: box.file });
        const msg = job.analysis
          ? `Added as Job #${job.number}: ${job.role} at ${job.company || "unknown company"} · fit ${job.score}/100`
          : `Added as Job #${job.number}, but the comparison failed: ${job.analysis_error}`;
        update(box.key, { state: "done", message: msg });
        onAdded();
      } catch (e) {
        update(box.key, { state: "error", message: (e as Error).message });
      }
    }
    setRunning(false);
  }

  const pending = boxes.filter(ready).length;

  return (
    <Modal title="Add job descriptions" onClose={running ? () => {} : onClose} wide>
      <p className="mb-4 text-sm text-stone-600">
        One box per job. Paste the job posting or upload a file. Each job is checked, cleaned up and compared with your
        resume.
      </p>
      <div className="space-y-4">
        {boxes.map((b, i) => (
          <div
            key={b.key}
            className={`rounded-xl border p-3 ${
              b.state === "done" ? "border-lime-300 bg-lime-50/50" : b.state === "error" ? "border-rose-300" : "border-stone-200"
            }`}
          >
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">Job {i + 1}</span>
              <div className="flex items-center gap-2">
                <div className="flex rounded-lg bg-stone-100 p-0.5 text-xs">
                  {(["paste", "file"] as const).map((m) => (
                    <button
                      key={m}
                      disabled={b.state === "done" || running}
                      onClick={() => update(b.key, { mode: m })}
                      className={`rounded-md px-2 py-0.5 ${b.mode === m ? "bg-white shadow-sm" : "text-stone-500"}`}
                    >
                      {m === "paste" ? "Paste text" : "Upload file"}
                    </button>
                  ))}
                </div>
                {boxes.length > 1 && !running && (
                  <button
                    onClick={() => setBoxes((bs) => bs.filter((x) => x.key !== b.key))}
                    className="rounded p-1 text-stone-400 hover:bg-stone-100 hover:text-rose-600"
                    aria-label="Remove box"
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
            </div>

            {b.mode === "paste" ? (
              <textarea
                value={b.text}
                disabled={b.state === "done" || running}
                onChange={(e) => update(b.key, { text: e.target.value, state: "idle", message: "" })}
                placeholder="Paste one job description here…"
                className="h-36 w-full rounded-lg border border-stone-200 p-2.5 text-sm outline-none focus:border-moss disabled:bg-stone-50"
              />
            ) : (
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border-2 border-dashed border-stone-300 px-3 py-5 text-sm text-stone-600 hover:border-moss">
                <FileUp size={16} />
                {b.file ? b.file.name : "Choose a PDF, DOCX or TXT file"}
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  className="hidden"
                  disabled={b.state === "done" || running}
                  onChange={(e) => update(b.key, { file: e.target.files?.[0] ?? null, state: "idle", message: "" })}
                />
              </label>
            )}

            {b.message && (
              <p
                className={`mt-2 flex items-start gap-1.5 text-xs ${
                  b.state === "error" ? "text-rose-700" : b.state === "done" ? "text-lime-900" : "text-stone-600"
                }`}
              >
                {b.state === "working" && <Spinner className="mt-0.5 h-3 w-3" />}
                {b.state === "done" && <Check size={14} />}
                {b.state === "error" && <TriangleAlert size={14} />}
                {b.message}
              </p>
            )}
          </div>
        ))}
      </div>

      <div className="mt-4 flex items-center justify-between">
        <button
          onClick={() => setBoxes((bs) => [...bs, newBox()])}
          disabled={running}
          className="flex items-center gap-1 text-sm font-medium text-moss hover:underline disabled:opacity-50"
        >
          <Plus size={16} /> Add another job
        </button>
        <div className="flex gap-2">
          <button onClick={onClose} disabled={running} className="rounded-xl px-4 py-2 text-sm text-stone-600 hover:bg-stone-100">
            Close
          </button>
          <button
            onClick={submitAll}
            disabled={running || pending === 0}
            className="flex items-center gap-2 rounded-xl bg-ink px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {running && <Spinner className="h-3 w-3" />}
            {running ? "Analysing…" : `Analyse ${pending || ""} job${pending === 1 ? "" : "s"}`}
          </button>
        </div>
      </div>
    </Modal>
  );
}
