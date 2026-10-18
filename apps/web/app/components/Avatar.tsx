"use client";

import { useState } from "react";

/** A photo that falls back to a neutral placeholder when the image is missing
 *  or fails to load (old deputies' photo links, removed Wikimedia files). */
export default function Avatar({ src, alt = "", className }: { src: string | null; alt?: string; className: string }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) return <span aria-hidden className={`block bg-hairline ${className}`} />;
  return <img src={src} alt={alt} onError={() => setFailed(true)} className={`object-cover object-top ${className}`} />;
}
