import {switchSnapshot,useSnapshot,saveCopy,savedReviews,reopen,forget} from './session'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import * as Select from "@radix-ui/react-select"
import { Check, ChevronDown, Upload, CheckCircle2, ArrowRight, LoaderCircle } from 'lucide-react'
import { useActiveAnalysis } from '../hooks/useActiveAnalysis'
import type { AnalysisOverview } from '../types/api'
import SchemaIntelligence from '../components/ui/SchemaIntelligence'
import type { SchemaMatch } from '../components/ui/SchemaIntelligence'
import './import.css'

type Mapping = Record<string, string>
type Preview = {columns:string[], required:string[], suggested:Mapping, hints?:Record<string,string[]>, schema_intelligence?:SchemaMatch[], rows:(string|null)[][]}
export type Report = {
  warehouse_id?:string
  canonical?:{rows:number,mapped:Record<string,string>,missing:string[],invalid:Record<string,number>,nulls:Record<string,number>}
  examples?:{first:number,second:number,count:number}[]
  insights?: {
    screening?:{title:string,eligible:boolean,count:number,examples:{row:number,group:string,observed:string,baseline:string}[]}[],
    undated?:boolean, rules:{title:string,reason:string}[], needs?:string[], included:number,
    excluded:Record<string,number>,other_codes:number,
    totals:{code:string,rows:number,undated_rows?:number,net:string,nonpositive:number,blank:number,
      dimensions?:Record<string,string[][]>,years?:string[][],products?:string[][],bands?:string[][],frequent?:string[][],vendors:string[][],months:string[][]}[]
  }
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
  const [persist,setPersist] = useState(false)
  const [file,setFile] = useState<File|null>(null)
  const [preview,setPreview] = useState<Preview|null>(null)
  const [mapping,setMapping] = useState<Mapping>({})
  const [order,setOrder] = useState('auto')
  const [summary,setSummary] = useState<Summary|null>(null)
  const [error,setError] = useState('')
  const [progress,setProgress] = useState('')
  const [drag,setDrag] = useState(false)
  const {setAnalysis,clearAnalysis} = useActiveAnalysis()
  const active=useSnapshot()
  const [copies,setCopies]=useState(savedReviews)
  const [reviewKey,setReviewKey]=useState('')
  const [unit,setUnit] = useState('')
  const settings=JSON.stringify([order,unit])
  function activate(data:Report,input:File){
    switchSnapshot({id:crypto.randomUUID(),name:input.name,order,unit:extra.currency||unit,
      vendor:extra.vendor,report:data,decisions:{},entries:[],queue:[],log:[new Date().toISOString()+' · Opened dataset review']})
    clearAnalysis()
    navigate('/')
  }
  const navigate = useNavigate()
  const [report,setReport] = useState<Report|null>(null)
  const [reference,setReference] = useState('')
  const [dateField,setDateField] = useState('')
  const [extra,setExtra] = useState({amount:'',vendor:'',currency:''})
  const [notice,setNotice] = useState('')
  function updateMapping(field:string,column:string) {
    if(column && Object.entries(mapping).some(
      ([key,value])=>key!==field && value===column
    )) return

    setMapping(current=>({...current,[field]:column}))

    if(field==='total_amount') {
      setExtra(current=>({...current,amount:column}))
    }

    if(field==='supplier_name' || field==='supplier_id') {
      const vendor = field==='supplier_name'
        ? column || mapping.supplier_id || ''
        : mapping.supplier_name || column
      setExtra(current=>({...current,vendor}))
    }

    if(field==='currency') {
      setExtra(current=>({...current,currency:column}))
      setUnit('')
    }

    if(field==='payment_date') {
      setDateField(column)
    }

    setError('')
    setReport(null)
    setSummary(null)
  }

  const stats = report?.insights
  const large = !!file && file.size>25*1024*1024
  const headers = preview?.columns ?? []
  const choices = (other:string) => [{value:'none',label:'Skip this check'},
    ...headers.map((h,i)=>({value:String(i),label:h,disabled:h===other}))]
  function template(save:boolean) {
    try {
      const key='costleak.columns.v1.'+JSON.stringify([...headers].sort())
      if(save){
        localStorage.setItem(key,JSON.stringify({mapping,reference,dateField,extra,order}))
        setNotice('Column choices saved on this browser. Confirm currency each time.')
        return
      }
      const item=localStorage.getItem(key)
      if(!item){setNotice('No saved matches for these headers.');return}
      const x=JSON.parse(item)
      if(![x.reference,x.dateField,x.extra.amount,x.extra.vendor,x.extra.currency,...Object.values(x.mapping)]
          .every(v=>v===''||headers.includes(v)) || !dateOptions.some(o=>o.value===x.order)
          || !Object.keys(x.mapping).every(k=>preview?.required.includes(k))) throw Error()
      setMapping(x.mapping)
      setReference(x.reference)
      setDateField(x.dateField)
      setExtra(x.extra)
      setOrder(x.order)
      setUnit('')
      setNotice('Matches loaded. Check the columns and date order before reviewing.')
    }catch{setNotice('Browser storage unavailable or template invalid. Select columns manually.')}
  }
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

  async function request(action:'profile'|'preview'|'validate'|'analyze', input:File|null,openAfter=false) {
    if (!input || busy) return
    setError('')
    onBusy(true)
    setProgress({profile:'Reviewing all rows…',preview:'Reading sample…',validate:'Checking all rows…',analyze:'Analyzing transactions…'}[action])
    try {
      const form = new FormData()
      form.append('file',input)
      if(action==='profile') {
        form.append('persist',String(persist))
        form.append('mapping',JSON.stringify(mapping))
        form.append('value_field',extra.amount || mapping.total_amount || '')
        form.append('vendor_field',extra.vendor || mapping.supplier_name || mapping.supplier_id || '')
        form.append('currency_field',extra.currency || mapping.currency || '')
        form.append('unit',(extra.currency || mapping.currency)?'':unit)
        form.append('reference',reference)
        form.append('date_field',dateField || mapping.payment_date || '')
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
        setUnit('')
        setNotice('')
        setExtra({
          vendor:data.suggested.supplier_name || data.suggested.supplier_id || unique(/^(vendor|supplier|payee|merchant)([ _.-]+name)?$/i),
          amount:data.suggested.total_amount || unique(/^modified_amount$/i) || unique(/^(amount|amount paid|paid amount|total amount|payment amount|net amount)$/i),
          currency:data.suggested.currency || unique(/^(currency([ _.-]+code)?|ccy)$/i),
        })
        setFile(input)
      } else if(action==='profile') {
        setReviewKey(settings)
        setReport(body as Report)
        if((body as Report).insights?.needs?.includes('date') && !(dateField || mapping.payment_date)) throw new Error('Outdated backend: restart CostLeak before analyzing undated data.')
        if(openAfter)activate(body as Report,input)
      } else if (action==='validate') {
        setSummary(body as Summary)
      } else {
        switchSnapshot(null)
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
    {copies.map(c=><div key={c.id} className="ci-line">
      <strong>Saved · {c.name} · {c.rows.toLocaleString()} rows</strong>
      <button disabled={busy} onClick={()=>{
        if(active&&!window.confirm('Replace the open review with this saved copy?'))return
        if(reopen(c.id)){clearAnalysis();navigate('/')}else setError('Unable to open saved review.')
      }}>Open copy</button>
      <button disabled={busy} onClick={()=>{if(window.confirm('Delete this saved copy?')){forget(c.id);setCopies(savedReviews())}}}>Delete copy</button>
    </div>)}
    {active && <div className="ci-line">
      <button disabled={busy} onClick={()=>{saveCopy();setCopies(savedReviews())}}>Save copy locally</button><strong>Active review · {active.name}</strong>
      <button disabled={busy} onClick={()=>navigate('/')}>Overview</button>
      <button disabled={busy} onClick={()=>{if(window.confirm("Clear this review and all its records?"))switchSnapshot(null)}}>Close review</button></div>}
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
      <div className="ci-heading">
        <strong>Open this dataset in Overview</strong>
        <p className="ci-muted">Replaces the current workspace for this tab. {!large && remaining===0?'Full analysis will validate the transaction mapping.':'Analysis includes quality checks and eligible summaries.'} Saved in this browser tab through refresh. Closing the review clears its records.</p>
      </div>
      <div className="ci-review-controls">
        {!(extra.currency || mapping.currency) && <label className="ci-field">Single currency (optional)
          <input className="cl-control px-3" placeholder="e.g. USD" maxLength={3} disabled={busy} value={unit}
            onChange={e=>setUnit(e.target.value.toUpperCase())}/></label>}
        <ImportSelect label="Date order" value={order} options={dateOptions} busy={busy} onChange={setOrder}/>
        <div className="ci-actions">
        <button disabled={busy} onClick={()=>setReport(null)}>Back to columns</button>
        <button className="ci-primary" disabled={busy||!file||!!(unit&&!/^[A-Z]{3}$/.test(unit))} onClick={()=>{
          if(!file)return
          if(!large && remaining===0){void request('analyze',file);return}
          void request('profile',file,true)
        }}>{busy?'Analyzing…':'Analyze dataset →'}</button>
        </div>
      </div>
      {unit&&!/^[A-Z]{3}$/.test(unit) && <p>Enter a three-letter code or leave it blank.</p>}
      {reviewKey!==settings && <p role="status">Results below use previous settings. Analyze dataset will recalculate before opening.</p>}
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
      {stats && <>
        <div className="ci-heading"><strong>{stats.undated?'Undated amounts':'Dated amounts'}</strong>
          <p className="ci-muted">Source values include repeats, credits and all statuses. No conversion or payment verification. Exclusions count the first issue per row.</p></div>
        {stats.needs ? <p>To calculate totals, select {stats.needs.join(', ')} above or return to columns.</p> :
          <p>{stats.included.toLocaleString()} included {Object.entries(stats.excluded).map(([k,n])=>
            <span key={k}> · {k} excluded {n.toLocaleString()}</span>)}</p>}
        {stats.totals.map(x=><div key={x.code} className="space-y-3">
          <dl className="ci-review">
            <div><dt>Net amount · {x.code}</dt><dd className="break-all">{x.net}</dd></div>
            <div><dt>Included rows</dt><dd>{x.rows.toLocaleString()}</dd></div>
            <div><dt>Zero or negative</dt><dd>{x.nonpositive.toLocaleString()}</dd></div>
          </dl>
          {!extra.vendor ? <p>Select a vendor column for rankings.</p> : <p>Rows without vendor · {x.blank.toLocaleString()}</p>}
          {[x.vendors,x.months].map((rows,i)=>rows.length>0 && <details key={i}>
            <summary className="cursor-pointer">{i?'Latest 12 available months':'Top 10 vendors by net amount'}</summary>
            <div className="ci-scroll"><table><thead><tr><th>{i?'Month':'Vendor'}</th><th>Net · {x.code}</th></tr></thead>
              <tbody>{rows.map(([label,value],j)=><tr key={j}><td>{label}</td><td>{value}</td></tr>)}</tbody></table></div>
          </details>)}
        </div>)}
        {stats.other_codes>0 && <p>{stats.other_codes} additional currency codes omitted from display.</p>}
        <div className="ci-heading"><strong>Financial checks · mapping requirements</strong>
          <p className="ci-muted">Based on full transaction matches. All four checks require full validation before running. Review creates no cases.</p></div>
        <div className="ci-scroll"><table><thead><tr><th>Check</th><th>Requirements</th></tr></thead>
          <tbody>{stats.rules.map(r=><tr key={r.title}><td>{r.title}</td><td style={{whiteSpace:'normal'}}>{r.reason}</td></tr>)}</tbody></table></div>
      </>}
      <strong>{report.missing.length ? 'Missing values by column' : 'No blank cells detected'}</strong>
      {report.missing.length>0 && <div className="ci-scroll"><table><thead><tr><th>Column</th><th>Missing</th><th>Example data rows</th></tr></thead>
        <tbody>{report.missing.map(x=><tr key={x.column}><td>{x.column}</td><td>{x.count.toLocaleString()}</td><td>{x.sample.join(', ')}</td></tr>)}</tbody></table></div>}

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
      {preview.schema_intelligence && (
        <SchemaIntelligence
          matches={preview.schema_intelligence}
          mapping={mapping}
          required={preview.required}
          busy={busy}
          onAccept={updateMapping}
        />
      )}
      <div className="ci-heading">
        <strong>Data quality &amp; repeated rows</strong>
        <p className="ci-muted">Available with any columns. Confirm the optional reference and date fields for a breakdown of repeated references.</p>
      </div>
      <div className="ci-grid">
        <ImportSelect label="Reference column" value={reference?String(headers.indexOf(reference)):'none'}
          options={choices(dateField)} busy={busy} onChange={v=>setReference(headers[Number(v)] || '')}/>
        <ImportSelect label="Date column" value={dateField?String(headers.indexOf(dateField)):'none'}
          options={choices(reference)} busy={busy} onChange={v=>setDateField(headers[Number(v)] || '')}/>
        {(['amount','vendor','currency'] as const).map(k=><ImportSelect key={k}
          label={fieldName(k)+' column'} busy={busy}
          value={extra[k]?String(headers.indexOf(extra[k])):'none'}
          options={choices('')} onChange={v=>{setExtra({...extra,[k]:headers[Number(v)]||''});if(k==='currency')setUnit('')}}/>)}
        <ImportSelect label="Review date order" busy={busy} value={order} options={dateOptions} onChange={setOrder}/>
        {!(extra.currency || mapping.currency) && <label className="ci-field">Single currency for entire file
          <input className="cl-control px-3" disabled={busy} placeholder="Optional · e.g. USD" maxLength={3}
            value={unit} onChange={e=>setUnit(e.target.value.toUpperCase())}/></label>}
      </div>
      <p className="ci-muted">For financial totals, check the amount field; dates are optional. Check and confirm a currency column or one code for all rows. Leave currency empty for quality checks alone.</p>
      <div className="ci-actions flex-wrap">
        <button disabled={busy} onClick={()=>template(true)}>Save matches</button>
        <button disabled={busy} onClick={()=>template(false)}>Load matches</button>

      </div>
      <div role="status">{notice}
      </div>
      <div className="ci-muted">
        <strong>Advanced transaction mapping · {large?'File exceeds 25 MiB':remaining?'Optional additional fields':'Ready for validation'}</strong>
        <p>Duplicate payments, price comparisons, quantity anomalies and recurring expenses require the full transaction schema.</p>
        {remaining>0 && <p>Unmatched fields · {preview.required.filter(k=>!mapping[k]).map(fieldName).join(', ')}</p>}
      </div>
      {!large && <>
      <div className="ci-line ci-heading">
        <div>
          <strong>{picked.length} of {preview.required.length} fields matched</strong>
          <p className="ci-muted">Clear a match to reuse its column. Unmatched columns are ignored.</p>
        </div>
        <button disabled={busy} onClick={()=>{setMapping(preview.suggested);
          setExtra({
            amount:preview.suggested.total_amount || '',
            vendor:preview.suggested.supplier_name || preview.suggested.supplier_id || '',
            currency:preview.suggested.currency || '',
          });
          setDateField(preview.suggested.payment_date || '');
          setUnit('');
          setError('')}}>Reset matches</button>
      </div>
      {!preview.schema_intelligence && Object.entries(preview.hints ?? {}).map(([key,values])=>!mapping[key] &&
        <div key={key} className="ci-line"><span>Possible {fieldName(key)}</span>
          {values.map(h=><button key={h} disabled={busy||picked.includes(h)}
            onClick={()=>updateMapping(key,h)}>Use {h}</button>)}</div>)}
      <div className="ci-grid">
        {preview.required.map(key=><ImportSelect key={key} label={fieldName(key)} busy={busy}
          value={mapping[key] ? String(preview.columns.indexOf(mapping[key])) : 'clear'}
          options={[{value:'clear',label:mapping[key]?'Clear match':'Select column'},
            ...preview.columns.map((h,i)=>({value:String(i),label:h,
              disabled:picked.includes(h)&&mapping[key]!==h}))]}
          onChange={v=>{
            updateMapping(key,v==='clear'?'':preview.columns[Number(v)])
          }}/>)}
        <ImportSelect label="Payment date order" value={order} busy={busy}
          options={dateOptions} onChange={v=>{setOrder(v);setError('')}}/>
      </div>
      </>}
      <div className="ci-actions">
        <label><input type="checkbox" checked={persist} disabled={busy} onChange={e=>{setPersist(e.target.checked);setReport(null)}}/> Save canonical snapshot locally</label>
        <button className="ci-primary" disabled={busy} onClick={()=>void request('profile',file)}>Review dataset <ArrowRight size={16}/></button>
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
