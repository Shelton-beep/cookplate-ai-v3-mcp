import {NextRequest} from 'next/server';

type Context={params:Promise<{path:string[]}>};
const allowed:Record<string,string[]>={
  GET:['inventory','plans/latest','plan/status','plan/events'],
  PUT:['inventory'], POST:['scan','plan','feedback']
};

async function proxy(req:NextRequest,{params}:Context){
  const endpoint=(await params).path.join('/');
  if(!allowed[req.method]?.includes(endpoint))return Response.json({detail:'Not found'},{status:404});
  try{
    const url=new URL((process.env.BACKEND_URL||'http://127.0.0.1:8000')+'/'+endpoint);
    url.search=req.nextUrl.search;
    const response=await fetch(url,{
      method:req.method,
      headers:{'Content-Type':req.headers.get('content-type')||'application/json'},
      body:req.method==='GET'?undefined:await req.arrayBuffer(),
      cache:'no-store',
      signal:AbortSignal.any([req.signal,AbortSignal.timeout(500000)])
    });
    return new Response(response.body,{status:response.status,headers:{
      'Content-Type':response.headers.get('content-type')||'application/json',
      'Cache-Control':'no-store, no-transform','X-Accel-Buffering':'no'
    }});
  }catch{return Response.json({detail:'Please try again in a moment.'},{status:503})}
}
export const GET=proxy;export const PUT=proxy;export const POST=proxy;
