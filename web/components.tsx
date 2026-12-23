import React from 'react';
export function Icon({name,size=20}:{name:string,size?:number}){
 const paths:Record<string,React.ReactNode>={
 overview:<><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></>,
 patients:<><circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6M18 15a5 5 0 0 1 3 5"/></>,
 intake:<><path d="M8 3h8M9 3v7L4 19a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-5-9V3M7 15h10"/></>,
 directory:<><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="10" cy="9" r="2"/><path d="M6 17a4 4 0 0 1 8 0M16 8h2M16 12h2"/></>,
 catalogue:<><path d="M4 3h13a3 3 0 0 1 3 3v15H6a3 3 0 0 1-3-3V5a2 2 0 0 1 2-2M3 17h17M8 7h7M8 11h5"/></>,
 messages:<><path d="M21 12a9 9 0 0 1-9 9H3l2-4a9 9 0 1 1 16-5Z"/><path d="M8 10h8M8 14h5"/></>,
 appointments:<><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v5M17 3v5M3 11h18M8 15h2M14 15h2"/></>,
 audit:<><path d="M12 3 3 7v5c0 5 9 9 9 9s9-4 9-9V7Z"/><path d="m8 12 3 3 5-6"/></>,
 bell:<><path d="M5 17h14l-2-3V9a5 5 0 0 0-10 0v5ZM10 21h4"/></>,
 search:<><circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/></>,
 arrow:<path d="M4 12h16m-6-6 6 6-6 6"/>,
 check:<path d="m5 12 4 4L19 6"/>,
 refresh:<><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6 6a8 8 0 0 1 14 6M4 12a8 8 0 0 0 14 6"/></>,
 logout:<><path d="M9 3H4v18h5M9 12h12m-5-5 5 5-5 5"/></>,
 shield:<><path d="m12 3 8 4v6c0 4-8 8-8 8s-8-4-8-8V7Z"/><path d="m8 12 3 3 5-6"/></>,
 chart:<><path d="M3 3v18h18M6 16l5-6 4 3 6-8"/></>
 };
 return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]||paths.overview}</svg>
}
export function Brand(){return <div className="brand"><span className="brand-mark">m<span>+</span></span><strong>MediCheck</strong></div>}
export function Empty({title,body}:{title:string,body?:string}){return <div className="empty"><span className="empty-icon"><Icon name="check" size={26}/></span><h3>{title}</h3>{body&&<p>{body}</p>}</div>}
export function Badge({status,label}:{status:string,label:string}){return <span className={'badge '+status}><i/>{label}</span>}
export function Range({value,rule,unit}:{value:number,rule:any,unit:string}){
 if(rule.low===undefined)return <div className="muted">{rule.reason}</div>;
 const width=rule.high-rule.low, min=rule.low-width*.6,max=rule.high+width*.6;
 const percent=Math.max(2,Math.min(98,100*(value-min)/(max-min)));
 return <div className="range"><div className="range-track"><span className="range-normal"/><span className="range-marker" style={{left:percent+'%'}}/></div><div className="range-labels"><span>{rule.low} {unit}</span><span>{rule.high} {unit}</span></div></div>
}
export function History({rows,label,dateLabel}:{rows:any[],label:string,dateLabel:string}){
 const data=[...rows].sort((a,b)=>a.collected.localeCompare(b.collected));
 if(!data.length)return null;
 const values=data.map(x=>x.value),lo=Math.min(...values),hi=Math.max(...values),pad=(hi-lo||1)*.25;
 const y=(v:number)=>155-(v-lo+pad)/(hi-lo+2*pad)*125;
 const x=(i:number)=>45+i*500/Math.max(1,data.length-1);
 const points=data.map((r,i)=>x(i)+','+y(r.value)).join(' ');
 return <><svg className="history-chart" viewBox="0 0 580 195" role="img" aria-label={label}><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#27867b" stopOpacity=".18"/><stop offset="100%" stopColor="#27867b" stopOpacity="0"/></linearGradient></defs>{[35,75,115,155].map(v=><line key={v} x1="40" x2="550" y1={v} y2={v} stroke="#e8eef0" strokeDasharray="4 5"/>)}<polygon points={'45,160 '+points+' '+x(data.length-1)+',160'} fill="url(#area)"/><polyline points={points} fill="none" stroke="#27867b" strokeWidth="2.5"/>{data.map((r,i)=><g key={r.id}><circle cx={x(i)} cy={y(r.value)} r={4.5} fill={r.flag==='critical'?'#d16155':'#27867b'} stroke="white" strokeWidth="2"/><text x={x(i)} y={y(r.value)-13} textAnchor="middle" fill="#46646c" fontSize="11">{r.value}</text>{(i===0||i===data.length-1)&&<text x={x(i)} y="185" textAnchor="middle" fill="#7b8e94" fontSize="10">{new Date(r.collected).toLocaleDateString()}</text>}</g>)}</svg><details><summary>{dateLabel} / {label}</summary><div className="table-scroll"><table><thead><tr><th>{dateLabel}</th><th>{label}</th></tr></thead><tbody>{data.map(r=><tr key={r.id}><td>{new Date(r.collected).toLocaleString()}</td><td>{r.value} {r.unit}</td></tr>)}</tbody></table></div></details></>
}
