import { ScanText, CheckCircle2, AlertTriangle } from 'lucide-react'

export type SchemaCandidate = {
  field: string
  score: number
  reason: string
  compatibility?: {status:string, compatible_ratio:number|null}
}

export type SchemaMatch = {
  column: string
  candidates: SchemaCandidate[]
  ambiguous: boolean
  requires_confirmation: boolean
  value_profile?: {sampled:number, missing:number, dominant_type:string|null}
}

type Props = {
  matches: SchemaMatch[]
  mapping: Record<string, string>
  required: string[]
  busy: boolean
  onAccept: (field: string, column: string) => void
}

const fieldName = (value: string) =>
  value.replaceAll('_', ' ')
    .replace(/\bid$/, 'ID')
    .replace(/^./, c => c.toUpperCase())

const reasons: Record<string, string> = {
  canonical_or_known_alias: 'Known alias',
  semantic_alias: 'Semantic alias',
  fuzzy_match: 'Similar column name',
}

export default function SchemaIntelligence({
  matches, mapping, required, busy, onAccept,
}: Props) {
  const recognized = matches.filter(m => m.candidates.length > 0)
  const unknown = matches.filter(m => m.candidates.length === 0)
  const used = Object.values(mapping).filter(Boolean)

  return (
    <section className="ci-schema" aria-label="Schema intelligence">
      <div className="ci-schema-heading">
        <ScanText size={20} />
        <strong>Schema intelligence</strong>
      </div>

      <p className="ci-muted">
        {recognized.length} of {matches.length} source columns recognized.
        Matching scores are heuristic, not verified financial meanings.
        Confirm each suggestion before analysis.
      </p>

      <details open>
        <summary>Recognized columns ({recognized.length})</summary>

        <div className="ci-schema-list">
          {recognized.map(match => (
            <div className="ci-schema-card" key={match.column}>
              <strong>{match.column}</strong>
              {match.value_profile && <span className="ci-muted">Sample: {match.value_profile.sampled} rows · {match.value_profile.missing} missing · {match.value_profile.dominant_type || "No values"}</span>}

              {match.ambiguous && (
                <div className="ci-schema-warning">
                  <AlertTriangle size={15} />
                  Multiple possible meanings. Review carefully.
                </div>
              )}

              {match.candidates.map(candidate => {
                const matched = mapping[candidate.field] === match.column
                const occupied = !!mapping[candidate.field] && !matched
                const columnUsed = used.includes(match.column) && !matched
                const allowed = required.includes(candidate.field)
                const score = Math.round(candidate.score * 100)

                return (
                  <div className="ci-schema-candidate" key={candidate.field}>
                    <div className="ci-schema-info">
                      <span>{fieldName(candidate.field)}</span>
                      {candidate.compatibility && <span className="ci-muted">Value check: {candidate.compatibility.status.replaceAll("_", " ")}</span>}

                      <span className="ci-muted">
                        {reasons[candidate.reason] || candidate.reason}
                        {' · '}{score}/100
                      </span>

                      <div className="ci-schema-track"
                        role="meter"
                        aria-label="Header matching score"
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={score}>
                        <div style={{ width: `${score}%` }} />
                      </div>
                    </div>

                    {matched ? (
                      <span className="ci-schema-matched">
                        <CheckCircle2 size={16} /> Matched
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={busy || occupied || columnUsed || !allowed}
                        onClick={() => onAccept(candidate.field, match.column)}
                      >
                        {occupied ? 'Field occupied' :
                          columnUsed ? 'Column in use' :
                          !allowed ? 'Unavailable' : 'Use match'}
                      </button>
                    )}
                  </div>
                )
              })}
            </div>
          ))}

          {!recognized.length && (
            <p className="ci-muted">
              No recognized headers. Select columns manually.
            </p>
          )}
        </div>
      </details>

      {unknown.length > 0 && (
        <details>
          <summary>Unrecognized columns ({unknown.length})</summary>
          <div className="ci-schema-unknown">
            {unknown.map(match => (
              <span key={match.column}>{match.column}</span>
            ))}
          </div>
          <p className="ci-muted">
            Unrecognized columns may still contain useful information.
            Map them manually when their meaning is known.
          </p>
        </details>
      )}
    </section>
  )
}
