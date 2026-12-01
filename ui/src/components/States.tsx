export function Loading() {
  return (
    <div className="state" role="status" aria-label="Loading the console">
      {[70, 52, 63].map((w) => <div key={w} className="skeleton" style={{ width: `${w}%` }} />)}
    </div>
  );
}

export function Failed({ message }: { message: string }) {
  return (
    <div className="state" role="alert">
      <strong>The console could not load its data.</strong>
      <span>{message}</span>
    </div>
  );
}

export function Empty({ what }: { what: string }) {
  return <div className="state"><strong>{what}</strong><span>Run <code>fusion dev</code> and <code>fusion snapshot</code>.</span></div>;
}
