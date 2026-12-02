import clsx from "clsx";
import Link from "next/link";
import type { Story } from "@/lib/types";
import { StoryMeta, TierBadge } from "./Meta";
import { StoryImage } from "./StoryImage";

export function StoryCard({ story, variant = "feature", className }: {
  story: Story;
  variant?: "feature" | "row" | "mini";
  className?: string;
}) {
  const href = `/noticia/${story.slug}`;

  if (variant === "mini") {
    return (
      <article className={clsx("group relative py-3", className)}>
        <h3 className="text-[15px] font-semibold leading-snug text-ink group-hover:text-accent">
          <Link href={href} className="link-cover">{story.title}</Link>
        </h3>
        <StoryMeta story={story} showCategory={false} className="mt-1.5" />
      </article>
    );
  }

  if (variant === "row") {
    return (
      <article className={clsx("group relative grid grid-cols-[1fr_112px] gap-4 py-4 sm:grid-cols-[1fr_168px]", className)}>
        <div className="min-w-0">
          <div className="mb-1.5 flex items-center gap-2">
            <TierBadge tier={story.tier} />
            {story.is_breaking && <span className="font-mono text-[10px] font-bold tracking-wider text-alert">ÚLTIMA HORA</span>}
          </div>
          <h3 className="text-[16px] font-semibold leading-snug text-ink group-hover:text-accent sm:text-[17px]">
            <Link href={href} className="link-cover">{story.title}</Link>
          </h3>
          {story.summary && <p className="mt-1.5 line-clamp-2 text-[14px] leading-relaxed text-muted">{story.summary}</p>}
          <StoryMeta story={story} className="mt-2" />
        </div>
        <StoryImage src={story.image_url} alt="" category={story.category.slug} categoryName={story.category.name}
          className="aspect-[4/3] self-start rounded-xl" />
      </article>
    );
  }

  return (
    <article className={clsx("group relative flex flex-col overflow-hidden card transition-colors hover:border-accent/50", className)}>
      <StoryImage src={story.image_url} alt="" category={story.category.slug} categoryName={story.category.name}
        className="aspect-[16/9]" />
      <div className="flex flex-1 flex-col p-4">
        <div className="mb-2 flex items-center gap-2">
          <TierBadge tier={story.tier} />
          {story.is_breaking && <span className="font-mono text-[10px] font-bold tracking-wider text-alert">ÚLTIMA HORA</span>}
        </div>
        <h3 className="text-[17px] font-semibold leading-snug tracking-tight text-ink group-hover:text-accent">
          <Link href={href} className="link-cover">{story.title}</Link>
        </h3>
        {story.summary && <p className="mt-2 line-clamp-3 text-[14px] leading-relaxed text-muted">{story.summary}</p>}
        <StoryMeta story={story} className="mt-auto pt-3" />
      </div>
    </article>
  );
}
