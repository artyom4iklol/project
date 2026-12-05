import {readFileSync,writeFileSync,mkdirSync} from "node:fs";
import {dirname} from "node:path";
const paths=["data/raw/imf_cofer_usd_quarterly.csv","data/raw/ecb_fx_reserves.csv","data/derived/otc_currency_instrument.csv","data/derived/china_bis_otc.csv","data/derived/china_reserves.csv","data/raw/china_safe_annual_fx_reserves.csv","data/raw/china_hkex_usdcnh_futures.csv","data/raw/china_safe_usd_disclosures.csv"];
function build(raw){
 const csv=p=>{let [h,...r]=raw[p].trim().split(/\r?\n/);const keys=h.split(",");return r.map(l=>Object.fromEntries(l.split(",").map((v,i)=>[keys[i],v])));};
 const N=v=>v===""||v==null?null:Number(v), q=v=>Number(v.slice(0,4))+(Number(v.slice(-1))-1)/4, m=v=>Number(v.slice(0,4))+(Number(v.slice(5,7))-1)/12;
 const C=["#194B87","#008579","#AA5942","#725991","#D59B38"];const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
 const tx=(x,y,s,size=18,color="#25364B",extra="")=>`<text x="${x}" y="${y}" font-size="${size}" fill="${color}" ${extra}>${esc(s)}</text>`;
 const ln=(x,y,x2,y2,c="#DCE3EA",w=1)=>`<line x1="${x}" y1="${y}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}"/>`;
 const f=v=>Number(v.toFixed(2)).toLocaleString("ru-RU",{maximumFractionDigits:2});
 const S=(name,data,color)=>({name,data,color});
 const mk=(rows,x,y)=>rows.map(r=>[x(r),y(r)]).filter(r=>Number.isFinite(r[0])&&Number.isFinite(r[1])).sort((a,b)=>a[0]-b[0]);
 const P=[];const add=(id,title,sub,src,series,opts={})=>P.push({id,title,sub,src,series,...opts});
 const co=csv("data/raw/imf_cofer_usd_quarterly.csv"),ec=csv("data/raw/ecb_fx_reserves.csv"),ot=csv("data/derived/otc_currency_instrument.csv"),ch=csv("data/derived/china_bis_otc.csv"),cr=csv("data/derived/china_reserves.csv"),an=csv("data/raw/china_safe_annual_fx_reserves.csv"),hk=csv("data/raw/china_hkex_usdcnh_futures.csv"),dis=csv("data/raw/china_safe_usd_disclosures.csv");
 const ecYear=r=>Number(r.period.slice(0,4))+(r.period.includes("Q")?(Number(r.period.slice(-1))-1)/4:.75);
 const ecRows=kind=>ec.filter(r=>r.measure===kind);
 const ecAnnual=kind=>ecRows(kind).filter(r=>!r.period.includes("Q")||r.period.endsWith("Q4"));
 const validShare=v=>v!==null&&v>=0&&v<=100?v:null;
 const by=(code,cur,field)=>mk(ot.filter(r=>r.instrument_code===code&&r.currency===cur),r=>N(r.survey_april),r=>field==="share_pct"?validShare(N(r[field])):N(r[field]));
 const area=(a,i,field)=>mk(ch.filter(r=>r.reporting_area===a&&r.bis_instrument===i&&Number(r.survey_year)>=2007),r=>N(r.survey_year),r=>field.includes("pct")?validShare(N(r[field])):N(r[field]));
 const imf="МВФ, COFER, выпуск 30.09.2026; расчёты по исходному CSV.";
 const bis="BIS, Triennial Survey, архив 15.06.2026; среднедневной оборот в апреле.";
 const safe="SAFE, Official Reserve Assets; расчёты по месячной статистике.";
 add("01","Доля доллара в валютных резервах","2008Q1–2026Q2 • % мировых валютных резервов",imf,[S("USD",mk(co,r=>q(r.quarter),r=>N(r.usd_share_percent_calculated)),C[0])],{min:50,max:70,step:5,xstep:3});
 add("02","Стоимость резервов: доллар и остальные валюты","2008Q1–2026Q2 • трлн долл. США",imf,[S("USD",mk(co,r=>q(r.quarter),r=>N(r.usd_claims_nominal_usd)/1e12),C[0]),S("Другие валюты",mk(co,r=>q(r.quarter),r=>(N(r.total_fx_reserves_nominal_usd)-N(r.usd_claims_nominal_usd))/1e12),C[1])],{min:0,max:10,step:2,xstep:3});
 add("03","Доля USD при текущих и фиксированных курсах","2012–2025 • %; годовые наблюдения; один выпуск ЕЦБ","ЕЦБ, International Role of the Euro 2026, таблица A1.",[S("Текущие курсы",mk(ecAnnual("share_current_pct"),ecYear,r=>N(r.USD)),C[0]),S("Фиксированные курсы",mk(ecAnnual("share_fixed_pct"),ecYear,r=>N(r.USD)),C[2])],{min:50,max:70,step:5,xstep:2,points:true});
 const hhi=kind=>mk(ecAnnual(kind),ecYear,r=>{let cols=["USD","EUR","JPY","GBP","CHF","AUD","CAD"].map(k=>N(r[k]));cols.push((N(r.other)||0)+(N(r.CNY)||0));let sum=cols.reduce((a,b)=>a+b,0);if(Math.abs(sum-100)>1)throw Error("HHI shares do not sum to 100");return cols.reduce((a,b)=>a+(100*b/sum)**2,0);});
 add("04","Концентрация валютной структуры резервов","2012–2025 • HHI, 0–10 000; CNY объединён с прочими во все годы","ЕЦБ, таблица A1; расчёт HHI по 8 группам, доли нормированы.",[S("Текущие курсы",hhi("share_current_pct"),C[0]),S("Фиксированные курсы",hhi("share_fixed_pct"),C[2])],{min:3000,max:5000,step:500,xstep:2,points:true});
 add("05","Мировой оборот внебиржевого валютного рынка","2007–2025 • трлн долл. США в день; обследования BIS",bis,[S("Весь оборот",by("A","TO1","usd_bn_per_day").map(([x,y])=>[x,y/1000]),C[0])],{min:0,max:10,step:2,xstep:3,points:true});
 add("06","Участие основных валют во внебиржевых сделках","2007–2025 • % оборота; сумма долей всех валют — 200%",bis,["USD","EUR","CNY","JPY","GBP"].map((k,i)=>S(k,by("A",k,"share_pct"),C[i])),{min:0,max:100,step:20,xstep:3,points:true});
 const inst=[["B","Спот"],["E","Форварды"],["H","FX-свопы"],["I","Кросс-валютные свопы"],["R","Опционы"]];
 P.push({id:"07",title:"Участие доллара по инструментам",sub:"2007–2025 • % оборота каждого инструмента",src:bis,heat:inst.map(([i,name])=>({name,data:by(i,"USD","share_pct")}))});
 add("08","Оборот внебиржевых валютных инструментов","2007–2025 • трлн долл. США в день",bis,inst.map(([k,name],i)=>S(name,by(k,"TO1","usd_bn_per_day").map(([x,y])=>[x,y/1000]),C[i])),{min:0,max:5,step:1,xstep:3,points:true});
 add("09","Валютные резервы Китая","1994–2025, конец года; последняя точка — октябрь 2026 • трлн долл. США","SAFE, годовой отчёт 2025, табл. S11; Official Reserve Assets.",[S("Резервы",[...mk(an,r=>N(r.year)+.75,r=>N(r.fx_usd_100m)/10000),[m(cr.at(-1).month),N(cr.at(-1).fx_usd_bn)/1000]],C[0])],{min:0,max:4,step:1,xstep:5,points:true});
 add("10","Физический объём золотых резервов Китая","Январь 2018 — октябрь 2026 • тонны",safe,[S("Золото",mk(cr,r=>m(r.month),r=>N(r.gold_tonnes)),C[4])],{min:1500,max:2500,step:250,xstep:2});
 add("11","Рыночная стоимость золотых резервов Китая","Январь 2018 — октябрь 2026 • млрд долл. США",safe,[S("Стоимость",mk(cr,r=>m(r.month),r=>N(r.gold_usd_bn)),C[4])],{min:0,max:400,step:100,xstep:2});
 add("12","Доля золота в официальных резервах Китая","Январь 2018 — октябрь 2026 • % всех официальных резервных активов",safe,[S("Доля золота",mk(cr,r=>m(r.month),r=>N(r.gold_share_pct)),C[4])],{min:0,max:10,step:2,xstep:2});
 const areas=[["world","Мир"],["mainland_china","Материковый Китай"],["hong_kong","Гонконг"]];
 add("13","Участие USD в валютных сделках","2007–2025 • % всех сделок; мир net-net, регионы net-gross",bis,areas.map(([k,name],i)=>S(name,area(k,"A","usd_share_of_all_fx_pct"),C[i])),{min:0,max:100,step:20,xstep:3,points:true});
 add("14","Доля пары USD/CNY в обороте юаня","Доступные обследования BIS • % оборота CNY; пропуски не восстановлены",bis,areas.map(([k,name],i)=>S(name,area(k,"A","usd_cny_share_of_cny_pct"),C[i])),{min:0,max:100,step:20,xstep:3,points:true,discrete:true});
 const non=ch.filter(r=>r.reporting_area==="world"&&r.bis_instrument==="A"&&N(r.cny_usd_bn_day)>0&&N(r.usd_cny_usd_bn_day)!==null&&N(r.usd_cny_usd_bn_day)<=N(r.cny_usd_bn_day));
 add("15","Мировой оборот юаня без долларовой пары","Доступные обследования BIS • млрд долл. США в день",bis,[S("CNY без USD",mk(non,r=>N(r.survey_year),r=>N(r.cny_usd_bn_day)-N(r.usd_cny_usd_bn_day)),C[1])],{min:0,max:50,step:10,xstep:3,points:true,discrete:true});
 add("16","Доллар в валютных инструментах Китая","Материковый Китай • % оборота инструмента; недопустимые доли исключены",bis,inst.map(([k,name],i)=>S(name,area("mainland_china",k,"usd_share_of_all_fx_pct"),C[i])),{min:0,max:100,step:20,xstep:3,points:true,discrete:true});
 add("17","Оборот фьючерсов USD/CNH на HKEX","2021–2025 • млн контрактов за год","HKEX, Annual Market Statistics; стандартный контракт USD/CNH.",[S("Оборот",mk(hk,r=>N(r.year),r=>N(r.volume_contracts)/1e6),C[0])],{min:0,max:30,step:5,xstep:1,points:true});
 add("18","Открытые позиции по фьючерсам USD/CNH","2021–2025 • тыс. контрактов на конец года","HKEX, Annual Market Statistics; стандартный контракт USD/CNH.",[S("Открытые позиции",mk(hk,r=>N(r.year),r=>N(r.period_end_open_interest_contracts)/1000),C[1])],{min:0,max:40,step:10,xstep:1,points:true});
 add("19","Доля USD в резервах Китая: раскрытые значения","1995, 2014, 2018 • %; это не непрерывный временной ряд","SAFE, годовые отчёты 2018 и 2022; после 2018 сопоставимый ряд не найден.",[S("Официально раскрыто",mk(dis,r=>N(r.year),r=>N(r.usd_percent)),C[0])],{min:0,max:100,step:20,xstep:5,points:true,discrete:true});
 const files={}; const W=1160,H=440;
 for(const p of P){
 let a=`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img"><title>${esc(p.title)}</title><rect width="100%" height="100%" fill="white"/><g font-family="HSE Sans, Arial, sans-serif">`;
 a+=tx(46,45,p.title,28,"#153650",'font-weight="700"')+tx(46,76,p.sub,16,"#526274")+tx(1098,46,p.id,17,"#526274",'text-anchor="end"');
 if(p.heat){const years=[2007,2010,2013,2016,2019,2022,2025];const w=120,x0=250,y0=120;years.forEach((y,i)=>a+=tx(x0+i*w+w/2,y0-13,y,16,"#415267",'text-anchor="middle"'));p.heat.forEach((row,j)=>{a+=tx(45,y0+j*47+30,row.name,16);years.forEach((yr,i)=>{let v=row.data.find(d=>d[0]===yr)?.[1];const t=v==null?0:Math.min(1,Math.max(0,(v-75)/25));const fill=v==null?"#E8ECF0":`rgb(${Math.round(230-196*t)},${Math.round(241-166*t)},${Math.round(249-116*t)})`;a+=`<rect x="${x0+i*w+2}" y="${y0+j*47}" width="${w-4}" height="43" rx="3" fill="${fill}"/>`+tx(x0+i*w+w/2,y0+j*47+28,v==null?"—":f(v),16,t>.5?"white":"#25364B",'text-anchor="middle"');});});}
 else{const x0=90,x1=1090,y0=145,y1=355;let all=p.series.flatMap(s=>s.data);let lo=Math.min(...all.map(x=>x[0])),hi=Math.max(...all.map(x=>x[0]));if(lo===hi)hi++;let min=p.min,max=Math.max(p.max,...all.map(x=>x[1]));const xx=x=>x0+(x-lo)/(hi-lo)*(x1-x0),yy=y=>y1-(y-min)/(max-min)*(y1-y0);let lx=92;p.series.forEach(s=>{a+=ln(lx,112,lx+23,112,s.color,4)+tx(lx+29,117,s.name,15);lx+=37+s.name.length*9;});for(let v=min;v<=max+1e-8;v+=p.step){a+=ln(x0,yy(v),x1,yy(v))+tx(x0-10,yy(v)+5,f(v),15,"#526274",'text-anchor="end"');}for(let yr=Math.ceil(lo);yr<=hi;yr++){if((yr-Math.ceil(lo))%p.xstep!==0)continue; a+=tx(xx(yr),y1+24,yr,15,"#526274",'text-anchor="middle"');}a+=ln(x0,y1,x1,y1,"#A6B7C7");for(const s of p.series){if(!p.discrete&&s.data.length>1)a+=`<polyline points="${s.data.map(([x,y])=>`${xx(x).toFixed(2)},${yy(y).toFixed(2)}`).join(" ")}" fill="none" stroke="${s.color}" stroke-width="3.3" stroke-linejoin="round" stroke-linecap="round"/>`;if(p.points||p.discrete){for(const [x,y] of s.data)a+=`<circle cx="${xx(x)}" cy="${yy(y)}" r="4.3" fill="${s.color}" stroke="white" stroke-width="1"><title>${esc(f(y))}</title></circle>`;}}}
 a+=tx(46,414,p.src,14,"#526274")+"</g></svg>";files[`revision/figures/${p.id}.svg`]=a;}
 const anomalies=ch.filter(r=>["usd_share_of_all_fx_pct","cny_share_of_all_fx_pct","usd_cny_share_of_cny_pct"].some(k=>N(r[k])>100||N(r[k])<0));
 files["revision/data/bis_invalid_shares.csv"]=Object.keys(ch[0]).join(",")+"\n"+anomalies.map(r=>Object.values(r).join(",")).join("\n")+"\n";
 files["revision/data/hhi.csv"]="year,current_hhi,fixed_hhi\n"+hhi("share_current_pct").map(([x,v],i)=>`${Math.floor(x)},${v.toFixed(3)},${hhi("share_fixed_pct")[i][1].toFixed(3)}`).join("\n")+"\n";
 files["revision/data/rmb_ex_usd.csv"]="survey_year,cny_total_usd_bn_day,usd_cny_usd_bn_day,non_usd_cny_usd_bn_day\n"+non.map(r=>`${r.survey_year},${r.cny_usd_bn_day},${r.usd_cny_usd_bn_day},${(N(r.cny_usd_bn_day)-N(r.usd_cny_usd_bn_day)).toFixed(8)}`).join("\n")+"\n";
 const sections=[["Мировые резервы",0,4],["Мировой валютный рынок",4,8],["Китай: резервы и золото",8,12],["Китай: валютный рынок",12,19]];
 let md="# Доллар в международных резервах и на валютных рынках — переработанные графики\n\n19 визуализаций на проверяемых данных из репозитория. Старая версия сохранена. Данные не дополнены искусственными точками. SVG — векторный формат; шрифт HSE Sans при наличии, иначе Arial.\n\n";
 for(const [name,i,j] of sections){md+=`## ${name}\n\n`;for(const p of P.slice(i,j))md+=`### ${p.id}. ${p.title}\n\n![${p.title}](figures/${p.id}.svg)\n\n${p.sub}. ${p.src}\n\n`;}
 md+="## Ограничения\n\nCOFER пока охватывает 2008Q1–2026Q2, а не 2000Q1: исходный CSV не расширен. Глобальные инструментальные ряды BIS начинаются в 2007 г. HHI — концентрация раскрытых групп валют (CNY объединён с прочими для сопоставимости; это не точный индекс отдельных валют). Отдельные невалидные доли BIS перечислены в data/bis_invalid_shares.csv; их нельзя интерпретировать буквально. Точки без непрерывного ряда не соединяются. Валютная структура резервов Китая после 2018 г. не раскрыта. Материковый Китай и Гонконг — отдельные reporting locations, с мировыми итогами не суммируются.\n";
 files["revision/README.md"]=md;
 return {files,P,anomalies:anomalies.length,hhi:hhi("share_current_pct"),non:files["revision/data/rmb_ex_usd.csv"]};
}
const raw=Object.fromEntries(paths.map(p=>[p,readFileSync(p,"utf8")]));
for(const [path,content] of Object.entries(build(raw).files)){mkdirSync(dirname(path),{recursive:true});writeFileSync(path,content);}
