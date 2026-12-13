import { useEffect, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { X } from "lucide-react";
import type { Status } from "../types";

/**
 * Renders Markdown. Links inside our knowledge files are relative file paths (jobs/job_001.md),
 * which would navigate away from the app: they go to `onLink` instead, or render as plain text.
 * Only absolute http(s) links open, in a new tab.
 */
export function Markdown({
  children,
  className = "",
  onLink,
}: {
  children: string;
  className?: string;
  onLink?: (href: string) => void;
}) {
  return (
    <div className={`prose prose-sm prose-stone max-w-none prose-headings:font-display ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href = "", children: text }) => {
            if (/^https?:\/\//.test(href)) {
              return (
                <a href={href} target="_blank" rel="noreferrer">
                  {text}
                </a>
              );
            }
            if (onLink) {
              return (
                <button type="button" onClick={() => onLink(href)} className="font-medium text-moss underline">
                  {text}
                </button>
              );
            }
            return <code>{text}</code>;
          },
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

export function scoreColor(score: number | null): string {
  if (score === null) return "#a8a29e";
  if (score >= 80) return "#3f6212";
  if (score >= 60) return "#65a30d";
  if (score >= 40) return "#d97706";
  return "#e11d48";
}

export function ScoreRing({ score, size = 48 }: { score: number | null; size?: number }) {
  const stroke = size > 60 ? 6 : 4;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = score ?? 0;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e7e5e4" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={scoreColor(score)}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct / 100)}
          style={{ transition: "stroke-dashoffset 600ms ease" }}
        />
      </svg>
      <span
        className="absolute inset-0 flex items-center justify-center font-semibold tabular-nums"
        style={{ fontSize: size > 60 ? 20 : 13 }}
      >
        {score ?? "–"}
      </span>
    </div>
  );
}

const STATUS_STYLE: Record<Status, string> = {
  met: "bg-lime-100 text-lime-900 ring-lime-300",
  related: "bg-amber-50 text-amber-900 ring-amber-300",
  missing: "bg-rose-50 text-rose-900 ring-rose-300",
};
const STATUS_TEXT: Record<Status, string> = { met: "Met", related: "Related", missing: "Missing" };

export function StatusChip({ status }: { status: Status }) {
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${STATUS_STYLE[status]}`}>
      {STATUS_TEXT[status]}
    </span>
  );
}

export function Counts({ counts }: { counts: Record<Status, number> }) {
  return (
    <div className="flex gap-1.5 text-[11px] text-stone-600">
      <span className="rounded bg-lime-100 px-1.5 py-0.5 text-lime-900">{counts.met} met</span>
      <span className="rounded bg-amber-50 px-1.5 py-0.5 text-amber-900">{counts.related} related</span>
      <span className="rounded bg-rose-50 px-1.5 py-0.5 text-rose-900">{counts.missing} missing</span>
    </div>
  );
}

export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-sm" onClick={onClose}>
      <div
        className={`flex max-h-[90vh] w-full flex-col rounded-2xl bg-white shadow-2xl ${wide ? "max-w-4xl" : "max-w-2xl"}`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-stone-200 px-6 py-4">
          <h2 className="font-display text-xl">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1 text-stone-500 hover:bg-stone-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="scrollbar-thin overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
    />
  );
}
