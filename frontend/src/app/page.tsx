import { BackendStatusCard } from "@/components/BackendStatusCard";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-xl px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">LifeOS</h1>
      <p className="mt-3 text-zinc-600">
        Milestone M0: a landing page and a backend health check. No LifeOS
        features exist yet.
      </p>
      <div className="mt-8">
        <BackendStatusCard />
      </div>
    </main>
  );
}
