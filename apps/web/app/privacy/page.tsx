import SiteNav from "../components/SiteNav";

export const metadata = {
  title: "Privacy",
  description: "What Polimap stores about visitors and about politicians, and how to ask for changes.",
};

export default function PrivacyPage() {
  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
      </header>
      <main id="main" className="mx-auto flex max-w-[760px] flex-col gap-10 px-6 py-10 pb-16 text-base leading-relaxed text-[#3B3830]">
        <h1 className="font-display text-[clamp(40px,6vw,64px)] font-black leading-[0.95] tracking-[-0.02em] text-ink [font-stretch:78%]">
          Privacy
        </h1>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold text-ink">Visitors</h2>
          <ul className="flex list-disc flex-col gap-2 pl-5">
            <li>No account, no advertising, no tracking across sites.</li>
            <li>
              One cookie, <code className="font-mono text-sm">lang</code>, remembers the language you picked. It holds only that
              choice and lasts a year.
            </li>
            <li>
              If you send an error report, we store your message, the page it was about, and your email if you chose to give one, so
              we can fix the record and reply. Suggested politicians are kept the same way. Both are deleted once they&apos;re handled,
              and at the latest after 12 months.
            </li>
            <li>
              To stop spam, each report or suggestion is stored with a scrambled (hashed) form of the sender&apos;s internet address,
              never the address itself.
            </li>
            <li>
              We count visits with Vercel Web Analytics: which pages are read, the country and type of device, and the site you came
              from. It uses no cookies and stores nothing that identifies you, and the counts can&apos;t follow you from one day or site
              to the next.
            </li>
            <li>
              Our servers keep short-lived technical logs (addresses and pages requested) to keep the site running and stop abuse,
              for at most 30 days.
            </li>
          </ul>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold text-ink">Politicians</h2>
          <p>
            Polimap only uses public records about people in public office: what they voted, signed and sponsored, the offices they
            held and the parties they belonged to, from the sources listed on the{" "}
            <a href="/sources" className="text-accent hover:underline">
              sources page
            </a>
            . Placements on the compass summarise that record; they are not verdicts about anyone.
          </p>
          <p>
            If something about you is wrong, or you are not or no longer a public figure, use the{" "}
            <a href="/sources#report" className="text-accent hover:underline">
              report form
            </a>{" "}
            and we&apos;ll correct or remove it.
          </p>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold text-ink">Your rights</h2>
          <p>
            You can ask what we hold about you, and have it corrected or deleted, through the same report form. Leave an email so we can
            reply.
          </p>
        </section>
      </main>
    </div>
  );
}
