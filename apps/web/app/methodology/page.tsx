import SiteNav from "../components/SiteNav";

export const metadata = { title: "How scores work", description: "How Polimap places every politician on one compass: votes, laws, executive orders, parties and AI coding." };

export default function MethodologyPage() {
  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto max-w-[1120px] px-6">
          <SiteNav />
        </div>
      </header>
      <main id="main" className="mx-auto flex max-w-[720px] flex-col gap-10 px-6 py-12 pb-16 text-base leading-relaxed">
        <div className="flex flex-col gap-3">
          <h1 className="font-display text-[clamp(34px,5vw,48px)] font-extrabold leading-[1.03] tracking-[-0.02em]">How scores work</h1>
          <p className="text-lg text-body">
            Polimap shows positions and the evidence behind them, not verdicts. Every number on a politician&apos;s page comes
            from public records described here.
          </p>
        </div>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-bold">Where the data comes from</h2>
          <ul className="flex list-disc flex-col gap-2 pl-5 text-body">
            <li>Politicians, offices, parties, parliamentary groups, ideologies and photos: Wikidata, for every country.</li>
            <li>US Congress roll calls since 1789: Voteview (UCLA).</li>
            <li>US bills and laws since 1973: Congress.gov (Library of Congress).</li>
            <li>US executive orders and proclamations since 1994: the Federal Register.</li>
            <li>US state legislators: Open States.</li>
            <li>Brazil&apos;s Chamber of Deputies votes since 2003: the Chamber&apos;s open-data files.</li>
            <li>European Parliament votes since 2019 (final votes on each text): HowTheyVote.eu.</li>
          </ul>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-bold">The compass</h2>
          <p className="text-body">
            Every politician is placed on the same compass, with the same labels in every country: Liberal Left to
            Conservative Right across, More Libertarian to More Authoritarian up and down. Words are used in their
            international sense, never a country&apos;s local one. What they did comes first; labels fill the gaps.
          </p>
          <h3 className="font-display text-lg font-bold">Left – right</h3>
          <p className="text-body">
            From their own roll-call votes when we have them. For the US this is DW-NOMINATE, the standard political-science
            measure from Voteview. For other legislatures Polimap computes its own from every member&apos;s yes and no votes;
            checked against DW-NOMINATE on four US Congresses, the two agree at a correlation of 0.96 to 0.97. In the European
            Parliament the strongest split is for or against the EU, so the scale is turned to run from the left groups (The
            Left, Greens) to the right ones (ECR, Patriots, ESN). Without votes: their own ideologies recorded on Wikidata, else
            their party&apos;s position (its members&apos; votes, else its stated alignment, else its ideologies).
          </p>
          <h3 className="font-display text-lg font-bold">Libertarian – authoritarian</h3>
          <p className="text-body">
            Personal freedom versus state power: police, surveillance, censorship, detention and deportation, emergency
            powers, curbs on courts, press and opponents, against civil liberties, privacy and due process. Economics (taxes,
            spending, regulation) belongs to left – right and is not counted here. An AI model (Claude) reads every roll call,
            law and executive order and codes what a YES does on this axis; procedural and purely economic items are left out.
          </p>
          <p className="text-body">
            Legislators are measured by how their vote differs from the rest of the chamber on those items (a YES nearly
            everyone cast says little). Presidents are measured by their own executive orders and proclamations, with the laws
            enacted in their terms at a quarter of the weight, compared with other presidents. This is blended with the
            Wikidata estimate (their ideologies, else their party&apos;s): (n × record + 20 × estimate) ÷ (n + 20), so a long
            record outweighs the label. Politicians without a record (most ministers, governors, mayors) are placed from
            Wikidata alone, and the page says so.
          </p>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-bold">“Votes with their party”</h2>
          <p className="text-body">
            Of a politician&apos;s yes and no votes in the two years before their latest vote, the share that matched the
            majority of members in their current party.
          </p>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-bold">Known gaps</h2>
          <ul className="flex list-disc flex-col gap-2 pl-5 text-body">
            <li>Votes exist so far for the US Congress, Brazil&apos;s Chamber and the European Parliament; other parliaments are still to come.</li>
            <li>Politicians with no party, parliamentary group, ideology or votes on record cannot be placed yet.</li>
            <li>The ideology-to-compass mapping and the AI coding are Polimap&apos;s own judgment; both are applied the same way everywhere.</li>
            <li>Many roll calls in Brazil are symbolic votes without individual names, so they don&apos;t appear in vote logs.</li>
            <li>Some historical offices have no end date in Wikidata and can show as current.</li>
            <li>Placement from speeches (and the gap between what politicians say and how they vote) is not built yet.</li>
          </ul>
        </section>
      </main>
    </>
  );
}
