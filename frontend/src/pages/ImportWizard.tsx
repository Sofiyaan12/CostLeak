import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import * as Select from "@radix-ui/react-select"
import { Check, ChevronDown, Upload, CheckCircle2, ArrowRight, LoaderCircle } from 'lucide-react'
import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import type { AnalysisOverview } from '../types/api'
import './import.css'

type Mapping = Record<string, string>
type Preview = {columns:string[], required:string[], suggested:Mapping, hints?:Record<string,string[]>, rows:(string|null)[][]}
type Report = {
  rows:number, distinct:number, groups:number, extra:number,
  missing:{column:string,count:number,sample:number[]}[],
  dates:Record<string,number>, patterns:Record<string,number>|null,
  reference:string|null, date_field:string|null
}
type Summary = {count:number, currencies:string[]}
type Props = {busy:boolean, onBusy:(value:boolean)=>void}
const steps = ['Choose file','Match columns','Review']
const fieldName = (name:string) => name.replaceAll('_',' ').replace(/\bid$/, 'ID').replace(/^./, c=>c.toUpperCase())

const dateOptions = [
  {value:'auto',label:'Auto · unambiguous only'},
  {value:'DMY',label:'Day first · 31/12/2025'},
  {value:'MDY',label:'Month first · 12/31/2025'},
]

function ImportSelect({label,value,options,busy,onChange}:{
  label:string
  value:string
  options:{value:string,label:string,disabled?:boolean}[]
  busy:boolean
  onChange:(next:string)=>void
}) {
  return <div className="ci-field">
    <span>{label}</span>
    <Select.Root value={value} onValueChange={onChange} disabled={busy}>
      <Select.Trigger className="cl-control cl-filter-trigger" aria-label={label}
        aria-invalid={value==='clear'} title={options.find(o=>o.value===value)?.label}>
        <span className="cl-filter-value"><Select.Value /></span>
        <Select.Icon asChild><ChevronDown size={16}/></Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Content className="cl-filter-menu ci-menu" position="popper"
          align="start" sideOffset={6} collisionPadding={12}>
          <Select.Viewport className="cl-filter-viewport">
            {options.map(o=><Select.Item key={o.value} value={o.value}
              className="cl-filter-option" disabled={o.disabled}>
              <Select.ItemText>{o.label}</Select.ItemText>
              <Select.ItemIndicator className="cl-filter-check"><Check size={15}/></Select.ItemIndicator>
            </Select.Item>)}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  </div>
}

export default function ImportWizard({busy,onBusy}:Props) {
  const [file,setFile] = useState<File|null>(null)
  const [preview,setPreview] = useState<Preview|null>(null)
  const [mapping,setMapping] = useState<Mapping>({})
  const [order,setOrder] = useState('auto')
  const [summary,setSummary] = useState<Summary|null>(null)
  const [error,setError] = useState('')
  const [progress,setProgress] = useState('')
  const [drag,setDrag] = useState(false)
  const {setAnalysis} = useActiveAnalysis()
  const navigate = useNavigate()
  const [report,setReport] = useState<Report|null>(null)
  const [reference,setReference] = useState('')
  const [dateField,setDateField] = useState('')
  const large = !!file && file.size>25*1024*1024
  const headers = preview?.columns ?? []
  const choices = (other:string) => [{value:'none',label:'Skip this check'},
    ...headers.map((h,i)=>({value:String(i),label:h,disabled:h===other}))]
  const step = summary || report ? 2 : preview ? 1 : 0
  const picked = Object.values(mapping).filter(Boolean)
  const remaining = (preview?.required.length ?? 0) - picked.length

  function reset() {
    setError('')
    setFile(null)
    setOrder('auto')
    setPreview(null)
    setMapping({})
    setSummary(null)
    setReport(null)
    setReference('')
    setDateField('')
  }

  async function request(action:'profile'|'preview'|'validate'|'analyze', input:File|null) {
    if (!input || busy) return
    setError('')
    onBusy(true)
    setProgress({profile:'Reviewing all rows…',preview:'Reading sample…',validate:'Checking all rows…',analyze:'Analyzing transactions…'}[action])
    try {
      const form = new FormData()
      form.append('file',input)
      if(action==='profile') {
        form.append('reference',reference)
        form.append('date_field',dateField)
      } else if(action!=='preview') form.append('mapping',JSON.stringify(mapping))
      const response = await fetch('/api/v1/analysis/import/'+action+'?date_order='+order,{
        method:'POST',body:form,
      })
      const body = await response.json().catch(()=>null)
      if (!response.ok || !body) throw new Error(typeof body?.detail==='string' ? body.detail : 'Import failed. Check the local API and retry.')
      if (action==='preview') {
        const data = body as Preview
        setPreview(data)
        setMapping(data.suggested)
        const unique = (pattern:RegExp) => {
          const matches = data.columns.filter(h=>pattern.test(h.trim()))
          return matches.length===1 ? matches[0] : ''
        }
        setReference(unique(/^(voucher|invoice|transaction|payment|reference)([ _.-]+(number|no|id|ref))?$/i))
        setDateField(unique(/^(check|payment|transaction|invoice)[ _.-]+date$/i))
        setFile(input)
      } else if(action==='profile') {
        setReport(body as Report)
      } else if (action==='validate') {
        setSummary(body as Summary)
      } else {
        setAnalysis(body as AnalysisOverview)
        navigate('/')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to import this file.')
    } finally {
      onBusy(false)
      setProgress('')
    }
  }

  function choose(files:FileList|null) {
    if (!files?.length || busy) return
    const input = files[0]
    if(files.length!==1 || !/\.(csv|xlsx|parquet)$/i.test(input.name)) {
      setError('Choose one CSV, XLSX or Parquet file.')
    } else if (!input.size || input.size>(input.name.toLowerCase().endsWith('.csv')?64:25)*1024*1024) {
      setError('Choose a non-empty CSV up to 64 MiB or XLSX / Parquet up to 25 MiB.')
    } else {
      void request('preview',input)
    }
  }

  return <section className="surface cl-import" aria-busy={!!progress}>
    <div className="ci-line">
      <h2 className="text-xl font-semibold">Import transactions</h2>
      <span className="ci-muted">Step {step+1} of 3</span>
    </div>
    <ol>{steps.map((s,i)=><li key={s} aria-current={step===i?'step':undefined} className={i<=step?'ci-active':''}>{s}</li>)}</ol>
    {!preview && <label className={'ci-drop '+(drag?'ci-active':'')}
      onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)}
      onDrop={e=>{e.preventDefault();setDrag(false);choose(e.dataTransfer.files)}}>
      <Upload size={24}/>
      <strong>Drop a file here or browse</strong>
      <span className="ci-muted">CSV, XLSX (first sheet) or Parquet · 25 MiB for financial analysis · CSV review up to 64 MiB</span>
      <input className="sr-only" type="file" accept=".csv,.xlsx,.parquet" disabled={busy}
        onChange={e=>{choose(e.target.files);e.target.value=''}}/>
    </label>}
    {preview && <div className="ci-line">
      <strong>{file?.name}</strong>
      <button disabled={busy} onClick={reset}>Change file</button>
    </div>}
    {report && <>
      <div><strong>Data quality review</strong>
        <p className="ci-muted">Counts cover all imported rows. Repeated rows do not establish duplicate payments. Your active financial analysis is unchanged.</p>
      </div>
      <dl className="ci-review">
        <div><dt>Rows reviewed</dt><dd>{report.rows.toLocaleString()}</dd></div>
        <div><dt>Repeated groups</dt><dd>{report.groups.toLocaleString()}</dd></div>
        <div><dt>Extra copies</dt><dd>{report.extra.toLocaleString()}</dd></div>
      </dl>
      {report.date_field && <div><strong>{report.date_field} · date patterns</strong>
        <p>{Object.entries(report.dates).map(([k,v])=>fieldName(k)+' '+v.toLocaleString()).join(' · ')}</p></div>}
      {report.patterns && <div><strong>Repeated references · {report.reference}</strong>
        <p className="ci-muted">Blank references are excluded. {report.date_field && 'Only calendar dates are included, even when day and month order is ambiguous.'}</p>
        <dl className="ci-review">{Object.entries(report.patterns).map(([key,n])=>
          <div key={key}><dt>{fieldName(key)}</dt><dd>{n.toLocaleString()}</dd></div>)}</dl>
        <p className="ci-muted">Mixed references contain both identical and differing rows.</p></div>}
      <strong>{report.missing.length ? 'Missing values by column' : 'No blank cells detected'}</strong>
      {report.missing.length>0 && <div className="ci-scroll"><table><thead><tr><th>Column</th><th>Missing</th><th>Example data rows</th></tr></thead>
        <tbody>{report.missing.map(x=><tr key={x.column}><td>{x.column}</td><td>{x.count.toLocaleString()}</td><td>{x.sample.join(', ')}</td></tr>)}</tbody></table></div>}
      <div className="ci-actions"><button onClick={()=>setReport(null)}>Back to columns</button></div>
    </>}
    {preview && !summary && !report && <>
      <details>
        <summary>Preview source · first {preview.rows.length} rows</summary>
        <div className="ci-scroll" tabIndex={0}>
          <table><thead><tr>{preview.columns.map(h=><th key={h}>{h}</th>)}</tr></thead>
          <tbody>{preview.rows.map((row,i)=><tr key={i}>{row.map((cell,j)=>
            <td key={j} title={cell ?? undefined}>{cell?.trim() || '—'}</td>)}</tr>)}</tbody></table>
        </div>
      </details>
      <div className="ci-heading">
        <strong>Data quality &amp; repeated rows</strong>
        <p className="ci-muted">Available with any columns. Confirm the optional reference and date fields for a breakdown of repeated references.</p>
      </div>
      <div className="ci-grid">
        <ImportSelect label="Reference column" value={reference?String(headers.indexOf(reference)):'none'}
          options={choices(dateField)} busy={busy} onChange={v=>setReference(headers[Number(v)] || '')}/>
        <ImportSelect label="Date column" value={dateField?String(headers.indexOf(dateField)):'none'}
          options={choices(reference)} busy={busy} onChange={v=>setDateField(headers[Number(v)] || '')}/>
        <button className="ci-primary" disabled={busy} onClick={()=>void request('profile',file)}>Review all rows</button>
      </div>
      <div className="ci-muted">
        <strong>Financial analysis · {large?'File exceeds 25 MiB':remaining?'More fields required':'Ready for validation'}</strong>
        <p>Duplicate payments, price comparisons, quantity anomalies and recurring expenses require the full transaction schema.</p>
        {remaining>0 && <p>Unmatched fields · {preview.required.filter(k=>!mapping[k]).map(fieldName).join(', ')}</p>}
      </div>
      {!large && <>
      <div className="ci-line ci-heading">
        <div>
          <strong>{picked.length} of {preview.required.length} fields matched</strong>
          <p className="ci-muted">Clear a match to reuse its column. Unmatched columns are ignored.</p>
        </div>
        <button disabled={busy} onClick={()=>{setMapping(preview.suggested);setError('')}}>Reset matches</button>
      </div>
      {Object.entries(preview.hints ?? {}).map(([key,values])=>!mapping[key] &&
        <div key={key} className="ci-line"><span>Possible {fieldName(key)}</span>
          {values.map(h=><button key={h} disabled={busy||picked.includes(h)}
            onClick={()=>setMapping({...mapping,[key]:h})}>Use {h}</button>)}</div>)}
      <div className="ci-grid">
        {preview.required.map(key=><ImportSelect key={key} label={fieldName(key)} busy={busy}
          value={mapping[key] ? String(preview.columns.indexOf(mapping[key])) : 'clear'}
          options={[{value:'clear',label:mapping[key]?'Clear match':'Select column'},
            ...preview.columns.map((h,i)=>({value:String(i),label:h,
              disabled:picked.includes(h)&&mapping[key]!==h}))]}
          onChange={v=>{
            setMapping({...mapping,[key]:v==='clear'?'':preview.columns[Number(v)]})
            setError('')
          }}/>)}
        <ImportSelect label="Payment date order" value={order} busy={busy}
          options={dateOptions} onChange={v=>{setOrder(v);setError('')}}/>
      </div>
      <div className="ci-actions">
        <button className="ci-primary" disabled={busy||remaining!==0} onClick={()=>void request('validate',file)}>
          {remaining ? remaining+' unmatched' : 'Validate all rows'} <ArrowRight size={16}/>
        </button>
      </div>
      </>}
    </>}
    {summary && <>
      <dl className="ci-review">
        <div><dt>Rows validated</dt><dd className="ci-ready"><CheckCircle2 size={18}/>{summary.count.toLocaleString()}</dd></div>
        <div><dt>Currencies · no conversion</dt><dd>{summary.currencies.join(', ')}</dd></div>
        <div><dt>Payment date order</dt><dd>{dateOptions.find(o=>o.value===order)?.label}</dd></div>
      </dl>
      <div className="ci-actions">
        <button disabled={busy} onClick={()=>{setSummary(null);setError('')}}>Edit mapping</button>
        <button disabled={busy} className="ci-primary" onClick={()=>void request('analyze',file)}>Analyze dataset <ArrowRight size={16}/></button>
      </div>
    </>}
    {progress && <div role="status" className="flex gap-2"><LoaderCircle className="animate-spin" size={18}/>{progress}</div>}
    {error && <div role="alert">{error}</div>}
  </section>
}
