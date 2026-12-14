import {useState} from 'react'
import {useQuery,useMutation,useQueryClient} from '@tanstack/react-query'
import {Link,useNavigate} from 'react-router-dom'
import {useActiveAnalysis} from '../hooks/useActiveAnalysis'
import type {AnalysisOverview} from '../types/api'
import {switchSnapshot} from './session'
import type {Report} from './ImportWizard'
import ReactEChartsCore from 'echarts-for-react/lib/core'
import * as echarts from 'echarts/core'
import {BarChart,LineChart} from 'echarts/charts'
import {GridComponent,TooltipComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
echarts.use([BarChart,LineChart,GridComponent,TooltipComponent,CanvasRenderer])
type Snapshot={id:string,name:string,rows:number,parents?:string[]}
type Period={month:string,net:string,mom_delta:string|null,yoy_delta:string|null}
type Analytics={rows:number,excluded:number,totals:{currency:string,net:string,rows:number,months:Period[]}[]}
type Drift={added:string[],removed:string[],mapping_changed:string[]}
async function api<T>(path:string,init?:RequestInit):Promise<T>{
  const res=await fetch('/api/v1/warehouse'+path,init)
  if(!res.ok){const body=await res.json().catch(()=>null);throw new Error(typeof body?.detail==='string'?body.detail:`Warehouse request failed (${res.status})`)}
  return res.json() as Promise<T>
}
const control='cl-control px-3 py-2'
export default function WarehousePage(){
  const client=useQueryClient()
  const navigate=useNavigate()
  const {setAnalysis,clearAnalysis}=useActiveAnalysis()
  const analyze=useMutation({mutationFn:async(id:string)=>{try{return {full:await api<AnalysisOverview>('/analyze/'+id,{method:'POST'})}}catch(e){if(!(e instanceof Error)||!e.message.startsWith('Full detection requires'))throw e;return {adaptive:await api<{name:string,report:Report}>('/review/'+id)}}},onSuccess:r=>{if(r.full){switchSnapshot(null);setAnalysis(r.full)}else if(r.adaptive){clearAnalysis();switchSnapshot({id:crypto.randomUUID(),name:r.adaptive.name,report:r.adaptive.report,order:'ISO canonical',unit:'',vendor:'',log:['Opened canonical snapshot review'],queue:[],decisions:{},entries:[]})}navigate('/')}})
  const [selected,setSelected]=useState('')
  const [keys,setKeys]=useState<string[]>([])
  const [filters,setFilters]=useState({currency:'',supplier:'',department:'',start:'',end:''})
  const [applied,setApplied]=useState(filters)
  const catalog=useQuery({queryKey:['warehouse'],queryFn:()=>api<Snapshot[]>('')})
  const active=catalog.data?.some(s=>s.id===selected)?selected:catalog.data?.[0]?.id??''
  const validation=useMutation({mutationFn:(id:string)=>api<{integrity:boolean,rows:number,row_count_matches:boolean,screening:{sample_rows:number,method:string,groups:{currency:string,sample_rows:number,status:string,candidate_count:number,examples:{index:number,amount:string,median:string,modified_z:string}[]}[]}}>('/validation/'+id)})
  const options=useQuery({queryKey:['warehouse-options',active],enabled:!!active,queryFn:()=>api<Record<string,string[]>>('/options/'+active)})
  const manage=useMutation({mutationFn:({action,id,name}:{action:string,id:string,name?:string})=>api<{id:string}>('/'+action+'/'+id+(name?'?'+new URLSearchParams({name}):''),{method:'POST'}),onSuccess:()=>{setKeys([]);void client.invalidateQueries({queryKey:['warehouse']})}})
  const params=new URLSearchParams(Object.entries(applied).filter(([,v])=>v))
  const analytics=useQuery({queryKey:['warehouse-analytics',active,applied],enabled:!!active,queryFn:()=>api<Analytics>('/analytics/'+active+'?'+params)})
  const drift=useQuery({queryKey:['warehouse-drift',keys],enabled:keys.length===2,queryFn:()=>api<Drift>('/drift/'+keys.join('/'))})
  const merge=useMutation({mutationFn:()=>api<{id:string}>('/merge',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(keys)}),onSuccess:r=>{setSelected(r.id);setKeys([]);void client.invalidateQueries({queryKey:['warehouse']})}})
  return <div className="space-y-5">
    <header><h1 className="text-2xl font-semibold">Financial warehouse</h1><p>Persistent local canonical snapshots · <Link to="/datasets" className="underline">Import a dataset</Link> and enable local snapshot storage.</p></header>
    {catalog.isError&&<p role="alert">Unable to load warehouse.</p>}
    {catalog.isPending&&<p>Loading snapshots…</p>}
    {catalog.data?.length===0&&<p className="surface p-4">No saved datasets. Enable storage when reviewing an import.</p>}
    {!!catalog.data?.length&&<section className="surface p-4 space-y-3"><h2 className="font-semibold">Saved datasets</h2>
      {catalog.data.map(s=><div key={s.id} className="flex flex-wrap gap-3 items-center"><input type="checkbox" aria-label={'Select '+s.name+' for merge or comparison'} checked={keys.includes(s.id)} onChange={e=>setKeys(old=>e.target.checked?[...old,s.id]:old.filter(k=>k!==s.id))}/><button className={control+(active===s.id?' border-2 border-sky-500 font-semibold':'')} disabled={analyze.isPending} onClick={()=>{setSelected(s.id);analyze.reset();validation.reset()}} aria-pressed={active===s.id}>{active===s.id?'Active · ':''}{s.name} · {s.id.slice(0,8)}</button><span>{s.rows.toLocaleString()} rows</span><button className={control} disabled={manage.isPending} onClick={()=>{const name=window.prompt('Dataset display name',s.name);if(name?.trim())manage.mutate({action:'rename',id:s.id,name})}}>Rename</button><a className={control} href={'/api/v1/warehouse/export/'+s.id}>Export Parquet</a><button className={control} disabled={manage.isPending} onClick={()=>{if(window.confirm('Permanently delete this local snapshot?'))manage.mutate({action:'delete',id:s.id})}}>Delete</button></div>)}
      <button className={control} disabled={keys.length<2||keys.length>20||merge.isPending||keys.some(k=>catalog.data?.find(s=>s.id===k)?.parents?.length)} onClick={()=>{if(window.confirm('Append selected snapshots? Repeated transactions will be retained.'))merge.mutate()}}>Merge selected snapshots</button>
      {manage.isError&&<p role="alert">Dataset operation failed. Delete dependent merged snapshots first.</p>}{merge.isError&&<p role="alert">Merge failed. Choose original snapshots.</p>}
      {keys.length===2&&<div><h3>Schema comparison (first selected → second)</h3>{drift.isError&&<p>Comparison unavailable.</p>}{drift.data&&Object.entries(drift.data).map(([k,v])=><p key={k}>{k.replaceAll('_',' ')}: {v.join(', ')||'None'}</p>)}</div>}
    </section>}
    {active&&<><section className="surface p-4 space-y-2"><h2 className="font-semibold">Snapshot validation and statistical screening</h2><button className={control} disabled={validation.isPending} onClick={()=>validation.mutate(active)}>{validation.isPending?'Validating…':'Validate active snapshot'}</button>{validation.isError&&<p role="alert">{validation.error.message}</p>}{validation.data&&validation.variables===active&&<div className="space-y-2"><p>Content hash: {validation.data.integrity?'Matched':'Mismatch'} · Row count: {validation.data.row_count_matches?'Matched':'Mismatch'} · {validation.data.rows.toLocaleString()} rows</p><p>{validation.data.screening.method}</p>{validation.data.screening.groups.map(g=><div key={g.currency}><strong>{g.currency}: {g.candidate_count} screening candidates</strong><p>{g.sample_rows} sampled rows · {g.status}</p>{g.examples.map(e=><p key={e.index}>Row {e.index+1}: {e.amount} · Median {e.median} · Modified Z {Number(e.modified_z).toFixed(2)}</p>)}</div>)}</div>}</section><section className="surface p-4 space-y-2"><h2 className="font-semibold">Universal financial intelligence</h2><p>Analyze the entire selected snapshot using the existing detection engine. Overview filters below do not restrict this analysis. Incomplete snapshots open adaptive review instead.</p><button className={control} disabled={analyze.isPending} onClick={()=>analyze.mutate(active)}>{analyze.isPending?'Analyzing…':'Analyze '+(catalog.data?.find(s=>s.id===active)?.name??'snapshot')+' in Overview'}</button>{analyze.isError&&<p role="alert">{analyze.error.message}</p>}</section><form className="surface p-4 space-y-3" onSubmit={e=>{e.preventDefault();setApplied({...filters})}}><h2 className="font-semibold">Overview filters</h2><div className="grid gap-3 md:grid-cols-3">{Object.entries(filters).map(([k,v])=><label key={k} className="flex flex-col gap-1">{k}<input className={control} list={k==='start'||k==='end'?undefined:'warehouse-'+k} type={k==='start'||k==='end'?'date':'text'} value={v} onChange={e=>setFilters(old=>({...old,[k]:e.target.value}))}/><datalist id={'warehouse-'+k}>{options.data?.[k==='supplier'?'supplier_name':k]?.map(v=><option key={v} value={v}/>)}</datalist></label>)}</div><button className={control} disabled={!!filters.start&&!!filters.end&&filters.start>filters.end}>Apply filters</button><button type="button" className={control} onClick={()=>{const empty={currency:'',supplier:'',department:'',start:'',end:''};setFilters(empty);setApplied(empty)}}>Clear filters</button></form>
    {analytics.isError&&<p role="alert">Analytics unavailable. Check the dataset and filters.</p>}{analytics.isFetching&&<p>Loading analytics…</p>}
    {analytics.data&&<><p>{analytics.data.rows.toLocaleString()} filtered rows · {analytics.data.excluded.toLocaleString()} excluded for missing amount or currency. Undated amounts are included unless a date filter is applied. No FX conversion.</p>{analytics.data.totals.map(t=><section key={t.currency} className="surface p-4 space-y-3"><h2 className="font-semibold">{t.currency} · Net {t.net}</h2><p>{t.rows.toLocaleString()} eligible rows</p>{t.months.length>0&&<ReactEChartsCore echarts={echarts} style={{height:260}} option={{tooltip:{trigger:'axis',renderMode:'richText'},grid:{containLabel:true},xAxis:{type:'category',data:t.months.map(m=>m.month)},yAxis:{type:'value'},series:[{type:t.months.length>1?'line':'bar',data:t.months.map(m=>Number(m.net))}]}}/>}<div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr>{['Month','Net','MoM delta','YoY delta'].map(h=><th key={h} className="text-left p-2">{h}</th>)}</tr></thead><tbody>{t.months.map(m=><tr key={m.month}>{[m.month,m.net,m.mom_delta??'Unavailable',m.yoy_delta??'Unavailable'].map((v,i)=><td key={i} className="p-2">{v}</td>)}</tr>)}</tbody></table></div></section>)}</> }</>}
  </div>
}
