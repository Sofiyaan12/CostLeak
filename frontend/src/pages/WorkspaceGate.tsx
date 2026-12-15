import {Link, Outlet, useLocation} from 'react-router-dom'
import {useState} from 'react'
import ReactEChartsCore from 'echarts-for-react/lib/core'
import * as echarts from 'echarts/core'
import {BarChart, LineChart, PieChart} from 'echarts/charts'
import {GridComponent,TooltipComponent,AriaComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
echarts.use([BarChart,LineChart,PieChart,GridComponent,TooltipComponent,AriaComponent,CanvasRenderer])
import {useSnapshot,markGroup,decide,recover,printReview,type Snapshot} from './session'

const routes:Record<string,string>={
  '/':'Overview','/intelligence':'Cost Intelligence','/suppliers':'Suppliers',
  '/recurring':'Recurring Expenses','/investigations':'Investigations',
  '/recovery':'Recovery','/audit':'Audit Trail','/reports':'Reports',
}
export default function WorkspaceGate(){
  const item=useSnapshot()
  const path=useLocation().pathname.replace(/\/+$/,'')||'/'
  return item && Object.prototype.hasOwnProperty.call(routes,path)
    ? <Workspace key={item.id} item={item} path={path}/> : <Outlet/>
}
function exportReview(item:Snapshot){
  const url=URL.createObjectURL(new Blob([JSON.stringify(item,null,2)],{type:'application/json'}))
  const link=document.createElement('a')
  link.href=url
  link.download='CostLeak-review-'+item.id+'.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),3000)
}
function Workspace({item,path}:{item:Snapshot,path:string}){
  const {report:r,queue}=item
  const stats=r.insights
  const [code,choose]=useState('')
  const [page,setPage]=useState(0)
  const [search,setSearch]=useState('')
  const [filter,setFilter]=useState('all')
  const x=stats?.totals.find(v=>v.code===code)??stats?.totals[0]
  const groups=r.examples??[]
  const home=path==='/'
  const selected=groups.filter(g=>{
    if(path==='/investigations'&&!queue.includes(g.first))return false
    if(search.trim()&&![g.first,g.second,g.count].some(n=>String(n).includes(search.trim())))return false
    const status=item.decisions[g.first]?.status??(queue.includes(g.first)?'marked':'unmarked')
    return filter==='all'||filter===status
  })
  const start=Math.min(page,Math.max(0,Math.ceil(selected.length/10)-1))*10
  const action='cl-control px-4 inline-flex items-center justify-center disabled:opacity-50'
  const card='surface p-5 space-y-3 min-w-0'
  const hint='text-sm text-[var(--text-secondary)]'
  const metrics=(values:Record<string,string|number>)=><dl className="grid gap-3 grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
    {Object.entries(values).map(([k,v])=><div key={k} className="surface p-3 space-y-1 min-w-0">
      <dt className={hint}>{k}</dt><dd className="text-xl font-semibold break-all tabular-nums">{v.toLocaleString()}</dd>
    </div>)}</dl>
  function list(title:string,rows:string[][],trend=false){
    trend=trend && rows.length>1
    const pie=title.startsWith("Amount sign")
    const values=rows.map(r=>Number(r[1].replaceAll(",","")))
    const option={animation:false,aria:{enabled:true},tooltip:{trigger:'axis',renderMode:'richText',confine:true},grid:{containLabel:true,left:12,right:20,top:15,bottom:15},xAxis:trend?{type:'category',data:rows.map(r=>r[0])}:{type:'value',axisLabel:{color:'#94a3b8'}},yAxis:trend?{type:'value'}:{type:'category',inverse:true,data:rows.map(r=>r[0]),axisLabel:{color:'#94a3b8',width:150,overflow:'truncate'}},series:[{type:trend?'line':'bar',data:rows.map(r=>Number(r[1].replaceAll(',',''))),itemStyle:{color:'#38bdf8'}}]}
    return <section className={card}><h2 className="font-semibold">{title} · {x?.code}</h2>
      {rows.length>0?<ReactEChartsCore echarts={echarts} option={pie?{aria:{enabled:true},tooltip:{trigger:"item",renderMode:"richText"},series:[{type:"pie",radius:["35%","65%"],data:rows.map((r,i)=>({name:r[0],value:values[i]})).filter(r=>r.value>0),label:{color:"#94a3b8"}}]}:option} style={{height:Math.max(180,Math.min(320,rows.length*26))}}/>:<p className={hint}>No eligible values for this chart.</p>}
      <p className={hint}>{trend ? 'Each point shows the total for one period. The line connects consecutive displayed periods.' : 'Compare the displayed groups using the chart and exact values below.'} Chart positions are approximate; the table preserves exact values.</p>
      <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="text-left p-2">{trend?'Period':'Group'}</th><th className="text-right p-2">Exact value</th></tr></thead><tbody>{rows.map(([label,value],i)=><tr key={i} className="border-t border-[var(--border)]"><td className="p-2 break-words">{label}</td><td className="p-2 text-right tabular-nums">{value}</td></tr>)}</tbody></table></div></section>
  }
  return <div className="space-y-5">
    <div className="flex flex-wrap justify-between gap-3 items-center">
      <div className="min-w-0"><p className="text-sm text-[var(--primary)]">Universal Adaptive Analytics · {routes[path]}</p>
      <h1 className="text-xl font-semibold break-all">{item.name}</h1></div>
      <div className="flex flex-wrap gap-2">
      {stats && stats.totals.length>1 && <select className={action} aria-label="Currency" value={x?.code} onChange={e=>choose(e.target.value)}>
        {stats.totals.map(t=><option key={t.code}>{t.code}</option>)}</select>}
      <Link className={action} to="/datasets">Manage dataset</Link></div>
    </div>
    <p className={hint}>{r.warehouse_id?'Canonical snapshot review: repeated rows refer to normalized records, not necessarily identical source records. ':''}Stored in this tab through refresh. Export before closing or switching. Repeated records require investigation. No verified losses or recoveries.</p>
    {home && <>
      {metrics({'Rows reviewed':r.rows,'Distinct rows':r.distinct,'Repeated groups':r.groups,'Extra copies':r.extra,'Marked groups':queue.length,'Decisions recorded':Object.keys(item.decisions).length})}
      {x && metrics({['Net amount · '+x.code]:x.net,'Rows in currency':x.rows,'Zero or negative':x.nonpositive})}
      {!!x?.undated_rows && <p className={hint}>{x.undated_rows.toLocaleString()} {x.code} rows without dates are included in totals and excluded from time trends.</p>}
      {r.canonical && <section className={card}><h2 className="font-semibold">Canonical schema coverage</h2><p>{Object.keys(r.canonical.mapped).length} mapped source fields · {r.canonical.missing.length} unavailable fields</p><details><summary>Field quality and source mapping</summary>{Object.entries(r.canonical.nulls).map(([field,n])=><div key={field} className="flex flex-wrap justify-between gap-2 text-sm"><span>{field.replaceAll('_',' ')} · {r.canonical?.mapped[field]??'No source column'}</span><span>{n} null · {r.canonical?.invalid[field]??'unknown'} invalid</span></div>)}</details></section>}
      <section className={card}><h2 className="font-semibold">Coverage</h2>
        <p className={hint}>Date order · {item.order} · Source amounts include repeats, credits and all statuses. No currency conversion.</p>
        {stats?.needs ? <p>Totals require {stats.needs.join(', ')}. Reopen the file in Datasets to change matches.</p> :
          <p>{stats?.included.toLocaleString()} rows included across currencies. {Object.entries(stats?.excluded??{}).map(([k,n])=>k+' excluded '+n.toLocaleString()).join(' · ')}</p>}
        {!!stats?.other_codes && <p>{stats.other_codes} additional currency codes outside the top 20 are omitted.</p>}
        <Link className="inline-block text-[var(--primary)]" to="/intelligence">Review repeated rows →</Link>
      </section>
      <section className={card}><h2 className="font-semibold">Data review flow</h2><div className="grid grid-cols-2 lg:grid-cols-4 gap-2">{[[r.rows,"Source rows"],[r.distinct,"Distinct rows"],[r.groups,"Repeated groups"],[queue.length,"Marked groups"]].map(([n,label])=><div key={label} className="border border-[var(--border)] rounded-lg p-3 text-center"><strong className="text-xl">{n}</strong><p className={hint}>{label}</p></div>)}</div><p className={hint}>Counts describe review stages, not confirmed losses.</p></section>
      {x && <div className="grid gap-4 lg:grid-cols-2">{x.months.length>0 && list('Latest 12 available months',x.months,true)}
        {!!x.years?.length && list('Annual net amount',x.years,true)}
        {Object.entries(x.dimensions??{}).filter(([,rows])=>rows.length).map(([key,rows])=><div key={key}>{list(key.replaceAll('_',' '),rows)}</div>)}
        {!!x.products?.length && list('Leading products',x.products)}
        {!!x.bands?.length && list('Amount sign distribution (row counts)',x.bands)}
        {!!x.vendors.length && list('Leading vendors',x.vendors.slice(0,5))}</div>}
    </>}
    {path==='/suppliers' && (x?.vendors.length ? <>
      <p className={hint}>Ranked by signed amount. {x.blank.toLocaleString()} rows without a vendor excluded from ranking.</p>
      {list('Top 10 vendors',x.vendors)}</>:<p className={card}>No ranked vendors. Check vendor, date, amount and currency in Datasets.</p>)}
    {path==='/recurring' && <>
      <p className={card}>Monthly totals alone cannot establish a recurring expense. The recurring detector requires validated transaction and product details.</p>
      {x && list('Monthly activity',x.months)}
      {x && <p className={hint}>Vendors with positive amounts in at least three distinct months, ranked by net amount across all included rows. Frequency alone does not establish a subscription.</p>}
      {x && (x.frequent?.length ? list('Frequent vendors',x.frequent) : <p>No qualifying vendors to show.</p>)}</>}
    {(home||path==='/intelligence') && stats?.screening && <section className={card}>
      <h2 className="font-semibold">Independent financial screening</h2>
      <p className={hint}>Screening candidates only, not confirmed losses. Price: above product median by 20%, minimum 10 rows and 3 suppliers. Quantity: modified Z-score above 3.5, minimum 30 rows and nonzero MAD. Repeated references are not proof of duplicate payment.</p>
      {metrics(Object.fromEntries(stats.screening.map(rule=>[rule.title,rule.eligible?rule.count:'Unavailable'])))}
      {path==='/intelligence' && stats.screening.map(rule=><details key={rule.title}><summary>{rule.title} · {rule.eligible?rule.count+' candidates':'Missing required fields'}</summary>
        <p className={hint}>Up to 500 candidates shown. Observed and baseline values are source units; reference screening baseline is the first row number.</p>
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th>Row</th><th>Group</th><th>Observed</th><th>Baseline</th></tr></thead><tbody>{rule.examples.map(e=><tr key={e.row}><td>{e.row}</td><td>{e.group}</td><td>{e.observed}</td><td>{e.baseline}</td></tr>)}</tbody></table></div></details>)}
    </section>}
    {(path==='/intelligence'||path==='/investigations') && <>
      <section className={card}><h2 className="font-semibold">{path==='/intelligence'?'Exact row repeats':'Marked for review'} · {selected.length.toLocaleString()}</h2>
        <p className={hint}>Showing up to 5,000 repeated groups across all dates and currencies. Row numbers start after the header. Marks stay in this tab and create no financial cases.</p>
        <div className="flex flex-wrap gap-2">
          <input className="cl-control px-3" aria-label="Search row numbers" placeholder="Search row or copy count" value={search} onChange={e=>{setSearch(e.target.value);setPage(0)}}/>
          <select className={action} aria-label="Review status" value={filter} onChange={e=>{setFilter(e.target.value);setPage(0)}}>
            <option value="all">All statuses</option><option value="marked">Marked</option><option value="unmarked">Unmarked</option><option>Confirmed</option><option>Dismissed</option>
          </select>
        </div>
        <p className={hint}>Showing {selected.length?start+1:0}–{Math.min(start+10,selected.length)} of {selected.length.toLocaleString()} matching groups</p>
        {!selected.length && <Link to="/intelligence">{groups.length?'Select groups in Cost Intelligence →':'No repeated groups available.'}</Link>}
        {selected.slice(start,start+10).map(g=><div key={g.first} className="flex flex-wrap justify-between items-center gap-2 border-t border-[var(--border)] pt-3">
          <div><strong>Rows {g.first.toLocaleString()} and {g.second.toLocaleString()}</strong><p className={hint}>{g.count} copies including original</p></div>
          {item.decisions[g.first] ? <p>{item.decisions[g.first].status} · {item.decisions[g.first].note}</p> : <>
          <button className={action} onClick={()=>markGroup(g.first)}>{queue.includes(g.first)?'Remove mark':'Mark for review'}</button>
          {path==='/investigations' && <DecisionForm row={g.first}/>}</>}</div>)}
        {selected.length>10 && <div className="flex gap-3"><button className={action} disabled={!start} onClick={()=>setPage(start/10-1)}>Previous</button>
          <button className={action} disabled={start+10>=selected.length} onClick={()=>setPage(start/10+1)}>Next</button></div>}
      </section>
      {path==='/intelligence' && <section className={card}><h2>Full analysis requirements</h2>{stats?.rules.map(rule=><p key={rule.title} className={hint}>{rule.title} · {rule.reason}</p>)}
        {r.missing.map(m=><p key={m.column}>{m.column} · {m.count.toLocaleString()} blank</p>)}</section>}
    </>}
    {path==='/recovery' && <Ledger item={item}/>}
    {path==='/audit' && <section className={card}><h2>Review activity · browser log</h2>{item.log.map((line,i)=><p key={i} className={hint}>{line}</p>)}</section>}
    {path==='/reports' && <section className={card}><h2>Dataset review report</h2>
      <p className={hint}>Includes all currency summaries shown, coverage, quality counts, sample row numbers and session marks. The executive PDF requires full analysis.</p>
      <button className={action} onClick={()=>exportReview(item)}>Download JSON</button>
      <button className={action} onClick={()=>printReview(item)}>Print / Save PDF</button></section>}
  </div>
}

function DecisionForm({row}:{row:number}){
  return <form className="flex flex-wrap gap-2 w-full" onSubmit={event=>{
    event.preventDefault()
    const form=new FormData(event.currentTarget)
    const confirmed=form.get('status')==='Confirmed'
    decide(row,{status:confirmed?'Confirmed':'Dismissed',note:String(form.get('note')).trim(),
      code:confirmed?String(form.get('code')).toUpperCase():'',amount:confirmed?String(form.get('amount')):''})
  }}>
    <select className="cl-control px-2" name="status" aria-label="Decision"><option>Dismissed</option><option>Confirmed</option></select>
    <input className="cl-control px-2" name="note" required maxLength={240} placeholder="Reason / evidence reference"/>
    <input className="cl-control px-2 w-24" name="code" maxLength={3} placeholder="Currency"/>
    <input className="cl-control px-2" name="amount" placeholder="Confirmed amount"/>
    <button className="cl-control px-3">Save decision</button>
  </form>
}
function Ledger({item}:{item:Snapshot}){
  const rows=item.queue.filter(n=>item.decisions[n]?.status==='Confirmed')
  const cents=(v:string)=>{const [a,b='']=v.split('.');return BigInt(a+b.padEnd(2,'0'))}
  const money=(v:bigint)=>`${(v/100n).toLocaleString()}.${String(v%100n).padStart(2,'0')}`
  const totals=new Map<string,{confirmed:bigint,recovered:bigint}>()
  for(const row of rows){
    const d=item.decisions[row]
    const t=totals.get(d.code)??{confirmed:0n,recovered:0n}
    t.confirmed+=cents(d.amount)
    t.recovered+=item.entries.filter(e=>e.row===row).reduce((n,e)=>n+cents(e.value),0n)
    totals.set(d.code,t)
  }
  return <section className="surface p-5 space-y-4">
    <h2>Manually confirmed cases · {rows.length}</h2>
    <p>Record documented receipts only. This review ledger is separate from verified financial cases.</p>
    {[...totals].map(([code,t])=><div key={code} className="grid gap-3 sm:grid-cols-3">
      {Object.entries({Confirmed:t.confirmed,'Reported recovery':t.recovered,Outstanding:t.confirmed-t.recovered}).map(([label,value])=><div key={label} className="surface p-4"><p>{label} · {code}</p><strong className="text-xl tabular-nums">{money(value)}</strong></div>)}
    </div>)}
    {!rows.length && <Link to="/investigations">Review marked groups →</Link>}
    {rows.map(row=><article key={row} className="space-y-2">
      <strong>Row {row} · {item.decisions[row].code} {item.decisions[row].amount}</strong>
      {item.entries.filter(e=>e.row===row).map(e=><p key={e.receipt}>{e.receipt} · {e.value}</p>)}
      <form className="flex flex-wrap gap-2" onSubmit={event=>{
        event.preventDefault()
        const data=new FormData(event.currentTarget)
        recover(row,String(data.get('value')),String(data.get('receipt')))
      }}>
        <input className="cl-control px-2" required name="receipt" placeholder="Receipt ID" maxLength={80}/>
        <input className="cl-control px-2" required name="value" placeholder="Amount received"/>
        <button className="cl-control px-3">Record recovery</button>
      </form>
    </article>)}
  </section>
}
