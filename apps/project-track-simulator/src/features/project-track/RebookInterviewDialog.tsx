import { useCallback, useEffect, useState } from "react";
import { RotateCcw, Send } from "lucide-react";

import type { Candidate, RebookEmail } from "../../api/staffing";
import { staffingApi } from "../../api/staffing";
import { buttonClass, fieldClass, labelClass, primaryButtonClass, quietButtonClass } from "../../components/ui/primitives";
import { useDialogFocus } from "../../hooks/useDialogFocus";

function shortDate(iso: string | undefined | null) {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "—";
}

/**
 * Extend an interview booking by another 2 weeks. Opens with the email already drafted (project,
 * resource, booking dates and a default reason); the lead edits it and sends. Sending is simulated
 * until the email service is connected.
 */
export function RebookInterviewDialog({
  candidate,
  onCancel,
  onDone,
}: {
  candidate: Candidate;
  onCancel: () => void;
  onDone: (email: RebookEmail) => void;
}) {
  const ref = useDialogFocus(true);
  const [template, setTemplate] = useState<RebookEmail | null>(null);
  const [dates, setDates] = useState<{ current: string; next: string } | null>(null);
  const [to, setTo] = useState("");
  const [cc, setCc] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sentMessage, setSentMessage] = useState<string | null>(null);

  const applyTemplate = useCallback((t: RebookEmail) => {
    setTo(t.to);
    setCc(t.cc);
    setSubject(t.subject);
    setBody(t.body);
  }, []);

  useEffect(() => {
    let cancelled = false;
    staffingApi
      .previewRebookInterview(candidate.id, { justification: "" })
      .then((p) => {
        if (cancelled) return;
        setTemplate(p.email);
        setDates({ current: p.current_expires_at, next: p.new_expires_at });
        applyTemplate(p.email);
      })
      .catch((e) => !cancelled && setLoadError(e instanceof Error ? e.message : "Could not draft the email"));
    return () => {
      cancelled = true;
    };
  }, [candidate.id, applyTemplate]);

  const valid = Boolean(template) && to.trim() !== "" && subject.trim() !== "" && body.trim() !== "";
  const edited = Boolean(template) && (to !== template?.to || cc !== template?.cc || subject !== template?.subject || body !== template?.body);
  const locked = busy || Boolean(sentMessage);

  const send = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await staffingApi.rebookInterview(candidate.id, {
        justification: "",
        to: to.trim(),
        cc: cc.trim() || undefined,
        subject,
        body,
      });
      setSentMessage(res.message ?? "Email sent. It will be delivered by the email service once that is connected.");
      onDone(res.email);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not send the email");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="rv-backdrop fixed inset-0 z-[70] flex items-center justify-center bg-[color-mix(in_srgb,var(--color-ink)_42%,transparent)] p-4"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !busy) onCancel();
      }}
    >
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-labelledby="rebook-title"
        tabIndex={-1}
        className="rv-dialog rv-frame flex max-h-[min(92dvh,48rem)] w-full max-w-3xl flex-col overflow-hidden rounded-xl bg-surface shadow-[var(--shadow-elevated)]"
        onKeyDown={(e) => e.key === "Escape" && !busy && onCancel()}
      >
        <header className="rv-rule-b shrink-0 px-4 py-3">
          <p className="rv-eyebrow text-[0.625rem]">Interview booking · re-book</p>
          <h2 id="rebook-title" className="text-base font-semibold text-ink">
            Extend {candidate.employee_name}&apos;s booking by 2 weeks
          </h2>
          <p className="mt-1 text-xs leading-5 text-muted">
            {dates
              ? `Booking ends ${shortDate(dates.current)} → ${shortDate(dates.next)} once sent. `
              : ""}
            The email is drafted for you; edit anything, including the reason, then send.
          </p>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto bg-canvas px-4 py-4">
          {sentMessage ? (
            <p className="rv-mnh-email__notice rv-mnh-email__notice--sent mb-3" role="status">
              {sentMessage}
            </p>
          ) : null}
          {loadError ? (
            <p className="text-xs text-error-ink" role="alert">
              {loadError}
            </p>
          ) : !template ? (
            <p className="text-xs text-muted">Drafting the email…</p>
          ) : (
            <form className="space-y-3" onSubmit={(e) => e.preventDefault()}>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <span className={labelClass}>To</span>
                  <input
                    className={fieldClass}
                    type="email"
                    value={to}
                    disabled={locked}
                    onChange={(e) => setTo(e.target.value)}
                  />
                </label>
                <label className="block">
                  <span className={labelClass}>Cc (optional)</span>
                  <input
                    className={fieldClass}
                    type="email"
                    value={cc}
                    disabled={locked}
                    onChange={(e) => setCc(e.target.value)}
                  />
                </label>
              </div>
              <label className="block">
                <span className={labelClass}>Subject</span>
                <input className={fieldClass} value={subject} disabled={locked} onChange={(e) => setSubject(e.target.value)} />
              </label>
              <label className="block">
                <span className={labelClass}>Message</span>
                <textarea
                  className={`${fieldClass} min-h-[22rem] resize-y font-mono text-xs leading-5`}
                  value={body}
                  disabled={locked}
                  spellCheck
                  onChange={(e) => setBody(e.target.value)}
                />
                <span className="mt-1 block text-[0.6875rem] text-muted">
                  The reason under &ldquo;Why the booking needs to be extended&rdquo; is a default; replace it with the
                  actual reason.
                </span>
              </label>
            </form>
          )}
        </div>

        {error ? (
          <p className="shrink-0 px-4 pt-2 text-xs text-error-ink" role="alert">
            {error}
          </p>
        ) : null}
        <footer className="rv-rule-t flex shrink-0 flex-wrap items-center justify-end gap-2 px-4 py-3">
          {template && edited && !sentMessage ? (
            <button
              type="button"
              className={`${quietButtonClass} mr-auto`}
              disabled={busy}
              onClick={() => applyTemplate(template)}
            >
              <RotateCcw size={13} aria-hidden /> Reset to template
            </button>
          ) : null}
          <button type="button" className={buttonClass} onClick={onCancel} disabled={busy}>
            {sentMessage ? "Close" : "Cancel"}
          </button>
          {sentMessage ? null : (
            <button type="button" className={primaryButtonClass} disabled={!valid || busy} onClick={() => void send()}>
              <Send size={15} aria-hidden />
              {busy ? "Sending…" : "Send & re-book"}
            </button>
          )}
        </footer>
      </div>
    </div>
  );
}
