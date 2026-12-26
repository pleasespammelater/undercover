import { useSyncExternalStore } from "react";
import { ClaimPage } from "./ClaimPage";
import { QueuePage } from "./QueuePage";

function onHashChange(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => {
    window.removeEventListener("hashchange", update);
  };
}

function Page({ hash }: Readonly<{ hash: string }>) {
  const claimId = /^#\/claims\/([\w-]+)$/.exec(hash)?.[1];
  if (claimId) return <ClaimPage key={claimId} claimId={claimId} />;
  return <QueuePage />;
}

export function App() {
  const hash = useSyncExternalStore(onHashChange, () => window.location.hash);
  return (
    <>
      <header className="site">
        <a className="wordmark" href="#/">
          UnderCover
        </a>
        <span className="tagline">Travel insurance claims</span>
      </header>
      <Page hash={hash} />
    </>
  );
}
