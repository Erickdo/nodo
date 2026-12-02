import { ImageResponse } from "next/og";
import { SITE } from "@/lib/site";

export const alt = `${SITE.name} — ${SITE.tagline}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OG() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
        background: "#06070a", color: "#eceff5", padding: 72, fontFamily: "sans-serif",
        backgroundImage: "radial-gradient(circle at 85% 15%, rgba(46,123,255,.35), transparent 45%)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
          <div style={{ width: 64, height: 64, borderRadius: 999, background: "#2e7bff", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <div style={{ width: 22, height: 22, borderRadius: 999, background: "#06070a" }} />
          </div>
          <div style={{ fontSize: 64, fontWeight: 900, letterSpacing: 12 }}>{SITE.name}</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 58, fontWeight: 700, lineHeight: 1.1 }}>Las noticias de tecnología que importan, resumidas en español.</div>
          <div style={{ marginTop: 24, fontSize: 26, color: "#969eb0", letterSpacing: 4, textTransform: "uppercase" }}>{SITE.tagline}</div>
        </div>
      </div>
    ),
    size,
  );
}
