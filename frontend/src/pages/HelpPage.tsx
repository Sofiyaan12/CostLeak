import {useState} from 'react'
import {Link} from 'react-router-dom'
import {ArrowUpRight, ChevronDown, Mail, Database, Code2, BriefcaseBusiness} from 'lucide-react'
import {navigation} from '../components/layout/navigation'
const guides = [
 ['Datasets','/datasets',['Choose a CSV, Excel or Parquet file.','Preview the columns. Match each field to the correct source column.','Choose the date order and currency if requested.','Enable local snapshot storage to keep a copy in Warehouse.','Review the data quality results. Select Analyze dataset to open the results.']],
 ['Warehouse','/warehouse',['Click a saved dataset name to make it active.','Rename changes its display name. Export Parquet saves a copy. Delete removes the local snapshot.','Select two original datasets using the checkboxes, then Merge selected snapshots. All rows are appended, including repeats.','Validate active snapshot checks file integrity and screens a sample for unusual amounts.','Run intelligence screens a sample and estimates future spending when enough monthly history exists.','Apply filters to change the totals below. Clear filters restores all rows.','Analyze in Overview opens full detection when supported; incomplete data opens adaptive review.']],
 ['Overview','/',['Check the dataset name and currency.','Read spending totals, findings and estimated exposure.','Exposure is a potential amount to investigate, not confirmed savings.','Use the navigation to explore the underlying results.']],
 ['Cost Intelligence','/intelligence',['Select the currency and available filters.','Compare spending and potential exposure across groups.','Open a finding to read the supporting details.']],
 ['Suppliers','/suppliers',['Compare suppliers and product prices.','Review unusually high prices against the comparison baseline.','Check contracts and product specifications before confirming a problem.']],
 ['Recurring Expenses','/recurring',['Review repeated payments and possible overlapping subscriptions.','Compare suppliers, dates and estimated annual amounts.','Check whether the services are actually redundant before taking action.']],
 ['Investigations','/investigations',['Choose a case and expand its details.','Review the source records and reason for the flag.','Record a review decision where available. Confirm only with supporting evidence.']],
 ['Recovery','/recovery',['Open a confirmed case.','Record a recovery only after checking the actual payment or credit.','Demo recoveries are simulated, not real money recovered.']],
 ['Audit Trail','/audit',['Review recorded actions and their order.','Expand a record to read its details.','Export or retain the relevant evidence for your review.']],
 ['Reports','/reports',['Choose the current analysis and currency where available.','Download JSON for structured records.','Download PDF or use the print option to save a readable report, depending on the analysis mode.']],
 ['System','/system',['Check whether the financial engine is operational.','Review the application environment and API version.','If the engine is unavailable, restart the local application.']],
] as const
export default function HelpPage(){
 const [opened, setOpened] = useState<string | null>(null)

 return <main className="space-y-6">
  <header>
   <h1 className="text-2xl font-semibold">Help &amp; guidance</h1>
   <p>Everything you need to explore CostLeak with confidence.</p>
  </header>

  <div className="grid items-start gap-4 sm:grid-cols-2 xl:grid-cols-3">
   {guides.map(([name,path,steps])=>{
    const Icon = navigation.find(item=>item.path===path)?.icon
    const expanded = opened === path
    const id = 'guide-' + name.replaceAll(' ','-')

    return <section key={path}
     className={'surface overflow-hidden transition-all duration-300 ' +
      (expanded ? 'sm:col-span-2 xl:col-span-3' : '')}>

     <button type="button"
      aria-expanded={expanded}
      aria-controls={id}
      onClick={()=>setOpened(expanded ? null : path)}
      className="flex w-full items-center gap-4 p-5 text-left transition-colors hover:bg-[var(--surface-hover)]">

      {Icon && <Icon size={24}
       className="shrink-0 text-[var(--primary)]"
       aria-hidden="true"/>}

      <span className="min-w-0 flex-1">
       <span className="block font-semibold">{name}</span>
       <span className="block text-xs text-[var(--text-secondary)]">
        {steps.length} steps · {expanded ? 'Hide guide' : 'Explore guide'}
       </span>
      </span>

      <ChevronDown size={18}
       aria-hidden="true"
       className={'shrink-0 text-[var(--primary)] transition-transform duration-300 ' +
        (expanded ? 'rotate-180' : '')}/>
     </button>

     <div id={id}
      inert={!expanded}
      aria-hidden={!expanded}
      className={'grid transition-all duration-300 motion-reduce:transition-none ' +
       (expanded ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0')}>
      <div className="min-h-0 overflow-hidden">
       <div className="space-y-5 border-t border-[var(--border)] p-5">
        <ol className="space-y-4">
         {steps.map((step,index)=>
          <li key={step} className="flex items-start gap-3">
           <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--surface-hover)] text-sm font-semibold text-[var(--primary)]">
            {index+1}
           </span>
           <span className="pt-1">{step}</span>
          </li>
         )}
        </ol>
        <Link className="cl-control inline-flex items-center gap-2 px-4 py-2"
         to={path}>
         Open {name} <ArrowUpRight size={15}/>
        </Link>
       </div>
      </div>
     </div>
    </section>
   })}

   <Link to="/contact"
    className="surface flex items-center gap-4 p-5 no-underline transition-colors hover:bg-[var(--surface-hover)]">
    <Mail size={24} className="text-[var(--primary)]" aria-hidden="true"/>
    <span className="flex-1 font-semibold">Contact developer</span>
    <ArrowUpRight size={16} aria-hidden="true"/>
   </Link>
  </div>
<section className="surface p-6 sm:p-8 space-y-6" aria-labelledby="example-title">
      <header className="space-y-2">
        <p className="text-xs font-semibold tracking-widest uppercase text-[var(--primary)]">Real-world case study · Chicago · December 2026</p>
        <h2 id="example-title" className="text-2xl font-semibold tracking-tight">From complex data to clear decisions.</h2>
        <p className="text-[var(--text-secondary)]">Prioritizing public payments for financial review.</p>
      </header>
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
        {[["494,327","Public records"],["374,207","Dated records"],["19,989","Repeated voucher numbers"],["1,718","Priority voucher groups"]].map(([value,label])=><div key={label} className="rounded-2xl border border-white/10 bg-white/5 p-4 sm:p-5"><strong className="block text-xl sm:text-3xl tracking-tight tabular-nums text-[var(--primary)]">{value}</strong><span className="text-sm text-[var(--text-secondary)]">{label}</span></div>)}
      </div>
      <div className="rounded-2xl border border-white/10 p-5 space-y-4">
        <div><strong className="block text-4xl tracking-tight text-[var(--primary)]">91.4%</strong><p className="font-medium">Smaller initial review queue</p></div>
        <div className="flex h-2 rounded-full overflow-hidden bg-white/10" aria-hidden="true"><span className="bg-[var(--primary)] rounded-full" style={{width:'8.6%'}}/></div>
        <div className="grid gap-4 sm:grid-cols-2 text-sm"><div><strong>1,718 · Review first</strong><p className="text-[var(--text-secondary)]">780 identical-only and 938 mixed voucher groups.</p></div><div><strong>18,271 · Sample next</strong><p className="text-[var(--text-secondary)]">Voucher groups with differing entries.</p></div></div>
      </div>
      <p className="text-sm text-[var(--text-secondary)]">Review invoices and settlement records before confirming a loss. Repeated entries alone are not proof of duplicate payments.</p>
      <a className="surface group flex items-center gap-4 p-4 no-underline transition-colors hover:bg-[var(--surface-hover)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]" href="https://data.cityofchicago.org/Administration-Finance/Payments/s4vu-giwb" target="_blank" rel="noreferrer"><Database size={24} className="shrink-0 text-[var(--primary)]" aria-hidden="true"/><span className="flex-1"><strong className="block">Explore the original dataset</strong><span className="text-sm text-[var(--text-secondary)]">City of Chicago · Open data · Opens a new tab</span></span><ArrowUpRight size={18} aria-hidden="true"/></a>
    </section>
</main>}
export function ContactPage(){
 const links=[{title:'Get in touch',detail:'mohammedsofiyaan12@gmail.com',href:'mailto:mohammedsofiyaan12@gmail.com',icon:Mail},{title:'LinkedIn',detail:'Connect with the developer',href:'https://www.linkedin.com/in/sofiyaan',icon:BriefcaseBusiness},{title:'GitHub',detail:'Explore, contribute or report an issue',href:'https://github.com/Sofiyaan12/CostLeak',icon:Code2}]
 return <main className="mx-auto max-w-4xl space-y-5"><section className="surface p-6 sm:p-10 text-center space-y-4"><div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl border border-white/10 bg-[var(--primary)]/10 text-3xl font-semibold text-[var(--primary)]">MS</div><p className="text-xs font-semibold tracking-widest uppercase text-[var(--primary)]">Meet the developer</p><h1 className="text-3xl font-semibold tracking-tight">Mohammed Sofiyaan</h1><p className="text-[var(--primary)]">Creator of CostLeak</p><p className="mx-auto max-w-lg text-[var(--text-secondary)]">Building open-source technology for smarter financial decisions.</p></section><div className="grid gap-3">{links.map(({title,detail,href,icon:Icon})=><a key={title} href={href} target={href.startsWith('https:')?'_blank':undefined} rel="noreferrer" className="surface group flex items-center gap-4 p-5 no-underline transition-colors hover:bg-[var(--surface-hover)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"><span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white/5 text-[var(--primary)]"><Icon size={23} aria-hidden="true"/></span><span className="min-w-0 flex-1"><strong className="block">{title}</strong><span className="block break-words text-sm text-[var(--text-secondary)]">{detail}</span></span><ArrowUpRight size={18} className="shrink-0 text-[var(--primary)]" aria-hidden="true"/></a>)}</div><footer className="space-y-2 text-center text-sm text-[var(--text-secondary)]"><p>Open source · Apache 2.0 · Local-first</p><p>Please keep private financial records out of support requests.</p></footer></main>
}
