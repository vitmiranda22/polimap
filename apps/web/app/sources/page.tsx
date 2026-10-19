import SiteNav from "../components/SiteNav";
import ReportForm from "../components/ReportForm";

export const metadata = {
  title: "Sources & credits",
  description: "Where Polimap's data comes from, which placements are AI estimates, and how to report an error.",
};

const SOURCES: { name: string; what: string; licence: string; url: string }[] = [
  { name: "Wikidata", what: "Politicians, offices, parties, parliamentary groups, ideologies, genders, photos", licence: "CC0", url: "https://www.wikidata.org" },
  { name: "Wikipedia", what: "Opening paragraphs (read by AI for some placements) and lead photos", licence: "CC BY-SA", url: "https://www.wikipedia.org" },
  { name: "Voteview (UCLA)", what: "US Congress roll calls since 1789, DW-NOMINATE and Nokken–Poole scores", licence: "Free with attribution", url: "https://voteview.com" },
  { name: "Congress.gov (Library of Congress)", what: "US bills and laws since 1973", licence: "Public domain", url: "https://www.congress.gov" },
  { name: "Federal Register", what: "US executive orders and proclamations since 1994", licence: "Public domain", url: "https://www.federalregister.gov" },
  { name: "Open States", what: "US state legislators", licence: "CC BY", url: "https://openstates.org" },
  { name: "Brazil Chamber of Deputies", what: "Roll calls and bills since 2003", licence: "Open data", url: "https://dadosabertos.camara.leg.br" },
  { name: "Brazil Federal Senate", what: "Roll calls since 2003", licence: "Open data", url: "https://www12.senado.leg.br/dados-abertos" },
  { name: "Brazil Superior Electoral Court (TSE)", what: "Every candidate since 1994 and their party", licence: "Open data", url: "https://dadosabertos.tse.jus.br" },
  { name: "HowTheyVote.eu", what: "European Parliament votes since 2019", licence: "Open data, attribution required", url: "https://howtheyvote.eu" },
  { name: "UK Parliament", what: "House of Commons divisions since 2016 and members", licence: "Open Parliament Licence", url: "https://commonsvotes.digiminster.com" },
  { name: "House of Commons of Canada", what: "Recorded divisions since 2004", licence: "Open data", url: "https://www.ourcommons.ca" },
  { name: "abgeordnetenwatch.de", what: "German Bundestag named votes", licence: "CC0", url: "https://www.abgeordnetenwatch.de" },
  { name: "Congreso de los Diputados", what: "Spanish recorded votes since 2019", licence: "Open data", url: "https://www.congreso.es/es/opendata" },
  { name: "Sveriges riksdag", what: "Swedish recorded votes since 2010", licence: "Open data", url: "https://data.riksdagen.se" },
  { name: "Tweede Kamer der Staten-Generaal", what: "Dutch votes since 2021", licence: "CC0", url: "https://opendata.tweedekamer.nl" },
  { name: "Camera dei deputati", what: "Italian final votes on bills since 2018", licence: "CC BY", url: "https://dati.camera.it" },
  { name: "Cámara de Diputadas y Diputados de Chile", what: "Chilean votes on bills since 2018", licence: "Open data", url: "https://opendata.camara.cl" },
  { name: "Honorable Cámara de Diputados de la Nación", what: "Argentine recorded votes 2011–2018", licence: "CC BY", url: "https://datos.hcdn.gob.ar" },
  { name: "Cámara de Diputados de México", what: "Mexican recorded votes since 2021", licence: "Public information", url: "https://sitl.diputados.gob.mx" },
  { name: "Sejm RP", what: "Polish recorded votes since 2019", licence: "Open data", url: "https://api.sejm.gov.pl" },
  { name: "Poslanecká sněmovna", what: "Czech recorded votes since 2017", licence: "Open data", url: "https://www.psp.cz/sqw/hp.sqw?k=1300" },
  { name: "Stortinget", what: "Norwegian recorded votes since 2021", licence: "NLOD", url: "https://data.stortinget.no" },
  { name: "Folketinget", what: "Danish recorded votes since 2019", licence: "Open data", url: "https://oda.ft.dk" },
  { name: "Eduskunta", what: "Finnish plenary votes since 2019", licence: "CC BY", url: "https://avoindata.eduskunta.fi" },
  { name: "Houses of the Oireachtas", what: "Dáil divisions since 2016", licence: "Oireachtas (Open Data) PSI Licence", url: "https://api.oireachtas.ie" },
  { name: "Swiss Parliament", what: "National Council votes since 2019", licence: "Open data", url: "https://ws.parlament.ch" },
  { name: "Parlament Österreich", what: "National Council votes per party since 2017", licence: "CC BY 4.0", url: "https://www.parlament.gv.at/recherchieren/open-data" },
  { name: "Assembleia da República", what: "Portuguese plenary votes per party since 2022", licence: "Open data", url: "https://www.parlamento.pt/Cidadania/Paginas/DadosAbertos.aspx" },
  { name: "They Vote For You (OpenAustralia Foundation)", what: "Australian House of Representatives divisions since 2016", licence: "Free with attribution", url: "https://theyvoteforyou.org.au" },
  { name: "Assemblée nationale", what: "French recorded votes since 2022", licence: "Licence Ouverte", url: "https://data.assemblee-nationale.fr" },
  { name: "French Ministry of the Interior", what: "Municipal election labels 2014, 2020, 2026", licence: "Licence Ouverte", url: "https://www.data.gouv.fr" },
  { name: "Finnish Ministry of Justice", what: "Municipal election candidates 2017, 2021, 2025", licence: "Open data", url: "https://tulospalvelu.vaalit.fi" },
];

export default function SourcesPage() {
  return (
    <div className="bg-[#F6F3EE]">
      <header className="mx-auto max-w-[1160px] px-6">
        <SiteNav />
      </header>
      <main id="main" className="mx-auto flex max-w-[760px] flex-col gap-12 px-6 py-10 pb-16 text-base leading-relaxed">
        <div className="flex flex-col gap-3">
          <h1 className="font-display text-[clamp(40px,6vw,64px)] font-black leading-[0.95] tracking-[-0.02em] [font-stretch:78%]">
            Sources &amp; credits
          </h1>
          <p className="text-lg text-[#3B3830]">
            Every number on Polimap comes from public records. These are the sources, with thanks to the people who maintain them.
          </p>
        </div>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold">Data sources</h2>
          <ul className="flex flex-col">
            {SOURCES.map((s) => (
              <li key={s.name} className="flex flex-col gap-0.5 border-b border-[#D9D2C4] py-3">
                <a href={s.url} className="font-semibold text-accent hover:underline">{s.name}</a>
                <span className="text-[#3B3830]">{s.what}</span>
                <span className="font-mono text-xs uppercase tracking-[0.06em] text-[#6A6458]">{s.licence}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold">What is estimated by AI</h2>
          <p className="text-[#3B3830]">
            Two things are produced with an AI model (Claude), always applied the same way everywhere:
          </p>
          <ul className="flex list-disc flex-col gap-2 pl-5 text-[#3B3830]">
            <li>
              What each roll call, law and executive order does to personal freedom, which feeds the libertarian–authoritarian
              axis. Procedural and purely economic items are left out.
            </li>
            <li>
              Placements read from the opening of a Wikipedia article, for politicians with no votes, party or election record.
              Their profile says so.
            </li>
          </ul>
          <p className="text-[#3B3830]">
            Party and ideology positions are Polimap&apos;s own mapping of each ideology onto the compass. A placement is a
            summary of the record, not a verdict.
          </p>
        </section>

        <section id="report" className="flex scroll-mt-6 flex-col gap-3">
          <h2 className="font-display text-2xl font-extrabold">Report an error</h2>
          <p className="text-[#3B3830]">
            Wrong party, wrong office, a vote that isn&apos;t theirs? Tell us. You can also use the link on any politician&apos;s page.
          </p>
          <ReportForm page="/sources" />
        </section>
      </main>
    </div>
  );
}
