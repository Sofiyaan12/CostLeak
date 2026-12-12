import { Construction } from 'lucide-react'

interface ModulePageProps {
  title: string
}

export default function ModulePage({
  title,
}: ModulePageProps) {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">
        {title}
      </h1>

      <section className="surface flex flex-col items-center px-6 py-16 text-center">
        <Construction
          size={36}
          className="mb-4 text-[var(--primary)]"
        />

        <h2 className="text-lg font-semibold">
          Module under development
        </h2>

        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          This workspace will be connected to the
          financial engine in an upcoming checkpoint.
        </p>
      </section>
    </div>
  )
}
