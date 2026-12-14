const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs=require('fs');
const BASE=(process.env.TOLA_URL || 'http://127.0.0.1:18820').replace(/\/$/,'');
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH} : {})});
 try{
 const page=await browser.newPage({viewport:{width:1440,height:1050}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const creds=JSON.parse(fs.readFileSync(process.env.TOLA_LOGIN_FILE || '/tmp/tola-grants-login.json','utf8'));
 await page.goto(BASE+'/');await page.locator('#id_username').fill(creds.username);await page.locator('#id_password').fill(creds.password);await page.getByRole('button',{name:'Sign in'}).click();
 await page.getByRole('heading',{name:'Good work, in view.'}).waitFor();
 await page.screenshot({path:'/tmp/tola-dashboard-desktop.png',fullPage:true});
 await page.goto(BASE+'/start/');await page.locator('#id_name').fill('Browser acceptance workspace');await page.getByRole('button',{name:'Create workspace'}).click();
 await page.goto(BASE+'/donors/new/');await page.locator('#id_name').fill('Acceptance Donor');await page.locator('#id_email').fill('donor@example.org');await page.getByRole('button',{name:'Save changes'}).click();
 await page.goto(BASE+'/grants/new/');
 for(const [id,value] of Object.entries({title:'Clean water for everyone',reference:'QA-001',amount:'15000.25',currency:'USD',start_date:'2026-01-01',end_date:'2026-12-31',description:'Community-led access to clean water.'}))await page.locator('#id_'+id).fill(value);
 await page.locator('#id_donor').selectOption({label:'Acceptance Donor'});await page.locator('#id_status').selectOption('active');await page.getByRole('button',{name:'Save changes'}).click();
 const grantURL=page.url();await page.getByRole('heading',{name:'Clean water for everyone',exact:true}).waitFor();
 await page.getByRole('link',{name:'Define KPI'}).click();
 for(const [id,value] of Object.entries({name:'Households with clean water',unit:'households',baseline:'0',target:'100'}))await page.locator('#id_'+id).fill(value);
 await page.getByRole('button',{name:'Save changes'}).click();await page.getByRole('link',{name:'Record a result'}).click();
 await page.locator('#id_date').fill('2026-06-15');await page.locator('#id_value').fill('35');await page.locator('#id_evidence').fill('Verified household survey, June 2026.');await page.getByRole('button',{name:'Save changes'}).click();
 await page.getByText('35.0% progress',{exact:false}).waitFor();
 await page.getByRole('link',{name:'Record expense'}).click();await page.locator('#id_date').fill('2026-06-15');await page.locator('#id_amount').fill('25.50');await page.locator('#id_description').fill('Water testing supplies');await page.getByRole('button',{name:'Save changes'}).click();
 await page.getByRole('link',{name:'Plan report'}).click();
 for(const [id,value] of Object.entries({title:'Midyear water access report',period_start:'2026-01-01',period_end:'2026-06-30',due_date:'2026-07-15',narrative:'We reached 35 households with clean water. Next steps focus on expanding access.'}))await page.locator('#id_'+id).fill(value);
 await page.getByRole('button',{name:'Save changes'}).click();await page.getByRole('link',{name:'Midyear water access report'}).click();
 await page.getByRole('button',{name:'Finalize report'}).click();await page.getByText('Report finalized.',{exact:false}).waitFor();
 const download=page.waitForEvent('download');await page.getByRole('link',{name:'Export CSV'}).click();const dl=await download;await dl.saveAs('/tmp/tola-browser-report.csv');
 const csv=fs.readFileSync('/tmp/tola-browser-report.csv','utf8');if(!csv.includes('25.50')||!csv.includes('Households with clean water'))throw Error('Report export missing figures');
 await page.screenshot({path:'/tmp/tola-report-desktop.png',fullPage:true});
 await page.goto(BASE+'/grants/');await page.getByRole('searchbox').fill('not-found-test');await page.getByRole('heading',{name:'No grants to show.'}).waitFor();await page.getByRole('searchbox').fill('Clean water');await page.locator('#grant-results').getByText('Clean water for everyone',{exact:true}).waitFor();
 await page.setViewportSize({width:390,height:844});await page.goto(grantURL);if(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth))throw Error('Mobile horizontal overflow');await page.screenshot({path:'/tmp/tola-grant-mobile.png',fullPage:true});
 await page.setViewportSize({width:1440,height:1050});await page.goto(BASE+'/');await page.locator('#org').selectOption('1');await page.getByRole('button',{name:'Switch workspace'}).click();
 const state=await page.context().storageState();const nojs=await browser.newContext({javaScriptEnabled:false,storageState:state});const p2=await nojs.newPage();await p2.goto(BASE+'/grants/');await p2.getByRole('searchbox').fill('Healthy');await p2.getByRole('button',{name:'Search',exact:true}).click();await p2.locator('#grant-results').getByText('Healthy meals, stronger communities',{exact:true}).waitFor();await nojs.close();
 if(errors.length)throw Error(errors.join('\n'));
 console.log('PASS: login, organization, donor, grant, KPI, evidence, expense, report finalization, CSV, HTMX search, no-JS fallback, and 390px mobile layout');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
