import type { Candidate, CandidateStatus } from "../../api/staffing";
import { Trash2 } from "lucide-react";
import {
  buttonClass,
  primaryButtonClass,
  quietButtonClass,
} from "../../components/ui/primitives";
import { FINISHED } from "../../lib/candidateStatus";

export type CandidateHandlers = {
  busy: string | null;
  onFinalCheck: (c: Candidate) => void;
  onRelease: (c: Candidate) => void;
  onInterviewResults: (c: Candidate) => void;
  onBookInterview: (c: Candidate) => void;
  onRebookInterview: (c: Candidate) => void;
  onDirectSelect: (c: Candidate) => void;
  onRetryKb: (c: Candidate) => void;
};

/** "9 days 4 h left", "5 h left", or "Expired" for the interview booking. */
function bookingTimeLeft(
  expiresAt: string,
  now: number = Date.now(),
): string {
  const ms = new Date(expiresAt).getTime() - now;
  if (ms <= 0) return "Booking expired";
  const hours = Math.floor(ms / 3_600_000);
  const days = Math.floor(hours / 24);
  const h = hours % 24;
  if (days === 0) return hours === 0 ? "Less than 1 h left" : `${hours} h left`;
  return `${days} ${days === 1 ? "day" : "days"}${h ? ` ${h} h` : ""} left`;
}

export function CandidateActions({
  c,
  h,
}: {
  c: Candidate;
  h: CandidateHandlers;
}) {
  const disabled = h.busy === c.id;
  const status: CandidateStatus = c.status;
  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5">
        {status === "Interview Booked" ? (
          <>
            <button
              type="button"
              className={primaryButtonClass}
              disabled={disabled}
              onClick={() => h.onInterviewResults(c)}
            >
              Interview results
            </button>
            <button
              type="button"
              className={buttonClass}
              disabled={disabled}
              title="Hold this person for another 2 weeks (opens a drafted email)"
              onClick={() => h.onRebookInterview(c)}
            >
              Re-book 2 weeks
            </button>
          </>
        ) : null}
        {status === "KB Pending" ? (
          <button
            type="button"
            className={buttonClass}
            disabled={disabled}
            onClick={() => h.onRetryKb(c)}
          >
            Retry KB request
          </button>
        ) : null}
        {status === "Skills Matched" ? (
          <>
            <button
              type="button"
              className={buttonClass}
              disabled={disabled}
              onClick={() => h.onBookInterview(c)}
            >
              Book interview
            </button>
            <button
              type="button"
              className={primaryButtonClass}
              disabled={disabled}
              onClick={() => h.onDirectSelect(c)}
            >
              Direct select
            </button>
          </>
        ) : null}
        {status === "Reserved" ? (
          <button
            type="button"
            className={primaryButtonClass}
            disabled={disabled}
            onClick={() => h.onFinalCheck(c)}
          >
            Retry PT write
          </button>
        ) : null}
        {!FINISHED.has(status) ? (
          <button
            type="button"
            className={quietButtonClass}
            disabled={disabled}
            onClick={() => h.onRelease(c)}
          >
            <Trash2 size={13} aria-hidden /> Release
          </button>
        ) : null}
      </div>
      {status === "Interview Booked" && c.interview_expires_at ? (
        <p
          className={`mt-1 text-xs tabular-nums ${c.interview_release_soon ? "font-medium text-warning" : "text-muted"}`}
          title={`Booking ends ${new Date(c.interview_expires_at).toLocaleString()}`}
        >
          {bookingTimeLeft(c.interview_expires_at)}
        </p>
      ) : null}
    </div>
  );
}
