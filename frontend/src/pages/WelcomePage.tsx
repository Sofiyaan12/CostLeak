import { Link } from 'react-router-dom'
import { ShieldCheck, ArrowRight, Database, ChartNoAxesCombined, Search, FileCheck } from 'lucide-react'
import './welcome.css'

const features = [
  {Icon: Database, title: 'Understand your spending', text: 'Import financial records, organize datasets and compare spending across suppliers, departments and currencies.'},
  {Icon: Search, title: 'Find potential cost leaks', text: 'Review repeated payments, unusual amounts, supplier pricing and recurring expenses.'},
  {Icon: ChartNoAxesCombined, title: 'Plan with financial intelligence', text: 'Explore trends, compare historical spending and review forecast estimates.'},
  {Icon: FileCheck, title: 'Investigate with evidence', text: 'Review findings, track confirmed recoveries and export financial reports.'},
]
export default function WelcomePage() {
  return <main className="cl-welcome">
    <nav><span className="cl-brand"><ShieldCheck size={30}/> CostLeak</span><div className="cl-nav-links"><a href="https://github.com/Sofiyaan12/CostLeak" target="_blank" rel="noreferrer">GitHub</a><a href="https://www.linkedin.com/in/sofiyaan" target="_blank" rel="noreferrer">LinkedIn</a></div></nav>
    <section className="cl-hero"><p className="cl-eyebrow">OPEN SOURCE · LOCAL-FIRST FINANCIAL INTELLIGENCE</p><h1>Understand spending.<br/><span>Uncover potential cost leaks.</span></h1><p>Turn business financial records into clear, actionable insights. Review spending, investigate unusual payments and make informed decisions with evidence.</p><Link className="cl-enter" to="/">Enter CostLeak <ArrowRight size={20}/></Link><p className="cl-note">No account required. Anyone with access to this running local app can view its data. Use a trusted computer.</p></section>
    <section className="cl-features" aria-label="Features">{features.map(({Icon,title,text})=><article key={title}><Icon size={26}/><h2>{title}</h2><p>{text}</p></article>)}</section>
    <section className="cl-case"><p className="cl-eyebrow">REAL PUBLIC DATA CASE STUDY</p><h2>Chicago public payments</h2><p>Historical payment records reviewed to prioritize repeated voucher groups for investigation.</p><div className="cl-stats">{[['494,327','Source records'],['374,207','Dated records with vouchers'],['1,718','Priority voucher groups']].map(([n,label])=><div key={label}><strong>{n}</strong><span>{label}</span></div>)}</div><details><summary>How the review works</summary><p>Repeated voucher groups may represent legitimate multiple payment lines. The priority queue supports human review and does not establish fraud or confirmed loss.</p></details><a href="https://data.cityofchicago.org/Administration-Finance/Payments/s4vu-giwb/about_data" target="_blank" rel="noreferrer">View public data source</a></section>
    <footer><p>Developed by <strong>Mohammed Sofiyaan</strong> for business financial analysis.</p><div className="cl-nav-links"><a href="https://github.com/Sofiyaan12/CostLeak" target="_blank" rel="noreferrer">GitHub</a><a href="https://www.linkedin.com/in/sofiyaan" target="_blank" rel="noreferrer">LinkedIn</a></div></footer>
  </main>
}
