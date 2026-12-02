"use client";

import clsx from "clsx";
import { useState } from "react";
import { CategoryIcon } from "./Icons";
import { safeUrl } from "@/lib/security";

/** Imagen de la fuente original. Si no existe o falla, un panel tipográfico de la categoría (nunca imágenes inventadas). */
export function StoryImage({
  src, alt, category, categoryName, className, priority = false,
}: { src: string | null; alt: string; category: string; categoryName: string; className?: string; priority?: boolean }) {
  const [failed, setFailed] = useState(false);
  const url = safeUrl(src); // solo http(s): nunca javascript: ni data:
  if (!url || failed) {
    return (
      <div className={clsx("relative overflow-hidden bg-raised grid-bg", className)} aria-hidden>
        <div className="absolute inset-0 bg-gradient-to-br from-accent/20 via-transparent to-signal/10" />
        <div className="absolute bottom-3 left-3 flex items-center gap-2 text-muted">
          <CategoryIcon slug={category} size={20} className="text-accent" />
          <span className="font-mono text-[10px] uppercase tracking-[0.18em]">{categoryName}</span>
        </div>
      </div>
    );
  }
  return (
    <div className={clsx("relative overflow-hidden bg-raised", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={url}
        alt={alt}
        loading={priority ? "eager" : "lazy"}
        fetchPriority={priority ? "high" : "auto"}
        decoding="async"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
        className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 group-hover:scale-[1.03]"
      />
    </div>
  );
}
