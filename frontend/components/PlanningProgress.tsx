import {Check, ChefHat, LoaderCircle} from 'lucide-react';

const stages = ['Kitchen','Recipes','Review','Weekly menu','Shopping list','Save'];
const updates:Record<string,[number,string]>={
  inventory:[0,'Checking your available foods'],
  search:[0,'Finding meals for your kitchen'],
  recipes:[1,'Preparing recipe ideas'],
  review:[2,'Checking ingredients and dietary needs'],
  refine:[2,'Looking for more variety'],
  schedule:[3,'Arranging meals for the week'],
  groceries:[4,'Preparing your shopping list'],
  save:[5,'Saving your weekly plan']
};

export function PlanningProgress({phase,other,reconnecting}:{phase:string;other:boolean;reconnecting:boolean}){
  const [step,title]=updates[phase]??updates.inventory;
  return <section aria-label="Weekly meal planning" className="mb-6 overflow-hidden rounded-3xl border border-emerald-900/10 bg-gradient-to-br from-white to-emerald-50 p-5 shadow-sm md:p-6">
    <div className="flex items-center gap-4">
      <div className="relative grid size-14 shrink-0 place-items-center rounded-full bg-emerald-100 text-emerald-900">
        <ChefHat size={25}/><span aria-hidden className="absolute inset-0 rounded-full border-2 border-transparent border-t-emerald-700 border-r-emerald-600 motion-safe:animate-spin"/>
      </div>
      <div role="status" aria-live="polite">
        <p className="text-xs font-semibold uppercase tracking-widest text-emerald-700">{reconnecting?'Reconnecting…':'Planning your week'}</p>
        <h2 className="mt-1 text-lg font-bold leading-tight">{title}</h2>
      </div>
    </div>
    <ol className="mt-6 grid grid-cols-3 gap-x-2 gap-y-4 md:grid-cols-6">
      {stages.map((label,i)=><li key={label} aria-current={step===i?'step':undefined}>
        <div className={'mb-2 h-1 rounded-full '+(i<step?'bg-emerald-700':i===step?'bg-emerald-500 motion-safe:animate-pulse':'bg-emerald-950/10')}/>
        <span className={'flex items-center gap-1 text-xs '+(i<=step?'font-semibold text-emerald-900':'text-gray-500')}>
          {i<step?<Check size={14}/>:i===step?<LoaderCircle size={13} className="motion-safe:animate-spin"/>:null}{label}
        </span>
      </li>)}
    </ol>
    <p className="mt-5 text-sm text-slate-600">{other?'Another plan is underway. Your changes haven’t been submitted. Try again when it finishes.':'You can refresh this page. Your plan will open when it’s ready.'}</p>
  </section>
}
