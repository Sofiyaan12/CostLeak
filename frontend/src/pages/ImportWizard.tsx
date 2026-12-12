import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import * as Select from "@radix-ui/react-select"
import { Check, ChevronDown, Upload, CheckCircle2, ArrowRight, LoaderCircle } from 'lucide-react'
import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import type { AnalysisOverview } from '../types/api'
import './import.css'

type Mapping = Record<string, string>
type Preview = {columns:string[], required:string[], suggested:Mapping, rows:(string|null)[][]}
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
  const step = summary ? 2 : preview ? 1 : 0
  const picked = Object.values(mapping).filter(Boolean)
  const remaining = (preview?.required.length ?? 0) - picked.length

  function reset() {
    setError('')
    setFile(null)
    setOrder('auto')
    setPreview(null)
    setMapping({})
    setSummary(null)
  }

  async function request(action:'preview'|'validate'|'analyze', input:File|null) {
    if (!input || busy) return
    setError('')
    onBusy(true)
    setProgress({preview:'Reading sample…',validate:'Checking all rows…',analyze:'Analyzing transactions…'}[action])
    try {
      const form = new FormData()
      form.append('file',input)
      if(action!=='preview') form.append('mapping',JSON.stringify(mapping))
      const response = await fetch('/api/v1/analysis/import/'+action+'?date_order='+order,{
        method:'POST',body:form,
      })
      const body = await response.json().catch(()=>null)
      if (!response.ok || !body) throw new Error(typeof body?.detail==='string' ? body.detail : 'Import failed. Check the local API and retry.')
      if (action==='preview') {
        const data = body as Preview
        setPreview(data)
        setMapping(data.suggested)
        setFile(input)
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
    } else if (!input.size || input.size>25*1024*1024) {
      setError('Choose a non-empty file up to 25 MB.')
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
      <span className="ci-muted">CSV, XLSX (first worksheet) or Parquet · 25 MB maximum</span>
      <input className="sr-only" type="file" accept=".csv,.xlsx,.parquet" disabled={busy}
        onChange={e=>{choose(e.target.files);e.target.value=''}}/>
    </label>}
    {preview && <div className="ci-line">
      <strong>{file?.name}</strong>
      <button disabled={busy} onClick={reset}>Change file</button>
    </div>}
    {preview && !summary && <>
      <details>
        <summary>Preview source · first {preview.rows.length} rows</summary>
        <div className="ci-scroll" tabIndex={0}>
          <table><thead><tr>{preview.columns.map(h=><th key={h}>{h}</th>)}</tr></thead>
          <tbody>{preview.rows.map((row,i)=><tr key={i}>{row.map((cell,j)=>
            <td key={j} title={cell ?? undefined}>{cell?.trim() || '—'}</td>)}</tr>)}</tbody></table>
        </div>
      </details>
      <div className="ci-line ci-heading">
        <div>
          <strong>{picked.length} of {preview.required.length} fields matched</strong>
          <p className="ci-muted">Clear a match to reuse its column. Unmatched columns are ignored.</p>
        </div>
        <button disabled={busy} onClick={()=>{setMapping(preview.suggested);setError('')}}>Reset matches</button>
      </div>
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
