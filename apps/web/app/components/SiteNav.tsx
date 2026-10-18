import Link from "next/link";

/** Logo + links. `dark` for the pages that open on a dark band (home, politician). */
export default function SiteNav({ dark = false }: { dark?: boolean }) {
  const text = dark ? "text-white" : "text-ink";
  return (
    <nav className="flex flex-wrap items-center justify-between gap-4 py-4">
      <Link href="/" className={`flex items-center gap-2.5 ${text}`}>
        <span aria-hidden className="flex h-2.5 w-7 overflow-hidden rounded-full">
          <span className={`flex-1 ${dark ? "bg-[#3987E5]" : "bg-dem"}`} />
          <span className={`flex-1 ${dark ? "bg-[#E66767]" : "bg-rep"}`} />
        </span>
        <span className="font-display text-[22px] font-extrabold">Polimap</span>
      </Link>
      <div className={`flex flex-wrap gap-6 font-medium ${dark ? "text-[#C3C8D2]" : "text-body"}`}>
        <Link href="/" className="hover:underline">
          Countries
        </Link>
        <Link href="/methodology" className="hover:underline">
          How scores work
        </Link>
      </div>
    </nav>
  );
}
