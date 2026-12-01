import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox']});
try {
 const p=await browser.newPage({locale:'en-US',viewport:{width:1440,height:900}});
 await p.goto('http://127.0.0.1:8513/');
 await p.getByRole('heading',{name:'Upload an EPW weather file',exact:true}).waitFor({timeout:90000});
 await p.waitForFunction(()=>document.title.includes('EPW Weather Data Analysis'),{},{timeout:90000});
 assert.ok((await p.title()).includes('Climate Analyzer'));
 assert.equal(await p.getByTestId('stException').count(),0);
 assert.equal(new URL(p.url()).pathname,'/');
 await p.screenshot({path:'artifacts/seo-b/direct-app.png'});
 await fs.writeFile('artifacts/seo-b/summary.json',JSON.stringify({title:await p.title(),url:p.url(),directEntry:true},null,2));
 console.log('PASS direct application entry and browser title');
} finally { await browser.close(); }
