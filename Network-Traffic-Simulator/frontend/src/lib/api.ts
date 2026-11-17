const BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
export async function api<T>(path:string, init?:RequestInit):Promise<T>{
  const res=await fetch(`${BASE}${path}`,{...init,headers:{"Content-Type":"application/json",...(init?.headers||{})},cache:"no-store"});
  if(!res.ok){let message=`Request failed (${res.status})`;try{const d=await res.json();message=d.detail||message}catch{}throw new Error(message)}
  return res.status===204?undefined as T:res.json();
}
export type Host={id:string;hostname:string;ip_address:string;mac_address:string;operating_system:string;category:string;enabled:boolean};
export type Device={id:string;name:string;ip_address:string;device_type:string;role:string;interface?:string;description:string;authorized:boolean;authorized_at?:string};
export type Scenario={id:string;name:string;description:string;protocol:string;safety:string;enabled:boolean};
export type Experiment={id:string;name:string;description:string;scenario_id:string;destination_device_id:string;host_count:number;duration_seconds:number;intensity:string;status:string;simulated_packets:number};
export {BASE};
