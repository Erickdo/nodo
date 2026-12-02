import type { Metadata } from "next";
import { AdminPanel } from "./AdminPanel";

export const metadata: Metadata = { title: "Administración", robots: { index: false, follow: false } };

export default function AdminPage() {
  return (
    <div className="container-site max-w-4xl py-10">
      <AdminPanel />
    </div>
  );
}
