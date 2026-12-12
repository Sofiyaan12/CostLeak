import {useSyncExternalStore} from 'react'
import type {Report} from './ImportWizard'

export type Snapshot = {
  id:string, name:string, report:Report, order:string, unit:string, vendor:string,
  log:string[], queue:number[], decisions:Record<number,Decision>, entries:Entry[]
}
type Decision={status:'Dismissed'|'Confirmed',note:string,code:string,amount:string}
type Entry={row:number,receipt:string,value:string}
const key='costleak.review.v2'
function restore():Snapshot|null{
  try{
    const data=JSON.parse(sessionStorage.getItem(key)??'null')
    return data?.id && data?.report?.examples && data?.entries && data?.decisions ? data:null
  }catch{return null}
}
function cents(value:string){
  if(!/^\d{1,16}(\.\d{1,2})?$/.test(value))return -1n
  const [whole,fraction='']=value.split('.')
  return BigInt(whole+fraction.padEnd(2,'0'))
}
function record(next:Snapshot,event:string){
  switchSnapshot({...next,log:[new Date().toISOString()+' · '+event,...next.log]})
}
export function decide(row:number,d:Decision){
  if(!active||!active.queue.includes(row)||active.decisions[row])return
  if(!d.note.trim()||d.status==='Confirmed'&&(!/^[A-Z]{3}$/.test(d.code)||cents(d.amount)<=0n)){
    window.alert('Add a reason. Confirmation also requires a currency code and a positive amount with up to two decimals.')
    return
  }
  record({...active,decisions:{...active.decisions,[row]:d}},d.status+' · row '+row+' · '+d.note)
}
export function recover(row:number,value:string,reference:string){
  const d=active?.decisions[row]
  if(!active||d?.status!=='Confirmed')return
  const receipt=reference.trim().toUpperCase()
  const paid=active.entries.filter(e=>e.row===row).reduce((n,e)=>n+cents(e.value),0n)
  if(!receipt||active.entries.some(e=>e.receipt===receipt)||cents(value)<=0n||paid+cents(value)>cents(d.amount)){
    window.alert('Use a unique receipt and a positive amount within the outstanding balance.')
    return
  }
  record({...active,entries:[...active.entries,{row,value,receipt}]},'Reported recovery · row '+row+' · '+d.code+' '+value+' · '+receipt)
}
export function printReview(item:Snapshot){
  const w=window.open('','_blank')
  if(!w){window.alert('Allow pop-ups to print this review.');return}
  w.opener=null
  const doc=w.document
  doc.title='CostLeak dataset review'
  doc.body.style.cssText='font:14px/1.55 system-ui;margin:36px;color:#15283e;overflow-wrap:anywhere'
  function add(tag:string,value:string){
    const node=doc.createElement(tag)
    node.textContent=value
    doc.body.appendChild(node)
  }
  add('h1','CostLeak · Dataset review')
  add('h2',item.name)
  add('p',item.id+' · '+new Date().toISOString())
  const r=item.report
  add('p',r.rows+' rows · '+r.groups+' repeated groups · '+r.extra+' extra copies')
  add('p','Repeated rows require review. Signed totals include repeats, credits and all statuses. Decisions and recoveries are user reported.')
  add('p','Date order '+item.order+' · Currency source '+(item.unit||'unconfirmed'))
  if(r.insights?.needs)add('p','Missing '+r.insights.needs.join(', '))
  for(const [k,n] of Object.entries(r.insights?.excluded??{}))add('p',k+' excluded · '+n)
  for(const t of r.insights?.totals??[]){
    add('h2',t.code+' '+t.net+' · '+t.rows+' dated rows')
    for(const [name,value] of [...t.months,...t.vendors])add('div',name+' · '+value)
  }
  if(r.insights?.other_codes)add('p',r.insights.other_codes+' other currencies omitted')
  add('h2','Investigation log')
  for(const line of item.log)add('div',line)
  for(const row of item.queue){
    const d=item.decisions[row]
    if(d?.status==='Confirmed')add('p','Row '+row+' · confirmed '+d.code+' '+d.amount)
  }
  w.focus()
  w.print()
}

let active:Snapshot|null=restore()
const listeners=new Set<()=>void>()
function subscribe(fn:()=>void){
  listeners.add(fn)
  return ()=>{listeners.delete(fn)}
}
export function useSnapshot(){
  return useSyncExternalStore(subscribe,()=>active)
}
export function switchSnapshot(next:Snapshot|null){
  try{
    if(next)sessionStorage.setItem(key,JSON.stringify(next))
    else sessionStorage.removeItem(key)
  }catch{
    window.alert('Browser storage unavailable or full. Export the review before refreshing.')
    try{sessionStorage.removeItem(key)}catch{ /* storage disabled */ }
  }
  active=next
  listeners.forEach(fn=>fn())
}
export function markGroup(row:number){
  if(!active||active.decisions[row])return
  const {queue,log}=active
  const remove=queue.includes(row)
  switchSnapshot({...active,queue:remove?queue.filter(i=>i!==row):[...queue,row],
    log:[new Date().toISOString()+' · '+(remove?'Unmarked':'Marked')+' group beginning at row '+row,...log]})
}
const prefix='costleak.saved.v2.'
export function savedReviews(){
  try{
    return Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>{
      const item:Snapshot=JSON.parse(localStorage.getItem(k)??'null')
      return {id:item.id,name:item.name,rows:item.report.rows}
    })
  }catch{return []}
}
export function saveCopy(){
  if(!active)return
  try{
    localStorage.setItem(prefix+active.id,JSON.stringify(active))
    window.alert('Copy saved in this browser. Save again after further changes.')
  }catch{window.alert('Could not save. Export JSON before leaving.')}
}
export function reopen(id:string){
  try{
    const data:Snapshot=JSON.parse(localStorage.getItem(prefix+id)??'null')
    if(!data?.id||data.id!==id||!data.report?.examples)return false
    switchSnapshot(data)
    return true
  }catch{return false}
}
export function forget(id:string){
  localStorage.removeItem(prefix+id)
}
