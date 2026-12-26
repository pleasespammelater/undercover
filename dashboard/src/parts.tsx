import type { ReactNode } from "react";
import type { Status } from "./api";
import { STATUS_LABELS } from "./format";

export function StatusLabel({ status }: Readonly<{ status: Status }>) {
  return (
    <span className="status">
      <span className={`dot ${status}`} aria-hidden="true" />
      {STATUS_LABELS[status]}
    </span>
  );
}

export function Panel({
  title,
  children,
}: Readonly<{ title: string; children: ReactNode }>) {
  return (
    <section className="panel" aria-label={title}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

/** What a page shows in place of its data, or above data it can't refresh. */
export function Notice({ error }: Readonly<{ error: string | undefined }>) {
  if (!error) return null;
  return (
    <p role="alert" className="alert">
      {error}
    </p>
  );
}
