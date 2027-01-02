import "./styles/tokens.css";
import "./styles/base.css";
import { Router, match, useRoute } from "./lib/router";
import { Shell } from "./shell/Shell";
import { Past, type PastOpen } from "./pages/past/Past";
import { Today } from "./pages/today/Today";
import { Team } from "./pages/team/Team";
import { PageHeader, Badge } from "./ui/ui";
import { getSample, useLiveSample } from "./data/samples";
import { useStore } from "./lib/store";
import type { Kind } from "./data/types";

function Pages() {
  const { path } = useRoute();
  const sampleId = useStore((s) => s.sample);
  const { bundle } = getSample(sampleId);

  // Screen 1: Past (with The Rewind folded in)
  if (path === "/" || path === "/past") return <Past open={null} />;
  if (path === "/past/headline") return <Past open={{ kind: "headline" }} />;
  if (path === "/past/files") return <Past open={{ kind: "files" }} />;
  const mPart = match("/past/part/:partKind", path);
  if (mPart && (mPart.partKind === "unpaid_in" || mPart.partKind === "fee")) {
    return <Past open={{ kind: "part", partKind: mPart.partKind }} />;
  }
  const mKind = match("/past/kind/:groupKind", path);
  if (mKind) {
    return <Past open={{ kind: "group", groupKind: mKind.groupKind as Kind }} />;
  }
  const mRow = match("/past/row/:uid", path);
  if (mRow) {
    return <Past open={{ kind: "row", uid: mRow.uid }} />;
  }
  const mFinding = match("/past/:uid", path);
  if (mFinding) {
    const open: PastOpen = { kind: "finding", uid: mFinding.uid };
    return <Past open={open} />;
  }

  // Screen 2: Today (with open decision)
  if (path === "/today") return <Today />;
  const mDecision = match("/today/:uid", path);
  if (mDecision) return <Today openUid={mDecision.uid} />;

  // Screen 3: Team (with a split)
  if (path === "/team") return <Team />;
  const mHelper = match("/team/:uid", path);
  if (mHelper) return <Team openUid={mHelper.uid} />;

  // Quiet honest placeholders for routes outside this 3-screen batch
  if (path.startsWith("/ahead")) {
    return (
      <>
        <PageHeader
          title="Ahead"
          badge="REAL"
          badgeTitle={`${bundle.dream_meta.runs} seeded runs (seed ${bundle.dream_meta.seed}).`}
          sub="Next in the build queue. Morning brief predictions already feed Today."
        />
        <div className="later">
          <p>
            Ahead shows the 500-run seeded simulation, causal links, and 4-week backtest for{" "}
            <strong>{bundle.meta.name}</strong>.
          </p>
        </div>
      </>
    );
  }

  if (path.startsWith("/settings")) {
    return (
      <>
        <PageHeader
          title="Settings"
          badge="CONCEPT"
          badgeTitle="Connections and external integrations are concept previews; only CSV uploads and session rules run live."
          sub="Memory, rules, connections, activity, and company profile."
        />
        <div className="later">
          <p>Nothing here pretends to connect to a live bank or WhatsApp account.</p>
          <ul className="later-list">
            <li><span>WhatsApp Business Cloud API</span><Badge kind="TEST MODE" /></li>
            <li><span>Email &amp; bank connections</span><Badge kind="CONCEPT" /></li>
            <li><span>Prepared AI wording on the samples: none written yet. When it exists it will carry this badge.</span><Badge kind="PREPARED EARLIER BY AI" /></li>
          </ul>
        </div>
      </>
    );
  }

  return <Past open={null} />;
}

export function NextApp() {
  const sampleId = useStore((s) => s.sample);
  const source = useLiveSample(sampleId);
  return (
    <Router>
      <Shell source={source}>
        <Pages />
      </Shell>
    </Router>
  );
}
