import { useSyncExternalStore } from "react";
import { ClaimPage } from "./ClaimPage";
import { InstructionsPage } from "./InstructionsPage";
import { QueuePage } from "./QueuePage";

const INSTRUCTIONS = "#/instructions";

function onHashChange(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => {
    window.removeEventListener("hashchange", update);
  };
}

function Page({ hash }: Readonly<{ hash: string }>) {
  const claimId = /^#\/claims\/([\w-]+)$/.exec(hash)?.[1];
  if (claimId) return <ClaimPage key={claimId} claimId={claimId} />;
  if (hash === INSTRUCTIONS) return <InstructionsPage />;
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
        <nav>
          <a
            href="#/"
            aria-current={hash === INSTRUCTIONS ? undefined : "page"}
          >
            Queue
          </a>
          <a
            href={INSTRUCTIONS}
            aria-current={hash === INSTRUCTIONS ? "page" : undefined}
          >
            Instructions
          </a>
        </nav>
      </header>
      <Page hash={hash} />
    </>
  );
}
