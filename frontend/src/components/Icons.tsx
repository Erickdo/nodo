import {
  AppWindow, Brain, Buildings, CellTower, CurrencyBtc, DeviceMobile, GameController, Lightbulb, Planet,
  RocketLaunch, Robot, ShieldWarning,
} from "@phosphor-icons/react/dist/ssr";
import type { Icon } from "@phosphor-icons/react";

const MAP: Record<string, Icon> = {
  "inteligencia-artificial": Brain,
  tecnologia: Lightbulb,
  ciberseguridad: ShieldWarning,
  "big-tech": Buildings,
  gadgets: DeviceMobile,
  software: AppWindow,
  startups: RocketLaunch,
  robotica: Robot,
  gaming: GameController,
  "espacio-ciencia": Planet,
  telecomunicaciones: CellTower,
  "blockchain-fintech": CurrencyBtc,
};

export function CategoryIcon({ slug, size = 16, className }: { slug: string; size?: number; className?: string }) {
  const I = MAP[slug] ?? Lightbulb;
  return <I size={size} weight="duotone" className={className} aria-hidden />;
}
