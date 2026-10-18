/** The public address of the site; set NEXT_PUBLIC_SITE_URL to the domain when deployed. */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");
