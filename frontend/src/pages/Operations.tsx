import {useQuery} from '@tanstack/react-query'

type Activity = {
  user:string
  tenant:string
  role:string
  sessions?:number
  events?:[number,string,string,number][]
  jobs:{snapshot:string,at:number,alerts:{currency:string,net:string,limit:string}[]}[]
}
const when=(time:number)=>new Date(time*1000).toLocaleString()
export default function Operations(){
  const activity=useQuery<Activity>({
    queryKey:['activity'],refetchInterval:30000,retry:false,
    enabled:document.cookie.split('; ').includes('cl_session_'+window.location.port+'_ui=1'),
    queryFn:async()=>{
      const res=await fetch('/workspace/operations')
      if(!res.ok)throw Error('Session unavailable. Refresh to sign in again.')
      return res.json()
    },
  })
  if(activity.isError)return <p role="alert">{activity.error.message}</p>
  const data=activity.data
  if(!data)return null
  return <section className="surface p-5 space-y-4">
    <h2 className="text-lg font-semibold">Workspace activity</h2>
    <p>{data.tenant} · {data.user} ({data.role}) {data.sessions!=null&&' · '+data.sessions+' active sessions'}</p>
    {data.role==='admin'&&<>
      <h3 className="font-semibold">Recent imports and alerts</h3>
      {!data.jobs.length&&<p>No scheduled or command-line imports recorded.</p>}
      {data.jobs.map((j,i)=><div key={i} className="border-t border-[var(--border)] pt-3 text-sm">
        {when(j.at)} · {j.snapshot.slice(0,8)} · {j.alerts.length} alerts
        {j.alerts.map(a=><p key={a.currency} className="text-[var(--warning)]">{a.currency} net {a.net} exceeds {a.limit}</p>)}
      </div>)}
      <details><summary>Recent account and API events</summary>
        {data.events?.map(([t,user,action,status],i)=><p className="py-1 text-sm break-all" key={i}>{when(t)} · {user} · {action} · {status}</p>)}
      </details>
      <button className="cl-control px-4" onClick={()=>void activity.refetch()}>Refresh activity</button>
    </>}
  </section>
}
