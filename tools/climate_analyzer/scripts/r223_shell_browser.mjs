// R2.23 C: actual browser session shell qualification; no arbitrary duplicate selection.
import {chromium} from 'playwright-core';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const out='artifacts/i18n/browser';
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
const url='http://127.0.0.1:8513';
const langs={en:['English','Upload an EPW weather file','Climate','Temperature'],de:['Deutsch','EPW-Wetterdatei hochladen','Klima','Temperatur'],es:['Español','Cargar un archivo meteorológico EPW','Clima','Temperatura'],ru:['Русский','Загрузить метеофайл EPW','Климат','Температура']};
const temperatureHeading={en:'Temperature and extremes',de:'Temperatur und Extremwerte',es:'Temperatura y extremos',ru:'Температура и экстремальные значения'};
const evidence=[];
const degreeEvidence={};
const explorerEvidence={};
let failed=false;
async function unique(p,loc,label,timeout=90000){
 const deadline=Date.now()+timeout;
 const visible=loc.filter({visible:true});
 let stable=0;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception during '+label);
   if(await visible.count()===1){if(++stable>=2)return visible;}else stable=0;
   await p.waitForTimeout(150);
 }
 throw Error('Not uniquely visible: '+label+' count='+await visible.count());
}
async function settle(p){
 await p.waitForTimeout(500);
 const deadline=Date.now()+60000;
 while(Date.now()<deadline){
   if(await p.locator('[data-testid="stException"]').filter({visible:true}).count())throw Error('Application exception');
   if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count())){
     await p.waitForTimeout(300);
     if(!(await p.locator('[data-testid="stStatusWidget"]').filter({visible:true}).count()))return;
   }
   await p.waitForTimeout(150);
 }
 throw Error('Runtime did not settle');
}
async function switchTo(p,lang){
 const header=p.locator('.st-key-_ige_language_header');
 const trigger=header.getByTestId('stPopoverButton');
 const current=await unique(p,trigger,'language popover');
 const code=lang.toUpperCase();
 if((await current.innerText()).includes(code))return;
 const option=p.locator('.st-key-_ige_i18n_choose_'+lang+' button');
 if(!(await option.isVisible()))await current.click();
 for(const key of Object.keys(langs)){
   await unique(p,p.locator('.st-key-_ige_i18n_choose_'+key+' button').filter({hasText:langs[key][0]}),'language option '+key);
 }
 const label=await unique(p,option.filter({hasText:langs[lang][0]}),'language '+lang);
 await label.click();
 await settle(p);
 await unique(p,trigger.filter({hasText:code}),'selected language '+code);
}
async function heading(p,lang){
 await unique(p,p.getByRole('heading',{name:langs[lang][1],exact:true}), 'source heading '+lang);
}
async function nav(p,key){
 const target=await unique(p,p.getByTestId('stSidebar').locator('.st-key-'+key+' button'),key);
 await target.click();await settle(p);
}
async function source(p){
 await nav(p,'_r219_nav_Climate_source_button');
}
async function upload(p){
 await settle(p);
 const uploader=await unique(p,p.getByTestId('stFileUploader'),'EPW uploader');
 // Scope the hidden native input to the unique visible uploader.
 await uploader.locator('input[type=file]').setInputFiles('../../research/ige_cmip6/at_graz2021_point_original_output_20261102.epw');
 await (await unique(p,p.locator('.st-key-_r223_analyze_epw button'),'analyze EPW')).click();
 await unique(p,p.getByTestId('stSidebar').locator('.st-key-_r219_group_Climate button'),'Climate group');
 await settle(p);
}
async function temperature(p,lang){
 const target=p.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button');
 if(!(await target.filter({visible:true}).count()))await nav(p,'_r219_group_Climate');
 const button=await unique(p,target,'Temperature route');
 if(!(await button.innerText()).includes(langs[lang][3]))throw Error('Translated Temperature label mismatch '+lang);
 await button.click();await settle(p);
 await unique(p,p.getByRole('heading',{name:temperatureHeading[lang],exact:true}),'canonical Temperature renderer');
 await p.getByTestId('stPlotlyChart').first().waitFor({timeout:90000});
}

const degreeNames={en:'Degree days',de:'Gradtage',es:'Grados-día',ru:'Градусо-сутки'};
const metricNames={en:['Degree-hours','Degree-days'],de:['Gradstunden','Gradtage'],es:['Grados-hora','Grados-día'],ru:['Градусо-часы','Градусо-сутки']};
const captureNames={en:'Add to report',de:'Zum Bericht hinzufügen',es:'Añadir al informe',ru:'Добавить в отчёт'};
const heatNames={en:['Heating degree-hours (HGT)','Heating degree-days (HGT)'],de:['Heizgradstunden (HGT)','Heizgradtage (HGT)'],es:['Grados-hora de calefacción (HGT)','Grados-día de calefacción (HGT)'],ru:['Градусо-часы отопления (HGT)','Градусо-сутки отопления (HGT)']};
async function chooseDegree(p,lang){
 const group=p.getByTestId('stMain').locator('.st-key-temperature_analysis_type');
 const combo=await unique(p,group.getByRole('combobox'),'Temperature analysis combobox');
 await combo.click();
 const option=p.getByRole('option',{name:degreeNames[lang],exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(degreeNames[lang],{exact:true}).filter({visible:true});
 await p.waitForTimeout(500);
 if(!(await option.count())&&!(await entry.count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await option.count()===1){await option.click();await settle(p);return;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();await settle(p);return;}
   await p.waitForTimeout(150);
 }
 throw Error('Degree option not uniquely available '+lang);
}
async function inspect(p,name){
 const panel=p.locator('.st-key-_ige_r14_qualification_snapshot');
 const ts=panel.getByText(/^Snapshot captured:/).filter({visible:true});
 const previous=await ts.count()?await (await unique(p,ts,'snapshot timestamp')).innerText():'';
 await (await unique(p,panel.locator('.st-key-_ige_r14_snapshot_inspect button'),'snapshot inspect')).click();
 await p.waitForFunction(old=>Array.from(document.querySelectorAll('[data-testid="stCaptionContainer"]')).some(e=>e.innerText.startsWith('Snapshot captured:')&&e.innerText!==old),previous,{timeout:60000});
 await settle(p);
 const target=await unique(p,panel.locator('.st-key-_ige_r14_snapshot_download button'),'snapshot download');
 const [download]=await Promise.all([p.waitForEvent('download'),target.click()]);
 const filename=out+'/'+name+'.json';
 await download.saveAs(filename);
 const value=JSON.parse(await fs.readFile(filename,'utf8'));
 if(value.snapshot_schema!=='MEM-PERF-R13-HF2'||!value.r143_parity)throw Error('Missing scientific parity evidence');
 return value.r143_parity;
}
async function degreeCampaign(p,other){
 // Start from English, then switch without reselecting the canonical analysis.
 await switchTo(p,'en');await chooseDegree(p,'en');
 const ref={};
 let expectedCount=1; // existing explorer capture from the shell qualification
 for(const lang of ['en','de','es','ru']){
   if(lang!=='en')await switchTo(p,lang);
   await unique(p,p.locator('.st-key-degree_heating_indoor_c').getByRole('slider'),'retained degree analysis '+lang);
   for(const [i,metric] of ['hours','days'].entries()){
     const radio=p.locator('.st-key-r223_degree_metric');
     await (await unique(p,radio.getByText(metricNames[lang][i],{exact:true}),'metric '+lang+' '+metric)).click();
     await settle(p);
     // Check the actual Plotly legend text (not just the localized control).
     await unique(p,p.getByTestId('stPlotlyChart').getByText(heatNames[lang][i],{exact:true}),'degree legend '+lang+' '+metric);
     const prior=await inspect(p,'degree-'+lang+'-'+metric+'-before');
     assert.equal(prior.displayed.length,1,'Expected one displayed degree chart');
     assert.equal(prior.saved.length,expectedCount);
     const row=prior.displayed[0];
     if(lang==='en')ref[metric]=row;
     else{
       assert.equal(row.arrays,ref[metric].arrays,'Coordinate parity '+lang+' '+metric);
       assert.notEqual(row.interpretation,ref[metric].interpretation,'Narrative must be localized');
     }
     await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:captureNames[lang],exact:true}),'capture degree '+lang)).click();
     await settle(p);
     const after=await inspect(p,'degree-'+lang+'-'+metric+'-saved');
     expectedCount++;
     assert.equal(after.saved.length,expectedCount,'Report count after capture');
     assert.ok(after.capture,'Missing callback fingerprint');
     assert.deepEqual(after.capture.before,after.capture.saved,'Exact displayed/saved parity');
     assert.equal(after.capture.before.arrays,row.arrays,'Capture arrays');
     assert.equal(after.capture.before.interpretation,row.interpretation,'Capture narrative');
     assert.deepEqual(after.saved.slice(0,-1),prior.saved,'Earlier snapshots changed');
     degreeEvidence[lang+':'+metric]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation,capture:after.capture.saved};
     evidence.push('degree '+lang+' '+metric+' arrays and exact capture PASS');
   }
   await heading(other,'en');
 }
}


const variableExplorer={en:'Temperature variable explorer',de:'Temperaturkenngrössen analysieren',es:'Explorador de variables de temperatura',ru:'Анализ температурных показателей'};
const chartNames={"en":["Time series / Profile","Heat map","Histogram","Duration curve","Monthly boxplot","Monthly violin plot","Typical daily profile","Ridgeline plot","Amplitude","Monthly occurrence classes"],"de":["Zeitreihe / Profil","Heatmap","Histogramm","Dauerlinie","Monatlicher Boxplot","Monatlicher Violinplot","Typisches Tagesprofil","Ridgeline-Diagramm","Amplitude","Monatliche Häufigkeitsklassen"],"es":["Serie temporal / Perfil","Mapa de calor","Histograma","Curva de duración","Diagrama de cajas mensual","Gráfico de violín mensual","Perfil diario típico","Gráfico de densidades apiladas","Amplitud","Clases de frecuencia mensuales"],"ru":["Временной ряд / Профиль","Тепловая карта","Гистограмма","Кривая обеспеченности","Месячная диаграмма размаха","Месячная скрипичная диаграмма","Типичный суточный профиль","Каскад распределений","Амплитуда","Месячные классы повторяемости"]};
function explorerWidget(p,key){
 return p.getByTestId('stMain').locator('.st-key-'+key+', [class~="st-key-'+key+'__i18n_en"], [class~="st-key-'+key+'__i18n_de"], [class~="st-key-'+key+'__i18n_es"], [class~="st-key-'+key+'__i18n_ru"]');
}
async function chooseOption(p,key,value){
 const combo=await unique(p,explorerWidget(p,key).getByRole('combobox'),key);
 await combo.click();
 const option=p.getByRole('option',{name:value,exact:true}).filter({visible:true});
 const entry=p.locator('[role="listbox"],[role="menu"],[data-baseweb="menu"],[data-testid="stSelectboxVirtualDropdown"]').getByText(value,{exact:true}).filter({visible:true});
 await p.waitForTimeout(500);
 if(!(await option.count())&&!(await entry.count())&&await combo.getAttribute('aria-expanded')!=='true')await combo.press('ArrowDown');
 const deadline=Date.now()+30000;
 while(Date.now()<deadline){
   if(await option.count()===1){await option.click();await settle(p);return;}
   if(await option.count()===0&&await entry.count()===1){await entry.click();await settle(p);return;}
   await p.waitForTimeout(150);
 }
 throw Error('Option not uniquely available '+key+' '+value);
}
async function explorerCampaign(p,other){
 await switchTo(p,'en');
 await chooseOption(p,'temperature_analysis_type',variableExplorer.en);
 const refs={};
 // The existing shell and degree campaign saved 9 diagrams.
 let expectedCount=9;
 for(const lang of ['en','de','es','ru']){
   if(lang!=='en')await switchTo(p,lang);
   for(const [i,kind] of ["profile","heatmap","histogram","duration","box","violin","diurnal","ridge","amplitude","occurrence"].entries()){
     await chooseOption(p,'explorer_temperature_chart_type',chartNames[lang][i]);
     await unique(p,p.getByTestId('stPlotlyChart'),'explorer chart '+lang+' '+kind);
     const prior=await inspect(p,'explorer-'+lang+'-'+kind+'-before');
     assert.equal(prior.displayed.length,1);
     assert.equal(prior.saved.length,expectedCount);
     const row=prior.displayed[0];
     if(lang==='en')refs[kind]=row;
     else{
       assert.equal(row.arrays,refs[kind].arrays,'Explorer arrays '+lang+' '+kind);
       assert.notEqual(row.interpretation,refs[kind].interpretation,'Explorer narrative '+lang+' '+kind);
     }
     // Save only the profile for each language. English and German profiles
     // may already be in the basket; exact duplicate capture is permitted,
     // but the callback must resolve and match the actual displayed chart.
     if(kind==='profile'){
       await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:captureNames[lang],exact:true}),'explorer capture '+lang)).click();
       await settle(p);
       const after=await inspect(p,'explorer-'+lang+'-'+kind+'-saved');
       assert.deepEqual(after.capture.before,after.capture.saved);
       assert.equal(after.capture.before.arrays,row.arrays);
       assert.equal(after.capture.before.interpretation,row.interpretation);
       assert.ok(after.saved.length===expectedCount||after.saved.length===expectedCount+1);
       assert.ok(after.capture.sequence>(prior.capture?.sequence||0),'Capture callback did not run');
       assert.deepEqual(after.saved.slice(0,expectedCount),prior.saved);
       expectedCount=after.saved.length;
     }
     explorerEvidence[lang+':'+kind]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
     evidence.push('explorer '+lang+' '+kind+' PASS');
   }
   await heading(other,'en');
 }
}


const specificNames={"en":["Threshold conditions","Ground temperature","Monthly profiles vs depth","Extreme days","Daily extremes and ranking","Degree days","Cumulative annual profile","Degree-hours"],"de":["Schwellenwertanalyse","Bodentemperatur","Monatliche Tiefenprofile","Extremtage","Tagesextreme und Rangfolge","Gradtage","Kumuliertes Jahresprofil","Gradstunden"],"es":["Condiciones de umbral","Temperatura del suelo","Perfiles mensuales según profundidad","Días extremos","Extremos diarios y clasificación","Grados-día","Perfil anual acumulado","Grados-hora"],"ru":["Анализ пороговых значений","Температура грунта","Месячные профили по глубине","Дни с экстремальными температурами","Суточные экстремумы и ранжирование","Градусо-сутки","Накопительный годовой профиль","Градусо-часы"]};
const specificEvidence={};
async function specificCampaign(p,other){
 await switchTo(p,'en');
 const refs={};
 for(const lang of ['en','de','es','ru']){
   if(lang!=='en')await switchTo(p,lang);
   const labels=specificNames[lang];
   for(const kind of ['threshold','ground','ranking','cumulative']){
     if(kind==='threshold')await chooseOption(p,'temperature_analysis_type',labels[0]);
     if(kind==='ground'){
       await chooseOption(p,'temperature_analysis_type',labels[1]);
       await chooseOption(p,'ground_temperature_analysis',labels[2]);
     }
     if(kind==='ranking'){
       await chooseOption(p,'temperature_analysis_type',labels[3]);
       await chooseOption(p,'p4_temperature_extremes',labels[4]);
     }
     if(kind==='cumulative'){
       await chooseOption(p,'temperature_analysis_type',labels[5]);
       await (await unique(p,p.locator('.st-key-r223_degree_metric').getByText(labels[7],{exact:true}),'degree hours')).click();
       await settle(p);
       await (await unique(p,p.locator('.st-key-r221_degree_representation').getByText(labels[6],{exact:true}),'cumulative')).click();
       await settle(p);
     }
     await unique(p,p.getByTestId('stPlotlyChart'),'temperature '+lang+' '+kind);
     const prior=await inspect(p,'specific-'+lang+'-'+kind+'-before');
     assert.equal(prior.displayed.length,1);
     const row=prior.displayed[0];
     if(lang==='en')refs[kind]=row;
     else{
       assert.equal(row.arrays,refs[kind].arrays,'Temperature arrays '+lang+' '+kind);
       assert.notEqual(row.interpretation,refs[kind].interpretation,'Temperature narrative '+lang+' '+kind);
     }
     await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:captureNames[lang],exact:true}),'specific capture')).click();
     await settle(p);
     const after=await inspect(p,'specific-'+lang+'-'+kind+'-saved');
     assert.deepEqual(after.capture.before,after.capture.saved);
     assert.equal(after.capture.before.arrays,row.arrays);
     assert.equal(after.capture.before.interpretation,row.interpretation);
     assert.ok(after.capture.sequence>(prior.capture?.sequence||0));
     assert.deepEqual(after.saved.slice(0,prior.saved.length),prior.saved);
     specificEvidence[lang+':'+kind]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
     evidence.push('specific '+lang+' '+kind+' PASS');
   }
   await heading(other,'en');
 }
}


const humidityNames={"en":["Humidity and psychrometrics","Humidity variable explorer","Humidity ratio","Relative humidity","Psychrometric chart"],"de":["Feuchte und Psychrometrie","Feuchtekennwerte","Wassergehalt der Luft","Relative Luftfeuchte","Psychrometrisches Diagramm"],"es":["Humedad y psicrometría","Explorador de variables de humedad","Razón de humedad","Humedad relativa","Diagrama psicrométrico"],"ru":["Влажность и психрометрия","Анализ параметров влажности","Влагосодержание воздуха","Относительная влажность","Психрометрическая диаграмма"]};
const humidityEvidence={};
async function humidityCampaign(p,other){
 await switchTo(p,'en');
 await nav(p,'_r220_page_Humidity_and_Psychrometrics');
 const refs={};
 for(const lang of ['en','de','es','ru']){
   if(lang!=='en')await switchTo(p,lang);
   const names=humidityNames[lang];
   await unique(p,p.getByRole('heading',{name:names[0],exact:true}),'Humidity heading '+lang);
   await chooseOption(p,'humidity_analysis_type',names[1]);
   for(const [quantity,index] of [['ratio',2],['rh',3]]){
     await chooseOption(p,'humidity_explorer_variable',names[index]);
     for(const [kind,i] of [['profile',0],['heatmap',1],['histogram',2]]){
       await chooseOption(p,'explorer_humidity_chart_type',chartNames[lang][i]);
       await unique(p,p.getByTestId('stPlotlyChart'),'humidity '+lang+' '+quantity+' '+kind);
       const prior=await inspect(p,'humidity-'+lang+'-'+quantity+'-'+kind);
       assert.equal(prior.displayed.length,1);
       const row=prior.displayed[0], key=quantity+':'+kind;
       if(lang==='en')refs[key]=row;
       else{
         assert.equal(row.arrays,refs[key].arrays,'Humidity arrays '+lang+' '+key);
         assert.notEqual(row.interpretation,refs[key].interpretation,'Humidity narrative '+lang+' '+key);
       }
       if(kind==='profile'){
         await (await unique(p,p.getByTestId('stMain').getByRole('button',{name:captureNames[lang],exact:true}),'humidity capture')).click();
         await settle(p);
         const after=await inspect(p,'humidity-'+lang+'-'+quantity+'-saved');
         assert.deepEqual(after.capture.before,after.capture.saved);
         assert.equal(after.capture.before.arrays,row.arrays);
         assert.equal(after.capture.before.interpretation,row.interpretation);
         assert.ok(after.capture.sequence>(prior.capture?.sequence||0));
         assert.deepEqual(after.saved.slice(0,prior.saved.length),prior.saved);
       }
       humidityEvidence[lang+':'+key]={arrays:row.arrays,figure:row.figure,layout:row.layout,interpretation:row.interpretation};
       evidence.push('humidity '+lang+' '+key+' PASS');
     }
   }
   await heading(other,'en');
 }
}

try{
 const ca=await browser.newContext({acceptDownloads:true}),cb=await browser.newContext({acceptDownloads:true});
 const a=await ca.newPage(),b=await cb.newPage();
 await Promise.all([a.goto(url),b.goto(url)]);
 await Promise.all([heading(a,'en'),heading(b,'en')]);
 for(const lang of ['de','es','ru','en']){
   await switchTo(a,lang);await heading(a,lang);await heading(b,'en');
   evidence.push('source shell and concurrent English isolation '+lang);
 }
 await switchTo(a,'de');await heading(a,'de');
 await upload(a);await temperature(a,'de');
 // Save a chart in the English analysis page; the shell language must not
 // change the active route or discard the report.
 await (await unique(a,a.getByTestId('stMain').getByRole('button',{name:captureNames.de,exact:true}),'German explorer capture')).click();
 await settle(a);
 await unique(a,a.getByText('Bericht · 1 gespeichertes Diagramm',{exact:true}),'German report count');
 for(const lang of ['es','ru','en']){
   await switchTo(a,lang);
   await unique(a,a.getByRole('heading',{name:temperatureHeading[lang],exact:true}),'same analysis route after switch');
   const btn=await unique(a,a.getByTestId('stSidebar').locator('.st-key-_r220_page_Temperature button'),'same route ID');
   if(!(await btn.innerText()).includes(langs[lang][3]))throw Error('Navigation label mismatch');
   const counts={es:'Informe · 1 diagrama guardado',ru:'Отчёт · 1 сохранённая диаграмма',en:'Report · 1 saved diagrams'};
   await unique(a,a.getByText(counts[lang],{exact:true}),'saved report retained '+lang);
   await heading(b,'en');
   evidence.push('active EPW, route and report retained '+lang);
 }
 await degreeCampaign(a,b);
 await explorerCampaign(a,b);
 await specificCampaign(a,b);
 await humidityCampaign(a,b);
 await switchTo(a,'ru');await source(a);await heading(a,'ru');
 await unique(a,a.locator('.st-key-_r223_choose_different_climate button'),'active climate retained');
 await a.reload();await heading(a,'en');
 evidence.push('full reload defaults to English');
 await ca.close();await cb.close();
}catch(e){
 failed=true;console.error(e.stack||e);
 for(const [i,p] of browser.contexts().flatMap(c=>c.pages()).entries())await p.screenshot({path:out+'/failure-'+i+'.png',fullPage:true}).catch(()=>{});
}finally{
 await fs.writeFile(out+'/summary.json',JSON.stringify({failed,evidence,degreeEvidence,explorerEvidence,specificEvidence,humidityEvidence},null,2));
 await browser.close();
}
if(failed)process.exit(1);
