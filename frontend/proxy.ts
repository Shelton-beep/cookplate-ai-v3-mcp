import {NextResponse,type NextRequest} from 'next/server'

export function proxy(request:NextRequest){
 const nonce=Buffer.from(crypto.randomUUID()).toString('base64')
 const dev=process.env.NODE_ENV==='development'
 const policy=[
  "default-src 'self'", "base-uri 'none'", "frame-ancestors 'none'", "object-src 'none'",
  "form-action 'self'", "img-src 'self' blob: data:", "style-src 'self' 'unsafe-inline'",
  "script-src 'self' 'nonce-"+nonce+"' 'strict-dynamic'"+(dev?" 'unsafe-eval'":""),
  "connect-src 'self'"+(dev?" ws:":"")
 ].join('; ')
 const headers=new Headers(request.headers)
 headers.set('Content-Security-Policy',policy)
 headers.set('x-nonce',nonce)
 const response=NextResponse.next({request:{headers}})
 response.headers.set('Content-Security-Policy',policy)
 response.headers.set('Cache-Control','private, no-store')
 if(request.nextUrl.protocol==='https:')response.headers.set('Strict-Transport-Security','max-age=31536000')
 return response
}
export const config={matcher:['/']}
